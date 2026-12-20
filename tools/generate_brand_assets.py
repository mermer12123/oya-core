#!/usr/bin/env python3
"""Generate OYA CORE brand PNG and a classic Windows ICO from the SVG source."""
from pathlib import Path
import os
import struct
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "app" / "assets"
SOURCE = ASSETS / "oya_brand.svg"
PNG = ASSETS / "oya_logo.png"
ICO = ASSETS / "oya_icon.ico"

def main():
    _app = QGuiApplication.instance() or QGuiApplication([])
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
                              Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_ARGB32)
    width = height = 256
    xor_rows = bytearray()
    and_rows = bytearray()
    for y in range(height - 1, -1, -1):
        for x in range(width):
            c = icon_image.pixelColor(x, y)
            xor_rows.extend((c.blue(), c.green(), c.red(), c.alpha()))
    mask_stride = ((width + 31) // 32) * 4
    and_rows.extend(bytes(mask_stride * height))
    dib_header = struct.pack("<IiiHHIIiiII", 40, width, height * 2, 1, 32,
                             0, len(xor_rows) + len(and_rows), 0, 0, 0, 0)
    dib = dib_header + xor_rows + and_rows
    ico_header = struct.pack("<HHH", 0, 1, 1)
    directory = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(dib), 22)
    ICO.write_bytes(ico_header + directory + dib)
    print(f"Generated {PNG} and {ICO}")

if __name__ == "__main__":
    main()
