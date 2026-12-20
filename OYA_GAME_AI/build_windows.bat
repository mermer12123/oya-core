@echo off
setlocal
cd /d "%~dp0"
py -3 -m venv .venv
if errorlevel 1 goto fail
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 goto fail
python -m PyInstaller --noconfirm --clean --onefile --windowed --name OYA_GAME_AI main.py
if errorlevel 1 goto fail
if exist "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" (
  "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
) else (
  echo Inno Setup 6 bulunamadi. Uygulama dist\OYA_GAME_AI.exe konumunda olusturuldu.
)
pause
exit /b 0
:fail
echo Derleme basarisiz oldu. Hata mesajlarini kontrol et.
pause
exit /b 1
