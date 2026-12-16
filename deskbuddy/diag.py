"""One-shot diagnosis: everything needed to see why usage looks wrong.

Run from the app (Diagnostica → Esegui diagnosi) or `python deskbuddy_cli.py diag`.
The report contains no prompt text, no tokens; account ids are shortened.
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime

from . import __version__, claude_settings, usage_cache
from .config import CONFIG_PATH


def _short(v) -> str:
    s = str(v or "")
    return s[:4] + "…" if len(s) > 6 else s


def _ts(v) -> str:
    if not isinstance(v, (int, float)):
        return str(v)
    return datetime.fromtimestamp(v).strftime("%Y-%m-%d %H:%M:%S")


def run(engine=None) -> str:
    lines: list[str] = []
    add = lines.append
    add(f"Desk Buddy {__version__} · {platform.platform()} · Python {sys.version.split()[0]}")
    add(f"Ora: {datetime.now():%Y-%m-%d %H:%M:%S}  ·  config: {CONFIG_PATH}")
    add("")

    # --- claude command
    exe = usage_cache.find_claude()
    add(f"[claude] comando: {exe or 'NON TROVATO nel PATH'}")
    if exe:
        try:
            kw = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
            shell = exe.lower().endswith(".cmd")
            cmd = subprocess.list2cmdline([exe, "--version"]) if shell else [exe, "--version"]
            out = subprocess.run(cmd, capture_output=True, timeout=30, shell=shell, stdin=subprocess.DEVNULL, **kw)
            add(f"[claude] --version: {(out.stdout or out.stderr).decode('utf-8', 'replace').strip()[:200]}")
        except Exception as e:  # noqa: BLE001
            add(f"[claude] --version fallito: {e}")
    add(f"[claude] CLAUDE_CONFIG_DIR = {os.environ.get('CLAUDE_CONFIG_DIR') or '(non impostata)'}")
    add("")

    # --- ~/.claude.json
    path = usage_cache.claude_json_path()
    add(f"[cache] file: {path}")
    data = None
    try:
        st = path.stat()
        add(f"[cache] dimensione {st.st_size} byte, modificato {_ts(st.st_mtime)}")
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        add("[cache] IL FILE NON ESISTE: Claude Code non è installato o non ha mai fatto il login su questo PC")
    except Exception as e:  # noqa: BLE001
        add(f"[cache] non leggibile: {e}")
    if isinstance(data, dict):
        add(f"[cache] login (oauthAccount.accountUuid): {_short((data.get('oauthAccount') or {}).get('accountUuid')) or '(assente)'}")
        keys = [k for k in data if "usage" in k.lower() or "limit" in k.lower() or "quota" in k.lower()]
        add(f"[cache] chiavi che parlano di consumi/limiti: {keys or 'nessuna'}")
        cache = data.get("cachedUsageUtilization")
        if cache is None:
            add("[cache] cachedUsageUtilization: ASSENTE")
        else:
            shown = json.loads(json.dumps(cache))
            if isinstance(shown, dict) and "accountUuid" in shown:
                shown["accountUuid"] = _short(shown["accountUuid"])
            add("[cache] cachedUsageUtilization grezzo:")
            add(json.dumps(shown, ensure_ascii=False, indent=2)[:4000])
            if isinstance(cache, dict):
                p = usage_cache.parse(cache)
                add(f"[cache] interpretato: sessione={p['five']} (reset {_ts(p['five_reset'])}) "
                    f"settimana={p['week']} (reset {_ts(p['week_reset'])})")
                if p["fetched_at"]:
                    age = (time.time() - p["fetched_at"]) / 60
                    add(f"[cache] dato preso da Claude Code alle {_ts(p['fetched_at'])} ({age:.0f} min fa)")
    add("")

    # --- Claude Code settings
    st = claude_settings.status()
    add(f"[claude] programma: {st.get('claude') or 'NON TROVATO'}")
    add(f"[settings] {st.get('path', '?')}: hook installati {st.get('hooks')} · status line nostra: {st.get('statusline')}"
        + (f" · errore: {st.get('error')}" if not st.get("ok") else ""))

    # --- what the running app has
    if engine is not None:
        u = engine.usage
        add(f"[app] consumi in uso: sessione={u.get('five')} settimana={u.get('week')} fonte={u.get('source')} "
            f"misurati={_ts(u.get('measured_at'))}")
        add(f"[app] ultima status line: {_ts(engine.statusline_seen) if engine.statusline_seen else 'mai'} · "
            f"rate_limits grezzo: {getattr(engine, '_last_sl_raw', None) or '—'}")
        a = engine.act.view()
        add(f"[app] attività: livello={a['level_name']} fascia={'sì' if a['in_hours'] else 'no'} errore={a['error'] or '—'}")
        lr = a.get("last_refresh")
        if lr:
            add(f"[app] ultimo /usage: ok={lr.get('ok')} {lr.get('seconds')} s · output={lr.get('output')!r} · errore={lr.get('error')!r}")
        p = engine.device.last_payload or {}
        add(f"[app] ultimo pacchetto: s={p.get('s')} w={p.get('w')} sr={p.get('sr')} wr={p.get('wr')} ok={p.get('ok')}")
    return "\n".join(lines)
