#python
import json
import os
import re
import time
import traceback

import lx
import modo


ASSEMBLY_ROOT = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\mp_Assemblies"
RESULT_ROOT = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\stage2_results"
SUMMARY_PATH = os.path.join(RESULT_ROOT, "stage2_summary.json")
EXPORT_ROOT = os.path.join(RESULT_ROOT, "evaluated_models")
MANIFEST_PATH = os.path.join(EXPORT_ROOT, "evaluated_export_manifest.json")


def safe_name(value):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._") or "mesh"


def marker(kind, path="", detail=""):
    detail = str(detail).replace("\r", " ").replace("\n", " ")
    lx.out("SHANTYPUNK_EVALOBJ|{}|{}|{}".format(kind, path, detail))


def write_evaluated_obj(scene, output_path):
    vertex_offset = 0
    vertex_total = 0
    face_total = 0
    mesh_total = 0
    errors = []
    with open(output_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("# Evaluated geometry exported by Shantypunk Modo diagnostics\n")
        for mesh in scene.items("mesh"):
            try:
                mesh.geometry.setAccessMode("deformed")
                vertex_count = int(mesh.geometry.numVertices)
                polygon_count = int(mesh.geometry.numPolygons)
                if vertex_count == 0 or polygon_count == 0:
                    continue
                mesh_total += 1
                handle.write("o {}\n".format(safe_name(mesh.name)))
                for vertex in mesh.geometry.vertices:
                    x, y, z = vertex.position
                    handle.write("v {:.9g} {:.9g} {:.9g}\n".format(x, y, z))
                for polygon in mesh.geometry.polygons:
                    indices = [
                        vertex_offset + vertex.index + 1
                        for vertex in polygon.vertices
                    ]
                    if len(indices) >= 3:
                        handle.write("f {}\n".format(" ".join(str(index) for index in indices)))
                        face_total += 1
                vertex_offset += vertex_count
                vertex_total += vertex_count
            except Exception as exc:
                errors.append(
                    {
                        "mesh": mesh.name,
                        "error": "{}: {}".format(type(exc).__name__, exc),
                    }
                )
    return {
        "path": output_path,
        "exists": os.path.exists(output_path),
        "bytes": os.path.getsize(output_path) if os.path.exists(output_path) else None,
        "meshes": mesh_total,
        "vertices": vertex_total,
        "faces": face_total,
        "errors": errors,
    }


def close_scene():
    try:
        lx.eval("scene.close")
        return None
    except Exception as exc:
        return "{}: {}".format(type(exc).__name__, exc)


os.makedirs(EXPORT_ROOT, exist_ok=True)
with open(SUMMARY_PATH, "r", encoding="utf-8") as handle:
    stage2 = json.load(handle)

records = []
started = time.time()
lx.eval("log.toConsole true")
marker("RUN_BEGIN", ASSEMBLY_ROOT, len(stage2["results"]))

for index, source_record in enumerate(stage2["results"], 1):
    relative_path = source_record["path"]
    source_path = os.path.join(ASSEMBLY_ROOT, relative_path)
    stem = safe_name(os.path.splitext(relative_path)[0].replace(os.sep, "__"))
    output_dir = os.path.join(EXPORT_ROOT, stem)
    os.makedirs(output_dir, exist_ok=True)
    record = {
        "index": index,
        "path": relative_path,
        "status": "pending",
        "baseline": None,
        "variant": None,
        "errors": [],
    }
    marker("FILE_BEGIN", relative_path, "{}/{}".format(index, len(stage2["results"])))
    try:
        lx.eval("scene.open {{{}}}".format(source_path))
        scene = modo.Scene()
        record["baseline"] = write_evaluated_obj(
            scene, os.path.join(output_dir, "baseline_evaluated.obj")
        )
        strongest = source_record.get("strongest_response")
        if strongest:
            try:
                controller = scene.item(strongest["item_id"])
                channel = controller.channel(strongest["channel"])
                channel.set(strongest["variant"])
                record["variant_control"] = {
                    "item_id": strongest["item_id"],
                    "item_name": strongest["item_name"],
                    "channel": strongest["channel"],
                    "original": strongest["original"],
                    "variant": strongest["variant"],
                }
                record["variant"] = write_evaluated_obj(
                    modo.Scene(),
                    os.path.join(
                        output_dir,
                        "variant_evaluated__{}__{}.obj".format(
                            safe_name(strongest["item_name"]),
                            safe_name(strongest["channel"]),
                        ),
                    ),
                )
            except Exception as exc:
                record["errors"].append(
                    "Variant export failed: {}: {}".format(type(exc).__name__, exc)
                )
        record["status"] = "ok" if not record["errors"] else "partial"
    except Exception as exc:
        record["status"] = "error"
        record["errors"].append("{}: {}".format(type(exc).__name__, exc))
        record["traceback"] = traceback.format_exc()
    finally:
        record["close_error"] = close_scene()
        records.append(record)
        with open(MANIFEST_PATH, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "source_summary": SUMMARY_PATH,
                    "elapsed_seconds": round(time.time() - started, 3),
                    "total": len(stage2["results"]),
                    "completed": len(records),
                    "records": records,
                },
                handle,
                indent=2,
            )
        marker(
            "FILE_END",
            relative_path,
            "status={} baseline_v={} baseline_f={} variant={}".format(
                record["status"],
                (record["baseline"] or {}).get("vertices"),
                (record["baseline"] or {}).get("faces"),
                bool(record["variant"]),
            ),
        )

marker("RUN_END", ASSEMBLY_ROOT, "completed={}".format(len(records)))
