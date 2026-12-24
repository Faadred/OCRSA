; Inno Setup script for OCRSA standalone Windows executables (no Python required).
; Build the PyInstaller bundle first:
;   .venv\Scripts\python tools\build_exe.py --backend vulkan --zip --installer

#ifndef MyAppVersion
  #define MyAppVersion "0.2.0"
#endif
#ifndef MyBackend
  #define MyBackend "vulkan"
#endif

#define MyAppName "OCRSA"
#define MyAppPublisher "Faadred"
#define MyAppURL "https://github.com/Faadred/OCRSA"
#define MyAppSource "..\dist\OCRSA-" + MyAppVersion + "-win64-" + MyBackend

[Setup]
AppId={{8D6B5E2E-4A31-4B5A-9C12-0C8A7F1A2026}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=OCRSA-{#MyAppVersion}-Setup-win64-{#MyBackend}
SetupIconFile=OCRSA.ico
UninstallDisplayIcon={app}\OCRSA.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile={#MyAppSource}\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "addpath"; Description: "Add OCRSA folder to user PATH (for ocrsa-cli & MCP agents)"; Flags: unchecked

[Files]
Source: "{#MyAppSource}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName} (Desktop)"; Filename: "{app}\OCRSA.exe"; IconFilename: "{app}\OCRSA.exe"
Name: "{group}\{#MyAppName} Web Studio"; Filename: "{app}\OCRSA-Web.exe"; IconFilename: "{app}\OCRSA-Web.exe"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\OCRSA.exe"; IconFilename: "{app}\OCRSA.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Check: NeedsAddPath('{app}'); Tasks: addpath

[UninstallDelete]
; Keep user documents and downloaded models under {app}\data intact on upgrade/uninstall.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\vendor"

[Code]
function NeedsAddPath(Param: string): Boolean;
var
  OrigPath: string;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', OrigPath) then
  begin
    Result := True;
    exit;
  end;
  Result := Pos(';' + Param + ';', ';' + OrigPath + ';') = 0;
end;
