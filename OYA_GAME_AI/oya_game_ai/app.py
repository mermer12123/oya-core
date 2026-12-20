import tkinter as tk
from tkinter import messagebox, simpledialog
import threading
import psutil
from .detector import find_game_windows
from .screen import capture_desktop_png
from .learning import encode_screen
from PIL import Image
import base64, io
from .agent import GameAgent
from .roblox import detect_roblox_experience

BG = "#0b0d10"
PANEL = "#171b21"
RED = "#ff3038"
TEXT = "#f4f5f7"
MUTED = "#9ba4af"
GREEN = "#32cf78"
ORANGE = "#f0a33a"
GREY = "#747d87"


class OYAGameAI:
    def __init__(self, root):
        self.root = root
        self.root.title("OYA GAME AI")
        self.root.geometry("980x700")
        self.root.minsize(820, 620)
        self.root.configure(bg=BG)
        self.active = False
        self.games_found = []
        self.busy = False
        self.agent = GameAgent(on_status=lambda s: self.root.after(0, lambda: self.message.config(text=s)), on_observation=lambda s: self.root.after(0, lambda: self.set_analysis(s)), on_learning=lambda s: self.root.after(0, lambda: self.learning_status.config(text=s)))
        self.hotkey_listener = None
        self._build()
        self._start_hotkey()
        self.root.after(1500, self.refresh)

    def _build(self):
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=26, pady=(20, 14))
        tk.Label(header, text="◉", fg=RED, bg=BG, font=("Segoe UI", 29, "bold")).pack(side="left", padx=(0, 12))
        names = tk.Frame(header, bg=BG)
        names.pack(side="left")
        tk.Label(names, text="OYA GAME AI", fg=TEXT, bg=BG, font=("Segoe UI", 23, "bold")).pack(anchor="w")
        tk.Label(names, text="GÖRSEL OYUN ANALİZİ + Q-LEARNING", fg=MUTED, bg=BG, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(header, text="VERSION 0.12.0", fg=MUTED, bg=BG, font=("Segoe UI", 8)).pack(side="right", anchor="s")

        panel = tk.Frame(self.root, bg=PANEL, highlightbackground="#303943", highlightthickness=1)
        panel.pack(fill="both", expand=True, padx=24, pady=5)
        bar = tk.Frame(panel, bg=PANEL)
        bar.pack(fill="x", padx=18, pady=14)
        self.dot = tk.Label(bar, text="●", fg=GREY, bg=PANEL, font=("Segoe UI", 20))
        self.dot.pack(side="left")
        self.status = tk.Label(bar, text="KAPALI", fg=MUTED, bg=PANEL, font=("Segoe UI", 10, "bold"))
        self.status.pack(side="left", padx=8)
        self.toggle_btn = tk.Button(
            bar, text="OYUN ALGILAMAYI BAŞLAT", command=self.toggle,
            bg=RED, fg="white", activebackground="#d9232b", activeforeground="white",
            relief="flat", bd=0, padx=16, pady=10, font=("Segoe UI", 9, "bold"), cursor="hand2"
        )
        self.toggle_btn.pack(side="right")

        content = tk.Frame(panel, bg=PANEL)
        content.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        left = tk.Frame(content, bg="#101419", highlightbackground="#303943", highlightthickness=1)
        left.pack(side="left", fill="both", expand=True, padx=(0, 9))
        right = tk.Frame(content, bg="#101419", width=240, highlightbackground="#303943", highlightthickness=1)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        tk.Label(left, text="ALGILANAN OYUNLAR", fg=TEXT, bg="#101419", font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=14, pady=(14, 8))
        self.games = tk.Listbox(left, bg="#090c10", fg=TEXT, selectbackground="#5b2028",
            relief="flat", bd=0, font=("Segoe UI", 10), highlightthickness=0, height=5)
        self.games.pack(fill="x", padx=14, pady=(0, 8))
        actions = tk.Frame(left, bg="#101419")
        actions.pack(fill="x", padx=14, pady=(0, 8))
        self.analyze_btn = tk.Button(actions, text="EKRAN DURUMUNU ÖLÇ", command=self.analyze_clicked,
            bg=RED, fg="white", relief="flat", padx=10, pady=8, font=("Segoe UI", 8, "bold"))
        self.analyze_btn.pack(side="left", padx=8)
        self.play_btn = tk.Button(actions, text="OYUNU OYNAT", command=self.play_clicked, bg="#a51f29", fg="white", relief="flat", padx=10, pady=8, font=("Segoe UI", 8, "bold"))
        self.play_btn.pack(side="left", padx=4)
        self.stop_btn = tk.Button(actions, text="DURDUR (F8)", command=self.stop_clicked, bg="#303943", fg=TEXT, relief="flat", padx=10, pady=8, font=("Segoe UI", 8, "bold"), state="disabled")
        self.stop_btn.pack(side="left", padx=4)
        tk.Label(left, text="GÖZLEM VE PLAN", fg=TEXT, bg="#101419", font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(8, 5))
        self.analysis = tk.Text(left, height=8, wrap="word", bg="#090c10", fg=TEXT, insertbackground=TEXT,
            relief="flat", bd=0, font=("Segoe UI", 9), padx=10, pady=9)
        self.analysis.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        self.analysis.insert("1.0", "OYA BRAIN: Roblox ekranını görsel yapay zekâ ile analiz eder; oyun türünü, görünen amacı ve sahneyi tahmin eder. Ardından normal WASD / çapraz hareket / zıplama girdileriyle önerilen hareketi dener ve Q-learning ile oyun profiline göre öğrenir. İlk kullanımda Moondream görsel modeli indirilebilir.")
        self.analysis.config(state="disabled")
        self.message = tk.Label(left, text="İzleme kapalı.", fg=MUTED, bg="#101419", justify="left", anchor="w", font=("Segoe UI", 8))
        self.message.pack(fill="x", padx=14, pady=(0, 12))

        tk.Label(right, text="SİSTEM KAYNAKLARI", fg=TEXT, bg="#101419", font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(15, 12))
        self.cpu = self.metric(right, "CPU")
        self.ram = self.metric(right, "RAM")
        tk.Label(right, text="OYA BRAIN", fg=TEXT, bg="#101419", font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(18, 7))
        self.learning_status = tk.Label(right, text="Öğrenme verisi oyun başlayınca oluşacak.", fg=GREEN, bg="#101419", justify="left", wraplength=205, font=("Segoe UI", 8))
        self.learning_status.pack(anchor="w", padx=14, pady=2)
        tk.Label(right, text="ÖĞRENME YÖNTEMİ", fg=TEXT, bg="#101419", font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(18, 7))
        tk.Label(right, text="Görsel AI: oyun türü / hedef / sahne analizi. Q-learning: hareket denemeleri ve ekran değişimi ödülü. F8 acil durdurma.",
            fg=MUTED, bg="#101419", justify="left", wraplength=205, font=("Segoe UI", 8)).pack(anchor="w", padx=14)
        tk.Label(self.root, text="OYA GAME AI  •  BAĞIMSIZ WINDOWS UYGULAMASI",
            fg=MUTED, bg=BG, font=("Segoe UI", 8)).pack(pady=(6, 12))

    def metric(self, parent, label):
        frame = tk.Frame(parent, bg="#101419")
        frame.pack(fill="x", padx=14, pady=4)
        tk.Label(frame, text=label, fg=MUTED, bg="#101419", font=("Segoe UI", 8, "bold")).pack(anchor="w")
        value = tk.Label(frame, text="—", fg=TEXT, bg="#101419", font=("Segoe UI", 15, "bold"))
        value.pack(anchor="w")
        return value

    def set_analysis(self, value):
        self.analysis.config(state="normal")
        self.analysis.delete("1.0", tk.END)
        self.analysis.insert("1.0", value)
        self.analysis.config(state="disabled")

    def analyze_clicked(self):
        if self.busy:
            return
        self.busy = True
        self.analyze_btn.config(state="disabled")
        self.set_analysis("Ekran görüntüsü yerel algoritmayla ölçülüyor…")
        self.root.iconify()
        def worker():
            try:
                encoded = capture_desktop_png()
                with Image.open(io.BytesIO(base64.b64decode(encoded))) as image:
                    signature = encode_screen(image)
                result = ("OYA VISION — GÖRSEL DURUM İMZASI\\n"
                          f"Durum: {signature}\\n"
                          "Bu imza ekranın benzer durumlarını ayırt etmek için kullanılır; "
                          "tek başına oyunun hedefini/metnini anlamaz.")
                color = GREEN
            except Exception as exc:
                result = str(exc)
                color = ORANGE
            def finish():
                self.root.deiconify()
                self.busy = False
                self.analyze_btn.config(state="normal")
                self.set_analysis(result)
                self.message.config(text="Ekran ölçümü tamamlandı." if color == GREEN else "Ölçüm sorunu: " + result)
            self.root.after(0, finish)
        threading.Thread(target=worker, daemon=True).start()

    def feedback_clicked(self, outcome):
        if self.agent.give_feedback(outcome):
            self.message.config(text="Geri bildirim kaydedildi; OYA BRAIN bu sonucu öğreniyor.")
        else:
            self.message.config(text="Önce OYA BRAIN'i başlat.")

    def _start_hotkey(self):
        try:
            from pynput import keyboard
            self.hotkey_listener = keyboard.Listener(on_press=lambda key: self.root.after(0, self.stop_clicked) if key == keyboard.Key.f8 else None)
            self.hotkey_listener.daemon = True
            self.hotkey_listener.start()
        except Exception:
            self.message.config(text="F8 kısayolu başlatılamadı; DURDUR düğmesini kullan.")

    def play_clicked(self):
        if self.agent.running:
            return
        if not self.games_found:
            self.games_found = find_game_windows()
        if not self.games_found:
            messagebox.showinfo("Oyun bulunamadı", "Önce OYUN ALGILAMAYI BAŞLAT düğmesine bas ve oyunu algılat.")
            return
        game = dict(self.games_found[0])
        if game.get("game") == "Roblox":
            experience = detect_roblox_experience()
            if experience:
                game["game"] = experience["profile"]
                game["place_id"] = experience["place_id"]
                game["experience_name"] = experience["name"]
                shown_name = experience["name"] or "Başlık günlük dosyasında bulunamadı"
                self.message.config(
                    text=f"Roblox deneyimi algılandı: {shown_name}  |  Place ID: {experience['place_id']}"
                )
            else:
                profile = simpledialog.askstring(
                    "Roblox oyunu otomatik bulunamadı",
                    "Son Roblox günlüğünde deneyim kimliği bulunamadı. "
                    "Roblox'ta oyunun tamamen açıldığını kontrol et veya profil adını yaz:",
                    parent=self.root,
                )
                if not profile or not profile.strip():
                    return
                game["game"] = profile.strip()[:80]
        try:
            self.agent.start(game)
            self.play_btn.config(state="disabled")
            self.stop_btn.config(state="normal")
            self.dot.config(fg=GREEN)
            self.status.config(text="OYA BRAIN AKTİF", fg=GREEN)
        except Exception as exc:
            messagebox.showerror("Başlatılamadı", str(exc))

    def stop_clicked(self):
        self.agent.stop()
        self.play_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.dot.config(fg=GREY)
        self.status.config(text="DURDURULDU", fg=MUTED)

    def toggle(self):
        self.active = not self.active
        if self.active:
            self.dot.config(fg=GREEN)
            self.status.config(text="OYUN ALGILAMA AKTİF", fg=GREEN)
            self.toggle_btn.config(text="ALGILAMAYI DURDUR")
        else:
            self.dot.config(fg=GREY)
            self.status.config(text="KAPALI", fg=MUTED)
            self.toggle_btn.config(text="OYUN ALGILAMAYI BAŞLAT")
            self.games.delete(0, tk.END)
            self.games_found = []
            self.message.config(text="İzleme durduruldu.")

    def refresh(self):
        try:
            self.cpu.config(text=f"{psutil.cpu_percent(interval=None):.0f}%")
            mem = psutil.virtual_memory()
            self.ram.config(text=f"{mem.percent:.0f}% ({mem.used // 1073741824}/{mem.total // 1073741824} GB)")
            if self.active and not self.busy:
                self.games_found = find_game_windows()
                self.games.delete(0, tk.END)
                for item in self.games_found:
                    self.games.insert(tk.END, f'{item["game"]}  [{item["process"]}]')
                if not self.games_found:
                    self.games.insert(tk.END, "Desteklenen oyun penceresi bulunamadı.")
                self.message.config(text=f"{len(self.games_found)} oyun penceresi algılandı. Görsel analiz için düğmeye bas.")
        except Exception as exc:
            self.dot.config(fg=ORANGE)
            self.status.config(text="SORUN", fg=ORANGE)
            self.message.config(text=f"Algılama hatası: {exc}")
        self.root.after(5000, self.refresh)


def main():
    root = tk.Tk()
    app = OYAGameAI(root)
    root.protocol("WM_DELETE_WINDOW", lambda: (app.stop_clicked(), root.destroy()))
    root.mainloop()
