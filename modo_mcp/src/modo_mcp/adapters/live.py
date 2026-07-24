from __future__ import annotations

import json
import os
from pathlib import Path
import socket
import tempfile
import time

from ..models import SceneGraph


class LiveModoAdapter:
    """Control a GUI Modo process started with ``-telnet:raw@PORT``."""

    def __init__(
        self,
        host: str,
        port: int,
        probe_script: str,
        timeout_seconds: int = 120,
    ) -> None:
        self.host = host
        self.port = port
        self.probe_script = str(Path(probe_script))
        self.timeout_seconds = timeout_seconds

    def status(self) -> dict:
        connected = False
        error = None
        try:
            with socket.create_connection((self.host, self.port), timeout=2):
                connected = True
        except OSError as exc:
            error = str(exc)
        return {
            "mode": "live",
            "host": self.host,
            "port": self.port,
            "connected": connected,
            "error": error,
            "launch_argument": f"-telnet:raw@{self.port}",
        }

    def _send_command(self, command: str) -> str:
        with socket.create_connection((self.host, self.port), timeout=5) as conn:
            conn.settimeout(self.timeout_seconds)
            # Consume Modo's initial ready/prompt frame before sending work.
            greeting = bytearray()
            while b"\0" not in greeting:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                greeting.extend(chunk)
            # Modo raw mode frames every command and response with ASCII NUL.
            conn.sendall(command.rstrip("\0").encode("utf-8") + b"\0")
            chunks: list[bytes] = []
            deadline = time.monotonic() + self.timeout_seconds
            while time.monotonic() < deadline:
                try:
                    chunk = conn.recv(65536)
                except socket.timeout:
                    break
                if not chunk:
                    break
                chunks.append(chunk)
                rendered = b"".join(chunks)
                if b"\0" in rendered:
                    break
            return b"".join(chunks).rstrip(b"\0").decode("utf-8", errors="replace")

    def snapshot(self, scene_path: str | None = None) -> SceneGraph:
        del scene_path
        output = Path(tempfile.gettempdir(), f"modo-mcp-live-{os.getpid()}.json")
        request = Path(tempfile.gettempdir(), f"modo-mcp-live-{os.getpid()}.request.json")
        request.write_text(json.dumps({"output": str(output)}), encoding="utf-8")
        command = "@{} {{{}}}".format(self.probe_script, request)
        response = self._send_command(command)
        deadline = time.monotonic() + self.timeout_seconds
        while not output.is_file() and time.monotonic() < deadline:
            time.sleep(0.1)
        if not output.is_file():
            raise RuntimeError(f"Live Modo probe produced no snapshot. Response: {response[-2000:]}")
        try:
            data = json.loads(output.read_text(encoding="utf-8"))
            data["source"] = "live"
            return SceneGraph.from_dict(data)
        finally:
            output.unlink(missing_ok=True)
            request.unlink(missing_ok=True)
