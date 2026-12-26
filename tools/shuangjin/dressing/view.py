"""Look at a dressed room with the quick renderer:  python -m tools.shuangjin.dressing.view D4-12_R2[:corner] ..."""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from tools.shuangjin.common import cache_data
from tools.shuangjin.dressing import compose, library, quick, rooms, shells

OUT = Path("Saved/Previews/dressing/rooms")


@lru_cache(64)
def tris(name):
    return quick.Tris(library.mesh(name))


def scene_of(lot_id, items, shell=True):
    s = quick.Scene()
    if shell and shells.mesh(lot_id) is not None:
        s.add(quick.Tris(shells.mesh(lot_id)))
    for it in items:
        s.add(tris(it.prop), (it.e, -it.s, it.z), it.yaw, it.scale)
    return s


def shot(spec, size=(960, 600)):
    rid, _, corner = spec.partition(":")
    lot_id = rid.split("_")[0]
    out = cache_data.loads(rooms.OUT.read_bytes())[lot_id] if rooms.OUT.is_file() else rooms.dress_lot(lot_id)[1]
    data = next(r for r in shells.published()[lot_id]["rooms"] if r["id"] == rid)
    items = [it for r in out for it in r[3] if r[0] == rid or abs(it.z) < 9]
    x0, y0, x1, y1 = data["rect"]
    c = int(corner) if corner else _corner(data, items)
    p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)][c]
    q = [(x1, y1), (x0, y1), (x0, y0), (x1, y0)][c]
    d = np.array(q) - p
    L = np.linalg.norm(d)
    eye = np.array(p) + d / L * min(.75, L * .15)
    tgt = np.array(p) + d * .72
    z = data["floor"]
    lamps = [((it.e, -it.s, it.z + compose.info(it.prop)["light"][2]), np.array([1, .62, .3]) * 1.6, 5.0) for it in items if compose.info(it.prop).get("light")]
    fill = ((x0 + x1) / 2, -(y0 + y1) / 2, z + data["ceiling"] * .85)
    f = OUT / f"{rid}_{c}.png"
    quick.render(scene_of(lot_id, items), f, (eye[0], -eye[1], z + 1.6), (tgt[0], -tgt[1], z + .8), 78, size, sky=.55, sun_power=2.2, sun=(40, 160),
                 lights=[(fill, np.array([.9, .95, 1.0]) * 3.2, 9.0), *lamps[:5]], exposure=1.5, shadow_span=22, smap=1400)
    im = Image.open(f)
    ImageDraw.Draw(im).text((6, 5), f"{rid} {data['purpose']} | {shells.published()[lot_id]['trade']} | {len([r for r in out if r[0] == rid][0][3])} pieces", fill=(255, 255, 120))
    im.save(f)
    return f


def _corner(data, items):
    """The corner nearest a doorway sees the room as someone entering does."""
    x0, y0, x1, y1 = data["rect"]
    bad = [o["keepout"] for o in data["openings"] if o["kind"] == "stair"]
    d = [o for o in data["openings"] if o["kind"] in ("door", "open")] or data["openings"]
    at = d[0]["at"] if d else (x0, y0)
    occ = [min([np.hypot(it.e - x, it.s - y) for it in items if it.z < data["floor"] + 1.2 and it.zr()[1] > data["floor"] + 1.2 and it.z >= data["floor"] - .1] + [2]) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return int(np.argmin([np.hypot(at[0] - x, at[1] - y) - 1.5 * o + 50 * any(k[0] - .6 < x < k[2] + .6 and k[1] - 2.2 < y < k[3] + 2.2 for k in bad) for (x, y), o in zip(((x0, y0), (x1, y0), (x1, y1), (x0, y1)), occ)]))


def _one(s):
    try:
        return shot(s)
    except Exception:
        import traceback
        print(s, traceback.format_exc()[-800:])


def board(specs, out, cols=2):
    with Pool(min(5, len(specs))) as p:
        fs = [f for f in p.map(_one, specs, chunksize=1) if f]
    ims = [Image.open(f) for f in fs]
    w, h = ims[0].size
    S = Image.new("RGB", (cols * w, -(-len(ims) // cols) * h))
    for i, im in enumerate(ims):
        S.paste(im, (i % cols * w, i // cols * h))
    S.save(out, quality=88)
    print(out)


if __name__ == "__main__":
    library.catalog()
    board(sys.argv[2:], f"Saved/Previews/dressing/{sys.argv[1]}.jpg")
