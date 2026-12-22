@echo off
chcp 65001 >nul
cd /d "%~dp0"
title OYA DUB - İlk Kurulum
echo =====================================
echo       OYA DUB - Motor Kurulumu
echo =====================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 veya 3.12 gerekli: https://python.org
  pause
  exit /b 1
)
if not exist .venv py -3.12 -m venv .venv 2>nul
if not exist .venv\Scripts\python.exe py -3.11 -m venv .venv 2>nul
if not exist .venv\Scripts\python.exe (
  echo Python sanal ortami olusturulamadi.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Temel bagimlilik kurulumu basarisiz.
  pause
  exit /b 1
)
echo.
echo Konusmaci tanima bileseni kuruluyor. Bu ek paket CPU kullanir.
python -m pip install resemblyzer
if errorlevel 1 (
  echo UYARI: Konusmaci tanima paketi kurulamadi.
  echo OYA DUB tek ses profiliyle calismaya devam edebilir.
)
python -c "import argostranslate.package as p; p.update_package_index(); pkgs=p.get_available_packages(); pkg=next((x for x in pkgs if x.from_code=='en' and x.to_code=='tr'),None); assert pkg, 'EN-TR model not found'; p.install_from_path(pkg.download())"
if errorlevel 1 (
  echo Ceviri modeli otomatik kurulamadi. Daha sonra yeniden setup.bat calistir.
  pause
  exit /b 1
)
echo Kurulum tamamlandi. run.bat ile motoru baslatabilirsin.
pause
