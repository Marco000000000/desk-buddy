# Builds dist\Installa Clawdy.exe: one file with the whole app inside (see installa.py).
# First build the app as usual (PyInstaller deskbuddy_windows.spec into %LOCALAPPDATA%\DeskBuddyBuild\dist), then:
#   powershell -File tools\installer\build_installer.ps1
# GitHub Actions passes its own Python and app folder: -Py python -App dist\Clawdy
param(
    [string]$Py = (Join-Path $env:LOCALAPPDATA "DeskBuddyBuild\venv\Scripts\python.exe"),
    [string]$App = (Join-Path $env:LOCALAPPDATA "DeskBuddyBuild\dist\Clawdy")
)
$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$Work = Join-Path ([System.IO.Path]::GetTempPath()) "ClawdyInstaller"
if (-not (Test-Path (Join-Path $App "Clawdy.exe"))) { throw "Manca l'app compilata in ${App} (compilala prima)." }
New-Item -ItemType Directory -Force $Work | Out-Null
Remove-Item (Join-Path $Work "payload.zip") -ErrorAction SilentlyContinue
Compress-Archive -Path (Join-Path $App "*") -DestinationPath (Join-Path $Work "payload.zip")
& $Py -c "import sys; sys.path.insert(0, r'$Root'); import deskbuddy; print(deskbuddy.__version__)" | Set-Content -Encoding ascii (Join-Path $Work "version.txt")
$Icon = Join-Path $Root "deskbuddy\icon.ico"
& $Py -m PyInstaller --noconfirm --onefile --windowed --name "Installa Clawdy" --icon $Icon `
    --add-data "$(Join-Path $Work 'payload.zip');." --add-data "$(Join-Path $Work 'version.txt');." --add-data "$Icon;." `
    --distpath (Join-Path $Root "dist") --workpath (Join-Path $Work "build") --specpath $Work `
    (Join-Path $Root "tools\installer\installa.py")
Get-Item (Join-Path $Root "dist\Installa Clawdy.exe") | Select-Object Name, @{n="MB"; e={[math]::Round($_.Length / 1MB, 1)}}
