"""Fast contact sheets of props:  python -m tools.shuangjin.dressing.sheet furniture [name-filter]"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from tools.shuangjin.dressing import kit, quick

OUT = Path("Saved/Previews/dressing")


def tile(name, size=(320, 300)):
    m = kit.make(name)
    v = np.vstack(m.v)
    lo, hi = v.min(0), v.max(0)
    ctr, r = (lo + hi) / 2, np.linalg.norm(hi - lo) / 2
    s = quick.Scene()
    s.add(quick.Tris(m))
    if m.mount == "wall":
        s.slab((ctr[0], .03, ctr[2]), (r * 5, .06, r * 5), "Plaster_Lime")
    elif m.mount == "floor" or m.mount == "lean":
        s.slab((0, 0, -.05), (r * 9 + 1, r * 9 + 1, .1), "Stone_Paver")
    d = np.array([.55, -1.0, .52])
    eye = ctr + d / np.linalg.norm(d) * r / math.sin(math.radians(17))
    p = OUT / "tiles" / f"{name}.png"
    quick.render(s, p, eye, ctr, 36, size, sun=(50, 215), sky=.34, sun_power=1.5, shadow_span=r * 3.2, ss=2, smap=900)
    return p, m


def labelled(n):
    import tools.shuangjin.dressing.props  # noqa: F401
    try:
        p, m = tile(n)
    except Exception:
        import traceback
        print(n, traceback.format_exc()[-700:], flush=True)
        return Image.new("RGB", (320, 300), (200, 0, 0))
    im = Image.open(p)
    lo, hi = np.vstack(m.v).min(0), np.vstack(m.v).max(0)
    ImageDraw.Draw(im).text((5, 4), f"{n}  {m.triangles}t  " + "x".join(f"{q:.2f}" for q in hi - lo), fill=(255, 255, 255))
    return im


def sheet(names, out, cols=6, size=(320, 300)):
    from multiprocessing import Pool
    with Pool(7) as pool:
        ims = pool.map(labelled, names, chunksize=1)
    rows = -(-len(ims) // cols)
    S = Image.new("RGB", (cols * size[0], rows * size[1]))
    for i, im in enumerate(ims):
        S.paste(im, (i % cols * size[0], i // cols * size[1]))
    S.save(out, quality=90)
    print(out)


if __name__ == "__main__":
    import importlib
    if sys.argv[1].startswith("="):                               # sheet =out Name,Name,...
        import tools.shuangjin.dressing.props  # noqa: F401
        sheet(sys.argv[2].split(","), OUT / f"{sys.argv[1][1:]}.jpg")
        raise SystemExit
    mod = sys.argv[1]
    importlib.import_module("tools.shuangjin.dressing.props." + mod)
    names = [n for n, s in kit.REG.items() if s["fn"].__module__.endswith(mod)]
    if len(sys.argv) > 2:
        names = [n for n in names if any(f in n for f in sys.argv[2].split(","))]
    for i in range(0, len(names), 24):
        sheet(names[i:i + 24], OUT / f"{mod}_{i // 24}.jpg")
