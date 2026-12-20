#define AppName "OYA BRAIN 1.0"
#define AppVersion "1.0.0"
#define AppExe "OYA_GAME_AI.exe"
[Setup]
AppId={{A3B9E9A2-5C74-4B2A-9F17-3E6D4C8A1B50}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=OYA
DefaultDirName={autopf}\OYA BRAIN 1.0
DefaultGroupName=OYA BRAIN 1.0
OutputDir=installer
OutputBaseFilename=OYA_BRAIN_1.0_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#AppExe}
[Files]
Source: "dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\OYA BRAIN 1.0"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\OYA BRAIN 1.0"; Filename: "{app}\{#AppExe}"
[Run]
Filename: "{app}\{#AppExe}"; Description: "OYA BRAIN 1.0 uygulamasını başlat"; Flags: postinstall nowait skipifsilent
