@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title OYA DUB - Kurulum
echo ==========================================
echo          OYA DUB - TEK KURULUM
echo ==========================================
echo Bu kurulum yerel ceviri motorunu hazirlar.
echo Chrome guvenligi nedeniyle eklenti son adimda
echo chrome://extensions ekranindan bir kez yuklenir.
echo.
if not exist "oya-dub-engine\setup.bat" (
 echo [HATA] oya-dub-engine klasoru bulunamadi.
 pause
 exit /b 1
)
call "oya-dub-engine\setup.bat"
if errorlevel 1 exit /b 1
echo.
echo Motor kurulumu tamamlandi.
echo Simdi Chrome eklenti ekranini aciyoruz.
start "" "chrome://extensions/"
echo.
echo Chrome ekraninda Gelistirici modu > Paketlenmemis oge yukle
echo secip chrome-extension klasorunu sec.
echo Ardindan oya-dub-engine\run.bat dosyasiyla motoru baslat.
pause
