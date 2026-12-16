"""Command line entry points.

  deskbuddy                  start the app in its own window (falls back to the browser)
  deskbuddy --browser        start the app and open it in the browser
  deskbuddy --no-browser     start the server only
  deskbuddy hook <signal>    called by Claude Code hooks; reads the hook JSON on stdin
  deskbuddy statusline       called by Claude Code's status line; prints one line
  deskbuddy install          add hooks + status line to ~/.claude/settings.json
  deskbuddy uninstall        remove them (restores your previous status line)
  deskbuddy diag             print a diagnosis of where the usage figures come from

`hook` and `statusline` must never slow Claude Code down or change what it
does: they forward what they read to the running app with a short timeout,
print nothing on stdout for hooks (a UserPromptSubmit hook's stdout would be
added to Claude's context), and always exit 0.
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.request

from .config import PORT

URL = f"http://127.0.0.1:{PORT}"


def _post(path: str, body: dict, timeout: float = 0.6) -> None:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(URL + path, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=timeout).read()
    except Exception:
        pass  # app not running: nothing to do


def _read_stdin() -> dict:
    try:
        raw = sys.stdin.buffer.read()
        return json.loads(raw.decode("utf-8", "replace")) if raw.strip() else {}
    except Exception:
        return {}


def cmd_hook(signal: str) -> int:
    data = _read_stdin()
    # Keep only what the app shows; never forward the prompt text.
    keep = {k: data.get(k) for k in ("hook_event_name", "cwd", "session_id", "tool_name",
                                       "message", "notification_type", "source")
            if data.get(k) is not None}
    _post("/api/hook", {"signal": signal, "data": keep})
    return 0


def cmd_statusline() -> int:
    raw = b""
    try:
        raw = sys.stdin.buffer.read()
        data = json.loads(raw.decode("utf-8", "replace")) if raw.strip() else {}
    except Exception:
        data = {}
    _post("/api/statusline", {
        "rate_limits": data.get("rate_limits"),
        "model": (data.get("model") or {}).get("display_name"),
        "cwd": data.get("cwd") or (data.get("workspace") or {}).get("current_dir"),
    }, timeout=0.4)

    # The user's own status line, if they had one, keeps working.
    try:
        from .config import Config
        wrapped = Config().data.get("wrapped_statusline")
    except Exception:
        wrapped = None
    if wrapped and wrapped.get("command"):
        try:
            out = subprocess.run(wrapped["command"], input=raw, shell=True,
                                 capture_output=True, timeout=5)
            sys.stdout.write(out.stdout.decode("utf-8", "replace"))
            return 0
        except Exception:
            pass

    rl = data.get("rate_limits") or {}
    parts = ["Desk Buddy"]
    for key, label in (("five_hour", "5h"), ("seven_day", "7g")):
        w = rl.get(key) or {}
        if isinstance(w.get("used_percentage"), (int, float)):
            parts.append(f"{label} {round(w['used_percentage'])}%")
    sys.stdout.write(" · ".join(parts) + "\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "run"
    if cmd == "hook":
        return cmd_hook(argv[1] if len(argv) > 1 else "unknown")
    if cmd == "statusline":
        return cmd_statusline()
    if cmd in ("install", "uninstall"):
        from . import claude_settings
        from .config import Config
        cfg = Config()
        try:
            res = claude_settings.install(cfg) if cmd == "install" else claude_settings.uninstall(cfg)
        except claude_settings.ClaudeMissing as ex:          # the installer reads the exit code
            print(json.dumps({"installed": False, "error": str(ex)}, indent=2, ensure_ascii=False))
            return 2
        print(json.dumps(res, indent=2))
        return 0
    if cmd == "diag":
        from . import diag
        print(diag.run())
        return 0
    if cmd in ("run", "--no-browser", "--browser"):
        if "--no-browser" in argv or "--browser" in argv:
            from .server import run
            run(open_browser="--no-browser" not in argv)
            return 0
        from .desktop import run as run_desktop     # a normal desktop window
        return run_desktop()
    print(__doc__)
    return 2
