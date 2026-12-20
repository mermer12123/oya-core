"""Window-only screenshot capture for the game agent."""
import base64
import io
import time
import ctypes
from ctypes import wintypes

MAX_IMAGE_SIZE = (800, 450)


def _encode_image(image):
    from PIL import Image
    image.thumbnail(MAX_IMAGE_SIZE)
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=72, optimize=True)
    return base64.b64encode(output.getvalue()).decode("ascii")


def capture_desktop_png():
    """Capture the primary display for the manual analysis button."""
    time.sleep(0.15)
    try:
        import mss
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Ekran yakalama bileşenleri kurulu değil.") from exc
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])
        image = Image.frombytes("RGB", shot.size, shot.rgb)
    return _encode_image(image)


def capture_window_png(hwnd):
    """Capture only a game's client area, excluding the OYA desktop window."""
    if not hwnd:
        raise RuntimeError("Oyun penceresi bulunamadı.")
    try:
        import mss
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Ekran yakalama bileşenleri kurulu değil.") from exc

    user32 = ctypes.windll.user32
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetClientRect.restype = wintypes.BOOL
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    user32.ClientToScreen.restype = wintypes.BOOL
    rect = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        raise ctypes.WinError(ctypes.get_last_error())
    origin = wintypes.POINT(0, 0)
    if not user32.ClientToScreen(hwnd, ctypes.byref(origin)):
        raise ctypes.WinError(ctypes.get_last_error())
    width = rect.right - rect.left
    height = rect.bottom - rect.top
    if width < 160 or height < 120:
        raise RuntimeError("Oyun penceresi küçültülmüş veya görünür değil. Roblox'u ekranda açık tut.")
    region = {"left": origin.x, "top": origin.y, "width": width, "height": height}
    time.sleep(0.12)
    with mss.mss() as sct:
        shot = sct.grab(region)
        image = Image.frombytes("RGB", shot.size, shot.rgb)
    return _encode_image(image)
