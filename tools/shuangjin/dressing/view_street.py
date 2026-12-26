"""Eye-level street views with the quick renderer:  python -m tools.shuangjin.dressing.view_street board name=e,s,te,ts ..."""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import math
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from tools.shuangjin.common import cache_data, frame
from tools.shuangjin.common.meshkit import Mesh
from tools.shuangjin.dressing import library, night, quick, shells, sites, streets
from tools.shuangjin.dressing.view import board as _b, tris  # noqa: F401

OUT = Path("Saved/Previews/dressing/streets")


@lru_cache(None)
def shell(lot_id):
    m = shells.mesh(lot_id)
    return quick.Tris(m) if m is not None else None


def terrain(e, s, r):
    return quick.Tris(terrain_mesh(e, s, r))


def terrain_mesh(e, s, r):
    H = sites.height()
    n = int(2 * r / .8)
    E, S = np.meshgrid(np.linspace(e - r, e + r, n), np.linspace(s + r, s - r, n))
    m = Mesh("ground")
    pave = sites.street_gap(E, S) < 0
    pts = np.stack([E, -S, H(E, S)], 2)
    m.grid(pts, "Stone_Paver")
    keep = [(i // (n - 1), i % (n - 1)) for i in range(len(m.faces))]
    turf = m.slot("Earth")
    m.fmat = [q if pave[a, b] or any(c["e"] < E[a, b] < c["e"] + c["w"] and c["s"] < S[a, b] < c["s"] + c["d"] for c in sites.city()["courts"]) else turf for q, (a, b) in zip(m.fmat, keep)]
    m.v = [v - (0, 0, .03) for v in m.v]
    return m


@lru_cache(None)
def infra(name):
    for p in (frame.ROOT / "Saved/infra_cache").glob(f"*__{name}.sjc"):
        return quick.Tris(cache_data.loads(p.read_bytes())[1])
    return None


def city_parts(e, s, r):
    """The infrastructure builders' in-place meshes near a point."""
    for p in (frame.ROOT / "Saved/infra_cache").glob("*.box"):
        b = [float(v) for v in p.read_text().split()]
        if b[0] + 225 < e + r and b[3] + 225 > e - r and 275 - b[4] < s + r and 275 - b[1] > s - r and b[3] - b[0] < 400:
            yield p.stem.split("__")[1]


def door_view(lot, back):
    """Standing in the public way, looking obliquely along a frontage. Negative back looks from the other side."""
    q = next(x for x in sites.city()["lots"] if x["id"] == lot)
    a = next(x for x in sites.approaches() if x[0] == lot)
    best = min(sites.segments(), key=lambda g: float(sites.seg_dist(a[3][0], a[3][1], g[2], g[3])))
    t = (best[3] - best[2]) / np.linalg.norm(best[3] - best[2])
    eye = a[3] - t * back
    return eye[0], eye[1], *(a[2] * .75 + a[3] * .25 + t * back * .1)


def shot(spec):
    name, _, v = spec.partition("=")
    from tools.shuangjin.engine.views import VIEWS
    if v in VIEWS:                                                 # a review camera, same place and lens as the engine's
        e, s, _, te, ts, _ = VIEWS[v]
        rest = [75]
    elif v.startswith("D"):
        lot, _, back = v.partition(",")
        e, s, te, ts, *rest = *door_view(lot, float(back or 5)), 75
    else:
        e, s, te, ts, *rest = [float(q) for q in v.split(",")]
    lens = rest[0] if rest else 75
    dark = name.startswith("night")
    H = sites.height()
    d = np.array([te - e, ts - s])
    d = d / np.linalg.norm(d)
    sc = quick.Scene()
    c = np.array([e, s]) + d * 16
    sc.add(terrain(c[0], c[1], 34))
    lamps = []
    for q in sites.city()["lots"]:
        p = np.array([q["e"], q["s"]]) - (e, s)
        if np.linalg.norm(p) < 48 and p @ d > -9 and shell(q["id"]):
            sc.add(shell(q["id"]), (q["e"], -q["s"], q["floor"]), q["yaw"])
    for lot, sid, _, items in cache_data.loads(streets.OUT.read_bytes()):
        for it in items:
            x, y = frame.lot_to_plan(lot, it.e, it.s)
            if math.dist((x, y), (e, s)) < 42 and (np.array([x, y]) - (e, s)) @ d > -4:
                sc.add(tris(it.prop), (x, -y, it.z + lot["floor"]), lot["yaw"] + it.yaw, it.scale)
                if it.role == "threshold":
                    lamps.append(((x, -y, it.z + lot["floor"] - .3), np.array([1, .6, .28]) * 5, 7.0))
    import json
    local = set(city_parts(c[0], c[1], 22))
    for r in json.loads((frame.STAGE / "Placements/infra.json").read_text())["rows"]:
        if r["at"][:2] == [0, 0]:
            if r["mesh"] in local:
                t = infra(r["mesh"])
                if t:
                    sc.add(t, (225, -275, 0))
            continue
        x, y, z = frame.plan(*r["at"])
        t = infra(r["mesh"]) if math.dist((x, y), (e, s)) < 42 else None
        if t:
            sc.add(t, (x, -y, z), r["yaw"])
    z = float(H(e, s))
    f = OUT / f"{name}.png"
    quick.render(sc, f, (e, -s, z + 1.6), (te, -ts, float(H(te, ts)) + 1.5), lens, (1100, 640), sky=.16 if dark else .62, sun_power=0.0 if dark else 1.5, sun=(48, 205), lights=lamps[:7] if dark else (),
                 exposure=2.0 if dark else 1.15, shadow_span=50, smap=2400)
    im = Image.open(f)
    ImageDraw.Draw(im).text((6, 5), f"{name}  E{e:.0f} S{s:.0f}", fill=(255, 255, 120))
    im.save(f)
    return f


def _one(q):
    try:
        return shot(q)
    except Exception:
        import traceback
        print(q, traceback.format_exc()[-900:])


if __name__ == "__main__":
    library.catalog()
    with Pool(4) as p:
        fs = [f for f in p.map(_one, sys.argv[2:], chunksize=1) if f]
    ims = [Image.open(f) for f in fs]
    w, h = ims[0].size
    S = Image.new("RGB", (2 * w, -(-len(ims) // 2) * h))
    for i, im in enumerate(ims):
        S.paste(im, (i % 2 * w, i // 2 * h))
    S.save(f"Saved/Previews/dressing/{sys.argv[1]}.jpg", quality=88)
    print("done")
