"""Conservative closed-loop gameplay controller. User-visible, stoppable, allowlisted input only."""
import json
import re
import threading
import time

from .vision import capture_desktop_png, _generate, VISION_MODEL, PLANNER_MODEL, model_status

ALLOWED_KEYS = {"w", "a", "s", "d", "space", "shift", "ctrl", "e", "q", "r", "f"}
MAX_ACTION_MS = 500


def _parse_action(raw):
    """Accept only a tiny JSON action schema; never execute model-provided code."""
    match = re.search(r"\{.*?\}", raw, re.S)
    if not match:
        return {"action": "wait"}
    try:
        obj = json.loads(match.group(0))
    except (ValueError, TypeError):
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
        self._lock = threading.Lock()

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
            self.on_status("OYUN OYNUYOR — durdurmak için F8 veya uygulamadaki düğme")
            while not self._stop.is_set():
                image = capture_desktop_png()
                observation = _generate(
                    VISION_MODEL,
                    "Bu oyun ekranını Türkçe ve kısa gözlemle. Oyuncunun durumu, hedef ve ekrandaki engeller. Bilinmeyeni uydurma.",
                    image=image,
                    options={"temperature": 0.1, "num_ctx": 2048, "num_predict": 120},
                )
                self.on_observation("GÖZLEM\n" + observation)
                if self._stop.is_set():
                    break
                raw = _generate(
                    PLANNER_MODEL,
                    "Sen normal oyun oynayan bir ajansın. Yalnızca tek satır JSON döndür; açıklama yok. Şema: "
                    '{"action":"press","key":"w|a|s|d|space|shift|ctrl|e|q|r|f","duration_ms":180} '
                    'veya {"action":"click","button":"left|right"} veya {"action":"wait"}. '
                    "En fazla 500 ms tuş bas. Güvenli, küçük ve duruma uygun bir sonraki hamleyi seç. "
                    "Ekran gözlemi: " + observation,
                    options={"temperature": 0.1, "num_ctx": 2048, "num_predict": 90, "num_thread": 4},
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
                    self._stop.wait(0.35)
                self._stop.wait(0.2)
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
