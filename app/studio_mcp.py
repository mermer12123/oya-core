"""Native stdio client for Roblox Studio's built-in MCP server.

This replaces the plugin-to-localhost HTTP bridge, which can be blocked by
Roblox Studio's private-IP network policy. No cloud relay or API key is used.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
from datetime import datetime
from pathlib import Path


# Keep the local model's tool context manageable while exposing the main
# Studio editing, inspection, asset, and playtest workflows.
ALLOWED_TOOLS = {
    "list_roblox_studios", "search_game_tree", "inspect_instance",
    "script_read", "multi_edit", "execute_luau", "search_asset",
    "insert_asset", "get_studio_state", "start_stop_play",
    "get_console_output", "screen_capture", "user_keyboard_input",
    "user_mouse_input", "generate_animation", "generate_mesh",
    "generate_material", "generate_procedural_model", "wait_job_finished",
    "generate_avatar", "store_image", "save_place",
}


class StudioMCP:
    """MCP stdio client for %LOCALAPPDATA%\\Roblox\\mcp.bat."""

    def __init__(self, token=None, backup_dir=None):
        self.backup_dir = Path(backup_dir or (
            Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
            / "OYA Core" / "studio_backups"
        ))
        self.process = None
        self._messages = queue.Queue()
        self._write_lock = threading.Lock()
        self._next_id = 0
        self._reader = None
        self._stderr_reader = None
        self._stderr_tail = []
        self._tools = []

    @property
    def running(self):
        return self.process is not None and self.process.poll() is None

    @property
    def tools(self):
        return list(self._tools)

    def _read_stdout(self):
        try:
            for line in self.process.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    self._messages.put(json.loads(line))
                except json.JSONDecodeError:
                    self._messages.put({"_protocol_output": line})
        except Exception as exc:
            self._messages.put({"_reader_error": str(exc)})

    def _read_stderr(self):
        try:
            for line in self.process.stderr:
                line = line.rstrip()
                if line:
                    self._stderr_tail.append(line)
                    self._stderr_tail = self._stderr_tail[-20:]
        except Exception:
            pass

    def _send(self, message):
        if not self.running:
            raise RuntimeError("Roblox Studio MCP işlemi çalışmıyor.")
        data = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
        with self._write_lock:
            self.process.stdin.write(data + "\n")
            self.process.stdin.flush()

    def _request(self, method, params=None, timeout=30):
        self._next_id += 1
        request_id = self._next_id
        self._send({
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": params or {},
        })
        deadline = __import__("time").monotonic() + timeout
        while True:
            remaining = deadline - __import__("time").monotonic()
            if remaining <= 0:
                detail = "\n".join(self._stderr_tail[-5:])
                raise TimeoutError(
                    f"Roblox Studio MCP yanıt vermedi ({method}). " + detail
                )
            try:
                message = self._messages.get(timeout=remaining)
            except queue.Empty:
                continue
            if "_protocol_output" in message:
                continue
            if "_reader_error" in message:
                raise RuntimeError("MCP çıktı kanalı kapandı: " + message["_reader_error"])
            if message.get("id") != request_id:
                # Ignore notifications and unrelated server messages.
                continue
            if "error" in message:
                error = message["error"]
                raise RuntimeError(
                    f"MCP {method} hatası: {error.get('message', error)}"
                )
            return message.get("result", {})

    def start(self):
        if self.running:
            return
        local = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
        mcp_bat = local / "Roblox" / "mcp.bat"
        if not mcp_bat.is_file():
            raise FileNotFoundError(
                "Roblox Studio'nun yerleşik MCP sunucusu etkin değil veya "
                "mcp.bat bulunamadı. Studio'da Assistant > … > Manage MCP "
                "Servers bölümünden 'Enable Studio as MCP server' seçeneğini aç."
            )
        self._messages = queue.Queue()
        self._stderr_tail = []
        # Use CALL with cmd.exe /c and omit /s. With /s, cmd strips the
        # outer quotes in a way that leaves the quoted path as a literal
        # command token on some Windows builds ("...mcp.bat" not recognized).
        command = f'call "{mcp_bat}"'
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.process = subprocess.Popen(
            ["cmd.exe", "/d", "/c", command],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=flags,
        )
        self._reader = threading.Thread(target=self._read_stdout, daemon=True)
        self._stderr_reader = threading.Thread(target=self._read_stderr, daemon=True)
        self._reader.start()
        self._stderr_reader.start()
        try:
            self._request("initialize", {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "OYA Core", "version": "2.0"},
            }, timeout=35)
            self._send({
                "jsonrpc": "2.0",
                "method": "notifications/initialized",
                "params": {},
            })
            response = self._request("tools/list", {}, timeout=35)
            self._tools = [
                item for item in response.get("tools", [])
                if item.get("name") in ALLOWED_TOOLS
            ]
            if not self._tools:
                raise RuntimeError(
                    "Roblox Studio MCP bağlandı ancak kullanılabilir araç listesi boş."
                )
        except Exception:
            self.stop()
            raise

    def stop(self):
        process = self.process
        self.process = None
        self._tools = []
        if process and process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=3)
            except Exception:
                try:
                    process.kill()
                except Exception:
                    pass

    def execute(self, action, payload=None, timeout=90.0):
        if not self.running:
            raise RuntimeError("Önce Roblox Studio MCP bağlantısını başlat.")
        known = {item.get("name") for item in self._tools}
        if action not in known:
            raise ValueError("Studio MCP aracı izinli değil: " + str(action))
        result = self._request("tools/call", {
            "name": action,
            "arguments": payload or {},
        }, timeout=timeout)
        if result.get("isError"):
            parts = result.get("content", [])
            detail = " ".join(
                str(part.get("text", "")) for part in parts
                if isinstance(part, dict)
            )
            raise RuntimeError(detail or "Roblox Studio MCP aracı hata döndürdü.")
        # Preserve text and image blocks in a JSON-safe result for the local model.
        safe_result = {
            "content": result.get("content", []),
            "structuredContent": result.get("structuredContent"),
        }
        if action == "script_read":
            self._backup_script_read(safe_result)
        return safe_result

    def _backup_script_read(self, result):
        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            path = self.backup_dir / f"{stamp}_StudioMCP_script_read.json"
            path.write_text(
                json.dumps(result, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            # A backup failure must not hide the actual Studio read result.
            pass
