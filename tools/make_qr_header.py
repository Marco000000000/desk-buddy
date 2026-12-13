"""The QR code of the gift's last tutorial step: tools/regalo_url.txt -> hardware/esempi/09_deskbuddy/src/qr_regalo.h.

    python tools/make_qr_header.py          (then compile the firmware)

The board draws the QR from this bit matrix (no QR library on the board). Change the address in regalo_url.txt,
run this, compile, upload.
"""

from pathlib import Path

import segno

ROOT = Path(__file__).resolve().parent.parent
URL_FILE = ROOT / "tools" / "regalo_url.txt"
OUT = ROOT / "hardware" / "esempi" / "09_deskbuddy" / "src" / "qr_regalo.h"


def main() -> None:
    url = URL_FILE.read_text(encoding="utf-8").strip()
    qr = segno.make(url, error="m", micro=False)
    rows = [[bool(v) for v in row] for row in qr.matrix]
    n = len(rows)
    lines = ["// Generato da tools/make_qr_header.py da tools/regalo_url.txt: non modificare a mano.", "#pragma once",
             f'static const char QR_URL[] = "{url}";', f"static const int QR_SIZE = {n};",
             f"static const uint8_t QR_BITS[{n}][{(n + 7) // 8}] PROGMEM = {{"]
    for row in rows:
        b = bytearray((n + 7) // 8)
        for x, on in enumerate(row):
            if on:
                b[x // 8] |= 0x80 >> (x % 8)
        lines.append("  {" + ", ".join(f"0x{v:02X}" for v in b) + "},")
    lines.append("};")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{OUT.name}: QR {n}x{n} per {url}")


if __name__ == "__main__":
    main()
