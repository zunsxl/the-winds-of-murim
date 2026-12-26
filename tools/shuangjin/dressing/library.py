"""Prop meshes and their placement facts without Blender, cached by source.

  python -m tools.shuangjin.dressing.library          rebuild what changed and check every prop's own promises
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import hashlib
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from tools.shuangjin.common import cache_data, frame

HERE = Path(__file__).parent
CACHE = frame.ROOT / "Saved/dressing/props"


def stamp() -> str:
    h = hashlib.sha1()
    for p in [Path(cache_data.__file__), HERE / "kit.py", *sorted((HERE / "props").glob("*.py"))]:
        h.update(p.read_bytes())
    return h.hexdigest()[:12]


def _one(name):
    from tools.shuangjin.dressing import kit
    import tools.shuangjin.dressing.props  # noqa: F401
    m = kit.make(name)
    v = np.vstack(m.v)
    m.fn = None
    (CACHE / f"{name}.sjc").write_bytes(cache_data.dumps(m))
    spec = kit.REG[name]
    return name, {"name": m.name, "group": spec["group"], "triangles": m.triangles, "min": v.min(0).round(4).tolist(), "max": v.max(0).round(4).tolist(),
                  "mount": m.mount, "flat": m.flat, "tops": m.tops, "hulls": len(m.hulls), "slots": m.slots, **kit.facts(spec)}


@lru_cache(1)
def catalog() -> dict:
    key, path = stamp(), CACHE / "catalog.json"
    if path.is_file():
        d = json.loads(path.read_text(encoding="utf-8"))
        if d["stamp"] == key and all((CACHE / f"{name}.sjc").is_file() for name in d["props"]):
            return d["props"]
    from concurrent.futures import ProcessPoolExecutor

    from tools.shuangjin.dressing import kit
    import tools.shuangjin.dressing.props  # noqa: F401
    CACHE.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(6) as ex:
        d = dict(ex.map(_one, list(kit.REG), chunksize=4))
    path.write_text(json.dumps({"stamp": key, "props": d}), encoding="utf-8")
    return d


@lru_cache(None)
def mesh(name):
    catalog()
    return cache_data.loads((CACHE / f"{name}.sjc").read_bytes())


@lru_cache(None)
def samples(name, step=.022):
    """Points spread over a prop's surface, for contact and overlap tests."""
    from tools.shuangjin.dressing import quick
    p = _tris(name)
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    n = np.maximum(1, np.ceil(np.maximum(np.linalg.norm(e1, axis=1), np.linalg.norm(e2, axis=1)) / step)).astype(int)
    out = [p.reshape(-1, 3)]
    for k in np.unique(n):
        if k < 2:
            continue
        u, w = np.meshgrid(np.arange(k + 1) / k, np.arange(k + 1) / k)
        m = u + w <= 1.0001
        q = np.stack([u[m], w[m]], 1)
        s = n == k
        out.append((p[s, 0][:, None] + e1[s][:, None] * q[None, :, :1] + e2[s][:, None] * q[None, :, 1:]).reshape(-1, 3))
    v = np.concatenate(out)
    # Sorting one packed grid index is much cheaper than sorting millions of
    # triples. Use C order to retain the original lexicographic sample order.
    grid = np.round(v / (step * .6)).astype(np.int32)
    lo = grid.min(axis=0)
    shape = grid.max(axis=0) - lo + 1
    cells = np.unique(np.ravel_multi_index((grid - lo).T, shape))
    return (np.column_stack(np.unravel_index(cells, shape)) + lo) * (step * .6)


@lru_cache(None)
def _tris(name):
    from tools.shuangjin.dressing.quick import Tris
    return Tris(mesh(name)).p


@lru_cache(None)
def corners(name, step=.03):
    """Every mesh corner of a prop, and points along its edges no further apart than this, all exact to 0.01 mm."""
    p = _tris(name)
    a, b = p.reshape(-1, 3), np.roll(p, -1, 1).reshape(-1, 3)
    n = np.maximum(1, np.ceil(np.linalg.norm(b - a, axis=1) / step)).astype(int)
    out = [a]
    for k in np.unique(n[n > 1]):
        t = (np.arange(1, k) / k)[None, :, None]
        s = n == k
        out.append((a[s][:, None] * (1 - t) + b[s][:, None] * t).reshape(-1, 3))
    return np.unique(np.concatenate(out).round(5), axis=0)


SLATTED = {"Rack_Drying", "Trestle_Low"}          # rails that carry trays wider than their spacing


def check():
    """Each prop stands on zero, stays in budget and really has a surface where it says things can rest."""
    bad = []
    for n, r in catalog().items():
        if r["triangles"] > 30000 or r["triangles"] < 90:              # Nanite thins them out with distance
            bad.append(f"{n}: {r['triangles']} triangles")
        if r["mount"] in ("floor", "lean") and not r.get("drape") and abs(r["min"][2]) > .008:
            bad.append(f"{n}: base at {r['min'][2]}")
        if r["mount"] == "wall" and r["max"][1] > .006:
            bad.append(f"{n}: goes {r['max'][1]} into the wall")
        if r["tops"]:
            v = samples(n)
            for t in r["tops"]:
                hit = tot = 0
                for x in np.linspace(t[0], t[2], 5):
                    for y in np.linspace(t[1], t[3], 3):
                        near = v[(np.abs(v[:, 0] - x) < .03) & (np.abs(v[:, 1] - y) < .03)]
                        tot += 1
                        hit += bool(len(near)) and bool((np.abs(near[:, 2] - t[4]) < .012).any())
                if hit < tot * (.2 if n in SLATTED else .7):
                    bad.append(f"{n}: top at {t[4]} carries {hit}/{tot}")
    return bad


if __name__ == "__main__":
    c = catalog()
    tri = sorted(r["triangles"] for r in c.values())
    print(len(c), "props, triangles", tri[0], tri[len(tri) // 2], tri[-1])
    print("\n".join(check()) or "all props keep their promises")
