"""Sequential, low-memory vision + planning pipeline via local Ollama."""
import base64
import io
import json
import shutil
import subprocess
import urllib.request
import urllib.error
import time

OLLAMA_URL = "http://127.0.0.1:11434"
VISION_MODEL = "moondream"
PLANNER_MODEL = "qwen3.5:4b"
MODEL_TIMEOUT = 150
MAX_IMAGE_SIZE = (800, 450)


def ollama_installed():
    return shutil.which("ollama") is not None


def installed_models():
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=2) as response:
            data = json.loads(response.read().decode("utf-8"))
        return {item.get("name", "").split(":")[0] + (
            ":" + item.get("name", "").split(":", 1)[1]
            if ":" in item.get("name", "") else ""
        ) for item in data.get("models", [])}
    except Exception:
        return set()


def model_status():
    names = installed_models()
    vision = any(name.split(":")[0] == VISION_MODEL for name in names)
    planner = PLANNER_MODEL in names
    return vision, planner


def model_ready():
    vision, planner = model_status()
    return vision and planner


def install_models(progress=None):
    exe = shutil.which("ollama")
    if not exe:
        raise RuntimeError("Ollama bulunamadı. Önce Ollama kurulmalı ve çalıştırılmalı.")
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    for model in (VISION_MODEL, PLANNER_MODEL):
        if progress:
            progress(model)
        result = subprocess.run(
            [exe, "pull", model], capture_output=True, text=True,
            timeout=2400, creationflags=creationflags
        )
        if result.returncode:
            detail = (result.stderr or result.stdout or "Bilinmeyen indirme hatası")[-900:]
            raise RuntimeError(model + " indirilemedi: " + detail)
    return True


def install_model(progress=None):
    return install_models(progress)


def _generate(model, prompt, image=None, timeout=MODEL_TIMEOUT, options=None):
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        # Unload immediately after each stage so both models do not occupy VRAM together.
        "keep_alive": 0,
        "options": options or {"temperature": 0.1, "num_ctx": 2048, "num_predict": 160}
    }
    if image:
        payload["images"] = [image]
    request = urllib.request.Request(
        OLLAMA_URL + "/api/generate", data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
        return result.get("response", "").strip() or "Model boş yanıt verdi."
    except urllib.error.URLError as exc:
        raise RuntimeError("Ollama yanıt vermiyor. Ollama uygulamasını açıp tekrar dene.") from exc


def capture_desktop_png():
    # Give the GUI time to minimize so the screenshot contains the game, not this app.
    time.sleep(0.7)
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


def analyze_current_screen(game_name="oyun"):
    vision, planner = model_status()
    if not vision:
        raise RuntimeError("Moondream modeli hazır değil. Önce iki modeli kur.")
    if not planner:
        raise RuntimeError("Qwen 3.5 4B modeli hazır değil. Önce iki modeli kur.")

    image = capture_desktop_png()
    observations = _generate(
        VISION_MODEL,
        ("Bu ekran görüntüsünü gözlemle. Oyunun türünü, oyuncunun görünen durumunu, "
         "hedefleri ve önemli arayüz öğelerini Türkçe, kısa ve maddeler halinde yaz. "
         "Emin olmadığın bilgiyi belirt; görüntüde olmayan şeyleri uydurma. "
         "Pencere adı: " + game_name),
        image=image,
        options={"temperature": 0.1, "num_ctx": 2048, "num_predict": 120}
    )

    # The vision model is unloaded before Qwen is loaded; this is intentionally
    # sequential for machines with 4 GB VRAM and 12 GB system RAM.
    decision = _generate(
        PLANNER_MODEL,
        ("Sen OYA GAME AI'nin planlama katmanısın. Aşağıdaki ekran gözlemini "
         "değerlendir ve yalnızca oyunun izin verdiği normal oyun/erişilebilirlik "
         "senaryolarında uygulanabilecek güvenli bir sonraki adımı öner. Hile, "
         "anti-cheat atlatma veya rekabetçi oyunda otomatik avantaj önerme. "
         "Görüntüde olmayan ayrıntıları varsayma. En fazla 3 kısa madde yaz.\n\n"
         "Oyun: " + game_name + "\nGörsel gözlem:\n" + observations),
        options={"temperature": 0.2, "num_ctx": 2048, "num_predict": 160, "num_thread": 4}
    )
    return "EKRAN GÖZLEMİ (MOONDREAM)\n" + observations + "\n\nPLAN (QWEN 3.5 4B)\n" + decision
