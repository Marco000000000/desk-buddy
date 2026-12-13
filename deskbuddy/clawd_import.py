"""Clawd's animations, taken from the original Clawdmeter repository.

Clawd is Anthropic's mascot. The original repository warns that its artwork and fonts are
not free to redistribute; Desk Buddy includes it here for personal, non-commercial use
only. If you ever share the app with others, check that notice first.

`tools/make_clawd.py` runs this module once: it downloads `firmware/src/splash_animations.h`
and writes the mascot into `deskbuddy/web/sprites/clawd/`. The file is plain C data
(palette, one byte per cell, durations, plus a table); it is only read as text with
regular expressions, nothing from it is ever executed.

The original has no sleeping or "face" animation, so those two are made from Clawd's own
walking pose: closed eyes with floating Z's, and a blink.
"""

from __future__ import annotations

import base64
import io
import json
import re
import urllib.request
from pathlib import Path

from .gif_anim import Anim

RAW_URL = "https://raw.githubusercontent.com/HermannBjorgvin/Clawdmeter/main/firmware/src/splash_animations.h"
SOURCE_PAGE = "https://github.com/HermannBjorgvin/Clawdmeter"
MAX_BYTES = 3_000_000
EYE = 3          # palette index of the black eyes in Clawd's walking pose
Z_COLOR = (140, 160, 235)

# the original names -> the ids this app uses everywhere (engine.ANIMS)
NAME_MAP = {
    "crab walking": "crab_walking", "walking": "walking", "waving": "waving", "jumping": "jumping",
    "jumping happy": "jumping_happy", "pointing": "pointing", "dancing": "dancing", "laptop": "laptop",
    "cloud": "cloud", "magnifier": "magnifier", "racing car": "racing_car", "trumpet": "trumpet",
    "basketball": "basketball", "skateboard": "skateboard", "soccer": "soccer",
    "sailing scene": "sailing", "lurking": "lurking",
}

META = {
    "name": "Clawd", "emoji": "🦀", "title": "Desk Clawd",
    "face": {"bg": "#de7552", "eye": "#101410", "shape": "square"},
    "say": {"waving": "Ciao!", "dancing": "Ballo", "jumping_happy": "Evviva!", "walking": "Passeggiata", "laptop": "Al lavoro",
            "sleep": "Zzz…", "lurking": "Cucù!", "face": "Clawd", "pointing": "Ehi!", "cloud": "Nuvoloso", "racing_car": "Che corsa!"},
    "icons": {"waving": "👋", "dancing": "🎶", "jumping_happy": "🎉", "walking": "🐾", "laptop": "💻", "sleep": "💤",
              "lurking": "🙈", "face": "🦀", "pointing": "👉"},
}


def fetch(url: str = RAW_URL, timeout: float = 30.0) -> str:
    """The header as text. Only the fixed GitHub address is ever used."""
    req = urllib.request.Request(url, headers={"User-Agent": "DeskBuddy"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("file troppo grande")
    return data.decode("utf-8", "replace")


def _rgb(c: int) -> tuple:
    return (((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31)


def parse(text: str) -> list:
    """The animations in the header as `Anim` objects (id from NAME_MAP; unknown names are skipped)."""
    text = re.sub(r"/\*.*?\*/", "", re.sub(r"//[^\n]*", "", text), flags=re.S)
    arrays = {}
    for m in re.finditer(r"static\s+const\s+(?:uint16_t|uint8_t)\s+(\w+)\s*\[[^\]]*\]\s*=\s*\{([^}]*)\}\s*;", text):
        arrays[m.group(1)] = [int(x, 0) for x in re.findall(r"0[xX][0-9a-fA-F]+|\d+", m.group(2))]
    entry = re.compile(r'\{\s*"([^"]+)"\s*,\s*"\w+"\s*,\s*' + r"\s*,\s*".join([r"(\d+)"] * 8) +
                       r"\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*\}")
    out = []
    for m in entry.finditer(text):
        name = NAME_MAP.get(m.group(1))
        if not name:
            continue
        w, h, ox, oy, fc, ls, le, pc = (int(m.group(i)) for i in range(2, 10))
        pal, frm, hold = (arrays.get(m.group(i)) for i in (10, 11, 12))
        if not pal or not frm or not hold:
            continue
        if not (1 <= w <= 55 and 1 <= h <= 37 and 1 <= fc <= 200 and len(frm) == fc * w * h and len(hold) >= fc):
            continue
        if max(frm) >= min(16, len(pal)):
            continue
        cells = w * h
        out.append(Anim(name=name, w=w, h=h, ox=ox, oy=oy, palette=[_rgb(c) for c in pal[:max(pc, max(frm) + 1)]],
                        frames=[bytes(frm[k * cells:(k + 1) * cells]) for k in range(fc)],
                        holds=[max(20, int(x)) for x in hold[:fc]], loop_start=min(ls, fc - 1), loop_end=min(max(le, ls), fc - 1)))
    return out


# ---------- the two animations the original does not have ----------
def _closed_eyes(frame: bytes, w: int, body: int = 1) -> bytes:
    """Squint: the top row of each black eye block becomes body colour, the bottom row stays."""
    cells = bytearray(frame)
    for i, v in enumerate(frame):
        if v == EYE and (i < w or frame[i - w] != EYE):
            cells[i] = body
    return bytes(cells)


Z_SHAPE = tuple((x, 0) for x in range(5)) + ((3, 1), (2, 2), (1, 3)) + tuple((x, 4) for x in range(5))   # a real Z: 5x5 with its diagonal


def _z(cells: bytearray, w: int, h: int, x: int, y: int, idx: int) -> None:
    for dx, dy in Z_SHAPE:
        X, Y = x + dx, y + dy
        if 0 <= X < w and 0 <= Y < h:
            cells[Y * w + X] = idx


def extras(anims: list) -> list:
    walk = next((a for a in anims if a.name == "walking"), None)
    if walk is None:
        return []
    base = walk.frames[0]
    out = []
    # face: the idle pose with a blink
    closed = _closed_eyes(base, walk.w)
    out.append(Anim("face", walk.w, walk.h, walk.ox, walk.oy, list(walk.palette),
                    [closed if i in (7, 8) else base for i in range(10)], [400] * 10))
    # sleep: eyes closed, Z's floating up and to the right (the picture is made taller and wider for them)
    W, H, up = walk.w + 7, walk.h + 10, 10
    zi = len(walk.palette)
    pal = list(walk.palette) + [Z_COLOR]
    frames = []
    for i in range(8):
        cells = bytearray(W * H)
        for y in range(walk.h):
            cells[(y + up) * W:(y + up) * W + walk.w] = closed[y * walk.w:(y + 1) * walk.w]
        for k in range(2):                                # two Z's side by side, half a cycle apart, rising
            ph = (i + k * 4) % 8
            if ph < 6:
                _z(cells, W, H, walk.w - 6 + k * 6, up - 5 - ph, zi)
        frames.append(bytes(cells))
    out.append(Anim("sleep", W, H, walk.ox, walk.oy - 10, pal, frames, [320] * 8))
    return out


# ---------- drawing and writing ----------
def strip_png_bytes(a: Anim, cell: int = 4) -> bytes:
    """The animation as the board shows it, cropped to its box, frames side by side (PNG bytes)."""
    from PIL import Image
    fw, fh = a.w * cell, a.h * cell
    out = Image.new("RGBA", (fw * len(a.frames), fh), (0, 0, 0, 0))
    pal = [tuple(c) + (255,) for c in a.palette]
    for k, f in enumerate(a.frames):
        fr = Image.new("RGBA", (a.w, a.h), (0, 0, 0, 0))
        fr.putdata([pal[v] if v else (0, 0, 0, 0) for v in f])
        out.paste(fr.resize((fw, fh), Image.NEAREST), (k * fw, 0))
    buf = io.BytesIO()
    out.save(buf, "PNG")
    return buf.getvalue()


def write_set(folder: Path, anims: list) -> int:
    """Write the mascot set (PNG strips + sprites.json) into `folder`. Returns how many animations."""
    folder.mkdir(parents=True, exist_ok=True)
    manifest: dict = {"_info": "Animazioni di Clawd (Anthropic) dal repository " + SOURCE_PAGE +
                      ": solo per uso personale, non ridistribuire.", "fallback": "walking"}
    for a in anims:
        (folder / f"{a.name}.png").write_bytes(strip_png_bytes(a))
        manifest[a.name] = {"file": f"{a.name}.png", "frames": len(a.frames),
                            "fps": round(max(1.0, min(30.0, len(a.frames) / (sum(a.holds) / 1000))), 2)}
    manifest["meta"] = META
    (folder / "sprites.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return len(anims)
