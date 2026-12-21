[Setup]
AppId={{B1A4A8E2-72B4-4F70-9C21-0B0A14A01A40}
AppName=OYA BRAIN
AppVersion=1.6
AppPublisher=OYA
DefaultDirName={autopf}\OYA BRAIN
DefaultGroupName=OYA BRAIN
OutputDir=output
OutputBaseFilename=OYA_BRAIN_Situation_Understanding_1.6_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\OYA_BRAIN.exe

[Files]
Source: "dist\OYA_BRAIN\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\OYA BRAIN"; Filename: "{app}\OYA_BRAIN.exe"
Name: "{autodesktop}\OYA BRAIN"; Filename: "{app}\OYA_BRAIN.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Masaüstü kısayolu oluştur"; GroupDescription: "Ek seçenekler:"

[Run]
Filename: "{app}\OYA_BRAIN.exe"; Description: "OYA BRAIN'i başlat"; Flags: postinstall nowait skipifsilent
