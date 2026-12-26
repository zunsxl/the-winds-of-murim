"""Where a weed can root in the finished paving: the grit between the stones, read back from the staged Streets meshes.

Infrastructure lays every slab, kerb and cobble. Its edges cannot be guessed from the survey, so growth that belongs in a
joint asks here. Run placement.py after the paving export.
"""
from __future__ import annotations

import json
import math
import struct
import zlib
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from tools.shuangjin.common.frame import CENTRE, STAGE

CELL = .01            # raster of the stone tops, metres
CHUNK = 50.0          # paving meshes are cut on this grid
SPREAD = .013         # half width of the band of blades in SM_Joint_Weed_*
LENGTH = {"SM_Joint_Weed_A": .84, "SM_Joint_Weed_B": .52, "SM_Joint_Weed_C": .28}   # run that carries nearly every blade


def stone_tops(path, slots, box):
    """Upward faces of every stone in one meshkit FBX as plan polygons (k, 2) in metres, near box. The grit bed is left out."""
    raw = path.read_bytes()
    if not raw.startswith(b"Kaydara FBX Binary  \x00\x1a\x00") or struct.unpack_from("<I", raw, 23)[0] != 7400:
        raise ValueError(f"Unexpected meshkit export format in {path.name}")

    def nodes(at, end):
        while at + 13 <= end:
            stop, _, size, name = struct.unpack_from("<IIIB", raw, at)
            if not stop:
                return
            yield raw[at + 13:at + 13 + name], at + 13 + name, at + 13 + name + size, stop
            at = stop

    def array(at, dtype):
        n, packed, size = struct.unpack_from("<III", raw, at + 1)
        data = raw[at + 13:at + 13 + size]
        return np.frombuffer(zlib.decompress(data) if packed else data, dtype, count=n)

    objects = next((a, b) for name, _, a, b in nodes(27, len(raw)) if name == b"Objects")
    a, b = next((c, d) for name, head, c, d in nodes(*objects) if name == b"Geometry" and b"UCX_" not in raw[head:c])
    field = {name: (at, c, d) for name, at, c, d in nodes(a, b)}
    v = array(field[b"Vertices"][0], "<f8").reshape(-1, 3)
    index = array(field[b"PolygonVertexIndex"][0], "<i4")
    material = next(array(at, "<i4") for name, at, _, _ in nodes(*field[b"LayerElementMaterial"][1:]) if name == b"Materials")
    ends = np.flatnonzero(index < 0)
    start = np.r_[0, ends[:-1] + 1]
    index = np.where(index < 0, ~index, index)
    if len(material) == 1:                                        # a mesh of one material stores it once
        material = np.repeat(material, len(ends))
    if len(material) != len(ends):
        raise ValueError(f"{path.name}: expected one material per face")
    stone = np.array([s != "Gravel" for s in slots])[material]
    plan = v[:, :2] * (1, -1) + CENTRE
    a, b, c = (v[index[start + k]] for k in range(3))
    n = np.cross(b - a, c - a)
    here = plan[index[start]]
    stone &= (n[:, 2] > .3 * np.linalg.norm(n, axis=1)) & (here > (box[0] - 1, box[1] - 1)).all(1) & (here < (box[2] + 1, box[3] + 1)).all(1)
    for i, j in zip(start[stone], ends[stone]):
        yield plan[index[i:j + 1]]


@lru_cache(12)
def stones(cx: int, cy: int):
    """True under stone, one pixel per CELL, for a 50 m square and 1 m of its neighbours. None where nothing is paved."""
    x0, y0, n = cx * CHUNK - 1, cy * CHUNK - 1, int(round((CHUNK + 2) / CELL))
    rows = json.loads((STAGE / "Manifest/Streets.json").read_text(encoding="utf-8"))["meshes"]
    im = Image.new("1", (n, n))
    pen, hit = ImageDraw.Draw(im), False
    for r in rows:
        e0, e1 = r["min"][0] + CENTRE[0], r["max"][0] + CENTRE[0]
        s0, s1 = CENTRE[1] - r["max"][1], CENTRE[1] - r["min"][1]
        if e1 < x0 or s1 < y0 or e0 > x0 + CHUNK + 2 or s0 > y0 + CHUNK + 2:
            continue
        for p in stone_tops(STAGE / r["file"], r["slots"], (x0, y0, x0 + CHUNK + 2, y0 + CHUNK + 2)):
            q = (p - (x0, y0)) / CELL - .5
            if (q.max(0) > 0).all() and (q.min(0) < n).all():
                pen.polygon([tuple(c) for c in q], fill=1)
                hit = True
    return np.asarray(im) if hit else None


def on_stone(e, s):
    """True where a plan point lies on a stone rather than in a joint, on the grit or beyond the paving."""
    e, s = np.asarray(e, float), np.asarray(s, float)
    out = np.zeros(e.shape, bool)
    cx, cy = np.floor(e / CHUNK).astype(int), np.floor(s / CHUNK).astype(int)
    if not e.size:
        return out
    tiles = {(int(cx.min()), int(cy.min()))} if np.ptp(cx) == np.ptp(cy) == 0 else {(int(p), int(q)) for p, q in zip(cx.ravel(), cy.ravel())}
    for a, b in sorted(tiles):
        im = stones(a, b)
        if im is not None:
            m = (cx == a) & (cy == b)
            out[m] = im[((s[m] - b * CHUNK + 1) / CELL).astype(int), ((e[m] - a * CHUNK + 1) / CELL).astype(int)]
    return out


def strip(e, s, yaw, length, across, step=.02):
    """Sample points over the blades of a joint plant, shape (lines, points)."""
    x = np.linspace(-.5, .5, max(3, int(math.ceil(length / step)) + 1)) * length
    c, k = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    y = np.asarray(across)[:, None]
    return e + x * c - y * k, s + x * k + y * c


def rooted(row, plan):
    """Share of a placed joint plant that stands clear of the stones."""
    k = row.get("scale", 1)
    kx, ky = (k[0], k[1]) if isinstance(k, list) else (k, k)
    e, s = strip(*plan, row["yaw"], LENGTH[row["mesh"]] * kx, (-SPREAD * ky, 0.0, SPREAD * ky))
    return float(1 - on_stone(e, s).mean())


TURNS = (0, 90, -4, 4, -8, 8, 80, 100, 45, -45, 25, -25, 65, -65)


@lru_cache(None)
def tries(reach):
    """Every spot worth testing, best first: turn from the edge, share of the length, way in from the edge, slide along it."""
    t, k, off, slide = (a.ravel() for a in np.meshgrid(TURNS, (1, .7, .45), np.arange(-.03, reach, .012),
                                                       (0, .12, -.12, .25, -.25, .4, -.4), indexing="ij"))
    cost = off + .4 * np.abs(slide) + .25 * (1 - k) + .0012 * np.minimum(np.abs(t), np.abs(np.abs(t) - 90) + 40)
    o = np.argsort(cost, kind="stable")
    return t[o], k[o], off[o], slide[o]


def seat(mesh, e, s, yaw, scale, inward, reach=.40):
    """Move a joint plant into the nearest real joint, shortening and narrowing it to fit.

    yaw runs along the paved edge and inward is the unit vector into the paving. Returns (e, s, yaw, length scale, width
    scale) or None where the paving offers no joint."""
    turn, share, off, slide = tries(reach)
    a = math.radians(yaw)
    x = e + inward[0] * off + math.cos(a) * slide
    y = s + inward[1] * off + math.sin(a) * slide
    q = np.linspace(-.5, .5, 24)
    b = np.radians(yaw + turn)
    along = q * (LENGTH[mesh] * scale * share)[:, None]
    ex, sy = x[:, None] + along * np.cos(b)[:, None], y[:, None] + along * np.sin(b)[:, None]
    free = np.arange(len(x))                                      # the spine must be clear before the width is worth a look
    for some in ((12,), (0, 23), (6, 18), slice(None)):
        free = free[~on_stone(ex[free][:, some], sy[free][:, some]).any(1)]
    for wide in (1.0, .6, .3):
        if len(free):
            w = SPREAD * scale * wide * np.array([-1, 1])[:, None, None]
            side = on_stone(ex[free] - w * np.sin(b[free])[:, None], sy[free] + w * np.cos(b[free])[:, None]).mean((0, 2))
            hit = free[side < .04]
            if len(hit):
                i = hit[0]
                return x[i], y[i], yaw + turn[i], float(scale * share[i]), float(scale * wide)
    return None
