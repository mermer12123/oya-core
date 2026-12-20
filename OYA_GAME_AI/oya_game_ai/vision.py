"""Reliable sequential Moondream vision + Qwen planning through local Ollama."""
import base64, io, json, re, shutil, subprocess, urllib.request, urllib.error, time

OLLAMA_URL = "http://127.0.0.1:11434"
VISION_MODEL = "moondream"
PLANNER_MODEL = "qwen3.5:4b"
MODEL_TIMEOUT = 180
MAX_IMAGE_SIZE = (800, 450)

def _ollama_executable():
    exe = shutil.which("ollama")
    if exe:
        return exe
    # Ollama's Windows installer may not have refreshed PATH for this process.
    candidates = [
        __import__("os").path.join(__import__("os").environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"),
        r"C:\\Program Files\\Ollama\\ollama.exe",
        r"C:\\Users\\Public\\Ollama\\ollama.exe",
    ]
    return next((p for p in candidates if p and __import__("os").path.isfile(p)), None)

def ollama_installed():
    # Prefer the local API: it also works when Ollama is installed but absent from PATH.
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=2):
            return True
    except Exception:
        return _ollama_executable() is not None

def installed_models():
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=3) as response:
            data = json.loads(response.read().decode("utf-8"))
        return {m.get("name", "") for m in data.get("models", [])}
    except Exception:
        return set()

def _has_model(names, wanted):
    # Ollama reports tags such as "moondream:latest" and "qwen3.5:4b".
    return wanted in names or (wanted + ":latest") in names

def model_status():
    names = installed_models()
    return (_has_model(names, VISION_MODEL),
            _has_model(names, PLANNER_MODEL))

def model_ready():
    a, b = model_status()
    return a and b

def install_models(progress=None):
    # Reuse every model already present. Pull only genuinely missing models.
    names = installed_models()
    missing = [model for model in (VISION_MODEL, PLANNER_MODEL)
               if not _has_model(names, model)]
    if not missing:
        return True
    exe = _ollama_executable()
    if not exe:
        raise RuntimeError("Eksik model var ancak Ollama komutu bulunamadı. Ollama'yı açıp tekrar dene.")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    for model in missing:
        if progress: progress(model)
        p = subprocess.run([exe, "pull", model], capture_output=True, text=True,
                           timeout=2400, creationflags=flags)
        if p.returncode:
            raise RuntimeError(model + " indirilemedi: " + (p.stderr or p.stdout or "Bilinmeyen hata")[-900:])
    return True

def install_model(progress=None):
    return install_models(progress)

def _extract_text(result):
    """Read user-facing output only. Never mistake reasoning/thinking for an answer."""
    value = result.get("response")
    if isinstance(value, str) and value.strip():
        return value.strip()
    message = result.get("message")
    if isinstance(message, dict):
        value = message.get("content")
        if isinstance(value, str) and value.strip():
            return value.strip()
    value = result.get("output_text")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return ""

def _clean_observation(value):
    value = re.sub(r"<think>.*?</think>", " ", value, flags=re.I | re.S)
    value = re.sub(r"(.)\1{4,}", r"\1\1", value)
    value = re.sub(r"\b(\w+)(?:\s+\1){3,}\b", r"\1", value, flags=re.I)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    value = value.strip(" \t\r\n-")
    if not value or len(set(value)) < 5:
        raise RuntimeError("Moondream geçerli bir ekran gözlemi üretemedi. Görüntü/model yanıtı bozuk.")
    return value[:900]

def _generate(model, prompt, image=None, timeout=MODEL_TIMEOUT, options=None, output_format=None):
    payload = {"model": model, "prompt": prompt, "stream": False,
               "keep_alive": 0, "think": False,
               "options": options or {"temperature": 0.1, "num_ctx": 2048, "num_predict": 180}}
    if image: payload["images"] = [image]
    if output_format: payload["format"] = output_format
    req = urllib.request.Request(OLLAMA_URL + "/api/generate",
        data=json.dumps(payload).encode(), headers={"Content-Type":"application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            result = json.loads(response.read().decode())
        text = _extract_text(result)
        if not text:
            has_thinking = bool(result.get("thinking") or
                (isinstance(result.get("message"), dict) and result["message"].get("thinking")))
            reason = "yalnızca düşünme alanı döndü" if has_thinking else "boş yanıt döndü"
            raise RuntimeError(model + " " + reason + ". Ollama/model sürümü uyumluluğu kontrol edilmeli.")
        return text
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[-700:]
        raise RuntimeError("Ollama HTTP " + str(exc.code) + ": " + body) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError("Ollama yanıt vermiyor. Ollama uygulamasını açıp tekrar dene.") from exc

def capture_desktop_png():
    time.sleep(0.7)
    try:
        import mss
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Ekran yakalama bileşenleri kurulu değil.") from exc
    with mss.mss() as sct:
        shot = sct.grab(sct.monitors[1])
        img = Image.frombytes("RGB", shot.size, shot.rgb)
    img.thumbnail(MAX_IMAGE_SIZE)
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=68, optimize=True)
    return base64.b64encode(out.getvalue()).decode("ascii")

def analyze_current_screen(game_name="oyun"):
    vision, planner = model_status()
    if not vision: raise RuntimeError("Moondream modeli hazır değil.")
    if not planner: raise RuntimeError("Qwen 3.5 4B modeli hazır değil.")
    image = capture_desktop_png()
    raw_observation = _generate(VISION_MODEL,
        "Describe this game screenshot in 3 short factual sentences. Identify visible game, player situation, objective and important interface. Do not guess. Reply in Turkish. No repeated characters or filler.",
        image=image, options={"temperature":0.0,"num_ctx":2048,"num_predict":110})
    observations = _clean_observation(raw_observation)
    plan = _generate(PLANNER_MODEL,
        "Gözlem metnini Türkçe değerlendir. Görüntüde olmayan hiçbir şeyi varsayma. En fazla 3 kısa, uygulanabilir oyun içi öneri yaz. Düşünme sürecini yazma; yalnızca sonuç ver.\n"
        "Oyun: " + game_name + "\nGözlem:\n" + observations,
        options={"temperature":0.1,"num_ctx":2048,"num_predict":120,"num_thread":4})
    plan = plan.strip()[:700]
    return "EKRAN GÖZLEMİ (MOONDREAM)\n" + observations + "\n\nPLAN (QWEN 3.5 4B)\n" + plan
