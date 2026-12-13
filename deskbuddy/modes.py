"""The new modes: what the mascot does and why, so every animation means something.

  pc      Da PC: Claude Code's hooks on this computer decide (engine.signal, the rules); between two hooks only animations
          with no meaning of their own (walking, face, laptop), then sleep.
  remote  Remota: from the rhythm of the account's usage (other machines, tmux, Remote Control). Nothing says *what* Claude
          does, only *how much*: states (calm, light, at work, flat out, rest, limit) and one-off events.
  auto    Automatica: pc while hooks arrive; remote when no hook came for 10 minutes but the usage goes up.
  quiet   Compagnia: a black screen, the eyes now and then, a pause reminder every 50 minutes.

Everything here only decides; Engine.play / play_black send it, so the page, the little window and the board show the
same thing at the same time.
"""

from __future__ import annotations

import json
import random
import time
from datetime import datetime

HIST_NAME = "usage_hist.json"          # in the app's data folder: the positive rises of the last 7 days (the adaptive edges)
WEEK = 7 * 86400

# ---------- Remota ----------
# state: (emoji, name, scenes, meaning)
REMOTE_STATES = {
    "calm": ("⛵", "Calma", ["sailing", "cloud", "lurking"], "tutto tranquillo"),
    "light": ("🔍", "Leggero", ["magnifier", "trumpet", "skateboard"], "lavoro leggero"),
    "work": ("⚽", "Al lavoro", ["soccer", "basketball", "laptop"], "al lavoro"),
    "full": ("🏎️", "A tutta", ["racing_car", "basketball", "trumpet"], "a tutta velocità"),
    "rest": ("💤", "Riposo", ["sleep"], "riposo"),
    "limit": ("👀", "Limite", ["face"], "limite raggiunto"),
}
LEVELS = ["light", "work", "full"]
# event: (animation, meaning)
REMOTE_EVENTS = {
    "first": ("jumping", "si comincia!"),
    "pause": ("waving", "pausa / ha finito"),
    "reset": ("jumping_happy", "limite azzerato"),
    "faster": ("pointing", "si accelera"),
    "hiccup": ("crab_walking", "a singhiozzo"),
    "week": ("dancing", "settimana nuova"),
    "weekend": ("dancing", "buon weekend"),
}
EVENT_S = 8
SOURCE_REMOTE = "consumi dell'account"


def percentile(vals: list, q: float) -> float:
    v = sorted(vals)
    if not v:
        return 0.0
    k = (len(v) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


class Remote:
    """The usage readings become a state (until the next reading) and, now and then, an event."""

    def __init__(self, hist_path=None):
        if hist_path is None:
            from .config import data_dir      # (late: config imports activity, which imports this)
            hist_path = data_dir() / HIST_NAME
        self.hist_path = hist_path
        self.readings: list = []        # (t, five, week, d): d = rise of the session per 10 min since the previous reading
        self.state = "calm"
        self.zero_since: float | None = None
        self.first_day = ""
        self.weekend_week = ""
        self.pending: list = []         # events to play once
        self.warn = ""                  # yellow caption: it is being used up fast
        self.rises = self._load()

    # the history of rises, for the adaptive edges
    def _load(self) -> list:
        try:
            d = json.loads(self.hist_path.read_text(encoding="utf-8"))
            return [(float(t), float(x)) for t, x in d if isinstance(t, (int, float))]
        except (OSError, ValueError, TypeError):
            return []

    def _save(self) -> None:
        try:
            self.hist_path.write_text(json.dumps(self.rises), encoding="utf-8")
        except OSError:
            pass

    def edges(self, now: float) -> tuple:
        pos = [x for t, x in self.rises if now - t <= WEEK and x > 0]
        if len(pos) >= 20:
            return percentile(pos, 1 / 3), percentile(pos, 2 / 3), "dal tuo uso degli ultimi 7 giorni"
        return 2.0, 5.0, "valori di partenza (2 e 5 punti ogni 10 min)"

    def last_d(self) -> float | None:
        return self.readings[-1][3] if self.readings else None

    def rising(self, now: float, within_s: float = 1800) -> float:
        """How much the session went up in the readings of the last `within_s` seconds (0 if it did not)."""
        rise = 0.0
        for p, r in zip(self.readings, self.readings[1:]):
            if now - r[0] <= within_s and r[1] > p[1]:
                rise += r[1] - p[1]
        return rise

    def reading(self, t: float, five: float | None, week: float | None, in_hours: bool, week_reset=None) -> None:
        """A new usage reading (at least 2 minutes after the previous one)."""
        if five is None:
            return
        prev = self.readings[-1] if self.readings else None
        if prev and t - prev[0] < 120:
            return
        events = []
        d = 0.0
        if prev:
            if prev[1] >= 50 and five < prev[1] - 15:
                events.append("reset")
            elif five > prev[1]:
                d = (five - prev[1]) * 600 / max(60.0, t - prev[0])
            if week is not None and prev[2] is not None and week < prev[2] - 20:
                events.append("week")
        self.readings.append((t, five, week, d))
        self.readings = self.readings[-50:]
        if d > 0:
            self.rises.append((t, round(d, 2)))
            self.rises = [(a, b) for a, b in self.rises if t - a <= WEEK]
            self._save()
            day = datetime.fromtimestamp(t).strftime("%Y-%m-%d")
            if day != self.first_day:
                self.first_day = day
                events.append("first")
        ds = [r[3] for r in self.readings]
        if len(ds) >= 5 and ds[-1] == 0 and ds[-2] == 0 and all(x > 0 for x in ds[-5:-2]):
            events.append("pause")
        if len(ds) >= 4:
            last4 = [x > 0 for x in ds[-4:]]
            if all(last4[i] != last4[i + 1] for i in range(3)):
                events.append("hiccup")
        old = self.state
        self.state = self._state(t, five, d, in_hours)
        if old in LEVELS and self.state in LEVELS and LEVELS.index(self.state) > LEVELS.index(old):
            events.append("faster")
        self.warn = self._warn(t, five, week, week_reset)
        for e in events:
            if e not in self.pending:
                self.pending.append(e)

    def _state(self, t: float, five: float, d: float, in_hours: bool) -> str:
        if five >= 98:
            return "limit"
        if not in_hours:
            return "rest"
        if d <= 0:
            if self.zero_since is None:
                self.zero_since = t
            return "rest" if t - self.zero_since > 3600 else "calm"
        self.zero_since = None
        lo, hi, _how = self.edges(t)
        return "light" if d < lo else "work" if d <= hi else "full"

    def recheck(self, now: float, in_hours: bool) -> None:
        """Time passes between readings too: a long quiet becomes rest, the evening becomes rest."""
        if self.state in ("limit",):
            return
        if not in_hours:
            self.state = "rest"
        elif self.state == "calm" and self.zero_since and now - self.zero_since > 3600:
            self.state = "rest"
        elif self.state == "rest" and in_hours and (self.zero_since is None or now - self.zero_since <= 3600) and self.readings:
            self.state = "calm"
        d = datetime.fromtimestamp(now)
        wk = d.strftime("%G-%V")
        if d.weekday() == 4 and d.hour >= 18 and self.weekend_week != wk:
            self.weekend_week = wk
            self.pending.append("weekend")

    @staticmethod
    def _warn(t: float, five: float, week, week_reset) -> str:
        if five >= 80:
            return "si consuma in fretta"
        if week is not None and isinstance(week_reset, (int, float)):
            elapsed = max(0.0, min(1.0, 1 - (week_reset - t) / WEEK))
            if week > 100 * elapsed + 15:
                return "si consuma in fretta"
        return ""

    def view(self, now: float) -> dict:
        lo, hi, how = self.edges(now)
        emo, name, _sc, mean = REMOTE_STATES[self.state]
        return {"state": self.state, "name": name, "emoji": emo, "meaning": mean, "d": self.last_d(), "edges": [round(lo, 2), round(hi, 2)],
                "edges_how": how, "warn": self.warn, "readings": len(self.readings)}


# ---------- Compagnia ----------
EYES_EVERY = {1: (15, 25), 2: (10, 20), 3: (6, 15), 4: (4, 10), 5: (3, 6)}     # minutes, by liveliness (lv)
EYES_S = 6
BREAK_EVERY_S = 50 * 60
BREAK_TEXT = "Pausa? Alzati e bevi un po' d'acqua"
BREAK_MN = "Pausa? Alzati e bevi acqua"      # the same, short enough for the board (32 characters)
BREAK_STEPS = [("break_start", 15), ("break_calm", 35), ("break_end", 10)]   # about a minute; each step: one of its list (custom)


class Quiet:
    def __init__(self):
        self.reset(time.time(), 3)

    lists: dict = {}                    # your own choices (custom_list), set by the caller before tick()

    def reset(self, now: float, lv: int) -> None:
        self.next_eyes = now                    # the eyes first, for a moment, then the black (not a screen that just goes off)
        self.next_break = now + getattr(self, "break_every_s", BREAK_EVERY_S)
        self.steps: list = []
        self.until = 0.0                # end of something shown for a while (eyes, a step of the pause); 0 = the black
        self.showing = ""

    @staticmethod
    def _gap(lv: int) -> float:
        a, b = EYES_EVERY.get(int(lv), EYES_EVERY[3])
        return random.uniform(a, b) * 60

    def tick(self, now: float, lv: int, in_hours: bool, breaks: bool):
        """What to show now: (anim or "black", meaning, why) when it changes, else None."""
        if self.until and now < self.until:
            return None
        if self.steps:                                     # the pause, one step after the other (about a minute)
            step, secs = self.steps.pop(0)
            anim = random.choice(self.lists.get(step) or CUSTOM_LISTS[step][1])
            self.until, self.showing = now + secs, anim
            bye = step == "break_end"
            return anim, ("Bentornato!" if bye else BREAK_MN), ("Bentornato!" if bye else BREAK_TEXT)
        if self.until:                                     # the eyes or the pause are over: back to black
            self.until = 0.0
            self.showing = "black"
            return "black", "", "Tranquilla"
        if not in_hours:                                   # at night: nothing (the touch still works)
            self.next_eyes = max(self.next_eyes, now + 60)
            self.next_break = max(self.next_break, now + 60)
            if self.showing != "black":
                self.showing = "black"
                return "black", "", "Tranquilla · notte"
            return None
        if breaks and now >= self.next_break:
            self.next_break = now + getattr(self, "break_every_s", BREAK_EVERY_S)
            self.steps = list(BREAK_STEPS)
            return self.tick(now, lv, in_hours, breaks)
        if now >= self.next_eyes:
            self.next_eyes = now + self._gap(lv)
            anim = random.choice(self.lists.get("quiet_eyes") or ["face"])
            self.until, self.showing = now + EYES_S, anim
            return anim, "ti tengo compagnia", "ti tengo compagnia"
        if self.showing != "black":
            self.showing = "black"
            return "black", "", "Tranquilla"
        return None


# ---------- Da PC: what plays between two hooks ----------
PC_FILLER = ["walking", "face", "laptop"]
PC_FILLER_S = 60
AUTO_NO_HOOK_S = 600


# ---------- your own choices (the "Personalizza" window) over the defaults above ----------
def _anim_ok(a) -> bool:
    from .engine import ANIM_IDS
    return isinstance(a, str) and a in ANIM_IDS and a not in ("none", "alert")


def scenes_for(cfg, state: str) -> list:
    mine = ((cfg.get("custom") or {}).get("remote_states") or {}).get(state)
    ok = [a for a in mine if _anim_ok(a)] if isinstance(mine, list) else []
    return ok or list(REMOTE_STATES[state][2])


def event_anims(cfg, ev: str) -> list:
    """The animations of an event: one by default, as many as you like (they take turns)."""
    mine = ((cfg.get("custom") or {}).get("remote_events") or {}).get(ev)
    if isinstance(mine, str):
        mine = [mine]
    ok = [a for a in mine if _anim_ok(a)] if isinstance(mine, list) else []
    return ok or [REMOTE_EVENTS[ev][0]]


def rule_anims(rule: dict) -> list:
    """The animations of a reaction (Segue Claude): `anims` if you chose several, else the single `anim`."""
    from .engine import ANIM_IDS
    lst = [a for a in rule.get("anims") or [] if a in ANIM_IDS and a != "none"]
    return lst or ([rule["anim"]] if rule.get("anim") not in (None, "none") else [])


def pc_filler(cfg) -> list:
    return custom_list(cfg, "pc_filler")


# lists of animations you can change, with what they are for and the default
GIRO_DEFAULT = ["walking", "crab_walking", "waving", "jumping", "jumping_happy", "pointing", "dancing", "laptop",
                "cloud", "racing_car", "trumpet", "basketball", "skateboard", "soccer", "sailing"]
ALL_SCENES = GIRO_DEFAULT + ["magnifier", "lurking", "sleep"]
CUSTOM_LISTS = {
    "pc_filler": ("Segue Claude: quando Claude non sta facendo niente", list(PC_FILLER)),
    "quiet_eyes": ("Tranquilla: quando ti tiene compagnia", ["face"]),
    "break_start": ("Tranquilla: inizio della pausa", list(GIRO_DEFAULT)),    # one at random each time
    "break_calm": ("Tranquilla: durante la pausa", ["sailing", "cloud"]),
    "break_end": ("Tranquilla: fine della pausa", ["waving"]),
    "giro": ("Giro delle animazioni", list(GIRO_DEFAULT)),
    "random": ("A caso", list(ALL_SCENES)),
    "wake": ("Dopo un tocco sulla scheda", list(GIRO_DEFAULT)),
}


def custom_list(cfg, key: str) -> list:
    mine = (cfg.get("custom") or {}).get(key)
    ok = [a for a in mine if _anim_ok(a)] if isinstance(mine, list) else []
    return ok or list(CUSTOM_LISTS[key][1])


def set_custom(cfg, patch: dict) -> dict:
    """Store what the Personalizza window sends; unknown names are dropped, empty lists mean "back to the default"."""
    cur = dict(cfg.get("custom") or {})
    if patch.get("reset"):
        cur = {}
    for key in CUSTOM_LISTS:
        if isinstance(patch.get(key), list):
            cur[key] = [a for a in patch[key] if _anim_ok(a)][:19]
    if isinstance(patch.get("remote_states"), dict):
        rs = dict(cur.get("remote_states") or {})
        for st, lst in patch["remote_states"].items():
            if st in REMOTE_STATES and isinstance(lst, list):
                rs[st] = [a for a in lst if _anim_ok(a)][:19]
        cur["remote_states"] = rs
    if isinstance(patch.get("remote_events"), dict):
        re_ = dict(cur.get("remote_events") or {})
        for ev, a in patch["remote_events"].items():
            lst = [a] if isinstance(a, str) else a if isinstance(a, list) else []
            if ev in REMOTE_EVENTS:
                re_[ev] = [x for x in lst if _anim_ok(x)][:19]
        cur["remote_events"] = re_
    cfg["custom"] = cur
    return cur


def custom_view(cfg) -> dict:
    """What the Personalizza window shows: the choices in use now, and the defaults."""
    return {**{k: custom_list(cfg, k) for k in CUSTOM_LISTS},
            "remote_states": {st: scenes_for(cfg, st) for st in REMOTE_STATES},
            "remote_events": {ev: event_anims(cfg, ev) for ev in REMOTE_EVENTS},
            "names": {"states": {k: [v[1], v[3]] for k, v in REMOTE_STATES.items()}, "events": {k: v[1] for k, v in REMOTE_EVENTS.items()}}}


def legend(engine) -> dict:
    """For every mode: each emoji with its meaning and where it comes from (Impostazioni / Reazioni, and the board's `mn`)."""
    from .engine import ANIMS, MEANING
    names = {a: n for a, n, _k in ANIMS}
    rules = engine.cfg["rules"]
    pc = []
    for sid, (emo, mean, src) in MEANING.items():
        r = rules.get(sid)
        if not r or not r.get("on"):
            continue
        for anim in rule_anims(r):
            pc.append({"anim": anim, "name": "Avviso a schermo" if anim == "alert" else names.get(anim, anim), "emoji": emo,
                       "meaning": mean, "source": src})
    pc += [{"anim": a, "name": names[a], "emoji": "", "meaning": "in attesa del prossimo hook", "source": "nessun hook in arrivo"}
           for a in pc_filler(engine.cfg)]
    remote = []
    for key, (emo, name, _scenes, mean) in REMOTE_STATES.items():
        for a in scenes_for(engine.cfg, key):
            remote.append({"anim": a, "name": names.get(a, a), "emoji": emo, "meaning": f"{mean} ({name})",
                           "source": SOURCE_REMOTE + (", nessun aumento" if key == "calm" else ", ritmo dei consumi" if key in LEVELS
                                                      else ", sessione ≥ 98 %" if key == "limit" else ", fuori orario o fermo da un'ora")})
    for key, (_a, mean) in REMOTE_EVENTS.items():
        for a in event_anims(engine.cfg, key):
            remote.append({"anim": a, "name": names.get(a, a), "emoji": "✨", "meaning": mean, "source": SOURCE_REMOTE + ", evento"})
    quiet = [{"anim": "black", "name": "Schermo spento", "emoji": "⬛", "meaning": "non ti disturbo", "source": "Tranquilla"},
             {"anim": "face", "name": names["face"], "emoji": "👀", "meaning": "ti tengo compagnia", "source": "ogni 6-15 min (vivacità)"},
             {"anim": "pointing", "name": names["pointing"], "emoji": "🚰", "meaning": BREAK_TEXT, "source": "ogni 50 min, in orario"}]
    return {"pc": pc, "remote": remote, "quiet": quiet,
            "auto": [{"anim": "", "name": "", "emoji": "🔀", "meaning": "come «Segue Claude» quando Claude Code lavora su questo PC, come «Segue i consumi» quando "
                      "da qui non arriva niente ma i consumi salgono", "source": "Automatica"}]}
