"""Normal keyboard and mouse control plus screen observation for a selected visible game window."""
import base64,io,threading,time
from PIL import Image
import pydirectinput
from .vision import inspect_frame,visual_change
from .learning import Brain
from .game_type import classify_game, GENRES, STRATEGIES
from oya_game_ai.screen import capture_window_png

KEYS={"w":("w",),"a":("a",),"s":("s",),"d":("d",),"wa":("w","a"),"wd":("w","d"),
      "sa":("s","a"),"sd":("s","d"),"space":("space",),"look_left":(),"look_right":(),"look_up":(),"look_down":(),"fire":(),"wait":()}
OPPOSITES={"a":{"d","wd","sd"},"d":{"a","wa","sa"},
           "wa":{"d","wd"},"wd":{"a","wa"},"sa":{"d","sd"},"sd":{"a","sa"},
           "look_left":{"look_right"},"look_right":{"look_left"},"look_up":{"look_down"},"look_down":{"look_up"}}

class Player:
    def __init__(self,status=None,observation=None,learning=None,genre_callback=None):
        self.status=status or (lambda _s:None)
        self.observation=observation or (lambda _s:None)
        self.learning=learning or (lambda _s:None)
        self.genre_callback=genre_callback or (lambda _s:None)
        self.stop_event=threading.Event(); self.thread=None; self.hwnd=0; self.brain=None
        self.genre="unknown"; self.confidence=0.0; self.genre_reason=""
        self.last_fire=0.0
    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive() and not self.stop_event.is_set()
    def start(self,game):
        if self.running: return
        self.hwnd=int(game.get("hwnd",0))
        if not self.hwnd: raise RuntimeError("Oyun penceresi seçilemedi.")
        self.brain=Brain("BloxStrike")
        self.game_title="BloxStrike"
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
        if action=="fire":
            now=time.monotonic()
            if now-self.last_fire>=0.65:
                pydirectinput.click()
                self.last_fire=now
            self.stop_event.wait(.12)
            return
        if action.startswith("look_"):
            dx,dy={"look_left":(-65,0),"look_right":(65,0),"look_up":(0,-45),"look_down":(0,45)}[action]
            pydirectinput.moveRel(dx,dy,duration=.16)
            self.stop_event.wait(.18)
            return
        keys=KEYS[action]
        if not keys: self.stop_event.wait(.22); return
        pressed=[]
        try:
            for key in keys: pydirectinput.keyDown(key); pressed.append(key)
            self.stop_event.wait(.42 if action=="space" else .50)
        finally:
            for key in reversed(pressed):
                try: pydirectinput.keyUp(key)
                except Exception: pass
    def _run(self):
        pydirectinput.PAUSE=.02; previous_action=None; recent_actions=[]
        try:
            if not self._focus(): raise RuntimeError("Oyun penceresi odaklanamadı. Oyunu öne alıp tekrar başlat.")
            first=self._frame()
            self.genre,self.confidence,self.genre_reason=classify_game(self.game_title,first)
            self.genre_callback(f"{GENRES[self.genre]}  |  Güven: %{self.confidence*100:.0f}")
            allowed=STRATEGIES[self.genre]
            self.status("OYA BRAIN 1.5 — ekran analizi, renk sinyalleri, hareket ve öğrenme")
            while not self.stop_event.is_set():
                current=self._frame()
                avoid=set()
                if previous_action in OPPOSITES: avoid.update(OPPOSITES[previous_action])
                if previous_action=="space": avoid.add("space")
                if len(recent_actions)>=2 and recent_actions[-1]==recent_actions[-2]:
                    avoid.add(recent_actions[-1])
                action=self.brain.choose(current["state"],allowed,avoid)
                self._act(action)
                if self.stop_event.is_set(): break
                after=self._frame(); change=visual_change(current,after)
                reward=self.brain.learn(after["state"],change,action==previous_action,allowed)
                self.brain.save(); previous_action=action
                recent_actions.append(action)
                if len(recent_actions)>3: recent_actions.pop(0)
                red=after.get("red_signal",0); blue=after.get("blue_signal",0)
                color_note=f"KIRMIZI RENK SİNYALİ: {red}/192 | MAVİ RENK SİNYALİ: {blue}/192"
                self.observation(
                    f"ALGILANAN OYUN TÜRÜ: {GENRES[self.genre]} (%{self.confidence*100:.0f})\n"
                    f"TÜR TAHMİNİ: {self.genre_reason}\nGÖRSEL DURUM: {after['state']}\n"
                    f"{color_note}\n"
                    f"HAREKET: {action.upper()}\nEKRAN DEĞİŞİMİ: %{change*100:.1f}\n"
                    f"ÖĞRENME ÖDÜLÜ: {reward:+.3f}\n"
                    "Not: Renk sinyalleri yalnızca ekrandaki kırmızı/mavi piksellerin kaba sayımıdır; oyuncu veya takım kimliği olarak yorumlanmaz. "
                    "Otomatik hedef seçimi ve nişan alma henüz yoktur.")
                self.learning(f"Adım: {self.brain.steps} | Güncelleme: {self.brain.updates} | Merak: %{self.brain.curiosity*100:.0f} | Ruh hali: {self.brain.mood}")
                self.status("OYA BRAIN aktif — F8 veya DURDUR ile durdur")
        except Exception as exc: self.status("DURDU: "+str(exc))
        finally:
            self._release()
            if self.brain: self.brain.save()
            if self.stop_event.is_set(): self.status("DURDURULDU — öğrenme kaydedildi")
