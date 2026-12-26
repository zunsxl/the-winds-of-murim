"""Room composer: clusters of props anchored to walls, windows, counters and hearths, with routes kept open.

Room space is lot-local metres [east, south, up] as in arch/LIBRARY.md. Prop yaw is clockwise degrees: a prop at yaw 0 faces
south. A cluster is written in its own frame (x right, y toward the wall at y = 0, room at -y) and turned to fit a wall.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

import numpy as np
from scipy import ndimage

from tools.shuangjin.common import frame

CELL = .1
SIDE_YAW = {"N": 0.0, "E": 90.0, "S": 180.0, "W": 270.0}
BLOCKING = ("door", "open", "stair")


@lru_cache(1)
def catalog() -> dict:
    from tools.shuangjin.dressing import library
    return library.catalog()


def info(prop: str) -> dict:
    return catalog()[prop]


def box_of(prop: str, scale=1.0):
    r = info(prop)
    s = np.asarray(scale if isinstance(scale, (list, tuple)) else (scale,) * 3, float)
    lo, hi = np.asarray(r["min"]) * s, np.asarray(r["max"]) * s
    if "core" in r:                                    # trailing rope ends or strands do not claim floor
        c = r["core"]
        lo, hi = np.array([c[0], c[1], lo[2]]), np.array([c[2], c[3], hi[2]])
    return lo, hi


class Item:
    """One placed prop. e, s, z are lot-local metres above the lot floor."""
    __slots__ = ("prop", "e", "s", "z", "yaw", "base", "role", "kind", "scale", "tag", "pitch", "roll")

    def __init__(self, prop, e, s, z, yaw, base=None, role=None, kind="floor", scale=1.0, tag=None):
        self.prop, self.e, self.s, self.z, self.yaw = prop, e, s, z, yaw % 360
        self.base, self.role, self.kind, self.scale, self.tag = base, role, kind, scale, tag

    def corners(self, pad=0.0):
        lo, hi = box_of(self.prop, self.scale)
        a = math.radians(self.yaw)
        c, sn = math.cos(a), math.sin(a)
        out = []
        for x, y in ((lo[0] - pad, lo[1] - pad), (hi[0] + pad, lo[1] - pad), (hi[0] + pad, hi[1] + pad), (lo[0] - pad, hi[1] + pad)):
            de, ds = x, -y
            out.append((self.e + de * c - ds * sn, self.s + de * sn + ds * c))
        return np.array(out)

    def zr(self):
        lo, hi = box_of(self.prop, self.scale)
        return self.z + lo[2], self.z + hi[2]


def thin(prop):
    """Mats and floor cloths: furniture may stand on them."""
    r = info(prop)
    return bool(r.get("flat")) and r["max"][2] < .06


class K:
    """Cluster under construction. Methods return the part index so later parts can rest on it."""

    def __init__(self, name="", ceiling=3.4):
        self.name, self.parts, self.ceiling = name, [], ceiling

    def _add(self, **k):
        self.parts.append(k)
        return len(self.parts) - 1

    def w(self, prop, x=0.0, yaw=0.0, role=None, gap=.02, y=None):
        """Standing with its back to the wall."""
        lo, hi = box_of(prop)
        c, s = abs(math.cos(math.radians(yaw))), abs(math.sin(math.radians(yaw)))
        back = max(hi[1], -lo[1]) if yaw % 180 else hi[1]
        ext = {0: hi[1], 180: -lo[1], 90: hi[0], 270: -lo[0]}.get(round(yaw) % 360, back * c + max(hi[0], -lo[0]) * s)
        if info(prop)["mount"] == "lean":
            ext = 0.0
        return self._add(prop=prop, x=x, y=(-gap - ext) if y is None else y, z=0.0, yaw=yaw, role=role, kind="floor", base=None)

    def f(self, prop, x, y, yaw=0.0, role=None):
        return self._add(prop=prop, x=x, y=y, z=0.0, yaw=yaw, role=role, kind="floor", base=None)

    def on(self, base, prop, u=0.0, v=0.0, yaw=0.0, top=-1, role=None):
        """Resting on a named top of an earlier part. u, v are in the base prop's own frame."""
        b = self.parts[base]
        t = info(b["prop"])["tops"][top]
        a = math.radians(b["yaw"])
        dx, dy = u * math.cos(a) + v * math.sin(a), -u * math.sin(a) + v * math.cos(a)
        return self._add(prop=prop, x=b["x"] + dx, y=b["y"] + dy, z=b["z"] + t[4], yaw=b["yaw"] + yaw, role=role, kind="on", base=base)

    def fill(self, base, props, rng, top=-1, v=None, gap=.03, chance=1.0, role=None, jitter=3.0, limit=9):
        """Set props side by side along a shelf, left to right, until it is full. Leaves honest gaps where stock has sold."""
        t = info(self.parts[base]["prop"])["tops"][top]
        x, n = t[0], 0
        order = list(props)
        while x < t[2] and n < limit:
            p = order[n % len(order)]
            lo, hi = box_of(p)
            w = hi[0] - lo[0]
            if x + w > t[2] + .02:
                break
            if rng.random() <= chance:
                depth = hi[1] - lo[1]
                vv = v if v is not None else (t[1] + t[3]) / 2 - (lo[1] + hi[1]) / 2 + (0 if depth > t[3] - t[1] else rng.uniform(-.01, .01))
                i = self.on(base, p, x - lo[0], vv, rng.uniform(-jitter, jitter), top, role)
                if hi[2] < .4:                       # stock of one kind still differs from piece to piece
                    q = round(rng.uniform(.92, 1.06), 2)
                    self.parts[i]["scale"] = (q, q, round(rng.uniform(.88, 1.04), 2))
            x += w + gap + rng.uniform(0, gap)
            n += 1

    def hang(self, prop, x, z, role=None):
        """Fixed to the wall face with its origin at height z."""
        return self._add(prop=prop, x=x, y=-.004, z=z, yaw=0.0, role=role, kind="wall", base=None)

    def drop(self, prop, x, y, z, yaw=0.0, cords=(0.0,), role=None):
        """Hung from the ceiling on cords; z is the height of the prop's own hook."""
        i = self._add(prop=prop, x=x, y=y, z=z, yaw=yaw, role=role, kind="hang", base=None)
        a = math.radians(yaw)
        for u in cords:
            L = self.ceiling - z
            if L > .02:
                self._add(prop="Hook_Cord", x=x + u * math.cos(a), y=y - u * math.sin(a), z=z, yaw=0.0, role=None, kind="cord", base=i, scale=(1, 1, round(L, 4)))
        return i

    def flip(self):
        for p in self.parts:
            p["x"] = -p["x"]
            p["yaw"] = -p["yaw"]
        return self


class Room:
    def __init__(self, lot: dict, data: dict, rng: random.Random, blocks=()):
        self.lot, self.data, self.rng = lot, data, rng
        self.id, self.purpose = data["id"], data["purpose"]
        self.rect = data["rect"]
        self.floor, self.ceiling = data["floor"], data["ceiling"]
        self.w, self.d = self.rect[2] - self.rect[0], self.rect[3] - self.rect[1]
        self.items: list[Item] = []
        n = (max(1, int(round(self.d / CELL))), max(1, int(round(self.w / CELL))))
        self.occ = np.zeros((3, *n), bool)              # low, mid, high
        self.keep = np.zeros(n, bool)
        self.walk = np.zeros(n, bool)                   # outlines a hand wider than the piece, for the route test
        self.fails: list[str] = []
        self.blocks = blocks
        for b in blocks:
            self._stamp(b[:4], b[4], b[5])
        self.walk |= self.occ[0] | self.occ[1]          # a cushion is stepped over, a post is not
        for o in data["openings"]:
            if o["kind"] in ("door", "open", "stair", "counter"):
                self._keep(o["keepout"])
        for k in data.get("keep", ()):
            self._keep(k)
        self._swings()
        self._service()
        for o in data["openings"]:
            if o["kind"] == "stair":                    # a stair needs its landing: a metre of floor round the open end
                s = self._slice(o["keepout"])
                m = np.zeros(n, bool)
                m[s] = ~self.occ[0][s]
                self.keep |= ndimage.binary_dilation(ndimage.binary_opening(m, structure=np.ones((4, 4))), structure=_disc(9))
        self.route0 = self._routes()

    # -- grid -----------------------------------------------------------------------------------------------------
    def _slice(self, r, pad=0.0):
        x0, y0 = self.rect[:2]
        a = max(0, int(math.floor((r[1] - pad - y0) / CELL + .02))), min(self.occ.shape[1], int(math.ceil((r[3] + pad - y0) / CELL - .02)))
        b = max(0, int(math.floor((r[0] - pad - x0) / CELL + .02))), min(self.occ.shape[2], int(math.ceil((r[2] + pad - x0) / CELL - .02)))
        return slice(*a), slice(*b)

    def _keep(self, r):
        self.keep[self._slice(r)] = True

    def _swings(self):
        """Nothing stands or hangs where a door leaf passes."""
        from tools.shuangjin.dressing import shells
        yy, xx = np.mgrid[0:self.keep.shape[0], 0:self.keep.shape[1]]
        e, s = self.rect[0] + (xx + .5) * CELL, self.rect[1] + (yy + .5) * CELL
        for leaf in shells.swings(self.lot) if str(self.lot["id"])[:1] == "D" else ():
            if abs(leaf[1] - self.floor) < .3:
                self.keep |= shells.swept(leaf, e, s, .08)

    def _service(self):
        """The line along which this room is served, where the engine probes one. Landmarks answer to verify.stair_ways."""
        from tools.shuangjin.dressing import shells, ways
        if str(self.lot["id"])[:1] != "D" or self.lot["id"] in shells.LANDMARKS or self.data["storey"]:
            return
        yy, xx = np.mgrid[0:self.keep.shape[0], 0:self.keep.shape[1]]
        e, s = frame.lot_to_plan(self.lot, self.rect[0] + (xx + .5) * CELL, self.rect[1] + (yy + .5) * CELL)
        self.keep |= ways.inside(e, s)

    def rel(self, it):
        """Lowest and highest point above the floor under the piece."""
        z0, z1 = it.zr()
        return z0 - self.floor, z1 - self.floor

    def _bands(self, z0, z1, rel=False):
        if not rel:
            z0, z1 = z0 - self.floor, z1 - self.floor
        return [i for i, (a, b) in enumerate(((.02, 1.0), (1.0, 2.0), (2.0, 9.0))) if z0 < b and z1 > a]

    def _stamp(self, r, z0, z1):
        s = self._slice(r)
        for i in self._bands(z0, z1):
            self.occ[(i, *s)] = True

    def _mask(self, item, pad=0.0):
        """Cells under an oriented footprint."""
        lo, hi = box_of(item.prop, item.scale)
        pad = max(pad, (.13 - min(hi[0] - lo[0], hi[1] - lo[1])) / 2)   # a picture is thin but still takes its place on the wall
        c = item.corners(pad)
        lo, hi = c.min(0), c.max(0)
        s = self._slice((lo[0], lo[1], hi[0], hi[1]))
        ys, xs = np.mgrid[s[0], s[1]]
        px, py = self.rect[0] + (xs + .5) * CELL, self.rect[1] + (ys + .5) * CELL
        inside = np.ones(px.shape, bool)
        for b, a in zip(c, np.roll(c, -1, 0)):  # corners run clockwise in this south-down frame
            inside &= (b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0]) >= -.035 * math.dist(a, b)
        return s, inside

    def _targets(self):
        out = []
        for o in self.data["openings"]:
            if o["kind"] in BLOCKING:
                out.append(o["keepout"])
        return out

    def _routes(self, extra=None):
        """How many separate walkable regions the doorways fall into, for bodies 0.8 m and 1 m wide. 1 means fully joined."""
        return tuple(self._parts(extra, k) for k in (3, 4, 5))

    def _open(self, extra=None):
        now = self._routes(extra)
        return all(a <= b for a, b in zip(now, self.route0))

    def _parts(self, extra, body):
        b = self.walk
        if extra is not None:
            b = b | extra
        free = ~ndimage.binary_dilation(np.pad(b, 1, constant_values=False), structure=_disc(body))[1:-1, 1:-1]
        lab, _ = ndimage.label(free, structure=np.ones((3, 3)))
        seen = set()
        for k in self._targets():
            win = lab[self._slice(k)]
            v = win[win > 0]
            seen.add(int(np.bincount(v).argmax()) if v.size else -len(seen) - 1)
        return len(seen)

    # -- fitting ----------------------------------------------------------------------------------------------------
    def _place(self, k: K, e, s, yaw):
        a = math.radians(yaw)
        c, sn = math.cos(a), math.sin(a)
        out = []
        for p in k.parts:
            de, ds = p["x"], -p["y"]
            out.append(Item(p["prop"], e + de * c - ds * sn, s + de * sn + ds * c, self.floor + p["z"], yaw + p["yaw"],
                            p["base"], p["role"], p["kind"], p.get("scale", 1.0), k.name))
        return out

    def _windows(self, side):
        return [(o["at"][0] if side in "NS" else o["at"][1], o["width"] / 2 + .06, o["sill"] if o["kind"] in ("window", "counter") else 0.0, o["head"])
                for o in self.data["openings"] if o["side"] == side and o["kind"] != "stair"]

    def _fits(self, items, clear=0.0):
        x0, y0, x1, y1 = self.rect
        grab = np.zeros(self.occ.shape[1:], bool)
        for it in items:
            if it.kind == "cord":
                continue
            c = it.corners()
            z0, z1 = self.rel(it)
            if c[:, 0].min() < x0 - .012 or c[:, 0].max() > x1 + .012 or c[:, 1].min() < y0 - .012 or c[:, 1].max() > y1 + .012:
                return None
            if z1 > self.ceiling + .01:
                return None
            for sd in "NSEW":                                      # nothing stands before a window above its sill
                gap = {"N": c[:, 1].min() - y0, "S": y1 - c[:, 1].max(), "W": c[:, 0].min() - x0, "E": x1 - c[:, 0].max()}[sd]
                if gap > (.3 if it.kind != "wall" else .02):
                    continue
                lo, hi = (c[:, 0].min(), c[:, 0].max()) if sd in "NS" else (c[:, 1].min(), c[:, 1].max())
                for at, half, sill, head in self._windows(sd):
                    if lo < at + half and hi > at - half and z1 > sill + (.0 if it.kind == "wall" else .42) and z0 < head:
                        return None
            flat = info(it.prop).get("flat")
            s, m = self._mask(it)
            if z0 < 2.15 and (self.keep[s] & m).any():
                return None
            for b in () if thin(it.prop) else self._bands(z0, z1, True):
                if (self.occ[(b, *s)] & m).any():
                    return None
            if z0 < 1.9 and not flat:
                sw, mw = self._mask(it, .06)
                grab[sw] |= mw
        if clear:
            ring = ndimage.binary_dilation(grab, structure=_disc(int(round(clear / CELL))))
            if (ring & (self.occ[0] | self.occ[1])).any():
                return None
        return grab

    def rebuild(self, items):
        """Start the grid again from the shell and the pieces that are really there."""
        self.occ[:], self.walk[:], self.items = False, False, []
        for b in self.blocks:
            self._stamp(b[:4], b[4], b[5])
        self.walk |= self.occ[0] | self.occ[1]
        self._commit(items)

    def _commit(self, items):
        base = len(self.items)
        for it in items:
            if it.base is not None:
                it.base += base
            self.items.append(it)
            if it.kind == "cord" or thin(it.prop):
                continue
            s, m = self._mask(it)
            for b in self._bands(*self.rel(it), True):
                self.occ[(b, *s)] |= m
            if self.rel(it)[0] < 1.9 and not info(it.prop).get("flat"):
                sw, mw = self._mask(it, .06)
                self.walk[sw] |= mw

    def wall(self, k: K, near=None, sides="NSEW", away=None, tries=14, corner=0.0, flip=True):
        """Best wall slot: closest to `near`, farthest from `away`. corner > 0 favours running into a corner."""
        x0, y0, x1, y1 = self.rect
        cand = []
        mirrored = [False, True] if flip else [False]
        for side in sides:
            L = self.w if side in "NS" else self.d
            for t in np.arange(.1, L, .1):
                e, s = {"N": (x0 + t, y0), "S": (x0 + t, y1), "W": (x0, y0 + t), "E": (x1, y0 + t)}[side]
                score = self.rng.uniform(0, .35)
                if near is not None:
                    score += math.dist((e, s), near)
                if away is not None:
                    score -= math.dist((e, s), away)
                score -= corner * abs(t / L - .5)
                cand.append((score, side, e, s))
        if not any(p["kind"] in ("wall", "hang") or info(p["prop"])["mount"] == "lean" for p in k.parts):
            for o in self.opening("stair"):                          # the closed side of a stair is a wall too
                a = o["keepout"]
                if o["side"] in "WE" and o["side"] in sides and a[2] - a[0] < 2.6 and a[3] - a[1] > 1.5:
                    e = a[2] + .05 if o["side"] == "W" else a[0] - .05
                    for s in np.arange(max(a[1], y0) + .1, min(a[3], y1), .15):
                        score = self.rng.uniform(0, .35) + (math.dist((e, s), near) if near is not None else 0) - (math.dist((e, s), away) if away is not None else 0)
                        cand.append((score, o["side"], e, float(s)))
        cand.sort()
        fixed = any(p["kind"] == "wall" or info(p["prop"])["mount"] == "lean" for p in k.parts)
        for off in (0.0,) if fixed else (0.0, .12, .24):          # a stone dado or a proud post pushes furniture off the plaster
            if self._try(k, cand, mirrored, off, tries):
                return True
        self.fails.append(k.name)
        return False

    def _try(self, k, cand, mirrored, off, tries):
        good = 0
        for _, side, e, s in cand:
            e += {"W": off, "E": -off}.get(side, 0)
            s += {"N": off, "S": -off}.get(side, 0)
            for mi in mirrored:
                kk = K(k.name, k.ceiling)
                kk.parts = [dict(p) for p in k.parts]
                if mi:
                    kk.flip()
                items = self._place(kk, e, s, SIDE_YAW[side])
                g = self._fits(items)
                if g is None:
                    continue
                good += 1
                if self._open(g):
                    self._commit(items)
                    return True
                if good > tries:
                    return False
        return False

    def free(self, k: K, near=None, yaws=(0, 90, 180, 270), clear=.55, tries=14, reach=9.0):
        """Best open-floor slot near a point (the middle of the room by default)."""
        x0, y0, x1, y1 = self.rect
        near = near or ((x0 + x1) / 2, (y0 + y1) / 2)
        cand = []
        for e in np.arange(x0 + .3, x1 - .2, .2):
            for s in np.arange(y0 + .3, y1 - .2, .2):
                d = math.dist((e, s), near)
                if d < reach:
                    cand.append((d + self.rng.uniform(0, .25), e, s))
        cand.sort()
        good = 0
        for c in (clear, clear * .4):
            for _, e, s in cand:
                for y in yaws:
                    items = self._place(k, e, s, y)
                    g = self._fits(items, clear=c)
                    if g is None:
                        continue
                    good += 1
                    if self._open(g):
                        self._commit(items)
                        return True
                if good > tries:
                    break
        self.fails.append(k.name)
        return False

    def at(self, k: K, e, s, yaw, strict=True):
        """Exact place, for hand-written layouts. Returns False (and records it) when something is in the way."""
        items = self._place(k, e, s, yaw)
        g = self._fits(items)
        if g is None or not self._open(g):
            self.fails.append(k.name + f"@{e:.1f},{s:.1f}")
            if strict:
                return False
        self._commit(items)
        return True

    def first(self, *options):
        """Try (method, cluster, kwargs) in order until one fits."""
        for fn, k, kw in options:
            n = len(self.fails)
            if fn(k, **kw):
                return True
            del self.fails[n:]
        self.fails.append(options[0][1].name)
        return False

    # -- reading the room -------------------------------------------------------------------------------------------------
    def opening(self, *kinds):
        return [o for o in self.data["openings"] if o["kind"] in kinds]

    def light(self):
        """Point 0.6 m inside the best window, else the widest opening, else the middle."""
        w = self.opening("window") or self.opening("counter", "open") or self.opening("door")
        if not w:
            return self.mid()
        o = max(w, key=lambda q: q["width"] * (.6 if q.get("paper") else 1))
        k = o["keepout"]
        return ((k[0] + k[2]) / 2, (k[1] + k[3]) / 2)

    def door(self):
        o = (self.opening("door") or self.opening("open", "stair", "counter") or [None])[0]
        if o is None:
            return self.mid()
        k = o["keepout"]
        return ((k[0] + k[2]) / 2, (k[1] + k[3]) / 2)

    def mid(self):
        return ((self.rect[0] + self.rect[2]) / 2, (self.rect[1] + self.rect[3]) / 2)

    def fill_ratio(self):
        return float((self.occ[0] | self.occ[1]).mean())


@lru_cache(8)
def _disc(r):
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r + .5


def blocks_from_shell(mesh, data):
    """Posts, braces and built-ins that stand inside a published room rectangle."""
    if mesh is None:
        return []
    out = []
    x0, y0, x1, y1 = data["rect"]
    f, c = data["floor"], data["ceiling"]
    for h in mesh.hulls:
        lo, hi = h.min(0), h.max(0)
        r = (lo[0], -hi[1], hi[0], -lo[1])
        if r[0] < x1 - .05 and r[2] > x0 + .05 and r[1] < y1 - .05 and r[3] > y0 + .05 and lo[2] < f + c - .1 and hi[2] > f + .1:
            out.append((*r, lo[2], hi[2]))
    v = np.vstack(mesh.v)
    m = (v[:, 0] > x0 + .06) & (v[:, 0] < x1 - .06) & (-v[:, 1] > y0 + .06) & (-v[:, 1] < y1 - .06) & (v[:, 2] > f + .08) & (v[:, 2] < f + min(c, 2.6) - .05)
    q = v[m]
    if len(q):
        cell = np.unique(np.floor(np.stack([q[:, 0] / CELL, -q[:, 1] / CELL, q[:, 2] / .5], 1)).astype(int), axis=0)
        out += [(a * CELL, b * CELL, (a + 1) * CELL, (b + 1) * CELL, z * .5, (z + 1) * .5) for a, b, z in cell]
    return out
