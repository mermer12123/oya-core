# PyInstaller spec for OYA Core.
# Builds a windowed (no console) onedir application. onedir is used instead
# of onefile because llama-cpp-python ships compiled native libraries
# (llama.dll / ggml dlls) that are safer unpacked on disk than extracted to a
# temp folder on every launch.
#
# Build with:  pyinstaller installer\oya.spec --distpath installer\dist --workpath installer\build
import sys
from pathlib import Path

block_cipher = None
APP_ROOT = Path(SPECPATH).resolve().parent  # repo root (parent of installer/)
APP_PY = APP_ROOT / "app" / "OYA_Core.py"
ASSETS = APP_ROOT / "app" / "assets"

a = Analysis(
    [str(APP_PY)],
    pathex=[str(APP_ROOT / "app")],
    binaries=[],
    datas=[(str(ASSETS), "assets")],
    hiddenimports=["llama_cpp"],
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
    console=False,  # no CMD window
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
