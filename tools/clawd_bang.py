"""Adds the little circle with a "!" to Clawd's "pointing" animation, like the other characters have.

Clawd's pictures are drawn 4 pixels per cell. The original strip is kept as pointing_orig.png, so this can be run again:

    python tools/clawd_bang.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "deskbuddy" / "web" / "sprites" / "clawd"
CELL = 4
PAD_TOP, PAD_RIGHT = 8, 6            # cells added above and to the right of the original frame
WHITE, GREY_D, BANG = (250, 250, 250, 255), (96, 104, 118, 255), (255, 92, 112, 255)
FROM_FRAME = 11                       # the arm is out from about here: the bubble pops up with it


def main() -> None:
    orig = FOLDER / "pointing_orig.png"
    cur = FOLDER / "pointing.png"
    if not orig.exists():
        shutil.copy(cur, orig)
    info = json.loads((FOLDER / "sprites.json").read_text(encoding="utf-8"))["pointing"]
    n = int(info["frames"])
    src = Image.open(orig).convert("RGBA")
    fw, fh = src.width // n, src.height
    cw, ch = fw // CELL + PAD_RIGHT, fh // CELL + PAD_TOP       # new frame, in cells
    out = Image.new("RGBA", (cw * CELL * n, ch * CELL), (0, 0, 0, 0))
    for k in range(n):
        cells = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        if k >= FROM_FRAME:
            d = ImageDraw.Draw(cells)
            cx, cy = cw - 6, 5 + (1 if k % 2 else 0)
            d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=WHITE, outline=GREY_D)
            d.rectangle((cx - 1, cy - 3, cx, cy + 1), fill=BANG)
            d.rectangle((cx - 1, cy + 3, cx, cy + 3), fill=BANG)
        big = cells.resize((cw * CELL, ch * CELL), Image.NEAREST)
        frame = Image.new("RGBA", big.size, (0, 0, 0, 0))
        frame.paste(src.crop((k * fw, 0, (k + 1) * fw, fh)), (0, PAD_TOP * CELL))
        frame.alpha_composite(big)
        out.paste(frame, (k * cw * CELL, 0))
    out.save(cur)
    print(f"pointing.png: {n} fotogrammi, {cw}x{ch} celle ciascuno")


if __name__ == "__main__":
    sys.exit(main())
