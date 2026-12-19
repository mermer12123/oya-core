@echo off
REM Gelistirici / test modu: kurulum paketi olmadan uygulamayi dogrudan
REM calistirir, boylece BUILD.bat ile paketlemeden once hizlica test edebilirsiniz.
chcp 65001 >nul
cd /d "%~dp0"
if not exist build_venv\Scripts\python.exe (
    echo Once BUILD.bat dosyasini calistirin (en azindan bagimlilik kurulum adimina kadar).
    pause
    exit /b 1
)
build_venv\Scripts\python.exe app\OYA_Core.py
if errorlevel 1 pause
