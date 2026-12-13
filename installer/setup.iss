#define AppVersion "0.9.3"
[Setup]
AppId={{4D884D63-5162-4E95-B2BD-DF6978C92E5F}
AppName=Smart Zhuyin
AppVersion={#AppVersion}
DefaultDirName={commonpf32}\SmartZhuyin
DefaultGroupName=Smart Zhuyin
OutputDir=..\dist
OutputBaseFilename=SmartZhuyin-{#AppVersion}-setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=admin
MinVersion=10.0
WizardStyle=modern
UninstallDisplayIcon={app}\icon.ico
CloseApplications=no
SetupLogging=yes

[Files]
Source: "..\smartzhuyin\*"; DestDir: "{code:PimeRoot}\python\input_methods\smartzhuyin"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "register_profile.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "enable-user.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "check-profile.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\smartzhuyin\icon.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\reload-input.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\check-input.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\show-learning.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\check-initials.cmd"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Enable for current user"; Filename: "{app}\enable-user.cmd"
Name: "{group}\Reload PIME"; Filename: "{app}\reload-input.cmd"
Name: "{group}\Learning records"; Filename: "{app}\show-learning.cmd"
Name: "{group}\Diagnostics"; Filename: "{app}\check-profile.cmd"
Name: "{group}\Uninstall Smart Zhuyin"; Filename: "{uninstallexe}"

[Run]
Filename: "{cmd}"; Parameters: "/c """"{app}\enable-user.cmd"""""; Description: "Enable Smart Zhuyin for current user"; Flags: postinstall runasoriginaluser skipifsilent

[UninstallRun]
Filename: "{code:PimeRoot}\python\python3\python.exe"; Parameters: """{app}\register_profile.py"" remove-machine"; Flags: runhidden waituntilterminated skipifdoesntexist

[Code]
function PimeRoot(Param: String): String;
begin
  Result := ExpandConstant('{commonpf32}\PIME');
end;

function InitializeSetup(): Boolean;
begin
  Result := FileExists(PimeRoot('') + '\PIMELauncher.exe') and
    FileExists(PimeRoot('') + '\python\python3\python.exe');
  if not Result then
    MsgBox('Install official PIME 2.0.0-beta6 with Python/NewChewing first. https://github.com/EasyIME/PIME/releases/tag/v2.0.0-beta6', mbError, MB_OK);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var Code: Integer;
begin
  if CurStep = ssPostInstall then begin
    if not Exec(PimeRoot('') + '\python\python3\python.exe',
      '"' + ExpandConstant('{app}\register_profile.py') + '" add-machine',
      '', SW_SHOW, ewWaitUntilTerminated, Code) then
      RaiseException('Could not start profile registration.');
    if Code <> 0 then
      RaiseException('Profile registration failed. Keep the setup log and run Diagnostics.');
  end;
end;
