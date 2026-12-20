"""Autonomous bounded game controller using normal scan-code keyboard input."""
import base64, io, threading, time
from PIL import Image
import pydirectinput
from .learning import QLearningBrain, encode_screen
from .screen import capture_window_png

KEYS = {
    "w": ("w",), "a": ("a",), "s": ("s",), "d": ("d",),
    "wa": ("w", "a"), "wd": ("w", "d"),
    "sa": ("s", "a"), "sd": ("s", "d"),
    "space": ("space",), "wait": (),
}
ACTION_MS = 500


class GameAgent:
    def __init__(self, on_status=None, on_observation=None, on_learning=None):
        self.on_status = on_status or (lambda _s: None)
        self.on_observation = on_observation or (lambda _s: None)
        self.on_learning = on_learning or (lambda _s: None)
        self._stop = threading.Event()
        self._thread = None
        self.brain = None
        self._hwnd = 0

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def start(self, game):
        if self.running:
            return
        self.brain = QLearningBrain(str(game.get("game") or "Roblox"))
        self._hwnd = int(game.get("hwnd", 0))
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, args=(game,), daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._release_all()
        self.on_status("Durduruluyor…")

    @staticmethod
    def _release_all():
        for key in ("w", "a", "s", "d", "space"):
            try:
                pydirectinput.keyUp(key)
            except Exception:
                pass

    @staticmethod
    def _state(encoded):
        raw = base64.b64decode(encoded)
        with Image.open(io.BytesIO(raw)) as image:
            return encode_screen(image)

    @staticmethod
    def _focus_game(hwnd):
        if not hwnd:
            return False
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
            user32.ShowWindow.restype = wintypes.BOOL
            user32.SetForegroundWindow.argtypes = [wintypes.HWND]
            user32.SetForegroundWindow.restype = wintypes.BOOL
            user32.GetForegroundWindow.restype = wintypes.HWND
            user32.ShowWindow(hwnd, 9)
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.45)
            return user32.GetForegroundWindow() == hwnd
        except Exception:
            return False

    def _perform(self, action):
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = wintypes.HWND
        if self._hwnd and user32.GetForegroundWindow() != self._hwnd:
            if not self._focus_game(self._hwnd):
                raise RuntimeError("Roblox penceresi odakta değil. Roblox'u öne alıp OYA'yı yeniden başlat.")
        keys = KEYS[action]
        if not keys:
            self._stop.wait(0.12)
            return
        pressed = []
        try:
            for key in keys:
                pydirectinput.keyDown(key)
                pressed.append(key)
            self._stop.wait(ACTION_MS / 1000)
        finally:
            for key in reversed(pressed):
                try:
                    pydirectinput.keyUp(key)
                except Exception:
                    pass

    def _loop(self, game):
        pydirectinput.PAUSE = 0.02
        error_status = None
        try:
            if not self._hwnd or not self._focus_game(self._hwnd):
                raise RuntimeError("Roblox penceresi öne getirilemedi. Roblox'u ekranda açık tutup yeniden başlat.")
            # Roblox chat can retain keyboard focus. Escape closes the chat field
            # using an ordinary key press before movement begins.
            self.on_status("Roblox penceresi odaklanıyor; sohbet alanı kapatılıyor…")
            pydirectinput.press("esc")
            time.sleep(0.35)
            if self._stop.is_set():
                return
            self.on_status("OYA BRAIN AKTİF — yalnızca Roblox görüntüsü izleniyor ve normal tuşlar gönderiliyor")
            while not self._stop.is_set():
                state = self._state(capture_window_png(self._hwnd))
                action = self.brain.choose_action(state)
                self._perform(action)
                if self._stop.is_set():
                    break
                next_state = self._state(capture_window_png(self._hwnd))
                reward = self.brain.learn_from_play(next_state)
                self.brain.save()
                summary = self.brain.summary()
                self.on_observation(
                    f"OYA GAME AI — ROBLOX PENCERESİ GÖZLEMLENİYOR\n"
                    f"Oyun profili: {self.brain.game_name}\n"
                    f"Seçilen hareket: {action.upper()}\n"
                    f"Otomatik keşif ödülü: {reward:+.3f}\n"
                    f"Gözlenen oyun durumu: {next_state[:16]}…"
                )
                self.on_learning(
                    f"Öğrenilen durum: {summary['states']}  |  "
                    f"Oyun adımı: {summary['steps']}  |  "
                    f"Otomatik öğrenme: {summary['auto_updates']}  |  "
                    f"Keşif: %{summary['exploration'] * 100:.0f}"
                )
        except Exception as exc:
            error_status = "DURDU: " + str(exc)
        finally:
            self._release_all()
            if self.brain:
                self.brain.save()
            self.on_status(error_status or ("DURDURULDU" if self._stop.is_set() else "OYA OTURUMU BİTTİ"))
