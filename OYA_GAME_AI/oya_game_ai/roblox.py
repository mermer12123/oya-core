"""Read Roblox's local client logs to identify the active experience without game injection."""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Optional

_PLACE_PATTERNS = (
    re.compile(r"""\bplace(?:Id|_id|\s+id)\b\s*[:=]\s*["']?(\d{3,})""", re.I),
    re.compile(r"""["']placeId["']\s*:\s*(\d{3,})""", re.I),
)
_NAME_PATTERN = re.compile(
    r"""["']?(?:universeName|experienceName|gameName|placeName)["']?\s*[:=]\s*["']([^"'\r\n]{1,120})""",
    re.I,
)

def default_log_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "Roblox" / "logs"
    return Path.home() / "AppData" / "Local" / "Roblox" / "logs"

def _read_recent_logs(log_dir: Path, max_age_seconds: int, now: float):
    try:
        files = sorted(
            (p for p in log_dir.glob("*.log") if p.is_file()),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError:
        return []
    results = []
    for path in files[:12]:
        try:
            modified = path.stat().st_mtime
            if now - modified > max_age_seconds:
                continue
            # Read only the tail: Roblox logs can grow during long sessions.
            with path.open("rb") as stream:
                stream.seek(0, os.SEEK_END)
                size = stream.tell()
                stream.seek(max(0, size - 2_000_000))
                content = stream.read().decode("utf-8", errors="ignore")
            results.append((modified, content))
        except OSError:
            continue
    return results

def detect_roblox_experience(log_dir: Optional[Path] = None,
                             max_age_seconds: int = 1800,
                             now: Optional[float] = None):
    """Return the latest active PlaceId and any name explicitly present in logs.

    A PlaceId is used as the stable profile key. Roblox logs do not always include
    the human-readable experience title, so callers must not invent one.
    """
    directory = Path(log_dir) if log_dir is not None else default_log_dir()
    current = time.time() if now is None else now
    for _modified, content in _read_recent_logs(directory, max_age_seconds, current):
        place_id = None
        for pattern in _PLACE_PATTERNS:
            matches = pattern.findall(content)
            if matches:
                place_id = matches[-1]
                break
        if not place_id:
            continue
        names = _NAME_PATTERN.findall(content)
        name = names[-1].strip() if names else ""
        return {
            "place_id": place_id,
            "name": name,
            "profile": f"Roblox Place {place_id}",
        }
    return None
