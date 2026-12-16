"""Install and remove Desk Buddy's hooks and status line in Claude Code.

Only documented Claude Code features are used:
  * hooks (settings.json → "hooks") tell us about prompts, turns, tools,
    notifications and session starts;
  * the status line command (settings.json → "statusLine") receives a JSON
    object that includes `rate_limits` (five_hour / seven_day usage).
Desk Buddy never reads Claude Code's credentials.

A backup of settings.json is written before every change. A status line the
user already had is kept and still runs: ours calls it and prints its output.
"""

from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

from .config import Config

SETTINGS_PATH = Path.home() / ".claude" / "settings.json"
MARKER = "deskbuddy"  # every command we add contains this word

# Claude Code hook event -> our signal name
HOOK_EVENTS = {
    "UserPromptSubmit": "prompt",
    "Stop": "stop",
    "PreToolUse": "tool",
    "Notification": "notification",
    "SessionStart": "session",
    "PreCompact": "compact",        # Claude Code is about to summarise the conversation
}


def _launcher() -> str:
    """The command that runs Desk Buddy's CLI, quoted, with forward slashes.

    Forward slashes work both in Git Bash (which Claude Code uses on Windows)
    and in cmd/PowerShell.
    """
    if getattr(sys, "frozen", False):
        me = Path(sys.executable).resolve()
        hook = me.with_name("DeskBuddyHook.exe")      # console build: its stdout reaches Claude Code
        return f'"{(hook if hook.exists() else me).as_posix()}"'
    py = Path(sys.executable).resolve().as_posix()
    script = (Path(__file__).resolve().parent.parent / "deskbuddy_cli.py").as_posix()
    return f'"{py}" "{script}"'


def _load() -> dict:
    if not SETTINGS_PATH.exists():
        return {}
    text = SETTINGS_PATH.read_text(encoding="utf-8")
    if not text.strip():
        return {}
    return json.loads(text)


def _save(settings: dict) -> Path | None:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    backup = None
    if SETTINGS_PATH.exists():
        stamp = time.strftime("%Y%m%d-%H%M%S")
        backup = SETTINGS_PATH.with_name(f"settings.json.deskbuddy-backup-{stamp}")
        n = 2
        while backup.exists():
            backup = SETTINGS_PATH.with_name(f"settings.json.deskbuddy-backup-{stamp}-{n}")
            n += 1
        shutil.copy2(SETTINGS_PATH, backup)
    tmp = SETTINGS_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(SETTINGS_PATH)
    return backup


def _is_ours(cmd: str | None) -> bool:
    return bool(cmd) and MARKER in cmd.lower()


MISSING = "Non trovo Claude Code su questo PC: installalo, poi premi di nuovo «Collega»."
_found = {"at": 0.0, "path": ""}


def claude_path(cfg: Config | None = None) -> str:
    """Where the `claude` program is ("" = not installed, or somewhere we don't know).

    The command typed in the settings (`claude_cmd`) wins. Looked up at most every 30 s:
    the page asks for the status every few seconds."""
    custom = (cfg.get("claude_cmd") or "") if cfg is not None else ""
    if custom:
        return custom
    if time.time() - _found["at"] > 30:
        from .usage_cache import find_claude
        _found.update(at=time.time(), path=find_claude() or "")
    return _found["path"]


class ClaudeMissing(RuntimeError):
    pass


def status(cfg: Config | None = None) -> dict:
    claude = claude_path(cfg)
    try:
        s = _load()
    except (OSError, ValueError) as e:
        return {"ok": False, "error": f"settings.json non leggibile: {e}", "hooks": [], "statusline": False,
                "claude": claude}
    hooks = s.get("hooks") or {}
    found = []
    for event in HOOK_EVENTS:
        for group in hooks.get(event) or []:
            if any(_is_ours(h.get("command")) for h in group.get("hooks") or []):
                found.append(event)
                break
    sl = s.get("statusLine") or {}
    return {
        "ok": True,
        "path": str(SETTINGS_PATH),
        "hooks": found,
        "hooks_total": len(HOOK_EVENTS),
        "statusline": _is_ours(sl.get("command")),
        "claude": claude,                       # "" = the claude program is not on this PC
    }


def install(cfg: Config) -> dict:
    """Raises ClaudeMissing when Claude Code is not installed: hooks for a program that isn't there do nothing."""
    _found["at"] = 0.0                          # look again: it may have just been installed
    if not claude_path(cfg):
        raise ClaudeMissing(MISSING)
    s = _load()
    _remove_ours(s, cfg, restore_statusline=False)
    launch = _launcher()
    hooks = s.setdefault("hooks", {})
    for event, signal in HOOK_EVENTS.items():
        entry = {"hooks": [{"type": "command", "command": f"{launch} hook {signal}", "timeout": 5}]}
        if event in ("PreToolUse", "PreCompact"):
            entry["matcher"] = "*"
        hooks.setdefault(event, []).append(entry)

    current = s.get("statusLine")
    if current and not _is_ours(current.get("command")):
        cfg.data["wrapped_statusline"] = current
        cfg.save()
    s["statusLine"] = {"type": "command", "command": f"{launch} statusline", "padding": 0}
    backup = _save(s)
    return {"installed": True, "backup": str(backup) if backup else None}


def uninstall(cfg: Config) -> dict:
    s = _load()
    _remove_ours(s, cfg, restore_statusline=True)
    backup = _save(s)
    return {"installed": False, "backup": str(backup) if backup else None}


def _remove_ours(s: dict, cfg: Config, restore_statusline: bool) -> None:
    hooks = s.get("hooks") or {}
    for event in list(hooks):
        groups = []
        for group in hooks[event] or []:
            kept = [h for h in group.get("hooks") or [] if not _is_ours(h.get("command"))]
            if kept:
                group = dict(group, hooks=kept)
                groups.append(group)
        if groups:
            hooks[event] = groups
        else:
            del hooks[event]
    if "hooks" in s and not s["hooks"]:
        del s["hooks"]
    sl = s.get("statusLine") or {}
    if _is_ours(sl.get("command")) and restore_statusline:
        wrapped = cfg.data.get("wrapped_statusline")
        if wrapped:
            s["statusLine"] = wrapped
        else:
            s.pop("statusLine", None)
        cfg.data["wrapped_statusline"] = None
        cfg.save()
