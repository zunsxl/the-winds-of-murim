"""Build Nature meshes into the cache: python tools/shuangjin/nature/build.py [name-substring ...]"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))


def job(ref):
    import importlib
    mod, fn = ref
    t = time.time()
    out = getattr(importlib.import_module(f"tools.shuangjin.nature.{mod}"), fn)()
    from tools.shuangjin.nature.geo import save
    lines = []
    for m in out:
        meta = getattr(m, "meta", {"group": "Plants"})
        if hasattr(m, "grown"):
            meta = {**meta, "crown": round(m.crown, 2)}
            del m.grown
        save(m, **meta)
        lines.append(f"{m.name:34s} {m.triangles:7d} tris  hulls {len(m.hulls):2d}  {m.slots}")
    return fn, time.time() - t, lines


JOBS = [("trees", f) for f in ("camphor", "willow", "pine", "persimmon", "maple", "bare", "street", "court", "shrub", "bamboo", "forest")] + [("rocks", f) for f in ("boulders", "loose", "modules")] + [("cliffs", "faces")] + [("undergrowth", f) for f in ("grass", "ferns", "joints", "moss", "litter", "reeds", "algae", "garden", "pots")] + [("vista", f) for f in ("terrain", "far_trees", "lantern_ward", "junks", "goldrice")] + [("stage", "build")]


def main(argv):
    jobs = [j for j in JOBS if (not argv and j[0] != "stage") or any(a in f"{j[0]}.{j[1]}" for a in argv)]
    with ProcessPoolExecutor(10) as ex:
        for fn, sec, lines in ex.map(job, jobs):
            print(f"-- {fn} {sec:.1f}s", *lines, sep="\n", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
