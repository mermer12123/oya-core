"""Turkish desktop interface for OYA BRAIN 1.3."""
import tkinter as tk
from tkinter import messagebox
import psutil
from oya_game_ai.detector import find_game_windows
from .controller import Player

BG="#0b0d10"; PANEL="#171b21"; RED="#ff3038"; TEXT="#f4f5f7"; MUTED="#9ba4af"; GREEN="#32cf78"

class App:
    def __init__(self,root):
        self.root=root; root.title("OYA BRAIN — BloxStrike"); root.geometry("900x680"); root.minsize(760,580); root.configure(bg=BG)
        self.games=[]; self.player=Player(self._status,self._observe,self._learn,self._genre); self.learning_mode=False; self._ui(); self._refresh(); self._hotkey()
    def _ui(self):
        head=tk.Frame(self.root,bg=BG); head.pack(fill="x",padx=24,pady=18)
        tk.Label(head,text="◉",fg=RED,bg=BG,font=("Segoe UI",30,"bold")).pack(side="left",padx=(0,12))
        tk.Label(head,text="OYA BRAIN • BLOXSTRIKE",fg=TEXT,bg=BG,font=("Segoe UI",23,"bold")).pack(side="left")
        tk.Label(head,text="BLOXSTRIKE NPC  •  MERAK / HAFIZA / KİŞİLİK",fg=MUTED,bg=BG,font=("Segoe UI",8,"bold")).pack(side="right",anchor="s")
        panel=tk.Frame(self.root,bg=PANEL,highlightbackground="#303943",highlightthickness=1); panel.pack(fill="both",expand=True,padx=22,pady=5)
        bar=tk.Frame(panel,bg=PANEL); bar.pack(fill="x",padx=16,pady=14)
        self.status_label=tk.Label(bar,text="● HAZIR",fg=GREEN,bg=PANEL,font=("Segoe UI",10,"bold")); self.status_label.pack(side="left")
        tk.Button(bar,text="OYUNLARI TARA",command=self.scan,bg="#303943",fg=TEXT,relief="flat",padx=12,pady=8).pack(side="right",padx=4)
        self.learn_btn=tk.Button(bar,text="ÖĞREN",command=self.toggle_learning,bg=RED,fg="white",relief="flat",padx=14,pady=8,font=("Segoe UI",9,"bold")); self.learn_btn.pack(side="right",padx=4)
        self.play_btn=tk.Button(bar,text="OYA İLE OYNA",command=self.play,bg="#8d2730",fg="white",relief="flat",padx=14,pady=8,font=("Segoe UI",9,"bold")); self.play_btn.pack(side="right",padx=4)
        self.stop_btn=tk.Button(bar,text="DURDUR (F8)",command=self.stop,bg="#303943",fg=TEXT,relief="flat",padx=12,pady=8,state="disabled"); self.stop_btn.pack(side="right",padx=4)
        body=tk.Frame(panel,bg=PANEL); body.pack(fill="both",expand=True,padx=16,pady=(0,16))
        left=tk.Frame(body,bg="#101419"); left.pack(side="left",fill="both",expand=True,padx=(0,8))
        right=tk.Frame(body,bg="#101419",width=230); right.pack(side="right",fill="y"); right.pack_propagate(False)
        tk.Label(left,text="BULUNAN OYUN PENCERELERİ",fg=TEXT,bg="#101419",font=("Segoe UI",10,"bold")).pack(anchor="w",padx=12,pady=10)
        self.list=tk.Listbox(left,bg="#090c10",fg=TEXT,selectbackground="#5b2028",relief="flat",font=("Segoe UI",10),height=4); self.list.pack(fill="x",padx=12)
        tk.Label(left,text="OYA'NIN OYUN TÜRÜ TAHMİNİ",fg=TEXT,bg="#101419",font=("Segoe UI",10,"bold")).pack(anchor="w",padx=12,pady=(12,4))
        self.genre_label=tk.Label(left,text="Henüz analiz yapılmadı.",fg=GREEN,bg="#090c10",justify="left",anchor="w",wraplength=560,font=("Segoe UI",10)); self.genre_label.pack(fill="x",padx=12,pady=(0,8))
        tk.Label(left,text="OYA'NIN GÖZLEMİ",fg=TEXT,bg="#101419",font=("Segoe UI",10,"bold")).pack(anchor="w",padx=12,pady=(8,6))
        self.log=tk.Text(left,bg="#090c10",fg=TEXT,insertbackground=TEXT,relief="flat",wrap="word",font=("Segoe UI",9),height=12); self.log.pack(fill="both",expand=True,padx=12,pady=(0,12))
        self.log.insert("1.0","BloxStrike için OYA BRAIN hazır. Roblox'ta BloxStrike'ı aç, oyun penceresini seç ve başlat.\n\nBu sürüm yalnızca BloxStrike için tasarlandı. Haritayı keşfetmeye çalışır, gördüğü görsel durumları hatırlar, farklı normal hareketleri dener ve tekrarları azaltır. Merak, ruh hali ve kişilik eğilimleri simüle edilir; gerçek bilinç değildir. Skor veya galibiyeti henüz okuyamaz."); self.log.config(state="disabled")
        tk.Label(right,text="ÖĞRENME DURUMU",fg=TEXT,bg="#101419",font=("Segoe UI",10,"bold")).pack(anchor="w",padx=12,pady=(14,8))
        self.learn_label=tk.Label(right,text="Henüz oturum yok.",fg=GREEN,bg="#101419",justify="left",wraplength=200,font=("Segoe UI",9)); self.learn_label.pack(anchor="w",padx=12)
        tk.Label(right,text="SİSTEM",fg=TEXT,bg="#101419",font=("Segoe UI",10,"bold")).pack(anchor="w",padx=12,pady=(20,8))
        self.sys=tk.Label(right,text="CPU: —\nRAM: —",fg=MUTED,bg="#101419",justify="left",font=("Segoe UI",9)); self.sys.pack(anchor="w",padx=12)
        tk.Label(right,text="BloxStrike keşif karakteri: merak, hafıza, davranış çeşitliliği ve deneyimle öğrenme. Duygu durumları simülasyondur. F8 acil durdurma.",fg=MUTED,bg="#101419",justify="left",wraplength=200,font=("Segoe UI",8)).pack(anchor="w",padx=12,pady=(20,8))
    def _set_log(self,value):
        self.log.config(state="normal"); self.log.delete("1.0",tk.END); self.log.insert("1.0",value); self.log.config(state="disabled")
    def _status(self,value):
        self.root.after(0,lambda:self.status_label.config(text="● "+value[:100],fg=GREEN if "aktif" in value.lower() or "hazır" in value.lower() else MUTED))
    def _observe(self,value): self.root.after(0,lambda:self._set_log(value))
    def _learn(self,value): self.root.after(0,lambda:self.learn_label.config(text=value))
    def _genre(self,value): self.root.after(0,lambda:self.genre_label.config(text=value))
    def scan(self):
        try:
            self.games=find_game_windows(); self.list.delete(0,tk.END)
            for g in self.games: self.list.insert(tk.END,f"{g['game']} — {g['title']}")
            if not self.games: self.list.insert(tk.END,"Oyun bulunamadı. Roblox'u açıp tekrar tara.")
        except Exception as exc: messagebox.showerror("Tarama hatası",str(exc))
    def _selected_game(self):
        if not self.games: self.scan()
        if not self.games: return None
        selected=self.list.curselection()
        return self.games[selected[0] if selected else 0]
    def toggle_learning(self):
        if self.learning_mode:
            self.stop(); return
        if self.player.running: return
        game=self._selected_game()
        if not game: return
        try:
            self.player.start_learning(game); self.learning_mode=True
            self.learn_btn.config(text="KAYDET",state="normal")
            self.play_btn.config(state="disabled"); self.stop_btn.config(state="normal")
        except Exception as exc: messagebox.showerror("Öğrenme başlatılamadı",str(exc))
    def play(self):
        if self.player.running: return
        game=self._selected_game()
        if not game: return
        try:
            self.player.start_play(game); self.learn_btn.config(state="disabled")
            self.play_btn.config(state="disabled"); self.stop_btn.config(state="normal")
        except Exception as exc: messagebox.showerror("Başlatılamadı",str(exc))
    def stop(self):
        self.player.stop(); self.learning_mode=False
        self.learn_btn.config(text="ÖĞREN",state="normal")
        self.play_btn.config(state="normal"); self.stop_btn.config(state="disabled")
    def _hotkey(self):
        try:
            from pynput import keyboard
            listener=keyboard.Listener(on_press=lambda key:self.root.after(0,self.stop) if key==keyboard.Key.f8 else None)
            listener.daemon=True; listener.start()
        except Exception: pass
    def _refresh(self):
        try: self.sys.config(text=f"CPU: {psutil.cpu_percent()}%\nRAM: {psutil.virtual_memory().percent}%")
        except Exception: pass
        self.root.after(2500,self._refresh)



def main():
    root = tk.Tk()
    App(root)
    root.mainloop()
