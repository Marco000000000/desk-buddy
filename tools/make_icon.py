"""Draw Desk Buddy's icon (the little robot) as deskbuddy/icon.ico, for the Windows build.

    python tools/make_icon.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deskbuddy.desktop import tray_image  # noqa: E402

OUT = ROOT / "deskbuddy" / "icon.ico"

if __name__ == "__main__":
    img = tray_image(256)
    img.save(OUT, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("scritta", OUT)
