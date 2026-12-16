"""Local web server: the UI, the endpoints hooks and the status line post to,
and a live event stream (Server-Sent Events) for the UI.

Listens on 127.0.0.1 only. POSTs must be JSON and come with a localhost Host
header, so a web page in the browser can't drive the app.
"""

from __future__ import annotations

import base64
import binascii
import json
import queue
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import os
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from . import __version__, board_pack, claude_settings, diag
from .board_install import Installer
from .log import LOG_PATH, tail
from .log import log as applog
from .config import PORT, Config, data_dir
from .device import DeviceManager
from .engine import Engine

WEB_DIR = Path(__file__).resolve().parent / "web"
SPRITES_BUILTIN = WEB_DIR / "sprites"
SPRITE_TYPES = {".png": "image/png", ".gif": "image/gif", ".webp": "image/webp"}


MASCOTS_USER = data_dir() / "mascots"      # your own mascots: one folder each, with a sprites.json
SET_NAME = re.compile(r"[a-z0-9_-]{1,32}")
MASCOT_README = """Mascotte personalizzate di Desk Buddy

Le mascotte che crei da «Tema → Crea mascotte» finiscono qui, una cartella ciascuna.
Puoi anche farne una a mano: una cartella per mascotte, con dentro un sprites.json e le strisce di fotogrammi
(PNG, GIF o WEBP, fotogrammi quadrati affiancati). Esempio: mascots/drago/sprites.json

{
  "meta": {"name": "Drago", "emoji": "🐉", "title": "Desk Drago",
           "say":   {"waving": "Ruggito di saluto!", "sleep": "Zzz…"},
           "icons": {"waving": "🔥", "sleep": "💤"}},
  "fallback": "walking",
  "walking": {"file": "walking.png", "frames": 8, "fps": 8},
  "waving":  {"file": "waving.png",  "frames": 6, "fps": 8}
}

Le animazioni sono le 19 del motore (walking, crab_walking, waving, jumping, jumping_happy,
pointing, dancing, laptop, cloud, magnifier, racing_car, trumpet, basketball, skateboard,
soccer, sailing, lurking, sleep, face). Quelle che non metti vengono prese da Clawd; se vuoi
invece la tua camminata ovunque, aggiungi "fill": "own" in sprites.json.
Poi, in «Tema», crea un tema e scegli la tua mascotte.
"""


def _load_strips(folder: Path, url_base: str, source: str) -> dict:
    try:
        raw = json.loads((folder / "sprites.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for name, e in raw.items():
        if not isinstance(e, dict) or not isinstance(e.get("file"), str):
            continue
        f = Path(e["file"]).name
        if Path(f).suffix.lower() not in SPRITE_TYPES or not (folder / f).exists():
            continue
        try:
            out[name] = {"url": f"{url_base}/{f}", "frames": max(1, int(e.get("frames", 1))),
                         "fps": max(1, min(60, float(e.get("fps", 8)))), "source": source,
                         "pingpong": bool(e.get("pingpong"))}
        except (TypeError, ValueError):
            continue
    return out


def set_folder(name: str) -> Path | None:
    """Folder of a mascot set: built-in (web/sprites/<name>) or yours (mascots/<name>)."""
    if not SET_NAME.fullmatch(name or "") or name == "robot":
        return None
    for base in (SPRITES_BUILTIN, MASCOTS_USER):
        f = base / name
        if (f / "sprites.json").is_file():
            return f
    return None


ROBOT_FACE = {"bg": "#3bb8a8", "eye": "#fafaf5", "pupil": "#181c22"}


def _face(f) -> dict | None:
    """The "face" screen of a mascot: background colour, eye colour, optional pupil colour and eye shape."""
    if not isinstance(f, dict):
        return None
    out = {k: f[k] for k in ("bg", "eye", "pupil") if isinstance(f.get(k), str) and re.fullmatch(r"#[0-9a-fA-F]{6}", f[k])}
    if "bg" not in out or "eye" not in out:
        return None
    if f.get("shape") in ("oval", "square"):
        out["shape"] = f["shape"]
    return out


def _meta(folder: Path) -> dict:
    try:
        m = json.loads((folder / "sprites.json").read_text(encoding="utf-8")).get("meta")
    except (OSError, ValueError, AttributeError):
        return {}
    if not isinstance(m, dict):
        return {}
    out = {k: str(m[k])[:40] for k in ("name", "emoji", "title") if isinstance(m.get(k), str)}
    for k in ("say", "icons"):
        if isinstance(m.get(k), dict):
            out[k] = {str(a)[:30]: str(v)[:40] for a, v in m[k].items() if isinstance(v, str)}
    face = _face(m.get("face"))
    if face:
        out["face"] = face
    return out


def _spec(folder: Path) -> dict | None:
    try:
        sp = json.loads((folder / "sprites.json").read_text(encoding="utf-8")).get("spec")
    except (OSError, ValueError, AttributeError):
        return None
    return sp if isinstance(sp, dict) else None


BASE_CHARS = ("clawd", "robot", "cats", "dogs", "penguins", "pandas", "chiaretta")    # the ones that have every animation


def base_of(fill) -> str:
    """The built-in character that plays the scenes a mascot of yours has no GIF for (as it is: same colours)."""
    return fill if fill in BASE_CHARS else "clawd"


def _base_strips(fill) -> dict:
    b = base_of(fill)
    if b == "robot":
        return _load_strips(SPRITES_BUILTIN, "/sprites/builtin", "builtin")
    d = set_folder(b)
    return _load_strips(d, f"/sprites/set/{b}", "set") if d is not None else {}


def _complete_with_base(strips: dict, fill: str | None) -> None:
    """Every mascot has the same animations (Clawd's set), so the commands do not change with the theme.

    Your own mascots keep what you gave them; the rest comes from Clawd (the base), or, if the mascot
    says "fill": "own" (a GIF was set for "all animations"), from its own walking animation."""
    own = strips.get("walking")
    base = _base_strips(fill)
    for anim in ANIM_KEYS:
        if anim in strips:
            continue
        if fill == "own" and own:
            strips[anim] = dict(own, source="own")
        elif anim in base:
            strips[anim] = dict(base[anim], source="base")
        elif own:
            strips[anim] = dict(own, source="own")


def list_mascots() -> list[dict]:
    out = [{"id": "robot", "name": "Robot", "emoji": "🤖", "user": False}]
    seen = {"robot"}
    for base in (SPRITES_BUILTIN, MASCOTS_USER):
        if not base.is_dir():
            continue
        for f in sorted(base.iterdir()):
            if f.is_dir() and f.name not in seen and SET_NAME.fullmatch(f.name) and (f / "sprites.json").is_file():
                seen.add(f.name)
                m = _meta(f)
                out.append({"id": f.name, "name": m.get("name", f.name), "emoji": m.get("emoji", "🐾"), "user": base == MASCOTS_USER})
    return out


def sprite_manifest(which: str = "robot") -> dict:
    """Sprites for the virtual screen: "robot" = the built-in Bit, any other name = a mascot set."""
    folder = set_folder(which)
    if folder is not None:
        mf = {}
        try:
            mf = json.loads((folder / "sprites.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        fb = mf.get("fallback") if isinstance(mf, dict) else None
        out = {"sprites": _load_strips(folder, f"/sprites/set/{which}", "set"), "fallback": fb if isinstance(fb, str) else "walking",
               "meta": _meta(folder), "id": which}
        if folder.parent == MASCOTS_USER:
            out["spec"] = _spec(folder)
            fill = mf.get("fill") if isinstance(mf, dict) else None
            _complete_with_base(out["sprites"], fill)
            if fill != "own":
                out["base"] = base_of(fill)
                if "face" not in out["meta"]:          # the eyes too come from the base character
                    bf = ROBOT_FACE if out["base"] == "robot" else _meta(set_folder(out["base"]) or folder).get("face")
                    if bf:
                        out["meta"]["face"] = bf
        return out
    MASCOTS_USER.mkdir(parents=True, exist_ok=True)
    mr = MASCOTS_USER / "LEGGIMI.txt"
    if not mr.exists():
        mr.write_text(MASCOT_README, encoding="utf-8")
    return {"sprites": _load_strips(SPRITES_BUILTIN, "/sprites/builtin", "builtin"), "meta": {"face": ROBOT_FACE}, "id": "robot"}


# Mascot frames follow the firmware's animation stage: 55x37 cells of 4 px (see gif_anim.py)
MAX_FW, MAX_FH, MIN_SIDE, MAX_FRAMES = 220, 148, 4, 60
GIF_MAX_BYTES = 8 * 1024 * 1024
# limits for the animations you add to the board (one GIF per scene); the board's flash is shared with the built-in characters
LIMITS = {"anim_bytes": 24 * 1024, "anim_ms": 4000, "mascot_bytes": 200 * 1024}
ANIM_KEYS = ["walking", "waving", "jumping", "jumping_happy", "dancing", "laptop", "sleep", "lurking", "face",
             # the rest of the engine's animations (Clawd has them all; GIF mascots can fill them too)
             "crab_walking", "pointing", "cloud", "magnifier", "racing_car", "trumpet", "basketball", "skateboard",
             "soccer", "sailing"]


def _slug(name: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:24] or "mascotte"


def save_mascot(body: dict) -> dict:
    """Store a mascot imported in the browser from GIFs: PNG strips (data URLs) + name/captions."""
    m = body.get("meta") if isinstance(body.get("meta"), dict) else {}
    name = str(m.get("name") or "").strip()[:24]
    if not name:
        return {"ok": False, "error": "Dai un nome alla mascotte"}
    strips = body.get("strips")
    if not isinstance(strips, dict) or "walking" not in strips:
        return {"ok": False, "error": "Mancano le animazioni"}
    edit = str(body.get("id") or "")
    if SET_NAME.fullmatch(edit) and (MASCOTS_USER / edit / "sprites.json").is_file():
        mid = edit                                  # editing one of yours: same folder
    else:
        mid = cand = _slug(name)
        n = 2
        while cand == "robot" or (SPRITES_BUILTIN / cand).is_dir() or (MASCOTS_USER / cand).exists():
            cand = f"{mid}-{n}"; n += 1
        mid = cand
    manifest: dict = {"fallback": "walking", "fill": "own" if body.get("fill") == "own" else base_of(body.get("fill"))}
    files: dict[str, bytes] = {}
    dbas: dict[str, bytes] = {}
    for anim in ANIM_KEYS:
        e = strips.get(anim)
        if not isinstance(e, dict) or not isinstance(e.get("png"), str) or not e["png"].startswith("data:image/png;base64,"):
            continue
        try:
            raw = base64.b64decode(e["png"].split(",", 1)[1], validate=True)
            frames = int(e.get("frames", 1))
            fps = round(max(1.0, min(30.0, float(e.get("fps", 8)))), 2)
        except (binascii.Error, ValueError, TypeError):
            continue
        if len(raw) > 900_000 or raw[:8] != b"\x89PNG\r\n\x1a\n" or not 1 <= frames <= MAX_FRAMES:
            continue
        w, h = struct.unpack(">II", raw[16:24])
        if w % frames or not (MIN_SIDE <= w // frames <= MAX_FW and MIN_SIDE <= h <= MAX_FH):
            continue
        files[anim] = raw
        manifest[anim] = {"file": f"{anim}.png", "frames": frames, "fps": fps}
        dba = _checked_dba(e.get("dba"))
        if dba:                                   # the same animation in the firmware's own format
            dbas[anim] = dba
            manifest[anim]["dba"] = f"{anim}.dba"
    if "walking" not in files:
        return {"ok": False, "error": "Animazioni non valide"}
    big = [a for a, b in dbas.items() if len(b) > LIMITS["anim_bytes"]]
    if big:
        return {"ok": False, "error": f"Troppo pesante per la scheda: {', '.join(big)} (max {LIMITS['anim_bytes'] // 1024} KB ciascuna)"}
    if sum(len(b) for b in dbas.values()) > LIMITS["mascot_bytes"]:
        return {"ok": False, "error": f"Questa mascotte pesa troppo per la scheda (max {LIMITS['mascot_bytes'] // 1024} KB in tutto): togli qualche animazione"}
    def txt(v, n=40):
        return str(v)[:n] if isinstance(v, (str, int, float)) else ""
    manifest["meta"] = {
        "name": name, "emoji": txt(m.get("emoji"), 4) or "🐾", "title": f"Desk {name}"[:40],
        "say": {a: txt(v) for a, v in (m.get("say") or {}).items() if a in ANIM_KEYS and isinstance(v, str)},
        "icons": {a: txt(v, 4) for a, v in (m.get("icons") or {}).items() if a in ANIM_KEYS and isinstance(v, str)},
    }
    spec = body.get("spec")
    if isinstance(spec, dict):
        manifest["spec"] = {str(k)[:24]: v for k, v in list(spec.items())[:40] if isinstance(v, (str, int, float, bool)) and len(str(v)) < 40}
    folder = MASCOTS_USER / mid
    folder.mkdir(parents=True, exist_ok=True)
    for anim, raw in files.items():
        (folder / f"{anim}.png").write_bytes(raw)
    for anim, raw in dbas.items():
        (folder / f"{anim}.dba").write_bytes(raw)
    (folder / "sprites.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "id": mid, "name": name, "emoji": manifest["meta"]["emoji"]}


def _checked_dba(b64) -> bytes | None:
    """A .dba sent along with a mascot: kept only if it parses and its CRC matches."""
    if not isinstance(b64, str) or len(b64) > 140_000:
        return None
    try:
        raw = base64.b64decode(b64, validate=True)
        from . import gif_anim
        gif_anim.from_dba(raw)
        return raw
    except Exception:  # noqa: BLE001 - anything wrong means: do not store it
        return None


def _strip_png(a, cell: int = 4) -> str:
    """The animation as the board shows it, cropped to its box, one frame after another (PNG data URL)."""
    from .clawd_import import strip_png_bytes
    return "data:image/png;base64," + base64.b64encode(strip_png_bytes(a, cell)).decode()


def convert_gif(body: dict) -> dict:
    """GIF (data URL) -> animation in the firmware's format: preview strip, .dba and .h text."""
    try:
        from . import gif_anim
    except Exception as ex:  # noqa: BLE001
        return {"ok": False, "error": f"convertitore non disponibile: {ex}"}
    if gif_anim.Image is None:
        return {"ok": False, "need_pillow": True,
                "error": "Per importare le GIF serve Pillow: python -m pip install --user pillow"}
    src = body.get("gif")
    if not isinstance(src, str) or not src.startswith("data:image/") or ";base64," not in src:
        return {"ok": False, "error": "File non valido"}
    try:
        raw = base64.b64decode(src.split(",", 1)[1], validate=True)
    except (binascii.Error, ValueError):
        return {"ok": False, "error": "File non valido"}
    if len(raw) > GIF_MAX_BYTES:
        return {"ok": False, "error": "GIF troppo grande (max 8 MB)"}

    def num(k, lo, hi, d):
        try:
            return max(lo, min(hi, int(body.get(k, d))))
        except (TypeError, ValueError):
            return d
    bg = str(body.get("background") or "auto")
    if bg not in ("auto", "trasparente") and not re.fullmatch(r"#[0-9a-fA-F]{6}", bg):
        bg = "auto"
    path = ""
    try:
        with tempfile.NamedTemporaryFile(suffix=".gif", delete=False) as t:
            t.write(raw)
            path = t.name
        probe = gif_anim.Image.open(path)
        if probe.size[0] * probe.size[1] * max(1, getattr(probe, "n_frames", 1)) > 40_000_000:
            return {"ok": False, "error": "GIF troppo pesante da convertire: usane una più piccola o più corta"}
        probe.close()
        a = gif_anim.convert(path, name=str(body.get("name") or "mascotte"), max_w=num("width", 4, 55, 32),
                             max_h=num("height", 4, 37, 37), colors=num("colors", 2, 16, 16), background=bg,
                             speed=num("speed", 25, 400, 100), max_frames=MAX_FRAMES)
        cut = 0
        while len(a.frames) > 2 and sum(a.holds) > LIMITS["anim_ms"]:          # longer than allowed: the end is cut
            a.frames.pop(); a.holds.pop(); cut += 1
        if cut:
            a.notes.append(f"troppo lunga: tolti gli ultimi {cut} fotogrammi (max {LIMITS['anim_ms'] // 1000} s)")
        dba = gif_anim.to_dba(a)
        board = gif_anim.from_dba(dba)          # what the board will actually show (RGB565 colours)
        total = max(1, sum(board.holds))
        return {"ok": True, "name": a.name, "w": a.w, "h": a.h, "ox": a.ox, "oy": a.oy, "frames": len(a.frames),
                "colors": len(a.palette), "holds": a.holds, "notes": a.notes, "dba_bytes": a.dba_bytes,
                "ms": total, "over": a.dba_bytes > LIMITS["anim_bytes"], "limits": LIMITS,
                "fps": round(len(board.frames) / (total / 1000), 2), "stage": [gif_anim.STAGE_W, gif_anim.STAGE_H],
                "cell": 4, "strip": _strip_png(board), "dba": base64.b64encode(dba).decode(),
                "c": "#pragma once\n#include <stdint.h>\n\n" + gif_anim.to_c(a) + "\n// voce per la tabella:\n// " + gif_anim.c_entry(a).strip() + "\n"}
    except Exception as ex:  # noqa: BLE001 - a clear message for the user
        msg = str(ex)
        if "cannot identify" in msg or "truncated" in msg or "broken" in msg:
            msg = "Questo file non è una GIF valida"      # Pillow's text would show a temp path
        return {"ok": False, "error": msg or "Non riesco a convertire questa GIF"}
    finally:
        if path:
            try:
                os.unlink(path)
            except OSError:
                pass


def delete_mascot(mid: str) -> dict:
    f = MASCOTS_USER / mid
    if not SET_NAME.fullmatch(mid or "") or not (f / "sprites.json").is_file():
        return {"ok": False, "error": "Si possono eliminare solo le tue mascotte"}
    shutil.rmtree(f, ignore_errors=True)
    return {"ok": True}


ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}


class App:
    def __init__(self):
        self.show_window = None      # set by desktop.py: brings the app window to the front
        self.pip_closed = lambda: None
        self.toggle_pip = None       # set by desktop.py: opens/closes the always-on-top picture of the board
        self.quit_app = None         # set by desktop.py / run(): stops everything (window, tray, port)
        self.cfg = Config()
        self.device = DeviceManager(self.cfg, self._on_device_message)
        self.engine = Engine(self.cfg, self.device)
        self.installer = Installer(self.device, self.engine.publish)

    def _on_device_message(self, link, msg):
        self.engine.on_device_message(link, msg)

    _pushed: set = set()

    def _push_mascots(self) -> None:
        """Your own mascots (made from GIFs) are not in the board's firmware: their files go to the board by themselves
        when one is in use and the board is connected. The board keeps them; files it already has are skipped."""
        if self.device.active() is None:
            self._pushed = set()
            return
        if self.installer.state["running"]:
            return
        used = {self.cfg["character"]} | {str(c.get("ch") or "") for c in self.cfg["random_chars"] or [] if isinstance(c, dict)}
        for ch in sorted(used):
            if not ch or ch in board_pack.BUILTIN or ch in self._pushed:
                continue
            files = board_pack.character_files(ch)
            self._pushed.add(ch)
            if files:
                applog.info("scheda: mando la mascotte %s (%d file)", ch, len(files))
                self.installer.start(files)
                return

    def background(self):
        def ticker():
            while True:
                try:
                    self.engine.tick()
                except Exception as e:  # keep running whatever happens
                    applog.exception("tick: %s", e)
                time.sleep(1)

        def linker():
            while True:
                was = self.device.active()
                if self.cfg["device"]["mode"] != "off":
                    try:
                        self.device.ensure()
                    except Exception as e:
                        applog.exception("device: %s", e)
                if self.device.active() and not was:
                    self.engine.send_state(replay=True)
                try:
                    self._push_mascots()
                except Exception as e:  # noqa: BLE001
                    applog.exception("scheda: mascotte: %s", e)
                self.engine.publish("device", self.device.status())
                time.sleep(5)
        threading.Thread(target=ticker, daemon=True).start()
        threading.Thread(target=linker, daemon=True).start()


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        server_version = "DeskBuddy"

        def log_message(self, fmt, *args):  # quiet
            pass

        # ---- helpers ----
        def _json(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _body(self, limit: int = 64 * 1024) -> dict | None:
            if self.headers.get("Host") not in ALLOWED_HOSTS:
                self._json({"error": "host"}, 403)
                return None
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                self._json({"error": "json required"}, 415)
                return None
            n = int(self.headers.get("Content-Length") or 0)
            if n > limit:
                self._json({"error": "too large"}, 413)
                return None
            try:
                return json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                self._json({"error": "bad json"}, 400)
                return None

        # ---- GET ----
        def do_GET(self):
            if self.headers.get("Host") not in ALLOWED_HOSTS:
                return self._json({"error": "host"}, 403)
            path = self.path.split("?")[0]
            if path in ("/", "/index.html", "/advanced", "/advanced.html"):
                page = "advanced.html" if path.startswith("/advanced") else "index.html"
                body = (WEB_DIR / page).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            elif path in ("/theme.js", "/mascot_maker.js", "/customize.js", "/app.css"):
                body = (WEB_DIR / path[1:]).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/css; charset=utf-8" if path.endswith(".css") else "application/javascript; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            elif path == "/api/state":
                snap = app.engine.snapshot()
                snap["claude"] = claude_settings.status(app.cfg)
                self._json(snap)
            elif path == "/api/board/list":                    # the characters kept in the board's memory
                try:
                    self._json({"ok": True, **app.installer.characters()})
                except Exception as ex:  # noqa: BLE001 - not connected, old firmware, busy
                    self._json({"ok": False, "error": str(ex)})
            elif path == "/api/board/state":
                self._json({"available": board_pack.available(), "install": app.installer.state, "connected": bool(app.device.active())})
            elif path == "/api/events":
                self._sse()
            elif path == "/api/log":
                self._json({"path": str(LOG_PATH), "lines": tail(300)})
            elif path == "/api/sprites":
                q = self.path.partition("?")[2]
                which = q.split("set=", 1)[1].split("&")[0] if "set=" in q else "robot"
                self._json(sprite_manifest(which))
            elif path == "/api/phrases":                       # the lines of one character, per scene
                q = self.path.partition("?")[2]
                ch = q.split("ch=", 1)[1].split("&")[0] if "ch=" in q else app.cfg["character"]
                mine = (app.cfg.get("phrases") or {}).get(ch) or {}
                self._json({"ch": ch, "lines": app.engine.char_lines(ch), "mine": sorted(mine)})
            elif path == "/api/mascots":
                self._json({"mascots": list_mascots(), "user_dir": str(MASCOTS_USER)})
            elif path.startswith("/sprites/"):
                parts = path.split("/")
                if len(parts) == 5 and parts[2] == "set":
                    folder = set_folder(parts[3])
                else:
                    folder = SPRITES_BUILTIN if len(parts) == 4 and parts[2] == "builtin" else None
                name = Path(parts[-1]).name
                f = folder / name if folder else None
                if not f or Path(name).suffix.lower() not in SPRITE_TYPES or not f.is_file():
                    return self._json({"error": "not found"}, 404)
                body = f.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", SPRITE_TYPES[Path(name).suffix.lower()])
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            else:
                self._json({"error": "not found"}, 404)

        def _sse(self):
            q = app.engine.subscribe()
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                self.wfile.write(b": hi\n\n")
                self.wfile.flush()
                while True:
                    try:
                        ev = q.get(timeout=15)
                        data = json.dumps(ev, ensure_ascii=False)
                        self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                    except queue.Empty:
                        self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                app.engine.unsubscribe(q)

        # ---- POST ----
        def do_POST(self):
            big = self.path.startswith(("/api/mascot/save", "/api/gif/convert"))
            body = self._body(14 * 1024 * 1024 if big else 64 * 1024)
            if body is None:
                return
            path = self.path.split("?")[0]
            e = app.engine
            if path == "/api/hook":
                e.on_hook(str(body.get("signal") or "unknown"), body.get("data") or {})
                return self._json({"ok": True})
            if path == "/api/statusline":
                e.on_statusline(body)
                return self._json({"ok": True})
            if path == "/api/rules":
                e.set_rules(body)
                return self._json({"ok": True, "rules": app.cfg["rules"]})
            if path == "/api/look":
                e.set_look(body)
                return self._json({"ok": True, "look": app.cfg["look"]})
            if path == "/api/thresholds":
                e.set_thresholds(body)
                return self._json({"ok": True, "thresholds": app.cfg["thresholds"]})
            if path == "/api/activity":
                e.set_activity(body)
                return self._json({"ok": True, "activity_cfg": app.cfg["activity"], "activity": e.act.view()})
            if path == "/api/activity/refresh":
                e.act.refresh_now("a mano")
                return self._json({"ok": True})
            if path == "/api/diag":
                try:
                    report = diag.run(e)
                except Exception as ex:  # noqa: BLE001
                    applog.exception("diagnosi fallita")
                    report = f"Diagnosi fallita: {ex}"
                applog.info("diagnosi:\n%s", report)
                return self._json({"ok": True, "report": report})
            if path == "/api/open-log-folder":
                folder = str(LOG_PATH.parent)
                try:
                    if sys.platform == "win32":
                        os.startfile(folder)  # noqa: S606
                    elif sys.platform == "darwin":
                        subprocess.Popen(["open", folder])
                    else:
                        subprocess.Popen(["xdg-open", folder])
                except Exception as ex:  # noqa: BLE001
                    return self._json({"ok": False, "error": str(ex), "folder": folder})
                return self._json({"ok": True, "folder": folder})
            if path == "/api/quit":
                fn = app.quit_app
                if fn is None:
                    return self._json({"ok": False})
                self._json({"ok": True})
                threading.Timer(0.3, fn).start()        # answer first, then stop
                return None
            if path == "/api/pip/move":
                if app.move_pip:
                    try:
                        app.move_pip(int(body.get("dx", 0)), int(body.get("dy", 0)))
                    except (TypeError, ValueError):
                        pass
                return self._json({"ok": True})
            if path == "/api/pip/size":
                if app.resize_pip:
                    app.resize_pip(-1 if body.get("step", 0) < 0 else 1)
                return self._json({"ok": True})
            if path == "/api/pip":
                fn = app.toggle_pip
                if fn is None:
                    return self._json({"ok": False})
                return self._json({"ok": True, "open": bool(fn())})
            if path == "/api/window/show":
                fn = app.show_window
                if fn is None:
                    return self._json({"ok": False})
                threading.Thread(target=fn, daemon=True).start()
                return self._json({"ok": True})
            if path == "/api/gif/convert":
                return self._json(convert_gif(body))
            if path == "/api/mascot/save":
                res = save_mascot(body)
                app._pushed = set()              # new or changed files: send them to the board again (same ones are skipped)
                return self._json(res)
            if path == "/api/mascot/delete":
                mid = str(body.get("id") or "")
                base = board_pack.base_char(mid) or "clawd"
                res = delete_mascot(mid)
                if res.get("ok") and app.cfg["character"] == mid:     # it was in use: its base character takes over
                    app.cfg["character"] = base
                    app.cfg.save()
                    e.publish("character", {"ch": base})
                    e.send_state()
                return self._json(res)
            if path == "/api/board/install":
                ids = body.get("ids") if isinstance(body.get("ids"), list) else None
                files = []
                for a in board_pack.available():
                    if ids is None or a["id"] in ids:
                        files += board_pack.character_files(a["id"])
                if not files:
                    return self._json({"ok": False, "error": "Niente da installare"}, 400)
                if not app.device.active():
                    return self._json({"ok": False, "error": "La scheda non è collegata"}, 409)
                return self._json({"ok": app.installer.start(files), "files": len(files)})
            if path == "/api/custom":                  # the Personalizza window
                from .modes import custom_view, set_custom
                set_custom(app.cfg, body)
                if body.get("reset"):                  # back to the start: the reactions too
                    import copy
                    from .config import DEFAULT_RULES
                    app.cfg["rules"] = copy.deepcopy(DEFAULT_RULES)
                    from .activity import DEFAULT_BANDS
                    app.cfg["activity"]["bands"] = copy.deepcopy(DEFAULT_BANDS)
                app.cfg.save()
                return self._json({"ok": True, "custom": custom_view(app.cfg), "triggers": e.triggers()})
            if path == "/api/mode":
                e.set_mode(body)
                return self._json({"ok": True, "mode": app.cfg["mode"], "every_s": app.cfg["random_every_s"]})
            if path == "/api/phrases":                          # your own lines for one scene of one character
                try:
                    lines = e.set_lines(str(body.get("ch") or ""), str(body.get("anim") or ""), body.get("lines"))
                except ValueError as err:
                    return self._json({"ok": False, "error": str(err)}, 400)
                return self._json({"ok": True, "lines": lines})
            if path == "/api/play":
                from .engine import ANIM_IDS
                anim = str(body.get("anim") or "")
                if anim not in ANIM_IDS or anim in ("none", "alert"):
                    return self._json({"ok": False, "error": "animazione sconosciuta"}, 400)
                return self._json({"ok": True, "sent": e.play(anim, rest=(anim == "sleep"), source="user")})
            if path == "/api/buttons":
                e.set_buttons(body)
                return self._json({"ok": True})
            if path == "/api/test":
                sig = str(body.get("signal") or "")
                return self._json({"ok": True, **_test_signal(e, sig)})
            if path == "/api/claude/install":
                try:
                    res = claude_settings.install(app.cfg)
                except claude_settings.ClaudeMissing as ex:
                    return self._json({"ok": False, "error": str(ex), "status": claude_settings.status(app.cfg)})
                except Exception as ex:
                    return self._json({"ok": False, "error": str(ex)}, 500)
                return self._json({"ok": True, **res, "status": claude_settings.status(app.cfg)})
            if path == "/api/claude/uninstall":
                try:
                    res = claude_settings.uninstall(app.cfg)
                except Exception as ex:
                    return self._json({"ok": False, "error": str(ex)}, 500)
                return self._json({"ok": True, **res, "status": claude_settings.status(app.cfg)})
            if path == "/api/board/remove":                    # take one of your mascots off the board
                cid = str(body.get("id") or "")
                if not re.fullmatch(r"[a-z0-9_-]{1,23}", cid):
                    return self._json({"ok": False, "error": "nome non valido"}, 400)
                try:
                    app.installer.remove(cid)
                    app._pushed = set()
                    return self._json({"ok": True})
                except Exception as ex:  # noqa: BLE001
                    return self._json({"ok": False, "error": str(ex)})
            if path == "/api/board/gift":                      # ready for the gift: the tutorial at the next start
                return self._json({"ok": app.engine.board_gift()})
            if path == "/api/board/reboot":                    # restart the board, in case something got stuck
                return self._json({"ok": app.engine.board_reboot()})
            if path == "/api/board/off":                       # the board to deep sleep; only a touch on it wakes it
                return self._json({"ok": app.engine.board_sleep()})
            if path == "/api/device":
                d = app.cfg["device"]
                if body.get("mode") in ("auto", "usb", "ble", "off"):
                    d["mode"] = body["mode"]
                if "port" in body:
                    d["port"] = str(body["port"] or "")
                app.cfg.save()
                if d["mode"] == "off":
                    app.device.usb.close()
                    app.device.ble.close()
                else:
                    threading.Thread(target=app.device.reconnect, daemon=True).start()
                return self._json({"ok": True, "device": app.device.status()})
            self._json({"error": "not found"}, 404)

    return Handler


def _test_signal(e: Engine, sig: str) -> dict:
    """Fake inputs for trying rules without Claude Code."""
    fake_hooks = {
        "prompt": {"hook_event_name": "UserPromptSubmit", "cwd": "(prova)"},
        "stop": {"hook_event_name": "Stop", "cwd": "(prova)"},
        "tool": {"hook_event_name": "PreToolUse", "tool_name": "Bash"},
        "permission": {"hook_event_name": "Notification", "notification_type": "permission_prompt",
                       "message": "Claude needs your permission to use Bash"},
        "notification": {"hook_event_name": "Notification", "message": "Claude is waiting for your input"},
        "session": {"hook_event_name": "SessionStart", "source": "startup"},
    }
    if sig in fake_hooks:
        e.on_hook("notification" if sig == "permission" else sig, {**fake_hooks[sig], "prova": True})
        return {"done": sig}
    if sig in ("usage_high", "reset", "heavy", "idle", "schedule"):
        e.signal(sig, {"prova": True})
        return {"done": sig}
    return {"done": None}


class _Server(ThreadingHTTPServer):
    """On Windows SO_REUSEADDR lets a second program bind a port that is already in use, so a
    second Desk Buddy would silently start next to the first. Take the port exclusively."""
    allow_reuse_address = False

    def server_bind(self):
        if sys.platform == "win32":
            import socket
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def start_server():
    """Bind the local port and start the background threads.

    Returns (httpd, app), or (None, None) when the port is taken (another Desk Buddy is running)."""
    app = App()
    try:
        httpd = _Server(("127.0.0.1", PORT), make_handler(app))
    except OSError:
        return None, None
    httpd.daemon_threads = True
    app.background()
    return httpd, app


def run(open_browser: bool = True) -> None:
    """Server only (the page opens in the browser): `--browser` and `--no-browser` use this."""
    applog.info("==== Desk Buddy %s avviata · %s · Python %s", __version__, platform.platform(), sys.version.split()[0])
    httpd, app = start_server()
    url = f"http://127.0.0.1:{PORT}"
    if httpd is None:
        print(f"Desk Buddy sembra già in esecuzione: apro {url}")
        if open_browser:
            webbrowser.open(url)
        return
    app.quit_app = lambda: threading.Thread(target=httpd.shutdown, daemon=True).start()
    print(f"Desk Buddy in esecuzione su {url}  (Ctrl+C per uscire)")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
