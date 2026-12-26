"""Check the dressed rooms against real geometry, not against the composer's own bookkeeping.

  python -m tools.shuangjin.dressing.verify            every lot, needs a full rooms.py run first
  python -m tools.shuangjin.dressing.verify D4-12 ...   composes and checks the named lots

Support   floor pieces stand on the published floor, small things on a surface that exists in the mesh below them, wall pieces
          touch their wall, hung pieces have cords that reach the ceiling
Bounds    every vertex inside the clear room
Wall      no corner of a piece more than 1 mm behind the wall face it stands or hangs at, measured on the shell's own triangles
Overlap   surface samples of neighbours and of the shell's collision hulls do not share space, and no piece reaches into another where
          its surface lies all round: a post inside a trunk shares hardly a cell with the bark
Doors     no geometry below 2.1 m in any door, open bay or stair keepout, nor anywhere a hinged leaf passes on its way open
Routes    a body 0.8 m wide walks between all doorways of a room, measured on the items' real outlines
Stairs    the same to every stair opening. In the landmarks a load 1.2 m wide reaches the foot and the head of each flight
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

from tools.shuangjin.common import cache_data, frame
from tools.shuangjin.dressing import compose, library, rooms, shells, ways

ROLES = {"shop": ("counter", "stock"), "living": ("dailyUse", "storage"), "sleep": ("sleep", "belongings"), "kitchen": ("workstation", "materials"), "workshop": ("workstation", "materials"),
         "store": ("cargo", "handling"), "office": ("desk", "records"), "watch": ("desk", "sleep")}
SAME = {"counter": ("service", "counter", "stock", "desk"), "materials": ("materials", "cargo", "handling", "stock"), "workstation": ("workstation", "dailyUse"), "handling": ("handling", "cargo", "materials"),
        "dailyUse": ("dailyUse", "service", "desk", "workstation"), "storage": ("storage", "stock", "belongings"), "stock": ("stock", "materials", "service", "storage"), "desk": ("desk", "service", "workstation", "dailyUse"),
        "records": ("records", "materials", "stock"), "sleep": ("sleep", "dailyUse", "desk"), "belongings": ("belongings", "storage"), "cargo": ("cargo", "stock", "materials")}
V = .02
GRID, INSIDE = .03, 6                          # at most 6 cells of 3 cm of one piece may lie deeper than that inside another
WALL = .001                                    # a piece may touch a wall face, not enter it
LIMIT = .01                                    # R-12: support error on the exact geometry, metres
SHARE, CELLS = .03, 14                         # overlap allowance: up to 14 cells of 2 cm, or 3 % of the smaller piece, may be shared


def bearing(items, r, top=None):
    """Exact support error of every standing or resting piece: [(index, prop, metres)]. Floors and prop tops are read from their
    own numbers, built-in shelves from the shell mesh. The sampled contact test above says only that something is there."""
    out = []
    for i, it in enumerate(items):
        lo = compose.info(it.prop)["min"][2] * (it.scale[2] if isinstance(it.scale, (tuple, list)) else it.scale)
        if it.kind == "floor":
            out.append((i, it.prop, it.z + (0 if compose.info(it.prop).get("drape") else lo) - r["floor"]))
        elif it.kind == "on":
            b = items[it.base]
            z = b.scale[2] if isinstance(b.scale, (tuple, list)) else b.scale
            out.append((i, it.prop, min((it.z - b.z - t[4] * z for t in compose.info(b.prop)["tops"]), key=abs, default=9.0)))
        elif it.kind in ("built", "counter") and top is not None:
            out.append((i, it.prop, built_gap(it, top)))
    return out


def built_gap(it, top):
    """Smallest height difference to a level shell face under the middle or the rim of a piece."""
    m = world(it)
    m = m[(m[:, 2] < it.z + .03) & (m[:, 2] > it.z - .02)][:, :2]
    if not len(m):
        return 9.0
    best = 9.0
    a, b, d = top[:, 0, :2], top[:, 1, :2], top[:, 2, :2]
    for q in (m.mean(0), *m[:: max(1, len(m) // 12)]):
        w = _turn(b - a, d - a)
        u, v = _turn(q - a, d - a), _turn(b - a, q - a)
        ok = np.abs(w) > 1e-9
        u, v = np.where(ok, u / np.where(ok, w, 1), -1), np.where(ok, v / np.where(ok, w, 1), -1)
        hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        if hit.any():
            z = top[hit]
            g = it.z - (z[:, 0, 2] + u[hit] * (z[:, 1, 2] - z[:, 0, 2]) + v[hit] * (z[:, 2, 2] - z[:, 0, 2]))
            best = min(best, float(g[np.abs(g).argmin()]), key=abs)
    return best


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


def corners(it):
    """Exact corners and edge points of an upright piece in lot-local (east, south, up). samples() rounds to 13 mm."""
    p = library.corners(it.prop) * np.asarray(it.scale if isinstance(it.scale, (tuple, list)) else (it.scale,) * 3)
    a = math.radians(it.yaw)
    return np.stack([it.e + p[:, 0] * math.cos(a) + p[:, 1] * math.sin(a), it.s + p[:, 0] * math.sin(a) - p[:, 1] * math.cos(a), it.z + p[:, 2]], 1)


@lru_cache(4)
def faces(lot_id):
    """(triangles, unit normals) of a shell in lot-local east, south, up."""
    from tools.shuangjin.dressing.quick import Tris
    t = Tris(shells.mesh(lot_id)).p * [1, -1, 1]
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    size = np.linalg.norm(n, axis=1)
    return t[size > 1e-9], (n / np.maximum(size, 1e-12)[:, None])[size > 1e-9]


def in_wall(lot_id, r, items):
    """[(index, metres, (east, south) out of the wall)] of pieces whose corners lie behind the face of one of the room's four walls."""
    t, n = faces(lot_id)
    t, n = (q[(t[..., 2].max(1) > r["floor"] + .02) & (t[..., 2].min(1) < r["floor"] + r["ceiling"])] for q in (t, n))
    x0, y0, x1, y1 = r["rect"]
    out = []
    for ax, side, sign in ((1, y0, 1), (1, y1, -1), (0, x0, 1), (0, x1, -1)):
        wall = t[(np.abs(t[..., ax] - side).max(1) < .05) & (np.abs(n[:, ax]) > .9)]
        for i, it in enumerate(items):
            c = it.corners()[:, ax]
            if not len(wall) or it.kind in ("cord", "counter", "built") or ((c - side) * sign).min() > .05:
                continue
            p = corners(it)
            p = p[(p[:, ax] - side) * sign < .05]
            u = [1 - ax, 2]
            w = wall[((wall[..., u].max(1) > p[:, u].min(0, initial=9e9)) & (wall[..., u].min(1) < p[:, u].max(0, initial=-9e9))).all(1)]
            if not len(p) or not len(w):
                continue
            a, b, c = w[:, 0], w[:, 1], w[:, 2]
            area = _turn((b - a)[:, u], (c - a)[:, u])
            deep = 0.
            for q in np.array_split(p, len(p) // 500 + 1):
                d = q[:, None, u] - a[None][..., u]
                v1 = (d[..., 0] * (c - a)[:, u[1]] - d[..., 1] * (c - a)[:, u[0]]) / area
                v2 = ((b - a)[:, u[0]] * d[..., 1] - (b - a)[:, u[1]] * d[..., 0]) / area
                hit = (v1 >= 0) & (v2 >= 0) & (v1 + v2 <= 1)
                face = a[:, ax] + v1 * (b - a)[:, ax] + v2 * (c - a)[:, ax]
                deep = max(deep, float(np.where(hit, (face - q[:, ax][:, None]) * sign, 0).max()))
            if deep > 0:
                out.append((i, deep, (sign, 0) if ax == 0 else (0, sign)))
    return out


class Solid:
    """A piece as 3 cm cells of its surface, to ask how much of another lies inside it."""

    def __init__(self, p):
        self.lo, self.hi = p.min(0), p.max(0)
        c = np.floor(p / GRID).astype(np.int64)
        self.c = c[np.unique(c @ [1 << 42, 1 << 21, 1], return_index=True)[1]]
        self.columns = {}

    def column(self, ax):
        """First and last cell of the surface in every column along an axis."""
        if ax not in self.columns:
            a, b = (i for i in range(3) if i != ax)
            k = self.c[:, a] * (1 << 21) + self.c[:, b]
            o = np.lexsort((self.c[:, ax], k))
            u, first = np.unique(k[o], return_index=True)
            z = self.c[o, ax]
            self.columns[ax] = a, b, u, z[first], z[np.r_[first[1:], len(k)] - 1]
        return self.columns[ax]

    def swallows(self, other, axes=(2, 0, 1)):
        """Cells of the other piece with this surface above and below them, before and behind, left and right, a cell or more away. Without
        axis 2 the solid may be open above and below, like a trunk."""
        p = other.c[((other.c > np.floor(self.lo / GRID)) & (other.c < np.floor(self.hi / GRID))).all(1)]
        for ax in axes:
            if not len(p):
                return 0
            a, b, u, lo, hi = self.column(ax)
            k = p[:, a] * (1 << 21) + p[:, b]
            j = np.minimum(np.searchsorted(u, k), len(u) - 1)
            p = p[(u[j] == k) & (lo[j] + 1 < p[:, ax]) & (hi[j] - 1 > p[:, ax])]
        return len(p)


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


def check_lot(lot_id, dressed=None, evidence=None, stairs=True):
    """evidence, a dict of lists, also collects every bearing and every shared cell, accepted or not."""
    out, notes = [], Counter()
    data = {r["id"]: r for r in shells.published()[lot_id]["rooms"]}
    shell = shells.mesh(lot_id)
    lot = rooms.lots()[lot_id]
    leaves = shells.swings(lot)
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
        solid = [None] * len(items)
        blocked = []
        if evidence is not None:
            for i, prop, gap in bearing(items, r, top):
                evidence["support"].append((rid, i, prop, items[i].kind, round(gap, 5)))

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
                for leaf in leaves:
                    m = low[low[:, 2] > f + .06]
                    n = int(shells.swept(leaf, m[:, 0], m[:, 1]).sum()) if abs(leaf[1] - f) < .3 else 0
                    if n > 3:
                        bad("doors", f"{it.prop} stands in the swing of {leaf[0]} ({n} samples)", (i,))
                        break
                if not r["storey"] and lot_id not in shells.LANDMARKS and it.kind != "counter" and ways.stops_a_body(it.prop):
                    e, s = frame.lot_to_plan(lot, p[:, 0], p[:, 1])
                    got = [q for q in ways.names(e, s, p[:, 2] + lot["floor"]) if q[1] > 3]
                    if got:
                        bad("routes", f"{it.prop} stands in {got[0][0]} ({got[0][1]} samples)", (i,))
            if not r_.get("flat"):
                blocked.append(low[(low[:, 2] > f + .08) & (low[:, 2] < f + 1.9)][:, :2])
        for i, deep, _ in in_wall(lot_id, r, items) if shell is not None else ():
            if deep > WALL:
                bad("wall", f"{items[i].prop} is {deep * 1000:.1f} mm inside a wall")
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
                if evidence is not None and n:
                    evidence["overlap"].append((rid, a.prop, b.prop, n, small))
                if n > max(CELLS, SHARE * small):
                    bad("overlap", f"{a.prop} and {b.prop} share {n:.0f} of {small} cells", (i, j))
                    continue
                for q in (i, j):
                    solid[q] = solid[q] or Solid(P[q])
                n = max(solid[i].swallows(solid[j]), solid[j].swallows(solid[i]))
                if n > INSIDE:
                    bad("overlap", f"{a.prop} and {b.prop} stand {n} cells inside each other", (i, j))
        kind = "stairs" if any(o["kind"] == "stair" for o in r["openings"]) else "routes"
        out += [(rid, kind, t, ()) for t in routes(r, blocked, hulls)]
        have = {it.role for it in items if it.role}
        for need in () if "Leave clear" in r.get("note", "") else ROLES.get(purpose, ()):
            if not have & set(SAME[need]):
                bad("roles", f"{purpose} lacks {need}")
        notes["rooms"] += 1
    if stairs and lot_id in shells.LANDMARKS:
        whole = dressed or rooms.dress_lot(lot_id)[1]
        out += [(lot_id, "stairs", t, ()) for t in stair_ways(lot_id, whole, evidence)]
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


ROUND = 2.5                                    # metres round a goal that a stair has to serve when furniture stands on the goal itself
SERVED, LEFT = .9, .25                         # share of the floor still free there that must be within reach, and of the empty floor that must be left


def standing(tri, level, window, ground, load):
    """Clear width in metres round every cell of a window, by the measure of arch/landmarks/stairways.width."""
    from tools.shuangjin.arch.landmarks import stairways as w
    free = ~w.draw(tri, level + w.SHIN, level + load, window)
    if ground:
        flat = np.ptp(tri[..., 2], axis=1) < .02
        up = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2] > 0
        floor = np.pad(w.draw(tri[flat & up], level - w.LEVEL, level + w.LEVEL, window), 8)
        free &= ndimage.binary_closing(floor, iterations=4)[8:-8, 8:-8]
    return ndimage.distance_transform_edt(np.pad(free, 1))[1:-1, 1:-1] * w.CELL * 2 - w.CELL


def goal_way(tri, bare, level, start, goal, ground, load, least):
    """-> (widest way from a stair end to a goal, note). A goal is a mark on an empty plan, and a table may stand right on it. Then the
    stair has to serve the floor round that table instead: of all floor within ROUND that a carrier reaches in the empty building and can
    still stand on, nine tenths must be within reach, and a quarter of the empty floor must be left at all. A row of cupboards cuts the
    far side off and fails, a table one can walk round passes. A goal that is free to stand on is judged as it is."""
    from tools.shuangjin.arch.landmarks import stairways as w
    fits = least - 2 * w.CELL
    direct = w.width(tri, level, start, goal, ground, load)[0]
    if direct >= fits:
        return direct, ""
    pts = np.array([start[:2], start[2:], goal])
    window = (*(pts.min(0) - ROUND - 1.5), *(pts.max(0) + ROUND + 1.5))
    now, was = (standing(t, level, window, ground, load) for t in (tri, bare))
    cell = lambda p: tuple(np.clip(np.round((np.asarray(p) - window[:2]) / w.CELL).astype(int), 0, np.array(now.shape[::-1]) - 1)[::-1])  # noqa: E731
    if now[cell(goal)] >= fits or was[cell(goal)] < fits:
        return direct, ""
    (i0, j0), (i1, j1) = cell(np.minimum(start[:2], start[2:])), cell(np.maximum(start[:2], start[2:]))
    door = np.zeros(now.shape, bool)
    door[i0:i1 + 1, j0:j1 + 1] = True
    disc = w.near(now.shape, cell(goal), ROUND)

    def reach(room, width):
        lab, _ = ndimage.label(room >= width)
        return np.isin(lab, np.unique(lab[door & (lab > 0)])) & (lab > 0)

    def served(width):
        asked = reach(was, width) & disc
        still = asked & (now >= width)
        return int(asked.sum()), int(still.sum()), int((reach(now, width) & still).sum())
    ok = lambda n: n[0] > 0 and n[1] >= LEFT * n[0] and n[2] >= SERVED * n[1]  # noqa: E731
    asked, still, got = served(fits)
    note = f"goal ({goal[0]:g}, {-goal[1]:g}) lies under furniture. Within {ROUND:g} m {still / max(asked, 1):.0%} of the floor is left to stand on and {got / max(still, 1):.0%} of that is within reach"
    if not ok((asked, still, got)):
        return min(direct, fits - w.CELL), note
    good, bad = fits, float(max(fits, now[door].max())) + w.CELL
    while bad - good > w.CELL / 2:
        mid = (good + bad) / 2
        good, bad = (mid, bad) if ok(served(mid)) else (good, mid)
    return good, note


def stair_ways(lot_id, dressed, evidence=None):
    """Loads go up and down the landmark stairs, so what stands in the rooms may not narrow the way to a foot or a head below what
    arch/landmarks/stairways.py asks of the empty building (1.2 m, the signal keeper 0.9 m). In front of the first tread and behind the last
    one that width must also stay free in one strip over the whole depth of a carrier. The architects' own render triangles and
    ours are measured together, from the cached shells: no export is needed. Ordinary houses keep 0.8 m, see routes()."""
    from tools.shuangjin.arch.landmarks import stairways
    from tools.shuangjin.dressing.quick import Tris
    name = shells.LANDMARKS.get(lot_id)
    if (name, lot_id) not in stairways.LOT.values():
        return []
    props = []
    for *_, items, _ in dressed:
        for it in items:
            if it.kind == "cord" or compose.thin(it.prop):
                continue
            a = math.radians(it.yaw)
            p = library._tris(it.prop) * np.asarray(it.scale if isinstance(it.scale, (tuple, list)) else (it.scale,) * 3)
            de, ds = p[..., 0], -p[..., 1]
            props.append(np.stack([it.e + de * math.cos(a) - ds * math.sin(a), -(it.s + de * math.sin(a) + ds * math.cos(a)), it.z + p[..., 2]], -1))
    bare = {"shell": Tris(shells.mesh(lot_id)).p}
    out, empty = [], None
    full = {**bare, "props": np.concatenate(props)} if props else bare
    plan = [q for q in zip(stairways.TIMBER, stairways.ROUTES, strict=True) if stairways.LOT[q[0][0].split("_")[0]][0] == name]
    load, least = stairways.KEEPER.get(name, (stairways.LOAD, stairways.CARRIER))
    furnished = np.concatenate(list(full.values()))
    for i, row in enumerate(stairways.survey({"parts": full}, name)):
        notes = []
        flight, (wide, foot, head) = plan[i]
        for end, start, level in zip(("foot", "head"), stairways.ends(flight, wide), flight[4:6]):
            strip, bare_strip = (stairways.lane(t, level, start, flight[3], load) for t in (furnished, bare["shell"]))
            if strip < min(least, bare_strip) - 2 * stairways.CELL:      # what the building itself takes is not ours to answer for
                out.append(f"{row['flight'][0]} stair: a strip of {strip:.2f} m is free across the {end} near ({(start[0] + start[2]) / 2:.2f}, "
                           f"{-(start[1] + start[3]) / 2:.2f}), {bare_strip:.2f} m when empty")
        if not row["ok"]:
            tri = furnished
            for end, start, level, goals in zip(("foot", "head"), stairways.ends(flight, wide), flight[4:6], (foot, head)):
                if row[end] < least - 2 * stairways.CELL:
                    got = [goal_way(tri, bare["shell"], level, start, g, end == "head" or name != "den", load, least) for g in goals]
                    row[end] = min(w for w, _ in got)
                    notes += [f"{end}: {n}" for _, n in got if n]
            row["ok"] = min(row["foot"], row["head"]) >= least - 2 * stairways.CELL
        if evidence is not None:
            evidence["stairs"].append((lot_id, *row["flight"], round(row["foot"], 3), round(row["head"], 3), "; ".join(notes)))
        if row["ok"]:
            continue
        empty = empty or stairways.survey({"parts": bare}, name)       # only what furniture takes away is ours to answer for
        for end, at in zip(("foot", "head"), row["at"]):
            if row[end] < empty[i][end] - 2 * stairways.CELL and row[end] < least - 2 * stairways.CELL:
                out.append(f"{row['flight'][0]} stair: {row[end]:.2f} m at the {end} near ({at[0]}, {-at[1]:.2f}), {empty[i][end]:.2f} m when empty")
    return out


def unblock(lot_id, dressed, rid):
    """Take the one piece out of the way that opens a closed route, latest first. If no single piece does, the latest whole job goes:
    a wheel, its stool and its basket can shut a stair together."""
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
    jobs = []
    for i, it in enumerate(items):
        if it.base is None and it.kind == "floor":
            if jobs and items[jobs[-1][-1]].tag == it.tag and all(items[k].base is not None or items[k].kind == "cord" for k in range(jobs[-1][-1] + 1, i)):
                jobs[-1].append(i)
            else:
                jobs.append([i])
    for job in reversed([j for j in jobs if len(j) > 1]):
        gone = set(job)
        while more := {k for k, it in enumerate(items) if it.base in gone} - gone:
            gone |= more
        if not routes(room, outline(gone), hulls):
            return gone
    return set()


def prune(lot_id, dressed):
    """Take away what the composer's grid was too coarse to refuse, with everything standing on it. Returns how many pieces went."""
    gone = 0
    found = check_lot(lot_id, dressed, stairs=False)[1]              # a narrowed stair is reported, never solved by deleting
    faults = [q for q in found if q[3]]
    shut = {q[0] for q in found if q[1] in ("routes", "stairs") and not q[3]}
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
    seen = {"support": [], "overlap": [], "stairs": []}
    try:
        return *check_lot(*job, seen), seen
    except Exception:
        import traceback
        return job[0], [(job[0], "error", traceback.format_exc()[-500:], ())], Counter(), seen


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
    support = [q for r in res for q in r[3]["support"]]
    shared = [q for r in res for q in r[3]["overlap"]]
    flights = [q for r in res for q in r[3]["stairs"]]
    loose = [q for q in support if not abs(q[4]) <= LIMIT + 1e-9]
    faults += [(rid, "support", f"{prop} bears {gap * 100:+.1f} cm off its {'floor' if kind == 'floor' else 'surface'}", (i,)) for rid, i, prop, kind, gap in loose]
    print(f"{len(res)} lots, {n['rooms']} rooms, {n['pieces']} pieces, {len(faults)} faults, prop library: {len(promises)} faults")
    print(dict(Counter(q[1] for q in faults)))
    for q in (faults if ids else faults[:60]):
        print("  ", *q[:3])
    c = Counter((q[1], " ".join(w for w in q[2].split() if not any(ch.isdigit() for ch in w))) for q in faults)
    for (k, t), m in c.most_common(25):
        print(f"{m:5d} {k}: {t}")
    print(f"exact support: {len(support)} bearings, {len(loose)} over {LIMIT * 100:.0f} cm, worst accepted {max([abs(q[4]) for q in support if q not in loose] or [0]) * 1000:.1f} mm")
    if not ids:                                # the full run is release evidence. Named lots are a working check
        from tools.shuangjin.dressing import evidence, inputs
        tables = [inputs.folder("Placements") / f"{t}.json" for t in ("rooms_houses", "rooms_landmarks")]
        rooms_out = [frame.STAGE / "Placements" / f"rooms_dressing_D{k}.json" for k in range(1, 7)]
        evidence.write("verify", [f"{len(res)} lots, {n['rooms']} rooms, {n['pieces']} pieces, {len(faults)} faults, {len(promises)} prop library faults", "", "faults (room, kind, what)", *(f"{q[0]}  {q[1]}  {q[2]}" for q in faults), "",
                                  "prop library", *promises, "", "bearings (room, piece, prop, kind, metres off its support)", *("  ".join(map(str, q)) for q in support), "",
                                  "shared 2 cm cells between neighbours, accepted ones included (room, piece, piece, shared, cells of the smaller)", *("  ".join(map(str, q)) for q in shared), "",
                                  "furnished landmark stairs (lot, mesh, x, y, yaw, widest way at the foot, at the head, metres, goals judged beside furniture)", *("  ".join(map(str, q)) for q in flights)],
                       {"lots": len(res), "rooms": n["rooms"], "pieces": n["pieces"], "faults": len(faults), "faultKinds": dict(Counter(q[1] for q in faults)), "libraryFaults": len(promises), "bearings": len(support), "over1cm": len(loose),
                        "pairsSharingCells": len(shared), "requiredObjects": sum(q[1] == "roles" for q in faults), "routes": sum(q[1] == "routes" for q in faults), "stairs": sum(q[1] == "stairs" for q in faults), "landmarkFlights": len(flights)},
                       {"support_m": LIMIT, "overlap_cell_m": V, "overlap_allowance": f"max({CELLS} cells, {SHARE:.0%} of the smaller piece)", "shell_depth_m": .035, "route_body_m": .8, "landmark_stair_m": 1.2, "signal_stair_m": .9, "route_cell_m": .08, "door_head_m": 2.1, "door_swing_deg": shells.SWING},
                       [rooms.OUT, *tables, *(inputs.folder("Placements") / f"{t}.json" for t in ("doors_houses", "doors_landmarks")), *rooms_out, library.CACHE / "catalog.json", *evidence.sources(), *evidence.shells()])
    return 1 if faults or promises else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
