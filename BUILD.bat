@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title OYA Core - Kurulum Dosyasi Olusturucu

echo =====================================================
echo   OYA Core 2.0  -  OYA_Setup.exe olusturucu
echo =====================================================
echo Bu script GELISTIRICI icindir (siz / paketi hazirlayan kisi).
echo Son kullanici bu scripti GORMEZ; o sadece OYA_Setup.exe'yi calistirir.
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo [HATA] Python bulunamadi. https://python.org adresinden Python 3.11
    echo veya 3.12'yi "Add python.exe to PATH" secili olarak kurun.
    pause
    exit /b 1
)

if not exist build_venv (
    echo [1/5] Derleme icin gecici sanal ortam olusturuluyor...
    py -3.11 -m venv build_venv 2>nul
    if errorlevel 1 py -3.12 -m venv build_venv
)
if not exist build_venv\Scripts\python.exe (
    echo [HATA] Sanal ortam olusturulamadi.
    pause
    exit /b 1
)

call build_venv\Scripts\activate.bat
echo [2/5] Bagimliliklar kuruluyor (PySide6, pyinstaller)...
python -m pip install --upgrade pip
python -m pip install PySide6>=6.7,<7 pyinstaller>=6.10
if errorlevel 1 (
    echo [HATA] Bagimliliklar kurulamadi. Yukaridaki hata mesajini kontrol edin.
    pause
    exit /b 1
)

echo [2b/5] llama-cpp-python kaynaktan, tasinabilir CPU komut kumesiyle derleniyor...
echo       (AVX2+FMA var, AVX-512 yok -- derlendigi bilgisayardan bagimsiz calisir.)
set CMAKE_ARGS=-DGGML_NATIVE=OFF -DGGML_AVX2=ON -DGGML_AVX512=OFF -DGGML_AVX512_VBMI=OFF -DGGML_AVX512_VNNI=OFF -DGGML_FMA=ON -DGGML_F16C=ON
python -m pip install llama-cpp-python --no-binary llama-cpp-python --no-cache-dir
if errorlevel 1 (
    echo [HATA] llama-cpp-python derlenemedi. Bu adim C++ derleme araclari
    echo ^(Visual Studio Build Tools^) ve CMake gerektirir.
    pause
    exit /b 1
)

echo [2c/5] OYA CORE logo ve uygulama simgesi hazirlaniyor...
set QT_QPA_PLATFORM=offscreen
python tools\\generate_brand_assets.py
if errorlevel 1 (
    echo [HATA] OYA CORE marka gorselleri olusturulamadi.
    pause
    exit /b 1
)

echo [3/5] PyInstaller ile uygulama paketleniyor (konsol penceresiz)...
pyinstaller installer\oya.spec --distpath installer\dist --workpath installer\build --noconfirm
if errorlevel 1 (
    echo [HATA] PyInstaller paketlemesi basarisiz oldu.
    pause
    exit /b 1
)
if not exist "installer\dist\OYA Core\OYA Core.exe" (
    echo [HATA] Beklenen cikti bulunamadi: installer\dist\OYA Core\OYA Core.exe
    echo PyInstaller basarili gorundu ama dosya yok - build.spec adlarini kontrol edin.
    pause
    exit /b 1
)
echo       Dogrulandi: "installer\dist\OYA Core\OYA Core.exe" mevcut.

echo [4/5] Inno Setup ile kurulum dosyasi (OYA_Setup.exe) olusturuluyor...
set ISCC=
for %%P in (
    "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
    "%ProgramFiles%\Inno Setup 6\ISCC.exe"
) do (
    if exist %%P set "ISCC=%%~P"
)
if "%ISCC%"=="" (
    echo [HATA] Inno Setup 6 bulunamadi.
    echo https://jrsoftware.org/isdl.php adresinden "Inno Setup 6" kurup
    echo bu scripti tekrar calistirin. ^(PyInstaller adimi zaten tamamlandi,
    echo tekrar calistirmak sadece kurulum dosyasini olusturacak.^)
    pause
    exit /b 1
)
"%ISCC%" installer\oya_setup.iss
if errorlevel 1 (
    echo [HATA] Inno Setup derlemesi basarisiz oldu.
    pause
    exit /b 1
)

if not exist "installer\output\OYA_Setup.exe" (
    echo [HATA] OYA_Setup.exe uretilmedi - installer\output klasorunu kontrol edin.
    pause
    exit /b 1
)

echo [5/5] Dogrulama...
for %%F in ("installer\output\OYA_Setup.exe") do echo       Boyut: %%~zF bayt
echo.
echo =====================================================
echo   BASARILI: installer\output\OYA_Setup.exe olusturuldu.
echo   Bu dosyayi kullaniciya gonderebilirsiniz. Calistirdiginda
echo   CMD/PowerShell penceresi ACMAZ, sadece kurulum sihirbazi gorunur.
echo =====================================================
pause
