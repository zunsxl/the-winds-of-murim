"""Terrain meshes, group Terrain. Runs inside Blender:

  python tools/shuangjin/common/dcc.py blender tools/shuangjin/survey/terrain.py [part/parts | name ...] [--check] [--views name ...]

The plan is cut along every street edge, pad, court, terrace, contour and bank with a constrained triangulation, so walls
stand on true vertical faces. Each triangle takes its heights from its own side of the cut.
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from tools.shuangjin.common.frame import CENTRE, load_city  # noqa: E402
from tools.shuangjin.common.meshkit import Mesh, write_manifest  # noqa: E402
from tools.shuangjin.survey import forks, ground  # noqa: E402
from tools.shuangjin.survey.geom import area, lot_rect, resample, seg_dist  # noqa: E402
from tools.shuangjin.survey.noise import fbm, value  # noqa: E402

E0, S0, E1, S1 = ground.EXTENT
FINE = (-19.0, -97.0, 493.0, 671.0)
NUDGE = 0.012
CDT_EPSILON = .004
BLUFF = 1.4                                                       # rise per metre from which bare ground is rock, give or take .15


def tiles() -> list[tuple[str, float, float, float]]:
    out = []
    for j in range(8):
        for i in range(8):
            e, s = E0 + 128 * i, S0 + 128 * j
            if e >= E1 or s >= S1:
                continue
            if FINE[0] <= e < FINE[2] and FINE[1] <= s < FINE[3]:
                for b in range(2):
                    for a in range(2):
                        out.append((f"SM_Terrain_{2 * i + a:02d}_{2 * j + b:02d}", e + 64 * a, s + 64 * b, 64.0))
            else:
                out.append((f"SM_Terrain_{2 * i:02d}_{2 * j:02d}", e, s, 128.0))
    return out


def hairpin_cuts(street):
    """Keep the two grades of a tight switchback from sharing a triangle across the walking line."""
    if street["kind"] != "ramp":
        return
    points = np.array(street["points"])[:, :2]
    for a, b, c in zip(points, points[1:], points[2:]):
        legs = np.array([a - b, c - b])
        lengths = np.linalg.norm(legs, axis=1)
        if lengths.min() == 0:
            continue
        unit = legs / lengths[:, None]
        if unit[0] @ unit[1] <= .5:  # Only acute returns under 60 degrees.
            continue
        # Pin both centrelines for two road widths on either side of the turn.
        ends = b + unit * np.minimum(lengths, 2 * street["width"])[:, None]
        line = resample(np.array([ends[0], b, ends[1]]), .5)
        yield from zip(line, line[1:])


def snap_cut_tips(lines, box):
    """Collapse a sub-tolerance V straddling a tile boundary onto the shared cut.

    Two nearby crossings of the same corner can form a triangle too thin for
    the CDT. Losing it leaves the retaining slot open on one of the tiles.
    Leave single intersections and genuinely separate cuts in place.
    """
    points = lines.reshape(-1, 2)
    for axis, edge in ((0, box[0]), (0, box[2]), (1, box[1]), (1, box[3])):
        delta = points[:, axis] - edge
        across = (delta * delta[np.arange(len(points)) ^ 1] < 0) & (abs(delta) < CDT_EPSILON)
        tips = {}
        for i in np.flatnonzero(across):
            direction = points[i ^ 1] - points[i]
            shift = direction * (delta[i] / direction[axis])
            if np.linalg.norm(shift) < CDT_EPSILON:
                tips.setdefault(tuple(points[i]), []).append(shift[1 - axis])
        for tip, offsets in tips.items():
            if len(offsets) > 1 and 0 < np.ptp(offsets) < CDT_EPSILON:
                points[np.all(points == tip, axis=1), axis] = edge


def weld_border_splits(lines, box):
    """Two nearly collinear cuts can split the same edge a few float ulps apart.

    Round only their shared boundary point. Moving the original end would also
    move a building pad or approach. Both tiles choose the smaller coordinate.
    """
    for axis, edge in ((0, box[0]), (0, box[2]), (1, box[1]), (1, box[3])):
        points = sorted((p for segment in lines for p in segment if abs(p[axis] - edge) < 1e-9),
                        key=lambda p: p[1 - axis])
        for a, b in zip(points, points[1:]):
            if b[1 - axis] - a[1 - axis] < .00004:
                b[1 - axis] = a[1 - axis]


def clear_corner(point, axis, box, direction):
    """Where a cut crosses a tile border, keep the crossing out of reach of the corner where four tiles meet.

    Closer than the CDT tolerance the corner collapses onto the cut. If the ground steps there, the upright end of the
    step then lies on two borders at once, and the tile round the corner has nothing to match it. axis is the border's
    own axis. The four tiles share the corner and the cut, so all of them move the crossing by the same few millimetres.
    """
    other = 1 - axis
    for corner in (box[other], box[other + 2]):
        off = point[other] - corner
        if abs(off) < 2 * CDT_EPSILON:
            if off == 0:                                              # straight through: pass on the north-west or north-east side
                off = -1 if other == 1 else math.copysign(1, direction[0] * direction[1])
            point[other] = corner + math.copysign(2 * CDT_EPSILON, off)
    return point


class Cutter:
    """Every line the ground is cut along, with the hidden slots behind masonry."""

    def __init__(self, city, g):
        from tools.shuangjin.survey import build_city as bc
        lines = [np.array([a, b]) for a, b in bc.street_outline(city["streets"], city["courts"], g.rings)]
        rim = ground.RIM                                              # inner line where the paving bed drops
        slim = [{**st, "width": st["width"] - 2 * rim} for st in city["streets"]]
        yards = [{**c, "e": c["e"] + rim, "s": c["s"] + rim, "w": c["w"] - 2 * rim, "d": c["d"] - 2 * rim} for c in city["courts"]]
        lines += [np.array([a, b]) for a, b in bc.street_outline(slim, yards, g.rings)]
        inset = [np.array([(c["e"], c["s"]), (c["e"] + c["w"], c["s"]), (c["e"] + c["w"], c["s"] + c["d"]), (c["e"], c["s"] + c["d"])], float)
                 for c in yards]
        for t in city["terraces"]:
            p = np.array(t["poly"], float)
            p = p if area(p) > 0 else p[::-1]
            u = np.roll(p, -1, axis=0) - p
            u /= np.hypot(*u.T)[:, None]
            n = np.stack([-u[:, 1], u[:, 0]], 1)                      # inward for this winding
            m = n + np.roll(n, 1, axis=0)
            inset.append(p + m * (rim / np.maximum(np.sum(m * n, 1), 0.3))[:, None])
        for p in inset:
            r = resample(np.vstack([p, p[:1]]), 2.0)
            lines += [np.array([a, b]) for a, b in zip(r, r[1:])]
        for st in city["streets"]:                                   # cut across at every change of grade
            lines += [np.array([a, b]) for a, b in hairpin_cuts(st)]
            p = np.array(st["points"], float)
            for i in range(1, len(p) - 1):
                u = p[i + 1, :2] - p[i - 1, :2]
                u = np.array([-u[1], u[0]]) / max(np.hypot(*u), 1e-6) * (st["width"] / 2 + (0.46 if st["kind"] == "stair" else 0.01))
                r = resample(np.array([p[i, :2] - u, p[i, :2], p[i, :2] + u]), 0.5)       # a vertex on the junction itself
                lines += [np.array([q0, q1]) for q0, q1 in zip(r, r[1:])]
        for st in city["streets"]:                                   # the notch the boat stair takes out of the bank road
            if st["source"] == ground.BOAT_STAIR:
                t = np.linspace(0, 2 * math.pi, 25)
                r = np.array(st["points"][0][:2]) + st["width"] / 2 * np.stack([np.cos(t), np.sin(t)], 1)
                lines += [np.array([p, q]) for p, q in zip(r, r[1:])]
        lines += [np.array([a, b]) for a, b in forks.cuts(g)]          # the drop between two ways that part, under its wall
        for r, a, b, u in g.flights:                                  # the bed cut for each flight and its cheek walls
            n = np.array([-u[1], u[0]]) * r
            lo, hi = a[:2] - u * ground.FOOT, b[:2] + u * ground.HEAD
            q = [lo - n, hi - n, hi + n, lo + n]
            lines += [np.array([q[k], q[(k + 1) % 4]]) for k in range(4)]
        polys = [np.array(t["poly"], float) for t in city["terraces"]]
        polys += [np.array([(c["e"], c["s"]), (c["e"] + c["w"], c["s"]), (c["e"] + c["w"], c["s"] + c["d"]), (c["e"], c["s"] + c["d"])], float)
                  for c in city["courts"]]
        for x in city["lots"]:
            polys += [lot_rect(x), lot_rect(x, (-ground.SILL,) * 4), lot_rect(x, x["pad"]["margin"])]
            q = ground.approach_poly(x)
            if q is not None:
                polys.append(q)
        for p in polys:
            r = resample(np.vstack([p, p[:1]]), 2.0)
            lines += [np.array([a, b]) for a, b in zip(r, r[1:])]
        lines += [np.array([a, b]) for a, b in bc.contour_pieces(g.base)]
        c = g.coast
        lines += [np.array([a, b]) for a, b in zip(c["a"], c["b"])]
        quads = []
        masonry = [r["line"] for r in city["retaining"] if r["kind"] in ("garden", "retaining")]
        masonry += [r["line"] for r in city["banks"] if r["kind"] in ("quay", "landing")]
        for ln in masonry:
            p = np.array(ln, float)
            d = np.diff(p[:, :2], axis=0)
            d /= np.maximum(np.hypot(*d.T)[:, None], 1e-9)
            n = np.stack([-d[:, 1], d[:, 0]], 1)                    # to the right, the high side
            m = np.vstack([n[:1], (n[1:] + n[:-1]), n[-1:]])
            m /= np.maximum(np.hypot(*m.T)[:, None], 1e-6)
            k = np.ones(len(p))
            k[1:-1] = 1 / np.maximum(0.5, np.sum(m[1:-1] * n[1:], 1))
            back = p[:, :2] + m * (ground.SLOT * k)[:, None]
            front = p[:, :2] - m * (0.08 * k)[:, None]           # the drawn face was simplified by up to 6 cm
            for i in range(len(p) - 1):
                if math.dist(p[i, :2], p[i + 1, :2]) < 0.05:
                    continue
                quads.append((np.array([front[i], front[i + 1], back[i + 1], back[i]]), p[i, 3] - 0.04, p[i + 1, 3] - 0.04))
                lines += [np.array([front[i], front[i + 1]]), np.array([back[i], back[i + 1]])]
            lines += [np.array([front[0], back[0]]), np.array([front[-1], back[-1]])]
        for c in city.get("shafts", []):
            a = np.linspace(0, 2 * math.pi, 33)
            r = np.stack([c["e"] + c["radius"] * np.cos(a), c["s"] + c["radius"] * np.sin(a)], 1)
            lines += [np.array([p, q]) for p, q in zip(r, r[1:])]
        bw = next(w for w in city["walls"] if w["id"] == "Bank wall")
        p = np.array(bw["line"], float)
        for a, b in zip(p, p[1:]):
            lines.append(np.array([a[:2], b[:2]]))
        a, b = (np.array(q, float) for q in city["berm"]["line"])
        n = np.array([-(b - a)[1], (b - a)[0]]) / np.hypot(*(b - a)) * city["berm"]["offset"]      # landward
        r = resample(np.array([a + n, b + n]), 2.0)
        lines += [np.array([p, q]) for p, q in zip(r, r[1:])]
        self.lines = np.array(lines)
        self.quads = quads
        self.lo, self.hi = self.lines.min(1), self.lines.max(1)
        self.qlo = np.array([q[0].min(0) for q in quads])
        self.qhi = np.array([q[0].max(0) for q in quads])

    def within(self, r, box):
        """Cut lines clipped to r and split exactly where they cross the tile edge, so both tiles get the same vertex."""
        ok = (self.hi[:, 0] >= r[0]) & (self.lo[:, 0] <= r[2]) & (self.hi[:, 1] >= r[1]) & (self.lo[:, 1] <= r[3])
        out = []
        local = self.lines[ok]
        snap_cut_tips(local, box)
        for a, b in local:
            t0, t1, d = 0.0, 1.0, b - a
            for k, lo, hi in ((0, r[0], r[2]), (1, r[1], r[3])):
                if abs(d[k]) < 1e-12:
                    if not lo <= a[k] <= hi:
                        t1 = -1
                    continue
                u, v = sorted(((lo - a[k]) / d[k], (hi - a[k]) / d[k]))
                t0, t1 = max(t0, u), min(t1, v)
            if t1 - t0 > 1e-6:
                cut = [(t0, a + d * t0), (t1, a + d * t1)]
                for k, at in ((0, box[0]), (0, box[2]), (1, box[1]), (1, box[3])):
                    if abs(d[k]) > 1e-9 and t0 + 1e-4 < (at - a[k]) / d[k] < t1 - 1e-4:
                        t = (at - a[k]) / d[k]
                        cut.append((t, clear_corner(a + d * t, k, box, d) if abs(d[1 - k]) > 1e-9 else a + d * t))
                cut.sort(key=lambda c: c[0])
                out += [(p.copy(), q.copy()) for (t, p), (u, q) in zip(cut, cut[1:]) if u - t > 1e-7]
        weld_border_splits(out, box)
        return out

    def slots(self, r):
        ok = (self.qhi[:, 0] >= r[0]) & (self.qlo[:, 0] <= r[2]) & (self.qhi[:, 1] >= r[1]) & (self.qlo[:, 1] <= r[3])
        return [self.quads[i] for i in np.flatnonzero(ok)]


def grid_points(g, r):
    """Nested grid, denser where open ground bends. Depends on position only, so neighbouring tiles agree on the seam."""
    pad = 2.0
    e = np.arange(math.floor((r[0] - pad) * 2) / 2, r[2] + pad + .01, 0.5)
    s = np.arange(math.floor((r[1] - pad) * 2) / 2, r[3] + pad + .01, 0.5)
    ee, ss = np.meshgrid(e, s)
    away = np.maximum.reduce([FINE[0] + 19 - ee, ee - 450, FINE[1] + 84 - ss, ss - 550, np.zeros(ee.shape)])
    step = np.where(away > 120, 8.0, np.where(away > 45, 4.0, 2.0))
    on = lambda k: (np.abs(np.remainder(ee - E0 + k / 2, k) - k / 2) < .01) & (np.abs(np.remainder(ss - S0 + k / 2, k) - k / 2) < .01)
    keep = on(8.0) | (on(4.0) & (step <= 4)) | (on(2.0) & (step <= 2))
    if (away < 45).any():
        z, zone = g.surface(ee, ss)
        for k, tol in ((2, 0.0), (1, 0.010)):
            res = np.zeros(ee.shape)
            c = (slice(k, -k), slice(k, -k))
            pair = lambda ax: np.abs((np.roll(z, k, ax) + np.roll(z, -k, ax)) / 2 - z)
            res[c] = np.maximum(pair(0), pair(1))[c]
            free = zone <= 4
            for ax in (0, 1):
                for d in (k, -k):
                    free &= np.roll(zone, d, ax) == zone
            wet = np.where(zone == 0, 2.5 if k == 2 else 6.0, 1.0)
            fine = np.where(zone == 1, tol * wet, np.where(zone == 0, tol * wet, 0.02))
            keep |= on(k / 2.0) & free & ((res > fine) if k == 1 else ((zone == 1) | (res > 0.03))) & (away < 30 if k == 2 else away < 12)
    m = keep & (ee >= r[0] - 1e-6) & (ee <= r[2] + 1e-6) & (ss >= r[1] - 1e-6) & (ss <= r[3] + 1e-6)
    return np.stack([ee[m], ss[m]], 1)


class Terrain(Mesh):
    """Mesh filled as whole arrays, with its own corner normals so tiles meet without a shading seam."""

    corner_normals: np.ndarray | None = None

    def to_object(self, smooth_deg: float = 38.0):
        ob = super().to_object(180.0)
        if self.corner_normals is not None and len(ob.data.loops) == len(self.corner_normals):
            ob.data.normals_split_custom_set(self.corner_normals.tolist())
            self.custom = True
        return ob


def bluff(g, e, s, cell=.5):
    """Above zero where the ground is bare rock: steeper over a few metres than any graded bank (they rise 1.2 at most) and
    away from walks and walls. Read from softened ground on a city-wide grid, so the line is smooth and the same on both
    sides of a tile border. The slope at single mesh corners jumps about."""
    i0, j0 = int(np.floor(e.min() / cell)) - 12, int(np.floor(s.min() / cell)) - 12
    i1, j1 = int(np.ceil(e.max() / cell)) + 13, int(np.ceil(s.max() / cell)) + 13
    x, y = np.meshgrid(np.arange(i0, i1) * cell, np.arange(j0, j1) * cell)
    h = g.surface(x, y)[0]
    k = np.exp(-.5 * (np.arange(-8, 9) * cell) ** 2)              # soft over one metre. Blender's Python has no scipy
    for axis in (0, 1):
        h = np.apply_along_axis(np.convolve, axis, h, k / k.sum(), "same")
    grade = np.hypot(*np.gradient(h, cell))
    u, w = e / cell - i0, s / cell - j0
    i, j = u.astype(int), w.astype(int)
    u, w = u - i, w - j
    rise = (grade[j, i] * (1 - u) + grade[j, i + 1] * u) * (1 - w) + (grade[j + 1, i] * (1 - u) + grade[j + 1, i + 1] * u) * w
    walk, wall = g.reach(e, s)
    return np.minimum(np.minimum(rise - BLUFF - .15 * fbm(e, s, 9, 3, 61), walk - 3.6), wall - 4.0)


def cut_along(P, vn, e, s, tri, f, keep=.1):
    """Split triangles where f changes sign, so an edge between two grounds follows its own line.

    Returns the grown vertex arrays, the new triangles, f with zeros on the line, and the triangle each piece came from.
    The cut point depends only on the two ends of an edge, so both sides of a tile border get the same one."""
    f = np.where(f == 0, 1e-9, f)
    up = f[tri] > 0
    hit = np.flatnonzero(up.any(1) & ~up.all(1))
    if not len(hit):
        return P, vn, e, s, tri, f, np.arange(len(tri))
    t = tri[hit]
    lone = np.where(up[hit].sum(1) == 1, up[hit].argmax(1), (~up[hit]).argmax(1))      # the corner on its own side
    a, b, c = (t[np.arange(len(t)), (lone + k) % 3] for k in range(3))
    ends = np.sort(np.concatenate([np.stack([a, b], 1), np.stack([a, c], 1)]), 1)
    ends, at = np.unique(ends, axis=0, return_inverse=True)
    i, j = ends.T
    w = np.clip(f[i] / (f[i] - f[j]), keep, 1 - keep)                                 # no slivers at a corner
    mix = lambda q: q[i] + (q[j] - q[i]) * (w[:, None] if q.ndim == 2 else w)
    nv = mix(vn)
    nv /= np.maximum(np.linalg.norm(nv, axis=1, keepdims=True), 1e-9)
    ab, ac = np.split(at.ravel() + len(P), 2)
    pieces = [np.stack(q, 1) for q in ((a, ab, ac), (ab, b, c), (ab, c, ac))]
    rest = np.setdiff1d(np.arange(len(tri)), hit)
    return (np.vstack([P, mix(P)]), np.vstack([vn, nv]), np.append(e, mix(e)), np.append(s, mix(s)),
            np.vstack([tri[rest], *pieces]), np.append(f, np.zeros(len(i))), np.concatenate([rest, hit, hit, hit]))


def build_tile(name, e0, s0, size, city, g, cut) -> Terrain | None:
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    box = (e0, s0, e0 + size, s0 + size)
    ghost = 4.0 if size < 100 else 8.0                           # overlap for seamless normals, one coarse cell wide
    wide = (e0 - ghost, s0 - ghost, box[2] + ghost, box[3] + ghost)
    pts = grid_points(g, wide)
    lines = cut.within(wide, box)
    if lines:
        seg = np.array(lines)
        lo = np.floor((seg.min(1) - wide[:2] - .3) / 4).astype(int)
        hi = np.floor((seg.max(1) - wide[:2] + .3) / 4).astype(int)
        cells: dict[tuple[int, int], list[int]] = {}
        for k in range(len(seg)):
            for i in range(lo[k, 0], hi[k, 0] + 1):
                for j in range(lo[k, 1], hi[k, 1] + 1):
                    cells.setdefault((i, j), []).append(k)
        key = np.floor((pts - wide[:2]) / 4).astype(int)
        order = np.lexsort((key[:, 1], key[:, 0]))
        keep = np.ones(len(pts), bool)
        brk = np.flatnonzero(np.any(np.diff(key[order], axis=0) != 0, axis=1)) + 1
        for grp in np.split(order, brk):
            for k in cells.get(tuple(key[grp[0]]), ()):
                keep[grp] &= seg_dist(seg[k, 0], seg[k, 1], pts[grp, 0], pts[grp, 1])[0] > 0.16
        pts = pts[keep]
    verts = [tuple(p) for p in pts]
    edges = []
    frame = [((box[0], wide[1]), (box[0], wide[3])), ((box[2], wide[1]), (box[2], wide[3])),
             ((wide[0], box[1]), (wide[2], box[1])), ((wide[0], box[3]), (wide[2], box[3])),
             ((wide[0], wide[1]), (wide[2], wide[1])), ((wide[2], wide[1]), (wide[2], wide[3])),
             ((wide[2], wide[3]), (wide[0], wide[3])), ((wide[0], wide[3]), (wide[0], wide[1]))]
    for a, b in [*lines, *frame]:
        edges.append((len(verts), len(verts) + 1))
        verts += [tuple(a), tuple(b)]
    o = np.array([e0 + size / 2, s0 + size / 2])
    got = delaunay_2d_cdt([Vector((p[0] - o[0], p[1] - o[1])) for p in verts], edges, [], 0, CDT_EPSILON, False)
    v = np.array([(p[0], p[1]) for p in got[0]]) + o
    f = np.array([t for t in got[2] if len(t) == 3], int)
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    cross = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    f = f[np.abs(cross) > 1e-5]
    cross = cross[np.abs(cross) > 1e-5]
    f[cross > 0] = f[cross > 0][:, ::-1]                         # plan y points south, so flip to face up in Blender
    cen = v[f].mean(1)
    # heights from each triangle's own side
    corner = v[f]
    to = cen[:, None, :] - corner
    ln = np.maximum(np.linalg.norm(to, axis=2, keepdims=True), 1e-9)
    q = corner + to / ln * np.minimum(NUDGE, ln * 0.3)
    h, zone = g.surface(q[..., 0], q[..., 1], sub=True)
    zc = np.sort(zone, axis=1)[:, 1]
    # open ground: exact heights at the corner itself, on the terrace this triangle belongs to
    level = np.floor(g.sample("h", cen[:, 0], cen[:, 1]) / ground.STEP)[:, None].repeat(3, 1)
    bl = np.array(g.berm["line"], float)
    bd = seg_dist(bl[0], bl[1], corner[..., 0], corner[..., 1])[0]
    free = (zone == 1) & (bd > 0.05) & (np.abs(bd - g.berm["offset"]) > 0.05)
    if free.any():
        h[free] = g.open_ground(corner[free][:, 0], corner[free][:, 1], level[free])
    slot = np.zeros(len(f), bool)
    for quad, z0, z1 in cut.slots(wide):
        lo, hi = quad.min(0), quad.max(0)
        near = np.flatnonzero((cen[:, 0] >= lo[0]) & (cen[:, 0] <= hi[0]) & (cen[:, 1] >= lo[1]) & (cen[:, 1] <= hi[1]))
        if len(near):
            hit = near[ground.inside(quad, cen[near, 0], cen[near, 1])]
            _, t = seg_dist(quad[0], quad[1], corner[hit][..., 0], corner[hit][..., 1])
            h[hit] = np.minimum(h[hit], z0 + (z1 - z0) * t)
            slot[hit] = True
    # weld corners that agree in height
    flat = f.ravel()
    hh = h.ravel()
    order = np.lexsort((hh, flat))
    new = np.ones(len(order), bool)
    cz = zone.ravel()
    soft = (cz == 0) | ((cz == 1) & (g.sample("terrace", v[flat, 0], v[flat, 1]) < 0.06)) & ~np.repeat(slot, 3)
    mixed = np.zeros(len(v), bool)
    mixed[flat[~soft]] = True
    has = np.zeros((len(v), 2), bool)
    has[flat[cz == 0], 0] = True
    has[flat[cz != 0], 1] = True
    d = seg_dist(bl[0], bl[1], v[:, 0], v[:, 1])[0]
    mixed |= (d < 0.05) | (np.abs(d - g.berm["offset"]) < 0.05)
    mixed |= has.all(1)                                           # shoreline corners may step from bed to quay
    new[1:] = (flat[order][1:] != flat[order][:-1]) | ((np.diff(hh[order]) > 0.04) & mixed[flat[order][1:]])
    gid = np.cumsum(new) - 1
    tri = np.empty(len(order), int)
    tri[order] = gid
    n = gid[-1] + 1
    z = np.bincount(gid, hh[order], n) / np.bincount(gid, minlength=n)
    src = flat[order][new]
    tri = tri.reshape(-1, 3)
    P = np.stack([v[src, 0] - CENTRE[0], CENTRE[1] - v[src, 1], z], 1)
    fn = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]])
    vn = np.zeros((n, 3))
    for k in range(3):
        np.add.at(vn, tri[:, k], fn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    # vertical faces where the two sides of an edge differ
    ed = np.concatenate([np.stack([f[:, k], f[:, (k + 1) % 3], tri[:, k], tri[:, (k + 1) % 3], np.arange(len(f))], 1) for k in range(3)])
    lohi = np.sort(ed[:, :2], axis=1)
    o2 = np.lexsort((lohi[:, 1], lohi[:, 0]))
    ed, lohi = ed[o2], lohi[o2]
    same = np.flatnonzero(np.all(lohi[1:] == lohi[:-1], axis=1))
    wall_faces, wall_h = [], []
    inside_tile = (cen[:, 0] > box[0]) & (cen[:, 0] < box[2]) & (cen[:, 1] > box[1]) & (cen[:, 1] < box[3])
    for i in same:
        A, B = ed[i], ed[i + 1]
        if not (inside_tile[A[4]] or inside_tile[B[4]]):
            continue
        a0, a1 = (A[2], A[3])
        b0, b1 = (B[2], B[3]) if A[0] == B[0] else (B[3], B[2])
        if a0 == b0 and a1 == b1:
            continue
        # the seam between two tiles is closed by the tile that holds the first triangle
        if inside_tile[A[4]] != inside_tile[B[4]] and not (cen[A[4]] + cen[B[4]] <= 2 * o).any():
            continue
        # A lies to the left of a0->a1 in Blender, so this winding faces the lower side whichever that is
        ring = [a0, b0, b1, a1]
        ring = [k for j, k in enumerate(ring) if k != ring[j - 1]]
        if len(ring) < 3:
            continue
        wall_faces.append(ring)
        wall_h.append(max(abs(z[a0] - z[b0]), abs(z[a1] - z[b1])))
    # material by cause
    m = inside_tile
    tri, zc, slot = tri[m], zc[m], slot[m]
    # Mud ends at a tide mark and rock where a slope is a bluff. Each is a line of its own through the ground, never the
    # raw edges of its triangles, which read as a torn sheet laid in the bank.
    src_e, src_s = v[src, 0], v[src, 1]
    whole = np.arange(len(tri))
    P, vn, src_e, src_s, tri, tide, part = cut_along(P, vn, src_e, src_s, tri, 0.55 + 0.25 * fbm(src_e, src_s, 9, 3, 61) - z)
    whole = whole[part]
    mud = tide[tri].sum(1) > 0
    P, vn, src_e, src_s, tri, crag, part = cut_along(P, vn, src_e, src_s, tri, bluff(g, src_e, src_s))
    whole, mud = whole[part], mud[part]
    n, z, zc, slot = len(P), P[:, 2], zc[whole], slot[whole]
    fn = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]])
    steep = g.coast_near(src_e[tri].mean(1), src_s[tri].mean(1))[1]
    # one soil slot, mixed per vertex, so grass, earth and gravel never meet along a triangle edge
    mat = np.full(len(tri), "Earth", dtype=object)
    mat[(zc == 1) & (crag[tri].sum(1) > 0)] = "Rock_Cliff"
    mat[(zc == 1) & mud & (steep < 1.2)] = "Mud_Tidal"
    mat[zc == 0] = "Mud_Tidal"
    mat[slot] = "Earth"
    # vertex colour
    used = np.unique(np.concatenate([tri.ravel(), np.array([k for r in wall_faces for k in r], int)]) if wall_faces else tri.ravel())
    remap = np.full(n, -1)
    remap[used] = np.arange(len(used))
    pe, ps, pz = src_e[used], src_s[used], z[used]
    walk, wall = g.reach(pe, ps)
    vnu = vn[used]
    sea, _, _ = g.coast_near(pe, ps)
    m1, m2 = fbm(pe, ps, 6, 3, 71), value(pe, ps, 1.4, 72)
    near_sea = np.where(np.isfinite(sea), np.clip(1 - sea / 9, 0, 1), 0)
    col = np.zeros((len(used), 4))
    col[:, 0] = np.clip(1.1 - (pz + 0.3 * m1) / 1.3, 0, 1) * 0.9 + 0.12 * np.clip(m1 + .3, 0, 1)
    col[:, 1] = np.clip(1.15 - (walk + 0.8 * m1 + 0.3 * m2) / 2.2, 0, 1)
    col[:, 2] = np.clip(0.55 * np.clip(vnu[:, 1] * 2.2, 0, 1) + 0.45 * near_sea * (pz > .3) + 0.3 * np.clip(1.3 - wall, 0, 1) + 0.45 * m1, 0, 1) * (1 - .7 * col[:, 1])
    col[:, 3] = np.clip(1.25 - wall / 0.6, 0, 1)
    # soil shares, averaged over the triangles that meet at a vertex so each side of a wall keeps its own ground
    ground_tri = mat == "Earth"
    c = remap[tri[ground_tri]].ravel()
    rise = np.minimum(np.sqrt(np.maximum(1 / np.maximum(np.abs(vnu[c, 2]), .05) ** 2 - 1, 0)), 3)
    shares = g.soil(pe[c], ps[c], zc[ground_tri].repeat(3), rise)
    hits = np.bincount(c, minlength=len(used))
    for k, share in zip((1, 2), shares):
        mean = np.bincount(c, share, len(used)) / np.maximum(hits, 1)
        col[:, k] = np.where(hits > 0, mean, col[:, k])
    mesh = Terrain(name)
    pos = P[used]
    T = remap[tri]
    absn = np.abs(fn)
    axis = np.where(absn[:, 2] >= 0.62 * np.linalg.norm(fn, axis=1), 2, np.where(absn[:, 0] > absn[:, 1], 0, 1))
    w = pos + np.array([CENTRE[0], 0, 0])
    pick = {2: (0, 1), 0: (1, 2), 1: (0, 2)}
    uv = np.empty((len(T), 3, 2))
    for k, (i, j) in pick.items():
        uv[axis == k] = w[T[axis == k]][..., [i, j]]
    mesh.faces = [tuple(t) for t in T.tolist()]
    mesh.fuv = list(uv)
    # cut faces are bare earth with their own vertices, so turf does not run down them
    extra = [k for ring in wall_faces for k in ring]
    if extra:
        r = remap[np.array(extra, int)]
        cut_col = col[r].copy()
        cut_col[:, 1:3] = 0
        pos, col = np.vstack([pos, pos[r]]), np.vstack([col, cut_col])
    mesh.v, mesh.c, mesh.count = [pos], [col], len(pos)
    names = sorted(set(mat.tolist()) | ({"Earth"} if wall_faces else set()))
    ids = {k: mesh.slot(k) for k in names}
    mesh.fmat = [ids[k] for k in mat]
    normals = [vn[tri.ravel()]]
    at = len(used)
    for ring in wall_faces:
        r = list(range(at, at + len(ring)))
        at += len(ring)
        p = pos[r]
        d = np.cross(p[1] - p[0], p[2] - p[0])
        d /= max(np.linalg.norm(d), 1e-9)
        run = np.hypot(*(p[:, :2] - p[0, :2]).T)
        mesh.faces.append(tuple(r))
        mesh.fuv.append(np.stack([run, p[:, 2]], 1))
        mesh.fmat.append(ids["Earth"])
        normals.append(np.tile(d, (len(r), 1)))
    mesh.corner_normals = np.vstack(normals)
    mesh.stats = {"tallest": max(wall_h, default=0), "walls": len(wall_faces)}
    return mesh


def main(argv):
    import bpy
    views = argv[argv.index("--views") + 1:] if "--views" in argv else []
    argv = argv[:argv.index("--views")] if "--views" in argv else argv
    check = "--check" in argv
    argv = [a for a in argv if a != "--check"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    city = load_city()
    g = ground.load()
    cut = Cutter(city, g)
    todo = tiles()
    if argv and "/" in argv[0]:
        i, n = map(int, argv[0].split("/"))
        todo = todo[i::n]
    elif argv:
        todo = [t for t in todo if t[0] in argv]
    rows, t0 = [], time.time()
    for name, e, s, size in todo:
        t = time.time()
        mesh = build_tile(name, e, s, size, city, g, cut)
        rows.append(mesh.export("Terrain", collision="complex"))
        print(f"{name} {mesh.triangles} tris, {mesh.stats['walls']} wall faces to {mesh.stats['tallest']:.1f} m, normals "
              f"{getattr(mesh, 'custom', False)}, {time.time() - t:.1f}s", flush=True)
    write_manifest("Terrain", rows, partial=True)
    print(f"terrain: {len(rows)} meshes, {sum(r['triangles'] for r in rows)} triangles in {time.time() - t0:.0f}s", flush=True)
    if check:                                                     # one place in the queue for the build and its review
        from tools.shuangjin.survey import terrain_check
        terrain_check.main()
    if views:
        from tools.shuangjin.survey import terrain_preview
        terrain_preview.main(views)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
