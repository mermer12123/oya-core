#define AppName "OYA BRAIN 1.0"
#define AppVersion "1.0.0"
#define AppExe "OYA_GAME_AI.exe"
[Setup]
AppId={{4B2DA8C1-9E19-4C3C-9E62-1E5F7A13D101}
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
