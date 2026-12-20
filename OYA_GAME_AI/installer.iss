#define AppName "OYA GAME AI"
#define AppVersion "0.6.0"
#define AppExe "OYA_GAME_AI.exe"
[Setup]
AppId={{4B2DA8C1-9E19-4C3C-9E62-1E5F7A13D101}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=OYA
DefaultDirName={autopf}\OYA GAME AI
DefaultGroupName=OYA GAME AI
OutputDir=installer
OutputBaseFilename=OYA_GAME_AI_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\{#AppExe}
[Files]
Source: "dist\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\OYA GAME AI"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\OYA GAME AI"; Filename: "{app}\{#AppExe}"
[Run]
Filename: "{app}\{#AppExe}"; Description: "OYA GAME AI uygulamasını başlat"; Flags: postinstall nowait skipifsilent
