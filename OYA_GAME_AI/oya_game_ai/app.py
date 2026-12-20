import tkinter as tk
from tkinter import messagebox
import psutil
from .detector import find_game_windows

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
        self.root.geometry("900x620")
        self.root.minsize(760, 540)
        self.root.configure(bg=BG)
        self.active = False
        self._build()
        self.root.after(800, self.refresh)

    def _build(self):
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=26, pady=(22, 16))
        tk.Label(header, text="◉", fg=RED, bg=BG, font=("Segoe UI", 29, "bold")).pack(side="left", padx=(0, 12))
        names = tk.Frame(header, bg=BG)
        names.pack(side="left")
        tk.Label(names, text="OYA GAME AI", fg=TEXT, bg=BG, font=("Segoe UI", 23, "bold")).pack(anchor="w")
        tk.Label(names, text="SMART GAME PERCEPTION", fg=MUTED, bg=BG, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(header, text="VERSION 0.3.0", fg=MUTED, bg=BG, font=("Segoe UI", 8)).pack(side="right", anchor="s")

        panel = tk.Frame(self.root, bg=PANEL, highlightbackground="#303943", highlightthickness=1)
        panel.pack(fill="both", expand=True, padx=26, pady=5)
        bar = tk.Frame(panel, bg=PANEL)
        bar.pack(fill="x", padx=20, pady=18)
        self.dot = tk.Label(bar, text="●", fg=GREY, bg=PANEL, font=("Segoe UI", 20))
        self.dot.pack(side="left")
        self.status = tk.Label(bar, text="KAPALI", fg=MUTED, bg=PANEL, font=("Segoe UI", 10, "bold"))
        self.status.pack(side="left", padx=8)
        self.toggle_btn = tk.Button(bar, text="İZLEMEYİ BAŞLAT", command=self.toggle,
            bg=RED, fg="white", activebackground="#d9232b", activeforeground="white",
            relief="flat", bd=0, padx=20, pady=11, font=("Segoe UI", 10, "bold"), cursor="hand2")
        self.toggle_btn.pack(side="right")

        content = tk.Frame(panel, bg=PANEL)
        content.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        left = tk.Frame(content, bg="#101419", highlightbackground="#303943", highlightthickness=1)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        right = tk.Frame(content, bg="#101419", width=220, highlightbackground="#303943", highlightthickness=1)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        tk.Label(left, text="ALGILANAN OYUN PENCERELERİ", fg=TEXT, bg="#101419",
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=16, pady=(16, 10))
        self.games = tk.Listbox(left, bg="#090c10", fg=TEXT, selectbackground="#5b2028",
            relief="flat", bd=0, font=("Segoe UI", 10), highlightthickness=0)
        self.games.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        self.message = tk.Label(left, text="İzleme kapalı. Başlatınca açık pencereler taranır.",
            fg=MUTED, bg="#101419", justify="left", anchor="w", wraplength=520,
            font=("Segoe UI", 9))
        self.message.pack(fill="x", padx=16, pady=(0, 14))

        tk.Label(right, text="SİSTEM KAYNAKLARI", fg=TEXT, bg="#101419",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=15, pady=(17, 15))
        self.cpu = self.metric(right, "CPU")
        self.ram = self.metric(right, "RAM")
        tk.Label(right, text="OYUN MOTORU", fg=TEXT, bg="#101419",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=15, pady=(25, 8))
        tk.Label(right, text="Algılama altyapısı hazır.\nOynama adaptörleri oyun\nbazında eklenecek.",
                 fg=MUTED, bg="#101419", justify="left", font=("Segoe UI", 9)).pack(anchor="w", padx=15)
        tk.Label(self.root, text="OYA GAME AI  •  BAĞIMSIZ WINDOWS UYGULAMASI",
            fg=MUTED, bg=BG, font=("Segoe UI", 8)).pack(pady=(7, 14))

    def metric(self, parent, label):
        frame = tk.Frame(parent, bg="#101419")
        frame.pack(fill="x", padx=15, pady=4)
        tk.Label(frame, text=label, fg=MUTED, bg="#101419",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        value = tk.Label(frame, text="—", fg=TEXT, bg="#101419",
                         font=("Segoe UI", 16, "bold"))
        value.pack(anchor="w")
        return value

    def toggle(self):
        self.active = not self.active
        if self.active:
            self.dot.config(fg=GREEN)
            self.status.config(text="İZLEME AKTİF", fg=GREEN)
            self.toggle_btn.config(text="İZLEMEYİ DURDUR")
        else:
            self.dot.config(fg=GREY)
            self.status.config(text="KAPALI", fg=MUTED)
            self.toggle_btn.config(text="İZLEMEYİ BAŞLAT")
            self.games.delete(0, tk.END)
            self.message.config(text="İzleme durduruldu.")

    def refresh(self):
        try:
            self.cpu.config(text=f"{psutil.cpu_percent(interval=None):.0f}%")
            mem = psutil.virtual_memory()
            self.ram.config(text=f"{mem.percent:.0f}%  ({mem.used // 1073741824}/{mem.total // 1073741824} GB)")
            if self.active:
                items = find_game_windows()
                self.games.delete(0, tk.END)
                for item in items:
                    self.games.insert(tk.END, f'{item["title"]}  [{item["process"]}]')
                if not items:
                    self.games.insert(tk.END, "Oyun benzeri pencere bulunamadı.")
                self.message.config(text=f"{len(items)} olası oyun penceresi bulundu. Bu sürüm algılama/izleme yapar.")
        except Exception as exc:
            self.dot.config(fg=ORANGE)
            self.status.config(text="SORUN", fg=ORANGE)
            self.message.config(text=f"Algılama hatası: {exc}")
        self.root.after(1800, self.refresh)

def main():
    root = tk.Tk()
    OYAGameAI(root)
    root.mainloop()
