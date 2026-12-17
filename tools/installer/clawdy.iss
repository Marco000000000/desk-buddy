; «Installa Clawdy.exe» con Inno Setup 6 (https://jrsoftware.org/isinfo.php): un installatore normale,
; che Windows conosce, senza PowerShell nascosto né processi chiusi a forza (quelli di prima li faceva bloccare).
;
;   ISCC /DAppVer=1.3 /DAppDir=C:\...\dist\Clawdy /DOutDir=C:\...\dist tools\installer\clawdy.iss
;   (lo fa GitHub Actions; in locale: tools\installer\build_installer.ps1)
;
; Cosa fa: chiude Clawdy se è aperto (gli chiede di uscire, come «Esci»), copia l'app in
; %LOCALAPPDATA%\Programs\Clawdy (senza permessi di amministratore), crea le icone (Start, e se vuoi desktop
; e avvio con Windows, questo spento di serie), collega Claude Code e si registra in «App installate».
; Toglie le versioni di prima (Programs\DeskBuddy, le vecchie icone, la vecchia voce di disinstallazione).
; Le impostazioni in %APPDATA%\DeskBuddy restano, anche disinstallando.

#ifndef AppVer
  #define AppVer "dev"
#endif
#ifndef AppDir
  #define AppDir "..\..\dist\Clawdy"
#endif
#ifndef OutDir
  #define OutDir "..\..\dist"
#endif

[Setup]
AppId={{B9E28A9E-FEE4-4628-B423-016A678FE039}
AppName=Clawdy
AppVersion={#AppVer}
AppVerName=Clawdy {#AppVer}
AppPublisher=Clawdy
DefaultDirName={autopf}\Clawdy
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir={#OutDir}
OutputBaseFilename=Installa Clawdy
SetupIconFile=..\..\deskbuddy\icon.ico
UninstallDisplayIcon={app}\Clawdy.exe
UninstallDisplayName=Clawdy
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no

[Languages]
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktop"; Description: "Icona sul desktop"
Name: "autostart"; Description: "Avvia Clawdy insieme a Windows"; Flags: unchecked
Name: "claude"; Description: "Collega Claude Code"; Check: ClaudeCodePresent

[InstallDelete]
; la versione 1.1 e prima: un'altra cartella e altri nomi
Type: filesandordirs; Name: "{localappdata}\Programs\DeskBuddy"
Type: files; Name: "{userdesktop}\Desk Buddy.lnk"
Type: files; Name: "{userprograms}\Desk Buddy.lnk"
Type: files; Name: "{userstartup}\Desk Buddy.lnk"
; l'installatore di prima: le sue icone (si rifanno qui sotto quelle scelte) e i suoi file
Type: files; Name: "{userdesktop}\Clawdy.lnk"
Type: files; Name: "{userstartup}\Clawdy.lnk"
Type: files; Name: "{app}\uninstall.cmd"
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#AppDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Clawdy"; Filename: "{app}\Clawdy.exe"
Name: "{autodesktop}\Clawdy"; Filename: "{app}\Clawdy.exe"; Tasks: desktop
Name: "{userstartup}\Clawdy"; Filename: "{app}\Clawdy.exe"; Tasks: autostart

[Run]
Filename: "{app}\Clawdy.exe"; Description: "Apri Clawdy"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; toglie hook e status line da Claude Code (con una copia di sicurezza di settings.json, come il pulsante «Scollega»)
Filename: "{app}\DeskBuddyHook.exe"; Parameters: "uninstall"; Flags: runhidden; RunOnceId: "ScollegaClaudeCode"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
{ Le caselle da spuntare (scelte e «Apri Clawdy» alla fine): con lo stile moderno e lo schermo ingrandito
  il quadratino finiva tagliato a metà sul bordo sinistro. Un po' di spazio prima, e un po' più larghe. }
procedure RoomForBoxes(L: TNewCheckListBox);
begin
  L.Left := L.Left + ScaleX(8);
  L.Width := L.Width - ScaleX(8);
  L.Offset := ScaleX(6);
end;

procedure InitializeWizard;
begin
  RoomForBoxes(WizardForm.TasksList);
  RoomForBoxes(WizardForm.RunList);
end;

function ClaudeCodePresent: Boolean;
begin
  Result := DirExists(ExpandConstant('{%USERPROFILE}\.claude')) or FileExists(ExpandConstant('{%USERPROFILE}\.claude.json'));
end;

{ Claude Code chiama già il nostro hook (da qualunque cartella): va ricollegato a quella nuova }
function HooksConnected: Boolean;
var
  S: AnsiString;
begin
  Result := False;
  if LoadStringFromFile(ExpandConstant('{%USERPROFILE}\.claude\settings.json'), S) then
    Result := Pos('deskbuddyhook', Lowercase(String(S))) > 0;
end;

{ Chiede a Clawdy aperto di uscire, come «Esci» (anche una versione vecchia in un'altra cartella) }
procedure AskClawdyToQuit;
var
  Http: Variant;
begin
  try
    Http := CreateOleObject('WinHttp.WinHttpRequest.5.1');
    Http.SetTimeouts(1000, 1000, 2000, 2000);
    Http.Open('POST', 'http://127.0.0.1:47321/api/quit', False);
    Http.SetRequestHeader('Content-Type', 'application/json');
    Http.Send('{}');
    Sleep(2500);
  except
    { non è aperto }
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  AskClawdyToQuit;
  Result := '';
end;

function InitializeUninstall: Boolean;
begin
  AskClawdyToQuit;
  Result := True;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Code: Integer;
begin
  if CurStep = ssInstall then
    RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\DeskBuddy');
  if (CurStep = ssPostInstall) and ClaudeCodePresent and (WizardIsTaskSelected('claude') or HooksConnected) then
    if Exec(ExpandConstant('{app}\DeskBuddyHook.exe'), 'install', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 2) then
      SuppressibleMsgBox('Non trovo Claude Code su questo PC: installalo, poi premi «Collega» nell''app Clawdy.',
        mbInformation, MB_OK, IDOK);
end;
