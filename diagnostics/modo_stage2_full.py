#python
import json
import math
import os
import re
import time
import traceback

import lx
import modo


SOURCE_ROOT = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\mp_Assemblies"
RESULT_ROOT = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\stage2_results"
MODEL_ROOT = os.path.join(RESULT_ROOT, "models")
RECORD_ROOT = os.path.join(RESULT_ROOT, "assemblies")
SUMMARY_PATH = os.path.join(RESULT_ROOT, "stage2_summary.json")

HARNESS_VERSION = 2
MAX_CONTROLS_PER_ASSEMBLY = 48
MUTATION_SCALE = 1.25
EXTENSION = ".lxp"

MUTATION_HAZARD_FILES = {
    "stairs_piranesi01_main.lxp",
}

RECHECK_FILES = set()

STANDARD_CHANNELS = {
    "pos", "pos.x", "pos.y", "pos.z",
    "rot", "rot.x", "rot.y", "rot.z",
    "scl", "scl.x", "scl.y", "scl.z",
    "pivot", "pivot.x", "pivot.y", "pivot.z",
    "pivotrot", "pivotrot.x", "pivotrot.y", "pivotrot.z",
    "shear", "shear.x", "shear.y", "shear.z",
    "worldmatrix", "localmatrix", "wposmatrix", "wrotmatrix", "wsclmatrix",
    "enable", "visible", "select", "lock", "display", "render",
}

SKIP_ITEM_TYPES = {
    "translation", "rotation", "scale",
    "scene", "polyRender", "environment", "envMaterial",
    "mask", "shaderFolder", "defaultShader",
}

CONTROL_ITEM_TYPES = {"locator", "groupLocator", "assembly"}


def safe_name(value):
    value = re.sub(r"[^A-Za-z0-9._-]+", "_", value)
    return value.strip("._") or "assembly"


def marker(kind, path="", detail=""):
    detail = str(detail).replace("\r", " ").replace("\n", " ")
    lx.out("SHANTYPUNK_STAGE2|{}|{}|{}".format(kind, path, detail))


def json_value(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        if isinstance(value, float) and not math.isfinite(value):
            return repr(value)
        return value
    if isinstance(value, (tuple, list)):
        return [json_value(item) for item in value]
    return repr(value)


def find_scene_savers():
    host = lx.service.Host()
    guid = lx.service.GUID()
    scene_class = guid.ClassName(guid.Translate(lx.symbol.a_SCENE))
    output = []
    for index in range(host.NumServers(lx.symbol.a_SAVER)):
        factory = host.ServerByIndex(lx.symbol.a_SAVER, index)
        try:
            if guid.ClassName(factory.InfoTag(lx.symbol.sSAV_OUTCLASS)) != scene_class:
                continue
            output.append(
                {
                    "name": factory.Name(),
                    "user_name": factory.UserName(),
                    "extension": factory.InfoTag(lx.symbol.sSAV_DOSTYPE),
                }
            )
        except Exception:
            continue
    return output


def find_obj_saver(savers):
    for saver in savers:
        extension = str(saver.get("extension", "")).lower().lstrip(".")
        if extension == "obj":
            return saver
    for saver in savers:
        text = "{} {}".format(saver.get("name", ""), saver.get("user_name", "")).lower()
        if "wavefront" in text or text.strip() == "obj":
            return saver
    return None


def mesh_metrics(scene):
    rows = []
    totals = {"mesh_count": 0, "vertices": 0, "polygons": 0, "edges": 0}
    bbox_min = [None, None, None]
    bbox_max = [None, None, None]
    for mesh in scene.items("mesh"):
        row = {"id": mesh.id, "name": mesh.name}
        try:
            mesh.geometry.setAccessMode("deformed")
            bounds = [list(point) for point in mesh.geometry.boundingBox]
            row.update(
                {
                    "vertices": int(mesh.geometry.numVertices),
                    "polygons": int(mesh.geometry.numPolygons),
                    "edges": int(mesh.geometry.numEdges),
                    "bounding_box": bounds,
                }
            )
            totals["mesh_count"] += 1
            totals["vertices"] += row["vertices"]
            totals["polygons"] += row["polygons"]
            totals["edges"] += row["edges"]
            for axis in range(3):
                low = float(bounds[0][axis])
                high = float(bounds[1][axis])
                bbox_min[axis] = low if bbox_min[axis] is None else min(bbox_min[axis], low)
                bbox_max[axis] = high if bbox_max[axis] is None else max(bbox_max[axis], high)
        except Exception as exc:
            row["error"] = "{}: {}".format(type(exc).__name__, exc)
        rows.append(row)
    totals["bounding_box"] = [bbox_min, bbox_max] if totals["mesh_count"] else None
    return {"totals": totals, "meshes": rows}


def metric_signature(metrics):
    totals = metrics["totals"]
    bounds = totals["bounding_box"]
    rounded_bounds = None
    if bounds:
        rounded_bounds = [
            [round(float(value), 7) for value in bounds[0]],
            [round(float(value), 7) for value in bounds[1]],
        ]
    return (
        totals["mesh_count"],
        totals["vertices"],
        totals["polygons"],
        totals["edges"],
        rounded_bounds,
    )


def response_score(baseline, changed):
    before = baseline["totals"]
    after = changed["totals"]
    score = (
        abs(after["vertices"] - before["vertices"])
        + abs(after["polygons"] - before["polygons"])
        + abs(after["edges"] - before["edges"])
    )
    if before["bounding_box"] and after["bounding_box"]:
        for corner in range(2):
            for axis in range(3):
                score += abs(
                    float(after["bounding_box"][corner][axis])
                    - float(before["bounding_box"][corner][axis])
                )
    return float(score)


def type_histogram(items):
    counts = {}
    for item in items:
        counts[item.type] = counts.get(item.type, 0) + 1
    return dict(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0].lower())))


def candidate_controls(scene):
    controls = []
    for item in scene.items():
        if item.type not in CONTROL_ITEM_TYPES:
            continue
        for channel in item.iterChannels():
            if channel.name.lower() in STANDARD_CHANNELS:
                continue
            if channel.type not in (lx.symbol.i_TYPE_INTEGER, lx.symbol.i_TYPE_FLOAT):
                continue
            try:
                forward = int(channel.fwdCount)
                reverse = int(channel.revCount)
                if forward <= 0 or reverse != 0:
                    continue
                value = channel.get()
                if not isinstance(value, (bool, int, float)):
                    continue
                controls.append(
                    {
                        "_channel": channel,
                        "item_id": item.id,
                        "item_name": item.name,
                        "item_type": item.type,
                        "channel": channel.name,
                        "user_name": channel.name,
                        "channel_type": int(channel.type),
                        "storage_type": channel.storageType,
                        "eval_type": channel.evalType,
                        "original": json_value(value),
                        "forward_links": forward,
                        "reverse_links": reverse,
                    }
                )
            except Exception:
                continue
    controls.sort(
        key=lambda control: (
            control["item_name"].lower(),
            control["channel"].lower(),
        )
    )
    return controls[:MAX_CONTROLS_PER_ASSEMBLY]


def mutation_value(control):
    value = control["original"]
    storage = str(control.get("storage_type") or "").lower()
    if control["channel_type"] == lx.symbol.i_TYPE_INTEGER:
        if isinstance(value, bool) or storage == "boolean" or value in (0, 1):
            return 0 if bool(value) else 1
        value = int(value)
        return value + 1 if value >= 0 else value - 1
    value = float(value)
    if abs(value) > 1.0e-8:
        return value * MUTATION_SCALE
    if storage == "angle":
        return math.radians(5.0)
    if storage == "percent":
        return 0.1
    if storage == "distance":
        return 0.1
    return 0.1


def public_control(control):
    return {key: value for key, value in control.items() if not key.startswith("_")}


def export_scene(path, saver):
    if not saver:
        return {"status": "skipped", "reason": "No OBJ scene saver was discovered."}
    if os.path.exists(path):
        return {
            "status": "ok",
            "path": path,
            "saver": saver,
            "exists": True,
            "bytes": os.path.getsize(path),
            "cached": True,
        }
    try:
        lx.eval("scene.saveAs {{{}}} {} true".format(path, saver["name"]))
        exists = os.path.exists(path)
        return {
            "status": "ok" if exists else "missing",
            "path": path,
            "saver": saver,
            "exists": exists,
            "bytes": os.path.getsize(path) if exists else None,
        }
    except Exception as exc:
        return {
            "status": "error",
            "path": path,
            "saver": saver,
            "error": "{}: {}".format(type(exc).__name__, exc),
        }


def close_scene():
    try:
        lx.eval("scene.close")
        return None
    except Exception as exc:
        return "{}: {}".format(type(exc).__name__, exc)


os.makedirs(MODEL_ROOT, exist_ok=True)
os.makedirs(RECORD_ROOT, exist_ok=True)
lx.eval("log.toConsole true")
lx.eval("log.toConsoleRolling true")

paths = []
for directory, dirnames, filenames in os.walk(SOURCE_ROOT):
    dirnames.sort(key=str.lower)
    for filename in sorted(filenames, key=str.lower):
        if filename.lower().endswith(EXTENSION):
            paths.append(os.path.join(directory, filename))

savers = find_scene_savers()
obj_saver = find_obj_saver(savers)
run_started = time.time()
results = []
marker("RUN_BEGIN", SOURCE_ROOT, "files={} obj_saver={}".format(len(paths), obj_saver))

for file_index, path in enumerate(paths, 1):
    relative_path = os.path.relpath(path, SOURCE_ROOT)
    stem = safe_name(os.path.splitext(relative_path)[0].replace(os.sep, "__"))
    record_path = os.path.join(RECORD_ROOT, stem + ".json")
    if os.path.exists(record_path):
        try:
            with open(record_path, "r", encoding="utf-8") as handle:
                cached_record = json.load(handle)
            if (
                cached_record.get("harness_version") == HARNESS_VERSION
                and cached_record.get("status") == "ok"
                and os.path.basename(path).lower() not in RECHECK_FILES
            ):
                results.append(cached_record)
                marker("FILE_SKIP", relative_path, "cached")
                continue
        except Exception:
            pass
    file_started = time.time()
    record = {
        "harness_version": HARNESS_VERSION,
        "index": file_index,
        "path": relative_path,
        "expected_missing_kit": "tropism" in relative_path.lower(),
        "status": "pending",
        "errors": [],
        "warnings": [],
        "mutations": [],
    }
    marker("FILE_BEGIN", relative_path, "{}/{}".format(file_index, len(paths)))
    try:
        lx.eval("scene.open {{{}}}".format(path))
        scene = modo.Scene()
        items = scene.items()
        record["item_count"] = len(items)
        record["item_types"] = type_histogram(items)
        record["baseline"] = mesh_metrics(scene)

        controls = candidate_controls(scene)
        record["candidate_control_count"] = len(controls)
        record["controls"] = [public_control(control) for control in controls]
        test_controls = controls
        if os.path.basename(path).lower() in MUTATION_HAZARD_FILES:
            test_controls = []
            record["mutation_skipped"] = (
                "Prior bounded mutation caused runaway evaluation (>28 GB working set)."
            )

        model_dir = os.path.join(MODEL_ROOT, stem)
        os.makedirs(model_dir, exist_ok=True)
        baseline_obj = os.path.join(model_dir, "baseline_v2.obj")
        record["baseline_export"] = export_scene(baseline_obj, obj_saver)
        record["baseline_before_export"] = record["baseline"]
        record["baseline"] = mesh_metrics(modo.Scene())
        baseline_signature = metric_signature(record["baseline"])

        strongest = None
        for control_index, control in enumerate(test_controls, 1):
            mutation = public_control(control)
            mutation["index"] = control_index
            mutation["variant"] = json_value(mutation_value(control))
            channel = control["_channel"]
            try:
                channel.set(mutation["variant"])
                changed = mesh_metrics(modo.Scene())
                mutation["metrics"] = changed["totals"]
                mutation["responded"] = metric_signature(changed) != baseline_signature
                mutation["response_score"] = response_score(record["baseline"], changed)
                if mutation["responded"] and (
                    strongest is None
                    or mutation["response_score"] > strongest["response_score"]
                ):
                    strongest = mutation
            except Exception as exc:
                mutation["status"] = "error"
                mutation["error"] = "{}: {}".format(type(exc).__name__, exc)
            finally:
                try:
                    channel.set(control["original"])
                    restored = mesh_metrics(modo.Scene())
                    mutation["restored"] = metric_signature(restored) == baseline_signature
                    if not mutation["restored"]:
                        mutation["restore_warning"] = "Baseline metric signature was not reproduced."
                except Exception as exc:
                    mutation["restored"] = False
                    mutation["restore_error"] = "{}: {}".format(type(exc).__name__, exc)
            record["mutations"].append(mutation)

        record["responsive_control_count"] = len(
            [mutation for mutation in record["mutations"] if mutation.get("responded")]
        )
        record["mutation_error_count"] = len(
            [mutation for mutation in record["mutations"] if mutation.get("status") == "error"]
        )
        record["restore_failure_count"] = len(
            [mutation for mutation in record["mutations"] if not mutation.get("restored", False)]
        )

        if strongest:
            record["strongest_response"] = {
                key: value for key, value in strongest.items() if key != "metrics"
            }
            matched_control = None
            for control in controls:
                if (
                    control["item_id"] == strongest["item_id"]
                    and control["channel"] == strongest["channel"]
                ):
                    matched_control = control
                    break
            if matched_control:
                try:
                    matched_control["_channel"].set(strongest["variant"])
                    variant_obj = os.path.join(
                        model_dir,
                        "variant_v2__{}__{}.obj".format(
                            safe_name(strongest["item_name"]),
                            safe_name(strongest["channel"]),
                        ),
                    )
                    record["variant_export"] = export_scene(variant_obj, obj_saver)
                except Exception as exc:
                    record["variant_export"] = {
                        "status": "error",
                        "error": "{}: {}".format(type(exc).__name__, exc),
                    }
                finally:
                    try:
                        matched_control["_channel"].set(matched_control["original"])
                    except Exception as exc:
                        record["warnings"].append(
                            "Final variant restore failed: {}: {}".format(
                                type(exc).__name__, exc
                            )
                        )
        else:
            record["variant_export"] = {
                "status": "skipped",
                "reason": "No tested control changed aggregate mesh metrics.",
            }
        record["status"] = "ok"
    except Exception as exc:
        record["status"] = "error"
        record["errors"].append("{}: {}".format(type(exc).__name__, exc))
        record["traceback"] = traceback.format_exc()
        marker("FILE_ERROR", relative_path, record["errors"][-1])
    finally:
        record["close_error"] = close_scene()
        record["elapsed_seconds"] = round(time.time() - file_started, 3)
        results.append(record)
        with open(record_path, "w", encoding="utf-8") as handle:
            json.dump(record, handle, indent=2)
        summary = {
            "source_root": SOURCE_ROOT,
            "result_root": RESULT_ROOT,
            "started_epoch": run_started,
            "elapsed_seconds": round(time.time() - run_started, 3),
            "total": len(paths),
            "completed": len(results),
            "obj_saver": obj_saver,
            "available_scene_savers": savers,
            "results": results,
        }
        with open(SUMMARY_PATH, "w", encoding="utf-8") as handle:
            json.dump(summary, handle, indent=2)
        marker(
            "FILE_END",
            relative_path,
            "status={} controls={} responsive={}".format(
                record["status"],
                record.get("candidate_control_count"),
                record.get("responsive_control_count"),
            ),
        )

summary = {
    "source_root": SOURCE_ROOT,
    "result_root": RESULT_ROOT,
    "started_epoch": run_started,
    "elapsed_seconds": round(time.time() - run_started, 3),
    "total": len(paths),
    "completed": len(results),
    "obj_saver": obj_saver,
    "available_scene_savers": savers,
    "results": results,
}
with open(SUMMARY_PATH, "w", encoding="utf-8") as handle:
    json.dump(summary, handle, indent=2)
marker("RUN_END", SOURCE_ROOT, "completed={}".format(len(results)))
