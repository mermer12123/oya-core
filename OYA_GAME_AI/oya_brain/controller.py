"""Observation-first learner and movement-only autonomous explorer."""
import base64,io,threading,time
from PIL import Image
import pydirectinput
from .vision import inspect_frame,visual_change
from .learning import Brain
from .game_type import classify_game, GENRES, STRATEGIES
from oya_game_ai.screen import capture_window_png

KEYS={"w":("w",),"a":("a",),"s":("s",),"d":("d",),"wa":("w","a"),"wd":("w","d"),
      "sa":("s","a"),"sd":("s","d"),"space":("space",),"look_left":(),"look_right":(),"look_up":(),"look_down":(),"wait":()}
OPPOSITES={"a":{"d","wd","sd"},"d":{"a","wa","sa"},"wa":{"d","wd"},"wd":{"a","wa"},
           "sa":{"d","sd"},"sd":{"a","sa"},"look_left":{"look_right"},"look_right":{"look_left"},
           "look_up":{"look_down"},"look_down":{"look_up"}}

class Player:
    def __init__(self,status=None,observation=None,learning=None,genre_callback=None):
        self.status=status or (lambda _s:None)
        self.observation=observation or (lambda _s:None)
        self.learning=learning or (lambda _s:None)
        self.genre_callback=genre_callback or (lambda _s:None)
        self.stop_event=threading.Event(); self.thread=None; self.hwnd=0; self.brain=None
        self.genre="unknown"; self.confidence=0.0; self.genre_reason=""; self.mode="observe"
        self._pressed=set(); self._input_lock=threading.Lock(); self._last_input=None; self._input_listener=None
    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive() and not self.stop_event.is_set()
    def _start(self,game,mode):
        if self.running: return
        self.hwnd=int(game.get("hwnd",0))
        if not self.hwnd: raise RuntimeError("Oyun penceresi seçilemedi.")
        self.brain=Brain("BloxStrike"); self.game_title="BloxStrike"; self.mode=mode
        self.stop_event.clear(); self.thread=threading.Thread(target=self._run,daemon=True); self.thread.start()
    def start_learning(self,game): self._start(game,"observe")
    def start_play(self,game): self._start(game,"play")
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
    def _foreground_is_game(self):
        try:
            import ctypes
            return int(ctypes.windll.user32.GetForegroundWindow()) == self.hwnd
        except Exception:
            return False
    def _movement_from_keys(self,keys):
        vertical="w" if "w" in keys else ("s" if "s" in keys else "")
        horizontal="a" if "a" in keys else ("d" if "d" in keys else "")
        combo=vertical+horizontal
        if combo in ("wa","wd","sa","sd"): return combo
        if vertical: return vertical
        if horizontal: return horizontal
        if "space" in keys: return "space"
        return None
    def _start_input_observer(self):
        from pynput import keyboard
        names={keyboard.Key.space:"space"}
        def key_name(key):
            if key in names: return names[key]
            value=getattr(key,"char",None)
            return value.lower() if value and value.lower() in ("w","a","s","d") else None
        def on_press(key):
            name=key_name(key)
            if name and self._foreground_is_game():
                with self._input_lock:
                    self._pressed.add(name)
                    action=self._movement_from_keys(self._pressed)
                    if action: self._last_input=(action,time.monotonic())
        def on_release(key):
            name=key_name(key)
            if name:
                with self._input_lock: self._pressed.discard(name)
        self._input_listener=keyboard.Listener(on_press=on_press,on_release=on_release)
        self._input_listener.daemon=True
        self._input_listener.start()
    def _take_observed_action(self):
        with self._input_lock:
            action=self._movement_from_keys(self._pressed)
            if action: return action
            recent=self._last_input
            self._last_input=None
        if recent and time.monotonic()-recent[1] <= .8: return recent[0]
        return None
    def _act(self,action):
        if action.startswith("look_"):
            dx,dy={"look_left":(-65,0),"look_right":(65,0),"look_up":(0,-45),"look_down":(0,45)}[action]
            pydirectinput.moveRel(dx,dy,duration=.16); self.stop_event.wait(.18); return
        keys=KEYS.get(action,())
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
            if self.mode=="observe": self._start_input_observer()
            previous=self._frame()
            self.genre,self.confidence,self.genre_reason=classify_game(self.game_title,previous)
            self.genre_callback(f"{GENRES[self.genre]}  |  Güven: %{self.confidence*100:.0f}")
            allowed=tuple(a for a in STRATEGIES[self.genre] if a in KEYS and a!="fire")
            if self.mode=="observe":
                self.status("ÖĞRENME AKTİF — sen oynuyorsun, OYA yalnızca izliyor")
            else:
                self.status("OYA İLE OYNA — yalnızca hareket ve keşif")
            while not self.stop_event.is_set():
                current=self._frame(); change=visual_change(previous,current)
                if self.mode=="observe":
                    observed_action=self._take_observed_action()
                    self.brain.observe(current["state"],change,observed_action)
                    action=f"SENİN KONTROLÜNDE ({observed_action.upper()})" if observed_action else "SENİN KONTROLÜNDE — HAREKET BEKLENİYOR"
                    after=current
                else:
                    avoid=set()
                    if previous_action in OPPOSITES: avoid.update(OPPOSITES[previous_action])
                    if len(recent_actions)>=2 and recent_actions[-1]==recent_actions[-2]: avoid.add(recent_actions[-1])
                    action=self.brain.choose(current["state"],allowed,avoid)
                    self._act(action)
                    if self.stop_event.is_set(): break
                    after=self._frame(); change=visual_change(current,after)
                    reward=self.brain.learn(after["state"],change,action==previous_action,allowed)
                    previous_action=action; recent_actions.append(action)
                    if len(recent_actions)>3: recent_actions.pop(0)
                self.brain.save()
                self.observation(
                    f"MOD: {'SEN OYNUYORSUN — OYA GÖZLEMLİYOR' if self.mode=='observe' else 'OYA HAREKET EDİYOR'}\\n"
                    f"GÖRSEL DURUM: {after['state']}\\nEKRAN DEĞİŞİMİ: %{change*100:.1f}\\n"
                    f"HAREKET: {action.upper()}\\n"
                    "OYA yalnızca görsel durumları ve keşif deneyimini kaydeder; ateş etme/nişan alma özelliği yoktur.")
                learned_moves=sum(sum(row.values()) for row in self.brain.human_action_visits.values())
                self.learning(f"Adım: {self.brain.steps} | Hafızadaki durum: {len(self.brain.visits)} | Öğrenilen hareket: {learned_moves} | Güncelleme: {self.brain.updates} | Merak: %{self.brain.curiosity*100:.0f} | Ruh hali: {self.brain.mood}")
                previous=after
                if self.mode=="observe": self.stop_event.wait(.35)
            self.status("DURDURULDU — öğrenme kaydedildi")
        except Exception as exc: self.status("DURDU: "+str(exc))
        finally:
            if self._input_listener:
                try: self._input_listener.stop()
                except Exception: pass
                self._input_listener=None
            with self._input_lock:
                self._pressed.clear(); self._last_input=None
            self._release()
            if self.brain: self.brain.save()
