# PyInstaller spec for OYA Core.
# Builds a windowed (no console) onedir application. llama-cpp-python ships
# native DLLs and package data which must be collected alongside Python code.
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

block_cipher = None
APP_ROOT = Path(SPECPATH).resolve().parent
APP_PY = APP_ROOT / "app" / "OYA_Core.py"
ASSETS = APP_ROOT / "app" / "assets"

# collect_all includes llama_cpp submodules, package data and native binaries.
# hiddenimports=["llama_cpp"] alone is insufficient: it omits the package's
# runtime lib directory, causing WinError 3 when Llama is imported.
llama_datas, llama_binaries, llama_hiddenimports = collect_all("llama_cpp")
tts_datas, tts_binaries, tts_hiddenimports = collect_all("pyttsx3")

a = Analysis(
    [str(APP_PY)],
    pathex=[str(APP_ROOT / "app")],
    binaries=llama_binaries + tts_binaries,
    datas=[(str(ASSETS), "assets")] + llama_datas + tts_datas,
    hiddenimports=llama_hiddenimports + tts_hiddenimports + ["pyttsx3.drivers.sapi5", "win32com.client", "pythoncom", "pywintypes"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OYA Core",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ASSETS / "oya_icon.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="OYA Core",
)
