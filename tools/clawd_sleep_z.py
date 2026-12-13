"""Redraws the Z's of Clawd's "sleep" animation as real Z's (5x5 with the diagonal; before they were 3x3 and looked like
an "I"), two at a time rising up and to the right, the same way deskbuddy/clawd_import.py now makes them.

Clawd's pictures are drawn 4 pixels per cell. The previous strip is kept as sleep_orig.png, so this can be run again:

    python tools/clawd_sleep_z.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from deskbuddy.clawd_import import Z_COLOR, Z_SHAPE  # noqa: E402

FOLDER = ROOT / "deskbuddy" / "web" / "sprites" / "clawd"
CELL = 4
UP = 10                     # rows above Clawd's head in the sleep picture
WALK_W = 24                 # Clawd's width in cells


def main() -> None:
    orig, cur = FOLDER / "sleep_orig.png", FOLDER / "sleep.png"
    if not orig.exists():
        shutil.copy(cur, orig)
    n = int(json.loads((FOLDER / "sprites.json").read_text(encoding="utf-8"))["sleep"]["frames"])
    src = Image.open(orig).convert("RGBA")
    fw, fh = src.width // n, src.height
    cw, ch = fw // CELL, fh // CELL
    out = Image.new("RGBA", src.size, (0, 0, 0, 0))
    zc = Z_COLOR + (255,)
    for i in range(n):
        cells = src.crop((i * fw, 0, (i + 1) * fw, fh)).resize((cw, ch), Image.NEAREST)
        px = cells.load()
        for y in range(ch):                         # the old Z's go away
            for x in range(cw):
                if px[x, y][3] and px[x, y][:3] == Z_COLOR:
                    px[x, y] = (0, 0, 0, 0)
        for k in range(2):
            ph = (i + k * 4) % 8
            if ph < 6:
                for dx, dy in Z_SHAPE:
                    X, Y = WALK_W - 6 + k * 6 + dx, UP - 5 - ph + dy
                    if 0 <= X < cw and 0 <= Y < ch:
                        px[X, Y] = zc
        out.paste(cells.resize((fw, fh), Image.NEAREST), (i * fw, 0))
    out.save(cur)
    print(f"sleep.png: {n} fotogrammi ridisegnati")


if __name__ == "__main__":
    main()
