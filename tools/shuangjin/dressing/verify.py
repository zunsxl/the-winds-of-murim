"""Check the dressed rooms against real geometry, not against the composer's own bookkeeping.

  python -m tools.shuangjin.dressing.verify            every lot, needs a full rooms.py run first
  python -m tools.shuangjin.dressing.verify D4-12 ...   composes and checks the named lots

Support   floor pieces stand on the published floor, small things on a surface that exists in the mesh below them, wall pieces
          touch their wall, hung pieces have cords that reach the ceiling
Bounds    every vertex inside the clear room
Overlap   surface samples of neighbours and of the shell's collision hulls do not share space
Doors     no geometry below 2.1 m in any door, open bay or stair keepout
Routes    a body 0.8 m wide walks between all doorways of a room, measured on the items' real outlines
Roles     each room carries the role keys its purpose requires in docs/city-life-contract.md
"""
from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import math
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import numpy as np
from scipy import ndimage

from tools.shuangjin.common import cache_data
from tools.shuangjin.dressing import compose, library, rooms, shells

ROLES = {"shop": ("counter", "stock"), "living": ("dailyUse", "storage"), "sleep": ("sleep", "belongings"), "kitchen": ("workstation", "materials"), "workshop": ("workstation", "materials"),
         "store": ("cargo", "handling"), "office": ("desk", "records"), "watch": ("desk", "sleep")}
SAME = {"counter": ("service", "counter", "stock", "desk"), "materials": ("materials", "cargo", "handling", "stock"), "workstation": ("workstation", "dailyUse"), "handling": ("handling", "cargo", "materials"),
        "dailyUse": ("dailyUse", "service", "desk", "workstation"), "storage": ("storage", "stock", "belongings"), "stock": ("stock", "materials", "service", "storage"), "desk": ("desk", "service", "workstation", "dailyUse"),
        "records": ("records", "materials", "stock"), "sleep": ("sleep", "dailyUse", "desk"), "belongings": ("belongings", "storage"), "cargo": ("cargo", "stock", "materials")}
V = .02


def world(it):
    """Surface samples in lot-local (east, south, up)."""
    p = library.samples(it.prop) * np.asarray(it.scale if isinstance(it.scale, (tuple, list)) else (it.scale,) * 3)
    if getattr(it, "pitch", 0) or getattr(it, "roll", 0):
        from tools.shuangjin.dressing.footing import rotation
        return rotation(it).apply(p * [1, -1, 1]) + [it.e, it.s, it.z]
    a = math.radians(it.yaw)
    de, ds = p[:, 0], -p[:, 1]
    return np.stack([it.e + de * math.cos(a) - ds * math.sin(a), it.s + de * math.sin(a) + ds * math.cos(a), it.z + p[:, 2]], 1)


def key(p):
    q = np.floor(p / V).astype(np.int64)
    return np.unique((q[:, 0] + 4096) * (1 << 34) + (q[:, 1] + 4096) * (1 << 17) + q[:, 2] + 4096)


def _turn(u, v):
    return u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]


def inside(hull, p, depth):
    """Which points lie deeper than `depth` inside a convex hull given by its corners."""
    q = _planes(np.ascontiguousarray(hull, dtype=float).tobytes())
    return ((p @ q[:, :3].T + q[:, 3]) < -depth).all(1)


@lru_cache(20000)
def _planes(raw):
    from scipy.spatial import ConvexHull
    return ConvexHull(np.frombuffer(raw).reshape(-1, 3)).equations


def check_lot(lot_id, dressed=None):
    out, notes = [], Counter()
    data = {r["id"]: r for r in shells.published()[lot_id]["rooms"]}
    shell = shells.mesh(lot_id)
    hulls = [h * [1, -1, 1] for h in shell.hulls] if shell is not None else []
    top = None
    if shell is not None:
        from tools.shuangjin.dressing.quick import Tris
        t = Tris(shell).p * [1, -1, 1]
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        flat = np.abs(n[:, 2]) > .85 * np.linalg.norm(n, axis=1)
        top = t[flat & (np.linalg.norm(n, axis=1) > 1e-7)]
    for rid, purpose, _, items, _ in dressed or rooms.dress_lot(lot_id)[1]:
        r = data[rid]
        x0, y0, x1, y1 = r["rect"]
        f, c = r["floor"], r["ceiling"]
        P = [world(it) for it in items]
        keys = [None] * len(items)
        blocked = []

        def bad(kind, text, who=()):
            out.append((rid, kind, text, who))
        for i, (it, p) in enumerate(zip(items, P)):
            r_ = compose.info(it.prop)
            lo, hi = p.min(0), p.max(0)
            notes["pieces"] += 1
            if it.kind == "cord":
                if abs(hi[2] - (f + c)) > .03:
                    bad("support", f"cord ends {hi[2] - f - c:+.2f} m from the ceiling")
                continue
            if it.kind != "counter" and (lo[0] < x0 - .03 or hi[0] > x1 + .03 or lo[1] < y0 - .03 or hi[1] > y1 + .03) and it.kind != "built" and "core" not in r_:
                bad("bounds", f"{it.prop} leaves the room by {max(x0 - lo[0], hi[0] - x1, y0 - lo[1], hi[1] - y1):.2f} m", (i,))
            if it.kind == "floor" and abs(lo[2] - f) > .012:
                bad("support", f"{it.prop} floats {lo[2] - f:+.3f} m", (i,))
            if it.kind == "floor" and r_["mount"] == "lean" or it.kind == "wall":
                a = math.radians(it.yaw)
                back = it.s - y0 if it.yaw < 45 or it.yaw > 315 else x1 - it.e if it.yaw < 135 else y1 - it.s if it.yaw < 225 else it.e - x0
                if abs(back) > .06:
                    bad("support", f"{it.prop} stands {back:.2f} m off its wall", (i,))
                del a
            if it.kind == "on":
                b = items[it.base]
                q = P[it.base]
                foot = p[p[:, 2] < it.z + .02] if not r_.get("drape") else p
                near = q[(np.abs(q[:, 2] - it.z) < .016)]
                hit = len(near) and len(np.intersect1d(np.unique(np.floor(foot[:, :2] / .05).astype(int) @ [100003, 1]), np.unique(np.floor(near[:, :2] / .05).astype(int) @ [100003, 1])))
                if not hit:
                    bad("support", f"{it.prop} has nothing under it on {b.prop}", (i,))
            if it.kind in ("built", "counter") and top is not None:
                m = p[(p[:, 2] < it.z + .03) & (p[:, 2] > it.z - .02)][:, :2]
                mid = m.mean(0)
                hit = False
                for q in (mid, *m[:: max(1, len(m) // 12)]):
                    a, b, d = top[:, 0, :2], top[:, 1, :2], top[:, 2, :2]
                    s1 = _turn(b - a, q - a), _turn(d - b, q - b), _turn(a - d, q - d)
                    ok = ((s1[0] >= 0) & (s1[1] >= 0) & (s1[2] >= 0)) | ((s1[0] <= 0) & (s1[1] <= 0) & (s1[2] <= 0))
                    zz = top[ok][:, :, 2].mean(1)
                    if len(zz) and np.abs(zz - it.z).min() < .035:
                        hit = True
                        break
                if not hit:
                    bad("support", f"{it.prop} has no built surface at {it.z - f:.2f} m", (i,))
            for h in hulls:
                a, b = h.min(0), h.max(0)
                if (hi < a + .03).any() or (lo > b - .03).any() or b[2] < f + .08 or b[2] - a[2] < .09 and it.kind == "built":
                    continue
                n = int(inside(h, p[(p > a).all(1) & (p < b).all(1)], .035).sum()) if ((p > a).all(1) & (p < b).all(1)).any() else 0
                if n > max(6, .01 * len(p)):
                    bad("shell", f"{it.prop} runs into the building ({n} samples)", (i,))
                    break
            low = p[p[:, 2] < f + 2.1]
            if len(low) and it.kind not in ("counter",):
                for o in r["openings"]:
                    if o["kind"] in ("door", "open", "stair"):
                        k = o["keepout"]
                        n = int(((low[:, 0] > k[0] + .04) & (low[:, 0] < k[2] - .04) & (low[:, 1] > k[1] + .04) & (low[:, 1] < k[3] - .04) & (low[:, 2] > f + .05)).sum())
                        if n > 3:
                            bad("doors", f"{it.prop} stands in the {o['kind']} on {o['side']}", (i,))
            if not r_.get("flat"):
                blocked.append(low[(low[:, 2] > f + .08) & (low[:, 2] < f + 1.9)][:, :2])
        for i, a in enumerate(items):
            for j in range(i):
                b = items[j]
                if a.kind == "cord" or b.kind == "cord" or a.base == j or b.base == i:
                    continue
                pa, pb = P[i], P[j]
                if (pa.max(0) < pb.min(0) + .005).any() or (pb.max(0) < pa.min(0) + .005).any():
                    continue
                if compose.thin(a.prop) or compose.thin(b.prop):       # feet press into a mat, nothing else may
                    n = len(np.intersect1d(key(pa[pa[:, 2] > f + .055]), key(pb[pb[:, 2] > f + .055])))
                    if n > 14:
                        bad("overlap", f"{a.prop} and {b.prop} meet above the mat")
                    continue
                for q in (i, j):
                    if keys[q] is None:
                        keys[q] = key(P[q])
                n = len(np.intersect1d(keys[i], keys[j], assume_unique=True))
                small = min(len(keys[i]), len(keys[j]))
                if n > max(14, .03 * small):
                    bad("overlap", f"{a.prop} and {b.prop} share {n:.0f} of {small} cells", (i, j))
        out += [(rid, "routes", t, ()) for t in routes(r, blocked, hulls)]
        have = {it.role for it in items if it.role}
        for need in () if "Leave clear" in r.get("note", "") else ROLES.get(purpose, ()):
            if not have & set(SAME[need]):
                bad("roles", f"{purpose} lacks {need}")
        notes["rooms"] += 1
    return lot_id, out, notes


def routes(r, blocked, hulls, cell=.08, radius=.4):
    x0, y0, x1, y1 = r["rect"]
    f = r["floor"]
    n = (int((y1 - y0) / cell) + 1, int((x1 - x0) / cell) + 1)
    b = np.zeros(n, bool)
    base = np.zeros(n, bool)
    yy, xx = np.mgrid[0:n[0], 0:n[1]]
    cx, cy = x0 + (xx + .5) * cell, y0 + (yy + .5) * cell
    for h in hulls:
        a, c = h.min(0), h.max(0)
        if c[2] > f + .25 and a[2] < f + 1.9:
            base |= (cx > a[0]) & (cx < c[0]) & (cy > a[1]) & (cy < c[1])
    b |= base
    for p in blocked:
        i, j = ((p[:, 1] - y0) / cell).astype(int), ((p[:, 0] - x0) / cell).astype(int)
        m = (i >= 0) & (i < n[0]) & (j >= 0) & (j < n[1])
        b[i[m], j[m]] = True

    def groups(g):
        k = int(round(radius / cell))
        free = ~ndimage.binary_dilation(g, structure=compose._disc(k))
        lab, _ = ndimage.label(free, structure=np.ones((3, 3)))
        got = []
        for o in r["openings"]:
            if o["kind"] in ("door", "open", "stair"):
                q = o["keepout"]
                w = lab[max(0, int((q[1] - y0) / cell)):int((q[3] - y0) / cell) + 1, max(0, int((q[0] - x0) / cell)):int((q[2] - x0) / cell) + 1]
                w = w[w > 0]
                got.append(int(np.bincount(w).argmax()) if w.size else -len(got) - 1)
        return got
    was, now = groups(base), groups(b)
    return [f"{len(set(now))} separate parts, {len(set(was))} when empty"] if len(set(now)) > len(set(was)) else []


def unblock(lot_id, dressed, rid):
    """Take the one piece out of the way that opens a closed route, latest first."""
    room = next(r for r in shells.published()[lot_id]["rooms"] if r["id"] == rid)
    items = next(r[3] for r in dressed if r[0] == rid)
    hulls = [h * [1, -1, 1] for h in shells.mesh(lot_id).hulls]
    f = room["floor"]

    def outline(skip):
        out = []
        for i, it in enumerate(items):
            if i in skip or it.kind == "cord" or compose.info(it.prop).get("flat"):
                continue
            p = world(it)
            out.append(p[(p[:, 2] > f + .08) & (p[:, 2] < f + 1.9)][:, :2])
        return out
    for i in sorted((i for i, it in enumerate(items) if it.base is None and it.kind == "floor"), key=lambda i: (items[i].role is not None, -i)):
        gone = {i} | {k for k, it in enumerate(items) if it.base == i}
        gone |= {k for k, it in enumerate(items) if it.base in gone}
        if not routes(room, outline(gone), hulls):
            return gone
    return set()


def prune(lot_id, dressed):
    """Take away what the composer's grid was too coarse to refuse, with everything standing on it. Returns how many pieces went."""
    gone = 0
    found = check_lot(lot_id, dressed)[1]
    faults = [q for q in found if q[3]]
    shut = {q[0] for q in found if q[1] == "routes"}
    for rid, _, _, items, _ in dressed:
        drop = unblock(lot_id, dressed, rid) if rid in shut else set()
        for q in faults:
            if q[0] != rid or drop & set(q[3]):
                continue
            weight = lambda i: (sum(1 for it in items if it.base == i), items[i].role is not None, -i)  # noqa: E731
            drop.add(min(q[3], key=weight))
        while True:
            more = {i for i, it in enumerate(items) if it.base in drop} - drop
            if not more:
                break
            drop |= more
        if drop:
            keep = [i for i in range(len(items)) if i not in drop]
            at = {i: k for k, i in enumerate(keep)}
            for i in keep:
                if items[i].base is not None:
                    items[i].base = at[items[i].base]
            items[:] = [items[i] for i in keep]
            gone += len(drop)
    return gone


def _one(job):
    try:
        return check_lot(*job)
    except Exception:
        import traceback
        return job[0], [(job[0], "error", traceback.format_exc()[-500:], ())], Counter()


def main(ids):
    library.catalog()
    if ids:
        jobs = [(i, None) for i in ids]
    else:
        d = cache_data.loads(rooms.OUT.read_bytes())
        jobs = sorted(d.items())
    with ProcessPoolExecutor(min(7, len(jobs))) as ex:
        res = list(ex.map(_one, jobs, chunksize=2))
    faults = [q for r in res for q in r[1]]
    n = sum((r[2] for r in res), Counter())
    promises = library.check()
    print(f"{len(res)} lots, {n['rooms']} rooms, {n['pieces']} pieces, {len(faults)} faults, prop library: {len(promises)} faults")
    print(dict(Counter(q[1] for q in faults)))
    for q in (faults if ids else faults[:60]):
        print("  ", *q[:3])
    c = Counter((q[1], " ".join(w for w in q[2].split() if not any(ch.isdigit() for ch in w))) for q in faults)
    for (k, t), m in c.most_common(25):
        print(f"{m:5d} {k}: {t}")
    return 1 if faults or promises else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
