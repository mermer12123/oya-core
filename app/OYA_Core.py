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
import sys, json, sqlite3, traceback, urllib.request, urllib.error, urllib.parse, shutil, os
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTextEdit, QLineEdit, QFileDialog, QComboBox, QFrame,
    QMessageBox, QProgressBar, QDialog, QDialogButtonBox, QGroupBox
)

APP_NAME = "OYA Core"
APP_VERSION = "2.0"

# Uygulamanin calistirildigi klasor (kurulumda Program Files altinda,
# standart kullanici icin salt-okunur olabilir -> kullanici verisi burada
# TUTULMAZ, sadece gomulu varliklar (ikon vb.) icin kullanilir).
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent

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
    "context_size": 2048,
    "gpu_layers": 0,
    "temperature": 0.65,
    "max_tokens": 700,
    "download_dir": str(MODEL_DIR),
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
    if CONFIG_PATH.exists():
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            return {**DEFAULT_CONFIG, **data}
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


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
            n_ctx=int(self.config.get("context_size", 2048)),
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
            answer = result["choices"][0]["message"].get("content", "").strip()
            # Bazi dusunme odakli GGUF sablonlari ic muhakemeyi content alanina
            # yazabilir. Bilinen nihai-cevap ayiraclarindan sonrasini goster.
            import re
            final_markers = (
                r"(?is)Final\\s+(?:Polish|Answer)(?:\\s*\\([^)]*\\))?\\s*:\\s*",
                r"(?is)Nihai\\s+Cevap\\s*:\\s*",
                r"(?is)Son\\s+Cevap\\s*:\\s*",
            )
            for marker in final_markers:
                matches = list(re.finditer(marker, answer))
                if matches:
                    answer = answer[matches[-1].end():].strip()
                    break
            # Dusunme metni ayirac olmadan geldiyse ic muhakemeyi kullaniciya
            # gostermek yerine guvenli, kisa bir yanitla degistir.
            if re.search(r"(?i)thinking\\s+process|analyze\\s+the\\s+request|final\\s+polish", answer):
                answer = "Merhaba! Ben OYA Core. Size nasil yardimci olabilirim?"
            if not answer:
                answer = "Model bos yanit dondurdu. Istegini biraz farkli ifade ederek tekrar deneyebilirsin."
            label = self.model_label + (" - CPU moduna dusuldu" if used_gpu == 0 and requested_gpu > 0 else "")
            self.finished_text.emit(answer, label)
            del llm
        except Exception as exc:
            self.failed.emit(
                f"Model calistirilirken hata olustu:\n{exc}\n\n{traceback.format_exc(limit=3)}"
            )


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
        self.worker = None
        self.download_worker = None
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1120, 760)
        self.setMinimumSize(850, 600)
        self.setStyleSheet("""
            QWidget { background: #111216; color: #eeeeef; font-family: 'Segoe UI'; font-size: 10pt; }
            QFrame#sidebar { background: #17181e; border-right: 1px solid #2a2b32; }
            QLabel#brand { color: #e7bd68; font-size: 25pt; font-weight: 700; letter-spacing: 2px; }
            QLabel#sub { color: #999ba5; font-size: 9pt; }
            QPushButton { background: #252630; border: 1px solid #383944; border-radius: 9px; padding: 10px 14px; }
            QPushButton:hover { border: 1px solid #d4a94f; background: #30313b; }
            QPushButton#gold { background: #c99b43; color: #17130b; font-weight: 700; border: 0; }
            QPushButton#gold:hover { background: #e0b85f; }
            QTextEdit, QLineEdit, QComboBox { background: #1b1c23; border: 1px solid #343640; border-radius: 9px; padding: 10px; selection-background-color: #9d762f; }
            QComboBox QAbstractItemView { background: #1b1c23; selection-background-color: #725522; }
            QProgressBar { border: 0; background: #282a32; border-radius: 4px; height: 7px; text-align: center; }
            QProgressBar::chunk { background: #d5aa53; border-radius: 4px; }
        """)
        icon_path = APP_DIR / "assets" / "oya_icon.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.build_ui()
        init_db()
        self.load_chat()
        self.refresh_model_status()

    def build_ui(self):
        root = QWidget(); self.setCentralWidget(root)
        layout = QHBoxLayout(root); layout.setContentsMargins(0, 0, 0, 0); layout.setSpacing(0)

        side = QFrame(); side.setObjectName("sidebar"); side.setFixedWidth(245)
        sl = QVBoxLayout(side); sl.setContentsMargins(20, 24, 20, 20); sl.setSpacing(13)
        brand = QLabel("OYA"); brand.setObjectName("brand")
        sub = QLabel(f"CORE {APP_VERSION}  \u2022  UNIFIED LOCAL AI"); sub.setObjectName("sub")
        sl.addWidget(brand); sl.addWidget(sub); sl.addSpacing(22)
        self.new_btn = QPushButton("\uff0b  Yeni sohbet"); self.new_btn.clicked.connect(self.new_chat); sl.addWidget(self.new_btn)
        self.settings_btn = QPushButton("\u2699  Model Merkezi"); self.settings_btn.clicked.connect(self.open_settings); sl.addWidget(self.settings_btn)
        sl.addStretch()
        self.model_status = QLabel("Modeller kontrol ediliyor..."); self.model_status.setWordWrap(True); self.model_status.setObjectName("sub")
        sl.addWidget(self.model_status)
        foot = QLabel("ONE APP. TWO MODELS. YOUR CONTROL."); foot.setObjectName("sub"); sl.addWidget(foot)
        layout.addWidget(side)

        main = QWidget(); ml = QVBoxLayout(main); ml.setContentsMargins(26, 22, 26, 22); ml.setSpacing(14)
        top = QHBoxLayout()
        title = QLabel("OYA Core"); title.setStyleSheet("font-size: 19pt; font-weight: 650;")
        self.mode = QComboBox(); self.mode.addItems(["Otomatik secim", "Genel sohbet", "Kodlama / Roblox"]); self.mode.setFixedWidth(190)
        top.addWidget(title); top.addStretch(); top.addWidget(QLabel("Calisma modu")); top.addWidget(self.mode)
        ml.addLayout(top)
        self.chat = QTextEdit(); self.chat.setReadOnly(True); self.chat.setAcceptRichText(True)
        self.chat.setStyleSheet("QTextEdit { background:#15161c; border:1px solid #2b2d36; padding:16px; }")
        ml.addWidget(self.chat, 1)
        self.status = QLabel("Hazir. Modelleri Model Merkezi icinden indir."); self.status.setStyleSheet("color:#a7a8b0;")
        ml.addWidget(self.status)
        self.progress = QProgressBar(); self.progress.setRange(0, 100); self.progress.setValue(0); self.progress.setVisible(False); ml.addWidget(self.progress)
        row = QHBoxLayout(); self.input = QLineEdit(); self.input.setPlaceholderText("OYA'ya bir sey sor...")
        self.input.returnPressed.connect(self.send_message)
        self.send_btn = QPushButton("Gonder  \u27a4"); self.send_btn.setObjectName("gold"); self.send_btn.clicked.connect(self.send_message)
        row.addWidget(self.input, 1); row.addWidget(self.send_btn); ml.addLayout(row)
        layout.addWidget(main, 1)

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
        reply = QMessageBox.question(self, "Yeni sohbet", "Yeni sohbet baslatilsin mi? Eski sohbet hafizada kalacak.")
        if reply == QMessageBox.Yes:
            self.chat.clear()
            self.append_message("OYA", "Yeni sohbet hazir. Onceki konusmalar yerel hafizada sakli.")

    def refresh_model_status(self):
        g = "\u2713 Genel model" if self.config.get("general_model") else "\u25cb Genel model secilmedi"
        c = "\u2713 Kodlama modeli" if self.config.get("coding_model") else "\u25cb Kodlama modeli secilmedi"
        self.model_status.setText(g + "\n" + c + "\n\nModeller sirayla yuklenir.")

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
        key = choose_model(prompt, mode) + "_model"
        path = self.config.get(key, "")
        label = "Roblox-Coder / Kodlama" if key == "coding_model" else "Genel sohbet"
        history = recent_history(12)[:-1]
        self.send_btn.setEnabled(False); self.status.setText("Istek hazirlaniyor...")
        self.worker = InferenceWorker(prompt, history, path, self.config, label)
        self.worker.status.connect(self.status.setText)
        self.worker.finished_text.connect(self.on_answer)
        self.worker.failed.connect(self.on_error)
        self.worker.start()

    def on_answer(self, answer, model_label):
        self.append_message("OYA", answer); save_message("assistant", answer)
        self.status.setText(f"Yanit tamamlandi \u2022 {model_label}")
        self.send_btn.setEnabled(True); self.input.setFocus()

    def on_error(self, error):
        self.append_message("OYA", error)
        self.status.setText("Islem tamamlanamadi.")
        self.send_btn.setEnabled(True)

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            QMessageBox.warning(self, "OYA calisiyor", "Model yanit uretirken uygulamayi kapatmadan once islemin bitmesini bekle.")
            event.ignore()
        else:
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

    icon_path = APP_DIR / "assets" / "oya_icon.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = OYAWindow(); window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
