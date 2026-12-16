"""Clawdy as a normal desktop app: its own window around the local page, plus a tray icon.

The page is the same one the browser used to show; here it lives in a native window
(pywebview: WebView2 on Windows). Closing the window hides it and Clawdy keeps
running in the tray (the hooks need it running); "Esci" in the tray menu quits for real.

Without pywebview (or without the WebView2 runtime) it falls back to the browser, so the
app always starts. Without pystray there is no tray, and closing the window quits.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import urllib.request

from . import __version__
from .config import PORT, data_dir
from .log import log

URL = f"http://127.0.0.1:{PORT}"
TITLE = "Clawdy"


def _quiet_stdio() -> None:
    """The windowed exe has no console: give print()/logging somewhere harmless to write."""
    for name in ("stdout", "stderr"):
        if getattr(sys, name, None) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))


def _unblock_own_dlls() -> int:
    """Removes the «downloaded from the internet» mark from the app's own DLLs (like «Proprietà → Sblocca»).

    When the app folder comes out of a downloaded zip, Windows marks every file; .NET then refuses
    to load Python.Runtime.dll and the WebView2 DLLs («Failed to resolve Python.Runtime.Loader.Initialize»)
    and the window falls back to the browser. Only the frozen app, only DLLs inside its own folder.
    """
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return 0
    from pathlib import Path
    n = 0
    for dll in Path(sys.executable).resolve().parent.rglob("*.dll"):
        try:
            os.remove(f"{dll}:Zone.Identifier")       # the mark is this alternate data stream
            n += 1
        except OSError:
            pass                                      # not marked (the usual case)
    if n:
        log.info("finestra: tolto il segno «scaricato da internet» da %d DLL dell'app", n)
    return n


def webview2_available() -> bool:
    if sys.platform != "win32":
        return True
    try:
        import winreg
    except ImportError:
        return False
    guid = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, sub in ((winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{guid}"),
                      (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{guid}"),
                      (winreg.HKEY_CURRENT_USER, rf"Software\Microsoft\EdgeUpdate\Clients\{guid}")):
        try:
            with winreg.OpenKey(root, sub) as k:
                if winreg.QueryValueEx(k, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            continue
    return False


def _ask_existing_to_show() -> bool:
    """Another Clawdy already owns the port: ask it to show its window, then we can exit."""
    try:
        req = urllib.request.Request(URL + "/api/window/show", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        return bool(json.loads(urllib.request.urlopen(req, timeout=2).read()).get("ok"))
    except Exception:  # noqa: BLE001
        return False


def tray_image(size: int = 64):
    """The little robot used for the tray icon (drawn, so no file is needed)."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((15, 2, 16, 5), fill=(255, 204, 64, 255))
    d.rectangle((14, 0, 17, 2), fill=(255, 204, 64, 255))
    d.rounded_rectangle((4, 6, 27, 27), radius=4, fill=(59, 184, 168, 255), outline=(31, 112, 104, 255))
    d.rectangle((9, 13, 13, 19), fill=(250, 250, 245, 255))
    d.rectangle((18, 13, 22, 19), fill=(250, 250, 245, 255))
    d.rectangle((11, 15, 13, 19), fill=(24, 28, 34, 255))
    d.rectangle((20, 15, 22, 19), fill=(24, 28, 34, 255))
    d.rectangle((13, 23, 18, 24), fill=(31, 112, 104, 255))
    return im.resize((size, size), Image.NEAREST)


def run() -> int:
    _quiet_stdio()
    from .server import run as run_browser, start_server

    _unblock_own_dlls()
    try:
        import webview
    except Exception as ex:  # noqa: BLE001 - not installed: browser mode
        log.info("finestra: pywebview non disponibile (%s): uso il browser", ex)
        run_browser(open_browser=True)
        return 0
    if not webview2_available():
        log.warning("finestra: manca il runtime WebView2: uso il browser")
        run_browser(open_browser=True)
        return 0

    log.info("==== Clawdy %s (finestra) · Python %s", __version__, sys.version.split()[0])
    httpd, app = start_server()
    if httpd is None:                                  # already running: show that one and leave
        if not _ask_existing_to_show():
            import webbrowser
            webbrowser.open(URL)
        return 0
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    state = {"quit": False, "tray": None, "pip": None, "browser": False}
    stop = threading.Event()                           # set by «Esci»: ends the browser fallback below
    window = webview.create_window(TITLE, URL, width=520, height=900, min_size=(380, 560))

    def show() -> None:
        if state["browser"]:                           # no window: «Apri Clawdy» opens the page
            import webbrowser
            webbrowser.open(URL)
            return
        try:
            window.show()
            window.restore()
        except Exception:  # noqa: BLE001
            pass
    app.show_window = show

    from .pip_window import Pip
    pip = Pip(app, log)

    def toggle_pip() -> bool:
        """The board's picture in a small native window that stays on top of the others. Returns whether it is open now."""
        if pip.is_open():
            pip.close()
            return False
        return pip.open()
    app.toggle_pip = toggle_pip

    app.pip_closed = lambda: None

    def quit_app(*_a) -> None:
        state["quit"] = True
        stop.set()
        t = state["tray"]
        if t is not None:
            try:
                t.stop()
            except Exception:  # noqa: BLE001
                pass
        pip.close()
        try:
            window.destroy()
        except Exception:  # noqa: BLE001
            pass

    app.quit_app = quit_app

    # tray icon (optional)
    try:
        import pystray
        menu = pystray.Menu(pystray.MenuItem("Apri Clawdy", lambda *_: show(), default=True),
                            pystray.MenuItem("Schermino sempre in vista", lambda *_: toggle_pip()),
                            pystray.MenuItem("Esci", quit_app))
        state["tray"] = pystray.Icon("deskbuddy", tray_image(), TITLE, menu)
        state["tray"].run_detached()
    except Exception as ex:  # noqa: BLE001
        log.info("area di notifica non disponibile (%s): chiudere la finestra chiude l'app", ex)

    def on_closing():
        if state["quit"] or state["tray"] is None:
            return True                                # really close
        window.hide()                                  # stay in the tray: the hooks need the app
        return False
    window.events.closing += on_closing

    try:
        webview.settings["ALLOW_DOWNLOADS"] = True     # the .dba / .h buttons
    except Exception:  # noqa: BLE001
        pass
    storage = data_dir() / "webview"                   # keeps the theme and other page settings
    storage.mkdir(parents=True, exist_ok=True)
    try:
        webview.start(gui="edgechromium" if sys.platform == "win32" else None, private_mode=False,
                      storage_path=str(storage))
    except Exception as ex:  # noqa: BLE001 - the window could not open: browser mode
        log.warning("finestra non aperta (%s): uso il browser", ex)
        state["browser"] = True
        import webbrowser
        webbrowser.open(URL)
        try:
            while not stop.wait(1):                    # keep serving until «Esci» (tray or page)
                pass
        except KeyboardInterrupt:
            pass
    finally:
        t = state["tray"]
        if t is not None:
            try:
                t.stop()
            except Exception:  # noqa: BLE001
                pass
        try:
            httpd.shutdown()
        except Exception:  # noqa: BLE001
            pass
        for link in (getattr(app, "device", None) and (app.device.usb, app.device.ble)) or ():
            try:
                link.close()                           # free the USB port and the Bluetooth connection
            except Exception:  # noqa: BLE001
                pass
    log.info("==== Clawdy chiuso")
    # the small tkinter window lives in its own thread: at interpreter shutdown Tcl can hang and keep the process alive
    # (it happened: window closed, DeskBuddy.exe still running and holding the files), so leave for real
    os._exit(0)
