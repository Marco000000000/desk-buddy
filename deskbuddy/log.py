"""Diagnostic log: %APPDATA%\\DeskBuddy\\deskbuddy.log (rotating, ~3 MB max).

Never logs prompt text or credentials. Account ids are shortened.
"""

from __future__ import annotations

import json
import logging
import logging.handlers
from collections import deque

from .config import data_dir

LOG_PATH = data_dir() / "deskbuddy.log"
_tail: deque = deque(maxlen=400)


class _TailHandler(logging.Handler):
    def emit(self, record):
        try:
            _tail.append(self.format(record))
        except Exception:
            pass


def setup() -> logging.Logger:
    log = logging.getLogger("deskbuddy")
    if log.handlers:
        return log
    # INFO: the status line reports about once a second and is logged at DEBUG; keep it out of the file
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)-5s %(message)s", "%Y-%m-%d %H:%M:%S")
    fh = logging.handlers.RotatingFileHandler(LOG_PATH, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    fh.setFormatter(fmt)
    th = _TailHandler()
    th.setFormatter(fmt)
    log.addHandler(fh)
    log.addHandler(th)
    return log


def tail(n: int = 200) -> list[str]:
    return list(_tail)[-n:]


def short_id(v) -> str:
    s = str(v or "")
    return s[:4] + "…" if len(s) > 6 else s


def safe_json(obj, limit: int = 2000) -> str:
    """JSON for the log, with account ids shortened and long text cut."""
    def clean(o):
        if isinstance(o, dict):
            return {k: (short_id(v) if "uuid" in k.lower() or k.lower() in ("email", "emailaddress") else clean(v))
                    for k, v in o.items()}
        if isinstance(o, list):
            return [clean(x) for x in o]
        return o
    try:
        s = json.dumps(clean(obj), ensure_ascii=False)
    except (TypeError, ValueError):
        s = repr(obj)
    return s if len(s) <= limit else s[:limit] + "…"


log = setup()
