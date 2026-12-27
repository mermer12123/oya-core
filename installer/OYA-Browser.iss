#define AppName "OYA Browser"
#define AppVersion "1.0.0"
#define AppExeName "OYA Browser.exe"
[Setup]
AppId={{B7E0F32B-0A74-4F85-A5E1-2C9E4C7D1A10}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=OYA
DefaultDirName={autopf}\OYA Browser
DefaultGroupName=OYA Browser
OutputDir=..\publish
OutputBaseFilename=OYABrowserSetup
SetupIconFile=..\OYA-Browser\OYA-Browser.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
UninstallDisplayIcon={app}\{#AppExeName}
[Files]
Source: "..\publish\app\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\publish\MicrosoftEdgeWebView2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall
[Tasks]
Name: "desktopicon"; Description: "Masaüstüne kısayol oluştur"; GroupDescription: "Ek seçenekler:"
[Icons]
Name: "{autoprograms}\OYA Browser"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\OYA Browser"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon
[Run]
Filename: "{tmp}\MicrosoftEdgeWebView2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "WebView2 Runtime kuruluyor/kontrol ediliyor..."; Flags: runhidden waituntilterminated
Filename: "{app}\{#AppExeName}"; Description: "OYA Browser'ı başlat"; Flags: postinstall nowait skipifsilent
