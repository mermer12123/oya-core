import tkinter as tk
from tkinter import ttk, messagebox
import threading, time, json, os, random
from datetime import datetime
import cv2
import numpy as np
import mss
from PIL import Image, ImageTk
import pydirectinput
from pynput import keyboard
from model_runtime import ModelPair

try:
    from rapidocr_onnxruntime import RapidOCR
except Exception:
    RapidOCR = None

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.getenv("LOCALAPPDATA", APP_DIR), "OYA BRAIN", "experience")
os.makedirs(DATA_DIR, exist_ok=True)
MEMORY_FILE = os.path.join(DATA_DIR, "play_memory.json")
ACTIONS = {
    "İleri": ["w"], "Geri": ["s"], "Sol": ["a"], "Sağ": ["d"],
    "İleri + Sol": ["w", "a"], "İleri + Sağ": ["w", "d"],
    "Geri + Sol": ["s", "a"], "Geri + Sağ": ["s", "d"],
    "Zıpla": ["space"], "İleri + Zıpla": ["w", "space"],
    "Bekle": []
}

class OYABrain:
    def __init__(self, root):
        self.root = root
        root.title("OYA BRAIN 2.0 — Dual AI Play & Learn")
        root.geometry("1020x720")
        root.minsize(850, 600)
        root.configure(bg="#111318")
        self.running = False
        self.playing = False
        self.thread = None
        self.agent_thread = None
        self.listener = None
        self.prev_gray = None
        self.frames = 0
        self.started = None
        self.events = []
        self.last_photo = None
        self.ocr_observations = []
        self.last_ocr_text = ""
        self.last_state = "Belirsiz ekran"
        self.state_counts = {}
        self.state_transitions = []
        self.latest_change = 0.0
        self.q = {}
        self.last_action = "Bekle"
        self.model_pair = None
        self.model_loading = False
        self.model_downloading = False
        self.model_error = ""
        self.model_ready = threading.Event()
        self.latest_frame = None
        self.recent_actions = []
        self.last_visual_analysis = ""
        self.total_actions = 0
        self.total_reward = 0.0
        self.load_memory()

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#111318")
        style.configure("TLabel", background="#111318", foreground="#e8e8e8")
        style.configure("TButton", padding=8)
        style.configure("Header.TLabel", font=("Segoe UI", 18, "bold"), foreground="#ff343d")
        style.configure("Status.TLabel", foreground="#aeb4c0")

        top = ttk.Frame(root, padding=16)
        top.pack(fill="x")
        ttk.Label(top, text="OYA BRAIN 2.0", style="Header.TLabel").pack(anchor="w")
        ttk.Label(top, text="Oyunu gözlemler • hareket eder • deneyiminden öğrenir", style="Status.TLabel").pack(anchor="w", pady=(3, 0))

        body = ttk.Frame(root, padding=(16, 4, 16, 12))
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", fill="both", expand=True)
        right = ttk.Frame(body, width=285)
        right.pack(side="right", fill="y", padx=(14, 0))

        self.preview = tk.Label(left, text="Roblox ekranı burada görünecek", bg="#20242d", fg="#aeb4c0", font=("Segoe UI", 12))
        self.preview.pack(fill="both", expand=True)
        controls = ttk.Frame(left)
        controls.pack(fill="x", pady=(10, 0))
        self.start_btn = ttk.Button(controls, text="Gözlemlemeyi başlat", command=self.start)
        self.start_btn.pack(side="left")
        self.play_btn = ttk.Button(controls, text="OYNA + ÖĞREN", command=self.start_playing)
        self.play_btn.pack(side="left", padx=8)
        self.download_btn = ttk.Button(controls, text="Modelleri indir", command=self.download_models)
        self.download_btn.pack(side="left")
        self.stop_btn = ttk.Button(controls, text="Durdur", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left")
        ttk.Button(controls, text="Deneyim klasörünü aç", command=self.open_folder).pack(side="right")

        ttk.Label(right, text="CANLI DURUM", style="Header.TLabel").pack(anchor="w", pady=(0, 8))
        self.status = tk.StringVar(value="Bekliyor")
        ttk.Label(right, textvariable=self.status, style="Status.TLabel", wraplength=260).pack(anchor="w")
        ttk.Label(right, text="GÖRSEL ALGILAMA", style="Header.TLabel").pack(anchor="w", pady=(14, 4))
        self.detect_var = tk.StringVar(value="OCR hazırlanıyor")
        ttk.Label(right, textvariable=self.detect_var, style="Status.TLabel", wraplength=260).pack(anchor="w")
        ttk.Label(right, text="DURUM ANLAMA", style="Header.TLabel").pack(anchor="w", pady=(14, 4))
        self.state_var = tk.StringVar(value="Durum: bekleniyor")
        ttk.Label(right, textvariable=self.state_var, style="Status.TLabel", wraplength=260).pack(anchor="w")
        self.action_var = tk.StringVar(value="Eylem: —")
        self.learn_var = tk.StringVar(value="Öğrenme: 0 eylem")
        ttk.Label(right, textvariable=self.action_var, style="Status.TLabel", wraplength=260).pack(anchor="w", pady=(10, 2))
        ttk.Label(right, textvariable=self.learn_var, style="Status.TLabel", wraplength=260).pack(anchor="w")
        self.frame_var = tk.StringVar(value="0")
        self.change_var = tk.StringVar(value="—")
        self.session_var = tk.StringVar(value="—")
        for title, var in [("İşlenen kare", self.frame_var), ("Ekran değişimi", self.change_var), ("Oturum süresi", self.session_var)]:
            ttk.Label(right, text=title).pack(anchor="w", pady=(12, 2))
            ttk.Label(right, textvariable=var, font=("Segoe UI", 14, "bold")).pack(anchor="w")
        ttk.Separator(right).pack(fill="x", pady=14)
        ttk.Label(right, text="DENEYİM KAYDI", style="Header.TLabel").pack(anchor="w")
        self.log = tk.Text(right, width=34, height=13, bg="#20242d", fg="#d9dee8", insertbackground="white", relief="flat", wrap="word", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True, pady=(8, 0))
        self.write_log("OYA BRAIN 2.0 hazır. Önce 'Modelleri indir' düğmesine bas; indirme bir kez yapılır.")
        self.write_log("Oyun penceresini öne getir. Başlatınca 5 saniye içinde Roblox'a geç.")
        self.write_log("F8: OYA BRAIN'i anında durdur.")
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(500, self.tick_ui)
        self.start_hotkey_listener()

    def write_log(self, msg):
        self.log.insert("end", f"[{datetime.now():%H:%M:%S}] {msg}\n")
        self.log.see("end")

    def load_memory(self):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.q = data.get("q_values", {})
            self.recent_actions = data.get("recent_actions", [])[-12:]
            self.total_actions = int(data.get("total_actions", 0))
            self.total_reward = float(data.get("total_reward", 0.0))
        except Exception:
            self.q = {}
            self.recent_actions = []

    def save_memory(self):
        data = {"app": "OYA BRAIN 2.0", "updated_at": datetime.now().isoformat(timespec="seconds"),
                "q_values": self.q, "total_actions": self.total_actions, "total_reward": round(self.total_reward, 3),
                "note": "Eylem değerleri ekran değişimi geri bildirimiyle güncellenir; bu gerçek kazanma/başarı ölçümü değildir.",
                "models": ["LiquidAI/LFM2.5-VL-450M", "Qwen/Qwen3.5-0.8B"], "recent_actions": self.recent_actions}
        temp = MEMORY_FILE + ".tmp"
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temp, MEMORY_FILE)

    def start_hotkey_listener(self):
        try:
            def on_press(key):
                if key == keyboard.Key.f8:
                    self.root.after(0, self.stop)
            self.listener = keyboard.Listener(on_press=on_press)
            self.listener.daemon = True
            self.listener.start()
        except Exception as e:
            self.write_log("F8 kısayolu başlatılamadı: " + str(e)[:80])

    def start(self):
        if self.running:
            return
        self.running = True
        self.prev_gray = None
        self.frames = 0
        self.events = []
        self.ocr_observations = []
        self.last_ocr_text = ""
        self.state_counts = {}
        self.state_transitions = []
        self.started = time.time()
        self.status.set("Ekran gözlemleniyor")
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.write_log("Gözlem oturumu başladı.")
        self.thread = threading.Thread(target=self.capture_loop, daemon=True)
        self.thread.start()

    def start_playing(self):
        if self.playing:
            return
        if not self.running:
            self.start()
        self.playing = True
        self.play_btn.configure(state="disabled")
        self.ensure_models()
        self.status.set("Roblox penceresine geçiliyor — 5 saniye")
        self.write_log("Oynama modu açıldı. 5 saniye içinde Roblox penceresini öne getir.")
        self.write_log("Acil durdurma: F8.")
        self.agent_thread = threading.Thread(target=self.agent_loop, daemon=True)
        self.agent_thread.start()

    def stop(self):
        was_active = self.running or self.playing
        self.playing = False
        self.running = False
        try:
            pydirectinput.keyUp("w"); pydirectinput.keyUp("a"); pydirectinput.keyUp("s")
            pydirectinput.keyUp("d"); pydirectinput.keyUp("space")
        except Exception:
            pass
        self.start_btn.configure(state="normal")
        self.play_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.status.set("Durduruldu")
        if was_active:
            self.save_session()
            self.save_memory()
            self.write_log("Durduruldu. Oturum ve öğrenme belleği kaydedildi.")

    def download_models(self):
        if self.model_downloading or self.model_loading:
            return
        self.model_downloading = True
        self.download_btn.configure(state="disabled")
        model_dir = os.path.join(os.getenv("LOCALAPPDATA", APP_DIR), "OYA BRAIN", "models")

        def report(message):
            self.root.after(0, self.write_log, message)
            self.root.after(0, self.status.set, message)

        def worker():
            try:
                downloader = ModelPair(model_dir, status_callback=report)
                downloader.download_models(progress_callback=report)
                self.root.after(0, self.write_log, "Model indirme tamamlandı. OYA BRAIN artık modelleri yerelden yükleyebilir.")
                self.root.after(0, self.status.set, "Modeller indirildi — OYNA + ÖĞREN'e basabilirsin.")
            except Exception as exc:
                message = str(exc)
                self.root.after(0, self.write_log, "Model indirme hatası: " + message[:220])
                self.root.after(0, self.status.set, "İndirme tamamlanamadı. Tekrar deneyebilirsin.")
            finally:
                self.model_downloading = False
                self.root.after(0, self.download_btn.configure, {"state": "normal"})

        threading.Thread(target=worker, daemon=True).start()

    def ensure_models(self):
        if self.model_pair is not None or self.model_loading:
            return
        self.model_loading = True
        model_dir = os.path.join(os.getenv("LOCALAPPDATA", APP_DIR), "OYA BRAIN", "models")
        def report(message):
            self.root.after(0, self.write_log, message)
            self.root.after(0, self.status.set, message)
        def load_worker():
            try:
                pair = ModelPair(model_dir, status_callback=report)
                pair.load()
                self.model_pair = pair
                self.model_ready.set()
                self.root.after(0, self.write_log, "LFM2.5-VL-450M ve Qwen3.5-0.8B birlikte hazır.")
            except Exception as exc:
                self.model_error = str(exc)
                self.root.after(0, self.write_log, "Model başlatma hatası: " + self.model_error[:220])
                self.root.after(0, self.status.set, "Model hatası — ayrıntı deneyim kaydında.")
                self.root.after(0, self.stop)
            finally:
                self.model_loading = False
        threading.Thread(target=load_worker, daemon=True).start()

    def agent_loop(self):
        time.sleep(5)
        while self.playing and not self.model_ready.wait(timeout=0.5):
            if self.model_error:
                break
            self.root.after(0, self.status.set, "İki yapay zekâ modeli hazırlanıyor…")
        while self.playing and self.model_ready.is_set():
            if self.latest_frame is None:
                time.sleep(0.25)
                continue
            state = self.last_state
            state_key = state
            values = self.q.setdefault(state_key, {})
            before = self.latest_change
            try:
                frame = self.latest_frame.copy()
                description = self.model_pair.describe_screen(frame)
                self.last_visual_analysis = description
                action, reason, raw_answer = self.model_pair.choose_action(
                    description, self.last_ocr_text, state,
                    list(self.recent_actions), values
                )
                self.recent_actions.append(action)
                self.recent_actions = self.recent_actions[-12:]
                self.root.after(0, self.write_log, "Görsel model: " + description[:180])
                self.root.after(0, self.write_log, "Karar modeli: " + action + (" — " + reason if reason else ""))
            except Exception as e:
                self.root.after(0, self.write_log, "Model karar hatası: " + str(e)[:180])
                action = "Bekle"
                time.sleep(1.0)
            if not self.playing:
                break
            keys = ACTIONS[action]
            try:
                for key in keys:
                    pydirectinput.keyDown(key)
                self.root.after(0, self.update_action, action)
                time.sleep(0.65)
            except Exception as e:
                self.root.after(0, self.write_log, "Girdi hatası: " + str(e)[:100])
                self.root.after(0, self.stop)
                break
            finally:
                for key in keys:
                    try: pydirectinput.keyUp(key)
                    except Exception: pass
            time.sleep(0.45)
            after = self.latest_change
            # Reward is a simple exploration signal, not a measure of winning or skill.
            reward = max(-1.0, min(1.0, (after - before) / 18.0))
            if action == "Bekle" and after < 2:
                reward -= 0.08
            next_state = self.last_state
            old = self.q.setdefault(state_key, {}).get(action, 0.0)
            next_values = self.q.setdefault(next_state, {})
            future = max(next_values.values()) if next_values else 0.0
            self.q[state_key][action] = old + 0.18 * (reward + 0.82 * future - old)
            self.total_actions += 1
            self.total_reward += reward
            if self.total_actions % 10 == 0:
                self.save_memory()
            self.root.after(0, self.update_learning, self.total_actions, self.total_reward, reward)
        self.root.after(0, self.play_stopped)

    def update_action(self, action):
        self.action_var.set("Eylem: " + action)
        self.write_log("Hareket: " + action)

    def update_learning(self, count, total, reward):
        self.learn_var.set(f"Öğrenme: {count} eylem | toplam geri bildirim: {total:.1f}")
        if count % 5 == 0:
            self.write_log(f"Deneyim güncellendi: geri bildirim {reward:+.2f}")

    def play_stopped(self):
        self.play_btn.configure(state="normal")

    def capture_loop(self):
        try:
            with mss.mss() as sct:
                monitor = sct.monitors[1]
                ocr_engine = RapidOCR() if RapidOCR else None
                self.root.after(0, self.set_ocr_status, "Yazı tanıma hazır" if ocr_engine else "OCR yüklenemedi")
                while self.running:
                    shot = np.array(sct.grab(monitor))
                    frame = cv2.cvtColor(shot, cv2.COLOR_BGRA2BGR)
                    gray = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (320, 180))
                    change = float(np.mean(cv2.absdiff(gray, self.prev_gray))) if self.prev_gray is not None else 0.0
                    self.prev_gray = gray
                    self.latest_change = change
                    self.frames += 1
                    if self.frames % 5 == 0:
                        self.events.append({"time": datetime.now().isoformat(timespec="seconds"), "frame": self.frames, "visual_change": round(change, 3)})
                    rgb_for_model = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    model_image = Image.fromarray(rgb_for_model)
                    model_image.thumbnail((512, 512))
                    self.latest_frame = model_image
                    if ocr_engine and self.frames % 10 == 0:
                        try:
                            result, _ = ocr_engine(frame)
                            texts = [str(item[1]).strip() for item in (result or []) if len(item) > 1 and str(item[1]).strip()]
                            detected = " | ".join(texts[:12])
                            if detected and detected != self.last_ocr_text:
                                self.last_ocr_text = detected
                                state, evidence = self.classify_screen(texts)
                                self.ocr_observations.append({"time": datetime.now().isoformat(timespec="seconds"), "frame": self.frames, "screen_state": state, "evidence": evidence, "recognized_text": texts[:20]})
                                self.root.after(0, self.update_ocr, detected, state, evidence)
                        except Exception as err:
                            self.root.after(0, self.set_ocr_status, "OCR hatası: " + str(err)[:80])
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    image = Image.fromarray(rgb)
                    image.thumbnail((760, 520))
                    photo = ImageTk.PhotoImage(image)
                    self.root.after(0, self.update_preview, photo, self.frames, change)
                    time.sleep(0.2)
        except Exception as e:
            self.root.after(0, self.capture_error, str(e))

    def set_ocr_status(self, value):
        self.detect_var.set(value)

    def classify_screen(self, texts):
        joined = " ".join(texts).casefold()
        groups = [
            ("Yükleniyor / geçiş", ["yükleniyor", "loading", "joining", "connecting", "teleporting", "please wait"]),
            ("Ana menü / lobi", ["ana sayfa", "oyuna dön", "oyna", "play", "katıl", "join", "lobby", "server", "menü", "menu"]),
            ("Oyun içi ekran", ["fps", "ping", "round", "tur:", "health", "can:", "score", "skor", "takım", "team", "ammo", "wave", "level"]),
            ("Sonuç / maç sonu", ["victory", "defeat", "kazandın", "kaybettin", "match over", "game over", "sonuçlar", "results", "winner"]),
        ]
        scores = [(label, [word for word in words if word in joined]) for label, words in groups]
        scores.sort(key=lambda item: len(item[1]), reverse=True)
        if not scores or not scores[0][1]:
            return "Belirsiz ekran", []
        if len(scores) > 1 and len(scores[0][1]) == len(scores[1][1]):
            return "Karışık / belirsiz ekran", scores[0][1] + scores[1][1]
        return scores[0][0], scores[0][1][:8]

    def update_ocr(self, value, state, evidence):
        self.detect_var.set(value[:220])
        self.state_var.set("Durum: " + state)
        if state != self.last_state:
            previous = self.last_state
            self.last_state = state
            self.state_counts[state] = self.state_counts.get(state, 0) + 1
            self.state_transitions.append({"from": previous, "to": state, "time": datetime.now().isoformat(timespec="seconds")})
            self.write_log("Durum geçişi: " + previous + " -> " + state)
        self.write_log("Ekran yazısı algılandı: " + value[:120])

    def update_preview(self, photo, count, change):
        if not self.running:
            return
        self.last_photo = photo
        self.preview.configure(image=photo, text="")
        self.frame_var.set(str(count))
        self.change_var.set(f"{change:.2f} / 255")
        if self.started:
            elapsed = int(time.time() - self.started)
            self.session_var.set(f"{elapsed//60:02d}:{elapsed%60:02d}")

    def capture_error(self, err):
        self.write_log("Ekran yakalama hatası: " + err)
        self.status.set("Hata")
        self.stop()
        messagebox.showerror("OYA BRAIN", "Ekran yakalama başlatılamadı:\n" + err)

    def save_session(self):
        if self.started is not None:
            payload = {"app": "OYA BRAIN 2.0", "mode": "visual_perception_and_exploration_control",
                       "started_at": datetime.fromtimestamp(self.started).isoformat(timespec="seconds"),
                       "duration_seconds": round(time.time() - self.started, 1), "processed_frames": self.frames,
                       "total_actions": self.total_actions, "events": self.events, "ocr_observations": self.ocr_observations,
                       "latest_screen_state": self.last_state,
                       "note": "İki modelin ekran analizi ve eylem önerileri kaydedilir. Ekran değişimi gerçek oyun başarısı değildir; öğrenme sinyali yalnızca keşif göstergesidir.",
                       "recent_actions": self.recent_actions, "last_visual_analysis": self.last_visual_analysis}
            name = "session_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".json"
            with open(os.path.join(DATA_DIR, name), "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)

    def open_folder(self):
        os.startfile(DATA_DIR)

    def tick_ui(self):
        if self.running and self.started:
            elapsed = int(time.time() - self.started)
            self.session_var.set(f"{elapsed//60:02d}:{elapsed%60:02d}")
        self.root.after(500, self.tick_ui)

    def close(self):
        self.stop()
        try:
            if self.listener:
                self.listener.stop()
        except Exception:
            pass
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = OYABrain(root)
    root.mainloop()
