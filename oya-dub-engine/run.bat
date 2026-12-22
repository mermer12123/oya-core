@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Once setup.bat dosyasini calistir.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
set OYA_WHISPER_MODEL=base
set OYA_WHISPER_DEVICE=cpu
set OYA_WHISPER_COMPUTE=int8
start "" /min cmd /c "python -m uvicorn server:APP --host 127.0.0.1 --port 8766"
timeout /t 2 >nul
start http://127.0.0.1:8766/health
