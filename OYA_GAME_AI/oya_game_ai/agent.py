"""Conservative closed-loop gameplay controller with strict JSON actions."""
import json
import re
import threading
import time

from .vision import capture_desktop_png, _generate, _clean_observation, VISION_MODEL, PLANNER_MODEL, model_status

ALLOWED_KEYS = {"w", "a", "s", "d", "space", "shift", "ctrl", "e", "q", "r", "f"}
MAX_ACTION_MS = 500

def _parse_action(raw):
    """Accept only a single flat JSON action. Never execute model-provided code."""
    try:
        obj = json.loads(raw.strip())
    except (ValueError, TypeError):
        match = re.search(r"\{[^{}]*\}", raw, re.S)
        if not match:
            return {"action": "wait"}
        try:
            obj = json.loads(match.group(0))
        except (ValueError, TypeError):
            return {"action": "wait"}
    if not isinstance(obj, dict):
        return {"action": "wait"}
    action = obj.get("action")
    if action == "press":
        key = str(obj.get("key", "")).lower()
        if key not in ALLOWED_KEYS:
            return {"action": "wait"}
        try:
            duration = max(80, min(MAX_ACTION_MS, int(obj.get("duration_ms", 180))))
        except (TypeError, ValueError):
            duration = 180
        return {"action": "press", "key": key, "duration_ms": duration}
    if action == "click" and obj.get("button") in ("left", "right"):
        return {"action": "click", "button": obj["button"]}
    return {"action": "wait"}

class GameAgent:
    def __init__(self, on_status=None, on_observation=None):
        self.on_status = on_status or (lambda _s: None)
        self.on_observation = on_observation or (lambda _s: None)
        self._stop = threading.Event()
        self._thread = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    def start(self, game):
        if self.running:
            return
        vision, planner = model_status()
        if not (vision and planner):
            raise RuntimeError("Önce Moondream ve Qwen 3.5 4B modellerini kur.")
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, args=(game,), daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        try:
            import pyautogui
            pyautogui.mouseUp()
            for key in list(ALLOWED_KEYS):
                pyautogui.keyUp(key)
        except Exception:
            pass
        self.on_status("Durduruluyor…")

    def _loop(self, game):
        pyautogui = None
        try:
            import pyautogui
            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0.05
            try:
                import ctypes
                hwnd = int(game.get("hwnd", 0))
                if hwnd:
                    ctypes.windll.user32.SetForegroundWindow(hwnd)
                    time.sleep(0.5)
            except Exception:
                pass
            self.on_status("OYUN KONTROLÜ AKTİF — durdurmak için F8")
            while not self._stop.is_set():
                image = capture_desktop_png()
                observation = _clean_observation(_generate(
                    VISION_MODEL,
                    "Describe this game screenshot in 3 short factual sentences. Identify visible player situation, objective and obstacles. Do not guess. Reply in Turkish.",
                    image=image,
                    options={"temperature":0.0,"num_ctx":2048,"num_predict":100},
                ))
                self.on_observation("GÖZLEM\n" + observation)
                if self._stop.is_set():
                    break
                raw = _generate(
                    PLANNER_MODEL,
                    "Return exactly one JSON object and no prose. Choose one small safe next game action based only on the screenshot. "
                    'Allowed schemas: {"action":"press","key":"w","duration_ms":180}, '
                    '{"action":"click","button":"left"}, or {"action":"wait"}. '
                    "Allowed keys only: w,a,s,d,space,shift,ctrl,e,q,r,f. Duration max 500. "
                    "If uncertain return {\"action\":\"wait\"}. Observation: " + observation,
                    options={"temperature":0.0,"num_ctx":2048,"num_predict":70,"num_thread":4},
                    output_format="json",
                )
                action = _parse_action(raw)
                if self._stop.is_set():
                    break
                if action["action"] == "press":
                    pyautogui.keyDown(action["key"])
                    self._stop.wait(action["duration_ms"] / 1000)
                    pyautogui.keyUp(action["key"])
                elif action["action"] == "click":
                    pyautogui.click(button=action["button"])
                else:
                    self._stop.wait(0.5)
                self._stop.wait(0.25)
        except Exception as exc:
            self.on_status("DURDU: " + str(exc))
        finally:
            try:
                pyautogui.mouseUp()
                for key in list(ALLOWED_KEYS):
                    pyautogui.keyUp(key)
            except Exception:
                pass
            self.on_status("DURDURULDU")
