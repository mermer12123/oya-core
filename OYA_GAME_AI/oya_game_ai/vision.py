"""Optional local screenshot analysis through Ollama's vision model."""
import base64
import io
import json
import shutil
import subprocess
import urllib.request
import urllib.error
import time

MODEL = "moondream"
OLLAMA_URL = "http://127.0.0.1:11434"

def ollama_installed():
    return shutil.which("ollama") is not None

def model_ready():
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=2) as response:
            data = json.loads(response.read().decode("utf-8"))
        return any(item.get("name", "").split(":")[0] == MODEL for item in data.get("models", []))
    except Exception:
        return False

def install_model(progress=None):
    exe = shutil.which("ollama")
    if not exe:
        raise RuntimeError("Ollama bulunamadı. Önce Ollama kurulmalı ve çalıştırılmalı.")
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    result = subprocess.run([exe, "pull", MODEL], capture_output=True, text=True,
                            timeout=1800, creationflags=creationflags)
    if result.returncode:
        detail = (result.stderr or result.stdout or "Bilinmeyen indirme hatası")[-900:]
        raise RuntimeError(detail)
    return True

def capture_desktop_png():
    # Give the GUI time to minimize so the screenshot contains the game, not this app.
    time.sleep(1.0)
    try:
        import mss
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Ekran yakalama bileşenleri kurulu değil.") from exc
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        shot = sct.grab(monitor)
        image = Image.frombytes("RGB", shot.size, shot.rgb)
    image.thumbnail((960, 540))
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=78)
    return base64.b64encode(output.getvalue()).decode("ascii")

def analyze_current_screen(game_name="oyun"):
    if not model_ready():
        raise RuntimeError("Moondream modeli hazır değil. Önce modeli kur.")
    image = capture_desktop_png()
    payload = json.dumps({
        "model": MODEL,
        "prompt": ("Bu ekran görüntüsünü incele. Görünen oyunu veya oyun türünü, "
                   "oyuncunun durumunu, ekrandaki hedefleri ve görünen arayüz öğelerini "
                   "Türkçe ve kısa biçimde açıkla. Emin olmadığın bilgiyi tahmin etme. "
                   "Yalnızca görüntüde gördüklerini söyle. Pencere/uygulama adı: " + game_name),
        "images": [image],
        "stream": False,
        "options": {"temperature": 0.1}
    }).encode("utf-8")
    request = urllib.request.Request(OLLAMA_URL + "/api/generate", data=payload,
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))
        return result.get("response", "").strip() or "Model boş yanıt verdi."
    except urllib.error.URLError as exc:
        raise RuntimeError("Ollama yanıt vermiyor. Ollama uygulamasını açıp tekrar dene.") from exc
