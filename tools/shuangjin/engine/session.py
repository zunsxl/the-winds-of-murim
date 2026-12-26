"""Runs inside Unreal: executes the engine steps named by run.py, stopping at the first failure."""
import os
import sys
import time
import traceback
from pathlib import Path

import unreal as ue

sys.path[:0] = [str(Path(__file__).resolve().parents[3]), str(Path(__file__).resolve().parent)]


def main():
    import importlib
    for name in os.environ["SJX_STEPS"].split(","):
        start = time.monotonic()
        ue.log(f"[SJX] step {name}")
        try:
            importlib.import_module(name.removesuffix(".py")).main()
        except Exception:  # Report through the log, because Unreal still exits with 0 here.
            ue.log_error("[SJX] step failed: " + name + "\n" + traceback.format_exc())
            return
        ue.log(f"[SJX] step {name} finished in {time.monotonic() - start:.0f}s")
    ue.log("[SJX] SESSION COMPLETE")


main()
