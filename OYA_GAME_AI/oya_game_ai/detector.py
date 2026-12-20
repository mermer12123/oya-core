"""Visible-window discovery for Windows."""
import ctypes
from ctypes import wintypes
import psutil

user32 = ctypes.WinDLL("user32", use_last_error=True)
EnumWindows = user32.EnumWindows
IsWindowVisible = user32.IsWindowVisible
GetWindowTextLengthW = user32.GetWindowTextLengthW
GetWindowTextW = user32.GetWindowTextW
GetWindowThreadProcessId = user32.GetWindowThreadProcessId

HINTS = (
    "roblox", "counter-strike", "counter strike", "cs2", "valorant",
    "fortnite", "minecraft", "apex", "overwatch", "rocket league",
    "league of legends", "dota 2", "game"
)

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
        result.append({"title": title, "process": _proc_name(pid.value), "pid": int(pid.value)})
        return True

    callback_ref = callback_type(callback)
    if not EnumWindows(callback_ref, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return result

def find_game_windows():
    candidates = []
    for item in list_visible_windows():
        haystack = (item["title"] + " " + item["process"]).casefold()
        if any(word in haystack for word in HINTS):
            candidates.append(item)
    return candidates
