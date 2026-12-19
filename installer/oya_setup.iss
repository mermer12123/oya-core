; Inno Setup script for OYA Core 2.0
; Compile with Inno Setup 6 (iscc.exe) AFTER PyInstaller has produced
; installer\dist\OYA Core\OYA Core.exe (the BUILD.bat at the repo root
; runs both steps in order).
;
; Result: a single OYA_Setup.exe installer that
;   - needs no admin CMD/PowerShell from the end user (GUI wizard only)
;   - installs the app silently-scriptable, no console windows
;   - creates a Start Menu entry and an optional Desktop shortcut
;   - leaves user data (chat history, config, downloaded models) under
;     %LOCALAPPDATA%\OYA Core, so uninstalling the app does not delete them
;     unless the user explicitly asks for that in the uninstaller.

#define MyAppName "OYA Core"
#define MyAppVersion "2.0"
#define MyAppPublisher "OYA"
#define MyAppExeName "OYA Core.exe"
#define SourceDist "dist\OYA Core"

[Setup]
AppId={{B9D9E2B4-8B2E-4C0D-9B0B-3B9F7B1E9C21}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=output
OutputBaseFilename=OYA_Setup
Compression=lzma2
SolidCompression=yes
SetupIconFile=..\app\assets\oya_icon.ico
WizardStyle=modern
; Fine for one user's machine without an admin account only if lowest is
; also allowed to install into their own profile; default keeps it simple
; and matches "kurulum sihirbazi otomatik kursun" with a normal GUI flow.
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Masaustu kisayolu olustur"; GroupDescription: "Ek simgeler:"; Flags: checkedonce

[Files]
Source: "{#SourceDist}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{#MyAppName} - Kaldir"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; User data (data/, models/) lives under %LOCALAPPDATA%\OYA Core and is
; intentionally NOT removed here, so uninstalling the app keeps chat
; history and already-downloaded models for a future reinstall.
