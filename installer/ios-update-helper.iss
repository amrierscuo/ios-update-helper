; iOS Update Helper - Inno Setup 6 script.
; SPDX-License-Identifier: GPL-3.0-or-later
;
; Build after PyInstaller (see docs/development/building.md):
;   iscc installer\ios-update-helper.iss
;
; What this installer does and does not do:
; - Installs per user by default (no administrator rights). An all-users install is possible only with
;   the /ALLUSERS command line switch.
; - Never installs, replaces or removes drivers. The optional "driver diagnostics" only runs the
;   read-only command "iuh drivers status".
; - Refuses to upgrade or uninstall while an update or backup is running.
; - Keeps user data on uninstall: the driver journal and update logs in %LOCALAPPDATA%\ios-update-helper,
;   and any firmware files or backups, which are always stored in folders the user chose.
; - Does not bundle Apple software, firmware or third-party driver packages.

#define AppName "iOS Update Helper"
#ifndef AppVersion
  #define AppVersion "0.2.0"
#endif
#define AppExe "iuh.exe"
#define AppDataFolder "ios-update-helper"
; PyInstaller 6 one-folder builds keep everything except the executable in "_internal".
#define Internal "_internal"
#define DistDir "..\dist\ios-update-helper"

; Exit codes of "iuh status" (see src/ios_update_helper/cli.py).
#define StatusBusy 10
#define StatusDriverChanges 11

[Setup]
AppId={{6C2F7E1B-1D7A-4B83-9E0A-2E5A7C4B9F10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=iOS Update Helper contributors
AppPublisherURL=https://github.com/amrierscuo/ios-update-helper
AppSupportURL=https://github.com/amrierscuo/ios-update-helper/issues
AppCopyright=Copyright (C) iOS Update Helper contributors. GPL-3.0-or-later.
VersionInfoVersion={#AppVersion}.0
VersionInfoDescription={#AppName} setup
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
AllowNoIcons=yes
DisableProgramGroupPage=auto
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=commandline
; Windows 10 version 1809 (build 17763) or later, x64 only.
MinVersion=10.0.17763
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=ios-update-helper-{#AppVersion}-setup-x64
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName} {#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
SetupLogging=yes
UninstallLogging=yes
CloseApplications=yes
RestartApplications=no
ShowLanguageDialog=auto
UsePreviousLanguage=yes
UsePreviousSetupType=yes
UsePreviousTasks=yes

[Languages]
; English is the default. The other languages use the translations shipped with Inno Setup plus the
; installer-specific messages in installer\languages.
Name: "en"; MessagesFile: "compiler:Default.isl,languages\en.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl,languages\it.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl,languages\fr.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl,languages\de.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl,languages\es.isl"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl,languages\ja.isl"

[Types]
Name: "full"; Description: "{cm:TypeFull}"
Name: "compact"; Description: "{cm:TypeCompact}"
Name: "custom"; Description: "{cm:TypeCustom}"; Flags: iscustom

[Components]
Name: "program"; Description: "{cm:CompProgram}"; Types: full compact custom; Flags: fixed
Name: "driverhelper"; Description: "{cm:CompDriverHelper}"; Types: full
Name: "docs"; Description: "{cm:CompDocs}"; Types: full

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; The application. The native driver helper is a separate component.
Source: "{#DistDir}\*"; DestDir: "{app}"; Components: program; \
  Excludes: "\{#Internal}\ios_update_helper\bin\iuh-driverctl.exe,portable.marker"; \
  Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#DistDir}\{#Internal}\ios_update_helper\bin\iuh-driverctl.exe"; \
  DestDir: "{app}\{#Internal}\ios_update_helper\bin"; Components: driverhelper; Flags: ignoreversion
; Quick-start guides (English README plus the localized guides).
Source: "..\README.md"; DestDir: "{app}\docs"; DestName: "en.md"; Components: docs; Flags: ignoreversion
Source: "..\docs\languages\*.md"; DestDir: "{app}\docs"; Components: docs; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Components: program; Flags: ignoreversion

[InstallDelete]
; Files of an older version that are no longer part of the build. Only inside the program folder.
Type: filesandordirs; Name: "{app}\{#Internal}\scripts"

[Icons]
Name: "{group}\{cm:IconDashboard}"; Filename: "{app}\{#AppExe}"; Parameters: "dashboard"; \
  WorkingDir: "{userdocs}"; Comment: "{cm:IconDashboardComment}"
Name: "{group}\{cm:IconPrompt}"; Filename: "{cmd}"; Parameters: "/k ""{app}\{#AppExe}"" --help"; \
  WorkingDir: "{userdocs}"
Name: "{group}\{cm:IconDocs}"; Filename: "{app}\docs\{cm:QuickStartFile}"; Components: docs
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Parameters: "dashboard"; \
  WorkingDir: "{userdocs}"; Tasks: desktopicon

[Run]
; Optional, read-only driver diagnostics. Changes nothing.
Filename: "{cmd}"; Parameters: "/k ""{app}\{#AppExe}"" drivers status"; \
  Description: "{cm:RunDiagnostics}"; Flags: postinstall unchecked nowait skipifsilent
Filename: "{app}\{#AppExe}"; Parameters: "dashboard"; Description: "{cm:RunDashboard}"; \
  Flags: postinstall nowait skipifsilent

[UninstallRun]
; Stops a running Recovery Mode watcher, if any. Driver bindings and packages are left as they are; the
; uninstaller warns first when journaled driver changes have not been undone.
Filename: "{app}\{#AppExe}"; Parameters: "drivers stop"; Flags: runhidden; RunOnceId: "StopWatcher"

[Code]
var
  PrereqPage: TOutputMsgMemoWizardPage;
  PreviousVersion: String;

const
  UninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{6C2F7E1B-1D7A-4B83-9E0A-2E5A7C4B9F10}_is1';

{ ---------------------------------------------------------------- previous installation }

function FindPreviousInstall(var Version, Dir: String): Boolean;
var
  Root: Integer;
begin
  Result := False;
  if IsAdminInstallMode then Root := HKLM else Root := HKCU;
  if RegQueryStringValue(Root, UninstallKey, 'DisplayVersion', Version) then
  begin
    RegQueryStringValue(Root, UninstallKey, 'InstallLocation', Dir);
    Result := True;
  end;
end;

function IsDowngrade(const Installed: String): Boolean;
var
  A, B: Int64;
begin
  Result := False;
  if StrToVersion(Installed, A) and StrToVersion('{#AppVersion}', B) then
    Result := ComparePackedVersion(A, B) > 0;
end;

{ ---------------------------------------------------------------- "iuh status" }

{ Runs "iuh status --quiet" from an installed copy. Returns -1 when it cannot be run (for example an
  older version without the command); callers treat that as "unknown" and continue. }
function QueryAppStatus(const Exe: String): Integer;
var
  Code: Integer;
begin
  Result := -1;
  if not FileExists(Exe) then Exit;
  if Exec(Exe, 'status --quiet', '', SW_HIDE, ewWaitUntilTerminated, Code) then
    Result := Code;
  Log(Format('iuh status returned %d', [Result]));
end;

{ ---------------------------------------------------------------- prerequisites }

function PowerShellVersion(): String;
begin
  if not RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\PowerShell\3\PowerShellEngine',
                             'PowerShellVersion', Result) then
    Result := '';
end;

{ The Apple Devices app (Microsoft Store) installs the AppleLowerFilter/AppleKmdfFilter USB drivers;
  iTunes installs the "Apple Mobile Device Service". Either provides the normal-mode USB driver. }
function AppleUsbDriverPresent(): Boolean;
begin
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\AppleLowerFilter') or
            RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\AppleKmdfFilter') or
            RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\Apple Mobile Device Service');
end;

function WindowsDescription(): String;
var
  V: TWindowsVersion;
begin
  GetWindowsVersionEx(V);
  Result := Format('%d.%d build %d', [V.Major, V.Minor, V.Build]);
  if V.Build >= 22000 then Result := 'Windows 11 (' + Result + ')'
  else Result := 'Windows 10 (' + Result + ')';
end;

function Mark(Ok: Boolean): String;
begin
  if Ok then Result := '[OK]  ' else Result := '[!]   ';
end;

function BuildPrereqReport(): String;
var
  Ps: String;
  AppleOk, PsOk: Boolean;
begin
  Ps := PowerShellVersion();
  PsOk := Copy(Ps, 1, 3) = '5.1';
  AppleOk := AppleUsbDriverPresent();
  Log('Prerequisites: ' + WindowsDescription() + ', 64-bit=' + IntToStr(Ord(IsWin64)) +
      ', PowerShell=' + Ps + ', Apple USB driver=' + IntToStr(Ord(AppleOk)));

  Result := Mark(True) + FmtMessage(CustomMessage('PrereqWindows'), [WindowsDescription()]) + #13#10 +
            Mark(IsWin64) + CustomMessage('PrereqArch') + #13#10;
  if PsOk then
    Result := Result + Mark(True) + FmtMessage(CustomMessage('PrereqPowerShell'), [Ps]) + #13#10
  else
    Result := Result + Mark(False) + CustomMessage('PrereqPowerShellMissing') + #13#10;
  if AppleOk then
    Result := Result + Mark(True) + CustomMessage('PrereqApple') + #13#10
  else
    Result := Result + Mark(False) + CustomMessage('PrereqAppleMissing') + #13#10;
  Result := Result + #13#10 + CustomMessage('PrereqDisk') + #13#10;
  if PreviousVersion <> '' then
    Result := Result + #13#10 + FmtMessage(CustomMessage('UpgradeFrom'), [PreviousVersion]) + #13#10;
  Result := Result + #13#10 + CustomMessage('PrereqNoDrivers');
end;

{ ---------------------------------------------------------------- setup events }

function InitializeSetup(): Boolean;
var
  Dir: String;
begin
  Result := True;
  PreviousVersion := '';
  if FindPreviousInstall(PreviousVersion, Dir) then
  begin
    Log('Previous installation: ' + PreviousVersion);
    if IsDowngrade(PreviousVersion) then
      Result := SuppressibleMsgBox(FmtMessage(CustomMessage('Downgrade'), [PreviousVersion]),
                                   mbConfirmation, MB_YESNO, IDNO) = IDYES;
  end;
end;

procedure InitializeWizard();
begin
  PrereqPage := CreateOutputMsgMemoPage(wpSelectDir, CustomMessage('PrereqTitle'),
    CustomMessage('PrereqSubtitle'), CustomMessage('PrereqIntro'), BuildPrereqReport());
end;

{ Runs right before files are copied: an upgrade must not replace the program while it is restoring a
  device or making a backup. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if QueryAppStatus(ExpandConstant('{app}\{#AppExe}')) = {#StatusBusy} then
    Result := CustomMessage('BusyInstall');
end;

{ ---------------------------------------------------------------- uninstall events }

function InitializeUninstall(): Boolean;
var
  Status: Integer;
begin
  Result := True;
  Status := QueryAppStatus(ExpandConstant('{app}\{#AppExe}'));
  if Status = {#StatusBusy} then
  begin
    SuppressibleMsgBox(CustomMessage('BusyUninstall'), mbError, MB_OK, IDOK);
    Result := False;
  end
  else if Status = {#StatusDriverChanges} then
    Result := SuppressibleMsgBox(CustomMessage('PendingDrivers'), mbConfirmation, MB_YESNO, IDNO) = IDYES;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\{#AppDataFolder}');
    Log('User data kept: ' + DataDir);
    if DirExists(DataDir) then
      SuppressibleMsgBox(FmtMessage(CustomMessage('DataKept'), [DataDir]), mbInformation, MB_OK, IDOK);
  end;
end;
