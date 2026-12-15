"""Where Desk Buddy keeps its settings, and their defaults."""

from __future__ import annotations

import copy
import json
import os
import sys
import threading
from pathlib import Path

from .activity import DEFAULT_ACTIVITY

APP_NAME = "DeskBuddy"
PORT = 47321  # local web UI and the endpoint hooks/status line post to


def data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    d = base / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


CONFIG_PATH = data_dir() / "config.json"

# Signals the engine knows. Rules are keyed by these ids.
DEFAULT_RULES = {
    "prompt":       {"on": True,  "anim": "pointing",      "cool": 20},     # you send a message
    "stop":         {"on": True,  "anim": "waving",        "cool": 30},     # Claude finishes
    # Claude uses a tool: one family per kind of tool (from tool_name only), the most frequent of a 20 s window wins
    "tool_read":    {"on": True,  "anim": "magnifier",     "cool": 45},
    "tool_edit":    {"on": True,  "anim": "trumpet",       "cool": 45},
    "tool_bash":    {"on": True,  "anim": "basketball",    "cool": 45},
    "tool_web":     {"on": True,  "anim": "sailing",       "cool": 45},
    "tool_agent":   {"on": True,  "anim": "soccer",        "cool": 45},
    "tool_other":   {"on": True,  "anim": "laptop",        "cool": 45},
    "compact":      {"on": True,  "anim": "skateboard",    "cool": 60},     # PreCompact
    "idle_prompt":  {"on": True,  "anim": "crab_walking",  "cool": 60},     # finished and waiting for you (no alert)
    "remote":       {"on": True,  "anim": "lurking",       "cool": 600},    # usage goes up, no hook here: someone uses Claude elsewhere
    "permission":   {"on": True,  "anim": "alert",         "cool": 0},
    "notification": {"on": True,  "anim": "alert",         "cool": 60},
    "session":      {"on": True,  "anim": "jumping",       "cool": 60},
    "usage_high":   {"on": True,  "anim": "cloud",         "cool": 900},
    "reset":        {"on": True,  "anim": "jumping_happy", "cool": 0},
    "heavy":        {"on": True,  "anim": "racing_car",    "cool": 300},
    "idle":         {"on": True,  "anim": "sleep",         "cool": 600},
    "schedule":     {"on": True,  "anim": "dancing",       "cool": 0},
}
ASSIGN_VERSION = 5          # bump it to replace everyone's reactions and usage bands with the new defaults once

# Firmware palette order (docs/protocol.md, `th`): background, cards, text,
# secondary text, accent, green, amber, red, bar track, mascot, face eyes.
PALETTE_KEYS = ["bg", "cards", "text", "text2", "accent", "green", "amber",
                "red", "track", "mascot", "eyes"]
DEFAULT_PALETTE = {
    "bg": "000000", "cards": "1f1f1e", "text": "faf9f5", "text2": "b0aea5",
    "accent": "d97757", "green": "788c5d", "amber": "d97757", "red": "c0392b",
    "track": "2a2a28", "mascot": "d97757", "eyes": "141413",
}

DEFAULTS = {
    "rules": DEFAULT_RULES,
    "look": {
        "palette": DEFAULT_PALETTE,
        "liveliness": 5,        # lv: 1..5
        "alert_anim_s": 30,     # aa: 0, 10, 30, 120
        "pace_marker": False,   # pm
        "led_alerts": True,     # future firmware field
        "break_reminder": True, # bp: Compagnia reminds you of a pause every 50 minutes
        "show_mn": True,        # sm: the line under the character on the board (what it means)
        "rotate": 0,            # ro: the board's screen, a quarter turn at a time: 0 flat, 1 upright, 2 upside down, 3 upright the other way
    },
    "thresholds": {
        "usage_high_pct": 80,
        "heavy_pct_per_5min": 3,
        "idle_min": 10,
        "schedule_day": 4,      # 0 = Monday ... 4 = Friday
        "schedule_time": "18:00",
    },
    "buttons": {"k1": 1, "k2": 2, "k3": 6},
    "device": {"mode": "off", "port": "", "ble_address": ""},
    "phrases": {},                       # your own lines: {character: {scene: [line, ...]}}  # off until a board is plugged in
    "mode": "auto",               # auto | pc | remote | quiet; old ones: standard | random | random_all | giro
    "character": "clawd",         # the character the board shows (its animation pack: clawd, cats, … or a mascot id)
    "random_chars": [],           # random_all: [{"id": theme, "ch": character, "palette": {...}}]
    "random_every_s": 5,         # seconds between animations in the random modes
    "custom": {},                 # your own choices (Personalizza): pc_filler [...], remote_states {state: [...]}, remote_events {event: anim}
    "activity": DEFAULT_ACTIVITY,
    "wrapped_statusline": None,   # the user's own status line, kept while ours is installed
}


class Config:
    """JSON config with defaults filled in; thread-safe save."""

    def __init__(self, path: Path = CONFIG_PATH):
        self.path = path
        self._lock = threading.Lock()
        self.data = copy.deepcopy(DEFAULTS)
        if path.exists():
            try:
                stored = json.loads(path.read_text(encoding="utf-8"))
                _merge(self.data, stored)
            except (OSError, ValueError):
                pass
        for k in ("levels", "thresholds"):          # old activity levels, replaced by the usage bands
            self.data["activity"].pop(k, None)

    def save(self) -> None:
        with self._lock:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def get(self, key, default=None):
        return self.data.get(key, default)


def _merge(base: dict, over: dict) -> None:
    for k, v in over.items():
        if k in base and isinstance(base[k], dict) and isinstance(v, dict):
            _merge(base[k], v)
        else:
            base[k] = v
