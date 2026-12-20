"""
OYA Core 2.0 - Windows masaustu uygulamasi
===========================================
Tek pencereli, siyah-altin temali yerel AI sohbet uygulamasi.
Iki GGUF modelini (genel sohbet / Roblox-Luau kodlama) yonetir, indirir
ve sirayla calistirir. Konusma gecmisi yerel SQLite'ta tutulur.

Bu dosya iki onceki surumun (1.1 ve 2.0) birlestirilmis ve duzeltilmis
halidir. Degisiklikler (OYA_Setup.exe gereksinimleri icin):
  - KRITIK HATA DUZELTMESI: v2.0'da `urllib.parse` import edilmemisti;
    model indirme URL'i olusturulurken `urllib.parse.quote` cagrisi
    AttributeError ile patlardi. Simdi dogru import edildi.
  - Kullanici verileri (config.json, oya_memory.db) artik kurulum
    klasorunun (Program Files vb., standart kullanicilar icin yazilamaz)
    ALTINDA degil, %LOCALAPPDATA%\\OYA Core altinda tutuluyor.
  - GPU katmani (n_gpu_layers) once config'te yazili deger ile denenir;
    yukleme CUDA/cuBLAS hatasiyla basarisiz olursa otomatik olarak
    n_gpu_layers=0 (CPU) ile tekrar denenir ve kullaniciya bildirilir.
  - Internet olmadan model indirme denemesi acik/anlasilir bir hata
    verir; modeller zaten diskteyse uygulama tamamen cevrimdisi calisir
    (hicbir sohbet istegi internete cikmaz).
  - Konsol penceresi gostermeden calisacak sekilde (PyInstaller
    --windowed) paketlenebilir; yakalanmayan hatalar QMessageBox ile
    gosterilir, sessizce kapanmaz.
"""
import sys, json, sqlite3, traceback, urllib.request, urllib.error, urllib.parse, shutil, os, secrets
from studio_mcp import StudioMCP as StudioBridge
from oya_prime import OyaPrime
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTextEdit, QLineEdit, QFileDialog, QComboBox, QFrame,
    QMessageBox, QProgressBar, QDialog, QDialogButtonBox, QGroupBox,
    QStackedWidget, QCheckBox, QSplashScreen
)

APP_NAME = "OYA Core"
APP_VERSION = "2.0"

# Uygulamanin calistirildigi klasor (kurulumda Program Files altinda,
# standart kullanici icin salt-okunur olabilir -> kullanici verisi burada
# TUTULMAZ, sadece gomulu varliklar (ikon vb.) icin kullanilir).
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    # PyInstaller 6 onedir veri dosyalarini varsayilan olarak _internal'a koyar.
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
else:
    APP_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = APP_DIR
ASSET_DIR = RESOURCE_DIR / "assets"
if not ASSET_DIR.is_dir() and (APP_DIR / "assets").is_dir():
    ASSET_DIR = APP_DIR / "assets"

# Kullaniciya ozel, her zaman yazilabilir veri klasoru.
def _user_data_root() -> Path:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
    else:
        base = str(Path.home() / ".local" / "share")
    return Path(base) / "OYA Core"

USER_DIR = _user_data_root()
DATA_DIR = USER_DIR / "data"
MODEL_DIR = USER_DIR / "models"
DATA_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_PATH = DATA_DIR / "config.json"
DB_PATH = DATA_DIR / "oya_memory.db"

DEFAULT_CONFIG = {
    "general_model": "",
    "coding_model": "",
    "context_size": 4096,
    "gpu_layers": 0,
    "temperature": 0.65,
    "max_tokens": 512,
    "download_dir": str(MODEL_DIR),
    "voice_enabled": True,
    "studio_token": "",
}

MODEL_CATALOG = {
    "general": {
        "label": "Qwen 3.5 4B - Genel sohbet",
        "repo": "ggml-org/Qwen3.5-4B-GGUF",
        "quant_hint": "q4_k_m",
        "approx_bytes": 3_250_000_000,
    },
    "coding": {
        "label": "Roblox-Coder V2 - Kodlama",
        "repo": "preferedev/Roblox-Coder-v2_gguf",
        "quant_hint": "q4_k_m",
        "approx_bytes": 2_980_000_000,
    },
}


# ---------------------------------------------------------------------------
# Config / DB yardimcilari
# ---------------------------------------------------------------------------

def load_config():
    data = {}
    if CONFIG_PATH.exists():
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
    config = {**DEFAULT_CONFIG, **data}
    # Once-only migration for older installs: use a practical 4K context
    # and cap the default response length without touching model file paths
    # or the user's GPU-layer preference.
    changed = False
    try:
        if int(config.get("context_size", 2048)) < 4096:
            config["context_size"] = 4096
            changed = True
    except (TypeError, ValueError):
        config["context_size"] = 4096
        changed = True
    try:
        if int(config.get("max_tokens", 512)) > 512:
            config["max_tokens"] = 512
            changed = True
    except (TypeError, ValueError):
        config["max_tokens"] = 512
        changed = True
    if changed:
        save_config(config)
    return config


def save_config(config):
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


def init_db():
    with sqlite3.connect(DB_PATH) as con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS messages ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, "
            "content TEXT NOT NULL, created_at TEXT NOT NULL)"
        )


def save_message(role, content):
    with sqlite3.connect(DB_PATH) as con:
        con.execute(
            "INSERT INTO messages(role, content, created_at) VALUES(?,?,?)",
            (role, content, datetime.now().isoformat(timespec="seconds")),
        )


def recent_history(limit=12):
    with sqlite3.connect(DB_PATH) as con:
        rows = con.execute(
            "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [{"role": r, "content": c} for r, c in reversed(rows)]


def choose_model(text, mode):
    if mode == "Genel sohbet":
        return "general"
    if mode == "Kodlama / Roblox":
        return "coding"
    keywords = ("luau", "roblox", "script", "localscript", "serverscript",
                "python", "kod", "hata", "debug", "fonksiyon", "api")
    return "coding" if any(k in text.lower() for k in keywords) else "general"


def is_online(timeout=3.0) -> bool:
    """Gercek bir indirme denemeden once hizli baglanti kontrolu."""
    try:
        urllib.request.urlopen("https://huggingface.co", timeout=timeout)
        return True
    except Exception:
        return False


def clean_assistant_response(raw):
    """Return only a user-facing answer; never replace model failures with a greeting."""
    import re

    answer = (raw or "").strip()
    final_markers = (
        r"(?is)Final\s+(?:Polish|Answer)(?:\s*\([^)]*\))?\s*:\s*",
        r"(?is)Nihai\s+Cevap\s*:\s*",
        r"(?is)Son\s+Cevap\s*:\s*",
    )
    for marker in final_markers:
        matches = list(re.finditer(marker, answer))
        if matches:
            answer = answer[matches[-1].end():].strip()
            break

    # Some GGUF chat templates put private reasoning in tagged blocks.
    answer = re.sub(r"(?is)<(?:think|analysis)>.*?</(?:think|analysis)>", " ", answer)
    answer = re.sub(r"(?is)<\|(?:im_start|im_end|end_of_turn|fim_suffix)\|>", " ", answer)
    answer = answer.strip()

    # If an untagged reasoning dump is all the model returned, signal failure.
    # Do not mask it with the same canned welcome message on every prompt.
    if re.search(r"(?i)thinking\s+process|analyze\s+the\s+request|final\s+polish", answer):
        return ""
    return answer


# ---------------------------------------------------------------------------
# Arka plan is parcaciklari
# ---------------------------------------------------------------------------

class InferenceWorker(QThread):
    finished_text = Signal(str, str)
    failed = Signal(str)
    status = Signal(str)

    def __init__(self, prompt, history, model_path, config, model_label):
        super().__init__()
        self.prompt = prompt
        self.history = history
        self.model_path = model_path
        self.config = config
        self.model_label = model_label

    def _load_llama(self, Llama, gpu_layers):
        return Llama(
            model_path=self.model_path,
            n_ctx=int(self.config.get("context_size", 4096)),
            n_threads=4,
            n_threads_batch=4,
            n_batch=128,
            n_gpu_layers=int(gpu_layers),
            verbose=False,
        )

    def run(self):
        try:
            if not self.model_path:
                self.failed.emit(
                    "Bu gorev turu icin henuz GGUF model dosyasi secilmedi. "
                    "Model Merkezi bolumunden modeli indir veya sec."
                )
                return
            if not Path(self.model_path).is_file():
                self.failed.emit(
                    "Model dosyasi bulunamadi. Model Merkezi bolumunden dogru "
                    ".gguf dosyasini yeniden sec."
                )
                return
            try:
                from llama_cpp import Llama
            except ImportError:
                self.failed.emit(
                    "Yerel calistirma motoru (llama-cpp-python) kurulu degil. "
                    "Kurulumu KURULUM.bat ile tekrar calistir."
                )
                return

            requested_gpu = int(self.config.get("gpu_layers", 0))
            llm = None
            used_gpu = requested_gpu
            if requested_gpu > 0:
                self.status.emit(f"{self.model_label} modeli GPU ile yukleniyor...")
                try:
                    llm = self._load_llama(Llama, requested_gpu)
                except Exception:
                    # Donanim/surucu/derleme uyumsuzlugu: otomatik olarak CPU'ya dus.
                    self.status.emit(
                        "GPU ile yukleme basarisiz oldu, CPU moduna geciliyor..."
                    )
                    used_gpu = 0
            if llm is None:
                self.status.emit(f"{self.model_label} modeli CPU ile yukleniyor...")
                llm = self._load_llama(Llama, 0)
                used_gpu = 0

            messages = [{
                "role": "system",
                "content": (
                    "Sen OYA Core'sun: Turkce konusan, acik ve durust bir kisisel "
                    "asistansin. Yapmadigin islemi yapmis gibi soyleme. Emin "
                    "degilsen belirt. Kullanicinin dosyalarini ve bilgisayarini "
                    "kendiliginden degistirdigini iddia etme. Kod verirken "
                    "gerekli uyarilari ekle.\n\n"
                    "COK ONEMLI CEVAP KURALI: Kullaniciya yalnizca dogrudan "
                    "verilecek nihai cevabi yaz. Thinking Process, dusunme "
                    "sureci, analiz, plan, adim adim ic muhakeme, persona "
                    "analizi veya taslak ASLA yazma. Bu bolumleri kullaniciya "
                    "gosterme. Baslik olarak 'OYA CORE' ekleme. Dogal, kisa "
                    "ve akici Turkce kullan. Selamlasmaya yalnizca selam ver. "
                    "Cevabi yarim birakma. Sadece nihai cevabi dondur. /no_think"
                ),
            }]
            messages.extend(self.history)
            messages.append({"role": "user", "content": self.prompt})
            self.status.emit("OYA yanit hazirliyor" + (" (CPU modu)..." if used_gpu == 0 and requested_gpu > 0 else "..."))
            result = llm.create_chat_completion(
                messages=messages,
                temperature=float(self.config.get("temperature", 0.65)),
                max_tokens=int(self.config.get("max_tokens", 700)),
            )
            raw_answer = result["choices"][0]["message"].get("content", "")
            answer = clean_assistant_response(raw_answer)
            if not answer:
                self.failed.emit(
                    "Model bu mesaj için kullanıcıya gösterilebilir bir cevap üretmedi. "
                    "Düşünme metni yerine nihai cevap üretilemedi; tekrar deneyebilirsin."
                )
                del llm
                return
            label = self.model_label + (" - CPU moduna dusuldu" if used_gpu == 0 and requested_gpu > 0 else "")
            self.finished_text.emit(answer, label)
            del llm
        except Exception as exc:
            self.failed.emit(
                f"Model calistirilirken hata olustu:\n{exc}\n\n{traceback.format_exc(limit=3)}"
            )


class SpeechWorker(QThread):
    failed = Signal(str)

    def __init__(self, text):
        super().__init__()
        self.text = text

    def run(self):
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty("rate", 175)
            engine.setProperty("volume", 1.0)
            voices = engine.getProperty("voices") or []
            for voice in voices:
                info = (str(getattr(voice, "name", "")) + " " +
                        str(getattr(voice, "id", "")) + " " +
                        str(getattr(voice, "languages", ""))).lower()
                if "turkish" in info or "türk" in info or "tr-tr" in info or "041f" in info:
                    engine.setProperty("voice", voice.id)
                    break
            engine.say(self.text)
            engine.runAndWait()
            engine.stop()
        except Exception as exc:
            self.failed.emit(str(exc))



class StudioAgentWorker(QThread):
    finished_text = Signal(str)
    failed = Signal(str)
    status = Signal(str)

    def __init__(self, prompt, model_path, config, bridge):
        super().__init__()
        self.prompt = prompt
        self.model_path = model_path
        self.config = config
        self.bridge = bridge

    def _parse_action(self, raw):
        """Parse a tool action, while allowing a genuine no-tool final answer."""
        text = (raw or "").strip()
        if not text:
            raise ValueError("Model boş yanıt döndürdü.")
        # Some local instruct models wrap the required JSON in a code fence
        # or add a short preamble. Extract the outermost JSON object first.
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            try:
                action = json.loads(text[start:end + 1])
                if isinstance(action, dict):
                    return action
            except json.JSONDecodeError:
                pass
        # A request such as "no tools; only say TAMAM" is a valid final
        # response, not a failed tool call. Never execute guessed actions.
        return {"action": "final", "message": text}

    def _tool_brief(self):
        # Keep every permitted tool, but omit verbose prose from MCP schemas.
        # Names, argument types, enums and required fields are enough for
        # compact tool selection while preserving the full available surface.
        brief = []
        for tool in self.bridge.tools:
            schema = tool.get("inputSchema") or {}
            props = schema.get("properties") or {}
            args = {}
            for key, value in props.items():
                if not isinstance(value, dict):
                    continue
                item = {"type": value.get("type", "any")}
                if value.get("enum"):
                    item["enum"] = value["enum"]
                if value.get("items", {}).get("type"):
                    item["items"] = value["items"]["type"]
                args[key] = item
            brief.append({
                "name": tool.get("name"),
                "description": (tool.get("description") or "")[:72],
                "required": schema.get("required", []),
                "args": args,
            })
        return json.dumps(brief, ensure_ascii=False, separators=(",", ":"))

    def run(self):
        try:
            if not self.model_path or not Path(self.model_path).is_file():
                self.failed.emit("Roblox-Coder V2 modeli bulunamadı. Model Merkezi'nden modeli seç.")
                return
            if not self.bridge.running:
                self.failed.emit("Önce Roblox Studio MCP bağlantısını başlat.")
                return
            from llama_cpp import Llama
            requested_gpu = int(self.config.get("gpu_layers", 0))
            # Studio agent needs room for MCP tool descriptions and the user task.
            studio_context = max(4096, int(self.config.get("context_size", 4096)))
            try:
                llm = Llama(model_path=self.model_path, n_ctx=studio_context,
                            n_threads=4, n_threads_batch=4, n_batch=128,
                            n_gpu_layers=requested_gpu, verbose=False)
            except Exception:
                llm = Llama(model_path=self.model_path, n_ctx=studio_context,
                            n_threads=4, n_threads_batch=4, n_batch=128,
                            n_gpu_layers=0, verbose=False)
            system = (
                "Sen OYA'sın; Roblox Studio'nun yerleşik MCP araçlarını kullanan Türkçe oyun geliştirme ajanısın. "
                "Yalnızca tek JSON nesnesi döndür, Markdown yazma. Araç çağrısı biçimi: "
                '{"action":"call_tool","tool":"araç_adı","arguments":{...}}. '
                'Bittiğinde {"action":"final","message":"..."} döndür. '
                "Kullanılabilir araçların adları, açıklamaları ve argüman şemaları: " + self._tool_brief() + " "
                "Önce list_roblox_studios aracını çağır; dönen studio_id değerini sonraki tüm araç çağrılarına ekle. "
                "Bir araç şemasında datamodel_type gerekiyorsa Edit kullan; Client/Server yalnızca gerçekten gerekliyse. "
                "Önce mevcut yapıyı incele. Script düzenlemeden önce script_read ile kaynak kodunu oku; "
                "değişikliklerden sonra tekrar okuyarak doğrula. Studio araçlarının gerçek sonuçlarına dayan. "
                "Kullanıcı açıkça istemedikçe mevcut oyun içeriğini silme, yeri kapatma veya kaydetme. "
                "Oyunu yayınlama, hesap/şifre işlemi veya satın alma yapma. "
                "Kullanıcı Creator Store içeriği isterse önce search_asset ile ara, uygun sonucu kullanıcı isteğine göre insert_asset ile ekle. "
                "Oyun testinde get_studio_state ve get_console_output ile doğrulama yap; ekran görüntüsü gerekiyorsa screen_capture kullan. "
                "En fazla 8 araç çağrısı yap. Her zaman Türkçe yanıt ver. /no_think"
            )
            messages = [{"role": "system", "content": system},
                        {"role": "user", "content": self.prompt}]
            available = {item.get("name") for item in self.bridge.tools}
            for step in range(8):
                self.status.emit(f"OYA Roblox Studio ile çalışıyor ({step + 1}/8)...")
                result = llm.create_chat_completion(
                    messages=messages, temperature=0.15, max_tokens=768
                )
                raw = result["choices"][0]["message"].get("content", "")
                action = self._parse_action(raw)
                if action.get("action") == "final":
                    self.finished_text.emit(str(action.get("message", "İşlem tamamlandı.")))
                    del llm
                    return
                if action.get("action") != "call_tool":
                    raise ValueError("Model geçersiz bir Studio MCP işlemi üretti.")
                name = str(action.get("tool", ""))
                if name not in available:
                    raise ValueError("İstenen Studio MCP aracı izinli değil: " + name)
                payload = action.get("arguments") or {}
                if not isinstance(payload, dict):
                    raise ValueError("Studio MCP araç argümanları nesne biçiminde olmalı.")
                self.status.emit("Studio MCP aracı çalıştırılıyor: " + name)
                tool_result = self.bridge.execute(name, payload, timeout=90.0)
                compact = json.dumps(tool_result, ensure_ascii=False)
                if len(compact) > 1800:
                    compact = compact[:1800] + "... (sonuç kısaltıldı)"
                messages.append({"role": "assistant", "content": raw})
                messages.append({"role": "user", "content": "STUDIO_MCP_ARACI_SONUCU: " + compact +
                                "\nGerçek sonuca göre sonraki adımı seç veya final yanıtı ver."})
                # Keep the original task and only the latest tool exchange.
                if len(messages) > 4:
                    messages = [messages[0], messages[1], *messages[-2:]]
            self.finished_text.emit("Güvenli adım sınırına ulaşıldı. Sonuçları inceleyip devam görevi verebilirsin.")
            del llm
        except Exception as exc:
            self.failed.emit(f"Studio ajanı işlemi tamamlayamadı: {exc}")


class ModelDownloadWorker(QThread):
    progress = Signal(int, str)
    completed = Signal(str, str)
    failed = Signal(str)

    def __init__(self, key, target_dir):
        super().__init__()
        self.key = key
        self.target_dir = Path(target_dir)

    def _resolve_file(self, repo, quant_hint):
        api = f"https://huggingface.co/api/models/{repo}/tree/main?recursive=true"
        req = urllib.request.Request(api, headers={"User-Agent": f"OYA-Core/{APP_VERSION}"})
        with urllib.request.urlopen(req, timeout=40) as response:
            files = json.loads(response.read().decode("utf-8"))
        candidates = [f for f in files if f.get("type") == "file" and f.get("path", "").lower().endswith(".gguf")]
        if not candidates:
            raise RuntimeError("Bu depoda GGUF dosyasi bulunamadi. Model deposunun yapisi degismis olabilir.")
        hinted = [f for f in candidates if quant_hint in f.get("path", "").lower()]
        chosen = sorted(hinted or candidates, key=lambda f: f.get("size", 10 ** 18))[0]
        return chosen["path"], int(chosen.get("size", 0))

    def run(self):
        try:
            info = MODEL_CATALOG[self.key]
            if not is_online():
                self.failed.emit(
                    "Internet baglantisi bulunamadi. Model indirmek icin internete "
                    "baglanman gerekir; model zaten diskteyse bu adimi atlayip "
                    "dogrudan 'GGUF dosyasi sec' ile ekleyebilirsin."
                )
                return
            filename, total = self._resolve_file(info["repo"], info["quant_hint"])
            self.target_dir.mkdir(parents=True, exist_ok=True)
            target = self.target_dir / Path(filename).name
            if target.exists() and total and target.stat().st_size == total:
                self.completed.emit(self.key, str(target))
                return
            free = shutil.disk_usage(self.target_dir).free
            need = total or info["approx_bytes"]
            if free < need * 1.10:
                self.failed.emit(
                    f"Yeterli bos alan yok. {info['label']} icin yaklasik "
                    f"{need/1_000_000_000:.1f} GB gerekiyor. Bos alan: {free/1_000_000_000:.1f} GB."
                )
                return
            url = f"https://huggingface.co/{info['repo']}/resolve/main/{urllib.parse.quote(filename)}?download=true"
            req = urllib.request.Request(url, headers={"User-Agent": f"OYA-Core/{APP_VERSION}"})
            temp = target.with_suffix(target.suffix + ".part")
            self.progress.emit(0, f"{Path(filename).name} indiriliyor...")
            with urllib.request.urlopen(req, timeout=60) as response, open(temp, "wb") as out:
                downloaded = 0
                while True:
                    chunk = response.read(8 * 1024 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
                    downloaded += len(chunk)
                    pct = int(downloaded * 100 / total) if total else 0
                    self.progress.emit(
                        min(pct, 99),
                        f"{Path(filename).name}: {downloaded/1e9:.2f} / {(total or downloaded)/1e9:.2f} GB",
                    )
            if total and temp.stat().st_size != total:
                raise RuntimeError("Indirilen dosyanin boyutu beklenen degerle eslesmedi.")
            temp.replace(target)
            self.progress.emit(100, "Indirme tamamlandi.")
            self.completed.emit(self.key, str(target))
        except urllib.error.URLError:
            self.failed.emit("Internete ulasilamadi. Baglantini kontrol edip tekrar dene.")
        except Exception as exc:
            try:
                if "temp" in locals() and temp.exists():
                    temp.unlink()
            except Exception:
                pass
            self.failed.emit(f"Model indirilemedi: {exc}")


# ---------------------------------------------------------------------------
# Ana pencere
# ---------------------------------------------------------------------------

class OYAWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        if not self.config.get("studio_token"):
            self.config["studio_token"] = secrets.token_urlsafe(32)
            save_config(self.config)
        self.studio_bridge = StudioBridge(backup_dir=USER_DIR / "studio_backups")
        self.prime = OyaPrime()
        self.studio_worker = None
        self.worker = None
        self.download_worker = None
        self.speech_worker = None
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1120, 760)
        self.setMinimumSize(850, 600)
        self.setStyleSheet("""
            QWidget { background: #0b0d12; color: #eef0f5; font-family: 'Segoe UI'; font-size: 10pt; }
            QLabel#eyebrow { color: #ff5267; font-size: 8pt; font-weight: 700; letter-spacing: 1.6px; }
            QLabel#pageTitle { color: #f5f6fa; font-size: 24pt; font-weight: 700; }
            QLabel#modelStatus { color: #c6cad4; font-size: 9pt; padding: 10px; background: #171a22; border: 1px solid #303541; border-radius: 9px; }
            QLabel#status { color: #a5aab6; padding: 4px; }
            QLabel#cardValue { color: #ff6477; font-size: 17pt; font-weight: 700; }
            QFrame#hero { background: #1b1118; border: 1px solid #6e2637; border-radius: 16px; }
            QFrame#statCard, QFrame#panel { background: #14171e; border: 1px solid #292e39; border-radius: 13px; }
            QPushButton#nav { text-align: left; background: transparent; border: 1px solid transparent; color: #c5c9d3; padding: 12px 13px; border-radius: 9px; }
            QPushButton#nav:hover { background: #1c2029; border-color: #373e4b; color: #ffffff; }
            QPushButton#nav[active="true"] { background: #321720; border: 1px solid #873044; color: #ff8796; font-weight: 700; }
            QPushButton#quick { text-align: left; background: #1b1f28; border: 1px solid #333a47; padding: 10px 12px; }
            QTextEdit#chatView { background: #10141b; border: 1px solid #2b303b; border-radius: 12px; padding: 16px; }
            QFrame#sidebar { background: #10131a; border-right: 1px solid #252a34; }
            QLabel#brand { color: #f5f6fa; font-size: 21pt; font-weight: 800; letter-spacing: 2px; }
            QLabel#sub { color: #9299a8; font-size: 9pt; }
            QPushButton { background: #1c2029; border: 1px solid #343b48; border-radius: 9px; padding: 10px 14px; }
            QPushButton:hover { border: 1px solid #e3435b; background: #29202a; }
            QPushButton#gold { background: #e8324e; color: #ffffff; font-weight: 700; border: 0; }
            QPushButton#gold:hover { background: #ff5267; }
            QTextEdit, QLineEdit, QComboBox { background: #171a22; border: 1px solid #343b48; border-radius: 9px; padding: 10px; selection-background-color: #a82d43; }
            QComboBox QAbstractItemView { background: #171a22; selection-background-color: #7e2638; }
            QProgressBar { border: 0; background: #292e39; border-radius: 4px; height: 7px; text-align: center; }
            QProgressBar::chunk { background: #f0445d; border-radius: 4px; }
        """)
        icon_path = ASSET_DIR / "oya_icon.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.build_ui()
        init_db()
        self.load_chat()
        self.refresh_model_status()

    def build_ui(self):
        self.nav_buttons = {}
        root = QWidget(); self.setCentralWidget(root)
        outer = QHBoxLayout(root); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)

        side = QFrame(); side.setObjectName("sidebar"); side.setFixedWidth(252)
        sl = QVBoxLayout(side); sl.setContentsMargins(20, 26, 20, 20); sl.setSpacing(10)
        brand_row = QHBoxLayout(); brand_row.setSpacing(12)
        self.brand_logo = QLabel()
        logo_path = ASSET_DIR / "oya_logo.png"
        if logo_path.is_file():
            pixmap = QPixmap(str(logo_path))
            self.brand_logo.setPixmap(pixmap.scaled(58, 58, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.brand_logo.setFixedSize(58, 58)
        brand_text = QVBoxLayout(); brand_text.setSpacing(0)
        brand = QLabel("OYA CORE"); brand.setObjectName("brand")
        sub = QLabel("Daha Akıllı. Daha Güçlü."); sub.setObjectName("sub")
        brand_text.addWidget(brand); brand_text.addWidget(sub)
        brand_row.addWidget(self.brand_logo); brand_row.addLayout(brand_text, 1)
        sl.addLayout(brand_row); sl.addSpacing(28)
        section = QLabel("ÇALIŞMA ALANI"); section.setObjectName("sub"); sl.addWidget(section)
        for key, label in (("home", "⌂   Genel Bakış"), ("chat", "✦   Yeni Sohbet"), ("memory", "▤   Sohbet Geçmişi")):
            btn = QPushButton(label); btn.setObjectName("nav"); btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, page=key: self.show_page(page))
            self.nav_buttons[key] = btn; sl.addWidget(btn)
        sl.addSpacing(18)
        section2 = QLabel("SİSTEM"); section2.setObjectName("sub"); sl.addWidget(section2)
        self.model_btn = QPushButton("⚙   Model ve Ayarlar"); self.model_btn.setObjectName("nav")
        self.model_btn.clicked.connect(self.open_settings); sl.addWidget(self.model_btn)
        self.studio_btn = QPushButton("▣   Roblox Studio"); self.studio_btn.setObjectName("nav")
        self.studio_btn.clicked.connect(lambda: self.show_page("studio")); sl.addWidget(self.studio_btn)
        self.about_btn = QPushButton("ⓘ   OYA Hakkında"); self.about_btn.setObjectName("nav")
        self.about_btn.clicked.connect(self.show_about); sl.addWidget(self.about_btn)
        sl.addStretch()
        status_title = QLabel("MODEL DURUMU"); status_title.setObjectName("sub"); sl.addWidget(status_title)
        self.model_status = QLabel("Modeller kontrol ediliyor...")
        self.model_status.setWordWrap(True); self.model_status.setObjectName("modelStatus"); sl.addWidget(self.model_status)
        foot = QLabel("OYA CORE  •  PRIVATE  •  LOCAL"); foot.setObjectName("sub"); sl.addWidget(foot)
        outer.addWidget(side)

        self.pages = QStackedWidget(); outer.addWidget(self.pages, 1)
        self.home_page = self.build_home_page()
        self.chat_page = self.build_chat_page()
        self.memory_page = self.build_memory_page()
        self.studio_page = self.build_studio_page()
        self.pages.addWidget(self.home_page); self.pages.addWidget(self.chat_page); self.pages.addWidget(self.memory_page); self.pages.addWidget(self.studio_page)
        self.show_page("home")

    def _page_shell(self, eyebrow, heading, description):
        page = QWidget()
        layout = QVBoxLayout(page); layout.setContentsMargins(34, 28, 34, 28); layout.setSpacing(18)
        labels = QVBoxLayout(); labels.setSpacing(4)
        small = QLabel(eyebrow.upper()); small.setObjectName("eyebrow")
        title = QLabel(heading); title.setObjectName("pageTitle")
        desc = QLabel(description); desc.setObjectName("sub"); desc.setWordWrap(True)
        labels.addWidget(small); labels.addWidget(title); labels.addWidget(desc)
        top = QHBoxLayout(); top.addLayout(labels); top.addStretch(); layout.addLayout(top)
        return page, layout

    def _make_card(self, heading, value, detail):
        card = QFrame(); card.setObjectName("statCard")
        box = QVBoxLayout(card); box.setContentsMargins(18, 16, 18, 16); box.setSpacing(7)
        h = QLabel(heading.upper()); h.setObjectName("sub")
        v = QLabel(value); v.setObjectName("cardValue")
        d = QLabel(detail); d.setObjectName("sub"); d.setWordWrap(True)
        box.addWidget(h); box.addWidget(v); box.addWidget(d)
        return card

    def build_home_page(self):
        page, layout = self._page_shell("OYA CORE  /  CONTROL CENTER", "Tekrar hoş geldin.",
            "Yerel yapay zekâ çalışma alanın. Modellerin ve sohbetlerin bu bilgisayarda tutulur.")
        hero = QFrame(); hero.setObjectName("hero")
        hl = QVBoxLayout(hero); hl.setContentsMargins(24, 22, 24, 22); hl.setSpacing(10)
        tag = QLabel("DAHA AKILLI. DAHA GÜÇLÜ."); tag.setObjectName("eyebrow")
        headline = QLabel("Fikirlerini projeye dönüştür.")
        headline.setStyleSheet("font-size:22pt;font-weight:700;color:#f5f6fa;")
        copy = QLabel("Sohbet et, kod geliştir ve çalışmalarını tek bir yerel merkezden yönet.")
        copy.setObjectName("sub"); copy.setWordWrap(True)
        start = QPushButton("Yeni sohbet başlat   →"); start.setObjectName("gold")
        start.clicked.connect(self.start_new_chat)
        hl.addWidget(tag); hl.addWidget(headline); hl.addWidget(copy); hl.addSpacing(6); hl.addWidget(start, 0, Qt.AlignLeft)
        layout.addWidget(hero)
        cards = QHBoxLayout(); cards.setSpacing(12)
        self.general_card = self._make_card("Genel sohbet", "Kontrol ediliyor", "Qwen 3.5 4B")
        self.coding_card = self._make_card("Kodlama modeli", "Kontrol ediliyor", "Roblox-Coder V2")
        self.memory_card = self._make_card("Yerel hafıza", "Aktif", "Sohbet geçmişi bu cihazda saklanır")
        cards.addWidget(self.general_card); cards.addWidget(self.coding_card); cards.addWidget(self.memory_card)
        layout.addLayout(cards)
        lower = QHBoxLayout(); lower.setSpacing(12)
        quick = QFrame(); quick.setObjectName("panel")
        ql = QVBoxLayout(quick); ql.setContentsMargins(20, 18, 20, 18)
        qtitle = QLabel("HIZLI ERİŞİM"); qtitle.setObjectName("eyebrow"); ql.addWidget(qtitle)
        for label, callback in (("Sohbete geç", lambda: self.show_page("chat")),
                                ("Sohbet geçmişini aç", lambda: self.show_page("memory")),
                                ("Modelleri yönet", self.open_settings)):
            btn = QPushButton(label); btn.setObjectName("quick"); btn.clicked.connect(callback); ql.addWidget(btn)
        lower.addWidget(quick, 1)
        info = QFrame(); info.setObjectName("panel")
        il = QVBoxLayout(info); il.setContentsMargins(20, 18, 20, 18)
        it = QLabel("ÇALIŞMA PRENSİBİ"); it.setObjectName("eyebrow")
        ib = QLabel("İki model aynı anda değil, sırayla belleğe yüklenir. Modeller indirildikten sonra sohbet işlemleri internet bağlantısı olmadan yapılabilir.")
        ib.setWordWrap(True); ib.setObjectName("sub")
        il.addWidget(it); il.addWidget(ib); il.addStretch()
        lower.addWidget(info, 1); layout.addLayout(lower); layout.addStretch()
        return page

    def build_chat_page(self):
        page, layout = self._page_shell("OYA CORE  /  ASSISTANT", "Sohbet",
            "Genel sohbet veya Roblox kodlama modunu seçerek devam et.")
        top = QHBoxLayout()
        mode_label = QLabel("ÇALIŞMA MODU"); mode_label.setObjectName("eyebrow")
        self.mode = QComboBox(); self.mode.addItems(["Otomatik secim", "Genel sohbet", "Kodlama / Roblox"])
        self.mode.setFixedWidth(210)
        top.addWidget(mode_label); top.addStretch(); top.addWidget(self.mode)
        self.voice_toggle = QCheckBox("Yanıtları seslendir")
        self.voice_toggle.setChecked(bool(self.config.get("voice_enabled", True)))
        self.voice_toggle.toggled.connect(self.set_voice_enabled)
        top.addWidget(self.voice_toggle)
        layout.addLayout(top)
        self.chat = QTextEdit(); self.chat.setReadOnly(True); self.chat.setAcceptRichText(True); self.chat.setObjectName("chatView")
        layout.addWidget(self.chat, 1)
        self.status = QLabel("Hazır. Model durumunu sol menüden kontrol edebilirsin."); self.status.setObjectName("status")
        layout.addWidget(self.status)
        self.progress = QProgressBar(); self.progress.setRange(0, 100); self.progress.setValue(0)
        self.progress.setVisible(False); layout.addWidget(self.progress)
        row = QHBoxLayout(); row.setSpacing(10)
        self.input = QLineEdit(); self.input.setPlaceholderText("OYA'ya bir şey sor...")
        self.input.returnPressed.connect(self.send_message)
        self.send_btn = QPushButton("Gönder   ➤"); self.send_btn.setObjectName("gold"); self.send_btn.clicked.connect(self.send_message)
        row.addWidget(self.input, 1); row.addWidget(self.send_btn); layout.addLayout(row)
        return page


    def build_studio_page(self):
        page, layout = self._page_shell("OYA CORE  /  ROBLOX STUDIO", "Studio kontrol merkezi",
            "OYA, Roblox Studio'nun yerleşik MCP sunucusuna yerel stdio bağlantısı kurar. Bulut sunucusu veya API anahtarı kullanılmaz.")
        panel = QFrame(); panel.setObjectName("panel")
        pl = QVBoxLayout(panel); pl.setContentsMargins(20, 18, 20, 18); pl.setSpacing(12)
        self.studio_status = QLabel("Bağlantı kurulmadı. Önce Studio içinden yerleşik MCP sunucusunu etkinleştir.")
        self.studio_status.setWordWrap(True); self.studio_status.setObjectName("modelStatus")
        pl.addWidget(self.studio_status)
        row = QHBoxLayout()
        install = QPushButton("MCP kurulumunu kontrol et")
        start = QPushButton("Bağlantıyı başlat")
        stop = QPushButton("Bağlantıyı durdur")
        install.clicked.connect(self.install_studio_plugin)
        start.clicked.connect(self.start_studio_bridge)
        stop.clicked.connect(self.stop_studio_bridge)
        row.addWidget(install); row.addWidget(start); row.addWidget(stop)
        pl.addLayout(row)
        actions = QHBoxLayout()
        inspect = QPushButton("Workspace'i incele")
        selection = QPushButton("Seçili nesneleri incele")
        inspect.clicked.connect(lambda: self.run_studio_agent("Workspace içindeki mevcut nesne yapısını incele ve kısa bir özet çıkar."))
        selection.clicked.connect(lambda: self.run_studio_agent("Studio'da seçili nesneleri incele ve ne olduklarını açıkla."))
        actions.addWidget(inspect); actions.addWidget(selection); pl.addLayout(actions)
        self.studio_prompt = QLineEdit()
        self.studio_prompt.setPlaceholderText("Örn. Workspace'e küçük bir test alanı oluştur...")
        self.studio_prompt.returnPressed.connect(self.submit_studio_prompt)
        ask = QPushButton("OYA'ya Studio görevi ver")
        ask.setObjectName("gold"); ask.clicked.connect(self.submit_studio_prompt)
        pl.addWidget(self.studio_prompt); pl.addWidget(ask)
        self.studio_output = QTextEdit(); self.studio_output.setReadOnly(True)
        self.studio_output.setObjectName("chatView")
        self.studio_output.setPlaceholderText("Studio inceleme ve işlem sonuçları burada görünecek.")
        layout.addWidget(panel); layout.addWidget(self.studio_output, 1)
        return page

    def install_studio_plugin(self):
        local = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        mcp_bat = local / "Roblox" / "mcp.bat"
        if mcp_bat.is_file():
            self.studio_status.setText("Roblox Studio MCP dosyası bulundu. Bağlantıyı başlatabilirsin.")
            QMessageBox.information(self, "Roblox Studio MCP",
                "MCP dosyası bulundu. Roblox Studio açıkken Bağlantıyı başlat düğmesine bas.")
        else:
            QMessageBox.information(self, "Roblox Studio MCP kurulumu",
                "Roblox Studio'da şu adımları uygula:\\n\\n"
                "1. Assistant penceresini aç.\\n"
                "2. … menüsünden Manage MCP Servers bölümüne gir.\\n"
                "3. Enable Studio as MCP server seçeneğini aç.\\n"
                "4. Sonra OYA Core'a dönüp Bağlantıyı başlat düğmesine bas.\\n\\n"
                "Bu bağlantı Roblox Studio'nun yerleşik MCP sunucusunu kullanır; "
                "eski OYA Bridge eklentisine ve localhost HTTP köprüsüne ihtiyaç duymaz.")

    def start_studio_bridge(self):
        try:
            self.studio_bridge.start()
            self.studio_status.setText(f"Roblox Studio MCP bağlantısı kuruldu. {len(self.studio_bridge.tools)} araç hazır.")
        except Exception as exc:
            QMessageBox.warning(self, "Bağlantı başlatılamadı", str(exc))

    def stop_studio_bridge(self):
        self.studio_bridge.stop()
        self.studio_status.setText("Roblox Studio MCP bağlantısı durduruldu.")

    def run_studio_agent(self, prompt):
        if self.studio_worker and self.studio_worker.isRunning():
            return
        if not self.studio_bridge.running:
            self.studio_status.setText("Önce Bağlantıyı başlat düğmesine bas.")
            return
        model_path = self.config.get("coding_model", "")
        if not model_path:
            self.studio_status.setText("Roblox-Coder V2 modeli seçili değil. Model Merkezi'nden seç.")
            return
        self.studio_output.append("SEN: " + prompt)
        self.studio_status.setText("OYA Studio görevi hazırlanıyor...")
        self.studio_worker = StudioAgentWorker(prompt, model_path, self.config, self.studio_bridge)
        self.studio_worker.status.connect(self.studio_status.setText)
        self.studio_worker.finished_text.connect(self.on_studio_agent_done)
        self.studio_worker.failed.connect(self.on_studio_agent_error)
        self.studio_worker.start()

    def submit_studio_prompt(self):
        prompt = self.studio_prompt.text().strip()
        if not prompt:
            return
        self.studio_prompt.clear()
        self.run_studio_agent(prompt)

    def on_studio_agent_done(self, message):
        self.studio_output.append("OYA: " + message)
        self.studio_status.setText("Studio görevi tamamlandı.")

    def on_studio_agent_error(self, message):
        self.studio_output.append("HATA: " + message)
        self.studio_status.setText("Studio görevi tamamlanamadı.")

    def build_memory_page(self):
        page, layout = self._page_shell("OYA CORE  /  MEMORY", "Proje Hafızası",
            "Bu bölüm, bu bilgisayarda saklanan sohbet geçmişini gösterir.")
        panel = QFrame(); panel.setObjectName("panel")
        pl = QVBoxLayout(panel); pl.setContentsMargins(20, 18, 20, 18)
        heading = QLabel("SON KONUŞMALAR"); heading.setObjectName("eyebrow"); pl.addWidget(heading)
        self.memory_view = QTextEdit(); self.memory_view.setReadOnly(True); self.memory_view.setObjectName("chatView")
        pl.addWidget(self.memory_view, 1)
        refresh = QPushButton("Geçmişi yenile"); refresh.setObjectName("quick")
        refresh.clicked.connect(self.refresh_memory_view); pl.addWidget(refresh, 0, Qt.AlignRight)
        layout.addWidget(panel, 1)
        return page

    def show_page(self, key):
        self.pages.setCurrentIndex({"home": 0, "chat": 1, "memory": 2, "studio": 3}.get(key, 0))
        for name, button in self.nav_buttons.items():
            button.setProperty("active", name == key)
            button.style().unpolish(button); button.style().polish(button)
        if key == "memory": self.refresh_memory_view()
        if key == "chat" and hasattr(self, "input"): self.input.setFocus()

    def start_new_chat(self):
        self.chat.clear()
        self.append_message("OYA", "Yeni sohbet hazır. Önceki konuşmalar yerel hafızada saklanmaya devam eder.")
        self.show_page("chat")
        self.input.setFocus()

    def refresh_memory_view(self):
        if not hasattr(self, "memory_view"): return
        rows = recent_history(40); self.memory_view.clear()
        if not rows:
            self.memory_view.setPlainText("Henüz kaydedilmiş bir konuşma yok.")
            return
        for role, content in rows:
            self.memory_view.append(("SEN" if role == "user" else "OYA") + "\n" + content + "\n")

    def show_about(self):
        QMessageBox.information(self, "OYA Core hakkında",
            "OYA Core 2.0\nYerel yapay zekâ çalışma alanı\n\n"
            "Genel sohbet ve Roblox kodlama modelleri sırayla çalışır. "
            "Sohbet geçmişi bu bilgisayardaki yerel veritabanında saklanır.")

    def append_message(self, who, text):
        safe = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br>"))
        if who == "Sen":
            color, label = "#e7bd68", "SEN"
        else:
            color, label = "#f0f0f2", "OYA CORE"
        self.chat.append(f'<p style="margin-top:14px;color:{color};font-weight:700">{label}</p><p style="margin-top:4px;color:#e7e7e9;line-height:1.5">{safe}</p>')

    def load_chat(self):
        for role, content in recent_history(60):
            self.append_message("Sen" if role == "user" else "OYA", content)

    def new_chat(self):
        reply = QMessageBox.question(self, "Yeni sohbet", "Yeni sohbet başlatılsın mı? Eski sohbet hafızada kalacak.")
        if reply == QMessageBox.Yes:
            self.start_new_chat()

    def refresh_model_status(self):
        g_ready = bool(self.config.get("general_model"))
        c_ready = bool(self.config.get("coding_model"))
        g = "✓ Genel model hazır" if g_ready else "○ Genel model seçilmedi"
        c = "✓ Kodlama modeli hazır" if c_ready else "○ Kodlama modeli seçilmedi"
        self.model_status.setText(g + "\n" + c + "\n\nModeller sırayla yüklenir.")
        if hasattr(self, "general_card"):
            self.general_card.findChild(QLabel, "cardValue").setText("Hazır" if g_ready else "Eksik")
            self.coding_card.findChild(QLabel, "cardValue").setText("Hazır" if c_ready else "Eksik")

    def open_settings(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("OYA Model Merkezi")
        dlg.setMinimumWidth(620)
        dlg.setStyleSheet(self.styleSheet())
        layout = QVBoxLayout(dlg)
        info = QLabel(
            "Modeller bu bilgisayarda kullanici verisi klasorune indirilir "
            f"({MODEL_DIR}). Iki model toplam yaklasik 6 GB yer kaplar. "
            "Indirme internet gerektirir; indirildikten sonra sohbet tamamen "
            "yerel ve cevrimdisi calisir. Modeller ayni anda degil, sirayla "
            "bellege yuklenir."
        )
        info.setWordWrap(True); layout.addWidget(info)

        self.download_status = QLabel("Indirilecek modeli sec."); self.download_status.setWordWrap(True)
        layout.addWidget(self.download_status)
        self.download_progress = QProgressBar(); self.download_progress.setRange(0, 100)
        layout.addWidget(self.download_progress)

        general_box = QGroupBox("Genel sohbet modeli")
        gl = QVBoxLayout(general_box)
        self.general_path_label = QLabel(self.config.get("general_model") or "Henuz indirilmedi")
        self.general_path_label.setWordWrap(True); gl.addWidget(self.general_path_label)
        gr = QHBoxLayout()
        gdownload = QPushButton("Qwen 3.5 4B indir")
        gchoose = QPushButton("GGUF dosyasi sec")
        gr.addWidget(gdownload); gr.addWidget(gchoose); gl.addLayout(gr)
        layout.addWidget(general_box)

        coding_box = QGroupBox("Roblox / Luau kodlama modeli")
        cl = QVBoxLayout(coding_box)
        self.coding_path_label = QLabel(self.config.get("coding_model") or "Henuz indirilmedi")
        self.coding_path_label.setWordWrap(True); cl.addWidget(self.coding_path_label)
        cr = QHBoxLayout()
        cdownload = QPushButton("Roblox-Coder V2 indir")
        cchoose = QPushButton("GGUF dosyasi sec")
        cr.addWidget(cdownload); cr.addWidget(cchoose); cl.addLayout(cr)
        layout.addWidget(coding_box)

        note = QLabel(
            "GPU katman sayisi 0'dan buyukse once GPU ile yuklenir; donanim veya "
            "surucu uyumsuzsa OYA otomatik olarak CPU moduna geri doner."
        )
        note.setWordWrap(True); note.setStyleSheet("color:#b9a36f;")
        layout.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(dlg.reject); buttons.accepted.connect(dlg.accept)
        layout.addWidget(buttons)

        all_buttons = [gdownload, gchoose, cdownload, cchoose]
        gdownload.clicked.connect(lambda: self.start_model_download("general", all_buttons))
        cdownload.clicked.connect(lambda: self.start_model_download("coding", all_buttons))
        gchoose.clicked.connect(lambda: self.pick_model("general_model", "Genel sohbet modeli"))
        cchoose.clicked.connect(lambda: self.pick_model("coding_model", "Kodlama modeli"))
        dlg.exec()

    def start_model_download(self, key, buttons):
        if self.download_worker and self.download_worker.isRunning():
            return
        for b in buttons:
            b.setEnabled(False)
        self.download_progress.setValue(0)
        self.download_status.setText("Indirme hazirlaniyor...")
        target_dir = self.config.get("download_dir") or str(MODEL_DIR)
        self.download_worker = ModelDownloadWorker(key, target_dir)
        self.download_worker.progress.connect(self.on_download_progress)
        self.download_worker.completed.connect(self.on_download_complete)
        self.download_worker.failed.connect(self.on_download_error)
        self.download_worker.finished.connect(lambda: [b.setEnabled(True) for b in buttons])
        self.download_worker.start()

    def on_download_progress(self, percent, message):
        self.download_progress.setValue(percent)
        self.download_status.setText(message)

    def on_download_complete(self, key, path):
        config_key = "general_model" if key == "general" else "coding_model"
        self.config[config_key] = path
        save_config(self.config)
        self.refresh_model_status()
        if config_key == "general_model":
            self.general_path_label.setText(path)
        else:
            self.coding_path_label.setText(path)
        self.download_status.setText("Model OYA'ya eklendi: " + path)
        QMessageBox.information(self, "Model hazir", "Model indirildi ve OYA ayarlarina eklendi.\n\n" + path)

    def on_download_error(self, message):
        self.download_status.setText(message)
        QMessageBox.warning(self, "Model indirilemedi", message)

    def pick_model(self, key, label):
        path, _ = QFileDialog.getOpenFileName(self, f"{label} sec", str(Path.home()), "GGUF modelleri (*.gguf)")
        if path:
            self.config[key] = path
            save_config(self.config)
            self.refresh_model_status()
            if key == "general_model":
                self.general_path_label.setText(path)
            else:
                self.coding_path_label.setText(path)
            self.status.setText(f"{label} eklendi.")

    def send_message(self):
        prompt = self.input.text().strip()
        if not prompt or (self.worker and self.worker.isRunning()):
            return
        self.input.clear(); self.append_message("Sen", prompt); save_message("user", prompt)
        mode = self.mode.currentText()
        plan = self.prime.plan(prompt, mode=mode)
        key = plan.expert + "_model"
        path = self.config.get(key, "")
        label = "Roblox-Coder / Kodlama" if key == "coding_model" else "Genel sohbet"
        history = recent_history(12)[:-1]
        self.send_btn.setEnabled(False); self.status.setText("OYA CORE 1.0 isteği hazırlıyor...")
        self.worker = InferenceWorker(prompt, history, path, self.config, label)
        self.worker.status.connect(self.status.setText)
        self.worker.finished_text.connect(self.on_answer)
        self.worker.failed.connect(self.on_error)
        self.worker.start()

    def set_voice_enabled(self, enabled):
        self.config["voice_enabled"] = bool(enabled)
        save_config(self.config)

    def speak_answer(self, answer):
        if not self.config.get("voice_enabled", True):
            return
        if self.speech_worker and self.speech_worker.isRunning():
            return
        self.speech_worker = SpeechWorker(answer)
        self.speech_worker.failed.connect(
            lambda error: self.status.setText(
                "Sesli okuma kullanilamadi. Windows'ta Turkce metin okuma sesi yuklu olmayabilir."
            )
        )
        self.speech_worker.start()

    def on_answer(self, answer, model_label):
        self.append_message("OYA", answer); save_message("assistant", answer)
        self.speak_answer(answer)
        self.status.setText("Yanıt tamamlandı • OYA CORE 1.0")
        self.send_btn.setEnabled(True); self.input.setFocus()

    def on_error(self, error):
        self.append_message("OYA", error)
        self.status.setText("Islem tamamlanamadi.")
        self.send_btn.setEnabled(True)

    def closeEvent(self, event):
        if (self.worker and self.worker.isRunning()) or (self.studio_worker and self.studio_worker.isRunning()):
            QMessageBox.warning(self, "OYA calisiyor", "OYA bir islem yuruturken uygulamayi kapatmadan once islemin bitmesini bekle.")
            event.ignore()
        else:
            self.studio_bridge.stop()
            event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(QFont("Segoe UI", 10))

    # Konsol penceresi olmadan (--windowed derleme) yakalanmayan bir hata
    # sessizce sonlanmasin diye kullaniciya gosterilsin.
    def excepthook(exc_type, exc_value, exc_tb):
        msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        try:
            QMessageBox.critical(None, "OYA Core - Beklenmeyen hata",
                                  f"Beklenmeyen bir hata olustu:\n\n{exc_value}\n\n"
                                  "Ayrinti asagida. Bu pencereyi kapatabilirsin.\n\n" + msg[-1500:])
        except Exception:
            pass
    sys.excepthook = excepthook

    icon_path = ASSET_DIR / "oya_icon.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    splash = None
    logo_path = ASSET_DIR / "oya_logo.png"
    if logo_path.exists():
        logo_pixmap = QPixmap(str(logo_path))
        if not logo_pixmap.isNull():
            splash = QSplashScreen(logo_pixmap.scaled(360, 360, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            splash.showMessage("OYA CORE  •  Daha Akıllı. Daha Güçlü.",
                               Qt.AlignHCenter | Qt.AlignBottom, Qt.white)
            splash.show()
            app.processEvents()

    window = OYAWindow()
    if splash is not None:
        splash.finish(window)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
