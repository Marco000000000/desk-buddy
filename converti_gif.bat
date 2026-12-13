@echo off
rem Trascina una o piu GIF su questo file: crea .dba, .h e anteprima accanto alla GIF.
cd /d "%~dp0"
set PY=python
where python >nul 2>nul
if not %errorlevel%==0 set PY=py -3
%PY% -c "import PIL" >nul 2>nul
if not %errorlevel%==0 (
  echo Installo Pillow...
  %PY% -m pip install --user pillow
)
if "%~1"=="" (
  echo Trascina una GIF su converti_gif.bat oppure: converti_gif.bat file.gif --larghezza 30
  pause
  exit /b
)
%PY% -m deskbuddy.gif_anim %*
pause
