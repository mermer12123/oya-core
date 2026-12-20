"""Minimal local screenshot capture; no model runtime or network dependency."""
import base64
import io
import time

MAX_IMAGE_SIZE = (800, 450)


def capture_desktop_png():
    """Capture the primary display and return a compact base64 JPEG."""
    time.sleep(0.25)
    try:
        import mss
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Ekran yakalama bileşenleri kurulu değil.") from exc
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])
        image = Image.frombytes("RGB", shot.size, shot.rgb)
    image.thumbnail(MAX_IMAGE_SIZE)
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=68, optimize=True)
    return base64.b64encode(output.getvalue()).decode("ascii")
