#define AppName "OYA BRAIN BloxStrike 1.2"
#define AppVersion "1.2.0"
#define AppExe "OYA_GAME_AI.exe"
[Setup]
AppId={{A3B9E9A2-5C74-4B2A-9F17-3E6D4C8A1B50}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=OYA
DefaultDirName={autopf}\OYA BRAIN 1.1
DefaultGroupName=OYA BRAIN 1.1
OutputDir=installer
OutputBaseFilename=OYA_BRAIN_BloxStrike_1.2_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#AppExe}
[Files]
Source: "dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\OYA BRAIN 1.1"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\OYA BRAIN 1.1"; Filename: "{app}\{#AppExe}"
[Run]
Filename: "{app}\{#AppExe}"; Description: "OYA BRAIN 1.1 uygulamasını başlat"; Flags: postinstall nowait skipifsilent
