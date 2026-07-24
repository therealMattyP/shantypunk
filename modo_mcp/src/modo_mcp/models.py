from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class Channel:
    name: str
    value: Any = None
    storage_type: str | None = None
    forward_links: int = 0
    reverse_links: int = 0


@dataclass(slots=True)
class Node:
    id: str
    name: str
    type: str
    parent_id: str | None = None
    assembly_ids: list[str] = field(default_factory=list)
    channels: list[Channel] = field(default_factory=list)
    viewport_visible: bool | None = None
    render_visible: bool | None = None
    enabled: bool | None = None
    geometry: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Edge:
    source_id: str
    target_id: str
    kind: str
    source_channel: str | None = None
    target_channel: str | None = None
    graph: str | None = None


@dataclass(slots=True)
class SceneGraph:
    scene_name: str
    scene_path: str | None
    nodes: list[Node]
    edges: list[Edge]
    warnings: list[str] = field(default_factory=list)
    source: str = "modo"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SceneGraph":
        nodes = []
        for source in data.get("nodes", []):
            raw = dict(source)
            channels = [Channel(**channel) for channel in raw.pop("channels", [])]
            nodes.append(Node(channels=channels, **raw))
        return cls(
            scene_name=data.get("scene_name", "Untitled"),
            scene_path=data.get("scene_path"),
            nodes=nodes,
            edges=[Edge(**edge) for edge in data.get("edges", [])],
            warnings=list(data.get("warnings", [])),
            source=data.get("source", "modo"),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
