"""What plants cover in the round and paired openings seen from the court centre.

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
from scipy.spatial.transform import Rotation  # noqa: E402

from tools.shuangjin.common.frame import CENTRE, STAGE, plan  # noqa: E402
from tools.shuangjin.nature.geo import load  # noqa: E402
from tools.shuangjin.nature.planting import MOON_VIEW as V  # noqa: E402

SIZE = 800
MID = V["bottom"] + V["radius"]
_mesh = {}


def geometry(row):
    """Transform Blender north to plan south before applying the placed Unreal rotation."""
    if row["mesh"] not in _mesh:
        m = load(row["mesh"])
        _mesh[row["mesh"]] = (np.vstack(m.v), m.faces)
    v, faces = _mesh[row["mesh"]]
    rotation = Rotation.from_euler("ZYX", (row.get("yaw", 0), -row.get("pitch", 0), -row.get("roll", 0)), degrees=True)
    return rotation.apply(v * (1, -1, 1) * row.get("scale", 1)) + plan(*row["at"]), faces


def estuary(rows, man=None):
    """Indices of plants projecting across water visible through both screens. Ignore distance culling."""
    # Clear portions of the estuary measured through the built openings. Each band gives yaw limits
    # and distances along its centre ray. The narrow central band reaches past the near shore.
    bands = ((152, 154, 366, 430), (152.35, 152.8, 302, 430), (152.5, 152.75, 240, 265), (152.625, 152.75, 235, 450))
    eye = np.array(V["eye"])
    p = np.array([plan(*r["at"]) for r in rows]) - eye
    if man is None:  # Fresh scatter may precede FBX export. Use the current mesh cache.
        bounds = {}
        for name in {r["mesh"] for r in rows if r["at"][:2] != [0, 0] and not r["mesh"].startswith("SM_Ivy")}:
            mesh = load(name)
            if mesh.meta["group"] == "Plants":
                bounds[name] = np.linalg.norm(np.vstack(mesh.v), axis=1).max()
    else:
        bounds = {m: np.linalg.norm(np.maximum(np.abs(q["min"]), np.abs(q["max"])))
                  for m, q in man.items() if q["group"] == "Plants" and not m.startswith("SM_Ivy")}
    scale = np.array([max(r["scale"]) if isinstance(r.get("scale"), list) else r.get("scale", 1) for r in rows])
    radius = np.array([bounds.get(r["mesh"], 0.) for r in rows]) * scale
    blocked = set()
    for left, right, near, far in bands:
        angle = math.radians((left + right) / 2)
        along = np.array([math.cos(angle), math.sin(angle)])
        across = np.array([-along[1], along[0]])
        width = math.tan(math.radians((right - left) / 2))
        # First discard bounding spheres clear of the band. Then test each face against all six planes.
        t = p[:, :2] @ along
        possible = (radius > 0) & (t + radius > 0) & (t - radius < far)
        possible &= np.abs(p[:, :2] @ across) <= t * width + radius * math.hypot(1, width)
        possible &= p[:, 2] + t * eye[2] / near >= -radius * math.hypot(1, eye[2] / near)
        possible &= p[:, 2] + t * eye[2] / far <= radius * math.hypot(1, eye[2] / far)
        for i in np.flatnonzero(possible):
            v, faces = geometry(rows[i])
            v -= eye
            t, u = v[:, :2] @ along, v[:, :2] @ across
            planes = np.stack((t, t * width - u, t * width + u, v[:, 2] + eye[2] * t / near,
                               -v[:, 2] - eye[2] * t / far, v[:, 2] + eye[2]))
            if (planes.max(axis=1) >= 0).all() and any((planes[:, f].max(axis=1) >= 0).all() for f in faces):
                blocked.add(i)
    return blocked


def cover(row) -> float:
    """Share of the round opening covered by one placed row, 0..1."""
    eye, gate = np.array(V["eye"]), np.array(V["gate"])
    d = gate - eye[:2]
    reach = float(np.hypot(*d))
    d = d / reach
    vertices, faces = geometry(row)
    e, s, h = vertices.T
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
