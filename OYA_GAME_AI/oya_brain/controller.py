"""Normal keyboard control and screen observation for a selected visible game window."""
import base64,io,threading,time
from PIL import Image
import pydirectinput
from .vision import inspect_frame,visual_change
from .learning import Brain
from oya_game_ai.screen import capture_window_png

KEYS={"w":("w",),"a":("a",),"s":("s",),"d":("d",),"wa":("w","a"),"wd":("w","d"),
      "sa":("s","a"),"sd":("s","d"),"space":("space",),"wait":()}

class Player:
    def __init__(self,status=None,observation=None,learning=None):
        self.status=status or (lambda _s:None)
        self.observation=observation or (lambda _s:None)
        self.learning=learning or (lambda _s:None)
        self.stop_event=threading.Event(); self.thread=None; self.hwnd=0; self.brain=None
    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive() and not self.stop_event.is_set()
    def start(self,game):
        if self.running: return
        self.hwnd=int(game.get("hwnd",0))
        if not self.hwnd: raise RuntimeError("Oyun penceresi seçilemedi.")
        self.brain=Brain(game.get("game") or game.get("title") or "Roblox")
        self.stop_event.clear(); self.thread=threading.Thread(target=self._run,daemon=True); self.thread.start()
    def stop(self):
        self.stop_event.set(); self._release(); self.status("Durduruluyor…")
    @staticmethod
    def _release():
        for key in ("w","a","s","d","space"):
            try: pydirectinput.keyUp(key)
            except Exception: pass
    def _focus(self):
        import ctypes
        from ctypes import wintypes
        u=ctypes.windll.user32; u.GetForegroundWindow.restype=wintypes.HWND
        if u.GetForegroundWindow()==self.hwnd: return True
        u.ShowWindow(self.hwnd,9); u.SetForegroundWindow(self.hwnd); time.sleep(.35)
        return u.GetForegroundWindow()==self.hwnd
    def _frame(self):
        raw=base64.b64decode(capture_window_png(self.hwnd))
        with Image.open(io.BytesIO(raw)) as image: return inspect_frame(image.copy())
    def _act(self,action):
        keys=KEYS[action]
        if not keys: self.stop_event.wait(.18); return
        pressed=[]
        try:
            for key in keys: pydirectinput.keyDown(key); pressed.append(key)
            self.stop_event.wait(.35)
        finally:
            for key in reversed(pressed):
                try: pydirectinput.keyUp(key)
                except Exception: pass
    def _run(self):
        pydirectinput.PAUSE=.02; previous_action=None
        try:
            if not self._focus(): raise RuntimeError("Oyun penceresi odaklanamadı. Oyunu öne alıp tekrar başlat.")
            self.status("OYA BRAIN 1.0 çalışıyor — yerel görsel analiz ve öğrenme")
            while not self.stop_event.is_set():
                current=self._frame(); action=self.brain.choose(current["state"])
                self._act(action)
                if self.stop_event.is_set(): break
                after=self._frame(); change=visual_change(current,after)
                reward=self.brain.learn(after["state"],change,action==previous_action)
                self.brain.save(); previous_action=action
                self.observation(
                    f"GÖRSEL DURUM: {after['state']}\nHAREKET: {action.upper()}\n"
                    f"EKRAN DEĞİŞİMİ: %{change*100:.1f}\nÖĞRENME ÖDÜLÜ: {reward:+.3f}\n"
                    "Not: Şimdilik sahne değişimini ölçüyor; oyun hedefini/başarıyı semantik olarak tanımıyor.")
                self.learning(f"Adım: {self.brain.steps}  |  Güncelleme: {self.brain.updates}  |  "
                              f"Keşif: %{self.brain.epsilon*100:.0f}  |  Durum: {len(self.brain.q)}")
                self.status("OYA BRAIN aktif — F8 veya DURDUR ile durdur")
        except Exception as exc: self.status("DURDU: "+str(exc))
        finally:
            self._release()
            if self.brain: self.brain.save()
            if self.stop_event.is_set(): self.status("DURDURULDU — öğrenme kaydedildi")
