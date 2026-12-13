"""Turn the built-in characters into the firmware's animation format (.dba), ready to install on the board.

The board draws pixel-art animations as a grid of "cells" (4 px each on its 240x320 screen), at most 16
colours per animation, index 0 = transparent (see deskbuddy/gif_anim.py for the .dba format). Our
characters are drawn pixel by pixel, so one pixel of a sprite = one cell on the board: nothing is resampled,
colours are only reduced to 15 + transparent when an animation uses more.

Writes deskbuddy/web/sprites/<character>/board/<animation>.dba and a board.json next to them
(the robot's are in deskbuddy/web/sprites/board/). Clawd's own animations are already in the firmware: only
"sleep", which the original does not have, is packed for it. "face" is not packed: the board draws its own
face (just the eyes) in the character's colours from the palette it receives.

    python tools/make_board_packs.py
"""

from __future__ import annotations

import json
import sys
import zlib
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deskbuddy import gif_anim  # noqa: E402

SPRITES = ROOT / "deskbuddy" / "web" / "sprites"
CHARACTERS = {"robot": SPRITES, "cats": SPRITES / "cats", "dogs": SPRITES / "dogs", "penguins": SPRITES / "penguins",
              "pandas": SPRITES / "pandas", "chiaretta": SPRITES / "chiaretta", "clawd": SPRITES / "clawd"}
SKIP = {"face"}
ONLY = {"clawd": {"sleep"}}


def _pixels(im):
    f = getattr(im, "get_flattened_data", None)
    return list(f() if f else im.getdata())


def colours_of(png: Path) -> list:
    """The colours of a strip, most used first (the character's own: fur, outline, clothes...)."""
    count: dict = {}
    for p in _pixels(Image.open(png).convert("RGBA")):
        if p[3] >= 128:
            count[p[:3]] = count.get(p[:3], 0) + 1
    return sorted(count, key=count.get, reverse=True)


def strip_to_anim(png: Path, frames: int, fps: float, name: str, scale: int = 1, pingpong: bool = False, keep=()) -> gif_anim.Anim:
    """`scale`: how many sprite pixels make one board cell (Clawd's strips are drawn 4 pixels per cell).
    `keep`: colours that must stay exactly as they are when there are more than 15 (the character's own, so its
    fur never changes colour from one scene to the next)."""
    im = Image.open(png).convert("RGBA")
    px = _pixels(im)
    fw, fh = im.width // frames // scale, im.height // scale
    colours: dict = {}
    for p in px:
        if p[3] >= 128:
            colours[p[:3]] = colours.get(p[:3], 0) + 1
    if len(colours) <= 15:
        pal = sorted(colours, key=colours.get, reverse=True)
    else:                                                   # more than 15: the character's colours, then the most used
        # one at a time, the colour that would be worst replaced: many pixels AND far from what's already there
        # (the character's own colours count four times, so its fur never changes; near-identical darks merge;
        # a few blue players in a scene full of skin tones stay blue instead of turning brown)
        ks = set(keep)
        weight = {c: colours[c] * (4 if c in ks else 1) for c in colours}
        pal, rest = [], list(colours)
        while len(pal) < 15 and rest:
            def loss(c):
                return weight[c] * (min(sum((a - b) ** 2 for a, b in zip(c, q)) for q in pal) if pal else 1)
            c = max(rest, key=loss)
            pal.append(c); rest.remove(c)
    palette = [(0, 0, 0)] + pal
    cache: dict = {}

    def index_of(c):
        if c not in cache:
            cache[c] = 1 + min(range(len(pal)), key=lambda i: sum((a - b) ** 2 for a, b in zip(c, pal[i])))
        return cache[c]

    out = []
    for k in range(frames):
        cells = bytearray()
        for y in range(fh):
            row = (y * scale + scale // 2) * im.width + k * fw * scale + scale // 2
            for x in range(fw):
                p = px[row + x * scale]
                cells.append(0 if p[3] < 128 else index_of(p[:3]))
        out.append(bytes(cells))
    hold = max(20, int(1000 / max(1.0, fps)))
    return gif_anim.Anim(name=name, w=fw, h=fh, ox=(gif_anim.STAGE_W - fw) // 2, oy=gif_anim.STAGE_H - fh,
                         palette=palette, frames=out, holds=[hold] * frames, pingpong=pingpong)


def build(char: str, folder: Path) -> dict:
    manifest = json.loads((folder / "sprites.json").read_text(encoding="utf-8"))
    dest = folder / "board"
    dest.mkdir(exist_ok=True)
    for old in dest.glob("*.dba"):
        old.unlink()
    items: dict = {}
    for anim, e in manifest.items():
        if not (isinstance(e, dict) and "file" in e) or anim in SKIP or (char in ONLY and anim not in ONLY[char]):
            continue
        a = strip_to_anim(folder / e["file"], int(e["frames"]), float(e["fps"]), f"{char}/{anim}", 4 if char == "clawd" else 1, bool(e.get("pingpong")))
        if a.w > gif_anim.STAGE_W or a.h > gif_anim.STAGE_H:
            raise SystemExit(f"{char}/{anim}: {a.w}x{a.h} esce dal palco {gif_anim.STAGE_W}x{gif_anim.STAGE_H}")
        data = gif_anim.to_dba(a)
        (dest / f"{anim}.dba").write_bytes(data)
        items[anim] = {"id": f"{char}/{anim}", "size": len(data), "crc": f"{zlib.crc32(data) & 0xFFFFFFFF:08x}"}
    info = {"character": char, "items": items, "total": sum(v["size"] for v in items.values())}
    (dest / "board.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info


if __name__ == "__main__":
    grand = 0
    for char, folder in CHARACTERS.items():
        info = build(char, folder)
        grand += info["total"]
        print(f"{char:9} {len(info['items']):>2} animazioni  {info['total'] / 1024:6.1f} KB")
    print(f"\ntotale: {grand / 1024:.0f} KB")
