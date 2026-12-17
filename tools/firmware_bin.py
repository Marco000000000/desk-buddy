"""Rifà hardware/firmware/clawdy-firmware.bin: il firmware completo, da scrivere all'indirizzo 0x0.

    python tools/firmware_bin.py

Compila hardware/esempi/09_deskbuddy con PlatformIO (`pio run`) e unisce bootloader, tabella delle
partizioni, boot_app0 e programma in un file solo, con l'esptool di PlatformIO. Da rifare dopo ogni
modifica al firmware (per esempio dopo aver cambiato il QR con tools/make_qr_header.py).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = ROOT / "hardware" / "esempi" / "09_deskbuddy"
ENV = "fnk0114a"
OUT = ROOT / "hardware" / "firmware" / "clawdy-firmware.bin"


def pio() -> list[str]:
    for name in ("pio", "platformio"):
        if shutil.which(name):
            return [name]
    exe = Path.home() / ".platformio" / "penv" / ("Scripts" if sys.platform == "win32" else "bin") / "pio"
    for cand in (exe, exe.with_suffix(".exe")):
        if cand.exists():
            return [str(cand)]
    sys.exit("Non trovo PlatformIO (il comando pio).")


def main() -> None:
    p = pio()
    print("Compilo il firmware…")
    if subprocess.run([*p, "run", "-d", str(PROJECT), "-e", ENV]).returncode != 0:
        sys.exit("Compilazione non riuscita: leggi i messaggi qui sopra.")
    build = PROJECT / ".pio" / "build" / ENV
    boot_app0 = Path.home() / ".platformio" / "packages" / "framework-arduinoespressif32" / "tools" / "partitions" / "boot_app0.bin"
    parts = [("0x1000", build / "bootloader.bin"), ("0x8000", build / "partitions.bin"),
             ("0xe000", boot_app0), ("0x10000", build / "firmware.bin")]
    missing = [str(f) for _, f in parts if not f.exists()]
    if missing:
        sys.exit("Mancano: " + ", ".join(missing))
    args = ["--chip", "esp32", "merge_bin", "-o", str(OUT), "--flash_mode", "dio", "--flash_freq", "40m", "--flash_size", "4MB"]
    for off, f in parts:
        args += [off, str(f)]
    print("Unisco in un file solo…")
    exe = Path.home() / ".platformio" / "packages" / "tool-esptool" / ("esptool.exe" if sys.platform == "win32" else "esptool")
    cmd = [str(exe), *args] if exe.exists() else [*p, "pkg", "exec", "-p", "tool-esptoolpy", "--", "esptool.py", *args]
    if subprocess.run(cmd, cwd=str(PROJECT)).returncode != 0:      # (pio pkg exec has no -d: it runs in PROJECT)
        sys.exit("Unione non riuscita: leggi i messaggi qui sopra.")
    print(f"Fatto: {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
