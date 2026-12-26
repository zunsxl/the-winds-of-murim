"""Runs inside Unreal: executes the surface steps named by run.py. Swatches keep the editor ticking until they finish.

With SJS_HOLD the session stays open that many idle seconds and runs further step lists written to
Saved/Crossings/surface.cmd ("materials,swatches states=rain views=wall"), so a shader fix does not queue again.
"""
import importlib
import os
import sys
import time
import traceback
from pathlib import Path

import unreal as ue

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT)]
STEPS = {"import": "import_textures", "materials": "build_materials", "swatches": "swatches", "shelter": "shelter", "city": "city_shots"}
CMD = ROOT / "Saved/Crossings/surface.cmd"


def steps(names):
    """Generator: yields once per editor tick while a step needs ticks."""
    for name in names:
        ue.log(f"[SJS] step {name}")
        for key in [k for k in sys.modules if k.startswith("tools.shuangjin.surface.")]:
            del sys.modules[key]
        try:
            run = importlib.import_module("tools.shuangjin.surface." + STEPS[name]).main()
            if run is not None:
                yield from run
        except Exception:
            ue.log_error(f"[SJS] step failed: {name}\n" + traceback.format_exc())
            return
        ue.log(f"[SJS] step {name} finished")
    ue.log("[SJS] SESSION COMPLETE")


def session():
    CMD.unlink(missing_ok=True)
    yield from steps(os.environ["SJS_STEPS"].split(","))
    hold = float(os.environ.get("SJS_HOLD") or 0)
    last = time.monotonic()
    while time.monotonic() - last < hold:
        if CMD.is_file():
            words = CMD.read_text(encoding="utf-8").split()
            CMD.unlink()
            for key in ("states", "views", "only"):
                os.environ["SJS_" + key.upper()] = next((w.split("=")[1] for w in words if w.startswith(key + "=")), "")
            if words[0] == "quit":
                return
            yield from steps(words[0].split(","))
            last = time.monotonic()
        yield


def main():
    run = session()

    def tick(_dt):
        if run.gi_running:                                         # importing and compiling pump the editor from inside a step
            return
        try:
            next(run)
        except StopIteration:
            ue.unregister_slate_post_tick_callback(handle)
            ue.EditorPythonScripting.set_keep_python_script_alive(False)

    handle = ue.register_slate_post_tick_callback(tick)
    ue.EditorPythonScripting.set_keep_python_script_alive(True)


main()
