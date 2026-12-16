"""«Installa Clawdy.exe»: one file that installs the app on Windows, with nothing else needed.

It carries the whole app (dist\\Clawdy, zipped as payload.zip inside the exe) and:
  - closes Clawdy if it is running, then copies the app to %LOCALAPPDATA%\\Programs\\Clawdy (no admin rights;
    an older install in Programs\\DeskBuddy is removed);
  - makes the Start menu shortcut, and if wanted the desktop one and the start with Windows;
  - connects Claude Code (hooks + status line, the same as the «Collega» button) if Claude Code is installed;
  - registers itself in Windows' «App installate», with an uninstaller (uninstall.cmd) that undoes all of it.
The settings in %APPDATA%\\DeskBuddy are kept, so an update or a reinstall keeps them.

Built by tools/installer/build_installer.ps1 (PyInstaller, one file, with the app's icon).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import winreg
import zipfile
from pathlib import Path

APP = "Clawdy"
TARGET = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Programs" / "Clawdy"
OLD_TARGET = TARGET.with_name("DeskBuddy")                # where versions before 1.2 were installed
EXE = "Clawdy.exe"                                        # the window (DeskBuddy.exe before 1.2)
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\DeskBuddy"
NO_WINDOW = 0x08000000                                     # CREATE_NO_WINDOW: helper commands without a black window


def payload() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "payload.zip"


def version() -> str:
    try:
        return (Path(getattr(sys, "_MEIPASS", ".")) / "version.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def folder(name: str) -> Path:
    """A Windows folder (Desktop, Programs, Startup), asked to Windows itself (the desktop can be on OneDrive)."""
    out = subprocess.run(["powershell", "-NoProfile", "-Command", f"[Environment]::GetFolderPath('{name}')"],
                         capture_output=True, text=True, creationflags=NO_WINDOW)
    return Path(out.stdout.strip())


def shortcut(lnk: Path, target: Path) -> None:
    lnk.parent.mkdir(parents=True, exist_ok=True)
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{l}');$s.TargetPath='{t}';"
          "$s.WorkingDirectory='{w}';$s.IconLocation='{t},0';$s.Description='Clawdy';$s.Save()").format(
        l=str(lnk).replace("'", "''"), t=str(target).replace("'", "''"), w=str(target.parent).replace("'", "''"))
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=NO_WINDOW, check=False)


def close_running() -> None:
    """Asks the running app to close (as «Chiudi Clawdy» does), then makes sure it is gone."""
    try:
        req = urllib.request.Request("http://127.0.0.1:47321/api/quit", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json", "Host": "127.0.0.1:47321"})
        urllib.request.urlopen(req, timeout=3).read()
        time.sleep(3)
    except Exception:  # noqa: BLE001 - not running
        pass
    for exe in (EXE, "DeskBuddy.exe", "DeskBuddyHook.exe"):
        subprocess.run(["taskkill", "/IM", exe, "/F"], capture_output=True, creationflags=NO_WINDOW)
    time.sleep(1)


def claude_code_present() -> bool:
    return (Path.home() / ".claude").is_dir() or (Path.home() / ".claude.json").exists()


def hooks_connected() -> bool:
    """Claude Code already calls our hook exe (wherever it was): its path must follow the new folder."""
    try:
        return "deskbuddyhook" in (Path.home() / ".claude" / "settings.json").read_text(encoding="utf-8").lower()
    except OSError:
        return False


def install(desktop: bool, autostart: bool, claude: bool, step) -> str:
    """Returns a note for the last line of the window ("" = nothing to say)."""
    note = ""
    step("Chiudo Clawdy, se è aperto…")
    close_running()
    step("Copio l'app…")
    for old in (TARGET, OLD_TARGET):
        if old.exists():
            shutil.rmtree(old, ignore_errors=True)
    TARGET.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(payload()) as z:
        z.extractall(TARGET)
    exe = TARGET / EXE
    if not exe.exists():                                    # the zip may hold the Clawdy folder itself
        inner = TARGET / "Clawdy"
        if (inner / EXE).exists():
            for p in inner.iterdir():
                shutil.move(str(p), str(TARGET / p.name))
            inner.rmdir()
    step("Creo le icone…")
    for old in ("Programs", "Desktop", "Startup"):           # the shortcuts of before the new name (Desk Buddy)
        try:
            (folder(old) / "Desk Buddy.lnk").unlink()
        except OSError:
            pass
    links = [folder("Programs") / f"{APP}.lnk"]
    shortcut(links[0], exe)
    if desktop:
        links.append(folder("Desktop") / f"{APP}.lnk")
        shortcut(links[-1], exe)
    if autostart:
        links.append(folder("Startup") / f"{APP}.lnk")
        shortcut(links[-1], exe)
    if (claude or hooks_connected()) and claude_code_present():
        step("Collego Claude Code…")
        res = subprocess.run([str(TARGET / "DeskBuddyHook.exe"), "install"], capture_output=True, creationflags=NO_WINDOW)
        if res.returncode == 2:                             # the claude program is not on this PC
            note = "Non trovo Claude Code su questo PC: installalo, poi premi «Collega» nell'app."
    step("La registro fra le app installate…")
    lines = ["@echo off", "rem Disinstalla Clawdy (creato dall'installatore)",
             f'taskkill /IM {EXE} /F >nul 2>&1',
             f'"{TARGET / "DeskBuddyHook.exe"}" uninstall >nul 2>&1']
    lines += [f'del "{l}" >nul 2>&1' for l in links]
    lines += [f'reg delete "HKCU\\{UNINSTALL_KEY}" /f >nul 2>&1',
              # the folder holds this very script: it is removed a moment later, by a hidden PowerShell
              f'start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep 2; Remove-Item -LiteralPath \'{TARGET}\' -Recurse -Force"']
    (TARGET / "uninstall.cmd").write_text("\n".join(lines) + "\n", encoding="mbcs")   # (text mode: \n becomes \r\n)
    size_kb = sum(f.stat().st_size for f in TARGET.rglob("*") if f.is_file()) // 1024
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
        for name, val in (("DisplayName", APP), ("DisplayIcon", f"{exe},0"), ("Publisher", APP),
                          ("DisplayVersion", version()), ("InstallLocation", str(TARGET)),
                          ("UninstallString", f'cmd /c "{TARGET / "uninstall.cmd"}"')):
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)
        for name, val in (("NoModify", 1), ("NoRepair", 1), ("EstimatedSize", size_kb)):
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, val)
    return note


def installed() -> bool:
    return (TARGET / EXE).exists()


# ---------- the window ----------
def main() -> None:
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Installa Clawdy")
    root.resizable(False, False)
    try:
        root.iconbitmap(str(Path(getattr(sys, "_MEIPASS", ".")) / "icon.ico"))
    except Exception:  # noqa: BLE001
        pass
    pad = {"padx": 22}
    font = ("Segoe UI", 10)
    tk.Label(root, text="Clawdy", font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(18, 0), **pad)
    again = installed()
    tk.Label(root, text=("Clawdy è già installato: lo aggiorno alla versione nuova.\nLe tue impostazioni restano." if again
                         else "Il compagno da scrivania che segue Claude Code.\nNon serve installare nient'altro."),
             font=font, justify="left").pack(anchor="w", pady=(4, 12), **pad)
    v_desk, v_auto = tk.BooleanVar(value=True), tk.BooleanVar(value=True)
    v_cc = tk.BooleanVar(value=claude_code_present())
    for text, var, ok in (("Icona sul desktop", v_desk, True), ("Avvia Clawdy insieme a Windows", v_auto, True),
                          ("Collega Claude Code" + ("" if claude_code_present() else " (non l'ho trovato su questo PC)"), v_cc,
                           claude_code_present())):
        cb = tk.Checkbutton(root, text=text, variable=var, font=font, anchor="w")
        if not ok:
            cb.configure(state="disabled")
        cb.pack(anchor="w", **pad)
    status = tk.Label(root, text="", font=font, fg="#555")
    status.pack(anchor="w", pady=(12, 0), **pad)
    bar = ttk.Progressbar(root, mode="indeterminate", length=360)
    bar.pack(pady=(6, 0), **pad)
    btns = tk.Frame(root)
    btns.pack(fill="x", pady=16, **pad)
    go = tk.Button(btns, text="Aggiorna" if again else "Installa", font=("Segoe UI", 10, "bold"), width=14,
                   bg="#c8641e", fg="white", activebackground="#a85016", activeforeground="white", relief="flat")
    go.pack(side="right")
    close = tk.Button(btns, text="Annulla", font=font, width=10, relief="flat", command=root.destroy)
    close.pack(side="right", padx=8)

    def step(text):
        root.after(0, lambda: status.configure(text=text))

    def done(err, note=""):
        bar.stop()
        if err:
            status.configure(text="Non sono riuscito a installarla: " + err, fg="#b83a2e")
            go.configure(state="normal")
            return
        status.configure(text="Fatto! Clawdy è installato e si sta aprendo." + ("\n" + note if note else ""),
                         fg="#b8641e" if note else "#237a4b", justify="left")
        close.configure(text="Chiudi")
        go.pack_forget()
        subprocess.Popen([str(TARGET / EXE)], cwd=str(TARGET))

    def run():
        go.configure(state="disabled")
        bar.start(12)

        def work():
            try:
                note = install(v_desk.get(), v_auto.get(), v_cc.get(), step)
                root.after(0, lambda: done("", note))
            except Exception as ex:  # noqa: BLE001 - shown in the window, in plain words
                root.after(0, lambda: done(str(ex)))
        threading.Thread(target=work, daemon=True).start()

    go.configure(command=run)
    root.mainloop()


if __name__ == "__main__":
    main()
