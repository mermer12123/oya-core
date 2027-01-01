import base64
import io
import json
import os
import re
import threading
import time
import webbrowser
from urllib.parse import quote
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError

import mss
from PIL import Image
import pyautogui
import pygetwindow

pyautogui.FAILSAFE = True
APP_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "OYA Evade Companion"
APP_DIR.mkdir(parents=True, exist_ok=True)
HISTORY_FILE = APP_DIR / "history.json"
CONFIG_FILE = APP_DIR / "config.json"
OLLAMA = "http://127.0.0.1:11434"
DEFAULT_CHAT = "qwen2.5:3b"
DEFAULT_VISION = "qwen2.5vl:3b"

def read_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return fallback

class OYAApp:
    def __init__(self, root):
        self.root = root
        self.root.title("OYA — Evade AI Companion")
        self.root.geometry("980x700")
        self.root.minsize(780, 560)
        cfg = read_json(CONFIG_FILE, {})
        self.chat_model = tk.StringVar(value=cfg.get("chat_model", DEFAULT_CHAT))
        self.vision_model = tk.StringVar(value=cfg.get("vision_model", DEFAULT_VISION))
        self.allow_keys = tk.BooleanVar(value=False)
        self.target_window = tk.StringVar(value="")
        self.target_player = tk.StringVar(value="")
        self.watch = False
        self.chat_busy = False
        self.keys_down = set()
        self.history = read_json(HISTORY_FILE, [])
        self._style()
        self._build()
        self.add_message("OYA", "Merhaba! Roblox'u ve Evade sunucusunu kendin aç. Sonra önce 'Ekranı izle' ile dene. Hareket kontrolü güvenlik için kapalı başlar; istersen ayrıca izin verebilirsin.")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _style(self):
        self.root.configure(bg="#101114")
        s = ttk.Style()
        try: s.theme_use("clam")
        except Exception: pass
        s.configure("TFrame", background="#101114")
        s.configure("TLabel", background="#101114", foreground="#eeeeee")
        s.configure("TButton", background="#292b31", foreground="#ffffff", padding=7)
        s.map("TButton", background=[("active", "#a91f2b")])
        s.configure("TEntry", fieldbackground="#202228", foreground="#ffffff")
        s.configure("TCheckbutton", background="#191b20", foreground="#eeeeee")

    def _build(self):
        header = tk.Frame(self.root, bg="#191b20")
        header.pack(fill="x")
        tk.Label(header, text="OYA", bg="#191b20", fg="#ff3948",
                 font=("Segoe UI", 22, "bold")).pack(side="left", padx=(18, 8), pady=9)
        tk.Label(header, text="EVADE AI COMPANION", bg="#191b20", fg="white",
                 font=("Segoe UI", 11, "bold")).pack(side="left")
        self.status = tk.Label(header, text="● Bağlantı bekleniyor", bg="#191b20",
                               fg="#e5b84b", font=("Segoe UI", 9))
        self.status.pack(side="right", padx=16)

        body = tk.Frame(self.root, bg="#101114")
        body.pack(fill="both", expand=True, padx=14, pady=14)
        side = tk.Frame(body, bg="#191b20", width=270)
        side.pack(side="left", fill="y", padx=(0, 12))
        side.pack_propagate(False)

        tk.Label(side, text="YEREL YAPAY ZEKÂ", bg="#191b20", fg="#ff5965",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=12, pady=(14, 5))
        tk.Label(side, text="Sohbet modeli", bg="#191b20", fg="#cccccc").pack(anchor="w", padx=12)
        ttk.Entry(side, textvariable=self.chat_model).pack(fill="x", padx=12, pady=(3, 8))
        tk.Label(side, text="Görüntü modeli", bg="#191b20", fg="#cccccc").pack(anchor="w", padx=12)
        ttk.Entry(side, textvariable=self.vision_model).pack(fill="x", padx=12, pady=(3, 8))
        ttk.Button(side, text="Görüntü modelini indir", command=self.pull_vision).pack(fill="x", padx=12, pady=3)
        ttk.Button(side, text="Ollama bağlantısını test et", command=self.test_connection).pack(fill="x", padx=12, pady=3)
        self.info = tk.Label(side, text="", bg="#191b20", fg="#bfc1c8",
                             wraplength=235, justify="left")
        self.info.pack(anchor="w", padx=12, pady=7)

        ttk.Separator(side).pack(fill="x", padx=12, pady=10)
        tk.Label(side, text="OYA HESABI", bg="#191b20", fg="#ff5965",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=12, pady=(0, 6))
        ttk.Button(side, text="Roblox giriş sayfasını aç", command=self.open_roblox_login).pack(fill="x", padx=12, pady=3)
        ttk.Button(side, text="Evade oyun sayfasını aç", command=self.open_evade_page).pack(fill="x", padx=12, pady=3)
        tk.Label(side, text="Takip edilecek Roblox kullanıcı adı", bg="#191b20", fg="#cccccc").pack(anchor="w", padx=12, pady=(6, 0))
        ttk.Entry(side, textvariable=self.target_player).pack(fill="x", padx=12, pady=(3, 4))
        ttk.Button(side, text="Oyuncu profilini aç (sunucuya sen katıl)", command=self.open_target_profile).pack(fill="x", padx=12, pady=3)
        tk.Label(side, text="OYA hesabıyla Roblox sitesinde giriş yap. Şifreni bu programa yazma veya kaydetme. Giriş ve güvenlik doğrulamasını Roblox sayfasında kendin tamamla; ardından Evade sayfasından oyuna katıl.",
                 bg="#191b20", fg="#aeb0b8", wraplength=238, justify="left",
                 font=("Segoe UI", 8)).pack(fill="x", padx=12, pady=(4, 8))

        ttk.Separator(side).pack(fill="x", padx=12, pady=10)
        tk.Label(side, text="EVADE", bg="#191b20", fg="#ff5965",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=12, pady=(0, 6))
        ttk.Button(side, text="Roblox pencerelerini bul", command=self.refresh_windows).pack(fill="x", padx=12, pady=3)
        self.window_box = ttk.Combobox(side, textvariable=self.target_window, state="readonly")
        self.window_box.pack(fill="x", padx=12, pady=3)
        ttk.Button(side, text="Ekranı izle", command=self.start_watch).pack(fill="x", padx=12, pady=3)
        ttk.Button(side, text="İzlemeyi durdur", command=self.stop_watch).pack(fill="x", padx=12, pady=3)
        ttk.Checkbutton(side, text="OYA'nın W/A/S/D ve boşluk kullanmasına izin ver",
                        variable=self.allow_keys).pack(anchor="w", padx=12, pady=9)
        tk.Label(side, text="Bu sürüm hesap bilgilerini almaz ve kendi başına giriş yapmaz. Roblox girişini ve oyuna katılmayı sen tamamlarsın. Hareket izni kapalıyken yalnızca analiz yapar; açıkken kısa tuş komutları verir.",
                 bg="#191b20", fg="#aeb0b8", wraplength=238, justify="left",
                 font=("Segoe UI", 8)).pack(side="bottom", padx=12, pady=14)

        right = tk.Frame(body, bg="#101114")
        right.pack(side="left", fill="both", expand=True)
        self.chat = tk.Text(right, bg="#191b20", fg="#eeeeee", insertbackground="white",
                            relief="flat", wrap="word", font=("Segoe UI", 10), padx=12, pady=12)
        self.chat.pack(fill="both", expand=True)
        self.chat.configure(state="disabled")
        self.entry = tk.Text(right, height=3, bg="#202228", fg="white",
                             insertbackground="white", relief="flat", wrap="word",
                             font=("Segoe UI", 10), padx=10, pady=8)
        self.entry.pack(fill="x", pady=(10, 0))
        self.entry.bind("<Control-Return>", lambda _e: self.send())
        ttk.Button(right, text="Mesaj gönder", command=self.send).pack(anchor="e", pady=(6, 0))

    def add_message(self, who, message):
        self.chat.configure(state="normal")
        self.chat.insert("end", who + "\n", "speaker")
        self.chat.insert("end", str(message) + "\n\n")
        self.chat.tag_config("speaker", foreground="#ff5965", font=("Segoe UI", 10, "bold"))
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def save(self):
        CONFIG_FILE.write_text(json.dumps({
            "chat_model": self.chat_model.get().strip(),
            "vision_model": self.vision_model.get().strip()
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        HISTORY_FILE.write_text(json.dumps(self.history[-80:], ensure_ascii=False, indent=2), encoding="utf-8")

    def test_connection(self):
        threading.Thread(target=self._test_worker, daemon=True).start()

    def _test_worker(self):
        try:
            with urlopen(OLLAMA + "/api/tags", timeout=5) as response:
                data = json.loads(response.read().decode("utf-8"))
            names = [item.get("name", "") for item in data.get("models", [])]
            self.root.after(0, lambda: self.status.config(text="● Ollama bağlı", fg="#58d68d"))
            self.root.after(0, lambda: self.add_message("Sistem", "Ollama bağlı. Modeller: " + (", ".join(names) or "Henüz model yok")))
        except Exception as exc:
            self.root.after(0, lambda: self.status.config(text="● Bağlantı yok", fg="#e5b84b"))
            self.root.after(0, lambda: self.add_message("Sistem", "Ollama bağlantısı kurulamadı: " + str(exc)))

    def pull_vision(self):
        model = self.vision_model.get().strip() or DEFAULT_VISION
        self.save()
        self.info.config(text=model + " indiriliyor. İndirme birkaç GB olabilir.")
        threading.Thread(target=self._pull_worker, args=(model,), daemon=True).start()

    def _pull_worker(self, model):
        try:
            payload = json.dumps({"name": model, "stream": True}).encode("utf-8")
            req = Request(OLLAMA + "/api/pull", data=payload, headers={"Content-Type": "application/json"})
            with urlopen(req, timeout=3600) as response:
                for line in response:
                    if not line.strip():
                        continue
                    item = json.loads(line.decode("utf-8"))
                    total, done = item.get("total", 0), item.get("completed", 0)
                    text = item.get("status", "İndiriliyor")
                    if total:
                        text += " — %" + str(int(done * 100 / total))
                    self.root.after(0, lambda t=text: self.info.config(text=t))
            self.root.after(0, lambda: self.info.config(text="Görüntü modeli hazır."))
            self.root.after(0, lambda: self.add_message("Sistem", model + " indirildi."))
        except Exception as exc:
            self.root.after(0, lambda: self.info.config(text="Model indirilemedi."))
            self.root.after(0, lambda: self.add_message("Sistem", "Model indirme hatası: " + str(exc)))

    def open_roblox_login(self):
        webbrowser.open("https://www.roblox.com/login")
        self.add_message("Sistem", "Roblox giriş sayfası açıldı. OYA hesabıyla Roblox'un kendi sayfasında giriş yap; şifreni OYA uygulamasına veya sohbete yazma.")

    def open_evade_page(self):
        webbrowser.open("https://www.roblox.com/games/9872472334/Evade")
        self.add_message("Sistem", "Evade oyun sayfası açıldı. Roblox'ta OYA hesabının açık olduğundan emin ol ve oyuna katıl.")

    def open_target_profile(self):
        username = self.target_player.get().strip()
        if not username:
            messagebox.showinfo("OYA", "Önce takip etmek istediğin oyuncunun Roblox kullanıcı adını yaz.")
            return
        webbrowser.open("https://www.roblox.com/search/users?keyword=" + quote(username))
        self.add_message("Sistem", "Roblox kullanıcı araması açıldı. Doğru profili seçip arkadaşlık/sunucuya katılma işlemini Roblox arayüzünden kendin yap. Profil araması tek başına aynı sunucuya katılmayı garanti etmez.")

    def refresh_windows(self):
        titles = []
        for win in pygetwindow.getAllWindows():
            title = (win.title or '').strip()
            if title and ('roblox' in title.lower() or 'evade' in title.lower()):
                titles.append(title)
        self.window_box['values'] = titles
        if titles:
            self.target_window.set(titles[0])
            self.info.config(text='Roblox penceresi seçildi. OYA yalnızca seçilen pencerenin görüntüsünü analiz eder.')
        else:
            self.target_window.set('')
            self.info.config(text='Roblox penceresi bulunamadı. Oyunu açıp tekrar ara.')

    def selected_game_window(self):
        title = self.target_window.get().strip()
        if not title:
            raise RuntimeError('Önce Roblox pencerelerini bulup bir pencere seç.')
        matches = [w for w in pygetwindow.getWindowsWithTitle(title) if w.title == title]
        if not matches:
            raise RuntimeError('Seçilen Roblox penceresi bulunamıyor. Yeniden tara.')
        win = matches[0]
        if win.width < 200 or win.height < 150 or win.isMinimized:
            raise RuntimeError('Roblox penceresi küçültülmüş veya görünür değil.')
        return win

    def screenshot(self):
        win = self.selected_game_window()
        with mss.mss() as screen:
            region = {'left': max(0, win.left), 'top': max(0, win.top), 'width': win.width, 'height': win.height}
            shot = screen.grab(region)
            image = Image.frombytes('RGB', shot.size, shot.rgb)
        image.thumbnail((1152, 648))
        stream = io.BytesIO()
        image.save(stream, format="JPEG", quality=78)
        return base64.b64encode(stream.getvalue()).decode("ascii")

    def start_watch(self):
        if self.watch:
            return
        try:
            self.selected_game_window()
        except Exception as exc:
            messagebox.showwarning('OYA', str(exc))
            return
        self.watch = True
        self.status.config(text="● Ekran izleniyor", fg="#58d68d")
        self.add_message("Sistem", "Ekran izleme başladı. Roblox penceresini önde tut. Durdurmak için 'İzlemeyi durdur' düğmesine bas.")
        self.observe_once()

    def stop_watch(self):
        self.watch = False
        self.release_keys()
        self.status.config(text="● İzleme durdu", fg="#e5b84b")
        self.add_message("Sistem", "İzleme durdu; tüm hareket tuşları bırakıldı.")

    def release_keys(self):
        for key in list(self.keys_down):
            try:
                pyautogui.keyUp(key)
            except Exception:
                pass
        self.keys_down.clear()

    def observe_once(self):
        if not self.watch:
            return
        threading.Thread(target=self._observe_worker, daemon=True).start()

    def _observe_worker(self):
        try:
            image = self.screenshot()
            target_name = self.target_player.get().strip()
            prompt = (
                "Sen OYA adlı Evade oyun yardımcısısın. Bu, Roblox Evade oyun penceresinin ekran görüntüsü. "
                "Hedef oyuncunun Roblox kullanıcı adı: " + (target_name or "belirtilmedi") + ". "
                "Amacın ekrandaki hedef oyuncuyu takip etmeye çalışmak ve görünen Nextbot'lardan kaçınmaktır. "
                "Önce görüntüde oyuncu karakterlerini, hedef oyuncunun adı görünüyorsa ad etiketini, Nextbot'ları, "
                "duvarları ve açık kaçış yönlerini değerlendir. Hedef oyuncu veya Nextbot kesin seçilemiyorsa "
                "hareket komutu verme. Tehdit yakın görünüyorsa görünen açık alana doğru kısa kaçış hareketi seç; "
                "tehdit yoksa hedef oyuncuya doğru kısa yaklaşma hareketi seç. Kamera perspektifinden emin değilsen "
                "boş tuş listesi döndür. Görmediğin şeyi uydurma. Türkçe kısa açıklama yap. "
                "SADECE şu JSON biçiminde yanıt ver: "
                '{"say":"Türkçe kısa durum","target_visible":false,"threat_visible":false,"keys":[],"seconds":0.3}. '
                "keys yalnızca w,a,s,d,space olabilir; emin değilsen boş liste. "
                "Komut süresi 0.25 ile 0.45 saniye arasında olsun. Uzun süreli tuş basma önerme."
            )
            body = json.dumps({
                "model": self.vision_model.get().strip() or DEFAULT_VISION,
                "stream": False,
                "messages": [{"role": "user", "content": prompt, "images": [image]}]
            }).encode("utf-8")
            request = Request(OLLAMA + "/api/chat", data=body,
                             headers={"Content-Type": "application/json"})
            with urlopen(request, timeout=100) as response:
                result = json.loads(response.read().decode("utf-8"))
            raw = result.get("message", {}).get("content", "")
            match = re.search(r"\{.*\}", raw, re.S)
            data = json.loads(match.group(0)) if match else {"say": raw, "keys": [], "seconds": 0.3}
            speech = str(data.get("say", ""))[:350]
            if speech:
                self.root.after(0, lambda text=speech: self.add_message("OYA", text))
            if self.allow_keys.get():
                self.perform_keys(data.get("keys", []), data.get("seconds", 0.35))
        except Exception as exc:
            self.root.after(0, lambda: self.add_message("Sistem", "Ekran analizi yapılamadı: " + str(exc)))
            self.root.after(0, lambda: self.status.config(text="● Analiz hatası", fg="#e5b84b"))
            self.watch = False
            self.release_keys()
            return
        if self.watch:
            self.root.after(650, self.observe_once)

    def perform_keys(self, requested, seconds):
        allowed = {"w", "a", "s", "d", "space"}
        keys = {key for key in requested if key in allowed}
        if not keys:
            self.release_keys()
            return
        try:
            win = self.selected_game_window()
            win.activate()
            time.sleep(0.15)
        except Exception as exc:
            self.root.after(0, lambda: self.add_message('Sistem', 'Oyun penceresi etkinleştirilemedi: ' + str(exc)))
            return
        for key in keys:
            pyautogui.keyDown(key)
        self.keys_down = keys
        time.sleep(max(0.25, min(0.55, float(seconds))))
        self.release_keys()

    def send(self):
        message = self.entry.get("1.0", "end").strip()
        if not message or self.chat_busy:
            return
        self.entry.delete("1.0", "end")
        self.add_message("Sen", message)
        self.history.append({"role": "user", "content": message})
        self.chat_busy = True
        threading.Thread(target=self._chat_worker, daemon=True).start()

    def _chat_worker(self):
        try:
            messages = [{"role": "system", "content":
                "Sen OYA'sın. Kullanıcıyla Evade oynayan Türkçe oyun arkadaşı gibi doğal ve kısa konuş. "
                "Ekranı analiz etmediğin sırada oyunu gördüğünü iddia etme."}] + self.history[-16:]
            body = json.dumps({"model": self.chat_model.get().strip() or DEFAULT_CHAT,
                               "messages": messages, "stream": False}).encode("utf-8")
            request = Request(OLLAMA + "/api/chat", data=body,
                              headers={"Content-Type": "application/json"})
            with urlopen(request, timeout=120) as response:
                result = json.loads(response.read().decode("utf-8"))
            answer = result.get("message", {}).get("content", "Yanıt alınamadı.")
            self.history.append({"role": "assistant", "content": answer})
            self.save()
            self.root.after(0, lambda: self.add_message("OYA", answer))
        except Exception as exc:
            self.root.after(0, lambda: self.add_message("Sistem", "Sohbet hatası: " + str(exc)))
        finally:
            self.chat_busy = False

    def close(self):
        self.watch = False
        self.release_keys()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    OYAApp(root)
    root.mainloop()
