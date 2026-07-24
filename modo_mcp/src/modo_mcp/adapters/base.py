from __future__ import annotations

from typing import Protocol

from ..models import SceneGraph


class ModoAdapter(Protocol):
    def snapshot(self, scene_path: str | None = None) -> SceneGraph: ...
    def status(self) -> dict: ...

