"""Check floor connectivity and both sides of each threshold with a 0.34 m radius capsule.

  python -m tools.shuangjin.arch.landmarks.check [names]        needs a build first
Also checks recorded door widths, room headroom, vertex-colour coverage and the triangle budget.
Check the exported treads and their landings separately with landmarks.check_stairs.
"""
from __future__ import annotations

import math
import sys
from collections import deque

import numpy as np

from tools.shuangjin.arch.landmarks.build import CACHE, NAMES
from tools.shuangjin.common import cache_data, frame

CELL, RADIUS, STEP = .1, .34, .45


def section(h, z0, z1):
    """Plan outline of a convex hull inside the slab z0..z1."""
    h = np.asarray(h, float)
    if h[:, 2].max() <= z0 or h[:, 2].min() >= z1:
        return None
    pts = [p[:2] for p in h if z0 <= p[2] <= z1]
    a, b = np.triu_indices(len(h), 1)
    for z in (z0, z1):
        d = h[b, 2] - h[a, 2]
        k = (np.abs(d) > 1e-6) & ((h[a, 2] - z) * (h[b, 2] - z) < 0)
        t = (z - h[a, 2][k]) / d[k]
        pts += list(h[a][k][:, :2] + (h[b][k] - h[a][k])[:, :2] * t[:, None])
    if len(pts) < 3:
        return None
    pts = sorted({(round(float(x), 4), round(float(y), 4)) for x, y in pts})
    if len(pts) < 3:
        return None

    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return np.array(half(pts) + half(pts[::-1]))


def blocked(hulls, z, X, Y, grow, band=(STEP, 1.75)):
    out = np.zeros(X.shape, bool)
    for h in hulls:
        poly = section(h, z + band[0], z + band[1])
        if poly is None or len(poly) < 3:
            continue
        x0, y0 = poly.min(0) - grow
        x1, y1 = poly.max(0) + grow
        box = (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1) & ~out
        if not box.any():
            continue
        px, py = X[box], Y[box]
        dist = np.full(px.shape, -1e9)
        near = np.full(px.shape, 1e9)
        for p, q in zip(poly, np.roll(poly, -1, 0)):
            e = q - p
            ln = math.hypot(*e)
            if ln < 1e-6:
                continue
            dist = np.maximum(dist, ((px - p[0]) * e[1] - (py - p[1]) * e[0]) / ln)
            t = np.clip(((px - p[0]) * e[0] + (py - p[1]) * e[1]) / ln ** 2, 0, 1)
            near = np.minimum(near, np.hypot(px - p[0] - t * e[0], py - p[1] - t * e[1]))
        out[box] = (dist <= 0) | (near < grow)
    return out


def label(free):
    lab = np.zeros(free.shape, int)
    k = 0
    for i, j in zip(*np.nonzero(free)):
        if lab[i, j]:
            continue
        k += 1
        q = deque([(i, j)])
        lab[i, j] = k
        while q:
            a, b = q.popleft()
            for c, d in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if 0 <= c < free.shape[0] and 0 <= d < free.shape[1] and free[c, d] and not lab[c, d]:
                    lab[c, d] = k
                    q.append((c, d))
    return lab


def run(name) -> list[str]:
    with open(CACHE / f"{name}.sjc", "rb") as fh:
        d = cache_data.load(fh)
    bad = []
    hulls = [h for m in d["meshes"] for h in m.hulls]
    pos = np.vstack([np.vstack(m.v) for m in d["meshes"]])
    lo, hi = pos.min(0)[:2] - 2.5, pos.max(0)[:2] + 2.5
    X, Y = np.meshgrid(np.arange(lo[0], hi[0], CELL), np.arange(lo[1], hi[1], CELL))
    at = lambda x, y: (int(round((y - lo[1]) / CELL)), int(round((x - lo[0]) / CELL)))
    by = {}
    for r in d["rooms"]["rooms"]:
        by.setdefault(round(r["floor"] if r["floor"] > .3 else 0, 2), []).append(r)
    for z, rooms in sorted(by.items()):
        free = ~blocked(hulls, z, X, Y, RADIUS)
        if z:
            free &= blocked(hulls, z, X, Y, 0, (-.3, .06))     # something to stand on
        lab = label(free)
        main = lab[1, 1] if z == 0 else None
        for r in rooms:
            e0, s0, e1, s1 = r["rect"]
            a, b = at(e0, -s1), at(e1, -s0)
            part = lab[a[0]:b[0] + 1, a[1]:b[1] + 1]
            ids, cnt = np.unique(part[part > 0], return_counts=True)
            if not len(ids):
                bad.append(f"{r['id']} has no free floor")
                continue
            big = ids[np.argmax(cnt)]
            r["_id"] = big
            if main is None:
                main = big
            if main not in ids or cnt[list(ids).index(main)] < .25 * part.size:
                bad.append(f"{r['id']} is cut off (components {dict(zip(ids.tolist(), cnt.tolist()))}, main {main})")
        for row in d["tables"]["doors_landmarks"]:
            e, s, h = frame.plan(*row["at"])
            x, y, zz = e - d["lot"][0], -(s - d["lot"][1]), h - d["floor"]
            if abs(zz - z) > .3:
                continue
            q = math.radians(row["yaw"] - d["yaw"])
            nx, ny = math.cos(q), -math.sin(q)
            for k in (-.45, 0, .45):
                i, j = at(x + nx * k, y + ny * k)
                if lab[i, j] != main:
                    bad.append(f"{row['id']} blocked {k:+.2f} m from the threshold")
                    break
    tri = {m.name: m.triangles for m in d["meshes"]}
    bad += [f"{k} has {v} triangles" for k, v in tri.items() if v > 350000]
    for m in d["meshes"]:
        c = np.vstack(m.c)
        if (c.sum(1) == 0).mean() > .25:
            bad.append(f"{m.name}: {(c.sum(1) == 0).mean():.0%} of vertices unpainted")
        if not np.isfinite(np.vstack(m.v)).all():
            bad.append(f"{m.name}: bad vertices")
    ids = [r["id"] for r in d["tables"]["doors_landmarks"]]
    if len(set(ids)) != len(ids):
        bad.append("duplicate door ids")
    # A pair of sliding leaves can serve one opening, as in the Martial Hall.
    for room in d["rooms"]["rooms"]:
        for opening in room["openings"]:
            if opening["kind"] == "door" and opening["width"] < 1.6:
                bad.append(f"{room['id']} narrow door on {opening['side']}")
    low = [r["id"] for r in d["rooms"]["rooms"]
           if r["ceiling"] < (2.7 if r["purpose"] == "porch" or r.get("openAir") else 3.2)]
    if low:
        bad.append(f"low rooms {low}")
    return bad


if __name__ == "__main__":
    total = 0
    for n in sys.argv[1:] or NAMES:
        out = run(n)
        total += len(out)
        print(f"{n}: {'ok' if not out else len(out)}")
        for line in out:
            print("   ", line)
    raise SystemExit(1 if total else 0)
