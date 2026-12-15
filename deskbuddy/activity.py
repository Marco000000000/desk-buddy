"""What the mascot does between hooks: animations follow how much you have used.

Without hooks (no prompt, tool or notification in the last seconds) the mascot rotates
through a *group* of animations that fit the account's consumption, read from the
status line or from ~/.claude.json (see usage_cache). Five bands, from fresh to nearly
at the limit; each band has its own group of similar animations and its own pace.

Hooks keep priority: a rule's animation or an alert on screen pauses the rotation.
Every `every_min` minutes inside the active hours the app can also ask Claude Code to
refresh its usage cache (`claude -p "/usage"`) so the figures include other machines.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from collections import deque
from datetime import datetime

from . import usage_cache

log = logging.getLogger("deskbuddy")
from .modes import (CUSTOM_LISTS, EVENT_S, PC_FILLER_S, REMOTE_EVENTS, REMOTE_STATES, Quiet, Remote, custom_list, event_anims, pc_filler,
                    scenes_for)

DEFAULT_BANDS = [
    # name, session % below which the band applies, animations (similar in mood), seconds between them.
    # Every animation is in at least one band or one hook reaction, so all of them show up; the first band is where
    # you will be most of the time, so it has the most and the shortest wait: it must not get boring.
    {"name": "Fresco", "upto": 25, "every_s": 15,
     "anims": ["walking", "crab_walking", "lurking", "face", "skateboard", "sailing", "soccer", "basketball", "trumpet", "magnifier"]},
    {"name": "Di buon umore", "upto": 50, "every_s": 15,
     "anims": ["waving", "jumping_happy", "dancing", "trumpet", "skateboard", "soccer", "basketball", "sailing"]},
    {"name": "Al lavoro", "upto": 75, "every_s": 15,
     "anims": ["laptop", "walking", "magnifier", "pointing", "crab_walking", "lurking"]},
    {"name": "Sotto sforzo", "upto": 90, "every_s": 15,
     "anims": ["laptop", "jumping", "racing_car", "cloud", "pointing", "dancing"]},
    {"name": "Quasi al limite", "upto": 101, "every_s": 15,
     "anims": ["lurking", "face", "sleep", "cloud"]},
]

DEFAULT_ACTIVITY = {
    "enabled": True,
    "refresh_with_claude": True,
    "claude_cmd": "",
    "every_min": 5,
    "start": "00:00",       # when the mascot is awake: start == end means all day
    "end": "00:00",
    "days": [0, 1, 2, 3, 4, 5, 6],
    "refresh_start": "07:00",   # when `claude -p "/usage"` may run (reading the file is always free)
    "refresh_end": "23:30",
    "window_min": 20,       # only for the "ritmo" figure shown in the UI
    "remote_scene_s": 10,   # "Segue i consumi": each of the state's scenes stays this long, one after the other
    "break_min": 30,        # "Tranquilla": the pause reminder every N minutes
    "auto_min": 5,         # "Automatica": minutes without Claude Code signals before following the usage
    "giro_anim_s": 5,      # "Giro delle animazioni": each animation, then
    "giro_black_s": 2,      # ...this much black (0 = none)
    "random_face_s": 0,    # "A caso": the eyes between two animations for this long (0 = no interlude)
    "auto_quiet_min": 15,   # nothing happening for this long: "Tranquilla" by itself until something happens (0 = never)
    "bands": DEFAULT_BANDS,
}

HYSTERESIS = 2.0   # % to cross a band edge by before the mascot changes mood (no flapping)


class Bag:
    """"At random" without repeats: draw from a shuffled bag; when it is empty, shuffle again (the first of a new round is
    never the last of the previous one)."""

    def __init__(self):
        self.left: list = []
        self.last = None

    def pick(self, items):
        items = list(items)
        self.left = [x for x in self.left if x in items]
        if not self.left:
            self.left = items[:]
            random.shuffle(self.left)
            if len(self.left) > 1 and self.left[0] == self.last:
                j = random.randrange(1, len(self.left))
                self.left[0], self.left[j] = self.left[j], self.left[0]
        self.last = self.left.pop(0)
        return self.last


# the board's own tour (15 s of animation, 5 s of black): every animation except the ones used when it rests
GIRO_ANIMS = ["walking", "crab_walking", "waving", "jumping", "jumping_happy", "pointing", "dancing", "laptop",
              "cloud", "racing_car", "trumpet", "basketball", "skateboard", "soccer", "sailing"]
GIRO_ANIM_S, GIRO_BLACK_S = 15.0, 5.0
WAKE_SCENE_S = 12.0                      # after a touch: a new scene every 12 s for a minute


class Activity:
    def __init__(self, engine):
        self.engine = engine
        self.cache = usage_cache.UsageCache()
        self.hist: deque = deque(maxlen=300)     # (measured_at, five %), >= SAMPLE_GAP apart; only for the rate figure
        self.level: int | str | None = None      # band index, "off" outside the active hours, None before any data
        self.rate15: float | None = None
        self.next_refresh = 0.0
        self.last_read_check = 0.0
        self.refreshing = False
        self.last_refresh: dict | None = None
        self.last_play = 0.0
        self.rot = 0
        self.last_random: str | None = None
        self.rbag, self.gbag = Bag(), Bag()
        self.bags: dict = {}
        self.giro_phase, self.giro_next = "", 0.0
        self.face_at = 0.0                       # when the eyes (the interlude between two animations) come on
        # the new modes (deskbuddy/modes.py)
        self.remote = Remote()
        self.quiet = Quiet()
        self.sub = "pc"                          # Automatica: which of the two it is following now, and why
        self.sub_since = time.time()
        self.auto_reason = "Segue Claude: in attesa di segnali o consumi"
        self.auto_quiet = False                       # resting in Tranquilla by itself (nothing happened for a while)
        self.started_at = time.time()
        self._usage_sig, self.usage_seen_at = None, 0.0
        self.wake_next, self.waking, self.wbag = 0.0, False, Bag()
        self.pc_next, self.pc_bag = 0.0, Bag()
        self.r_next, self.r_phase, self.r_shown = 0.0, "", None
        self.r_bags: dict = {}

    @property
    def cfg(self) -> dict:
        return self.engine.cfg["activity"]

    @property
    def bands(self) -> list:
        b = self.cfg.get("bands")
        return b if isinstance(b, list) and b else DEFAULT_BANDS

    def band_name(self, lvl) -> str:
        if lvl == "off":
            return "Fuori orario"
        if isinstance(lvl, int) and 0 <= lvl < len(self.bands):
            return str(self.bands[lvl].get("name", f"Fascia {lvl + 1}"))
        return "In attesa di dati"

    # ---------- schedule ----------
    def in_hours(self, now: datetime | None = None) -> bool:
        d = now or datetime.now()
        if d.weekday() not in self.cfg["days"]:
            return False
        hm = d.strftime("%H:%M")
        start, end = self.cfg["start"], self.cfg["end"]
        if start == end:          # same time twice = all day
            return True
        return start <= hm < end if start <= end else (hm >= start or hm < end)

    def refresh_window(self, now: datetime | None = None) -> bool:
        """`claude -p "/usage"` only runs by day; at night the cache file is still read, for free."""
        hm = (now or datetime.now()).strftime("%H:%M")
        a, b = self.cfg.get("refresh_start", "07:00"), self.cfg.get("refresh_end", "23:30")
        if a == b:
            return True
        return a <= hm < b if a <= b else (hm >= a or hm < b)

    # ---------- readings ----------
    def note_reading(self, measured_at: float, five: float | None) -> None:
        if five is None:
            return
        # The status line reports about once a second: one sample per 30 s is plenty for the rate.
        if self.hist and measured_at - self.hist[-1][0] < 30:
            self.hist[-1] = (self.hist[-1][0], five)
            return
        self.hist.append((measured_at, five))
        self.compute_rate()
        u = self.engine.usage
        self.remote.reading(measured_at, five, u.get("week"), self.in_hours(), u.get("week_reset"))

    def compute_rate(self) -> None:
        """% rise per 15 minutes, shown in the UI. It no longer decides the animations."""
        if not self.hist:
            self.rate15 = None
            return
        t_last, p_last = self.hist[-1]
        win = self.cfg.get("window_min", 20) * 60
        base = next(((t, p) for t, p in reversed(self.hist) if t_last - t >= win), self.hist[0])
        span_min = (t_last - base[0]) / 60
        if span_min < 4:
            self.rate15 = None
            return
        rise = p_last - base[1]
        if rise < 0:              # the window reset in between
            rise = p_last
        self.rate15 = rise * 15 / span_min

    def effective_pct(self) -> float | None:
        """Session % (5 h); a nearly full week counts as nearly at the limit."""
        u = self.engine.usage
        five, week = u.get("five"), u.get("week")
        if five is None and week is None:
            return None
        pct = five if five is not None else week
        if week is not None and week >= 90:
            pct = max(pct, 90.0)
        return pct

    def band_index(self, pct: float) -> int:
        for i, b in enumerate(self.bands):
            if pct < float(b.get("upto", 101)):
                return i
        return len(self.bands) - 1

    def compute_level(self) -> int | None:
        pct = self.effective_pct()
        if pct is None:
            return None
        idx = self.band_index(pct)
        cur = self.level
        if isinstance(cur, int) and cur != idx and cur < len(self.bands):
            # stay in the current band while within HYSTERESIS of its edge
            lo = float(self.bands[cur - 1].get("upto", 0)) if cur > 0 else -1e9
            hi = float(self.bands[cur].get("upto", 101))
            if lo - HYSTERESIS <= pct < hi + HYSTERESIS:
                return cur
        return idx

    def stale(self) -> bool:
        if not self.hist:
            return True
        return time.time() - self.hist[-1][0] > (self.cfg["every_min"] * 2 + 5) * 60

    # ---------- refresh ----------
    def refresh_now(self, reason: str = "programmato") -> None:
        if self.refreshing:
            return
        self.refreshing = True
        self.next_refresh = time.time() + self.cfg["every_min"] * 60

        def run():
            before = self.cache.last
            res = usage_cache.refresh(self.cfg.get("claude_cmd") or "")
            self.cache.force_reread()
            reading = self.cache.read()
            after = reading or self.cache.last
            res.update({
                "at": time.time(), "reason": reason,
                "before": before and {"five": before["five"], "week": before["week"], "fetched_at": before["fetched_at"]},
                "after": after and {"five": after["five"], "week": after["week"], "fetched_at": after["fetched_at"]},
                "updated": bool(reading),
                "cache_error": self.cache.error,
            })
            self.last_refresh = res
            if reading:
                self.engine.ingest_cache(reading)
            self.engine.signal("usage_read", {
                "fonte": "claude -p \"/usage\" + ~/.claude.json",
                "esito": "ok" if res["ok"] else "errore",
                "secondi": res["seconds"],
                "dato_nuovo": bool(reading),
                **({"errore": res["error"]} if res.get("error") else {}),
                **({"nota": self.cache.error} if self.cache.error else {}),
            })
            self.refreshing = False
            self.engine.publish("activity", self.view())
        threading.Thread(target=run, daemon=True).start()

    # ---------- the loop ----------
    def tick(self) -> None:
        now = time.time()
        # Claude Code refreshes the cache by itself while a session runs: pick that up for free.
        # Reading a file is cheap, so do it always: the limits must show even outside the
        # active hours or with the activity feature off (only the animations are gated).
        if now - self.last_read_check > 30:
            self.last_read_check = now
            reading = self.cache.read()
            if reading:
                self.engine.ingest_cache(reading)
        mode = self.engine.cfg.get("mode", "auto")
        if self._rest_by_itself(now, mode):  # forgotten on: Tranquilla by itself, so the board's battery lasts
            return
        if now < self.engine.wake_until:     # the board was touched: a minute of scenes, whatever the mode
            self._wake_tick(now)
            return
        if self.waking:
            self.waking = False
            self.reset_mode()                # the minute is over: the mode starts again from where it should be
        if mode in ("auto", "pc", "remote", "quiet"):
            self._new_mode_tick(now, mode)
            return
        if mode == "giro":
            self._giro_tick(now)
            return
        if mode != "standard" or self.engine.no_claude_data():
            self._random_tick(now)          # random modes: the usage bands and the hours do not apply
            return
        if not self.cfg["enabled"]:
            return
        if not self.in_hours():
            if self.level != "off":
                self._set_level("off")
            return
        if self.level == "off":
            self.level = None
            self.next_refresh = 0
        if self.cfg["refresh_with_claude"] and now >= self.next_refresh and self.refresh_window():
            self.refresh_now()
        lvl = self.compute_level()
        if lvl is not None and lvl != self.level:
            self._set_level(lvl)
        self._rotate(now)

    def _rest_by_itself(self, now: float, mode: str) -> bool:
        """Nothing for `auto_quiet_min` minutes (no Claude Code, no usage going up, nobody touching the board or the app):
        the screen goes to Tranquilla by itself; the first sign of life brings the chosen mode back."""
        e = self.engine
        u = e.usage
        sig = (u.get("five"), u.get("week"))
        if sig != self._usage_sig:
            if self._usage_sig is not None:
                self.usage_seen_at = now
            self._usage_sig = sig
        mins = int(self.cfg.get("auto_quiet_min", 15) or 0)
        last = max(e.last_hook_at or 0, getattr(e, "last_user_at", 0), self.usage_seen_at, self.started_at, e.wake_until)
        rest = mins > 0 and mode != "quiet" and now - last >= mins * 60
        if rest and not self.auto_quiet:
            self.auto_quiet = True
            self.quiet.reset(now, int(e.cfg["look"]["liveliness"]))
            log.info("Tranquilla da sola: niente da %d min", mins)
            e.publish("activity", self.view())
        elif not rest and self.auto_quiet:
            self.auto_quiet = False
            self.reset_mode()
            log.info("Tranquilla da sola: finita, si torna a %s", mode)
            e.publish("activity", self.view())
        if self.auto_quiet:
            self._quiet_tick(now)
        return self.auto_quiet

    # ---------- the new modes ----------
    def effective_mode(self) -> str:
        """The mode that decides right now: Automatica follows Da PC or Remota; anything rests in Tranquilla when forgotten."""
        if self.auto_quiet:
            return "quiet"
        mode = self.engine.cfg.get("mode", "auto")
        return self.sub if mode == "auto" else mode

    def reset_mode(self) -> None:
        now = time.time()
        self.last_play = 0
        self.face_at = 0.0
        self.pc_next = 0.0
        self.r_next, self.r_phase, self.r_shown = 0.0, "", None
        self.quiet.reset(now, int(self.engine.cfg["look"]["liveliness"]))

    def _wake_tick(self, now: float) -> None:
        self.waking = True
        if now < self.wake_next or self.engine.alert:
            return
        self.wake_next = now + WAKE_SCENE_S
        pick = self.wbag.pick(custom_list(self.engine.cfg, "wake"))
        self.engine.play(pick, why="un minuto di scene")

    def _new_mode_tick(self, now: float, mode: str) -> None:
        e = self.engine
        if self.cfg["refresh_with_claude"] and mode != "quiet" and now >= self.next_refresh and self.refresh_window():
            self.refresh_now()               # the readings are what Remota (and Automatica) live on
        if mode == "auto":
            if e.no_claude_data():
                self._random_tick(now)       # nothing from Claude Code yet: Clawd at random, not a still screen
                return
            self._auto_decide(now)
        eff = self.effective_mode()
        if eff == "quiet":
            self._quiet_tick(now)
        elif eff == "remote":
            self._remote_tick(now)
        else:
            if mode == "pc" and e.no_claude_data():
                self._random_tick(now)
                return
            self._pc_tick(now, pure=(mode == "pc"))

    def _auto_decide(self, now: float) -> None:
        e, r = self.engine, self.remote
        quiet_for = now - e.last_hook_at if e.last_hook_at else None
        if self.sub == "remote":
            if e.last_hook_at and e.last_hook_at > self.sub_since:       # the first hook brings it back to the PC
                self._switch("pc", "Segue Claude: Claude Code si è fatto sentire su questo PC", now)
            else:
                rise = r.rising(now, 3600)
                mins = int((quiet_for or (now - self.sub_since)) / 60)
                self.auto_reason = f"Segue i consumi: niente da Claude Code su questo PC da {mins} min, consumi +{rise:.0f} %"
            return
        rise = r.rising(now, 1800)
        no_hook_s = int(self.cfg.get("auto_min", 10)) * 60
        if (quiet_for is None or quiet_for >= no_hook_s) and rise >= 1:
            mins = int((quiet_for or no_hook_s) / 60)
            self._switch("remote", f"Segue i consumi: niente da Claude Code su questo PC da {mins} min, consumi +{rise:.0f} %", now)
        elif quiet_for is not None and quiet_for < no_hook_s:
            self.auto_reason = f"Segue Claude: ultimo segnale {max(0, int(quiet_for / 60))} min fa"
        else:
            self.auto_reason = "Segue Claude: nessun segnale e consumi fermi"

    def _switch(self, sub: str, reason: str, now: float) -> None:
        self.sub, self.sub_since, self.auto_reason = sub, now, reason
        self.reset_mode()
        self.engine.publish("activity", self.view())

    def _pc_tick(self, now: float, pure: bool) -> None:
        """Between hooks only the animations that mean nothing of their own; after `idle_min` minutes, sleep."""
        e = self.engine
        r = self.remote
        if pure and e.last_hook_at and now - e.last_hook_at >= int(self.cfg.get("auto_min", 10)) * 60 and r.rising(now, 1800) >= 1:
            e.signal("remote", {"consumi_in_30_min": f"+{r.rising(now, 1800):.0f}%"})
        if e.busy() or e.alert or now < self.pc_next:
            return
        idle_min = int(e.cfg["thresholds"]["idle_min"])
        if e.last_hook_at and now - e.last_hook_at >= idle_min * 60:
            if e.loop.get("anim") != "sleep":
                e.play("sleep", rest=True, why="💤 nessuna attività", mn=f"mi riposo: niente da {idle_min} min")
            self.pc_next = now + PC_FILLER_S
            return
        self.pc_next = now + PC_FILLER_S
        pick = self.pc_bag.pick(pc_filler(e.cfg))
        # between two hooks: if Claude's turn is still going it is working (not "waiting": that would contradict the scene)
        working = getattr(e, "turn_active", False) and e.last_hook_at and now - e.last_hook_at < 300
        if working:                                                    # working: what it is doing, not a random walk
            e.play(e.work_scene(), why="sta lavorando (fra un'azione e l'altra)", mn="sta lavorando")
            e.loop["working"] = True
        else:
            e.play(pick, why="in attesa del prossimo messaggio", mn="in attesa")

    def _remote_tick(self, now: float) -> None:
        e, r = self.engine, self.remote
        r.recheck(now, self.in_hours())
        if e.busy() or e.alert:
            return
        st = r.state
        if now < self.r_next and st == self.r_shown and not (r.pending and self.r_phase != "event"):
            return
        emo, name, _sc, mean = REMOTE_STATES[st]
        scenes = scenes_for(e.cfg, st)
        if r.pending and self.r_phase != "event":                   # an event: once, then back to the state
            ev = r.pending.pop(0)
            ev_mean = REMOTE_EVENTS[ev][1]
            anim = self.r_bags.setdefault("ev:" + ev, Bag()).pick(event_anims(e.cfg, ev))
            self.r_phase, self.r_next = "event", now + EVENT_S
            e.play(anim, why="✨ " + ev_mean, mn=ev_mean)
            return
        if st in ("rest", "limit") and len(scenes) == 1:                 # one scene: it just stays on
            if self.r_shown != st or self.r_phase != "state" or now >= self.r_next:
                mn = mean
                if st == "limit":
                    rs = e.usage.get("five_reset")
                    if isinstance(rs, (int, float)):
                        mn = f"al limite, riparto alle {datetime.fromtimestamp(rs).strftime('%H:%M')}"
                e.play(scenes[0], rest=(st == "rest"), why=f"{emo} {mn}", mn=mn)
                self.r_phase, self.r_next, self.r_shown = "state", now + 300, st
            return
        # the state's scenes one after the other (none twice in a row), `remote_scene_s` each: all of them in about a minute
        pick = self.r_bags.setdefault(st, Bag()).pick(scenes)
        self.r_phase, self.r_shown = "scene", st
        self.r_next = now + max(5, int(self.cfg.get("remote_scene_s", 20)))
        e.play(pick, why=f"{emo} {mean}", mn=mean)

    def _quiet_tick(self, now: float) -> None:
        e = self.engine
        if e.alert:
            return
        self.quiet.break_every_s = max(5, int(self.cfg.get("break_min", 50))) * 60
        self.quiet.lists = {k: custom_list(e.cfg, k) for k in ("quiet_eyes", "break_start", "break_calm", "break_end")}
        res = self.quiet.tick(now, int(e.cfg["look"]["liveliness"]), self.in_hours(), bool(e.cfg["look"].get("break_reminder", True)))
        if not res:
            return
        anim, mn, why = res
        if anim == "black":
            e.play_black(why)
        else:
            e.play(anim, why=why, mn=mn)

    FACE_S = 15.0                                    # the eyes stay on for 15 seconds between two animations, always

    def _interlude(self, now: float) -> bool:
        """Between one animation and the next the eyes come on for a moment."""
        if not self.face_at or now < self.face_at:
            return False
        self.face_at = 0.0
        if self.engine.alert or self.engine.busy():
            return False
        self.engine.play("face", why="Intermezzo", source="interlude")
        return True

    def _giro_tick(self, now: float) -> None:
        """Mode "Giro", the same tour the board does on its own: 15 s of an animation, 5 s of black, the next one..."""
        e = self.engine
        if now < self.giro_next:
            return
        if e.alert or e.busy():
            self.giro_next = now + 1
            return
        if self.giro_phase != "anim":
            pick = self.gbag.pick(custom_list(e.cfg, "giro"))
            self.giro_phase, self.giro_next = "anim", now + max(3, int(self.cfg.get("giro_anim_s", GIRO_ANIM_S)))
            e.play(pick, source="giro", why="Giro")
        else:
            black = int(self.cfg.get("giro_black_s", GIRO_BLACK_S))
            if black <= 0:                                   # no black: straight to the next one
                self.giro_phase, self.giro_next = "black", now
                return
            self.giro_phase, self.giro_next = "black", now + black
            e.play_black()

    def _random_tick(self, now: float) -> None:
        every = max(4, int(self.engine.cfg.get("random_every_s", 10)))
        face_s = max(0, int(self.cfg.get("random_face_s", self.FACE_S)))    # 0 = no eyes between two animations
        e = self.engine
        if face_s and self._interlude(now):
            return
        # a real reaction (a rule's animation, an alert) is left to finish; plain hook traffic does not hold it back
        if now - self.last_play < every + face_s or (e.alert and now - e.alert["at"] < 20) or now - e.last_rule_play < 8:
            return
        pool = custom_list(self.engine.cfg, "random")
        anim = self.rbag.pick(pool)
        self.last_random, self.last_play = anim, now
        self.face_at = now + every if face_s else 0.0         # the animation plays for `every` seconds, then the eyes
        self.engine.play(anim, rest=(anim == "sleep"), source="random")

    def _set_level(self, lvl) -> None:
        prev = self.level
        self.level = lvl
        self.rot = 0
        self.last_play = 0
        if lvl == "off":
            self.engine.play("sleep", rest=True)
        pct = self.effective_pct()
        data = {"da": self.band_name(prev) if prev is not None else "—", "a": self.band_name(lvl)}
        if pct is not None and lvl != "off":
            data["sessione"] = f"{pct:.0f}%"
        self.engine.signal("level", data, forced_anim=self._anims(lvl)[0] if lvl != "off" else "sleep")
        self.last_play = time.time()
        self.engine.publish("activity", self.view())

    def _anims(self, lvl) -> list[str]:
        if lvl == "off" or lvl is None or not isinstance(lvl, int) or lvl >= len(self.bands):
            return ["sleep"] if lvl == "off" else ["walking"]
        anims = [x for x in (self.bands[lvl].get("anims") or ["walking"]) if x != "face"] or ["walking"]      # the eyes are the interlude, not a pick
        if lvl == 0:                                      # what no band and no reaction uses goes where you will be most: nothing is left out
            anims += [x for x in self.engine.unassigned() if x not in anims]
        return anims

    def _rotate(self, now: float) -> None:
        lvl = self.level if self.level is not None else 1     # no data yet: a mild mood
        if lvl == "off":
            return
        band = self.bands[lvl] if isinstance(lvl, int) and lvl < len(self.bands) else {}
        every = max(15, int(band.get("every_s", 60)))
        if self._interlude(now):
            return
        if now - self.last_play < every + self.FACE_S:
            return
        if self.engine.busy():
            return  # a hook's reaction or an alert is on screen: hooks come first
        anims = self._anims(lvl)
        pick = self.bags.setdefault(lvl, Bag()).pick(anims)       # all of them once, in a new order each round
        self.last_random = pick
        self.last_play = now
        self.face_at = now + every
        self.engine.play(pick, rest=(pick == "sleep"), why="Consumi · " + self.band_name(lvl).lower())

    def view(self) -> dict:
        last = self.cache.last
        return {
            "enabled": self.cfg["enabled"],
            "in_hours": self.in_hours(),
            "level": self.level, "level_name": self.band_name(self.level),
            "pct": self.effective_pct(),
            "rate15": self.rate15,
            "stale": self.stale(),
            "path": str(self.cache.path),
            "error": self.cache.error,
            "fetched_at": last and last.get("fetched_at"),
            "next_refresh": self.next_refresh if self.cfg["refresh_with_claude"] else None,
            "refreshing": self.refreshing,
            "last_refresh": self.last_refresh,
            "claude_found": bool(self.cfg.get("claude_cmd") or usage_cache.find_claude()),
            "history": list(self.hist)[-12:],
            "mode": self.engine.cfg.get("mode"), "effective": self.effective_mode(),
            "auto_reason": ("Tranquilla da sola: non succede niente da " + str(int(self.cfg.get("auto_quiet_min", 15))) + " min"
                            if self.auto_quiet else self.auto_reason if self.engine.cfg.get("mode") == "auto" else ""),
            "auto_quiet": self.auto_quiet,
            "remote": self.remote.view(time.time()),
        }
