@echo off
rem Avvia Desk Buddy. La prima volta installa le librerie per finestra, USB, Bluetooth e GIF.
cd /d "%~dp0"
set PY=python
where python >nul 2>nul
if not %errorlevel%==0 set PY=py -3
%PY% -c "import serial, bleak, PIL, webview, pystray" >nul 2>nul
if not %errorlevel%==0 (
  echo Installo le librerie per finestra, USB, Bluetooth e GIF...
  %PY% -m pip install --user -r requirements.txt
)
%PY% deskbuddy_cli.py
pause
