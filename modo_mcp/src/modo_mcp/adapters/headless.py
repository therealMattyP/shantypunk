from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import tempfile

from ..models import SceneGraph


class HeadlessModoAdapter:
    def __init__(
        self,
        executable: str,
        probe_script: str,
        timeout_seconds: int = 300,
    ) -> None:
        self.executable = str(Path(executable))
        self.probe_script = str(Path(probe_script))
        self.timeout_seconds = timeout_seconds

    def status(self) -> dict:
        return {
            "mode": "headless",
            "executable": self.executable,
            "executable_exists": Path(self.executable).is_file(),
            "probe_script": self.probe_script,
            "probe_exists": Path(self.probe_script).is_file(),
            "timeout_seconds": self.timeout_seconds,
        }

    def snapshot(self, scene_path: str | None = None) -> SceneGraph:
        if not scene_path:
            raise ValueError("Headless mode requires scene_path")
        scene = Path(scene_path).resolve()
        if not scene.is_file():
            raise FileNotFoundError(scene)
        with tempfile.TemporaryDirectory(prefix="modo-mcp-") as temp:
            output = Path(temp, "snapshot.json")
            commands = Path(temp, "commands.txt")
            env = os.environ.copy()
            env["MODO_MCP_OUTPUT"] = str(output)
            env["MODO_MCP_SCENE"] = str(scene)
            commands.write_text(
                "@{}\napp.quit\n".format(self.probe_script),
                encoding="utf-8",
            )
            with commands.open("r", encoding="utf-8") as stdin:
                process = subprocess.run(
                    [self.executable],
                    stdin=stdin,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    env=env,
                    timeout=self.timeout_seconds,
                    check=False,
                )
            if not output.is_file():
                tail = process.stdout[-4000:]
                raise RuntimeError(
                    f"Modo probe did not produce a snapshot (exit {process.returncode}).\n{tail}"
                )
            data = json.loads(output.read_text(encoding="utf-8"))
            data["source"] = "headless"
            return SceneGraph.from_dict(data)

