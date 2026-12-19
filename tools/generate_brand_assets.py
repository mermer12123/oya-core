#!/usr/bin/env python3
"""Generate OYA CORE brand PNG and Windows ICO from the checked-in SVG."""
from pathlib import Path
import struct
from PySide6.QtCore import QByteArray, QBuffer, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "app" / "assets"
SOURCE = ASSETS / "oya_brand.svg"
PNG = ASSETS / "oya_logo.png"
ICO = ASSETS / "oya_icon.ico"

def main():
    app = QGuiApplication.instance() or QGuiApplication([])
    renderer = QSvgRenderer(str(SOURCE))
    if not renderer.isValid():
        raise SystemExit(f"Invalid SVG brand asset: {SOURCE}")
    image = QImage(512, 512, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    if not image.save(str(PNG), "PNG"):
        raise SystemExit("Could not write oya_logo.png")

    icon_image = image.scaled(256, 256, Qt.AspectRatioMode.IgnoreAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    icon_image.save(buffer, "PNG")
    buffer.close()
    png_bytes = bytes(data)
    # Vista+ ICO entries may contain a PNG-compressed 256x256 image.
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png_bytes), 22)
    ICO.write_bytes(header + entry + png_bytes)
    print(f"Generated {PNG} and {ICO}")

if __name__ == "__main__":
    main()
