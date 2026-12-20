"""Autonomous bounded controller powered by OYA's own Q-learning policy."""
import base64
import io
import threading
import time

from PIL import Image
import pyautogui

from .learning import QLearningBrain, encode_screen
from .screen import capture_desktop_png

KEYS = {"w": "w", "a": "a", "s": "s", "d": "d", "space": "space", "wait": None}
ACTION_MS = 180


class GameAgent:
    def __init__(self, on_status=None, on_observation=None, on_learning=None):
        self.on_status = on_status or (lambda _s: None)
        self.on_observation = on_observation or (lambda _s: None)
        self.on_learning = on_learning or (lambda _s: None)
        self._stop = threading.Event()
        self._feedback_event = threading.Event()
        self._feedback = None
        self._thread = None
        self.brain = None
        self._latest_state = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def start(self, game):
        if self.running:
            return
        game_name = str(game.get("game") or "Roblox")
        self.brain = QLearningBrain(game_name)
        self._stop.clear()
        self._feedback_event.clear()
        self._thread = threading.Thread(target=self._loop, args=(game,), daemon=True)
        self._thread.start()

    def give_feedback(self, outcome):
        if outcome not in ("good", "bad", "neutral") or not self.brain:
            return False
        self._feedback = outcome
        self._feedback_event.set()
        return True

    def stop(self):
        self._stop.set()
        self._feedback_event.set()
        try:
            pyautogui.mouseUp()
            for key in ("w", "a", "s", "d", "space"):
                pyautogui.keyUp(key)
        except Exception:
            pass
        self.on_status("Durduruluyor…")

    @staticmethod
    def _state_from_capture(encoded):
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

            self.on_status("OYA BRAIN AKTİF — Q-learning keşif aşamasında")
            while not self._stop.is_set():
                encoded = capture_desktop_png()
                state = self._state_from_capture(encoded)
                self._latest_state = state
                action = self.brain.choose_action(state)
                key = KEYS[action]
                if key:
                    pyautogui.keyDown(key)
                    self._stop.wait(ACTION_MS / 1000)
                    pyautogui.keyUp(key)

                self.on_observation(
                    "OYA BRAIN\n"
                    f"Oyun: {self.brain.game_name}\n"
                    f"Durum imzası: {state[:16]}…\n"
                    f"Seçilen hareket: {action.upper()}\n"
                    "Bu hamle işe yaradıysa İYİ HAMLE, yaramadıysa KÖTÜ HAMLE düğmesine bas."
                )
                self._feedback = None
                self._feedback_event.clear()
                self._feedback_event.wait(2.5)
                if self._stop.is_set():
                    break

                next_encoded = capture_desktop_png()
                next_state = self._state_from_capture(next_encoded)
                feedback = self._feedback
                if feedback is not None:
                    self.brain.reward(feedback, next_state)
                    self.brain.save()
                else:
                    # Do not invent a reward when the outcome is unknown.
                    self.brain.pending = None
                summary = self.brain.summary()
                self.on_learning(
                    f"Öğrenilen durum: {summary['states']}  |  Deneyim: {summary['steps']}  |  "
                    f"Geri bildirim: {summary['feedback']}  |  Keşif: %{summary['exploration'] * 100:.0f}"
                )
                self._stop.wait(0.2)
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
