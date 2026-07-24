#python
import json
import os
import traceback

import lx
import modo


TARGET = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\mp_Assemblies\BlockStrip_FromCurve.lxp"
OUTPUT = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\stage2_probe.json"


def serial(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (tuple, list)):
        return [serial(item) for item in value]
    return repr(value)


lx.eval("log.toConsole true")
lx.eval("scene.open {{{}}}".format(TARGET))
scene = modo.Scene()
data = {"target": TARGET, "items": [], "meshes": [], "errors": []}

for item in scene.items():
    item_data = {
        "id": item.id,
        "name": item.name,
        "type": item.type,
        "super_type": item.superType,
        "channels": [],
    }
    for channel in item.iterChannels():
        channel_data = {
            "name": channel.name,
            "type": channel.type,
            "storage_type": channel.storageType,
            "eval_type": channel.evalType,
        }
        try:
            channel_data["value"] = serial(channel.get())
        except Exception as exc:
            channel_data["read_error"] = "{}: {}".format(type(exc).__name__, exc)
        try:
            channel_data["forward_links"] = channel.fwdCount
            channel_data["reverse_links"] = channel.revCount
        except Exception as exc:
            channel_data["link_error"] = "{}: {}".format(type(exc).__name__, exc)
        item_data["channels"].append(channel_data)
    data["items"].append(item_data)

for mesh in scene.items("mesh"):
    mesh_data = {"id": mesh.id, "name": mesh.name, "type": mesh.type}
    try:
        mesh.geometry.setAccessMode("deformed")
        mesh_data.update(
            {
                "vertices": mesh.geometry.numVertices,
                "polygons": mesh.geometry.numPolygons,
                "edges": mesh.geometry.numEdges,
                "bounding_box": serial(mesh.geometry.boundingBox),
            }
        )
    except Exception as exc:
        mesh_data["error"] = "{}: {}".format(type(exc).__name__, exc)
        mesh_data["traceback"] = traceback.format_exc()
    data["meshes"].append(mesh_data)

with open(OUTPUT, "w", encoding="utf-8") as handle:
    json.dump(data, handle, indent=2)

lx.out("STAGE2_PROBE|items={}|meshes={}".format(len(data["items"]), len(data["meshes"])))
lx.eval("scene.close")
