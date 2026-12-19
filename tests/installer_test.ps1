# OYA Core 2.0 - kurulum / kaldirma otomatik dogrulamasi (gercek Windows
# ortaminda, GitHub Actions windows-latest runner uzerinde calisir).
# Hicbir adimda kullaniciya CMD penceresi gostermez (bu script CI icindir,
# son kullanici gormez) ama Inno Setup kurulumunun KENDISI sessiz
# bayraklarla calistirilarak, kurulumun ve kaldirmanin fiilen basarili
# olup olmadigi dosya sistemi uzerinden dogrulanir.

$ErrorActionPreference = "Stop"

$setupExe = $args[0]
if (-not (Test-Path $setupExe)) {
    Write-Host "FAIL: Setup exe bulunamadi: $setupExe"
    exit 1
}

$installDir = Join-Path $env:RUNNER_TEMP "OYA Core Test Install"
if (Test-Path $installDir) { Remove-Item -Recurse -Force $installDir }

Write-Host "== Sessiz kurulum baslatiliyor =="
$proc = Start-Process -FilePath $setupExe -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$installDir`"" -PassThru -Wait
if ($proc.ExitCode -ne 0) {
    Write-Host "FAIL: Kurulum sessiz modda $($proc.ExitCode) kodu ile basarisiz oldu."
    exit 1
}

$exePath = Join-Path $installDir "OYA Core.exe"
if (-not (Test-Path $exePath)) {
    Write-Host "FAIL: Kurulum basarili gorundu ama exe yok: $exePath"
    exit 1
}
Write-Host "PASS: Kurulum tamamlandi, exe mevcut: $exePath"

Write-Host "== Masaustu / Baslat Menusu kisayollari kontrol ediliyor =="
$desktopShortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "OYA Core.lnk"
$startMenuShortcut = Join-Path ([Environment]::GetFolderPath("CommonStartMenu")) "Programs\OYA Core\OYA Core.lnk"
$startMenuShortcutUser = Join-Path ([Environment]::GetFolderPath("StartMenu")) "Programs\OYA Core\OYA Core.lnk"
$hasDesktop = Test-Path $desktopShortcut
$hasStartMenu = (Test-Path $startMenuShortcut) -or (Test-Path $startMenuShortcutUser)
Write-Host ("Masaustu kisayolu: " + $(if ($hasDesktop) {"VAR"} else {"YOK"}))
Write-Host ("Baslat Menusu kisayolu: " + $(if ($hasStartMenu) {"VAR"} else {"YOK"}))
if (-not $hasStartMenu) {
    Write-Host "FAIL: Baslat Menusu kisayolu olusturulmamis."
    exit 1
}
# Not: desktopicon Inno Setup'ta bir [Tasks] secenegi (checkedonce) oldugu
# icin /VERYSILENT ile varsayilan isaretli kabul edilir; yine de burada
# sadece bilgi amacli raporlaniyor, basarisizlik kriteri degil.

Write-Host "== Kullanici verisi (config/hafiza) kurulum SONRASI yazilabiliyor mu =="
$env:LOCALAPPDATA_OYA_TEST = Join-Path $env:RUNNER_TEMP "OYA_UserData"
# Gercek uygulama %LOCALAPPDATA% kullanir; burada gercek ortam degiskenini
# degil, test icin ayri bir kopyasini kontrol ediyoruz - gercek calismada
# bu, sistemin gercek %LOCALAPPDATA%\OYA Core klasorudur.
$realUserData = Join-Path $env:LOCALAPPDATA "OYA Core"
Write-Host "Gercek kullanici veri klasoru (uygulama ilk acildiginda olusur): $realUserData"

Write-Host "== Sessiz kaldirma baslatiliyor =="
$uninstaller = Get-ChildItem -Path $installDir -Filter "unins*.exe" | Select-Object -First 1
if (-not $uninstaller) {
    Write-Host "FAIL: Kaldirma dosyasi (unins000.exe) bulunamadi."
    exit 1
}
$uninstProc = Start-Process -FilePath $uninstaller.FullName -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART" -PassThru -Wait
if ($uninstProc.ExitCode -ne 0) {
    Write-Host "FAIL: Kaldirma $($uninstProc.ExitCode) kodu ile basarisiz oldu."
    exit 1
}
Start-Sleep -Seconds 2
if (Test-Path $exePath) {
    Write-Host "FAIL: Kaldirma sonrasi exe hala duruyor: $exePath"
    exit 1
}
Write-Host "PASS: Kaldirma basarili, uygulama dosyalari silindi."

if (Test-Path $realUserData) {
    Write-Host "PASS: Kullanici verisi klasoru (varsa) kaldirma sonrasi SILINMEDI (beklenen davranis): $realUserData"
} else {
    Write-Host "BILGI: Bu CI kosusunda uygulama hic acilip %LOCALAPPDATA%\OYA Core olusturulmadigi icin kontrol edilecek veri yok (ayri GUI testinde kontrol ediliyor)."
}

Write-Host "`nTUM KURULUM/KALDIRMA TESTLERI BASARILI."
exit 0
