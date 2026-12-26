"""What my plants cover in the round opening of the slip screen, seen from the court centre.

  python tools/shuangjin/nature/window.py        prints the share of the opening each placed tree fills

Every leaf card and branch is projected from the eye onto the plane of the opening and rasterised inside its circle. Leaf cards
count as solid, so real cover is lower. Terrain and buildings are not included.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from tools.shuangjin.common.frame import CENTRE, STAGE  # noqa: E402
from tools.shuangjin.nature.geo import load  # noqa: E402
from tools.shuangjin.nature.planting import MOON_VIEW as V  # noqa: E402

SIZE = 800
MID = V["bottom"] + V["radius"]
_mesh = {}


def cover(row) -> float:
    """Share of the opening covered by one placed row, 0..1."""
    eye, gate = np.array(V["eye"]), np.array(V["gate"])
    d = gate - eye[:2]
    reach = float(np.hypot(*d))
    d = d / reach
    if row["mesh"] not in _mesh:
        m = load(row["mesh"])
        _mesh[row["mesh"]] = (np.vstack(m.v), m.faces)
    v, faces = _mesh[row["mesh"]]
    k = np.array(row["scale"] if isinstance(row.get("scale"), list) else [row.get("scale", 1)] * 3, float)
    a = math.radians(row.get("yaw", 0))
    p = v * k
    x, y = p[:, 0], -p[:, 1]                                                     # Blender north to plan south
    e = row["at"][0] / 100 + CENTRE[0] + x * math.cos(a) - y * math.sin(a)
    s = row["at"][1] / 100 + CENTRE[1] + x * math.sin(a) + y * math.cos(a)
    h = row["at"][2] / 100 + p[:, 2]
    t = (e - eye[0]) * d[0] + (s - eye[1]) * d[1]
    if t.min() < reach:
        return 0.0
    u = ((e - eye[0]) * -d[1] + (s - eye[1]) * d[0]) * reach / t / V["radius"]
    w = (eye[2] + (h - eye[2]) * reach / t - MID) / V["radius"]
    if u.min() > 1 or u.max() < -1 or w.min() > 1 or w.max() < -1:
        return 0.0
    im = Image.new("1", (SIZE, SIZE))
    g = ImageDraw.Draw(im)
    q = np.stack([(u + 1) * SIZE / 2, (1 - w) * SIZE / 2], 1)
    for f in faces:
        g.polygon([tuple(c) for c in q[list(f)]], fill=1)
    yy, xx = np.mgrid[:SIZE, :SIZE]
    disc = (xx - SIZE / 2 + .5) ** 2 + (yy - SIZE / 2 + .5) ** 2 < (SIZE / 2) ** 2
    return float((np.array(im) & disc).sum() / disc.sum())


def main():
    rows = json.loads((STAGE / "Placements/nature.json").read_text(encoding="utf-8"))["rows"]
    out = []
    for r in rows:
        if r["mesh"].startswith(("SM_Tree", "SM_Forest", "SM_Shrub")):
            c = cover(r)
            if c > .001:
                e, s = r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1]
                out.append((c, r["mesh"], round(e, 1), round(s, 1), round(math.hypot(e - V["eye"][0], s - V["eye"][1]))))
    for c, *what in sorted(out, reverse=True):
        print(f"{c * 100:5.1f} %", *what)


if __name__ == "__main__":
    main()
