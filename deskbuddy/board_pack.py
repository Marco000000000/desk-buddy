"""What can be installed on the board: the animations of each character, as .dba files.

Built-in characters come ready-made (tools/make_board_packs.py writes web/sprites/<character>/board/*.dba);
your own mascots made from GIFs keep the .dba of each animation they were given
(%APPDATA%\\DeskBuddy\\mascots\\<name>\\<animation>.dba). Clawd's own animations live in the firmware.

Each file is installed under the id "<character>/<animation>" (at most 23 characters: it is stored in the
24-byte name field of the .dba and on the board's flash).
"""

from __future__ import annotations

import json
import re
import zlib
from pathlib import Path

from .config import data_dir

SPRITES = Path(__file__).resolve().parent / "web" / "sprites"
MASCOTS_USER = data_dir() / "mascots"
BUILTIN = ("robot", "cats", "dogs", "penguins", "pandas", "chiaretta", "clawd")


def _folder(char: str) -> Path | None:
    if char == "robot":
        f = SPRITES / "board"
    elif char in BUILTIN:
        f = SPRITES / char / "board"
    elif re.fullmatch(r"[a-z0-9_-]{1,32}", char or ""):
        f = MASCOTS_USER / char
    else:
        return None
    return f if f.is_dir() else None


def board_char(char: str) -> str:
    """The name the board knows a character by (the prefix of its installed files)."""
    return char if char in BUILTIN else (re.sub(r"[^a-z0-9]", "", char)[:8] or "mascot")


def base_char(char: str) -> str:
    """For a mascot of yours: the built-in character that plays the scenes it has no GIF for ("" for the built-in ones)."""
    if char in BUILTIN:
        return ""
    f = _folder(char)
    try:
        fill = json.loads((f / "sprites.json").read_text(encoding="utf-8")).get("fill") if f else None
    except (OSError, ValueError, AttributeError):
        fill = None
    return fill if fill in BUILTIN else "clawd"


def _board_id(char: str, anim: str) -> str:
    return f"{board_char(char)}/{anim}"[:23]


def crc_hex(data: bytes) -> str:
    return f"{zlib.crc32(data) & 0xFFFFFFFF:08x}"


def character_files(char: str) -> list:
    """[(board id, bytes)] for one character, sorted by animation name."""
    f = _folder(char)
    if f is None:
        return []
    return [(_board_id(char, p.stem), p.read_bytes()) for p in sorted(f.glob("*.dba"))]


def _name(char: str) -> str:
    base = SPRITES if char == "robot" else (SPRITES / char if char in BUILTIN else MASCOTS_USER / char)
    try:
        if char == "robot":
            return "Robot"
        return str(json.loads((base / "sprites.json").read_text(encoding="utf-8")).get("meta", {}).get("name") or char)
    except (OSError, ValueError):
        return char


def available() -> list:
    """The characters that have something to install: [{id, name, files, bytes, builtin}]."""
    ids = list(BUILTIN)
    if MASCOTS_USER.is_dir():
        ids += sorted(p.name for p in MASCOTS_USER.iterdir() if p.is_dir() and p.name not in BUILTIN)
    out = []
    for cid in ids:
        files = character_files(cid)
        if files:
            out.append({"id": cid, "name": _name(cid), "files": len(files), "bytes": sum(len(b) for _i, b in files), "builtin": cid in BUILTIN})
    return out
