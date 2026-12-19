"""Local, loopback-only bridge between OYA Core and a Roblox Studio plugin."""
from __future__ import annotations

import json
import os
import queue
import secrets
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


class StudioBridge:
    """A small authenticated localhost command queue; never listens on the LAN."""

    def __init__(self, token: str, backup_dir: Path, host: str = "127.0.0.1", port: int = 8765):
        self.token = token
        self.backup_dir = Path(backup_dir)
        self.host = host
        self.port = port
        self._queue = queue.Queue()
        self._results = {}
        self._events = {}
        self._lock = threading.Lock()
        self._server = None
        self._thread = None

    @property
    def running(self):
        return self._server is not None

    def start(self):
        if self.running:
            return
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                return

            def _send(self, code, payload):
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Access-Control-Allow-Origin", "null")
                self.end_headers()
                self.wfile.write(body)

            def _authorized(self):
                supplied = self.headers.get("X-OYA-Token", "")
                return secrets.compare_digest(supplied, bridge.token)

            def do_GET(self):
                path = urlparse(self.path).path
                if path == "/health":
                    return self._send(200, {"ok": True, "service": "OYA Studio Bridge"})
                if path != "/next" or not self._authorized():
                    return self._send(403, {"ok": False, "error": "Yetkisiz istek"})
                try:
                    command = bridge._queue.get(timeout=1.0)
                except queue.Empty:
                    command = None
                return self._send(200, {"ok": True, "command": command})

            def do_POST(self):
                if urlparse(self.path).path != "/result" or not self._authorized():
                    return self._send(403, {"ok": False, "error": "Yetkisiz istek"})
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if size <= 0 or size > 8_000_000:
                        return self._send(413, {"ok": False, "error": "Gecersiz veri boyutu"})
                    data = json.loads(self.rfile.read(size).decode("utf-8"))
                    command_id = str(data.get("id", ""))
                    if not command_id:
                        return self._send(400, {"ok": False, "error": "Komut kimligi eksik"})
                    bridge._store_result(command_id, data)
                    return self._send(200, {"ok": True})
                except Exception as exc:
                    return self._send(400, {"ok": False, "error": str(exc)})

        self._server = ThreadingHTTPServer((self.host, self.port), Handler)
        self.port = self._server.server_address[1]
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True, name="OYA-Studio-Bridge")
        self._thread.start()

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
            self._thread = None

    def enqueue(self, action: str, payload: dict | None = None):
        if not self.running:
            raise RuntimeError("Studio koprusu baslatilmamis.")
        command_id = secrets.token_hex(12)
        event = threading.Event()
        with self._lock:
            self._events[command_id] = event
        self._queue.put({"id": command_id, "action": action, "payload": payload or {}})
        return command_id

    def wait_result(self, command_id: str, timeout: float = 12.0):
        with self._lock:
            event = self._events.get(command_id)
        if event is None:
            raise RuntimeError("Komut kaydi bulunamadi.")
        if not event.wait(timeout):
            with self._lock:
                self._events.pop(command_id, None)
            raise TimeoutError("Roblox Studio yanit vermedi. Studio acik mi ve OYA Bridge eklentisi yuklu mu?")
        with self._lock:
            result = self._results.pop(command_id, None)
            self._events.pop(command_id, None)
        if result is None:
            raise RuntimeError("Studio yaniti alinamadi.")
        if not result.get("ok", False):
            raise RuntimeError(result.get("error") or "Studio islemi basarisiz.")
        data = result.get("data")
        if isinstance(data, dict) and isinstance(data.get("old_source"), str):
            self._save_backup(data["old_source"], data.get("script_path", "Script"))
        return data

    def execute(self, action: str, payload: dict | None = None, timeout: float = 12.0):
        command_id = self.enqueue(action, payload)
        return self.wait_result(command_id, timeout)

    def _store_result(self, command_id, result):
        with self._lock:
            self._results[command_id] = result
            event = self._events.get(command_id)
        if event:
            event.set()

    def _save_backup(self, source: str, label: str):
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in label)[-80:]
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self.backup_dir / f"{stamp}_{safe}.lua"
        path.write_text(source, encoding="utf-8")
