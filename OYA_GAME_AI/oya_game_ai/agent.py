"""Autonomous bounded game controller using OYA's own Q-learning policy."""
import base64, io, threading, time
from PIL import Image
import pyautogui
from .learning import QLearningBrain, encode_screen
from .screen import capture_desktop_png

KEYS = {"w": "w", "a": "a", "s": "s", "d": "d", "space": "space", "wait": None}
ACTION_MS = 260

class GameAgent:
    def __init__(self, on_status=None, on_observation=None, on_learning=None):
        self.on_status = on_status or (lambda _s: None)
        self.on_observation = on_observation or (lambda _s: None)
        self.on_learning = on_learning or (lambda _s: None)
        self._stop = threading.Event()
        self._thread = None
        self.brain = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def start(self, game):
        if self.running:
            return
        self.brain = QLearningBrain(str(game.get("game") or "Roblox"))
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, args=(game,), daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        try:
            pyautogui.mouseUp()
            for key in ("w", "a", "s", "d", "space"):
                pyautogui.keyUp(key)
        except Exception:
            pass
        self.on_status("Durduruluyor…")

    @staticmethod
    def _state(encoded):
        raw = base64.b64decode(encoded)
        with Image.open(io.BytesIO(raw)) as image:
            return encode_screen(image)

    def _loop(self, game):
        pyautogui.FAILSAFE = True
        pyautogui.PAUSE = 0.04
        try:
            try:
                import ctypes
                hwnd = int(game.get("hwnd", 0))
                if hwnd:
                    ctypes.windll.user32.SetForegroundWindow(hwnd)
                    time.sleep(0.5)
            except Exception:
                pass
            self.on_status("OYA OYNUYOR — otomatik öğrenme aktif")
            while not self._stop.is_set():
                state = self._state(capture_desktop_png())
                action = self.brain.choose_action(state)
                key = KEYS[action]
                if key:
                    pyautogui.keyDown(key)
                    self._stop.wait(ACTION_MS / 1000)
                    pyautogui.keyUp(key)
                else:
                    self._stop.wait(0.12)
                if self._stop.is_set():
                    break
                next_state = self._state(capture_desktop_png())
                reward = self.brain.learn_from_play(next_state)
                self.brain.save()
                summary = self.brain.summary()
                self.on_observation(
                    f"OYA GAME AI — KENDİ KENDİNE ÖĞRENİYOR\n"
                    f"Oyun profili: {self.brain.game_name}\n"
                    f"Seçilen hareket: {action.upper()}\n"
                    f"Otomatik keşif ödülü: {reward:+.3f}\n"
                    f"Gözlenen ekran durumu: {next_state[:16]}…"
                )
                self.on_learning(
                    f"Öğrenilen durum: {summary['states']}  |  "
                    f"Oyun adımı: {summary['steps']}  |  "
                    f"Otomatik öğrenme: {summary['auto_updates']}  |  "
                    f"Keşif: %{summary['exploration'] * 100:.0f}"
                )
        except Exception as exc:
            self.on_status("DURDU: " + str(exc))
        finally:
            try:
                pyautogui.mouseUp()
                for key in ("w", "a", "s", "d", "space"):
                    pyautogui.keyUp(key)
                if self.brain:
                    self.brain.save()
            except Exception:
                pass
            self.on_status("DURDURULDU")
