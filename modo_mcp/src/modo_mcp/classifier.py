from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, asdict
import re
from typing import Iterable

from .models import Edge, Node, SceneGraph


GEOMETRY_TYPES = {
    "mesh", "meshInst", "meshOperation", "curve", "curveGroup",
    "replicator", "pointCloud", "volume",
}
CONTROL_TYPES = {
    "locator", "groupLocator", "assembly", "chanModify", "falloff",
    "deformer", "effector", "transform",
}
STRUCTURAL_NAME = re.compile(
    r"(guide|rail|cage|path|curve|source|driver|skeleton|profile|"
    r"footprint|control|proxy|input|seed|spine)",
    re.IGNORECASE,
)
OUTPUT_NAME = re.compile(
    r"(output|result|final|render|generated|mesh(?:ed)?|geo(?:metry)?)",
    re.IGNORECASE,
)
ORGANIZATIONAL_GRAPHS = {
    "parent", "groups", "itemGroups", "currentGroups", "assemblyItems",
    "channelItems", "schmItem", "localShader", "tool", "xfrmCore",
}


@dataclass(slots=True)
class Classification:
    node_id: str
    name: str
    roles: list[str]
    confidence: float
    scores: dict[str, float]
    evidence: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def _adjacency(edges: Iterable[Edge]):
    forward: dict[str, set[str]] = defaultdict(set)
    reverse: dict[str, set[str]] = defaultdict(set)
    for edge in edges:
        if edge.kind == "hierarchy":
            continue
        if edge.kind == "item" and edge.graph in ORGANIZATIONAL_GRAPHS:
            continue
        forward[edge.source_id].add(edge.target_id)
        reverse[edge.target_id].add(edge.source_id)
    return forward, reverse


def _reachable(start: str, adjacency: dict[str, set[str]], limit: int = 10000) -> set[str]:
    seen: set[str] = set()
    queue = deque([start])
    while queue and len(seen) < limit:
        current = queue.popleft()
        for candidate in adjacency.get(current, ()):
            if candidate not in seen and candidate != start:
                seen.add(candidate)
                queue.append(candidate)
    return seen


def classify_scene(graph: SceneGraph) -> list[Classification]:
    by_id = {node.id: node for node in graph.nodes}
    forward, reverse = _adjacency(graph.edges)
    results: list[Classification] = []

    for node in graph.nodes:
        scores: dict[str, float] = defaultdict(float)
        evidence: list[str] = []
        downstream = _reachable(node.id, forward)
        upstream = _reachable(node.id, reverse)
        downstream_geo = [by_id[item] for item in downstream if item in by_id and by_id[item].type in GEOMETRY_TYPES]
        upstream_geo = [by_id[item] for item in upstream if item in by_id and by_id[item].type in GEOMETRY_TYPES]

        visible = node.viewport_visible is not False
        renderable = node.render_visible is not False
        hidden = node.viewport_visible is False or node.render_visible is False
        outgoing = len(forward.get(node.id, ()))
        incoming = len(reverse.get(node.id, ()))
        is_geometry = node.type in GEOMETRY_TYPES

        if node.type in CONTROL_TYPES:
            scores["control"] += 0.8
            evidence.append("control or assembly item type")

        if is_geometry:
            evidence.append("geometry-bearing item type")
            if visible or renderable:
                scores["display_geometry"] += 0.35
            if outgoing:
                scores["source_geometry"] += 0.35
                evidence.append(f"{outgoing} direct downstream dependency link(s)")
            if downstream_geo:
                scores["source_geometry"] += 0.25
                evidence.append(f"{len(downstream_geo)} downstream geometry item(s)")
            if hidden and downstream_geo:
                scores["skeleton_geometry"] += 0.45
                evidence.append("hidden while driving downstream geometry")
            if node.type in {"curve", "curveGroup"} and downstream_geo:
                scores["skeleton_geometry"] += 0.35
                evidence.append("curve drives evaluated geometry")
            if STRUCTURAL_NAME.search(node.name) and downstream_geo:
                scores["skeleton_geometry"] += 0.2
                evidence.append("structural naming supports guide/source role")
            if incoming and outgoing:
                scores["intermediate_geometry"] += 0.65
                evidence.append("geometry has both upstream and downstream dependencies")
            if not downstream_geo and (incoming or upstream_geo):
                scores["output_geometry"] += 0.6
                evidence.append("terminal geometry in dependency chain")
            if not downstream_geo and visible and renderable:
                scores["output_geometry"] += 0.2
                scores["display_geometry"] += 0.35
                evidence.append("terminal and visible/renderable")
            if OUTPUT_NAME.search(node.name) and not downstream_geo:
                scores["output_geometry"] += 0.2
                evidence.append("output-oriented name supports terminal role")
            if not incoming and not outgoing and hidden:
                scores["orphan"] += 0.55
                evidence.append("hidden geometry has no detected dependencies")

        external_out = any(
            by_id.get(target)
            and set(node.assembly_ids) != set(by_id[target].assembly_ids)
            for target in forward.get(node.id, ())
        )
        external_in = any(
            by_id.get(source)
            and set(node.assembly_ids) != set(by_id[source].assembly_ids)
            for source in reverse.get(node.id, ())
        )
        if external_out:
            scores["assembly_input"] += 0.7
            evidence.append("dependency crosses into an assembly boundary")
        if external_in and not outgoing:
            scores["assembly_output"] += 0.7
            evidence.append("terminal dependency crosses out of an assembly boundary")

        normalized = {role: min(round(score, 3), 1.0) for role, score in scores.items()}
        roles = sorted(
            (role for role, score in normalized.items() if score >= 0.5),
            key=lambda role: (-normalized[role], role),
        )
        if not roles:
            roles = ["unknown"]
            normalized["unknown"] = 0.25
            evidence.append("insufficient graph evidence for a semantic role")

        results.append(
            Classification(
                node_id=node.id,
                name=node.name,
                roles=roles,
                confidence=max(normalized[role] for role in roles),
                scores=normalized,
                evidence=evidence,
            )
        )
    return results


def trace(graph: SceneGraph, node_id: str, direction: str) -> dict:
    by_id = {node.id: node for node in graph.nodes}
    forward, reverse = _adjacency(graph.edges)
    adjacency = forward if direction == "downstream" else reverse
    ids = _reachable(node_id, adjacency)
    return {
        "origin": node_id,
        "direction": direction,
        "nodes": [
            {"id": item, "name": by_id[item].name, "type": by_id[item].type}
            for item in ids if item in by_id
        ],
    }
