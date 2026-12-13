@echo off
rem Crea dist\DeskBuddy-windows.zip: l'app per Windows, che non richiede Python per essere usata.
rem Da rifare dopo ogni modifica al codice. Servono Python 3.10+ e Internet (installa PyInstaller).
cd /d "%~dp0"
set PY=python
where python >nul 2>nul
if not %errorlevel%==0 set PY=py -3
echo Installo gli strumenti di compilazione...
%PY% -m pip install --user --quiet -r requirements.txt pyinstaller
if not %errorlevel%==0 goto errore
echo Compilo (un minuto circa)...
%PY% -m PyInstaller deskbuddy_windows.spec --noconfirm
if not %errorlevel%==0 goto errore
powershell -NoProfile -Command "Compress-Archive -Path dist\DeskBuddy -DestinationPath dist\DeskBuddy-windows.zip -Force"
if not %errorlevel%==0 goto errore
echo.
echo Fatto: dist\DeskBuddy-windows.zip  (estrailo in una cartella che non sposterai e avvia DeskBuddy.exe)
pause
exit /b 0
:errore
echo.
echo Qualcosa e' andato storto: leggi i messaggi qui sopra.
pause
exit /b 1
