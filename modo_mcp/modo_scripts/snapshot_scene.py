#python
"""Extract a conservative, read-only scene dependency snapshot inside Modo."""

import json
import os
import traceback

import lx
import modo


STANDARD_VISIBILITY = ("visible", "render", "enable")
ASSEMBLY_TYPES = {"assembly", "group", "groupLocator"}
CHANNEL_GRAPH_NAMES = (
    getattr(lx.symbol, "sGRAPH_CHANLINKS", None),
    "chanLinks",
)


def json_value(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (tuple, list)):
        return [json_value(item) for item in value]
    return repr(value)


def request_path():
    try:
        args = list(lx.args())
    except Exception:
        args = []
    if args:
        candidate = args[0].strip("{}")
        if os.path.isfile(candidate):
            return candidate
    return None


def output_path():
    request = request_path()
    if request:
        with open(request, "r", encoding="utf-8") as handle:
            return json.load(handle)["output"]
    value = os.environ.get("MODO_MCP_OUTPUT")
    if not value:
        raise RuntimeError("MODO_MCP_OUTPUT or a request JSON argument is required")
    return value


def safe_channel(channel):
    result = {
        "name": channel.name,
        "storage_type": str(channel.storageType),
        "forward_links": int(channel.fwdCount),
        "reverse_links": int(channel.revCount),
    }
    try:
        result["value"] = json_value(channel.get())
    except Exception as exc:
        result["value_error"] = "{}: {}".format(type(exc).__name__, exc)
    return result


def channel_bool(item, name):
    try:
        value = item.channel(name).get()
    except Exception:
        return None
    if isinstance(value, str):
        lowered = value.casefold()
        if lowered in {"off", "false", "0", "none"}:
            return False
        if lowered in {"on", "true", "1", "default"}:
            return True
    try:
        return bool(int(value))
    except Exception:
        return bool(value)


def parent_of(item):
    try:
        parent = item.parent
    except Exception:
        return None
    if parent is None:
        return None
    try:
        return parent.id
    except Exception:
        return None


def assembly_chain(item, by_id):
    chain = []
    parent_id = parent_of(item)
    visited = set()
    while parent_id and parent_id not in visited:
        visited.add(parent_id)
        parent = by_id.get(parent_id)
        if parent is None:
            break
        if parent.type in ASSEMBLY_TYPES:
            chain.append(parent.id)
        parent_id = parent_of(parent)
    return chain


def geometry_metrics(item):
    if item.type != "mesh":
        return {}
    try:
        item.geometry.setAccessMode("deformed")
        return {
            "access_mode": "deformed",
            "vertices": int(item.geometry.numVertices),
            "edges": int(item.geometry.numEdges),
            "polygons": int(item.geometry.numPolygons),
        }
    except Exception as exc:
        return {"error": "{}: {}".format(type(exc).__name__, exc)}


def channel_edges(scene, items, warnings):
    low_scene = getattr(scene, "scene", None)
    if low_scene is None:
        warnings.append("TD SDK scene did not expose its low-level scene object")
        return []
    graph = None
    for name in CHANNEL_GRAPH_NAMES:
        if not name:
            continue
        try:
            graph = lx.object.ChannelGraph(low_scene.GraphLookup(name))
            if graph.test():
                break
        except Exception:
            graph = None
    if graph is None:
        warnings.append("Modo channel-link graph was unavailable; hierarchy remains available")
        return []

    edges = []
    seen = set()
    for item in items:
        internal = getattr(item, "internalItem", None)
        if internal is None:
            continue
        for channel in item.iterChannels():
            try:
                count = graph.FwdCount(internal, channel.index)
            except Exception:
                continue
            for index in range(count):
                try:
                    target, target_index = graph.FwdByIndex(internal, channel.index, index)
                    target_id = target.Ident()
                    target_name = target.ChannelName(target_index)
                    key = (item.id, channel.name, target_id, target_name)
                    if key in seen:
                        continue
                    seen.add(key)
                    edges.append(
                        {
                            "source_id": item.id,
                            "target_id": target_id,
                            "kind": "channel",
                            "source_channel": channel.name,
                            "target_channel": target_name,
                            "graph": "chanLinks",
                        }
                    )
                except Exception:
                    continue
    return edges


def item_graph_edges(scene, items, warnings):
    low_scene = getattr(scene, "scene", None)
    if low_scene is None:
        return []
    graph_names = []
    try:
        for index in range(low_scene.GraphCount()):
            scene_graph = lx.object.SceneGraph(low_scene.GraphByIndex(index))
            name = scene_graph.Name()
            if name and name not in graph_names:
                graph_names.append(name)
    except Exception as exc:
        warnings.append("Could not enumerate item graphs: {}: {}".format(
            type(exc).__name__, exc
        ))
        return []

    edges = []
    seen = set()
    for graph_name in graph_names:
        if graph_name in {"chanLinks", getattr(lx.symbol, "sGRAPH_CHANLINKS", "")}:
            continue
        try:
            graph = lx.object.ItemGraph(low_scene.GraphLookup(graph_name))
            if not graph.test():
                continue
        except Exception:
            continue
        for item in items:
            internal = getattr(item, "internalItem", None)
            if internal is None:
                continue
            try:
                count = graph.FwdCount(internal)
            except Exception:
                continue
            for index in range(count):
                try:
                    target = graph.FwdByIndex(internal, index)
                    target_id = target.Ident()
                    key = (item.id, target_id, graph_name)
                    if key in seen:
                        continue
                    seen.add(key)
                    edges.append(
                        {
                            "source_id": item.id,
                            "target_id": target_id,
                            "kind": "item",
                            "graph": graph_name,
                        }
                    )
                except Exception:
                    continue
    return edges


def main():
    destination = output_path()
    scene_path = os.environ.get("MODO_MCP_SCENE")
    warnings = []
    try:
        if scene_path:
            lx.eval("scene.open {{{}}}".format(scene_path))
        scene = modo.Scene()
        items = list(scene.items())
        by_id = {item.id: item for item in items}
        nodes = []
        edges = []
        for item in items:
            parent_id = parent_of(item)
            if parent_id:
                edges.append(
                    {
                        "source_id": parent_id,
                        "target_id": item.id,
                        "kind": "hierarchy",
                        "graph": "parent",
                    }
                )
            channels = []
            for channel in item.iterChannels():
                try:
                    if channel.fwdCount or channel.revCount or channel.name in STANDARD_VISIBILITY:
                        channels.append(safe_channel(channel))
                except Exception:
                    continue
            nodes.append(
                {
                    "id": item.id,
                    "name": item.name,
                    "type": item.type,
                    "parent_id": parent_id,
                    "assembly_ids": assembly_chain(item, by_id),
                    "channels": channels,
                    "viewport_visible": channel_bool(item, "visible"),
                    "render_visible": channel_bool(item, "render"),
                    "enabled": channel_bool(item, "enable"),
                    "geometry": geometry_metrics(item),
                    "metadata": {},
                }
            )
        edges.extend(channel_edges(scene, items, warnings))
        edges.extend(item_graph_edges(scene, items, warnings))
        node_by_id = {node["id"]: node for node in nodes}
        for edge in edges:
            if edge.get("graph") != "assemblyItems":
                continue
            source = node_by_id.get(edge["source_id"])
            target = node_by_id.get(edge["target_id"])
            if source and source["type"] in ASSEMBLY_TYPES and target:
                if source["id"] not in target["assembly_ids"]:
                    target["assembly_ids"].append(source["id"])
            elif target and target["type"] in ASSEMBLY_TYPES and source:
                if target["id"] not in source["assembly_ids"]:
                    source["assembly_ids"].append(target["id"])
        try:
            current_path = lx.eval("query sceneservice scene.file ? current")
        except Exception:
            current_path = scene_path
        payload = {
            "scene_name": getattr(scene, "name", "Untitled"),
            "scene_path": current_path or scene_path,
            "nodes": nodes,
            "edges": edges,
            "warnings": warnings,
        }
    except Exception as exc:
        payload = {
            "scene_name": "error",
            "scene_path": scene_path,
            "nodes": [],
            "edges": [],
            "warnings": [
                "{}: {}".format(type(exc).__name__, exc),
                traceback.format_exc(),
            ],
        }
    with open(destination, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    lx.out("MODO_MCP|SNAPSHOT|{}|nodes={}|edges={}".format(
        destination, len(payload["nodes"]), len(payload["edges"])
    ))


main()
