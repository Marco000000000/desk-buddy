"""Check that every built-in mascot has exactly the same animations (so the commands are the same
whatever the theme): the ones the engine knows, minus "none" and "alert".

    python tools/check_mascots.py        # exit code 1 if something is missing or extra
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from deskbuddy.engine import ANIMS  # noqa: E402

SPRITES = ROOT / "deskbuddy" / "web" / "sprites"
WANT = {a[0] for a in ANIMS if a[0] not in ("none", "alert")}


def have(folder: Path) -> set:
    raw = json.loads((folder / "sprites.json").read_text(encoding="utf-8"))
    return {k for k, v in raw.items() if isinstance(v, dict) and "file" in v and (folder / v["file"]).exists()}


if __name__ == "__main__":
    bad = 0
    sets = {"robot": SPRITES}
    sets.update({p.name: p for p in sorted(SPRITES.iterdir()) if p.is_dir() and (p / "sprites.json").exists()})
    for name, folder in sets.items():
        got = have(folder)
        missing, extra = sorted(WANT - got), sorted(got - WANT)
        status = "ok" if not missing and not extra else "DIVERSO"
        print(f"{name:10} {len(got):>2} animazioni  {status}" + (f"  mancano: {', '.join(missing)}" if missing else "")
              + (f"  in più: {', '.join(extra)}" if extra else ""))
        bad += bool(missing or extra)
    print(f"\nriferimento: {len(WANT)} animazioni (quelle del motore)")
    sys.exit(1 if bad else 0)
