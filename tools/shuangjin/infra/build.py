"""Generate infrastructure meshes into the local cache (plain Python, no Blender) and write the placement tables.

  python tools/shuangjin/infra/build.py bridges boats works     then export with export.py through dcc.py
"""
import importlib
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.setrecursionlimit(5000)
PARTS = ("bridges", "banks", "streets", "walls", "works", "boats")


def job(name):
    t = time.time()
    importlib.import_module(f"tools.shuangjin.infra.{name}").build()
    return name, time.time() - t


def tables():
    from tools.shuangjin.infra import kit
    rows, lights, effects = [], [], []
    for name in PARTS:
        try:
            mod = importlib.import_module(f"tools.shuangjin.infra.{name}")
        except ModuleNotFoundError as err:
            if name in str(err):
                continue
            raise
        rows += mod.rows()
        lights += getattr(mod, "lights", list)()
        effects += getattr(mod, "effects", list)()
        if hasattr(mod, "berths"):
            kit.table("berths", mod.berths())
    kit.table("infra", rows)
    kit.table("lights_infra", lights)
    kit.table("effects_infra", effects)
    print(f"[infra] tables: {len(rows)} placements, {len(lights)} lights, {len(effects)} effects")


if __name__ == "__main__":
    want = [a for a in sys.argv[1:] if a in PARTS]
    if want:
        with ProcessPoolExecutor(min(6, len(want))) as pool:
            for name, sec in pool.map(job, want):
                print(f"[infra] {name} {sec:.0f} s", flush=True)
    tables()
