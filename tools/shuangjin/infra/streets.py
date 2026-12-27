"""Paving. Every slab is laid as a cell in a region (court, terrace, street, apron), trimmed against its neighbours by
distance fields, then lifted onto survey ground. Chunks are 50 m squares at the city origin."""
from __future__ import annotations

import json
import os
from concurrent.futures import ProcessPoolExecutor

from tools.shuangjin.common import cache_data
from tools.shuangjin.infra.kit import *  # noqa: F401,F403
from tools.shuangjin.infra import bridges, forks, turn
from tools.shuangjin.survey import forks as survey_forks
from tools.shuangjin.survey import ground

CHUNK = 50.0
GAP = .006
TUCK = .035          # how far the gutter stones reach in under the paving beside them
# name, east, south, width, depth, yaw, style, stone size: yards that work needs, scattered to nothing at their edges
YARDS = (("Repair yard", 87.2, 317.6, 15.0, 9.5, 49.0, "wharf", .74), ("South landing", 181.6, 384.6, 12.5, 11.0, -18.4, "headland", .70),
         ("Boat stair head", 273.6, 209.6, 5.0, 5.0, 0.0, "lantern", .7), ("Quay apron east", 205.6, 276.0, 7.0, 16.0, 6.0, "market", .8),
         ("North bridgehead", 146.5, 128.6, 12.0, 7.0, 12.0, "civic", .8), ("Island bridgehead", 137.2, 188.6, 9.0, 6.5, -20.0, "market", .75))


def city():
    return frame.load_city()


# -- distance fields in plan metres -----------------------------------------------------------------------------------
class Rect:
    """Rotated rectangle, optional growth per local side N S E W."""

    def __init__(self, e, s, w, d, yaw=0.0, grow=(0, 0, 0, 0)):
        n, so, ea, we = grow
        a = math.radians(yaw)
        self.u, self.v = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        self.c = np.array([e, s], float) + self.u * (ea - we) / 2 + self.v * (so - n) / 2
        self.h = np.array([w + ea + we, d + n + so]) / 2
        r = float(np.hypot(*self.h))
        self.box = (self.c[0] - r, self.c[1] - r, self.c[0] + r, self.c[1] + r)

    def sdf(self, p):
        q = np.stack([(p - self.c) @ self.u, (p - self.c) @ self.v], -1)
        k = np.abs(q) - self.h
        out = np.linalg.norm(np.maximum(k, 0), axis=-1)
        return out + np.minimum(k.max(-1), 0)


class Strip:
    def __init__(self, pts, width):
        self.p = np.array(pts, float)[:, :2]
        self.r = width / 2
        lo, hi = self.p.min(0) - self.r, self.p.max(0) + self.r
        self.box = (*lo, *hi)

    def sdf(self, p):
        best = np.full(p.shape[:-1], 1e9)
        for a, b in zip(self.p, self.p[1:]):
            d = b - a
            t = np.clip(((p - a) @ d) / max(d @ d, 1e-9), 0, 1)
            best = np.minimum(best, np.linalg.norm(p - a - t[..., None] * d, axis=-1))
        return best - self.r


class Poly:
    def __init__(self, pts):
        self.p = np.array(pts, float)
        self.box = (*self.p.min(0), *self.p.max(0))

    def sdf(self, p):
        q = np.roll(self.p, -1, 0)
        best, inside = np.full(p.shape[:-1], 1e9), np.zeros(p.shape[:-1], bool)
        for a, b in zip(self.p, q):
            d = b - a
            t = np.clip(((p - a) @ d) / max(d @ d, 1e-9), 0, 1)
            best = np.minimum(best, np.linalg.norm(p - a - t[..., None] * d, axis=-1))
            cross = (a[1] > p[..., 1]) != (b[1] > p[..., 1])
            with np.errstate(divide="ignore", invalid="ignore"):
                x = (b[0] - a[0]) * (p[..., 1] - a[1]) / (b[1] - a[1]) + a[0]
            inside ^= cross & (p[..., 0] < x)
        return np.where(inside, -best, best)


class Meet:
    """Where two or more ways cross at an angle: the union of their pairwise overlaps."""

    def __init__(self, pairs, corners):
        self.pairs = pairs
        b = np.array([[max(a.box[0], b.box[0]), max(a.box[1], b.box[1]), min(a.box[2], b.box[2]), min(a.box[3], b.box[3])] for a, b in pairs])
        self.box = (*b[:, :2].min(0), *b[:, 2:].max(0))
        g = np.stack(np.meshgrid(np.arange(self.box[0], self.box[2], .25), np.arange(self.box[1], self.box[3], .25)), -1).reshape(-1, 2)
        g = g[self.sdf(g) < 0] if len(g) else g
        self.area = len(g) * .0625
        self.c = g.mean(0) if len(g) else np.zeros(2)
        self.reach = float(np.linalg.norm(g - self.c, axis=1).max()) if len(g) else 0.0
        near = [p for p in corners if np.linalg.norm(p - self.c) < 1.6]
        if near:
            self.c = np.array(near[0], float)
            self.reach = float(np.linalg.norm(g - self.c, axis=1).max())

    def sdf(self, p):
        return np.minimum.reduce([np.maximum(a.sdf(p), b.sdf(p)) for a, b in self.pairs])


def within(poly, strip):
    """The part of a convex stone inside a one-segment way, its rounded ends taken as square."""
    a, b = strip.p[0], strip.p[-1]
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array([-d[1], d[0]])
    for nr, lim in ((n, n @ a + strip.r), (-n, -n @ a + strip.r), (d, d @ b + strip.r * .92), (-d, -d @ a + strip.r * .92)):
        poly = st.clip(poly, nr, float(lim) + .006)
        if len(poly) < 3:
            return poly[:0]
    return poly


def meetings(streets):
    """Every junction of the plan, with kerbs and drains stopping at its rim. Bends and survey splits of one street do not count."""
    segs = []
    for t in streets:
        if t["kind"] == "deck":
            continue
        p = np.array(t["points"], float)[:, :2]
        for a, b in zip(p, p[1:]):
            if np.linalg.norm(b - a) > .05:
                segs.append((t, (b - a) / np.linalg.norm(b - a), Strip([a, b], t["width"])))
    found = []
    for i, (t, d, r) in enumerate(segs):
        for u, e, q in segs[i + 1:]:
            if t["source"] == u["source"] or abs(d[0] * e[1] - d[1] * e[0]) < .15:
                continue
            if r.box[0] > q.box[2] or q.box[0] > r.box[2] or r.box[1] > q.box[3] or q.box[1] > r.box[3]:
                continue
            m = Meet([(r, q)], [])
            if m.area > .5:
                found.append(((r, q), m.c))
    groups = []
    for pair, c in found:
        near = [g for g in groups if any(np.linalg.norm(c - k) < 4.6 for k in g[1])]
        for g in near[1:]:
            near[0][0].extend(g[0])
            near[0][1].extend(g[1])
            groups.remove(g)
        if near:
            near[0][0].append(pair)
            near[0][1].append(c)
        else:
            groups.append(([pair], [c]))
    corners = np.array([p[:2] for t in streets for p in t["points"]], float)
    return [Meet(g[0], corners) for g in groups]


def lay_fan(layer, meet, style, rng, rank):
    """Rings of slabs round one centre stone, so no street's coursing or kerb runs through another's."""
    S = STYLES[style]
    c = meet.c
    a = np.linspace(0, 2 * math.pi, 10, endpoint=False) + rng.random()
    r0 = .44
    layer.add(c + np.stack([np.cos(a), np.sin(a)], 1) * (r0 - .008), style, "fan", .0, (1, 0), rank)
    r, off = r0, rng.random()
    while r < meet.reach + .3:
        deep = rng.uniform(*S["rows"]) * (.92 if r < 2 else 1)
        mid = r + deep / 2
        n = max(5, round(2 * math.pi * mid / rng.uniform(.8, 1.15)))
        off += rng.uniform(.35, .65) * 2 * math.pi / n
        cut = off + (np.arange(n + 1) + np.append(rng.uniform(-.16, .16, n), 0)) * 2 * math.pi / n
        cut[-1] = cut[0] + 2 * math.pi
        for t0, t1 in zip(cut, cut[1:]):
            g0, g1 = .007 / max(r, .3), .007 / (r + deep)
            inner = np.linspace(t0 + g0, t1 - g0, 3)
            outer = np.linspace(t1 - g1, t0 + g1, 3)
            poly = np.vstack([np.stack([np.cos(inner), np.sin(inner)], 1) * (r + .006), np.stack([np.cos(outer), np.sin(outer)], 1) * (r + deep - .006)])
            q = c + poly + rng.uniform(-.004, .004, poly.shape)
            if meet.sdf(np.vstack([q, q.mean(0)[None]])).min() < 0:
                m = (t0 + t1) / 2
                whole = meet.sdf(q).max() <= .006
                parts = [q] if whole else sorted((within(within(q, a_), b_) for a_, b_ in meet.pairs), key=lambda k: -abs(st.area(k)) if len(k) > 2 else 0)[:1]
                for part in parts:
                    if len(part) > 2 and abs(st.area(part)) > .015:
                        layer.add(part, style, "fan", rng.uniform(-.003, .003), (math.cos(m), math.sin(m)), rank)
        r += deep


def grad(region, p, h=.02):
    x, y = np.array([h, 0]), np.array([0, h])
    g = np.stack([region.sdf(p + x) - region.sdf(p - x), region.sdf(p + y) - region.sdf(p - y)], -1)
    return g / max(float(np.linalg.norm(g)), 1e-9)


# -- laying patterns --------------------------------------------------------------------------------------------------
STYLES = {
    # row depth along the way, slab length across, side treatment, material, colour, vary
    "wharf": dict(rows=(.62, .95), lens=(.95, 1.9), mat="Stone_Paver", color=(.30, .12, .06, 0), vary=.10, rough=.007, broken=.2, skew=.012),
    "market": dict(rows=(.46, .66), lens=(.65, 1.35), mat="Stone_Paver", color=(.26, .16, .05, 0), vary=.10, rough=.005, broken=.16, skew=.010),
    "civic": dict(rows=(.56, .62), lens=(.95, 1.25), mat="Stone_Paver", color=(.20, .14, .03, 0), vary=.07, rough=.0035, broken=.08, skew=.004),
    "lantern": dict(rows=(.52, .82), lens=(.7, 1.5), mat="Stone_Paver", color=(.25, .16, .06, 0), vary=.11, rough=.006, broken=.12, skew=.013, spine=.92),
    "terrace": dict(rows=(.5, .7), lens=(.8, 1.3), mat="Stone_Pale", color=(.30, .14, .10, 0), vary=.10, rough=.006, broken=.2, skew=.012, spine=1.15, side="cobble"),
    "headland": dict(rows=(.5, .7), lens=(.7, 1.2), mat="Stone_Step", color=(.28, .12, .10, 0), vary=.12, rough=.010, broken=.25, skew=.02, side="flag", spine=0),
}
DISTRICT_STYLE = {"D1": "wharf", "D2": "market", "D3": "civic", "D4": "lantern", "D5": "terrace", "D6": "headland"}


class Layer:
    """Collects plan polygons with their finish before anything is lifted."""

    def __init__(self):
        self.items = []  # (polygon (n, 2), style key, kind, dz, axis (2,), region rank)

    def add(self, poly, style, kind, dz, axis, rank, mat=None):
        self.items.append((np.asarray(poly, float), style, kind, dz, np.asarray(axis, float), rank, mat))


def split(a, b, lo, hi, rng):
    out, x = [a], a
    while b - x > hi:
        x += rng.uniform(lo, hi)
        if b - x < lo * .7:
            x = b - (b - out[-1]) / 2 if b - out[-1] > hi else b
            if x >= b:
                break
        out.append(x)
    if out[-1] < b - 1e-6:
        out.append(b)
    return out


def lay_rows(layer, to_plan, u0, u1, v0, v1, style, rng, rank, axis, kind="slab", first=False):
    """Running bond: rows of slabs along v, stepping along u."""
    st_ = STYLES[style]
    us = split(u0, u1, *st_["rows"], rng)
    sk = st_["skew"]
    prev = []
    for a, b in zip(us, us[1:]):
        lo, hi = st_["lens"]
        v, cuts = v0, []
        head = rng.uniform(.45, 1.0)
        while v < v1 - 1e-6:
            n = v + rng.uniform(lo, hi) * (head if v == v0 else 1)
            if any(abs(n - q) < .11 for q in prev):
                n += .15
            if v1 - n < lo * .55:
                n = v1
            j = rng.uniform(-sk, sk, 8) * .5
            g = GAP * rng.uniform(.6, 1.7)
            q = np.array([[a + g + j[0], v + g + j[1]], [b - g + j[2], v + g + j[3]], [b - g + j[4], n - g + j[5]], [a + g + j[6], n - g + j[7]]])
            if rng.random() < st_["broken"] * .42 and n - v > .5:  # settled and cracked, both pieces still in place
                c0 = q.mean(0) + rng.uniform(-.12, .12, 2)
                t = rng.uniform(-.9, .9)
                nr = np.array([math.sin(t), math.cos(t)])
                for s_ in (1, -1):
                    piece = st.clip(q, nr * s_, float(nr @ c0) * s_ - .004)
                    if len(piece) >= 3:
                        layer.add(to_plan(piece), style, "broken", rng.uniform(-.007, .002), axis, rank)
            else:
                layer.add(to_plan(q), style, kind, rng.uniform(-.0035, .0035), axis, rank)
            cuts.append(n)
            v = n
        prev = cuts


def lay_long(layer, to_plan, u0, u1, v0, v1, style, rng, rank, axis, kind="slab", dz=0.0, lens=(.9, 1.7), mat=None):
    """One band of stones laid lengthwise: spines, kerbs, gutters, wheel tracks."""
    u = u0
    while u < u1 - 1e-6:
        n = u + rng.uniform(*lens)
        if u1 - n < lens[0] * .5:
            n = u1
        g = GAP
        j = rng.uniform(-.004, .004, 4)
        layer.add(to_plan(np.array([[u + g, v0 + g + j[0]], [n - g, v0 + g + j[1]], [n - g, v1 - g + j[2]], [u + g, v1 - g + j[3]]])), style, kind,
                  dz + rng.uniform(-.003, .003), axis, rank, mat)
        u = n


def lay_voronoi(layer, to_plan, u0, u1, v0, v1, size, style, rng, rank, axis, kind, aspect=1.25, gap=.010, keep=None):
    if u1 - u0 < .1 or v1 - v0 < .1:
        return
    for poly in st.voronoi_cells(u1 - u0, v1 - v0, size, rng, aspect, .42, .12):
        c = poly.mean(0)
        if keep is not None and not keep(to_plan((c + (u0, v0))[None])[0]):
            continue
        q = st.shrink(poly, gap)
        if len(q) >= 3 and st.area(q) > size * size * .12:
            layer.add(to_plan(q + (u0, v0)), style, kind, rng.uniform(-.006, .008), axis, rank)


def lay_street(layer, street, rank, style_at, rng, plazas):
    """Mitred runs along a polyline, with kerb, gutter and wear bands chosen from the district."""
    pts = np.array(street["points"], float)[:, :2]
    keep = [0] + [i for i in range(1, len(pts)) if np.linalg.norm(pts[i] - pts[i - 1]) > .05]
    pts = pts[keep]
    w = street["width"] / 2
    cart = street.get("cart")
    path = street["kind"] == "path"
    # join collinear runs so bonds do not restart at every survey vertex
    keep = [0]
    for i in range(1, len(pts) - 1):
        a, b = pts[i] - pts[keep[-1]], pts[i + 1] - pts[i]
        if abs(a[0] * b[1] - a[1] * b[0]) > .02 * np.linalg.norm(a) * np.linalg.norm(b):
            keep.append(i)
    pts = pts[keep + [len(pts) - 1]]
    n = len(pts)
    dirs = [(pts[i + 1] - pts[i]) / np.linalg.norm(pts[i + 1] - pts[i]) for i in range(n - 1)]
    low = 1 if rng.random() < .5 else -1
    for i in range(n - 1):
        a, d = pts[i], dirs[i]
        ln = float(np.linalg.norm(pts[i + 1] - a))
        side = np.array([-d[1], d[0]])
        ext0 = ext1 = w
        run = np.arange(-ext0, ln + ext1, 12.0).tolist() + [ln + ext1]
        planes = []
        if i > 0:
            m = dirs[i - 1] + d
            m = m / max(np.linalg.norm(m), 1e-6)
            planes.append((-m, float(-m @ a) - GAP / 2))
        if i < n - 2:
            m = dirs[i + 1] + d
            m = m / max(np.linalg.norm(m), 1e-6)
            planes.append((m, float(m @ pts[i + 1]) - GAP / 2))
        sub = Layer()
        to = lambda q: a + q[:, :1] * d + q[:, 1:] * side  # noqa: E731
        for u0, u1 in zip(run, run[1:]):
            if u1 - u0 < .2:
                continue
            mid = to(np.array([[(u0 + u1) / 2, 0]]))[0]
            style = style_at(mid)
            S = STYLES[style]
            if path:
                lay_voronoi(sub, to, u0, u1, -w * .8, w * .8, .62, "headland" if style != "terrace" else "terrace", rng, rank, d, "flag", 1.2, .022,
                            lambda p: rng.random() < .86)
                continue
            k = .17
            if street["kind"] == "stair" or any(z.sdf(mid[None])[0] < -w for z in plazas):  # crossing an open yard: no kerb or drain to trip a load
                if cart:
                    for s_ in (1, -1):
                        lay_long(sub, to, u0, u1, *sorted((s_ * .56, s_ * 1.0)), style, rng, rank, d, "track", 0, (1.0, 1.9))
                        lay_rows(sub, to, u0, u1, *sorted((s_ * 1.0, s_ * w)), style, rng, rank, d)
                    lay_rows(sub, to, u0, u1, -.56, .56, style, rng, rank, d)
                else:
                    lay_rows(sub, to, u0, u1, -w, w, style, rng, rank, d)
                continue
            for s_ in (1, -1):
                lay_long(sub, to, u0, u1, *sorted((s_ * w, s_ * (w - k))), style, rng, rank, d, "kerb", .012, (.7, 1.5), "Stone_Step")
            lo_v, hi_v = -w + k, w - k
            if style not in ("headland",):  # an open drain on the low side, its inner rim under the slabs so no black slot is left
                g = .26
                if low > 0:
                    lay_long(sub, to, u0, u1, hi_v - g - TUCK, hi_v, style, rng, rank, d, "gutter", -.012, (.6, 1.1), "Stone_Step")
                    hi_v -= g
                else:
                    lay_long(sub, to, u0, u1, lo_v, lo_v + g + TUCK, style, rng, rank, d, "gutter", -.012, (.6, 1.1), "Stone_Step")
                    lo_v += g
            if cart:
                t0, t1 = .56, 1.0
                for s_ in (1, -1):
                    lay_long(sub, to, u0, u1, *sorted((s_ * t0, s_ * t1)), style, rng, rank, d, "track", 0, (1.0, 1.9))
                lay_rows(sub, to, u0, u1, lo_v, -t1, style, rng, rank, d)
                lay_rows(sub, to, u0, u1, -t0, t0, style, rng, rank, d)
                lay_rows(sub, to, u0, u1, t1, hi_v, style, rng, rank, d)
            elif S.get("spine") is not None and S["spine"] > 0:
                c = (lo_v + hi_v) / 2 + .05 * math.sin(u0 * .3)
                h = S["spine"] / 2
                if S.get("side") == "cobble":
                    lay_rows(sub, to, u0, u1, c - h, c + h, style, rng, rank, d, "slab")
                    for x0, x1 in ((lo_v, c - h), (c + h, hi_v)):
                        lay_voronoi(sub, to, u0, u1, x0, x1, .20, style, rng, rank, d, "cobble", 1.2, .010)
                else:
                    lay_long(sub, to, u0, u1, c - h, c + h, style, rng, rank, d, "slab", 0, (.95, 1.8))
                    lay_rows(sub, to, u0, u1, lo_v, c - h, style, rng, rank, d)
                    lay_rows(sub, to, u0, u1, c + h, hi_v, style, rng, rank, d)
            elif S.get("side") == "flag":
                lay_voronoi(sub, to, u0, u1, lo_v, hi_v, .72, style, rng, rank, d, "flag", 1.35, .010)
            else:
                lay_rows(sub, to, u0, u1, lo_v, hi_v, style, rng, rank, d)
        for it in sub.items:
            poly = it[0]
            for nr, dd in planes:
                poly = st.clip(poly, nr, dd)
                if len(poly) < 3:
                    break
            if len(poly) >= 3:
                layer.items.append((poly, *it[1:]))


def lay_rect(layer, x0, y0, x1, y1, style, rng, rank, along="s", border=.42):
    """Court floor: a border course, then slabs whose rows step along `along`."""
    d = np.array([0.0, 1.0]) if along == "s" else np.array([1.0, 0.0])
    side = np.array([-d[1], d[0]])
    o = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
    hu = (y1 - y0) / 2 if along == "s" else (x1 - x0) / 2
    hv = (x1 - x0) / 2 if along == "s" else (y1 - y0) / 2
    to = lambda q: o + q[:, :1] * d + q[:, 1:] * side  # noqa: E731
    if border:
        for s_ in (1, -1):
            lay_long(layer, to, -hu, hu, *sorted((s_ * hv, s_ * (hv - border))), style, rng, rank, d, "slab", .002, (1.0, 1.8), "Stone_Step")
        to2 = lambda q: o + q[:, :1] * side + q[:, 1:] * -d  # noqa: E731
        for s_ in (1, -1):
            lay_long(layer, to2, -hv + border, hv - border, *sorted((s_ * hu, s_ * (hu - border))), style, rng, rank, side, "slab", .002, (1.0, 1.8), "Stone_Step")
    lay_rows(layer, to, -hu + border, hu - border, -hv + border, hv - border, style, rng, rank, d)


# -- assembly ---------------------------------------------------------------------------------------------------------
def basin(p):
    """Puddle basins: 0 dry .. 1 deepest. About one square metre in fourteen, larger near gutters."""
    q = np.asarray(p)
    return st.smooth(.36, .56, st.fbm(q, .42, 77, 2) + .18 * st.noise(q, 1.9, 78))


class Shelter:
    def __init__(self, c):
        self.r = []
        for l in c["lots"]:
            e = l["eaves"]
            g = [max(0.0, (e[k] or 0) - .12) for k in "NSEW"]
            self.r.append(Rect(l["e"], l["s"], l["w"], l["d"], l["yaw"], g))
        for v in c["covers"]:
            self.r.append(Rect(v["e"] + v["w"] / 2, v["s"] + v["d"] / 2, v["w"], v["d"]))

    def __call__(self, p):
        out = np.zeros(len(p))
        lo, hi = p.min(0), p.max(0)
        for r in self.r:
            if r.box[0] > hi[0] or r.box[2] < lo[0] or r.box[1] > hi[1] or r.box[3] < lo[1]:
                continue
            out = np.maximum(out, 1 - st.smooth(-.10, .05, r.sdf(p)))
        return out


def plan_of(v):
    return np.stack([v[:, 0] + 225.0, 275.0 - v[:, 1]], 1)


def rank_regions(c):
    """Ordered regions, strongest first: (rank, name, region, painter)."""
    lots = c["lots"]
    centres = np.array([[l["e"], l["s"]] for l in lots])
    dist = [l["district"][:2] for l in lots]

    def style_at(p):
        return DISTRICT_STYLE[dist[int(np.argmin(np.linalg.norm(centres - p, axis=1)))]]

    out = []
    for f in c["stairs"]:
        a, b = np.array(f["from"][:2]), np.array(f["to"][:2])
        m, d = (a + b) / 2, b - a
        out.append(("stair", Rect(*m, float(np.linalg.norm(d)), f["width"] + .7, math.degrees(math.atan2(d[1], d[0]))), None, None))
    for a, b, width in water_landings(c):
        m, d = (a[:2] + b[:2]) / 2, b[:2] - a[:2]
        out.append(("stair", Rect(*m, float(np.linalg.norm(d)), width + .7, math.degrees(math.atan2(d[1], d[0]))), None, None))
    for t in c["terraces"]:
        for e0, s0, e1, s1 in t.get("exclude", ()):
            out.append(("steps", Rect((e0 + e1) / 2, (s0 + s1) / 2, e1 - e0, s1 - s0), None, None))
    # The Well court gives up the foot of ST-53 to the stair (approved 26 December 2026). No court slab reaches over its edge wall.
    out.append(("sunk", Rect(366.31, 159.25, 1.38, 1.52), None, None))
    for poly in survey_forks.beds(ground.load()):
        lo, hi = poly.min(0), poly.max(0)

        def lay_bed(layer, rank, lo=lo, hi=hi):
            lay_voronoi(layer, lambda q: q + lo, 0, hi[0] - lo[0], 0, hi[1] - lo[1], .17, "lantern", np.random.default_rng(int(lo[0] * 100)), rank, (1, 0), "cobble", 1.2, .010)
        out.append(("fork bed", Poly(poly), lay_bed, "lantern"))
    out.append(("bridge", Rect(168.634 + .3163 * 2.5, 344.902 + .9487 * 2.5, 45.0, 5.9, math.degrees(math.atan2(39.74, 13.25))), None, None))
    out.append(("bridge", Rect(140.434, 158.827, 48.8, 8.4, math.degrees(math.atan2(-58, 1))), None, None))
    gallery = next(v for v in c["covers"] if v["id"] == "Tea gallery")
    gx, g0, g1 = gallery["e"] + gallery["w"] / 2, 218.0, 247.0
    c = {**c, "terraces": [t for t in c["terraces"] if t["id"] != "Tea gallery floor"]}

    def lay_gallery(layer, rank):
        lay_rect(layer, gx - 3.2, g0, gx + 3.2, g1, "lantern", np.random.default_rng(218), rank, "s", .36)
    out.append(("gallery", Rect(gx, (g0 + g1) / 2, 6.4, g1 - g0), lay_gallery, "lantern"))
    for k in c["courts"]:
        rng = np.random.default_rng(abs(int(k["e"] * 100 + k["s"])))
        x0, y0, x1, y1 = k["e"], k["s"], k["e"] + k["w"], k["s"] + k["d"]
        style = {"Practice": "lantern", "Tea": "lantern", "Inspection": "civic", "Council": "civic", "Freight": "wharf", "Market": "market",
                 "Quay": "market", "Well": "terrace", "Watch": "headland"}[k["id"]]
        reg = Rect((x0 + x1) / 2, (y0 + y1) / 2, k["w"], k["d"])

        def lay(layer, rank, k=k, style=style, rng=rng, box=(x0, y0, x1, y1)):
            if k["id"] in ("Watch",):
                lay_voronoi(layer, lambda q: q + box[:2], 0, box[2] - box[0], 0, box[3] - box[1], .85, style, rng, rank, (1, 0), "flag", 1.3, .010)
            elif k["id"] == "Well":  # rings of cobble round the well head, pale flags beyond
                lay_voronoi(layer, lambda q: q + box[:2], 0, box[2] - box[0], 0, box[3] - box[1], .52, style, rng, rank, (1, 0), "flag", 1.2, .008)
            else:
                lay_rect(layer, *box, style, rng, rank, "s" if k["id"] in ("Practice", "Inspection", "Tea", "Quay") else "e")
        out.append((k["id"], reg, lay, style))
    plazas = [Poly(t["poly"]) for t in c["terraces"]]
    hard = [r for n, r, _, _ in out if n not in ("stair", "steps")] + plazas
    for k, meet in enumerate(meetings(c["streets"])):
        if any(r.sdf(meet.c[None])[0] < -.4 for r in hard):  # courts and yards already run through
            continue

        def lay(layer, rank, meet=meet, k=k):
            lay_fan(layer, meet, style_at(meet.c), np.random.default_rng(4000 + k), rank)
        out.append((f"meet{k}", meet, lay, None))
    order = sorted(c["streets"], key=lambda t: (-(1 if t.get("cart") else 0), -t["width"], t["kind"] == "path", t["id"]))
    for t in order:
        reg = Strip(t["points"], t["width"])

        def lay(layer, rank, t=t):
            rng = np.random.default_rng(int.from_bytes(t["id"].encode(), "little") % (2 ** 31))
            lay_street(layer, t, rank, style_at, rng, plazas)
        out.append((t["id"], reg, lay, None))
    for t in c["terraces"]:
        poly = np.array(t["poly"], float)
        reg = Poly(poly)

        def lay(layer, rank, poly=poly, t=t):
            rng = np.random.default_rng(len(t["id"]) * 31)
            (x0, y0), (x1, y1) = poly.min(0), poly.max(0)
            if t["id"] in ("Beacon terrace", "Shrine forecourt"):
                lay_voronoi(layer, lambda q: q + (x0, y0), 0, x1 - x0, 0, y1 - y0, .8, "headland", rng, rank, (1, 0), "flag", 1.3, .010)
            else:
                lay_rect(layer, x0, y0, x1, y1, "wharf" if t["id"].startswith("Fr") else "lantern", rng, rank, "e", 0)
        out.append((t["id"], reg, lay, None))
    # hard standings the drawing implies but does not outline
    for name, e, s, w, d, yaw, style, size in YARDS:
        reg = Rect(e, s, w, d, yaw)

        def lay(layer, rank, reg=reg, style=style, size=size):
            rng = np.random.default_rng(int(reg.c[0] * 100))
            to = lambda q: reg.c + q[:, :1] * reg.u + q[:, 1:] * reg.v  # noqa: E731
            keep = lambda p: reg.sdf(p) < -.9 + 1.1 * rng.random()  # noqa: E731
            lay_voronoi(layer, to, -reg.h[0], reg.h[0], -reg.h[1], reg.h[1], size, style, rng, rank, reg.u, "apron", 1.4, .013, keep)
        out.append((name, reg, lay, None))
    # verges: worn cobble and broken flag between kerb and wall, thinning into the ground
    for t in order:
        d0 = style_at(np.array(t["points"][len(t["points"]) // 2][:2]))
        if t["kind"] in ("path", "deck", "stair") or (d0 in ("terrace", "headland") and t["id"] not in ("ST-26", "ST-58b")):
            continue
        reg = Strip(t["points"], t["width"] + 1.5)

        def lay(layer, rank, t=t, d0=d0):
            rng = np.random.default_rng(int.from_bytes(t["id"].encode(), "big") % (2 ** 31))
            p = np.array(t["points"], float)[:, :2]
            for a, b in zip(p, p[1:]):
                L = float(np.linalg.norm(b - a))
                if L < .4:
                    continue
                d = (b - a) / L
                side = np.array([-d[1], d[0]])
                to = lambda q: a + q[:, :1] * d + q[:, 1:] * side  # noqa: E731,B023
                w = t["width"] / 2
                for s_ in (1, -1):
                    v0, v1 = sorted((s_ * w, s_ * (w + .75)))
                    keep = lambda c: rng.random() < 1.05 - .75 * (abs((c - a) @ side) - w) / .75  # noqa: E731,B023
                    lay_voronoi(layer, to, 0, L, v0, v1, .36, d0, rng, rank, d, "verge", 1.3, .016, keep)
        out.append((t["id"] + "v", reg, lay, None))
    # aprons round the houses: half-sunk flags and cobbles, thinner where nobody walks
    for l in lots:
        mg = l["pad"]["margin"]
        reg = Rect(l["e"], l["s"], l["w"], l["d"], l["yaw"], mg)

        def lay(layer, rank, l=l, reg=reg):
            rng = np.random.default_rng(int(l["e"] * 1000) % 99991)
            to = lambda q: reg.c + q[:, :1] * reg.u + q[:, 1:] * reg.v  # noqa: E731
            style = DISTRICT_STYLE[l["district"][:2]]
            inner = Rect(l["e"], l["s"], l["w"], l["d"], l["yaw"])
            size = {"wharf": 1.0, "market": .82, "civic": .88, "lantern": .84, "terrace": .60, "headland": .85}[style]
            drop = {"wharf": .10, "market": .05, "civic": .03, "lantern": .08, "terrace": .16, "headland": .35}[style]
            door = {"N": -reg.v, "S": reg.v, "E": reg.u, "W": -reg.u}[l["door"]]
            c0 = np.array([l["e"], l["s"]])

            def keep(p):
                near = (p - c0) @ door > 0 and abs(np.cross(np.append(p - c0, 0), np.append(door, 0))[2]) < 1.5
                return inner.sdf(p) > -.35 and (near or rng.random() > drop)
            lay_voronoi(layer, to, -reg.h[0], reg.h[0], -reg.h[1], reg.h[1], size, style, rng, rank, reg.u, "apron", 1.35, .014, keep)
        out.append((l["id"], reg, lay, None))
    return out


def resolve(c):
    regions = rank_regions(c)
    layer = Layer()
    for rank, (name, reg, lay, _) in enumerate(regions):
        if lay is not None:
            lay(layer, rank)
    blocks_ = [Rect(l["e"], l["s"], l["w"], l["d"], l["yaw"]) for l in c["lots"]]
    items = layer.items
    n = len(items)
    centre = np.array([i[0].mean(0) for i in items])
    reach = np.array([np.linalg.norm(i[0] - i[0].mean(0), axis=1).max() for i in items])
    rank = np.array([i[5] for i in items])
    alive = np.ones(n, bool)
    polys = [i[0] for i in items]
    clipped = np.zeros(n, bool)

    def carve(reg, ids, gap, outside=True):
        """Trim polygons in ids so nothing lies inside reg (outside=True) or beyond it (outside=False)."""
        sgn = 1.0 if outside else -1.0
        d = sgn * reg.sdf(centre[ids])
        alive[ids[d < -reach[ids]]] = False
        ids = ids[(d <= reach[ids] + gap) & (d >= -reach[ids])]
        if not len(ids):
            return
        size = np.array([len(polys[k]) for k in ids])
        deep = np.minimum.reduceat(sgn * reg.sdf(np.vstack([polys[k] for k in ids])), np.concatenate([[0], np.cumsum(size)[:-1]])) - gap
        for k in ids[deep < -.004]:
            for _ in range(12):
                p = polys[k]
                v = sgn * reg.sdf(p) - gap
                w = int(np.argmin(v))
                if v[w] >= -.004:
                    break
                c0 = p.mean(0)
                q = p[w]
                # tangent at the point of the boundary between the worst corner and the middle
                g = sgn * grad(reg, q + (c0 - q) * min(.9, max(.05, -v[w] / max(1e-6, float(np.linalg.norm(c0 - q))))))
                dq = float(sgn * reg.sdf(q[None])[0]) - gap
                polys[k] = st.clip(p, -g, float(-g @ q) + dq)
                clipped[k] = True
                if len(polys[k]) < 3 or st.area(polys[k]) < .008:
                    alive[k] = False
                    break

    tree_e = np.argsort(centre[:, 0])
    xs = centre[tree_e, 0]
    for r, (name, reg, lay, _) in enumerate(regions):
        x0, y0, x1, y1 = reg.box
        a, b = np.searchsorted(xs, x0 - 2.5), np.searchsorted(xs, x1 + 2.5)
        ids = tree_e[a:b]
        ids = ids[(centre[ids, 1] > y0 - 2.5) & (centre[ids, 1] < y1 + 2.5) & alive[ids]]
        weaker = ids[rank[ids] > r]
        if len(weaker):
            carve(reg, weaker, .008)
        own = ids[(rank[ids] == r) & alive[ids]]
        if len(own) and lay is not None and not isinstance(reg, Meet):  # fans are cut exactly as they are laid
            carve(reg, own, -.01, False)
    for reg in blocks_:
        x0, y0, x1, y1 = reg.box
        a, b = np.searchsorted(xs, x0 - 2), np.searchsorted(xs, x1 + 2)
        ids = tree_e[a:b]
        ids = ids[(centre[ids, 1] > y0 - 2) & (centre[ids, 1] < y1 + 2) & alive[ids]]
        carve(reg, ids, .015)
    out = []
    for k in range(n):
        if alive[k] and len(polys[k]) >= 3:
            p = polys[k]
            a = st.area(p)
            if a < 0:
                p, a = p[::-1], -a
            if a > (.004 if items[k][2] == "cobble" else .012):
                out.append((p, *items[k][1:5], items[k][6], bool(clipped[k])))
    print(f"[infra] paving: {len(out)} stones of {n} cells", flush=True)
    return out, regions


def chip(poly):
    """The point of a fan stone cut off where two ways part: too small and thin to lay. The grit bed shows instead."""
    if st.area(poly) > .05:
        return False
    side = np.roll(poly, -1, 0) - poly
    ln = np.linalg.norm(side, axis=1)
    return min(np.ptp(poly @ [-d[1], d[0]]) for d in side[ln > .012] / ln[ln > .012, None]) < .15


MENDED = ("slab", "broken", "fan", "track", "flag", "kerb", "gutter", "mend")
PIXELS = 10  # per metre, for finding unpaved ground


def bare_ground(c, cells, least=.08, most=3.):
    """Holes in the walking surface that no stone was laid for, as lists of plan points 10 cm apart.

    The trimming at a junction can leave a stone with nothing to stand on. Wider openings are other builders' floors."""
    from PIL import Image, ImageDraw
    from scipy import ndimage
    size = (5000, 5600)

    def draw(polys):
        im = Image.new("1", size)
        d = ImageDraw.Draw(im)
        for q in polys:
            d.polygon([tuple(v) for v in np.asarray(q)[:, :2] * PIXELS], fill=1)
        return np.array(im)

    def corners(r):
        return [r.c + r.u * r.h[0] * a + r.v * r.h[1] * b for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    im = Image.new("1", size)
    d = ImageDraw.Draw(im)
    for t in (q for q in c["streets"] if q["kind"] not in ("path", "deck")):
        p, w = [(e * PIXELS, q * PIXELS) for e, q, _ in t["points"]], (t["width"] - .1) * PIXELS
        d.line(p, fill=1, width=int(w))
        for x, y in p:
            d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=1)
    walk = np.array(im) | draw([[(k["e"], k["s"]), (k["e"] + k["w"], k["s"]), (k["e"] + k["w"], k["s"] + k["d"]), (k["e"], k["s"] + k["d"])] for k in c["courts"]]
                               + [t["poly"] for t in c["terraces"]])
    walk &= ~draw([corners(r) for n, r, _, _ in rank_regions(c) if n in ("stair", "steps", "bridge")]
                  + [corners(Rect(l["e"], l["s"], l["w"], l["d"], l["yaw"], (.05,) * 4)) for l in c["lots"]])
    from tools.shuangjin.infra.works import WELL
    y, x = np.ogrid[0:size[1], 0:size[0]]
    walk &= (x / PIXELS - WELL[0]) ** 2 + (y / PIXELS - WELL[1]) ** 2 > 1.4 ** 2
    label, n = ndimage.label(ndimage.binary_opening(walk & ~draw([k[0] for k in cells]), iterations=2))
    out = []
    for k, box in enumerate(ndimage.find_objects(label), 1):
        j, i = np.nonzero(label[box] == k)
        if least * PIXELS ** 2 < len(i) < most * PIXELS ** 2:
            out.append((np.stack([i + box[1].start, j + box[0].start], 1) + .5) / PIXELS)
    return out


def fitted(points, around, gap=.007):
    """One convex flag over these points, trimmed against the convex stones beside it along whichever of their edges costs least."""
    from scipy.spatial import ConvexHull
    ring = np.concatenate([points + .07 * np.array([math.cos(a), math.sin(a)]) for a in np.arange(8) * math.pi / 4])
    poly = ring[ConvexHull(ring).vertices]
    for q in around:
        side = np.roll(q, -1, 0) - q
        ln = np.linalg.norm(side, axis=1)
        out = np.stack([side[:, 1], -side[:, 0]], 1)[ln > .012] / ln[ln > .012, None]
        at = (out * q[ln > .012]).sum(1)
        if ((poly @ out.T).min(0) >= at + gap - .001).any():
            continue
        cuts = [st.clip(poly, -n, -d - gap) for n, d in zip(out, at)]
        poly = max(cuts, key=lambda k: abs(st.area(k)) if len(k) > 2 else 0.)
        if len(poly) < 3:
            break
    return poly


def fill_gaps(c, cells):
    """Flags for the holes, in the style of the stones round them."""
    from scipy.spatial import cKDTree
    centre = np.array([k[0].mean(0) for k in cells])
    tree, out = cKDTree(centre), []
    for hole in bare_ground(c, cells):
        seeds = [hole[np.argmin(np.linalg.norm(hole - hole.mean(0), axis=1))]]
        while len(seeds) < math.ceil(len(hole) / PIXELS ** 2 / .22):
            seeds.append(hole[np.argmax(np.min([np.linalg.norm(hole - q, axis=1) for q in seeds], axis=0))])
        near = tree.query_ball_point(hole.mean(0), float(np.linalg.norm(hole - hole.mean(0), axis=1).max()) + 1.8)
        beside = [cells[k][0] for k in near]
        like = cells[tree.query(hole.mean(0))[1]]
        own = np.argmin([np.linalg.norm(hole - q, axis=1) for q in seeds], axis=0)
        for k in range(len(seeds)):
            if (own == k).sum() < 4:
                continue
            q = fitted(hole[own == k], beside)
            if len(q) >= 3 and st.area(q) > .03:
                beside.append(q)
                out.append((q, like[1], "mend", 0., like[4], None, True))
    print(f"[infra] paving: {len(out)} flags fitted into bare ground", flush=True)
    return out


def unstack(cells, fresh=0):
    """Trim every stone that still reaches in under another. Fans keep their shape, otherwise the larger stone does.

    The gutters lie lower than the paving and are meant to run in under it. Stones before `fresh` are known to be clear of one another."""
    from scipy.spatial import cKDTree
    q = [np.asarray(k[0]) if st.area(k[0]) > 0 else np.asarray(k[0])[::-1] for k in cells]
    c = np.array([p.mean(0) for p in q])
    r = np.array([np.linalg.norm(p - m, axis=1).max() for p, m in zip(q, c)])
    pairs = cKDTree(c).query_pairs(1.3, output_type="ndarray")
    pairs = pairs[pairs.max(1) >= fresh]
    pairs = pairs[np.linalg.norm(c[pairs[:, 0]] - c[pairs[:, 1]], axis=1) < r[pairs].sum(1) - .03]
    low = np.array([k[2] == "gutter" for k in cells])
    fan = np.array([k[2] in ("fan", "kerb") for k in cells])
    pairs = pairs[~(low[pairs[:, 0]] ^ low[pairs[:, 1]]) | fan[pairs].any(1)]
    size = np.array([st.area(p) for p in q])
    moved = set()
    for i, j in pairs[np.lexsort((pairs[:, 1], pairs[:, 0]))]:
        if len(q[i]) < 3 or len(q[j]) < 3:
            continue
        i, j = min(i, j), max(i, j)
        keep, trim = (i, j) if (fan[i], size[i]) >= (fan[j], size[j]) or i < fresh <= j and not fan[j] else (j, i)
        side = np.roll(q[keep], -1, 0) - q[keep]
        ln = np.linalg.norm(side, axis=1)
        out = np.stack([side[:, 1], -side[:, 0]], 1)[ln > .012] / ln[ln > .012, None]
        at = (out * q[keep][ln > .012]).sum(1)
        if not len(out) or ((q[trim] @ out.T).min(0) >= at - .006).any():  # they only touch
            continue
        cut = [st.clip(q[trim], -n, -d - GAP) for n, d in zip(out, at)]
        q[trim] = max(cut, key=lambda p: abs(st.area(p)) if len(p) > 2 else 0.)
        moved.add(trim)
    return [k if i not in moved else (q[i], *k[1:6], True) for i, k in enumerate(cells) if i not in moved or forks.worth(q[i])]


def flush(c, cells):
    """Where one way opens into another, its kerb and drain stop. A few stones that run on are laid as flags of the floor."""
    own = {"kerb": .20, "gutter": .47}  # deeper than this in any way, it is not at the edge of its own
    ids = [i for i, k in enumerate(cells) if k[2] in own]
    p = np.array([cells[i][0].mean(0) for i in ids])
    deep = np.full(len(p), -9.)
    for t in c["streets"]:
        if t["kind"] not in ("deck", "path"):
            deep = np.maximum(deep, -Strip(t["points"], t["width"]).sdf(p))
    cells = list(cells)
    for i, d in zip(ids, deep):
        if d > own[cells[i][2]]:
            cells[i] = (*cells[i][:2], "flag", 0., cells[i][4], None, True)
    return cells


def overhanging(c, cells, ctr, h0, gx, gy, height, least=.08):
    """Flags round a house whose rim ends in the air because the ground falls away right beside them."""
    out = np.zeros(len(cells), bool)
    ids = np.array([i for i, k in enumerate(cells) if k[2] in ("apron", "verge")])
    p, own = [], []
    for i in ids:
        q = cells[i][0]
        q = np.vstack([q, (q + np.roll(q, -1, 0)) / 2])
        d = q - ctr[i]
        p.append(q + d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6) * .10)
        own.append(np.full(len(q), i))
    p, own = np.vstack(p), np.concatenate(own)
    rim = h0[own] + gx[own] * (p[:, 0] - ctr[own, 0]) + gy[own] * (p[:, 1] - ctr[own, 1])
    np.logical_or.at(out, own, rim - height(p[:, 0], p[:, 1]) > least)
    out[ids] &= off_masonry(c, *ctr[ids].T, .75)                  # beside a wall the drop is the wall's
    return out


def on_a_bank(c, g, cells, ctr, steep=.40, reach=.4):
    """Flags round a house and verge stones in the face of an earth bank. The bank stays bare for the planting."""
    out = np.zeros(len(cells), bool)
    ids = np.flatnonzero([k[2] in ("apron", "verge") for k in cells])
    (e0, z0), (e1, z1), (s0, z2), (s1, z3) = (g.surface(*(ctr[ids] + o).T) for o in ((-reach, 0), (reach, 0), (0, -reach), (0, reach)))
    grade = np.hypot(e1 - e0, s1 - s0) / (2 * reach)
    out[ids] = (grade > steep) & np.isin([z0, z1, z2, z3], (1, 2)).all(0) & off_masonry(c, *ctr[ids].T, .45)
    return out


def stranded(cells, ctr, lies):
    """Flags round a house that are left alone in the soil where their neighbours could not lie."""
    from scipy.spatial import cKDTree
    own = np.flatnonzero([k[2] == "apron" for k in cells])
    out = np.zeros(len(cells), bool)
    near = cKDTree(ctr[own]).query_ball_point(ctr[own], 1.25)
    for i, js in zip(own, near):
        js = own[js]
        out[i] = len(js) > 4 and lies[js].sum() < .4 * len(js)
    return out


def edging(c, g, cells):
    """A row of kerb stones where paving without a kerb of its own ends at open soil: courts, terraces, level stair streets."""
    from scipy.spatial import cKDTree
    from tools.shuangjin.infra import paved_edges
    from tools.shuangjin.survey.geom import seg_dist
    kerbed = {t["id"] for t in c["streets"] if t["kind"] != "stair"}
    rows = [r["line"] for r in c["retaining"] if r["kind"] not in ("bund", "kerb")] + [w["line"] for w in c["walls"]] + [r["line"] for r in paved_edges.edges(c, g)]
    walls = np.array([[*p[:2], *q[:2]] for r in rows for p, q in zip(r, r[1:])], float)
    flights = [(np.array(f["from"][:2]), np.array(f["to"][:2]), f["width"] / 2) for f in c["stairs"]]
    centres, dist = np.array([[x["e"], x["s"]] for x in c["lots"]]), [x["district"][:2] for x in c["lots"]]
    laid = cKDTree([k[0].mean(0) for k in cells])
    rng, out = np.random.default_rng(1411), []
    for p, n, name in paved_edges._sides(c, stairs=True):
        if name in kerbed:
            continue
        hi, zi = g.surface(*(p - n * .10).T)
        ok = np.isin(zi, (3, 4, 5))
        for off in (.07, .24):
            lo, zo = g.surface(*(p + n * off).T)
            ok &= (zo == 1) & (np.abs(hi - lo) < .12)
        mid = p + n * .07
        for i in np.flatnonzero(ok):
            v, w = walls[:, 2:] - walls[:, :2], mid[i] - walls[:, :2]
            t = np.clip((v * w).sum(1) / np.maximum((v * v).sum(1), 1e-9), 0, 1)
            ok[i] = np.linalg.norm(w - v * t[:, None], axis=1).min() > .34 and not any(seg_dist(a, b, *p[i])[0] < r + .42 for a, b, r in flights)
        d = np.array([-n[0, 1], n[0, 0]])
        d = d if (p[-1] - p[0]) @ d > 0 else -d
        u = (p - p[0]) @ d
        i = 0
        while i < len(p):
            j = i
            while ok[i] and j + 1 < len(p) and ok[j + 1]:
                j += 1
            if j > i and u[j] - u[i] > .5:
                x = float(u[i])
                while x < u[j] - .25:
                    y = min(x + rng.uniform(.55, .95), float(u[j]))
                    y = float(u[j]) if u[j] - y < .3 else y
                    q = np.array([p[0] + d * (x + GAP), p[0] + d * (y - GAP), p[0] + d * (y - GAP) + n[0] * .14, p[0] + d * (x + GAP) + n[0] * .14]) - n[0] * .012
                    m = q.mean(0)
                    if not any(Poly(cells[k][0]).sdf(m[None])[0] < 0 for k in laid.query_ball_point(m, .9)):
                        style = DISTRICT_STYLE[dist[int(np.argmin(np.linalg.norm(centres - m, axis=1)))]]
                        over = float(np.interp((x + y) / 2, u, hi)) - float(g.surface(*m[:, None])[0][0])  # level with the paving, not with the soil
                        out.append((q if st.area(q) > 0 else q[::-1], style, "kerb", over + .012, d, "Stone_Step", False))
                    x = y
            i = j + 1
    print(f"[infra] paving: {len(out)} edging stones set where paving met open soil", flush=True)
    return out


def off_masonry(c, e, s, reach=.8):
    """True for points farther than reach from every wall, quay and flight. Beside those the terrain is cut down on purpose."""
    lines = [r["line"] for r in c["retaining"] if r["kind"] not in ("bund", "kerb")] + [r["line"] for r in c["banks"]]
    seg = [(p[:2], q[:2], 0.) for r in lines for p, q in zip(r, r[1:])] + [(f["from"][:2], f["to"][:2], f["width"] / 2) for f in c["stairs"]]
    a, b, r = (np.array(k, float) for k in zip(*seg))
    p = np.stack([np.asarray(e, float), np.asarray(s, float)], 1)
    out = np.ones(len(p), bool)
    if not len(p):
        return out
    near = ((np.maximum(a, b) + r[:, None] + reach > p.min(0)) & (np.minimum(a, b) - r[:, None] - reach < p.max(0))).all(1)
    for u, v, w in zip(a[near], b[near], r[near]):
        d = v - u
        t = np.clip((p - u) @ d / max(float(d @ d), 1e-9), 0, 1)
        out &= np.linalg.norm(p - u - t[:, None] * d, axis=1) > w + reach
    return out


def bury_grit(m, c, deep=.24):
    """No bed comes up in open soil. Whatever reaches out past the paving goes well under, whichever pass laid it.

    In the inner corner of two ways the terrain mesh sags up to 19 cm below the ground it was cut from."""
    if "Gravel" not in m.slots:
        return
    v = np.vstack(m.v)
    grit = np.unique([i for f, k in zip(m.faces, m.fmat) if m.slots[k] == "Gravel" for i in f])
    e, s = v[grit, 0] + 225., 275. - v[grit, 1]
    soil = np.isin(ground.zone(e, s), (1, 2)) & off_masonry(c, e, s, .45)
    ids = grit[soil]
    if len(ids):
        v[ids, 2] = np.minimum(v[ids, 2], ground.height(e[soil], s[soil]) - deep)
        m.v, m.c = [v], [np.vstack(m.c)]


# Lanes whose open edge has been bedded again and looked at. The main sheet leaves the same pits beside most lanes without
# a kerb. A lane added here changes every paving tile it crosses, so rebuild, import and look at those tiles as well.
RIM_LANES = ("ST-49", "ST-52")


def covered(xy, stones):
    """True for the points that lie under one of these convex stones."""
    from scipy.spatial import cKDTree
    out, tree = np.zeros(len(xy), bool), cKDTree(xy)
    for p in stones:
        c = p.mean(0)
        i = np.array(tree.query_ball_point(c, np.linalg.norm(p - c, axis=1).max()), int)
        if len(i):
            d, q = np.roll(p, -1, 0) - p, xy[i][:, None] - p
            side = d[:, 0] * q[..., 1] - d[:, 1] * q[..., 0]
            out[i[(side >= 0).all(1) | (side <= 0).all(1)]] = True
    return out


def open_rim(m, c, cx, cy, stones, n=4, slack=.03):
    """Fine cells for a second bed wherever the main sheet leaves a pit between the paving and open soil: (corners, level, paved).

    The main sheet dives below the soil over one 36 cm cell. On a lane that runs across the grid it is then deep under
    the last stones, where the ground is still cut 15 cm down. Finer cells hold the level of the bed until the outer
    15 cm of the paving, where the cut is only 4 cm deep. Kerbs, walls, quays and flights cover their own rim."""
    none = np.zeros((0, 4, 2), int), np.zeros((0, 4)), np.zeros((0, 4), bool)
    g, around = ground.load(), int(round(CHUNK / .36))
    pitch, origin = CHUNK / around, np.array([cx, cy]) * CHUNK
    lanes = [Strip(t["points"], t["width"] + 1.) for t in c["streets"] if t["id"] in RIM_LANES]
    lanes = [r for r in lanes if (np.array(r.box[:2]) < origin + CHUNK).all() and (np.array(r.box[2:]) > origin).all()]
    if not lanes:
        return none
    k = np.arange(around * n + 1)
    e, s = np.meshgrid(origin[0] + k * pitch / n, origin[1] + k * pitch / n, indexing="ij")
    level, zone = g.surface(e, s)
    paved, soil = np.isin(zone, (3, 5)), np.isin(zone, (1, 2))
    four = lambda f: np.stack([f[:-1, 1:], f[1:, 1:], f[1:, :-1], f[:-1, :-1]], -1)  # noqa: E731
    p4, l4 = four(paved), four(level)
    ok = p4.any(-1) & (p4 | four(soil)).all(-1) & (np.ptp(l4, axis=-1) < .20)
    # Only the coarse cells that reach out into soil, and no soil next to masonry: there the ground is cut on purpose.
    block = lambda f, test: test(f.reshape(around, n, around, n, *f.shape[2:]), axis=(1, 3))  # noqa: E731
    ok &= np.repeat(np.repeat(block(four(soil).any(-1), np.any), n, 0), n, 1)
    x, y = np.nonzero(ok)
    beside = np.min([r.sdf(origin + pitch / n * (np.stack([x, y], -1) + .5)) for r in lanes], axis=0) < 0
    x, y = x[beside], y[beside]
    if not len(x):
        return none
    corner = np.stack([x, y], -1)[:, None] + [(0, 1), (1, 1), (1, 0), (0, 0)]
    clear = off_masonry(c, *(origin + pitch / n * corner).reshape(-1, 2).T, .45).reshape(-1, 4).all(1)
    mid = origin + pitch / n * (np.stack([x, y], -1) + .5)
    clear &= ~stair_beds(c, *mid.T)[0]
    x, y, corner, mid = x[clear], y[clear], corner[clear], mid[clear]
    if not len(x):
        return none
    # A pit is ground that no stone covers with the grit well below its level. Its whole coarse cell gets the finer bed.
    want, z = g.surface(*mid.T)
    pit = np.isin(z, (3, 5)) & (want - grit_level(m, mid) > slack)
    pit[pit] = ~covered(mid[pit], stones)
    cell = x // n * around + y // n
    keep = np.isin(cell, np.unique(cell[pit]))
    return corner[keep], l4[x[keep], y[keep]], p4[x[keep], y[keep]]


def grit_level(m, xy):
    """Top of the grit laid so far at plan points, -inf where there is none."""
    from scipy.spatial import cKDTree
    out = np.full(len(xy), -np.inf)
    if "Gravel" not in m.slots or not len(xy):
        return out
    v, k = np.vstack(m.v), m.slots.index("Gravel")
    t = np.array([(f[0], f[i - 1], f[i]) for f, slot in zip(m.faces, m.fmat) if slot == k for i in range(2, len(f))])
    p, h = np.stack([v[:, 0] + 225., 275. - v[:, 1]], 1)[t], v[t, 2]
    a, b, d = p[:, 0], p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    det = b[:, 0] * d[:, 1] - b[:, 1] * d[:, 0]
    flat = np.abs(det) > 1e-9                                    # the upright returns have no area in plan
    a, b, d, det, h = a[flat], b[flat], d[flat], det[flat], h[flat]
    centre = a + (b + d) / 3
    reach = np.sqrt((np.stack([a, a + b, a + d], 1) - centre[:, None]) ** 2 @ np.ones(2)).max()
    for i, near in enumerate(cKDTree(centre).query_ball_point(xy, reach)):
        near = np.array(near, int)
        q = xy[i] - a[near]
        u = (q[:, 0] * d[near, 1] - q[:, 1] * d[near, 0]) / det[near]
        w = (q[:, 1] * b[near, 0] - q[:, 0] * b[near, 1]) / det[near]
        hit = (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6)
        if hit.any():
            r = near[hit]
            out[i] = (h[r, 0] + u[hit] * (h[r, 1] - h[r, 0]) + w[hit] * (h[r, 2] - h[r, 0])).max()
    return out


def bed_rim(m, c, cx, cy, stones, shelter, lanes, n=4):
    """Carry the grit out to the edge of the cut along lanes without a kerb. It is laid over the main sheet, which stays."""
    corner, level, paved = open_rim(m, c, cx, cy, stones, n)
    if not len(corner):
        return
    size = CHUNK / round(CHUNK / .36) / n
    index, first, inv = np.unique(corner.reshape(-1, 2), axis=0, return_index=True, return_inverse=True)
    quad, xy = inv.reshape(-1, 4), np.array([cx, cy]) * CHUNK + size * index
    h, on = level.ravel()[first].copy(), paved.ravel()[first]
    # Corners out in the soil are drawn back to the edge of the paving, so the strip ends in a line along the lane.
    out = np.flatnonzero(~on)
    if len(out):
        off, x, y = ground.load().kerb(*xy[out].T)
        lev, zone = ground.load().surface(x, y)
        near = np.isin(zone, (3, 5)) & (off < 1.5 * size) & (np.abs(lev - h[out]) < .20)
        xy[out[near]], h[out[near]], on[out[near]] = np.stack([x, y], 1)[near], lev[near], True
    # Any that cannot be goes under at once. bury_grit takes it to its full depth, as it does with every other bed.
    z = h - np.where(on, .015 + .005 * basin(xy) - .002 * st.noise(xy, 2.0, 5), .24)
    tri = np.vstack([quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]])
    d = xy[tri[:, 1:]] - xy[tri[:, :1]]
    tri = tri[d[:, 0, 1] * d[:, 1, 0] - d[:, 0, 0] * d[:, 1, 1] > 1e-6]      # some have no area left once their corners moved
    v = np.column_stack([xy[:, 0] - 225., 275. - xy[:, 1], z])
    damp = st.smooth(-.1, .5, st.fbm(xy, .35, 9))
    strip = Mesh("rim")  # finished by itself, so wear, wet and shelter match the sheet beside it
    strip.add(v, tri, "Gravel", color=np.stack([.55 + .2 * damp, 0 * damp, .30 + .5 * damp, 0 * damp], 1))
    _finish(strip, shelter, lanes)
    v, color = np.vstack(strip.v), np.vstack(strip.c)
    fit_bedding(m, v, tri, size)
    m.add(v, tri, "Gravel", color=color, uvs=xy[tri])
    edges = {(a, b) for f in tri.tolist() for a, b in zip(f, f[1:] + f[:1])}
    top = v[[k for k in sorted(edges) if k[::-1] not in edges]]
    side = np.concatenate([top, top[:, ::-1] - (0, 0, .10)], axis=1)[:, ::-1]
    m.add(side.reshape(-1, 3), np.arange(4 * len(side)).reshape(-1, 4), "Gravel", color=(.58, .04, .29, 0))


def quarter(poly, longest=.40):
    """Cut a stone across its long side until every piece is small enough to follow a twist in the ground."""
    todo, out = [np.asarray(poly, float)], []
    while todo:
        p = todo.pop()
        c = p.mean(0)
        axis = np.linalg.eigh((p - c).T @ (p - c))[1][:, 1]
        t = (p - c) @ axis
        if np.ptp(t) <= longest:
            out.append(st.shrink(p, .006))
            continue
        mid = (t.max() + t.min()) / 2 + .06 * np.ptp(t) * math.sin(41 * c[0] + 23 * c[1])  # never two cuts in line
        for side in (1, -1):
            half = st.clip(p, axis * side, float((c + axis * mid) @ axis) * side)
            if len(half) >= 3 and abs(st.area(half)) > .006:
                todo.append(half)
    return [q for q in out if len(q) >= 3 and st.area(q) > .1 * longest ** 2]


def misfit(cells, height):
    """Lift stones onto the ground: (centre, height, grade e, grade s, worst gap under any corner).

    No stone tilts more than lift allows, so none is left lying on a steep bank: single stones there read as loose scales."""
    ctr, h0, gx, gy = lift([k[0] for k in cells], np.array([k[4] for k in cells], float), height)
    size = np.array([len(k[0]) for k in cells])
    own = np.repeat(np.arange(len(cells)), size)
    v = np.vstack([k[0] for k in cells])
    v = v + (ctr[own] - v) * .06
    gap = height(v[:, 0], v[:, 1]) - (h0[own] + gx[own] * (v[:, 0] - ctr[own, 0]) + gy[own] * (v[:, 1] - ctr[own, 1]))
    return ctr, h0, gx, gy, np.maximum.reduceat(np.abs(gap), np.concatenate([[0], np.cumsum(size)[:-1]]))


def lift(p2, axes, g, max_slope=.22):
    """Best plane through the finished ground under each polygon. p2: list of (n, 2). Returns heights at vertices and centres."""
    c = np.array([p.mean(0) for p in p2])
    r = np.array([max(.08, .5 * np.linalg.norm(p - p.mean(0), axis=1).mean()) for p in p2])
    h0 = g(c[:, 0], c[:, 1])
    a = axes / np.maximum(np.linalg.norm(axes, axis=1, keepdims=True), 1e-9)
    b = np.stack([-a[:, 1], a[:, 0]], 1)
    hx1, hx0 = g(*(c + a * r[:, None]).T), g(*(c - a * r[:, None]).T)
    hy1, hy0 = g(*(c + b * r[:, None]).T), g(*(c - b * r[:, None]).T)
    def slope(a, m, b):
        fwd, back = (b - m) / r, (m - a) / r
        both = (b - a) / (2 * r)
        pick = np.where(np.abs(fwd) < np.abs(back), fwd, back)
        return np.where(np.abs(fwd - back) < .12, both, pick)
    along, over = np.clip(slope(hx0, h0, hx1), -max_slope, max_slope), np.clip(slope(hy0, h0, hy1), -max_slope, max_slope)
    grade = a * along[:, None] + b * over[:, None]
    return c, h0, grade[:, 0], grade[:, 1]


def build():
    c = city()
    g = ground.load()
    height = lambda e, s: survey_forks.cobbled(g, e, s, g.surface(np.asarray(e), np.asarray(s))[0])  # noqa: E731
    zone = lambda e, s: g.surface(np.asarray(e), np.asarray(s))[1]  # noqa: E731
    CACHE.mkdir(parents=True, exist_ok=True)
    keep = CACHE / "cells.sjc"
    if os.environ.get("INFRA_CELLS") == "reuse" and keep.is_file():  # skip the layout while tuning finishes
        cells = cache_data.loads(keep.read_bytes())
    else:
        cells = resolve(c)[0]
        keep.write_bytes(cache_data.dumps(cells))
    from tools.shuangjin.infra.works import WELL
    shaft, dry = np.array(WELL), []
    for k in cells:  # open the well: stones stop under its kerb
        p = k[0]
        if np.linalg.norm(p - shaft, axis=1).min() < 1.6:
            n = p.mean(0) - shaft
            n = n / max(np.linalg.norm(n), 1e-6)
            p = st.clip(p, -n, float(-n @ shaft) - .84)
            if len(p) < 3 or abs(st.area(p)) < .01:
                continue
            k = (p, *k[1:6], k[6] or len(p) != len(k[0]) or not np.allclose(p, k[0]))
        dry.append(k)
    cells = [k for k in dry if k[2] != "fan" or not chip(k[0])]
    cells += fill_gaps(c, cells)
    cells = unstack(forks.part(flush(c, cells)))
    kerbs = edging(c, g, cells)
    cells = unstack(cells + kerbs, len(cells))
    # a stone stays only where the ground under all of it is one surface: nothing bridges a cut or hangs over an edge
    ctr, h0, gx, gy, worst = misfit(cells, height)
    limit = np.array([{"verge": .035, "apron": .045, "flag": .10, "mend": .06}.get(k[2], .16) for k in cells])
    lies = worst < limit
    print(f"[infra] paving: {int((~lies).sum())} stones dropped that would not lie flat", flush=True)
    rocking = [k for k, ok in zip(cells, lies) if not ok and k[2] in MENDED]
    lies &= ~overhanging(c, cells, ctr, h0, gx, gy, height)
    lies &= ~on_a_bank(c, g, cells, ctr)
    lies &= ~stranded(cells, ctr, lies)
    cells, ctr, h0, gx, gy = [k for k, ok in zip(cells, lies) if ok], ctr[lies], h0[lies], gx[lies], gy[lies]
    # Where two ways meet at different levels the stones that would rock are laid again as small flags on the twist.
    for longest in (.42, .24):
        small = [(q, k[1], "mend", 0., k[4], k[5], True) for k in rocking for q in quarter(k[0], longest)]
        if not small:
            break
        more = misfit(small, height)
        ok = more[-1] < .05
        print(f"[infra] paving: {int(ok.sum())} flags of {longest} m laid there", flush=True)
        cells += [k for k, fits in zip(small, ok) if fits]
        ctr, h0, gx, gy = (np.concatenate([a, b[ok]]) for a, b in zip((ctr, h0, gx, gy), more))
        rocking = [k for k, fits in zip(small, ok) if not fits]
    late = forks.part(fill_gaps(c, cells))
    late = late and unstack(cells + late, len(cells))[len(cells):]  # what the rejected stones leave open where nothing smaller fitted either
    if late:
        more = misfit(late, height)
        ok = more[-1] < .06
        cells += [k for k, fits in zip(late, ok) if fits]
        ctr, h0, gx, gy = (np.concatenate([a, b[ok]]) for a, b in zip((ctr, h0, gx, gy), more))
    zn = zone(ctr[:, 0], ctr[:, 1])
    shelter = Shelter(c)
    grates: list = []
    for i, k in enumerate(cells):  # pierced covers over the open drains, one every twenty-odd metres
        if k[2] == "gutter" and not k[6] and st.area(k[0]) > .16 and zn[i] == 3 and all(math.dist(ctr[i], q[:2]) > 22 for q in grates):
            grates.append([round(float(v), 3) for v in (*ctr[i], h0[i] - .028, math.degrees(math.atan2(k[4][1], k[4][0])) - 90)])
    frame.write_json(CACHE / "grates.json", grates)
    chunks: dict = {}
    for i, k in enumerate(cells):
        if zn[i] == 0:
            continue
        chunks.setdefault((int(ctr[i, 0] // CHUNK), int(ctr[i, 1] // CHUNK)), []).append(i)
    lanes = [np.array(t["points"], float) for t in c["streets"]]
    payload = []
    for key, ids in sorted(chunks.items()):
        payload.append((key, [cells[i] for i in ids], ctr[ids], h0[ids], gx[ids], gy[ids]))
    names, total = [], 0
    with ProcessPoolExecutor(min(6, len(payload))) as pool:
        for name, tris in pool.map(chunk, payload):
            names.append(name)
            total += tris
    stairs(c, g, shelter, lanes, names)
    frame.write_json(CACHE / "streets.json", names)
    sweep("Streets", names)
    print(f"[infra] paving total {total} tris in {len(payload)} chunks", flush=True)


def chunk(job):
    """Mesh one square of paving. Runs in a worker process."""
    (cx, cy), cells, ctr, h0, gx, gy = job
    c, g = city(), ground.load()
    shelter = Shelter(c)
    lanes = [np.array(t["points"], float) for t in c["streets"]]
    rng = np.random.default_rng((cx + 9) * 1009 + cy + 77)
    ids = range(len(cells))
    m = Mesh(f"SM_Paving_{cx + 1:02d}_{cy + 1:02d}")
    groups: dict = {}
    for i in ids:
        poly, style, kind, dz, axis, mat, cut = cells[i]
        quad = len(poly) == 4 and not cut and kind in ("slab", "kerb", "gutter", "track")
        hero = quad and kind == "slab" and _hero(ctr[i])
        groups.setdefault((style, kind, mat, quad, hero), []).append(i)
    for (style, kind, mat, quad, hero), sel in sorted(groups.items(), key=str):
        S = STYLES[style]
        lifted = []
        for i in sel:
            poly, _, _, dz, axis, _, _ = cells[i]
            d = poly - ctr[i]
            tilt = rng.normal(0, .0055, 2) if kind not in ("kerb", "gutter", "mend") else (0, 0)
            h = h0[i] + dz + gx[i] * d[:, 0] + gy[i] * d[:, 1] + tilt[0] * d[:, 0] + tilt[1] * d[:, 1]
            h = h + {"kerb": .022, "gutter": -.03, "apron": .022, "verge": .010, "cobble": -.004, "flag": .0}.get(kind, 0)
            e = np.stack([poly[:, 0] - 225.0, 275.0 - poly[:, 1], h], 1)[::-1]  # flipped plan axes: reverse for an upward face
            lifted.append(e)
        seed = (cx * 97 + cy * 13 + len(sel)) % 9973
        material = mat or S["mat"]
        col = S["color"]
        if quad:
            q = np.array(lifted)
            if kind == "gutter":
                ax2 = np.array([cells[i][4] for i in sel])
                ctrs = np.array([[ctr[i, 0] - 225, 275 - ctr[i, 1]] for i in sel])
                q, across = _align(q, ax2)
                st.slabs(m, q, .10, material, (3, 1), arris=(.02,), drop=(.012, 0), color=(.55, .10, .30, 0), vary=.08, seed=seed, rough=.004,
                         face=None, broken=.05)
                _groove(m, q, .035, .12)
            elif kind == "track":
                q, across = _align(q, np.array([cells[i][4] for i in sel]))
                st.slabs(m, q, .12, material, (5, 2), arris=(.012,), drop=(.011, 0), color=(col[0] + .12, .42, .02, 0), vary=.08, seed=seed, rough=.004)
                _groove(m, q, .017, .10)
            elif kind == "kerb":
                st.slabs(m, q, .20, material, (1, 2), arris=(.022,), drop=(.02, 0), color=(.32, .2, .16, 0), vary=.12, seed=seed, rough=.006, broken=.22)
            elif hero:
                st.slabs(m, q, .10, material, (3, 3), arris=(.006, .02), drop=(.010, .001), color=col, vary=S["vary"], seed=seed, rough=S["rough"], broken=S["broken"])
            else:
                st.slabs(m, q, .10, material, (1, 2), arris=(.014,), drop=(.011, 0), color=col, vary=S["vary"], seed=seed, rough=S["rough"], broken=S["broken"])
        else:
            small = kind == "cobble"
            nn = 8 if small else 10 if kind in ("apron", "verge") else 12
            outs = np.array([st.resample(p, nn) for p in lifted])
            outs = st.soften(outs, .45 if small else .13 if kind in ("flag", "apron", "verge", "mend") else .05)
            mt = {"cobble": "Stone_Rubble", "apron": "Stone_Rubble" if style in ("terrace", "headland") else "Stone_Paver", "verge": "Stone_Rubble", "flag": material}.get(kind, material)
            st.blocks(m, outs, normals=None, depth=.09 if small else .10, mat=mt, profile=((0, .012), (.016, .0)) if small else ((.0, .012), (.013, .0)),
                      dome=.012 if small or kind == "verge" else .003, rough=S["rough"] * (1 if small else 1.1), color=(col[0] + (.08 if kind == "apron" else 0), col[1], col[2] + (.1 if kind in ("apron", "cobble", "verge") else 0), 0),
                      vary=S["vary"] * 1.2, joint_moss=.45, seed=seed, inner=.55, core=kind not in ("cobble", "verge", "apron"))
    # grit bed under every paved cell, tucked below the verge along its rim so no joint or edge opens onto a void
    x0, y0 = cx * CHUNK, cy * CHUNK
    cs = .36
    nx = int(round(CHUNK / cs)) + 1
    gx_, gy_ = np.meshgrid(np.linspace(x0, x0 + CHUNK, nx), np.linspace(y0, y0 + CHUNK, nx))
    pad = CHUNK / (nx - 1)
    ex, ey = np.meshgrid(np.linspace(x0 - pad, x0 + CHUNK + pad, nx + 2), np.linspace(y0 - pad, y0 + CHUNK + pad, nx + 2))
    hp, zp = g.surface(ex, ey)
    okp = ((zp == 3) | (zp == 5)).astype(float)
    cnt, tot = (sum(np.roll(np.roll(f, i, 0), j, 1) for i in (-1, 0, 1) for j in (-1, 0, 1))[1:-1, 1:-1] for f in (okp, okp * hp))
    hz, ok = hp[1:-1, 1:-1], okp[1:-1, 1:-1] > 0
    inner = tot / np.maximum(cnt, 1)
    # Outside the paving the terrain mesh can lie a few centimetres under the ground it was cut from: dive well below it.
    lay_ = np.where(ok, hz, np.clip(np.minimum(hz, inner) - .09, inner - .40, None))
    q = (ok[:-1, :-1] | ok[1:, :-1] | ok[:-1, 1:] | ok[1:, 1:]) & (cnt[:-1, :-1] > 0) & (cnt[1:, :-1] > 0) & (cnt[:-1, 1:] > 0) & (cnt[1:, 1:] > 0)
    four = np.stack([lay_[:-1, :-1], lay_[1:, :-1], lay_[:-1, 1:], lay_[1:, 1:]])
    q &= np.ptp(four, 0) < .42
    from tools.shuangjin.infra.works import WELL
    held = (np.hypot(gx_ - WELL[0], gy_ - WELL[1]) > .80) & (zp[1:-1, 1:-1] != 0) & (hz > inner - .55)  # stop at a quay or a wall: its coping covers the rim
    held &= ok | (lay_ < hz - .05)                              # and never comes out of a falling bank
    q &= held[:-1, :-1] & held[1:, :-1] & held[:-1, 1:] & held[1:, 1:]
    # A cell that lies mostly on soil is not needed: within 15 cm of its edge the ground under the paving is only 4 cm down.
    q &= np.isin(g.surface((gx_ + pad / 2)[:-1, :-1], (gy_ + pad / 2)[:-1, :-1])[1], (3, 4, 5))
    if q.any():
        p2 = np.stack([gx_, gy_], -1).reshape(-1, 2)
        # Swept in to the shoulder of the stones: 13 mm down, a little more in a basin. Deeper, and their upright sides
        # show in every joint and flash when they are wet. Drains and the joints that lead to them stay open.
        z2 = lay_.ravel() - .013 - .005 * basin(p2) + .002 * st.noise(p2, 2.0, 5)
        drains = [cells[i][0] for i in ids if cells[i][2] == "gutter"]
        if drains:  # dip only under stones that really are drains
            from scipy.spatial import cKDTree
            pts = np.vstack([np.linspace((d[0] + d[1]) / 2, (d[-1] + d[-2]) / 2, 6) if len(d) == 4 else d for d in drains] + [np.linspace((d[1] + d[2]) / 2, (d[0] + d[3]) / 2, 6) for d in drains if len(d) == 4])
            z2 -= .07 * (cKDTree(pts).query(p2, distance_upper_bound=.30)[0] < .27)
        z2 = seat_grit(z2.reshape(nx, nx), m, x0, y0, pad).ravel()
        idx = np.arange(nx * nx).reshape(nx, nx)
        f = np.stack([idx[1:, :-1][q], idx[1:, 1:][q], idx[:-1, 1:][q], idx[:-1, :-1][q]], 1)
        used, inv = np.unique(f, return_inverse=True)
        v = np.stack([p2[used, 0] - 225, 275 - p2[used, 1], z2[used]], 1)
        damp = st.smooth(-.1, .5, st.fbm(p2[used], .35, 9))
        col = np.stack([.55 + .2 * damp, 0 * damp, .30 + .5 * damp, 0 * damp], 1)
        m.add(v, inv.reshape(-1, 4), "Gravel", color=col, uvs=[p2[k] for k in f])
    turn.relay(m)
    _finish(m, shelter, lanes)
    yard_wear(m, c)
    bed_exposed_paving(m, c, cx, cy)
    back_landings(m, c, cx, cy)
    bed_rim(m, c, cx, cy, [k[0] for k in cells], shelter, lanes)
    seat_sides(m)
    bury_grit(m, c)
    save(m.name, "Streets", m, collision="complex")
    return m.name, m.triangles


# Surveyed repairs. The long approaches to ST-23c, ST-04d and ST-33b have the same deep cut as the flights,
# but the grit sheet stops at the stair zone. Two short outer kerbs also overhang a drop at the verge.
def bed_exposed_paving(m, c, cx, cy):
    """Deepen the open side faces to bear on the cut. Leave every walking face, colour and UV alone."""
    def landing(lane, first=False):
        t = next(r for r in c["streets"] if r["id"] == lane)
        return Strip(t["points"][:2] if first else t["points"][-2:], t["width"] + .5)

    if (cx, cy) == (6, 4):
        areas = {"Stone_Paver": [landing("ST-23c"), landing("ST-04d")],
                 "Stone_Step": [Rect(340.13, 232.22, .55, .50)]}
    elif (cx, cy) == (7, 2):
        areas = {"Stone_Pale": [landing("ST-33b", first=True), Rect(368.60, 145.94, 1.3, .30)],
                 "Stone_Step": [Rect(368.55, 142.15, .55, .5)]}
    elif (cx, cy) == (4, 2):
        areas = {"Stone_Step": [Rect(245.33, 136.26, .4, .8)]}  # ST-13
    elif (cx, cy) == (8, 0):
        areas = {"Stone_Pale": [Rect(407.57, 26.79, .4, .4)]}    # ST-03c
    else:
        return
    v = m.v[0]
    p = plan_of(v)
    # The stone builders leave just the lower edge unpaired. Follow it around each whole stone, including
    # clipped flags at the verge. Keep enough margin to trace stones centred on the boundary of a repair.
    rings = []
    for material, regions in areas.items():
        near = np.zeros(len(p), bool)
        for region in regions:
            e, s, x, y = region.box
            near |= (p[:, 0] > e - 2) & (p[:, 0] < x + 2) & (p[:, 1] > s - 2) & (p[:, 1] < y + 2)
        edges = set()
        for f, mat in zip(m.faces, m.fmat):
            if near[f[0]] and m.slots[mat] == material:
                edges.update(zip(f, f[1:] + f[:1]))
        rim = {a: b for a, b in edges if (b, a) not in edges}
        while rim:
            start = i = next(iter(rim))
            ids = []
            while i in rim:
                ids.append(i)
                i = rim.pop(i)
            if i != start or len(ids) < 8 or not near[ids].all():
                continue
            if any(r.sdf(p[ids].mean(0)) < 0 for r in regions):
                rings.append(ids)
    if not rings:
        return
    ids = np.concatenate(rings)
    samples = ground.subgrade(*p[ids].T)
    for ring, cut in zip(rings, np.split(samples, np.cumsum(list(map(len, rings)))[:-1])):
        if np.max(v[ring, 2] - cut) > .01:
            bed = cut.min() - .06
            # At the ST-23c cheek the triangulated ground drops abruptly to the lower landing.
            # Carry the two overhanging stones down to that level instead of the upper survey plane.
            e, s = p[ring].mean(0)
            if 332.95 < e < 333.8 and 235.95 < s < 236.3:
                lower = next(t for t in c["streets"] if t["id"] == "ST-23c")["points"][-3][2]
                bed = min(bed, lower)
            v[ring, 2] = np.minimum(v[ring, 2], bed)


# Bounds of missing bedding measured at the finished landing joints, in survey metres.
LANDING_BEDS = (
    (177.45, 431.32, 181.48, 432.28), (181.81, 430.45, 182.70, 431.33),  # ST-05b / ST-40a
    (177.43, 449.73, 180.56, 450.57), (206.03, 414.68, 207.3, 415.32),
    (396.97, 200.26, 398.27, 202.07), (428.49, 173.15, 429.02, 173.67),  # ST-34b / ST-36a
    (420.36, 207.97, 420.91, 208.81),
    (348.41, 198.64, 349.19, 199.76), (313.77, 164.45, 314.26, 164.95),  # ST-21b / ST-21d
    (323.17, 157.84, 324.83, 158.63), (329.59, 154.28, 330.27, 154.90),
    (322.55, 158.50, 323.24, 158.95), (322.82, 158.99, 323.43, 159.41),  # ST-21d stair head
    (260.24, 66.14, 261.02, 67.29),                                      # ST-20a
    (399.27, 134.47, 401.19, 136.76), (402.93, 132.15, 403.48, 132.65),  # ST-04b / ST-33b
    (368.10, 166.10, 369.43, 167.52), (367.05, 159.41, 367.55, 160.02),  # ST-04b / ST-53
    (362.40, 58.83, 363.14, 59.75), (319.32, 62.02, 319.85, 62.85),       # ST-31 / ST-32
    (310.59, 107.06, 311.01, 107.72),
    (321.71, 202.46, 322.31, 203.0), (324.04, 240.58, 324.47, 241.03),    # ST-24a / ST-23c
    (340.13, 232.74, 341.25, 233.36), (335.42, 234.56, 339.45, 237.54),  # ST-22a junction
    (351.20, 228.90, 352.80, 230.18), (350.96, 228.36, 351.60, 228.80),  # D4-24 west turn beside ST-04d
    (244.55, 420.82, 245.35, 421.25),                                    # ST-38 / ST-49 on the shore link
)


HOUSED = .20  # how far the bedding runs in under the first and the last tread of a flight


def stair_beds(c, e, s):
    """(inside, foot) at plan points: inside a flight or a rest built with it, and the level of the foot where one is near.

    The survey marks a stair street as treads from end to end, and the main sheet stops there. The terrain is cut for
    the flights and their cheeks, which fill the cut. The paved lengths between them need the bed of any other street."""
    p = np.stack([e, s], -1)
    inside, foot = np.zeros(len(p), bool), np.full(len(p), np.inf)
    for f in c["stairs"]:
        a, b = sorted(np.array([f["from"], f["to"]], float), key=lambda q: q[2])
        run = math.dist(a[:2], b[:2])
        d = (b - a)[:2] / run
        x, y = (p - a[:2]) @ d, abs((p - a[:2]) @ [-d[1], d[0]])
        near = y < f["width"] / 2 + ground.CHEEK
        inside |= near & (x > HOUSED) & (x < run - HOUSED)
        foot = np.where(near & (x > -.02) & (x < .8), np.minimum(foot, a[2]), foot)
    for a, b, width in water_landings(c):
        d = (b - a)[:2] / math.dist(a[:2], b[:2])
        x, y = (p - a[:2]) @ d, abs((p - a[:2]) @ [-d[1], d[0]])
        inside |= (y < width / 2 + ground.CHEEK) & (x > -.05) & (x < math.dist(a[:2], b[:2]) + .05)
    return inside, foot


def approach_cells(c, cx, cy):
    """Grid cells of one tile on the paved lengths of a stair street, with any open cut beside or beyond its flights."""
    n = round(CHUNK / .36)
    x, y = (k.ravel() for k in np.meshgrid(np.arange(n), np.arange(n), indexing="ij"))
    e, s = cx * CHUNK + (x + .5) * CHUNK / n, cy * CHUNK + (y + .5) * CHUNK / n
    g = ground.load()
    level, zone = g.surface(e, s)
    tread = (zone == 4) | (zone > 0) & (zone < 6) & (level - g.surface(e, s, sub=True)[0] > .2)
    x, y, e, s = x[tread], y[tread], e[tread], s[tread]
    if not len(x):
        return []
    free = ~stair_beds(c, e, s)[0]
    return list(zip(x[free].tolist(), y[free].tolist()))


def back_landings(m, c, cx, cy):
    """Continue the grit bed across landing gaps, matching the existing sheet at its edges."""
    origin = np.array([cx, cy]) * CHUNK
    patches = [(e, s, x, y) for e, s, x, y in LANDING_BEDS
               if e < origin[0] + CHUNK and s < origin[1] + CHUNK and x > origin[0] and y > origin[1]]
    approaches = approach_cells(c, cx, cy)
    if "Gravel" not in m.slots:
        return
    pitch = CHUNK / round(CHUNK / .36)
    grit = m.slots.index("Gravel")
    points = plan_of(m.v[0])
    grid = np.rint((points - origin) / pitch).astype(int)
    existing, cells = {}, set()
    for f, slot in zip(m.faces, m.fmat):
        if slot == grit:
            existing.update((tuple(grid[k]), k) for k in f)
            cells.add(tuple(grid[list(f)].min(0)))
    # The ST-34b west verge already has three grit corners, but they follow the lower road. Grade them
    # up from the southern lane into the landing without touching the kerb or its walking surface.
    if (cx, cy) == (8, 3):
        for e, s, h in ((428.777, 173.381, 28.72), (428.777, 173.741, 28.555), (428.417, 173.741, 28.76)):
            key = tuple(np.rint(([e, s] - origin) / pitch).astype(int))
            m.v[0][existing[key], 2] = h
    new = []
    for e0, s0, e1, s1 in patches:
        x0, y0 = np.maximum(0, np.floor(([e0, s0] - origin) / pitch).astype(int))
        x1, y1 = np.minimum(round(CHUNK / pitch), np.ceil(([e1, s1] - origin) / pitch).astype(int))
        for x in range(x0, x1):
            for y in range(y0, y1):
                if (x, y) not in cells:
                    new.append([(x, y + 1), (x + 1, y + 1), (x + 1, y), (x, y)])
                    cells.add((x, y))
    steep = []
    if approaches:
        corner = np.array(approaches)[:, None] + [(0, 1), (1, 1), (1, 0), (0, 0)]
        e, s = np.moveaxis(origin + pitch * corner, -1, 0)
        level, zone = (k.reshape(e.shape) for k in ground.load().surface(e, s))
        # Leave a quay or a wall to its own masonry, as the main sheet does.
        steep = corner[(np.ptp(level, axis=1) >= .42) & (zone > 0).any(axis=1)][:, 3].tolist()
        for q in corner[(np.ptp(level, axis=1) < .42) & (zone > 0).all(axis=1)]:
            if tuple(q[3].tolist()) not in cells:
                new.append([tuple(k) for k in q.tolist()])
                cells.add(new[-1][3])
    # A cell across a step between two pavings hangs from its lower side and sinks into the ground on the upper one.
    sheet = [k for k in cells if all((k[0] + i, k[1] + j) in existing for i in (0, 1) for j in (0, 1))]
    if sheet:
        q = np.array(sheet)[:, None] + [(0, 1), (1, 1), (1, 0), (0, 0)]
        steep += np.array(sheet)[sunk_cells(origin + pitch * q, np.array([m.v[0][existing[tuple(k)], 2] for k in q.reshape(-1, 2).tolist()]).reshape(-1, 4))].tolist()
    if not new:
        fine_bed(m, c, origin, pitch, steep)
        return
    indices, inv = np.unique(np.reshape(new, (-1, 2)), axis=0, return_inverse=True)
    xy = origin + pitch * indices
    h, zone = ground.load().surface(*xy.T)
    h = h - np.where(zone < 3, .06, .055)  # tucked under the soil at a verge, below the flags elsewhere
    # The lower walk at ST-53 runs beside a court two metres higher. Keep the grit on the walk's plane.
    e, s = xy.T
    h = np.where((abs(e - 367.2) < .8) & (abs(s - 159.7) < .8), np.minimum(h, 21.79), h)
    # The three-way junction falls twice, first towards the lane then towards the water.
    h[(abs(e - 337.4) < .4) & (abs(s - 234.53) < .08)] -= .035
    h[(abs(e - 335.96) < .42) & (abs(s - 234.89) < .08)] = 14.42
    # Match the first riser at the foot of ST-05b. The sheet ends underneath its nose.
    toe = (e > 177.) & (e < 181.) & (s > 431.9) & (s < 432.65)
    h[toe] = 12.037 + .115 * (s[toe] - 432.27)
    h = np.minimum(h, stair_beds(c, e, s)[1] - .055)  # level with the landing where it runs in under a first tread
    v = np.column_stack([xy[:, 0] - 225., 275. - xy[:, 1], h])
    colors = np.tile([.52, .06, .24, 0.], (len(xy), 1))
    for i, key in enumerate(indices):
        old = existing.get(tuple(key))
        if old is not None and abs(m.v[0][old, 2] - h[i]) < .12:
            v[i], colors[i] = m.v[0][old], m.c[0][old]
    faces = inv.reshape(-1, 4)
    triangles = np.vstack([faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]])
    fit_bedding(m, v, triangles, pitch)
    m.add(v, triangles, "Gravel", color=colors, uvs=xy[triangles])
    fine_bed(m, c, origin, pitch, steep + [new[i][3] for i in np.flatnonzero(sunk_cells(xy[faces], v[faces][..., 2]))])
    # At the shoulder of a lower road the existing grit is below this level. Return the exposed edges
    # down into the cut so a lateral view cannot see through the underside.
    edges = {(a, b) for f in faces for a, b in zip(f, np.roll(f, -1))}
    rim = [(a, b) for a, b in sorted(edges) if (b, a) not in edges]
    bottom = v.copy()
    bottom[:, 2] = np.minimum(ground.subgrade(*xy.T) - .05, v[:, 2] - .1)
    side = np.array([[bottom[a], bottom[b], v[b], v[a]] for a, b in rim])
    m.add(side.reshape(-1, 3), np.arange(4 * len(side)).reshape(-1, 4), "Gravel", color=(.58, .04, .29, 0))


def sunk_cells(xy, z):
    """Which bed cells lie under open street ground on an eighth of their area or more.

    Corners in plan order: low left, low right, high right, high left. Soil and pads come up to the surface by design."""
    t = np.arange(.125, 1, .25)
    a, b = (k.ravel() for k in np.meshgrid(t, t, indexing="ij"))
    w = np.stack([(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b])
    e, s = np.moveaxis(np.einsum("nkd,kj->njd", xy, w).reshape(-1, 2), -1, 0)
    base = ground.subgrade(e, s)
    return ((z @ w).ravel() < np.where(ground.height(e, s) - base > .1, base, -np.inf) + .005).reshape(len(xy), -1).sum(1) >= 2


def fine_bed(m, c, origin, pitch, cells, n=4):
    """Bed the given cells again on a grid n times finer, so each side of a step carries its own level."""
    if not len(cells):
        return
    sub = np.stack(np.meshgrid(np.arange(n), np.arange(n), indexing="ij"), -1).reshape(-1, 2)
    base = (np.unique(np.array(cells), axis=0)[:, None] * n + sub).reshape(-1, 2)
    corner = base[:, None] + [(0, 1), (1, 1), (1, 0), (0, 0)]
    e, s = np.moveaxis(origin + pitch / n * corner, -1, 0)
    level, zone = (k.reshape(e.shape) for k in ground.load().surface(e, s))
    level = np.minimum(level, stair_beds(c, e.ravel(), s.ravel())[1].reshape(e.shape)) - .055
    mid = e.mean(1), s.mean(1)
    ok = (np.ptp(level, axis=1) < .42) & (zone > 1).all(axis=1) & (zone < 6).all(axis=1)
    ok &= ~stair_beds(c, *mid)[0] & (level.mean(1) > ground.subgrade(*mid))
    if not ok.any():
        return
    index, inv = np.unique(corner[ok].reshape(-1, 2), axis=0, return_inverse=True)
    quad, xy = inv.reshape(-1, 4), origin + pitch / n * index
    v = np.column_stack([xy[:, 0] - 225., 275. - xy[:, 1], np.zeros(len(xy))])
    v[inv, 2] = level[ok].ravel()
    fit_bedding(m, v, np.vstack([quad[:, [0, 1, 2]], quad[:, [0, 2, 3]]]), pitch / n)
    m.add(v, quad, "Gravel", color=(.52, .06, .24, 0.), uvs=[xy[q] for q in quad])
    edges = {(a, b) for f in quad.tolist() for a, b in zip(f, f[1:] + f[:1])}
    top = v[[k for k in sorted(edges) if k[::-1] not in edges]]
    side = np.concatenate([top, top[:, ::-1] - (0, 0, .16)], axis=1)[:, ::-1]
    m.add(side.reshape(-1, 3), np.arange(4 * len(side)).reshape(-1, 4), "Gravel", color=(.58, .04, .29, 0))


def seat_sides(m, deepest=.55):
    """Carry the sides of a stone down to the ground wherever they end above it. Faces that are walked on do not change."""
    v = m.v[0] if len(m.v) == 1 else np.vstack(m.v)
    stone = [f for f, k in zip(m.faces, m.fmat) if m.slots[k].startswith("Stone_")]
    if not stone:
        return
    size = np.fromiter(map(len, stone), int)
    a = np.fromiter((i for f in stone for i in f), np.int64)
    ends = np.cumsum(size)
    b = np.roll(a, -1)
    b[ends - 1] = a[ends - size]
    n = len(v)
    rim = ~np.isin(a * n + b, b * n + a)  # only the lower edge of a stone is open
    a, b = a[rim], b[rim]
    d = v[b, :2] - v[a, :2]
    out = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    low = np.full(n, np.inf)
    for way in (out, -out):  # the side the stone is not on is the lower one
        for i in (a, b):
            q = v[i, :2] + way * .05
            np.minimum.at(low, i, ground.subgrade(q[:, 0] + 225, 275 - q[:, 1]))
    i = np.unique(np.concatenate([a, b]))
    gap = v[i, 2] - low[i]
    i = i[(gap > .01) & (gap < deepest)]
    v[i, 2] = low[i] - .03
    m.v = [v]


def seat_grit(z, m, x0, y0, pitch, under=.004):
    """Lower the nodes of the grit sheet wherever a stone lies lower than the ground it was planned on.

    z is the sheet on the tile's own grid, rows running south. Sheet and stones are compared at points on every upward face."""
    v = np.vstack(m.v)
    tops = []
    for f, slot in zip(m.faces, m.fmat):
        if m.slots[slot].startswith("Stone_"):
            tops += [(f[0], f[k - 1], f[k]) for k in range(2, len(f))]
    if not tops:
        return z
    a, b, c = v[np.array(tops)].transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    up = n[:, 2] > .8 * np.linalg.norm(n, axis=1)
    a, b, c = a[up], (b - a)[up], (c - a)[up]
    q = np.concatenate([a + b * i / 4 + c * j / 4 for i in range(5) for j in range(5 - i)])
    x, y = (q[:, 0] + 225 - x0) / pitch, (275 - q[:, 1] - y0) / pitch
    ok = (x >= 0) & (y >= 0) & (x < z.shape[1] - 1) & (y < z.shape[0] - 1)
    x, y, h = x[ok], y[ok], q[ok, 2]
    i, j = x.astype(int), y.astype(int)
    u, w = x - i, y - j
    z = z.copy()
    for _ in range(3):
        bed = (z[j, i] * (1 - u) + z[j, i + 1] * u) * (1 - w) + (z[j + 1, i] * (1 - u) + z[j + 1, i + 1] * u) * w
        over = bed - h + under
        k = over > 1e-4
        if not k.any():
            break
        drop = np.zeros(z.shape)
        for dj, di, share in ((0, 0, (1 - u) * (1 - w)), (0, 1, u * (1 - w)), (1, 0, (1 - u) * w), (1, 1, u * w)):
            np.maximum.at(drop, (j[k] + dj, i[k] + di), over[k] * np.minimum(1, 2 * share[k]))
        z -= drop
    return z


def fit_bedding(m, v, triangles, pitch):
    """Fit the added grit below the dressed surfaces, including the low side of a grade break."""
    from scipy.spatial import cKDTree
    stones = np.vstack(m.v)
    near = cKDTree(v[:, :2]).query(stones[:, :2], distance_upper_bound=1.5)[0] < 1.5
    faces = [(f[0], f[k - 1], f[k]) for f, slot in zip(m.faces, m.fmat)
             if near[f[0]] and m.slots[slot].startswith("Stone_") for k in range(2, len(f))]
    if not faces:
        return
    a, b, c = stones[np.array(faces)].transpose(1, 0, 2)
    normals = np.cross(b - a, c - a)
    up = normals[:, 2] > .75 * np.linalg.norm(normals, axis=1)
    samples = np.vstack([a[up] + (b - a)[up] * (i / 5) + (c - a)[up] * (j / 5)
                         for i in range(6) for j in range(6 - i)])
    tree = cKDTree(samples[:, :2])
    drop = np.zeros(len(v))
    for face in triangles:
        a, b, c = v[face]
        q = samples[tree.query_ball_point((a[:2] + c[:2]) / 2, pitch)]
        u = (q[:, :2] - a[:2]) @ np.linalg.inv(np.array([b[:2] - a[:2], c[:2] - a[:2]]))
        inside = (u.min(axis=1) >= -1e-7) & (u.sum(axis=1) <= 1 + 1e-7)
        surface = a[2] + u[inside] @ np.array([b[2] - a[2], c[2] - a[2]])
        drop[face] = np.maximum(drop[face], np.max(surface - q[inside, 2] + .003, initial=0.))
    v[:, 2] -= drop


def _hero(p):
    e, s = p
    return (270 < e < 304 and 200 < s < 276) or (175 < e < 215 and 360 < s < 395) or (225 < e < 275 and 270 < s < 345) or \
        (150 < e < 180 and 315 < s < 330) or (143 < e < 174 and 81 < s < 101)


def _align(q, axis):
    """Reorder quads so u runs across the band and v along it."""
    out, d = q.copy(), np.stack([axis[:, 0], -axis[:, 1]], 1)
    for k in range(len(q)):
        e = q[k, 1, :2] - q[k, 0, :2]
        if abs(e @ d[k]) > np.linalg.norm(e) * .7:
            out[k] = np.roll(q[k], -1, 0)
    return out, d


def _groove(m, q, depth, half):
    """Sink the middle of the stones just laid along their long axis."""
    v = m.v[-1]
    k = len(q)
    n = len(v) // k
    vv = v.reshape(k, n, 3)
    a = (q[:, 0] + q[:, 1]) / 2
    d = (q[:, 3] + q[:, 2]) / 2 - a
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    side = np.stack([-d[:, 1], d[:, 0]], 1)
    off = np.einsum("kvi,ki->kv", vv[..., :2] - a[:, None, :2], side)
    s = np.exp(-(off / half) ** 2)
    vv[..., 2] -= depth * s
    c = m.c[-1].reshape(k, n, 4)
    c[..., 1] += .35 * s * (depth < .03)
    c[..., 0] += .2 * s


def _finish(m, shelter, lanes, *, depressions=True):
    def fn(p, c):
        q = plan_of(p)
        c = c.copy()
        n = st.fbm(q, .5, 61)
        f = st.fbm(q, 2.2, 62)
        walk = np.zeros(len(q))
        lo, hi = q.min(0) - 3, q.max(0) + 3
        for ln in lanes:
            if ln[:, 0].max() < lo[0] or ln[:, 0].min() > hi[0] or ln[:, 1].max() < lo[1] or ln[:, 1].min() > hi[1]:
                continue
            d = np.full(len(q), 9.0)
            for a, b in zip(ln[:, :2], ln[1:, :2]):
                e = b - a
                t = np.clip(((q - a) @ e) / max(e @ e, 1e-9), 0, 1)
                d = np.minimum(d, np.linalg.norm(q - a - t[:, None] * e, axis=1))
            walk = np.maximum(walk, np.exp(-((d + .25 * n) / .95) ** 2))
        c[:, 1] += .34 * walk * (.7 + .5 * f)
        c[:, 2] = c[:, 2] * (1 - .8 * walk) + .28 * st.smooth(.05, .6, n + .3 * f) * (1 - walk)
        c[:, 0] += .16 * st.smooth(.0, .6, -n) + .05 * f
        c[:, 0] = np.maximum(c[:, 0], .14)
        a = shelter(q)
        b = basin(q) * (1 - a)
        c[:, 0] = c[:, 0] * (1 - b)
        c[:, 2] *= 1 - .6 * b
        c[:, 3] = a
        return c
    st.tint(m, 0, fn)

    def dips(v):
        q = plan_of(v)
        v = v.copy()
        v[:, 2] -= .013 * basin(q) * (1 - shelter(q))
        return v
    # Depressions cut into paving would change finished riser heights on the stairs.
    if depressions:
        m.v = [dips(np.vstack(m.v))]
    m.c = [np.vstack(m.c)]


def yard_use(c, p):
    """(trodden, silt) shares 0..1 on the practice floor at plan points. Colour only: the floor stays clear and level."""
    k = next(q for q in c["courts"] if q["id"] == "Practice")
    e, s = p[:, 0], p[:, 1]
    x0, y0, x1, y1 = k["e"], k["s"], k["e"] + k["w"], k["s"] + k["d"]
    inside = (e > x0) & (e < x1) & (s > y0) & (s < y1)
    n = st.fbm(p, .45, 171)
    f = st.fbm(p, 1.6, 172)
    way = lambda d, half: np.exp(-((d + .35 * n) / half) ** 2)  # noqa: E731
    # In from the gallery and across to the hall steps, and the public way north to tea.
    hall = way(s - 259., .95)
    tea = way(e - (292.5 + .06 * (s - y0)), .8) * (s < 259.5)
    # Pairs turn about the middle of the floor. A row stands a staff's length off the scuffed south wall.
    ring = np.hypot(e - 291., s - 259.) + .5 * n
    pairs = .9 * np.exp(-((ring - 2.4) / 1.1) ** 2)
    row = .75 * way(s - (y1 - 2.3), .7) * st.smooth(289.5, 291., e) * (1 - st.smooth(297.5, 299., e))
    trodden = np.clip(np.maximum.reduce([hall, .7 * tea, pairs, row]) * (.8 + .5 * f), 0, 1) * inside
    # Silt is left where no foot or broom reaches: at the foot of the walls and in their corners.
    wall = np.full(len(p), 9.)
    for w in c["walls"]:
        if w["id"].startswith("Court ") and "parent" not in w:
            a, b = np.array(w["line"], float)[[0, -1], :2]
            t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            wall = np.minimum(wall, np.linalg.norm(p - a - t[:, None] * (b - a), axis=1) - w["thickness"] / 2)
    silt = np.clip(np.exp(-(np.maximum(wall, 0) / .75) ** 1.4) * (.75 + .7 * n + .4 * f), 0, 1) * inside * (1 - .8 * trodden)
    return trodden, silt


def yard_wear(m, c):
    if m.name not in ("SM_Paving_06_05", "SM_Paving_06_06"):
        return

    def fn(p, col):
        trodden, silt = yard_use(c, plan_of(p))
        col = col.copy()
        col[:, 0] += .42 * silt - .10 * trodden * (col[:, 0] > .2)
        col[:, 1] += .38 * trodden - .15 * silt
        col[:, 2] = col[:, 2] * (1 - .85 * trodden) + .16 * silt
        return col
    st.tint(m, 0, fn)


# -- public stairs ----------------------------------------------------------------------------------------------------
def stair_groups(c):
    """Two signed lanes may share the same flight. Never drop a nearby but distinct flight."""
    unique = {}
    for f in sorted(c["stairs"], key=lambda row: -row["width"]):
        key = tuple(sorted((tuple(f["from"]), tuple(f["to"]))))
        owner = unique.setdefault(key, f)
        if owner["risers"] != f["risers"]:
            raise ValueError(f"Shared stair disagrees: {owner['id']} and {f['id']}")
    by = {}
    owners = {f["id"] for f in unique.values()}
    for f in c["stairs"]:
        if f["id"] in owners:
            by.setdefault(f["street"], []).append(f)
    return by


def water_landings(c, street=None):
    """Build the level rests as part of the two waterfront stairs, even over a cut or open water."""
    for sid in ("ST-47", "ST-55b"):
        if street is not None and street != sid:
            continue
        flights = [f for f in c["stairs"] if f["street"] == sid]
        for lower, upper in zip(flights, flights[1:]):
            a, b = np.array(lower["to"]), np.array(upper["from"])
            if abs(a[2] - b[2]) > .001 or math.dist(a[:2], b[:2]) < 1.499:
                raise ValueError(f"{sid}: missing level rest between {lower['id']} and {upper['id']}")
            yield a, b, lower["width"]


# With less than a centimetre of headroom, both the bevels at the stone joints and the
# simplified Nanite fallback can exceed the rise limit underfoot. Give the affected
# streets one level contact per tread, along with their real cheeks, rails and rests.
TREAD_HULLS = frozenset({"ST-05b", "ST-20a", "ST-21b", "ST-21d", "ST-23c", "ST-24a", "ST-31", "ST-32", "ST-39", "ST-47"})


def tread_hull(m, ax, x, going, width, bottom, h):
    # Same 5 mm front joint and 50 mm rear lap as the stones in step_run.
    m.hull_box(ax(x + going / 2 + .025, 0, (bottom + h) / 2), (going + .040, width, h - bottom), ax.r)


def threshold(m, ax, width, foot, bottom, mat):
    """Dress the last 24 cm of sunken paving before the first riser, between the cheek ends."""
    top = foot + .005
    pieces = max(2, round(width / 1.1))
    span = width / pieces
    for i in range(pieces):
        y = (i + .5) * span - width / 2
        m.box(ax(-.1175, y, (top + bottom) / 2), (.245, span - .004, top - bottom), mat,
              ax.r, .005, (.19, .14, .08, 0))
    m.hull_box(ax(-.1175, 0, (top + bottom) / 2), (.245, width, top - bottom), ax.r)


def stairs(c, g, shelter, lanes, names):
    centres = np.array([[l["e"], l["s"]] for l in c["lots"]])
    dist = [l["district"][:2] for l in c["lots"]]
    for street, flights in stair_groups(c).items():
        m = Mesh(f"SM_Stair_{street.replace('-', '')}")
        hulls = street in TREAD_HULLS
        thresholds = []
        rng = np.random.default_rng(int.from_bytes(street.encode(), "little") % (2 ** 31))
        for f in flights:
            a, b = np.array(f["from"], float), np.array(f["to"], float)
            if a[2] > b[2]:
                a, b = b, a  # climb along +x
            ax = Axis(a[0], a[1], b[0] - a[0], b[1] - a[1])
            run = float(np.linalg.norm(b[:2] - a[:2]))
            n = f["risers"]
            rise = bridges.checked_rise(a[2], b[2], n, f["id"])
            go = run / n
            if abs(go - f["going"]) > .001 or abs(rise - f["rise"]) > .001:
                raise ValueError(f"{f['id']}: inconsistent rise or going")
            w = f["width"] / 2
            d = dist[int(np.argmin(np.linalg.norm(centres - (a[:2] + b[:2]) / 2, axis=1)))]
            mat = {"D5": "Stone_Pale"}.get(d, "Stone_Step")
            # The cut drops farther at the cheeks and the landings. Seat the whole flight on its lowest bed.
            bed = ax(np.linspace(0, run, 2 * n + 1)[:, None], np.linspace(-w, w, 9), 0)
            cut = g.surface(bed[..., 0] + 225, 275 - bed[..., 1], sub=True)[0]
            bottom = float(cut.min()) - .15
            if street == "ST-47" and a[2] < 1.:
                bottom = min(bottom, -4.)  # tie into the teahouse landing plinth
            # At ST-05b-F3 and ST-31-F3 the approach flags lose a further 15-16 mm at their joints.
            # ST-47 already has level rest stones in the mesh and a separate plinth at the water.
            if hulls and street != "ST-47" and (rise >= .1749 or f["id"] in ("ST-05b-F3", "ST-31-F3")):
                thresholds.append((ax, 2 * w, a[2], bottom, mat))
            for i in range(n):
                h = a[2] + rise * (i + 1)
                x = go * i
                bridges.step_run(m, ax, x, x + go, h, -w, w, rng, rise=rise, mat=mat, widths=(.8, 1.7))
                top = h - .065
                m.box(ax(x + go / 2, 0, (bottom + top) / 2), (go, 2 * w, top - bottom),
                      "Stone_Ashlar" if bottom < 0 else "Gravel", ax.r, color=(.7, 0, .5, 0))
                if hulls:
                    tread_hull(m, ax, x, go, 2 * w, bottom, h)
            for side in (1, -1):
                crossing = f["id"] == "ST-05d-F2" and side == 1
                cheek(m, ax, -.25, run + .15, a[2], b[2], run, side, w, rng, mat, g, d, crossing, hulls)
        for a, b, width in water_landings(c, street):
            ax = Axis(*a[:2], *(b[:2] - a[:2]))
            run = math.dist(a[:2], b[:2])
            bridges.step_run(m, ax, 0., run, a[2], -width / 2, width / 2, rng, bridges.MAX_RISE)
            m.box(ax(run / 2, 0, a[2] - .43), (run, width, .72), "Gravel", ax.r, color=(.7, 0, .5, 0))
            if hulls:
                m.hull_box(ax(run / 2, 0, a[2] - .395), (run, width, .79), ax.r)
        for args in thresholds:
            threshold(m, *args)
        _finish(m, shelter, lanes, depressions=False)
        save(m.name, "Streets", m, collision="hulls" if hulls else "complex")
        names.append(m.name)


def backfill(m, ax, x0, x1, side, w, g):
    """Soil against the outer face of a cheek. The cut for a flight is some 7 cm wider than its walls."""
    t = np.linspace(x0, x1, 13)
    near, far = side * (w + .30), side * (w + ground.CHEEK + .04)
    p = ax(t, far, 0.)
    level, zone = (k.astype(float) for k in g.surface(p[:, 0] + 225, 275 - p[:, 1]))
    top = level - .012
    v = np.concatenate([ax(t, near, top), ax(t, far, top), ax(t, far, top - .30)])
    n = len(t)
    for i in range(n - 1):
        if zone[i] < 1 or zone[i + 1] < 1 or max(zone[i], zone[i + 1]) > 5 or abs(level[i + 1] - level[i]) > .5:
            continue  # water, a house or a wall takes over here
        quads = [(i, i + 1, n + i + 1, n + i), (n + i, n + i + 1, 2 * n + i + 1, 2 * n + i)]
        m.add(v, quads if side > 0 else [q[::-1] for q in quads], "Gravel", color=(.5, .05, .3, 0))


def floor_above(ax, x, nose, side, w, g, fall=.9):
    """Stretch of a cheek, along the flight, where people walk level with its top and the treads lie dangerously far below.

    The cheek holds that floor, but its coping is flush with it. Without a rail the court or road simply ends in the air.
    The rail stops where the fall is gone, so the head of the stair and the road past it stay open."""
    x, nose = np.asarray(x, float), np.asarray(nose, float)
    fine = np.linspace(x[0], x[-1], 60)
    level = np.interp(fine, x, nose)
    drop = np.zeros(60)
    for off in (.40, .62):
        p = ax(fine, np.full(60, side * (w + off)), np.zeros(60))
        h, zone = g.surface(p[:, 0] + 225, 275 - p[:, 1])
        drop = np.maximum(drop, np.where(np.isin(zone, (3, 4, 5)), h - level, 0))
    if drop.max() <= fall:
        return None
    on = fine[drop > .75 * fall]
    return float(on[0]), float(on[-1])


def cheek(m, ax, x0, x1, za, zb, run, side, w, rng, mat, g, district, crossing, hulls):
    """Raking side wall beside a flight: rubble face, long coping stones, squared end blocks."""
    y = side * (w + .17)
    kx = np.linspace(x0, x1, 9)
    p = ax(kx, np.full(9, side * (w + .62)), np.zeros(9))
    outside = np.asarray(g.surface(p[:, 0] + 225, 275 - p[:, 1])[0], float)
    nose = za + (zb - za) * np.clip(kx / run, 0, 1)
    # the wall rises to hold the ground on the uphill side and carries on down where the ground falls away
    crest = np.maximum(nose + .20, np.where(outside < nose + 3.5, outside + .06, 0))
    crest = np.where(crest > nose + .21, np.minimum(np.maximum.accumulate(crest), crest.max()), crest)
    if crossing:
        # ST-39 crosses the cheek at the beacon landing. Keep the retaining wall under
        # the lane and set its 85 mm coping midway between the last tread and the paving.
        crest = np.minimum(crest, zb - .035 - .085)
    line = lambda x: np.interp(np.asarray(x, float), kx, crest)  # noqa: E731
    base = min(za, float(outside.min())) if outside.min() > za - 9 else za - 1.5
    from tools.shuangjin.infra.walls import Run, end_face, face
    ln = x1 - x0
    ends = [ax(t, y, 0.0) for t in (x0, x1)]
    line2 = [[p[0] + 225, 275 - p[1], 0, 0] for p in ends]
    for k, r in enumerate((Run(line2), Run(line2[::-1]))):
        top = (lambda u: float(line(x0 + u)) - .04) if k == 0 else (lambda u: float(line(x1 - u)) - .04)
        face(m, r, lambda u: base - .4, top, rng, "ashlar", .15, .0, size=(.2, .32), color=(.35, .05, .25, 0), thick=.02)
        if k == 0:
            for u, xx in ((0.0, x0), (r.len, x1)):
                end_face(m, r, base - .4, float(line(xx)) - .05, rng, u, .15, -.15, size=(.2, .32), color=(.35, .08, .25, 0))
    x = x0
    while x < x1 - .02:
        k = min(rng.uniform(.7, 1.3), x1 - x)
        if x1 - x - k < .35:
            k = x1 - x
        cut = [x + .005] + [t for t in (0.0, run) if x + .05 < t < x + k - .05] + [x + k - .005]
        m.sweep([(-.18, -.05), (.18, -.05), (.18, .055), (.145, .085), (-.145, .085), (-.18, .055)], [ax(t, y, float(line(t))) for t in cut], mat,
                color=(.25 + rng.uniform(-.08, .08), .3, .2, 0))
        x += k
    reach = (.15, run - .1) if float((nose - outside).max()) > .9 else None if crossing else floor_above(ax, kx, nose, side, w, g)
    if reach and reach[1] - reach[0] > .6:  # a rail on whichever side falls
        first, last = max(.15, reach[0]), min(run - .1, reach[1])
        for x in np.linspace(first, last, max(2, round((last - first + .25) / 1.9))):
            q = ax(x, y, float(line(x)))
            m.box(q + (0, 0, .46), (.13, .13, .98), "Timber_Dark", ax.r, .012, (.2, .3, .05, 0), (0, 0, 1))
            if hulls:
                m.hull_box(q + (0, 0, .46), (.13, .13, .98), ax.r)
        at = np.linspace(first, last, max(2, round((last - first + .25) / 1.9)))
        for h, t in ((.88, .10), (.48, .07)):  # rails run post to post, so they follow the coping
            for p0, p1 in zip(at, at[1:]):
                e0, e1 = p0 - (.14 if p0 == at[0] else 0), p1 + (.14 if p1 == at[-1] else 0)
                k = (float(line(p1)) - float(line(p0))) / (p1 - p0)
                m.beam(ax(e0, y, float(line(p0)) + h + k * (e0 - p0)), ax(e1, y, float(line(p1)) + h + k * (e1 - p1)), t, t, "Timber_Worn", .014, (.15, .55, .03, 0))
                if hulls:
                    m.hull_points(m.v[-1])
    if not crossing:
        backfill(m, ax, x0 - .05, x1 + .05, side, w, g)
    for q0, q1 in zip(np.linspace(x0, x1, 4), np.linspace(x0, x1, 4)[1:]):
        m.hull_points([ax(x, y + o, z) for x in (q0, q1) for o in (-.16, .16) for z in (base, float(line(x)) + .06)])


def rows():
    names = json.loads((CACHE / "streets.json").read_text(encoding="utf-8")) if (CACHE / "streets.json").is_file() else []
    f = CACHE / "grates.json"
    grates = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else []
    return [city_row(n) for n in names] + [row("SM_DrainGrate", e, s, h, yaw, owner="Street drain") for e, s, h, yaw in grates]
