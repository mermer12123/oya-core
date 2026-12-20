"""Lightweight Windows game-window discovery; excludes this application."""
import ctypes
import os
from ctypes import wintypes
import psutil

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindows = user32.EnumWindows
IsWindowVisible = user32.IsWindowVisible
GetWindowTextLengthW = user32.GetWindowTextLengthW
GetWindowTextW = user32.GetWindowTextW
GetWindowThreadProcessId = user32.GetWindowThreadProcessId

KNOWN_PROCESSES = {
    "robloxplayerbeta.exe": "Roblox",
    "cs2.exe": "Counter-Strike 2",
    "valorant-win64-shipping.exe": "VALORANT",
    "fortniteclient-win64-shipping.exe": "Fortnite",
    "minecraft.exe": "Minecraft",
    "javaw.exe": "Minecraft / Java game",
    "r5apex.exe": "Apex Legends",
    "overwatch.exe": "Overwatch",
    "rocketleague.exe": "Rocket League",
    "league of legends.exe": "League of Legends",
    "dota2.exe": "Dota 2",
}
TITLE_HINTS = ("roblox", "counter-strike", "counter strike", "cs2", "valorant",
               "fortnite", "minecraft", "apex legends", "overwatch",
               "rocket league", "league of legends", "dota 2")

def _proc_name(pid):
    try:
        return psutil.Process(pid).name()
    except (psutil.Error, OSError):
        return "unknown"

def list_visible_windows():
    result = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def callback(hwnd, _):
        if not IsWindowVisible(hwnd):
            return True
        length = GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        GetWindowTextW(hwnd, buffer, length + 1)
        title = buffer.value.strip()
        if not title:
            return True
        pid = wintypes.DWORD(0)
        GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == os.getpid():
            return True
        process = _proc_name(pid.value)
        if process.casefold() == "oya_game_ai.exe":
            return True
        result.append({"title": title, "process": process, "pid": int(pid.value),
                       "hwnd": int(hwnd)})
        return True
    callback_ref = callback_type(callback)
    if not EnumWindows(callback_ref, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return result

def find_game_windows():
    candidates = []
    for item in list_visible_windows():
        proc = item["process"].casefold()
        title = item["title"].casefold()
        if proc in KNOWN_PROCESSES or any(hint in title for hint in TITLE_HINTS):
            item["game"] = KNOWN_PROCESSES.get(proc, item["title"])
            candidates.append(item)
    return candidates
