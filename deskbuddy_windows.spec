# PyInstaller: l'app per Windows, due programmi che condividono le stesse librerie.
#
#   Clawdy.exe         la finestra dell'app (senza console)
#   DeskBuddyHook.exe  quello che chiamano gli hook e la status line di Claude Code: deve avere
#                      la console, perche' Claude Code legge quello che scrive su stdout
#                      (nome interno: gli hook gia' collegati si riconoscono da "deskbuddy")
#
#   Tutto nella cartella dist\Clawdy.
#
#   pyinstaller deskbuddy_windows.spec --noconfirm        (o compila_windows.bat)

from PyInstaller.utils.hooks import collect_all

datas = [("deskbuddy/web", "deskbuddy/web")]
binaries = []
hidden = ["deskbuddy.server", "deskbuddy.desktop", "deskbuddy.gif_anim", "deskbuddy.clawd_import", "pystray._win32"]
for pkg in ("webview", "pythonnet", "clr_loader"):       # la finestra (WebView2 via .NET)
    try:
        d, b, h = collect_all(pkg)
        datas += d; binaries += b; hidden += h
    except Exception:
        pass

a = Analysis(["deskbuddy_cli.py"], datas=datas, binaries=binaries, hiddenimports=hidden,
             excludes=["unittest", "pydoc_data"])
pyz = PYZ(a.pure)

ICON = "deskbuddy/icon.ico"
gui = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Clawdy", console=False, icon=ICON)
hook = EXE(pyz, a.scripts, [], exclude_binaries=True, name="DeskBuddyHook", console=True, icon=ICON)
coll = COLLECT(gui, hook, a.binaries, a.datas, name="Clawdy")

