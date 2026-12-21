import tkinter as tk
from tkinter import ttk, messagebox
import threading, time, json, os
from datetime import datetime
import cv2
import numpy as np
import mss
from PIL import Image, ImageTk
try:
    from rapidocr_onnxruntime import RapidOCR
except Exception:
    RapidOCR = None

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.getenv("LOCALAPPDATA", APP_DIR), "OYA BRAIN", "experience")
os.makedirs(DATA_DIR, exist_ok=True)

class OYABrain:
    def __init__(self, root):
        self.root=root
        root.title("OYA BRAIN 1.7 — Situation Understanding")
        root.geometry("1000x700")
        root.minsize(820,580)
        root.configure(bg="#111318")
        self.running=False; self.thread=None; self.prev_gray=None
        self.frames=0; self.started=None; self.events=[]; self.last_photo=None; self.ocr_observations=[]; self.last_ocr_text=""; self.last_state="Henüz sınıflandırılmadı"; self.state_counts={}; self.state_transitions=[]
        style=ttk.Style(); style.theme_use("clam")
        style.configure("TFrame", background="#111318")
        style.configure("TLabel", background="#111318", foreground="#e8e8e8")
        style.configure("TButton", padding=8)
        style.configure("Header.TLabel", font=("Segoe UI",18,"bold"), foreground="#ff343d")
        style.configure("Status.TLabel", foreground="#aeb4c0")
        top=ttk.Frame(root,padding=16); top.pack(fill="x")
        ttk.Label(top,text="OYA BRAIN 1.7",style="Header.TLabel").pack(anchor="w")
        ttk.Label(top,text="Ekranı gözlemler • yazıları tanır • oyun durumunu sınıflandırır",style="Status.TLabel").pack(anchor="w",pady=(3,0))
        body=ttk.Frame(root,padding=(16,4,16,12)); body.pack(fill="both",expand=True)
        left=ttk.Frame(body); left.pack(side="left",fill="both",expand=True)
        right=ttk.Frame(body,width=270); right.pack(side="right",fill="y",padx=(14,0))
        self.preview=tk.Label(left,text="Ekran görüntüsü burada görünecek",bg="#20242d",fg="#aeb4c0",font=("Segoe UI",12))
        self.preview.pack(fill="both",expand=True)
        controls=ttk.Frame(left); controls.pack(fill="x",pady=(10,0))
        self.start_btn=ttk.Button(controls,text="Gözlemlemeyi başlat",command=self.start); self.start_btn.pack(side="left")
        self.stop_btn=ttk.Button(controls,text="Durdur",command=self.stop,state="disabled"); self.stop_btn.pack(side="left",padx=8)
        ttk.Button(controls,text="Deneyim klasörünü aç",command=self.open_folder).pack(side="right")
        ttk.Label(right,text="CANLI DURUM",style="Header.TLabel").pack(anchor="w",pady=(0,10))
        self.status=tk.StringVar(value="Bekliyor"); ttk.Label(right,textvariable=self.status,style="Status.TLabel").pack(anchor="w")
        self.detect_var=tk.StringVar(value="OCR hazırlanıyor")
        self.state_var=tk.StringVar(value="Durum: bekleniyor")
        ttk.Label(right,text="GÖRSEL ALGILAMA",style="Header.TLabel").pack(anchor="w",pady=(14,4))
        ttk.Label(right,textvariable=self.detect_var,style="Status.TLabel",wraplength=250).pack(anchor="w")
        ttk.Label(right,text="DURUM ANLAMA",style="Header.TLabel").pack(anchor="w",pady=(14,4))
        ttk.Label(right,textvariable=self.state_var,style="Status.TLabel",wraplength=250).pack(anchor="w")
        self.frame_var=tk.StringVar(value="0"); self.change_var=tk.StringVar(value="—"); self.session_var=tk.StringVar(value="—")
        for title,var in [("İşlenen kare",self.frame_var),("Ekran değişimi",self.change_var),("Oturum süresi",self.session_var)]:
            ttk.Label(right,text=title).pack(anchor="w",pady=(16,2)); ttk.Label(right,textvariable=var,font=("Segoe UI",15,"bold")).pack(anchor="w")
        ttk.Separator(right).pack(fill="x",pady=18)
        ttk.Label(right,text="DENEYİM KAYDI",style="Header.TLabel").pack(anchor="w")
        self.log=tk.Text(right,width=32,height=15,bg="#20242d",fg="#d9dee8",insertbackground="white",relief="flat",wrap="word",font=("Consolas",9))
        self.log.pack(fill="both",expand=True,pady=(8,0))
        self.write_log("OYA BRAIN hazır."); self.write_log("Bu sürüm ekranı gözlemler; oyun girdisi göndermez.")
        self.write_log("Kayıtlar yerel deneyim klasöründe tutulur.")
        root.protocol("WM_DELETE_WINDOW",self.close); self.root.after(500,self.tick_ui)
    def write_log(self,msg):
        self.log.insert("end",f"[{datetime.now():%H:%M:%S}] {msg}\n"); self.log.see("end")
    def start(self):
        if self.running:return
        self.running=True; self.prev_gray=None; self.frames=0; self.events=[]; self.ocr_observations=[]; self.last_ocr_text=""; self.state_counts={}; self.state_transitions=[]; self.started=time.time()
        self.status.set("Ekran gözlemleniyor"); self.start_btn.configure(state="disabled"); self.stop_btn.configure(state="normal")
        self.write_log("Gözlem oturumu başladı."); self.thread=threading.Thread(target=self.capture_loop,daemon=True); self.thread.start()
    def stop(self):
        if not self.running:return
        self.running=False; self.start_btn.configure(state="normal"); self.stop_btn.configure(state="disabled")
        self.status.set("Durduruldu"); self.save_session(); self.write_log("Oturum kaydedildi.")
    def capture_loop(self):
        try:
            with mss.mss() as sct:
                monitor=sct.monitors[1]
                ocr_engine = RapidOCR() if RapidOCR else None
                self.root.after(0, self.set_ocr_status, "Yazı tanıma hazır" if ocr_engine else "OCR yüklenemedi")
                while self.running:
                    shot=np.array(sct.grab(monitor)); frame=cv2.cvtColor(shot,cv2.COLOR_BGRA2BGR)
                    gray=cv2.resize(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),(320,180))
                    change=float(np.mean(cv2.absdiff(gray,self.prev_gray))) if self.prev_gray is not None else 0.0
                    self.prev_gray=gray; self.frames+=1
                    if self.frames%5==0:self.events.append({"time":datetime.now().isoformat(timespec="seconds"),"frame":self.frames,"visual_change":round(change,3)})
                    if ocr_engine and self.frames % 10 == 0:
                        try:
                            ocr_result, _ = ocr_engine(frame)
                            texts = [str(item[1]).strip() for item in (ocr_result or []) if len(item) > 1 and str(item[1]).strip()]
                            detected = " | ".join(texts[:12])
                            if detected and detected != self.last_ocr_text:
                                self.last_ocr_text = detected
                                state, evidence = self.classify_screen(texts)
                                record = {"time": datetime.now().isoformat(timespec="seconds"), "frame": self.frames, "screen_state": state, "evidence": evidence, "recognized_text": texts[:20]}
                                self.ocr_observations.append(record)
                                self.root.after(0, self.update_ocr, detected, state, evidence)
                        except Exception as ocr_error:
                            self.root.after(0, self.set_ocr_status, "OCR hatası: " + str(ocr_error)[:90])
                    rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB); image=Image.fromarray(rgb); image.thumbnail((760,520))
                    photo=ImageTk.PhotoImage(image); self.root.after(0,self.update_preview,photo,self.frames,change); time.sleep(.20)
        except Exception as e:self.root.after(0,self.capture_error,str(e))
    def set_ocr_status(self, value):
        self.detect_var.set(value)
    def classify_screen(self, texts):
        joined = " ".join(texts).casefold()
        groups = [
            ("Yükleniyor / geçiş", ["yükleniyor", "loading", "joining", "connecting", "teleporting", "please wait"]),
            ("Ana menü / lobi", ["ana sayfa", "oyuna dön", "oyna", "play", "katıl", "join", "lobby", "sunucu seç", "server", "menü", "menu"]),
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
            self.write_log("Ekran durumu: " + state + ((" (" + ", ".join(evidence[:4]) + ")") if evidence else ""))
        self.write_log("Ekran yazısı algılandı: " + value[:140])
    def update_preview(self,photo,count,change):
        if not self.running:return
        self.last_photo=photo; self.preview.configure(image=photo,text="")
        self.frame_var.set(str(count)); self.change_var.set(f"{change:.2f} / 255")
        if self.started:
            elapsed=int(time.time()-self.started); self.session_var.set(f"{elapsed//60:02d}:{elapsed%60:02d}")
    def capture_error(self,err):
        self.write_log("Ekran yakalama hatası: "+err); self.status.set("Hata"); self.running=False
        self.start_btn.configure(state="normal"); self.stop_btn.configure(state="disabled")
        messagebox.showerror("OYA BRAIN","Ekran yakalama başlatılamadı:\n"+err)
    def save_session(self):
        if self.started is not None:
            payload={"app":"OYA BRAIN 1.7","mode":"visual_perception_screen_classification","started_at":datetime.fromtimestamp(self.started).isoformat(timespec="seconds"),"duration_seconds":round(time.time()-self.started,1),"processed_frames":self.frames,"events":self.events,"ocr_observations":self.ocr_observations,"latest_screen_state":self.last_state,"note":"OCR metinleri anahtar kelime kurallarıyla yaklaşık sınıflandırılır; model eğitimi veya oyun kontrolü değildir."}
            name="session_"+datetime.now().strftime("%Y%m%d_%H%M%S")+".json"
            with open(os.path.join(DATA_DIR,name),"w",encoding="utf-8") as f:json.dump(payload,f,ensure_ascii=False,indent=2)
    def open_folder(self):os.startfile(DATA_DIR)
    def tick_ui(self):
        if self.running and self.started:
            elapsed=int(time.time()-self.started); self.session_var.set(f"{elapsed//60:02d}:{elapsed%60:02d}")
        self.root.after(500,self.tick_ui)
    def close(self):
        if self.running:self.stop()
        self.root.destroy()

if __name__=="__main__":
    root=tk.Tk(); app=OYABrain(root); root.mainloop()
