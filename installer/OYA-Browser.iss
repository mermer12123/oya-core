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
WizardSmallImageFile=OYA-WizardSmall.bmp
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
WizardResizable=no
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
UninstallDisplayIcon={app}\{#AppExeName}
DisableProgramGroupPage=yes
ShowLanguageDialog=no
SetupLogging=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Messages]
WelcomeLabel1=OYA Browser kurulumuna hoş geldiniz
WelcomeLabel2=Hızlı, sade ve güvenli gezinme deneyiminiz için OYA Browser'ı bilgisayarınıza kuralım.\n\nKuruluma devam etmek için İleri düğmesine tıklayın.
SelectDirLabel3=OYA Browser aşağıdaki klasöre kurulacaktır.
SelectDirBrowseLabel=Farklı bir klasör seçmek için Gözat düğmesine tıklayın.
SelectTasksLabel2=Oluşturulmasını istediğiniz kısayolları seçin.
ReadyLabel1=OYA Browser kuruluma hazır
ReadyLabel2=Kurulumu başlatmak için Yükle düğmesine tıklayın.
PreparingDesc=OYA Browser kuruluma hazırlanıyor...
InstallingLabel=OYA Browser bilgisayarınıza yükleniyor
FinishedHeadingLabel=Kurulum tamamlandı
FinishedLabel=OYA Browser başarıyla kuruldu.\n\nTarayıcınızı hemen başlatabilir ve gezinmeye başlayabilirsiniz.
ButtonNext=İleri
ButtonBack=Geri
ButtonInstall=Yükle
ButtonFinish=Bitir
ButtonCancel=İptal
ButtonBrowse=Gözat

[Tasks]
Name: "desktopicon"; Description: "Masaüstünde kısayol oluştur"; GroupDescription: "Kısayollar:"; Flags: unchecked
Name: "startmenuicon"; Description: "Başlat menüsünde kısayol oluştur"; GroupDescription: "Kısayollar:"; Flags: unchecked

[Files]
Source: "..\publish\app\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\publish\MicrosoftEdgeWebView2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Icons]
Name: "{autoprograms}\OYA Browser"; Filename: "{app}\{#AppExeName}"; Tasks: startmenuicon
Name: "{autodesktop}\OYA Browser"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{tmp}\MicrosoftEdgeWebView2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "WebView2 Runtime kuruluyor/kontrol ediliyor..."; Flags: runhidden waituntilterminated
Filename: "{app}\{#AppExeName}"; Description: "OYA Browser'ı şimdi başlat"; Flags: postinstall nowait skipifsilent
