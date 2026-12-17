# Builds dist\Installa Clawdy.exe with Inno Setup 6 (tools\installer\clawdy.iss): a normal installer, no PowerShell
# tricks inside (the old one-file PyInstaller installer was blocked by Windows security).
# First build the app (compila_windows.bat, or PyInstaller deskbuddy_windows.spec -> dist\Clawdy), then:
#   powershell -File tools\installer\build_installer.ps1
# Needs Inno Setup 6 (winget install JRSoftware.InnoSetup). GitHub Actions: -App dist\Clawdy -Version 1.3
param([string]$App = "", [string]$Version = "")
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
if (-not $App) { $App = Join-Path $Root "dist\Clawdy" }
$App = (Resolve-Path $App).Path
if (-not (Test-Path (Join-Path $App "Clawdy.exe"))) { throw "Manca l'app compilata in $App (compilala prima)." }
if (-not $Version) {
    $Version = (Select-String -Path (Join-Path $Root "deskbuddy\__init__.py") -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value
}
$Iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
          "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) { throw "Manca Inno Setup 6: installalo (winget install JRSoftware.InnoSetup) e riprova." }
$Out = Join-Path $Root "dist"
& $Iscc /Qp "/DAppVer=$Version" "/DAppDir=$App" "/DOutDir=$Out" (Join-Path $PSScriptRoot "clawdy.iss")
if ($LASTEXITCODE) { throw "Inno Setup non e' riuscito (codice $LASTEXITCODE)." }
Get-Item (Join-Path $Out "Installa Clawdy.exe") | Select-Object Name, @{n="MB"; e={[math]::Round($_.Length / 1MB, 1)}}
