#python
import json
import os
import traceback

import lx
import modo


TARGET = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\mp_Assemblies\BlockStrip_FromCurve.lxp"
OUTPUT_DIR = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\stage2_results\probe"
RESULT_PATH = os.path.join(OUTPUT_DIR, "mutation_probe.json")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def mesh_metrics(scene):
    output = []
    for mesh in scene.items("mesh"):
        row = {"id": mesh.id, "name": mesh.name}
        try:
            mesh.geometry.setAccessMode("deformed")
            row.update(
                {
                    "vertices": mesh.geometry.numVertices,
                    "polygons": mesh.geometry.numPolygons,
                    "edges": mesh.geometry.numEdges,
                    "bounding_box": [list(v) for v in mesh.geometry.boundingBox],
                }
            )
        except Exception as exc:
            row["error"] = "{}: {}".format(type(exc).__name__, exc)
            row["traceback"] = traceback.format_exc()
        output.append(row)
    return output


lx.eval("log.toConsole true")
lx.eval("scene.open {{{}}}".format(TARGET))
scene = modo.Scene()
controller = scene.item("blockStrip_Controller")
channel = controller.channel("BlockLength")
original = channel.get()
result = {"target": TARGET, "channel": "BlockLength", "original": original}

result["baseline"] = mesh_metrics(scene)
baseline_obj = os.path.join(OUTPUT_DIR, "baseline.obj")
try:
    lx.eval("scene.saveAs {{{}}} obj true".format(baseline_obj))
    result["baseline_export"] = {"path": baseline_obj, "exists": os.path.exists(baseline_obj)}
except Exception as exc:
    result["baseline_export"] = {"error": "{}: {}".format(type(exc).__name__, exc)}

variant = original * 1.25
channel.set(variant)
result["variant"] = variant
result["changed"] = mesh_metrics(scene)
changed_obj = os.path.join(OUTPUT_DIR, "BlockLength_125pct.obj")
try:
    lx.eval("scene.saveAs {{{}}} obj true".format(changed_obj))
    result["changed_export"] = {"path": changed_obj, "exists": os.path.exists(changed_obj)}
except Exception as exc:
    result["changed_export"] = {"error": "{}: {}".format(type(exc).__name__, exc)}

channel.set(original)
result["restored"] = mesh_metrics(scene)
with open(RESULT_PATH, "w", encoding="utf-8") as handle:
    json.dump(result, handle, indent=2)

lx.out("STAGE2_MUTATION_PROBE|original={}|variant={}".format(original, variant))
lx.eval("scene.close")
