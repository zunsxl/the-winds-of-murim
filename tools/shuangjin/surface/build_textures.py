"""Build texture sets.  python tools/shuangjin/surface/build_textures.py [--jobs N] [Slot ...]"""
from __future__ import annotations

import importlib
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
MODULES = ("sets_timber", "sets_mineral", "sets_ground", "sets_craft", "sets_foliage", "sets_shared")

SIZES = {"Timber_Dark": 2, "Timber_Worn": 2, "Timber_Pale": 2, "Timber_Lacquer": 2, "Bamboo": 3, "Bark": 2, "Rope": 2}  # V / U


def registry():
    out = {}
    for m in MODULES:
        if (Path(__file__).parent / f"{m}.py").is_file():
            out.update({k: m for k in importlib.import_module(f"tools.shuangjin.surface.{m}").ALL})
    return out


def run(slot, module):
    t0 = time.time()
    importlib.import_module(f"tools.shuangjin.surface.{module}").ALL[slot]()
    from tools.shuangjin.surface import look
    if (look.OUT / f"T_{slot}_ORM.png").is_file():
        look.atlas(slot) if module == "sets_foliage" else look.sheet(slot, slot in ("Iron", "Bronze"))
    return slot, time.time() - t0


if __name__ == "__main__":
    args = sys.argv[1:]
    jobs = 4
    if "--jobs" in args:
        i = args.index("--jobs")
        jobs = int(args[i + 1])
        del args[i:i + 2]
    reg = registry()
    slots = args or list(reg)
    with ProcessPoolExecutor(min(jobs, len(slots))) as ex:
        futures = {s: ex.submit(run, s, reg[s]) for s in slots}
        bad = 0
        for s, f in futures.items():
            try:
                print("%s %.0f s" % f.result(), flush=True)
            except Exception as e:  # report every failed set, then fail
                bad += 1
                print(s, "FAILED", repr(e), flush=True)
    raise SystemExit(1 if bad else 0)
