"""Make Desk Buddy's built-in Clawd mascot from the original Clawdmeter repository.

Downloads firmware/src/splash_animations.h from GitHub and writes
deskbuddy/web/sprites/clawd/. Needs Pillow and an Internet connection.
Clawd is Anthropic's mascot: personal, non-commercial use only (see deskbuddy/clawd_import.py).

    python tools/make_clawd.py              # downloads
    python tools/make_clawd.py file.h       # or reads a copy you already have
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deskbuddy import clawd_import  # noqa: E402

OUT = ROOT / "deskbuddy" / "web" / "sprites" / "clawd"

if __name__ == "__main__":
    text = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace") if len(sys.argv) > 1 else clawd_import.fetch()
    anims = clawd_import.parse(text)
    if not any(a.name == "walking" for a in anims):
        sys.exit("formato non riconosciuto: il repository originale è cambiato?")
    anims += clawd_import.extras(anims)
    n = clawd_import.write_set(OUT, anims)
    print(f"scritte {n} animazioni di Clawd in {OUT}")
