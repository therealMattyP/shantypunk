from __future__ import annotations

import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .adapters.headless import HeadlessModoAdapter
from .adapters.live import LiveModoAdapter
from .classifier import classify_scene, trace


ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "modo_scripts" / "snapshot_scene.py"
MODO_CL = os.environ.get(
    "MODO_CL_PATH",
    r"C:\Program Files\Modo16.1v9\modo\modo_cl.exe",
)
LIVE_HOST = os.environ.get("MODO_LIVE_HOST", "127.0.0.1")
LIVE_PORT = int(os.environ.get("MODO_LIVE_PORT", "12357"))

mcp = FastMCP("Modo Graph")
headless = HeadlessModoAdapter(MODO_CL, str(PROBE))
live = LiveModoAdapter(LIVE_HOST, LIVE_PORT, str(PROBE))


def _adapter(mode: str):
    if mode == "headless":
        return headless
    if mode == "live":
        return live
    raise ValueError("mode must be 'headless' or 'live'")


@mcp.tool()
def modo_status() -> dict:
    """Report availability of both Modo transports."""
    return {"headless": headless.status(), "live": live.status()}


@mcp.tool()
def get_scene_inventory(mode: str = "live", scene_path: str | None = None) -> dict:
    """Return a structured inventory of the active or specified Modo scene."""
    return _adapter(mode).snapshot(scene_path).to_dict()


@mcp.tool()
def classify_geometry_roles(mode: str = "live", scene_path: str | None = None) -> dict:
    """Classify controls, assembly inputs, skeletons, intermediates, and outputs."""
    graph = _adapter(mode).snapshot(scene_path)
    return {
        "scene": graph.scene_name,
        "source": graph.source,
        "classifications": [item.to_dict() for item in classify_scene(graph)],
        "warnings": graph.warnings,
    }


@mcp.tool()
def analyze_assembly(
    assembly_name: str,
    mode: str = "live",
    scene_path: str | None = None,
) -> dict:
    """Analyze nodes belonging to an assembly and explain their inferred roles."""
    graph = _adapter(mode).snapshot(scene_path)
    assemblies = [
        node for node in graph.nodes
        if node.type == "assembly" and node.name.casefold() == assembly_name.casefold()
    ]
    if not assemblies:
        raise ValueError(f"Assembly not found: {assembly_name}")
    ids = {assembly.id for assembly in assemblies}
    members = [
        node for node in graph.nodes
        if ids.intersection(node.assembly_ids) or node.id in ids
    ]
    member_ids = {node.id for node in members}
    classifications = {
        item.node_id: item.to_dict() for item in classify_scene(graph)
        if item.node_id in member_ids
    }
    return {
        "assemblies": [{"id": node.id, "name": node.name} for node in assemblies],
        "members": [
            {
                "id": node.id,
                "name": node.name,
                "type": node.type,
                "classification": classifications.get(node.id),
            }
            for node in members
        ],
        "boundary_edges": [
            edge for edge in graph.to_dict()["edges"]
            if (edge["source_id"] in member_ids) != (edge["target_id"] in member_ids)
        ],
    }


@mcp.tool()
def trace_item(
    item_id: str,
    direction: str = "downstream",
    mode: str = "live",
    scene_path: str | None = None,
) -> dict:
    """Trace upstream or downstream dependencies for a Modo item ID."""
    if direction not in {"upstream", "downstream"}:
        raise ValueError("direction must be upstream or downstream")
    return trace(_adapter(mode).snapshot(scene_path), item_id, direction)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
