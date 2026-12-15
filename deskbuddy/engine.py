"""Signals in, rules applied, payloads out.

Every signal (a hook, a usage reading, a timer, a message from the board) goes
through `Engine.signal()`, which logs it with its origin, applies the rule for
it (on/off, animation, minimum pause) and, when the rule fires, sends a
payload to the board. The web UI shows the same log live.
"""

from __future__ import annotations

import itertools
import json
import logging
import queue
import random
import re
import threading
import time
from collections import deque
from datetime import datetime

from .activity import DEFAULT_BANDS, Activity
from .board_pack import base_char, board_char
from .config import ASSIGN_VERSION, DEFAULT_RULES, PALETTE_KEYS, Config

ANIMS = [
    # id, Italian name, kind
    ("none", "Nessuna (solo registra)", "none"),
    ("walking", "Camminata", "corner"),
    ("crab_walking", "Camminata di lato", "corner"),
    ("waving", "Saluto", "corner"),
    ("jumping", "Salto", "corner"),
    ("jumping_happy", "Salto felice", "corner"),
    ("pointing", "Indica", "corner"),
    ("dancing", "Ballo", "corner"),
    ("laptop", "Al portatile", "corner"),
    ("cloud", "Nuvola", "scene"),
    ("magnifier", "Lente d'ingrandimento", "scene"),
    ("racing_car", "Corsa (veicolo)", "scene"),
    ("trumpet", "Musica (strumento)", "scene"),
    ("basketball", "Basket", "scene"),
    ("skateboard", "Skateboard", "scene"),
    ("soccer", "Calcio", "scene"),
    ("sailing", "Barca", "scene"),
    ("lurking", "Sbircia dal bordo", "scene"),
    ("face", "Faccia (salvaschermo)", "face"),
    ("sleep", "Dorme (riposo)", "face"),
    ("alert", "Avviso con messaggio", "alert"),
]
ANIM_IDS = {a[0] for a in ANIMS}

SIGNALS = {
    "prompt": {"src": "hook", "it": "Prompt inviato", "tech": "UserPromptSubmit",
               "how": "Claude Code esegue l'hook UserPromptSubmit quando invii un messaggio. Il testo del prompt non viene mai letto."},
    "stop": {"src": "hook", "it": "Claude ha finito il turno", "tech": "Stop",
             "how": "Claude Code esegue l'hook Stop quando Claude smette di lavorare e ti ridà la parola."},
    "tool_read": {"src": "hook", "it": "Claude legge il codice", "tech": "PreToolUse: Read, Grep, Glob, LS, NotebookRead",
                  "how": "Prima di ogni strumento Claude Code esegue l'hook PreToolUse; dal suo nome (solo il nome) si capisce che sta leggendo."},
    "tool_edit": {"src": "hook", "it": "Claude scrive codice", "tech": "PreToolUse: Edit, MultiEdit, Write, NotebookEdit",
                  "how": "L'hook PreToolUse con uno strumento che modifica i file."},
    "tool_bash": {"src": "hook", "it": "Claude esegue un comando", "tech": "PreToolUse: Bash, BashOutput, KillShell",
                  "how": "L'hook PreToolUse con uno strumento che esegue comandi."},
    "tool_web": {"src": "hook", "it": "Claude naviga sul web", "tech": "PreToolUse: WebSearch, WebFetch",
                 "how": "L'hook PreToolUse con una ricerca o una pagina web."},
    "tool_agent": {"src": "hook", "it": "Claude lavora in squadra", "tech": "PreToolUse: Task, Agent",
                   "how": "L'hook PreToolUse quando Claude avvia dei sotto-agenti."},
    "tool_other": {"src": "hook", "it": "Claude usa un altro strumento", "tech": "PreToolUse: gli altri (TodoWrite, mcp__…)",
                   "how": "L'hook PreToolUse con uno strumento che non è nelle altre famiglie."},
    "compact": {"src": "hook", "it": "Claude riassume la conversazione", "tech": "PreCompact",
                "how": "Claude Code esegue l'hook PreCompact prima di riassumere la conversazione per fare spazio."},
    "remote": {"src": "usage", "it": "Claude usato da un'altra parte", "tech": "consumi in salita senza hook",
               "how": "I consumi dell'account salgono di almeno 1 punto fra due letture ma da 10 minuti non arriva nessun hook da questo PC."},
    "permission": {"src": "hook", "it": "Richiesta di permesso", "tech": "Notification (permesso)",
                   "how": "Claude Code manda una Notification quando ti chiede un permesso. Diventa un avviso sulla scheda finché non tocchi lo schermo."},
    "idle_prompt": {"src": "hook", "it": "Claude ha finito e aspetta", "tech": "Notification (idle_prompt)",
                    "how": "Claude Code lo manda da solo circa un minuto dopo aver finito: nessun avviso a schermo, solo un'animazione."},
    "notification": {"src": "hook", "it": "Altra notifica di Claude Code", "tech": "Notification",
                     "how": "Altre notifiche di Claude Code, per esempio quando aspetta una tua risposta da un po'."},
    "session": {"src": "hook", "it": "Sessione avviata", "tech": "SessionStart",
                "how": "Aprendo Claude Code in un progetto parte l'hook SessionStart."},
    "usage_high": {"src": "usage", "it": "Sessione oltre la soglia", "tech": "rate_limits.five_hour",
                   "how": "Claude Code passa i limiti di utilizzo alla sua status line; Clawdy li riceve da lì. Scatta quando la finestra di 5 ore supera la soglia."},
    "reset": {"src": "usage", "it": "Finestra di 5 ore azzerata", "tech": "rate_limits.five_hour",
              "how": "Confrontando due letture della status line, la finestra di 5 ore è ripartita da capo."},
    "heavy": {"src": "usage", "it": "Uso intenso", "tech": "rate_limits.five_hour (velocità)",
              "how": "La percentuale di sessione sale più della soglia in 5 minuti."},
    "idle": {"src": "timer", "it": "Nessuna attività", "tech": "timer dell'app",
             "how": "Nessun hook da Claude Code per il numero di minuti impostato."},
    "schedule": {"src": "timer", "it": "Appuntamento settimanale", "tech": "orario",
                 "how": "Un giorno e un'ora fissi della settimana, impostabili in Regole."},
    "usage_read": {"src": "usage", "it": "Lettura dei consumi", "tech": "claude -p \"/usage\" → ~/.claude.json",
                   "how": "Ogni tot minuti, nella fascia oraria, Clawdy chiede a Claude Code di aggiornare i consumi dell'account e li legge da ~/.claude.json (chiave cachedUsageUtilization). Comprende anche le sessioni su altri computer.", "norule": True},
    "level": {"src": "usage", "it": "Cambio di fascia di consumo", "tech": "percentuale della sessione (5 ore)",
              "how": "Senza hook, la mascotte scorre un gruppo di animazioni scelto in base a quanto hai consumato. Ogni fascia (Fresco, Di buon umore, Al lavoro, Sotto sforzo, Quasi al limite) ha il suo gruppo, impostabile in «Attività».", "norule": True},
    "dismiss": {"src": "device", "it": "Avviso chiuso sulla scheda", "tech": "{\"dismiss\":true}",
                "how": "Hai toccato lo schermo mentre c'era un avviso, oppure è scaduto. La scheda lo comunica all'app.", "norule": True},
    "board": {"src": "device", "it": "Scheda collegata", "tech": "{\"env\":...}",
              "how": "La scheda ha risposto al comando info sulla porta USB.", "norule": True},
}

log = logging.getLogger("deskbuddy")

# On screen every animation says what it means (the board shows it under the character, at most 32 characters).
MEANING = {
    "prompt": ("👉", "gli hai scritto", "Claude Code, UserPromptSubmit"),
    "stop": ("👋", "ha finito il turno", "Claude Code, Stop"),
    "tool_read": ("🔍", "sta leggendo il codice", "Claude Code, PreToolUse: Read/Grep/Glob/LS"),
    "tool_edit": ("🎷", "sta scrivendo codice", "Claude Code, PreToolUse: Edit/Write"),
    "tool_bash": ("🏀", "esegue un comando", "Claude Code, PreToolUse: Bash"),
    "tool_web": ("⛵", "naviga sul web", "Claude Code, PreToolUse: WebSearch/WebFetch"),
    "tool_agent": ("⚽", "lavora in squadra", "Claude Code, PreToolUse: Task/Agent"),
    "tool_other": ("💻", "è al lavoro", "Claude Code, PreToolUse: altri strumenti"),
    "compact": ("🛹", "riassume per fare spazio", "Claude Code, PreCompact"),
    "idle_prompt": ("↔️", "ha finito e ti aspetta", "Claude Code, Notification idle_prompt"),
    "remote": ("🙈", "usato da un'altra parte", "consumi in salita, nessun hook da 10 min"),
    "session": ("⬆️", "sessione avviata", "Claude Code, SessionStart"),
    "usage_high": ("☁️", "consumi oltre la soglia", "consumi della sessione (5 ore)"),
    "reset": ("🎉", "limite azzerato", "consumi della sessione (5 ore)"),
    "heavy": ("🏎️", "uso intenso", "consumi della sessione (5 ore)"),
    "idle": ("💤", "nessuna attività", "timer dell'app"),
    "schedule": ("🕺", "appuntamento della settimana", "orario fisso"),
    "permission": ("⚠️", "chiede un permesso", "Claude Code, Notification"),
    "notification": ("⚠️", "ti aspetta", "Claude Code, Notification"),
}

# tool_name -> family (only the name of the tool: what it is used on is never read)
TOOL_FAMILY = {
    "Read": "tool_read", "Grep": "tool_read", "Glob": "tool_read", "LS": "tool_read", "NotebookRead": "tool_read",
    "Edit": "tool_edit", "MultiEdit": "tool_edit", "Write": "tool_edit", "NotebookEdit": "tool_edit",
    "Bash": "tool_bash", "BashOutput": "tool_bash", "KillShell": "tool_bash",
    "WebSearch": "tool_web", "WebFetch": "tool_web",
    "Task": "tool_agent", "Agent": "tool_agent",
}
TOOL_WINDOW_S = 20                       # tool hooks are counted over 20 s and only the most frequent family plays

# who wins when two things want the screen: alerts > stop > prompt > tools > the rest
PRIORITY = {"permission": 4, "notification": 4, "stop": 3, "prompt": 2}
for _f in ("tool_read", "tool_edit", "tool_bash", "tool_web", "tool_agent", "tool_other"):
    PRIORITY[_f] = 1

# the modes: new ones first, the old ones kept (marked "old" in the app)
MODE_NAMES = {"auto": "Automatica", "pc": "Segue Claude", "remote": "Segue i consumi", "quiet": "Tranquilla",
              "giro": "Giro delle animazioni", "random": "A caso", "random_all": "A caso, tutti i personaggi", "standard": "Umore dai consumi"}
NEW_MODES = ("auto", "pc", "remote", "quiet")

SHORT_SIGNAL = {k: v[1] for k, v in MEANING.items()}
ALERT_TEXT = {"permission": "Permesso richiesto!", "notification": "Claude ti aspetta"}


class Engine:
    def __init__(self, cfg: Config, device):
        self.cfg = cfg
        if cfg.get("assign_v") != ASSIGN_VERSION:                 # a new assignment of animations to reactions and usage levels
            import copy
            cfg["rules"] = copy.deepcopy(DEFAULT_RULES)
            cfg["activity"]["bands"] = copy.deepcopy(DEFAULT_BANDS)
            cfg["activity"]["enabled"] = True                      # the usage-based rotation is what Standard is: it must be on
            if cfg.get("mode") == "standard":
                cfg["mode"] = "auto"                                # the old Standard becomes Automatica (still there as "old")
            cfg["assign_v"] = ASSIGN_VERSION
            cfg.save()
        if cfg.get("character") == "ghosts" or any(c.get("ch") == "ghosts" for c in cfg.get("random_chars") or []):
            if cfg.get("character") == "ghosts":
                cfg["character"] = "clawd"                         # the ghost is gone: Clawd takes its place
            cfg["random_chars"] = [c for c in cfg.get("random_chars") or [] if c.get("ch") != "ghosts"]
            cfg.save()
        self.device = device
        self.lock = threading.RLock()
        self.log: deque = deque(maxlen=200)
        self.seq = itertools.count(1)
        self.subscribers: list[queue.Queue] = []
        self.last_fire: dict[str, float] = {}
        self.fired: dict[str, int] = {}
        self.event_seq = 0
        self.last_event = ""
        self.hook_times: deque = deque(maxlen=50)
        self.last_hook_at = 0.0
        self.idle_fired = False
        self.schedule_fired_on = ""
        self.alert: dict | None = None
        # usage, from the status line
        self.usage = {"five": None, "five_reset": None, "week": None, "week_reset": None,
                      "updated": 0.0, "model": None}
        self.usage_hist: deque = deque(maxlen=40)  # (time, five %)
        self.statusline_seen = 0.0
        self.playing: dict | None = None
        self.shot: dict | None = None            # a short reaction (a rule, a button) that is on screen for a few seconds
        self.loop: dict = {"anim": "walking", "at": time.time(), "why": None}     # what plays between short reactions (rotation, random, eyes)
        self.now_theme: dict | None = None      # random_all: the character on show right now (not saved)
        self.last_rule_play = 0.0
        self.tool_win: dict | None = None        # tool hooks of the last 20 s, counted by family
        self.wake_until = 0.0                    # a touch on the board: 1 minute of scenes, then back to the mode
        self.act = Activity(self)

    # ---------- pub/sub for the UI ----------
    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=200)
        with self.lock:
            self.subscribers.append(q)
        return q

    def unsubscribe(self, q) -> None:
        with self.lock:
            if q in self.subscribers:
                self.subscribers.remove(q)

    def publish(self, kind: str, data) -> None:
        with self.lock:
            subs = list(self.subscribers)
        for q in subs:
            try:
                q.put_nowait({"kind": kind, "data": data})
            except queue.Full:
                pass

    # ---------- inputs ----------
    def on_hook(self, signal: str, data: dict) -> None:
        log.info("hook: %s %s", signal, {k: v for k, v in data.items() if k in ("hook_event_name", "tool_name", "notification_type")})
        now = time.time()
        self.last_hook_at = now
        self.idle_fired = False
        self.hook_times.append(now)
        if signal in ("prompt", "tool", "compact"):  # Claude's turn is going (between your message and its answer)
            self.turn_active = True
        if signal == "tool":                         # only the tool's name is used, never what it is used on
            fam = TOOL_FAMILY.get(str(data.get("tool_name") or ""), "tool_other")
            w = self.tool_win
            if w is None:
                w = self.tool_win = {"start": now, "counts": {}}
            w["counts"][fam] = w["counts"].get(fam, 0) + 1
            return
        if signal == "stop":
            self.tool_win = None                     # Claude has finished: the tools of the last seconds no longer matter
        if signal == "notification":
            text = (data.get("message") or "").lower()
            if data.get("notification_type") == "idle_prompt":
                signal = "idle_prompt"                   # Claude Code says "I finished a minute ago": noted, no alert on screen
            elif data.get("notification_type") == "permission_prompt" or "permission" in text or "permesso" in text:
                signal = "permission"
        if signal in ("stop", "idle_prompt", "permission", "session"):
            self.turn_active = False                 # finished, or waiting for you
        if signal == "prompt":
            self._bump_event("p")
        elif signal == "stop":
            self._bump_event("s")
        self.signal(signal, data)

    def on_statusline(self, body: dict) -> None:
        rl = body.get("rate_limits") or {}
        raw = json.dumps(body.get("rate_limits"), ensure_ascii=False)[:1000]
        if raw != getattr(self, "_last_sl_raw", None):
            self._last_sl_raw = raw
            log.info("status line: rate_limits=%s", raw)
        self.statusline_seen = time.time()
        if body.get("model"):
            self.usage["model"] = body["model"]
        five = rl.get("five_hour") or {}
        week = rl.get("seven_day") or {}
        f = five.get("used_percentage") if isinstance(five.get("used_percentage"), (int, float)) else None
        w = week.get("used_percentage") if isinstance(week.get("used_percentage"), (int, float)) else None
        if f is None and w is None:
            return
        self._update_usage(f, five.get("resets_at"), w, week.get("resets_at"), time.time(), "status line")

    def ingest_cache(self, r: dict) -> None:
        self._update_usage(r["five"], r["five_reset"], r["week"], r["week_reset"],
                           r.get("fetched_at") or time.time(), "~/.claude.json")

    def _update_usage(self, five, five_reset, week, week_reset, measured_at: float, source: str) -> None:
        # Two sources (status line, Claude Code's cache): keep the newest measurement.
        if measured_at < self.usage.get("measured_at", 0) - 1:
            log.debug("consumi da %s ignorati: più vecchi dell'ultimo dato", source)
            return
        key = (five, five_reset, week, week_reset, source)
        # the status line fires about once a second: log only when something changed
        (log.info if key != getattr(self, "_last_usage_key", None) else log.debug)(
            "consumi da %s: sessione=%s reset=%s settimana=%s reset=%s misurati=%s",
            source, five, five_reset, week, week_reset,
            datetime.fromtimestamp(measured_at).strftime("%H:%M:%S") if measured_at else "?")
        self._last_usage_key = key
        prev = self.usage["five"]
        if five is not None:
            self.usage["five"], self.usage["five_reset"] = float(five), five_reset
        if week is not None:
            self.usage["week"], self.usage["week_reset"] = float(week), week_reset
        self.usage["updated"] = time.time()
        self.usage["measured_at"] = measured_at
        self.usage["source"] = source
        cur = self.usage["five"]
        th = self.cfg["thresholds"]
        if cur is not None:
            self.act.note_reading(measured_at, cur)
            if self.usage_hist and measured_at - self.usage_hist[-1][0] < 30:
                self.usage_hist[-1] = (self.usage_hist[-1][0], cur)   # status line fires ~1/s
            else:
                self.usage_hist.append((measured_at, cur))
            if prev is not None:
                if prev < th["usage_high_pct"] <= cur:
                    self.signal("usage_high", {"five_hour": round(cur, 1), "soglia": th["usage_high_pct"], "fonte": source})
                if prev - cur >= 15 and cur < 10:
                    self.signal("reset", {"prima": round(prev, 1), "ora": round(cur, 1), "fonte": source})
            # "Uso intenso": a rise of the threshold between readings about 5 minutes apart
            recent = [(t, p) for t, p in self.usage_hist if 240 <= measured_at - t <= 420]
            if recent and cur - recent[-1][1] >= th["heavy_pct_per_5min"]:
                self.signal("heavy", {"in_5_min": f"+{cur - recent[-1][1]:.1f}%", "fonte": source})
        self.publish("usage", self.usage_view())

    def on_device_message(self, link: str, msg: dict) -> None:
        if "dba" in msg:                                    # an answer to the character installation
            try:
                self.device.replies.put_nowait(msg)
            except queue.Full:
                pass
            return
        if msg.get("touch"):                                # the board was touched: the app follows (and answers to the board)
            self.on_board_touch(str(msg["touch"]), str(msg.get("dir") or ""))
            return
        if isinstance(msg.get("pick"), dict):               # a choice from the board's menu (character or mode)
            self.on_board_pick(msg["pick"])
            return
        if "bat" in msg:                                    # the board's battery, every 30 s: {"bat": 78, "mv": 3912} (-1 = no battery)
            try:
                self.battery = {"pct": int(msg["bat"]), "mv": int(msg.get("mv") or 0), "at": time.time()}
            except (TypeError, ValueError):
                return
            self.publish("battery", self.battery)
            return
        if msg.get("off"):                                  # the board went to sleep (menu or app): only a touch wakes it
            log.info("scheda spenta (deep sleep)")
            self.board_off_at = time.time()
            self.publish("board_off", {"at": self.board_off_at})
            return
        if msg.get("dismiss"):
            self.alert = None
            self.signal("dismiss", {"via": link})
        elif "env" in msg:
            self.signal("board", {"via": link, "firmware": msg.get("env"), "versione": msg.get("ver")})
            self.send_state(replay=True)
        self.publish("device", self.device.status())

    def flush_tools(self, now: float | None = None) -> None:
        """Every 20 s of tool hooks becomes one animation: the most used family (no flicker between tools)."""
        now = time.time() if now is None else now
        w = self.tool_win
        if not w or now - w["start"] < TOOL_WINDOW_S:
            return
        self.tool_win = None
        fam = max(w["counts"], key=w["counts"].get)
        self.signal(fam, {"strumenti_in_20_s": dict(w["counts"])})

    def char_lines(self, ch: str | None = None) -> dict:
        """Per scene, the lines this character can say (built-in, then yours on top)."""
        from .phrases import CHAR_LINES, DEFAULT_SAY, MAX_LINE
        ch = ch or self.cfg["character"]
        out: dict = {a: [v] for a, v in DEFAULT_SAY.items()}
        try:
            from .server import _meta, set_folder
            folder = set_folder(ch)
            for a, v in ((_meta(folder) if folder else {}).get("say") or {}).items():
                out[a] = [v]
        except Exception:                                     # no pictures for it: built-in lines only
            pass
        for a, lst in CHAR_LINES.get(ch, {}).items():
            out[a] = list(lst)
        out.pop("face", None)                                 # the eyes say nothing (unless you give them lines)
        for a, lst in ((self.cfg.get("phrases") or {}).get(ch) or {}).items():
            lst = [str(x).strip()[:MAX_LINE] for x in lst if str(x).strip()]
            if lst:
                out[a] = lst
        return out

    def set_lines(self, ch: str, anim: str, lines: list | None) -> dict:
        """Your own lines for one scene of one character; an empty list (or None) goes back to the built-in ones."""
        from .phrases import MAX_LINE
        if not re.fullmatch(r"[a-z0-9_-]{1,32}", ch or "") or anim not in ANIM_IDS:
            raise ValueError("personaggio o scena sconosciuti")
        if not isinstance(self.cfg.get("phrases"), dict):
            self.cfg["phrases"] = {}
        mine = self.cfg["phrases"].setdefault(ch, {})
        lst = [str(x).strip()[:MAX_LINE] for x in (lines or []) if str(x).strip()][:12]
        if lst:
            mine[anim] = lst
        else:
            mine.pop(anim, None)
        self.cfg.save()
        return self.char_lines(ch)

    def line_for(self, anim: str) -> str | None:
        lst = self.char_lines().get(anim)
        if not lst:
            return None
        last = getattr(self, "_last_line", {})
        pick = random.choice([x for x in lst if x != last.get(anim)] or lst)
        last[anim] = pick
        self._last_line = last
        return pick

    def work_scene(self) -> str:
        """What Claude is doing in this turn, as a scene: the family of the tools used so far (reading, writing,
        commands...), or the laptop before the first tool."""
        w = self.tool_win
        if w and w["counts"]:
            fam = max(w["counts"], key=w["counts"].get)
            r = self.cfg["rules"].get(fam) or {}
            lst = [a for a in (r.get("anims") or [r.get("anim")]) if a and a not in ("none", "alert")]
            if r.get("on", True) and lst:
                return random.choice(lst)
        return "laptop"

    def _after_shot(self, now: float) -> dict:
        """After a short reaction, in Segue Claude: while Claude's turn is going the screen shows it working (never a
        walk that looks like waiting); once the turn is over, no more "working" scene."""
        lp = self.loop
        mode = self.act.effective_mode() if getattr(self, "act", None) else ""
        if mode != "pc":
            return lp
        if self.turn_active and self.last_hook_at and now - self.last_hook_at < 300:
            if not lp.get("working"):
                from .phrases import vary
                self.loop = lp = {"anim": self.work_scene(), "at": now, "why": "sta lavorando", "mn": vary("sta lavorando"),
                                  "working": True}
        elif lp.get("working"):
            from .phrases import vary
            self.loop = lp = {"anim": "walking", "at": now, "why": "in attesa del prossimo messaggio", "mn": vary("in attesa")}
        return lp

    def tick(self) -> None:
        """Called every few seconds: timers, heartbeat, alert expiry, activity."""
        now = time.time()
        self.flush_tools(now)
        s = self.shot
        if s and not s.get("done") and now >= s["at"] + s.get("shot_s", 0):
            s["done"] = True                         # a short reaction is over: the board goes back to what the page shows
            lp = self._after_shot(now)
            back = self.base_payload(replay=True)
            back["play"] = lp.get("anim") or "walking"
            if lp.get("mn"):
                back["mn"] = str(lp["mn"])[:39]
            if back["play"] == "sleep":
                back["rs"] = 1
            if not self.alert:
                self.device.send(back)
        try:
            self.act.tick()
        except Exception as e:  # never let the activity loop stop the rest
            print("activity:", e)
        th = self.cfg["thresholds"]
        if self.last_hook_at and not self.idle_fired and now - self.last_hook_at >= th["idle_min"] * 60:
            self.idle_fired = True
            self.signal("idle", {"ultimo_hook": datetime.fromtimestamp(self.last_hook_at).strftime("%H:%M")})
        d = datetime.now()
        today = d.strftime("%Y-%m-%d")
        if d.weekday() == int(th["schedule_day"]) and d.strftime("%H:%M") == th["schedule_time"] \
                and self.schedule_fired_on != today:
            self.schedule_fired_on = today
            self.signal("schedule", {"quando": d.strftime("%A %H:%M")})
        if self.alert and now - self.alert["at"] > 120:
            self.alert = None
            self.device.send(self.base_payload(replay=True) | {"x": 1})
        if now - self.device.last_sent_at > 60:
            self.send_state(replay=True)

    # ---------- the core ----------
    def _bump_event(self, code: str) -> None:
        self.event_seq += 1
        self.last_event = code

    def signal(self, sig_id: str, data: dict, forced_anim: str | None = None) -> None:
        meta = SIGNALS.get(sig_id, {"src": "hook", "it": sig_id, "tech": sig_id, "how": ""})
        rules = self.cfg["rules"]
        rule = rules.get(sig_id)
        now = time.time()
        outcome: dict
        payload = None
        if forced_anim:
            why = ("Consumi · " + str(data.get("a", "")).lower()) if sig_id == "level" else None
            outcome = {"anim": forced_anim, "origin": why, "sent": self.play(forced_anim, rest=(forced_anim == "sleep"), log=False, why=why)}
            payload = self.device.last_payload
        elif meta.get("norule"):
            outcome = {"skip": True, "why": "solo informativo"}
        elif not rule or not rule.get("on"):
            outcome = {"skip": True, "why": "regola disattivata"}
        elif rule.get("anim") == "none":
            outcome = {"skip": True, "why": "regola senza animazione"}
        elif self.act.effective_mode() in ("remote", "quiet") and rule.get("anim") != "alert":
            outcome = {"skip": True, "why": "solo registrato: in modalità " + MODE_NAMES.get(self.act.effective_mode(), "")}
        elif sig_id in self.last_fire and now - self.last_fire[sig_id] < rule.get("cool", 0):
            left = int(rule["cool"] - (now - self.last_fire[sig_id]))
            outcome = {"skip": True, "why": f"in pausa ancora {left} s"}
        elif self.shot and now < self.shot["at"] + self.shot.get("shot_s", 0) and self.shot.get("prio", 0) > PRIORITY.get(sig_id, 0):
            outcome = {"skip": True, "why": "sullo schermo c'è qualcosa di più importante"}
        else:
            self.last_fire[sig_id] = now
            self.fired[sig_id] = self.fired.get(sig_id, 0) + 1
            from .modes import rule_anims
            choices = rule_anims(rule) or [rule["anim"]]
            if len(choices) > 1:                                      # several animations for this signal: one after the other
                from .activity import Bag
                bags = self.__dict__.setdefault("_rule_bags", {})
                anim = bags.setdefault(sig_id, Bag()).pick(choices)
            else:
                anim = choices[0]
            emo, mean, _src = MEANING.get(sig_id, ("", meta["it"], ""))
            from .phrases import vary
            mean = vary(mean)                                          # different words every time for the same moment
            outcome = {"anim": anim, "origin": (emo + " " + mean).strip(), "mn": mean}
            payload = self.base_payload()
            payload["mn"] = mean[:39]
            if anim == "alert":
                payload["m"] = ALERT_TEXT.get(sig_id, meta["it"])[:40]
                self.alert = {"at": now, "m": payload["m"]}
            else:
                payload["play"] = anim
                if anim == "sleep":
                    payload["rs"] = 1
                self.playing = {"anim": anim, "at": now, "from": sig_id, "why": outcome.get("origin"), "mn": mean, "shot_s": 6,
                                "prio": PRIORITY.get(sig_id, 0)}
                self.shot = self.playing
                self.last_rule_play = now
            ok = self.device.send(payload)
            outcome["sent"] = ok
        if payload is None and sig_id in ("prompt", "stop"):
            # the board still hears about the event (its own reactions, activity)
            payload = self.base_payload()
            outcome["sent"] = self.device.send(payload)
        entry = {
            "n": next(self.seq), "t": now, "time": datetime.fromtimestamp(now).strftime("%H:%M:%S"),
            "signal": sig_id, "src": meta["src"], "it": meta["it"], "tech": meta["tech"], "how": meta["how"],
            "data": data, "outcome": outcome, "payload": payload,
        }
        with self.lock:
            self.log.appendleft(entry)
        self.publish("signal", entry)
        self.publish("fired", self.fired)

    def play(self, anim: str, rest: bool = False, log: bool = False, source: str = "activity", why: str | None = None,
             mn: str | None = None, shot_s: float | None = None) -> bool:
        """Play an animation outside the rules (the modes, the buttons). `mn` is what it means (shown on the board too);
        `shot_s` > 0 makes it a short moment, after which the screen goes back to what was playing."""
        if source == "random":
            self.pick_character()
        if source == "user":
            self.last_user_at = time.time()      # a button in the app
        from .phrases import vary
        if mn is None and anim != "black":
            mn = self.line_for(anim)                                   # a scene with no meaning of its own: what the character says
        mn = vary(mn)                                                  # different words every time for the same moment
        payload = self.base_payload(replay=True)
        payload["play"] = anim
        if mn:
            payload["mn"] = mn[:39]
        if rest:
            payload["rs"] = 1
        if source == "random" and why is None:
            why = "Random"
        if shot_s is None:
            shot_s = (12 if anim in ("sleep", "face") else 6) if source == "user" else 0       # a button: a short moment, then back
        self.playing = {"anim": anim, "at": time.time(), "from": source, "why": why, "mn": mn, "shot_s": shot_s}
        if shot_s:
            self.shot = self.playing
        else:
            self.loop = {"anim": anim, "at": self.playing["at"], "why": why, "mn": mn}
        ok = self.device.send(payload)
        self.publish("playing", {"anim": anim, "payload": payload, "sent": ok, "random": source == "random", "why": why, "mn": mn,
                                 "shot": bool(shot_s), "shot_s": shot_s,
                                 "theme": self.now_theme["id"] if self.now_theme and self.cfg["mode"] == "random_all" else None})
        return ok

    def unassigned(self) -> list:
        """Animations that no hook reaction and no usage band uses: they go to the first usage band, so none is left out."""
        used = {r.get("anim") for r in self.cfg["rules"].values() if r.get("on")}
        for b in self.act.bands:
            used.update(b.get("anims") or [])
        return [a for a, _n, _k in ANIMS if a not in ("none", "alert", "face") and a not in used]

    BOARD_CHARS = ["clawd", "robot", "cats", "dogs", "penguins", "pandas", "chiaretta"]     # the characters that are in the board's firmware
    MODES = ["auto", "pc", "remote", "quiet", "giro", "random", "random_all", "standard"]   # the order of the vertical swipe
    WAKE_S = 60

    def wake(self) -> None:
        """A touch: the next scene right away and 1 minute of scenes (every touch starts the minute again), then the mode."""
        self.wake_until = time.time() + self.WAKE_S
        self.last_user_at = time.time()
        self.act.wake_next = 0.0

    def on_board_touch(self, kind: str, direction: str = "") -> None:
        """Touch on the board. A tap shows the next scene and keeps the screen awake for a minute; a horizontal swipe changes
        the character (and wakes it); a vertical one changes the mode. The app decides and answers, so app, little window
        and board always show the same thing."""
        log.info("scheda: %s %s", kind, direction)
        if kind == "tap":
            self.wake()
        elif kind == "swipe" and direction in ("left", "right"):
            cur = self.cfg["character"] if self.cfg["character"] in self.BOARD_CHARS else "clawd"
            new = self.BOARD_CHARS[(self.BOARD_CHARS.index(cur) + (1 if direction == "right" else -1)) % len(self.BOARD_CHARS)]
            self.cfg["character"] = new
            self.now_theme = None
            self.cfg.save()
            self.publish("character", {"ch": new})
            self.send_state(replay=True)
            self.wake()
        elif kind == "swipe" and direction in ("up", "down"):
            i = self.MODES.index(self.cfg["mode"]) if self.cfg["mode"] in self.MODES else 0
            self.set_mode({"mode": self.MODES[(i + (1 if direction == "down" else -1)) % len(self.MODES)]})

    def on_board_pick(self, pick: dict) -> None:
        """The board's menu: a character or a mode chosen there. The app applies it and answers, so everything stays aligned."""
        log.info("scheda, menu: %s", pick)
        ch = str(pick.get("ch") or "")
        if ch in self.BOARD_CHARS:
            self.cfg["character"] = ch
            self.now_theme = None
            self.cfg.save()
            self.publish("character", {"ch": ch})
            self.send_state(replay=True)
        md = str(pick.get("md") or "")
        if md in self.MODES:
            self.set_mode({"mode": md})
        if "ro" in pick:                                  # turned from the board's menu: the app's button follows
            self.cfg["look"]["rotate"] = int(pick["ro"]) % 4
            self.cfg.save()
            self.publish("look", {"rotate": self.cfg["look"]["rotate"]})

    def board_gift(self) -> bool:
        """The board as new, for the gift: at its next start it shows Clawd's tutorial (the last step has the QR of
        the app), then stays on Clawd. It switches off right away; a touch turns it on."""
        return bool(self.device.send({"gift": 1}))

    def board_reboot(self) -> bool:
        """Restart the board (as if it were switched off and on): handy if something got stuck."""
        return bool(self.device.send({"reboot": 1}))

    def board_sleep(self) -> bool:
        """Turn the board off (ESP32 deep sleep, months on the battery). Only a touch on its screen wakes it."""
        return bool(self.device.send({"off": 1}))

    def no_claude_data(self) -> bool:
        """Nothing has come from Claude Code yet (no usage, no hook): the app shows Clawd at random instead of staying still."""
        u = self.usage
        return u["five"] is None and u["week"] is None and not self.last_hook_at

    def pick_character(self) -> None:
        """random_all: choose the next character (never the same twice in a row) before the animation is sent."""
        chars = self.cfg["random_chars"]
        if self.cfg["mode"] != "random_all" or not chars:
            self.now_theme = None
            return
        if not hasattr(self, "_cbag"):
            from .activity import Bag
            self._cbag = Bag()
        by_id = {c["id"]: c for c in chars}
        self.now_theme = by_id[self._cbag.pick(by_id.keys())]

    def play_black(self, why: str = "Giro") -> None:
        """A black screen (the board also turns its light off): between two animations of the Giro, and Compagnia's rest.
        The page, the little window and the board all go black."""
        payload = self.base_payload(replay=True)
        payload["play"] = "black"
        at = time.time()
        self.loop = {"anim": "black", "at": at, "why": why}
        self.playing = {"anim": "black", "at": at, "from": "black", "why": why, "shot_s": 0}
        ok = self.device.send(payload)
        self.publish("playing", {"anim": "black", "payload": payload, "sent": ok, "random": False, "why": why, "shot": False, "theme": None})

    def current(self) -> dict:
        """What the screen shows right now: a short reaction while it lasts, then the loop. The app window and the little
        window both follow this, so they never drift apart."""
        p = self.shot
        if p and time.time() < p["at"] + p["shot_s"] and p.get("anim") not in (None, "alert", "none"):
            return p
        return self.loop

    def random_pool(self) -> list:
        """The animations the random modes draw from: all of them."""
        return [a for a, _n, _k in ANIMS if a not in ("none", "alert", "face")]      # the eyes are the interlude between two

    def busy(self) -> bool:
        """Hooks come first: while one just fired (or an alert is up) the usage rotation waits."""
        now = time.time()
        return bool(self.alert) or now - self.last_rule_play < 8      # only a reaction on screen holds the rotation back, not plain hook traffic

    def activity(self) -> int:
        now = time.time()
        recent = sum(1 for t in self.hook_times if now - t < 120)
        return 0 if recent == 0 else 1 if recent < 4 else 2 if recent < 12 else 3

    def base_payload(self, replay: bool = False) -> dict:
        u = self.usage
        now = time.time()

        def mins(reset):
            if not isinstance(reset, (int, float)):
                return -1
            return max(0, int((reset - now) / 60))
        ok = u["five"] is not None or u["week"] is not None
        p: dict = {"s": round(u["five"] or 0), "sr": mins(u["five_reset"]),
                   "w": round(u["week"] or 0), "wr": mins(u["week_reset"]),
                   "acct": "pro" if u["five"] is not None or u["week"] is None else "week",
                   "ok": ok, "a": self.activity()}
        if self.event_seq:
            p["e"], p["es"] = self.last_event, self.event_seq
        if replay:
            p["rp"] = 1
        look = self.cfg["look"]
        nt = self.now_theme if self.cfg["mode"] == "random_all" else None
        pal = dict(look["palette"])
        if nt:
            pal.update(nt["palette"])
        p["th"] = "".join(pal.get(k, "000000") for k in PALETTE_KEYS)
        chr_ = nt["ch"] if nt else self.cfg["character"]
        p["ch"] = board_char(chr_)
        cb = base_char(chr_)
        if cb:
            p["cb"] = cb                    # a mascot of yours: the board plays this character's scenes where it has no GIF
        p["md"] = self.cfg["mode"]
        p["ts"] = int(now + (time.localtime(now).tm_gmtoff or 0))          # the local time, so the board knows it when alone
        p["bp"] = 1 if look.get("break_reminder", True) else 0
        p["aq"] = int(self.cfg["activity"].get("auto_quiet_min", 15) or 0)   # the board alone does the same
        # Tranquilla on battery (Bluetooth): the board runs it by itself and sleeps (deep sleep) between eyes and pauses.
        # With the USB cable it is powered: it stays awake and the app drives it as usual.
        link = self.device.active() if hasattr(self.device, "active") else None
        p["qs"] = 1 if getattr(link, "name", "") == "ble" and getattr(self, "act", None) and self.act.effective_mode() == "quiet" else 0
        p["sm"] = 1 if look.get("show_mn", True) else 0
        r = look.get("rotate", 0)
        p["ro"] = (2 if r else 0) if isinstance(r, bool) else int(r) % 4
        a = self.cfg["activity"]
        p["oh"] = "00-24" if a["start"] == a["end"] else f"{a['start'][:2]}-{a['end'][:2]}"
        p["lv"] = int(look["liveliness"])
        p["aa"] = int(look["alert_anim_s"])
        p["pm"] = 1 if look["pace_marker"] else 0
        b = self.cfg["buttons"]
        p["k1"], p["k2"], p["k3"] = b["k1"], b["k2"], b["k3"]
        return p

    def send_state(self, replay: bool = True) -> None:
        self.device.send(self.base_payload(replay=replay))
        self.publish("device", self.device.status())

    def usage_view(self) -> dict:
        u = dict(self.usage)
        u["statusline_seen"] = self.statusline_seen
        return u

    # ---------- settings from the UI ----------
    def set_rules(self, rules: dict) -> None:
        for sid, r in rules.items():
            if sid not in DEFAULT_RULES or not isinstance(r, dict):
                continue
            cur = self.cfg["rules"].setdefault(sid, dict(DEFAULT_RULES[sid]))
            if "on" in r:
                cur["on"] = bool(r["on"])
            if r.get("anim") in ANIM_IDS:
                cur["anim"] = r["anim"]
                cur.pop("anims", None)
            if isinstance(r.get("anims"), list):                   # several: they take turns (the Personalizza window)
                lst = [a for a in r["anims"] if a in ANIM_IDS and a not in ("none", "alert")][:19]
                if lst:
                    cur["anims"], cur["anim"] = lst, lst[0]
                else:
                    cur.pop("anims", None)
                    cur["anim"] = "none"
            if "cool" in r:
                try:
                    cur["cool"] = max(0, int(r["cool"]))
                except (TypeError, ValueError):
                    pass
        self.cfg.save()

    def set_look(self, look: dict) -> None:
        cur = self.cfg["look"]
        pal = look.get("palette") or {}
        for k, v in pal.items():
            v = str(v).lstrip("#").lower()
            if k in PALETTE_KEYS and len(v) == 6 and all(c in "0123456789abcdef" for c in v):
                cur["palette"][k] = v
        if re.fullmatch(r"[a-z0-9_-]{1,32}", str(look.get("ch") or "")):
            self.cfg["character"] = look["ch"]
        if "liveliness" in look:
            cur["liveliness"] = min(5, max(1, int(look["liveliness"])))
        if "alert_anim_s" in look:
            cur["alert_anim_s"] = min(120, max(0, int(look["alert_anim_s"])))
        if "rotate" in look:                     # 0-3 (a quarter turn each); old saved true/false = 2/0
            r = look["rotate"]
            cur["rotate"] = (2 if r else 0) if isinstance(r, bool) else int(r) % 4
        for k in ("pace_marker", "led_alerts", "break_reminder", "show_mn"):
            if k in look:
                cur[k] = bool(look[k])
        self.cfg.save()
        self.send_state(replay=True)

    def set_thresholds(self, th: dict) -> None:
        cur = self.cfg["thresholds"]
        for k in ("usage_high_pct", "heavy_pct_per_5min", "idle_min", "schedule_day"):
            if k in th:
                try:
                    cur[k] = int(th[k])
                except (TypeError, ValueError):
                    pass
        if isinstance(th.get("schedule_time"), str) and len(th["schedule_time"]) == 5:
            cur["schedule_time"] = th["schedule_time"]
        self.cfg.save()

    def set_buttons(self, b: dict) -> None:
        for k in ("k1", "k2", "k3"):
            if k in b:
                try:
                    self.cfg["buttons"][k] = int(b[k])
                except (TypeError, ValueError):
                    pass
        self.cfg.save()
        self.send_state(replay=True)

    def triggers(self) -> dict:
        """The legend: for every mode, each emoji with its meaning and its source (modes.legend); "standard" = the old map
        (animation -> what sets it off in Standard)."""
        from .modes import legend
        out = legend(self)
        out["standard"] = self._standard_triggers()
        return out

    def _standard_triggers(self) -> dict:
        out: dict = {}
        for sid, r in self.cfg["rules"].items():
            if r.get("on") and r.get("anim") not in (None, "none", "alert") and sid in SHORT_SIGNAL:
                out.setdefault(r["anim"], []).append("Reazioni · " + SHORT_SIGNAL[sid])
        bands = self.act.bands
        for i, b in enumerate(bands):
            for a in self.act._anims(i):
                out.setdefault(a, []).append("Consumi · " + str(b.get("name", f"fascia {i + 1}")).lower())
        out.setdefault("sleep", []).append("Consumi · fuori orario")
        out["face"] = ["Intermezzo tra un'animazione e l'altra"]
        return out

    def snapshot(self) -> dict:
        from .modes import custom_view
        with self.lock:
            log = list(self.log)[:100]
        return {
            "battery": getattr(self, "battery", None),
            "anims": [{"id": a, "it": n, "kind": k} for a, n, k in ANIMS],
            "signals": SIGNALS,
            "rules": self.cfg["rules"],
            "look": self.cfg["look"],
            "thresholds": self.cfg["thresholds"],
            "buttons": self.cfg["buttons"],
            "fired": self.fired,
            "log": log,
            "usage": self.usage_view(),
            "device": self.device.status(),
            "alert": self.alert,
            "playing": self.playing, "loop": self.loop,
            "activity": self.act.view(),
            "activity_cfg": self.cfg["activity"],
            "custom": custom_view(self.cfg),
            "triggers": self.triggers(), "modes": MODE_NAMES, "now": self.current(), "character": self.cfg["character"], "demo": self.no_claude_data(), "mode": self.cfg["mode"], "random_every_s": self.cfg["random_every_s"],
        }

    def set_mode(self, patch: dict) -> None:
        self.last_user_at = time.time()          # choosing a mode is a sign of life (ends a Tranquilla-by-itself)
        """standard = consumption, hooks and rules decide; random = any animation at random on this character;
        random_all = the same, and the page also picks the character from the ones you selected."""
        changed = False
        if patch.get("mode") in MODE_NAMES:
            changed = patch["mode"] != self.cfg["mode"]
            self.cfg["mode"] = patch["mode"]
        if isinstance(patch.get("chars"), list):
            ok = []
            for c in patch["chars"][:40]:
                if not isinstance(c, dict) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", str(c.get("id") or ""))                         or not re.fullmatch(r"[a-z0-9_-]{1,32}", str(c.get("ch") or "")):
                    continue
                pal = {k: str(v).lstrip("#").lower() for k, v in (c.get("palette") or {}).items()
                       if k in PALETTE_KEYS and re.fullmatch(r"#?[0-9a-fA-F]{6}", str(v))}
                ok.append({"id": str(c["id"]), "ch": c["ch"], "palette": pal})
            self.cfg["random_chars"] = ok
        if "every_s" in patch:
            try:
                self.cfg["random_every_s"] = min(120, max(4, int(patch["every_s"])))
            except (TypeError, ValueError):
                pass
        self.cfg.save()
        if changed:
            self.act.last_play = 0                      # the first animation of the new mode comes right away
            self.act.giro_phase, self.act.giro_next = "", 0.0
            self.now_theme = None
            self.alert = None                           # a new mode starts clean: no old alert or reaction holds it back
            self.last_rule_play = 0
            self.act.reset_mode()
            if self.cfg["mode"] == "standard":
                self.act.level = None                   # back to standard: the usage band is worked out again
        self.publish("mode", {"mode": self.cfg["mode"], "every_s": self.cfg["random_every_s"]})
        if changed:
            self.send_state(replay=True)                # the board shows the name of the new mode

    def set_activity(self, patch: dict) -> None:
        cur = self.cfg["activity"]
        for k in ("enabled", "refresh_with_claude"):
            if k in patch:
                cur[k] = bool(patch[k])
        for k, lo, hi in (("every_min", 5, 240), ("window_min", 10, 120), ("remote_scene_s", 5, 120), ("break_min", 10, 180),
                          ("auto_min", 2, 120), ("giro_anim_s", 3, 120), ("giro_black_s", 0, 60), ("random_face_s", 0, 60),
                          ("auto_quiet_min", 0, 600)):
            if k in patch:
                try:
                    cur[k] = min(hi, max(lo, int(patch[k])))
                except (TypeError, ValueError):
                    pass
        for k in ("start", "end"):
            v = patch.get(k)
            if isinstance(v, str) and len(v) == 5 and v[2] == ":":
                cur[k] = v
        if isinstance(patch.get("days"), list):
            cur["days"] = sorted({int(d) for d in patch["days"] if str(d).isdigit() and 0 <= int(d) <= 6})
        if isinstance(patch.get("claude_cmd"), str):
            cur["claude_cmd"] = patch["claude_cmd"].strip()
        bands = cur.get("bands")
        if not isinstance(bands, list) or not bands:
            from .activity import DEFAULT_BANDS
            bands = cur["bands"] = [dict(b) for b in DEFAULT_BANDS]
        for idx, conf in (patch.get("bands") or {}).items():
            if not str(idx).isdigit() or int(idx) >= len(bands) or not isinstance(conf, dict):
                continue
            dst = bands[int(idx)]
            if isinstance(conf.get("anims"), list):
                anims = [a for a in conf["anims"] if a in ANIM_IDS and a not in ("none", "alert")]
                if anims:
                    dst["anims"] = anims
            if "every_s" in conf:
                try:
                    dst["every_s"] = min(1800, max(15, int(conf["every_s"])))
                except (TypeError, ValueError):
                    pass
            if "upto" in conf and int(idx) < len(bands) - 1:    # the last band always runs to 100 %
                try:
                    lo = float(bands[int(idx) - 1]["upto"]) + 1 if int(idx) > 0 else 1
                    hi = float(bands[int(idx) + 1]["upto"]) - 1
                    dst["upto"] = min(hi, max(lo, float(conf["upto"])))
                except (TypeError, ValueError, KeyError):
                    pass
        self.cfg.save()
        self.publish("activity", self.act.view())
        self.send_state(replay=True)                    # the board gets the active hours (oh) too
