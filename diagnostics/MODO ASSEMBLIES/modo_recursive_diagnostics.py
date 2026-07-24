#python
import json
import os
import time
import traceback

import lx


ROOT = os.path.dirname(os.path.abspath(__file__))
SUMMARY_PATH = os.path.join(ROOT, "modo_recursive_summary.json")
EXTENSIONS = (".lxp", ".lxo")


def marker(kind, path, detail=""):
    safe_detail = str(detail).replace("\r", " ").replace("\n", " ")
    lx.out("SHANTYPUNK_DIAG|{}|{}|{}".format(kind, path, safe_detail))


def close_scene():
    try:
        # Imported assemblies are considered modified scenes. In headless mode,
        # scene.close logs the save prompt and takes the non-saving path.
        lx.eval("scene.close")
        return None
    except Exception as exc:
        return "{}: {}".format(type(exc).__name__, exc)


paths = []
for directory, dirnames, filenames in os.walk(ROOT):
    dirnames.sort(key=str.lower)
    for filename in sorted(filenames, key=str.lower):
        if filename.lower().endswith(EXTENSIONS):
            paths.append(os.path.join(directory, filename))

results = []
started = time.time()
lx.eval("log.toConsole true")
lx.eval("log.toConsoleRolling true")
marker("RUN_BEGIN", ROOT, len(paths))

for index, path in enumerate(paths, 1):
    relative_path = os.path.relpath(path, ROOT)
    record = {
        "index": index,
        "path": relative_path,
        "extension": os.path.splitext(path)[1].lower(),
        "expected_missing_kit": "tropism" in relative_path.lower(),
        "status": "pending",
        "item_count": None,
        "open_seconds": None,
        "error": None,
        "close_error": None,
    }
    marker("FILE_BEGIN", relative_path, "{}/{}".format(index, len(paths)))
    file_started = time.time()
    try:
        lx.eval("scene.open {{{}}}".format(path))
        record["open_seconds"] = round(time.time() - file_started, 3)
        # Querying the complete item graph forces a useful baseline evaluation.
        record["item_count"] = int(lx.eval("query sceneservice item.N ? all"))
        record["status"] = "ok"
        marker("FILE_OK", relative_path, record["item_count"])
    except Exception as exc:
        record["open_seconds"] = round(time.time() - file_started, 3)
        record["status"] = "error"
        record["error"] = "{}: {}".format(type(exc).__name__, exc)
        record["traceback"] = traceback.format_exc()
        marker("FILE_ERROR", relative_path, record["error"])
    finally:
        record["close_error"] = close_scene()
        if record["close_error"]:
            marker("CLOSE_ERROR", relative_path, record["close_error"])
        results.append(record)
        with open(SUMMARY_PATH, "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "root": ROOT,
                    "started_epoch": started,
                    "elapsed_seconds": round(time.time() - started, 3),
                    "total": len(paths),
                    "completed": len(results),
                    "results": results,
                },
                handle,
                indent=2,
            )

marker("RUN_END", ROOT, "completed={}".format(len(results)))
