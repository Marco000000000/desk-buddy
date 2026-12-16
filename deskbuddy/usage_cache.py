"""Read the usage figures Claude Code caches in ~/.claude.json.

Claude Code keeps the result of its own usage check under the top-level key
`cachedUsageUtilization` of its config file (`$CLAUDE_CONFIG_DIR/.claude.json`
or `~/.claude.json`). The key is not documented and two shapes are seen in the
wild, so the parser accepts both:

  {"fetchedAtMs": ..., "accountUuid": "...",
   "utilization": {"five_hour": {"utilization": 5, "resets_at": "2026-11-04T15:20:00+00:00"},
                   "seven_day": {...}}}

  {"fetchedAtMs": ..., "accountUuid": "...",
   "utilization": {"limits": [{"kind": "session", "percent": 5, "resets_at": ...},
                              {"kind": "weekly_all", ...}, {"kind": "weekly_scoped", ...}]}}

Only that key is read; credentials and everything else in the file are
ignored. Optionally the app asks Claude Code to refresh the cache by running
`claude -p "/usage"` (see `refresh()`).
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

log = logging.getLogger("deskbuddy")


def _short(v) -> str:
    s = str(v or "")
    return s[:4] + "…" if len(s) > 6 else s


def claude_json_path() -> Path:
    cfg_dir = os.environ.get("CLAUDE_CONFIG_DIR")
    if cfg_dir:
        return Path(cfg_dir) / ".claude.json"
    return Path.home() / ".claude.json"


def _epoch(v) -> float | None:
    """ISO string, epoch seconds or epoch ms -> epoch seconds."""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v) / 1000.0 if v > 1e11 else float(v)
    if isinstance(v, str):
        s = v.strip().replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(s).timestamp()
        except ValueError:
            try:
                return _epoch(float(s))
            except ValueError:
                return None
    return None


def _pct(v) -> float | None:
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.rstrip("%"))
        except ValueError:
            return None
    return None


def _window(obj) -> dict | None:
    if not isinstance(obj, dict):
        return None
    pct = None
    for k in ("utilization", "percent", "used_percentage", "used_percent"):
        if k in obj:
            pct = _pct(obj[k])
            break
    if pct is None:
        return None
    reset = None
    for k in ("resets_at", "resetsAt", "reset_at"):
        if k in obj:
            reset = _epoch(obj[k])
            break
    return {"pct": pct, "resets_at": reset}


def parse(cache: dict) -> dict:
    """Normalise either shape to {five, five_reset, week, week_reset, fetched_at, account}."""
    out = {"five": None, "five_reset": None, "week": None, "week_reset": None,
           "fetched_at": _epoch(cache.get("fetchedAtMs") or cache.get("fetchedAt")),
           "account": cache.get("accountUuid")}
    util = cache.get("utilization", cache)
    if not isinstance(util, dict):
        return out
    five = _window(util.get("five_hour"))
    week = _window(util.get("seven_day"))
    limits = util.get("limits")
    if isinstance(limits, list):
        for lim in limits:
            if not isinstance(lim, dict):
                continue
            kind = str(lim.get("kind", "")).lower()
            w = _window(lim)
            if not w:
                continue
            if kind in ("session", "five_hour") and five is None:
                five = w
            elif kind in ("weekly_all", "seven_day", "weekly") and week is None:
                week = w
    if five:
        out["five"], out["five_reset"] = five["pct"], five["resets_at"]
    if week:
        out["week"], out["week_reset"] = week["pct"], week["resets_at"]
    return out


class UsageCache:
    """Reads the cache when the file changes; remembers the last good reading."""

    def __init__(self):
        self.path = claude_json_path()
        self._mtime = 0.0
        self.last: dict | None = None
        self._error = ""
        self.account_ok = True

    @property
    def error(self) -> str:
        return self._error

    @error.setter
    def error(self, msg: str) -> None:
        if msg and msg != self._error:
            log.warning("cache: %s", msg)
        self._error = msg

    def read(self) -> dict | None:
        """Return a new reading if the file changed and holds one, else None."""
        try:
            st = self.path.stat()
        except OSError:
            self.error = f"{self.path} non trovato: Claude Code è installato e hai fatto il login?"
            return None
        if st.st_mtime == self._mtime:
            return None
        self._mtime = st.st_mtime
        try:
            if st.st_size > 50 * 1024 * 1024:
                self.error = "~/.claude.json troppo grande"
                return None
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            self.error = f"~/.claude.json non leggibile ({e.__class__.__name__}); riprovo"
            self._mtime = 0.0
            return None
        cache = data.get("cachedUsageUtilization")
        try:
            shown = json.loads(json.dumps(cache)) if isinstance(cache, dict) else cache
            if isinstance(shown, dict) and "accountUuid" in shown:
                shown["accountUuid"] = _short(shown["accountUuid"])
            log.info("cache: letto %s (%d byte) cachedUsageUtilization=%s",
                     self.path, st.st_size, json.dumps(shown, ensure_ascii=False)[:2000])
        except Exception:
            pass
        if not isinstance(cache, dict):
            self.error = "Nessun dato dei consumi in ~/.claude.json: apri Claude Code o lascia attivo «Aggiorna con Claude Code»"
            return None
        reading = parse(cache)
        logged = (data.get("oauthAccount") or {}).get("accountUuid")
        log.info("cache: interpretato five=%s (reset %s) week=%s (reset %s) fetched_at=%s account=%s login=%s",
                 reading["five"], reading["five_reset"], reading["week"], reading["week_reset"],
                 reading["fetched_at"], _short(reading["account"]), _short(logged))
        self.account_ok = not (logged and reading["account"] and logged != reading["account"])
        if not self.account_ok:
            self.error = "I consumi salvati sono di un altro account: ignorati"
            return None
        if reading["five"] is None and reading["week"] is None:
            self.error = "Formato dei consumi non riconosciuto"
            return None
        if self.error:
            log.info("cache: torna a posto (prima: %s)", self.error)
        self.error = ""
        if self.last and reading["fetched_at"] and self.last.get("fetched_at") == reading["fetched_at"]:
            return None  # file touched for something else
        self.last = reading
        return reading

    def force_reread(self) -> None:
        self._mtime = 0.0


def find_claude() -> str | None:
    for name in ("claude", "claude.cmd", "claude.exe"):
        p = shutil.which(name)
        if p:
            return p
    home = Path.home()
    if sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
        roaming = Path(os.environ.get("APPDATA", str(home / "AppData" / "Roaming")))
        fixed = [home / ".local" / "bin" / "claude.exe",               # native installer
                 roaming / "npm" / "claude.cmd",                      # npm install -g
                 local / "Microsoft" / "WinGet" / "Links" / "claude.exe",
                 home / ".claude" / "local" / "claude.cmd",            # older «local» install
                 home / ".claude" / "local" / "claude.exe"]
        # copies that come with other apps (newest first): the VS Code extension, the Claude desktop app
        bundled = [*(home / ".vscode" / "extensions").glob("anthropic.claude-code-*/resources/native-binary/claude.exe"),
                   *(roaming / "Claude" / "claude-code").glob("*/claude.exe")]
    else:
        fixed = [home / ".local" / "bin" / "claude", home / ".claude" / "local" / "claude"]
        bundled = [*(home / ".vscode" / "extensions").glob("anthropic.claude-code-*/resources/native-binary/claude")]
    for cand in fixed:
        if cand.exists():
            return str(cand)
    try:
        bundled.sort(key=lambda q: q.stat().st_mtime, reverse=True)
    except OSError:
        pass
    return str(bundled[0]) if bundled else None


def refresh(custom_cmd: str = "", timeout: int = 90) -> dict:
    """Ask Claude Code to refresh its usage cache: `claude -p "/usage"`.

    Runs in an empty temporary folder with no input, so it touches no project.
    Returns {ok, seconds, output, error}.
    """
    exe = custom_cmd or find_claude()
    if not exe:
        log.warning("refresh: comando claude non trovato (PATH, ~/.local/bin, npm, winget, VS Code, app Claude)")
        return {"ok": False, "seconds": 0, "output": "", "error": "comando claude non trovato"}
    started = time.time()
    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    try:
        with tempfile.TemporaryDirectory(prefix="deskbuddy-") as tmp:
            if custom_cmd:          # a command line typed by the user, run as is
                use_shell, cmd = True, f'{custom_cmd} -p "/usage"'
            elif exe.lower().endswith(".cmd"):   # npm shim on Windows
                use_shell, cmd = True, subprocess.list2cmdline([exe, "-p", "/usage"])
            else:
                use_shell, cmd = False, [exe, "-p", "/usage"]
            proc = subprocess.run(
                cmd,
                cwd=tmp, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                shell=use_shell, **kwargs)
        out = (proc.stdout or b"").decode("utf-8", "replace").strip()
        err = (proc.stderr or b"").decode("utf-8", "replace").strip()
        log.info("refresh: %s → codice %s in %.1f s; stdout=%r stderr=%r",
                 cmd if isinstance(cmd, str) else subprocess.list2cmdline(cmd),
                 proc.returncode, time.time() - started, out[:500], err[:500])
        return {"ok": proc.returncode == 0, "seconds": round(time.time() - started, 1),
                "output": out[:300], "error": err[:300] if proc.returncode else ""}
    except subprocess.TimeoutExpired:
        log.warning("refresh: tempo scaduto dopo %s s", timeout)
        return {"ok": False, "seconds": timeout, "output": "", "error": "tempo scaduto"}
    except OSError as e:
        log.warning("refresh: impossibile avviare %s: %s", exe, e)
        return {"ok": False, "seconds": 0, "output": "", "error": str(e)}
