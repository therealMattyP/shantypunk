#python
import json
import os
import time
import traceback

import lx
import modo


SOURCE_ROOT = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\mp_Assemblies"
OUTPUT = r"D:\Documents\GitHub\shantypunk\diagnostics\MODO ASSEMBLIES\stage2_results\stage2_exposed_channels.json"
CONTROL_ITEM_TYPES = {"locator", "groupLocator", "assembly"}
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


def value_for_json(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (tuple, list)):
        return [value_for_json(item) for item in value]
    return repr(value)


def close_scene():
    try:
        lx.eval("scene.close")
        return None
    except Exception as exc:
        return "{}: {}".format(type(exc).__name__, exc)


paths = []
for directory, dirnames, filenames in os.walk(SOURCE_ROOT):
    dirnames.sort(key=str.lower)
    for filename in sorted(filenames, key=str.lower):
        if filename.lower().endswith(".lxp"):
            paths.append(os.path.join(directory, filename))

started = time.time()
records = []
lx.eval("log.toConsole true")
lx.out("SHANTYPUNK_CHANNELS|RUN_BEGIN|{}".format(len(paths)))

for index, path in enumerate(paths, 1):
    relative_path = os.path.relpath(path, SOURCE_ROOT)
    record = {
        "index": index,
        "path": relative_path,
        "status": "pending",
        "controller_items": [],
        "errors": [],
    }
    try:
        lx.eval("scene.open {{{}}}".format(path))
        scene = modo.Scene()
        for item in scene.items():
            if item.type not in CONTROL_ITEM_TYPES:
                continue
            item_record = {
                "id": item.id,
                "name": item.name,
                "type": item.type,
                "input_channels": [],
            }
            for channel in item.iterChannels():
                if channel.name.lower() in STANDARD_CHANNELS:
                    continue
                try:
                    forward = int(channel.fwdCount)
                    reverse = int(channel.revCount)
                    if forward <= 0 or reverse != 0:
                        continue
                    channel_record = {
                        "name": channel.name,
                        "channel_type": int(channel.type),
                        "storage_type": channel.storageType,
                        "eval_type": channel.evalType,
                        "forward_links": forward,
                        "reverse_links": reverse,
                    }
                    try:
                        channel_record["value"] = value_for_json(channel.get())
                    except Exception as exc:
                        channel_record["read_error"] = "{}: {}".format(
                            type(exc).__name__, exc
                        )
                    item_record["input_channels"].append(channel_record)
                except Exception:
                    continue
            if item_record["input_channels"]:
                record["controller_items"].append(item_record)
        record["exposed_channel_count"] = sum(
            len(item["input_channels"]) for item in record["controller_items"]
        )
        record["status"] = "ok"
    except Exception as exc:
        record["status"] = "error"
        record["errors"].append("{}: {}".format(type(exc).__name__, exc))
        record["traceback"] = traceback.format_exc()
    finally:
        record["close_error"] = close_scene()
        records.append(record)
        with open(OUTPUT, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "source_root": SOURCE_ROOT,
                    "elapsed_seconds": round(time.time() - started, 3),
                    "total": len(paths),
                    "completed": len(records),
                    "records": records,
                },
                handle,
                indent=2,
            )
        lx.out(
            "SHANTYPUNK_CHANNELS|FILE_END|{}|status={}|channels={}".format(
                relative_path, record["status"], record.get("exposed_channel_count")
            )
        )

lx.out("SHANTYPUNK_CHANNELS|RUN_END|{}".format(len(records)))
