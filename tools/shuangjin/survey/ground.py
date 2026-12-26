"""One ground for every builder.

    from tools.shuangjin.survey import ground
    ground.height(e, s)      finished surface in metres above water: slab tops on streets and courts, soil elsewhere, the
                             bed under water. Works on numbers and on numpy arrays of any shape.
    ground.subgrade(e, s)    what the terrain MESH does: 0.15 m under paving and stair landings, 0.36 m under flights and
                             their cheek walls, just under yard level inside a footprint and at least 0.21 m under its
                             floor, dropped behind quay and retaining masonry.
    ground.soil(e, s)        (gravel, turf) shares as painted on the terrain; the rest is bare earth.
    ground.on_land(e, s)     True on land, False over open water.
    ground.EXTENT            (e0, s0, e1, s1) reached by the terrain meshes.
Bridge and pier decks are not ground: read crossings[] and piers[]. numpy only, so it also runs inside Blender.
"""
from __future__ import annotations

import functools
import json
import math

import numpy as np

from tools.shuangjin.common.frame import SOURCE, STAGE
from tools.shuangjin.survey.geom import door_point, inside, lot_local, lot_rect, seg_dist
from tools.shuangjin.survey.noise import fbm, ridged, value

GRID = STAGE / "Survey" / "ground_base.npz"
EXTENT = (-275.0, -225.0, 725.0, 775.0)
STEP = 2.0            # garden terrace rise
PAVING, TREADS, FLOORS, SLOT, CHEEK = 0.15, 0.36, 0.21, 0.30, 0.42
SILL = 0.4            # inside this distance of a wall the bed under a house also stays below the ground outside
RIM, LIP = 0.15, 0.04   # the outer 0.15 m of paving is bedded 4 cm down, so soil meets the kerb without a slot
FOOT, HEAD = 0.30, 0.20  # how far the cut for a flight runs past its first and last riser, to take the cheek ends
VERGE = 3.0           # widest graded strip between open ground and a paved edge
SHELF = 0.08          # soil lies level with the kerb for this far
SOFT = 0.65           # steepest bank beside paving that no wall holds, rise per metre
BANK = 0.9            # half width of the slope that replaces a step too low for a wall
BUCKET = 16.0


def approach_poly(lot: dict):
    """The path from the entrance to the public way, where it runs past the front apron."""
    a, b = np.array(door_point(lot)), np.array(lot["approach"]["to"][:2])
    run = float(np.hypot(*(b - a)))
    if run < lot["pad"]["margin"]["NSEW".index(lot["door"])] + 0.3:
        return None
    u = (b - a) / run
    v = np.array([-u[1], u[0]]) * lot["approach"]["width"] / 2
    return np.array([a - v, a + v, b + v, b - v])


BOAT_STAIR = 47
SHOULDER = 0.8        # past its own edge a street still draws the level of a crossing street toward its own
HEAD_EASE = 2.0       # the bank road falls to the head of the boat stair over this distance


class Ground:
    def __init__(self, city: dict, base: dict):
        self.base = {k: np.asarray(v) for k, v in base.items()}
        self.cell = 2.5
        rings = city["water"]["shore"]
        self.rings = {k: np.array(rings[k], float) for k in ("mainland", "island", "inlet")}
        self.coast = {k: np.asarray(base[f"coast_{k}"]) for k in ("a", "b", "sa", "sb", "fa", "fb", "kind")}
        self.lots = city["lots"]
        self.courts = city["courts"]
        self.terraces = [(np.array(t["poly"], float), float(t["h"])) for t in city.get("terraces", []) if "hSouth" not in t]
        self.planes = [(np.array(t["poly"], float), float(t["h"]), float(t["hSouth"])) for t in city.get("terraces", []) if "hSouth" in t]
        self.streets, self.run = [], []
        runs = 0
        for st in city["streets"]:
            p = np.array(st["points"], float)
            for i, (a, b) in enumerate(zip(p, p[1:])):
                if i and st["kind"] != "stair" and self._doubles_back(p[i - 1], a, b):
                    runs += 1                                         # the two grades of a tight bend are blended like two streets
                self.streets.append((st["source"], st["width"] / 2, a, b, st["kind"] == "stair", st["kind"] == "deck"))
                self.run.append((st["source"], runs))
        # Only the flights are cut deep. The landings between them are paving on soil like any other.
        self.flights = []
        for f in city["stairs"]:
            a, b = sorted((np.array(f["from"], float), np.array(f["to"], float)), key=lambda p: p[2])
            u = (b - a)[:2] / math.dist(a[:2], b[:2])
            self.flights.append((f["width"] / 2 + CHEEK, a, b, u))
        runs = [(r, np.array(a, float), np.array(b, float)) for r in city.get("retaining", []) for a, b in zip(r["line"], r["line"][1:])]
        self.masonry = [(a, b) for r, a, b in runs if r["kind"] in ("garden", "retaining")]
        # No mason builds a kerb row, so the soil on both sides is banked to meet halfway.
        self.low_steps = [(a, b) for r, a, b in runs if r["kind"] == "kerb" and {r["above"], r["below"]} <= {"garden", "yard"}]
        self.berm = city.get("berm")
        self.shafts = city.get("shafts", [])
        self.paths = [(q, np.array(door_point(x)), np.array(x["approach"]["to"], float), x["pad"]["h"],
                       x["pad"]["margin"]["NSEW".index(x["door"])]) for x in self.lots for q in [approach_poly(x)] if q is not None]
        self.doors = [(np.array(door_point(x)), np.array(x["approach"]["to"][:2], float)) for x in self.lots]
        self.path_lo = np.array([p[0].min(0) for p in self.paths]).reshape(-1, 2)
        self.path_hi = np.array([p[0].max(0) for p in self.paths]).reshape(-1, 2)
        self._index()

    @staticmethod
    def _doubles_back(a, b, c):
        u, v = (a - b)[:2], (c - b)[:2]
        return float(u @ v) > -0.35 * math.hypot(*u) * math.hypot(*v)

    # -- spatial index ------------------------------------------------------------------------------------------
    def _index(self):
        self.buckets: dict[tuple[int, int], tuple[list, ...]] = {}

        def put(slot, item, lo, hi):
            for i in range(int(math.floor(lo[0] / BUCKET)), int(math.floor(hi[0] / BUCKET)) + 1):
                for j in range(int(math.floor(lo[1] / BUCKET)), int(math.floor(hi[1] / BUCKET)) + 1):
                    self.buckets.setdefault((i, j), ([], [], [], [], [], []))[slot].append(item)

        for k, (_, r, a, b, *_x) in enumerate(self.streets):
            put(0, k, np.minimum(a, b)[:2] - r - VERGE, np.maximum(a, b)[:2] + r + VERGE)
        for k, lot in enumerate(self.lots):
            p = lot_rect(lot, lot["pad"]["margin"])
            put(1, k, p.min(0) - VERGE, p.max(0) + VERGE)
        for k, (a, b) in enumerate(zip(self.coast["a"], self.coast["b"])):
            put(2, k, np.minimum(a, b) - 14, np.maximum(a, b) + 14)
        for k, (a, b) in enumerate(self.masonry):
            put(3, k, np.minimum(a, b)[:2] - VERGE, np.maximum(a, b)[:2] + VERGE)
        for k, (r, a, b, _) in enumerate(self.flights):
            put(4, k, np.minimum(a, b)[:2] - r - FOOT, np.maximum(a, b)[:2] + r + FOOT)
        for k, (a, b) in enumerate(self.low_steps):
            put(5, k, np.minimum(a, b)[:2] - BANK, np.maximum(a, b)[:2] + BANK)

    def _near(self, slot, e, s):
        """Candidate rows for a batch of points, in priority order."""
        lo, hi = (int(math.floor(e.min() / BUCKET)), int(math.floor(s.min() / BUCKET))), \
                 (int(math.floor(e.max() / BUCKET)), int(math.floor(s.max() / BUCKET)))
        if (hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1) > 600:
            return range(len((self.streets, self.lots, self.coast["a"], self.masonry, self.flights, self.low_steps)[slot]))
        got = set()
        for i in range(lo[0], hi[0] + 1):
            for j in range(lo[1], hi[1] + 1):
                if (i, j) in self.buckets:
                    got.update(self.buckets[i, j][slot])
        return sorted(got)

    # -- fields -------------------------------------------------------------------------------------------------
    def sample(self, name, e, s):
        g = self.base[name]
        x = np.clip((e - EXTENT[0]) / self.cell, 0, g.shape[1] - 1.001)
        y = np.clip((s - EXTENT[1]) / self.cell, 0, g.shape[0] - 1.001)
        i, j = x.astype(int), y.astype(int)
        u, v = x - i, y - j
        return (g[j, i] * (1 - u) + g[j, i + 1] * u) * (1 - v) + (g[j + 1, i] * (1 - u) + g[j + 1, i + 1] * u) * v

    def land(self, e, s):
        r = self.rings
        return (inside(r["mainland"], e, s) & ~inside(r["inlet"], e, s)) | inside(r["island"], e, s)

    def coast_near(self, e, s, reach=14.0):
        """Distance to the nearest bank within reach, with its steepness and foot level."""
        d = np.full(e.shape, np.inf)
        slope, foot = np.zeros(e.shape), np.full(e.shape, -0.6)
        c = self.coast
        rows = self._near(2, e, s)
        for k in rows:
            a, b = c["a"][k], c["b"][k]
            box = (e >= min(a[0], b[0]) - reach) & (e <= max(a[0], b[0]) + reach) & \
                  (s >= min(a[1], b[1]) - reach) & (s <= max(a[1], b[1]) + reach)
            if not box.any():
                continue
            dd, t = seg_dist(a, b, e[box], s[box])
            better = (dd < d[box]) & (dd < reach)
            ids = np.flatnonzero(box.ravel())[better.ravel()] if box.ndim else None
            tt, dd = t[better], dd[better]
            d.ravel()[ids] = dd
            slope.ravel()[ids] = np.exp(c["sa"][k] + (c["sb"][k] - c["sa"][k]) * tt)
            foot.ravel()[ids] = c["fa"][k] + (c["fb"][k] - c["fa"][k]) * tt
        return d, slope, foot

    def bed(self, e, s):
        """Estuary bed. Mud shelves at natural feet, dredged berths at quays, -6 m in the reach, bars in the west."""
        d, slope, foot = self.coast_near(e, s)
        near = np.where(np.isfinite(d), d, 14.0)
        shelf = np.clip(slope / 2.3, 0.12, 1.0)
        deep = -6.0 + 0.7 * fbm(e, s, 40, 3, 11)
        run = 3.4 + 7.0 * (1 - shelf)
        fall = 1 - np.exp(-near / run)
        full = 1 - np.exp(-14.0 / run)
        h = foot + (deep - foot) * np.clip(fall / full, 0, 1)
        h += 0.10 * value(e, s, 1.7, 21) * np.clip(near, 0, 1) + 0.16 * fbm(e, s, 7, 2, 22) * np.clip(near / 3, 0, 1)
        for x, y, rx, ry, top, ang in ((-178, 262, 66, 17, .7, -.12), (-150, 480, 84, 24, .8, .18), (30, 668, 80, 20, .6, .3),
                                       (-215, 95, 44, 13, .5, -.25), (180, 712, 60, 16, .7, .42)):
            u = (e - x) * math.cos(ang) + (s - y) * math.sin(ang)
            w = -(e - x) * math.sin(ang) + (s - y) * math.cos(ang)
            r = np.sqrt((u / rx) ** 2 + (w / ry) ** 2) + 0.22 * fbm(e, s, 26, 3, 31)
            h = np.maximum(h, top + 0.12 * value(e, s, 5, 33) - 4.2 * np.clip(r - 0.82, 0, None) - 0.25 * np.clip(r, 0, 1))
        return h

    def natural(self, e, s, level=None):
        """Open ground: garden terraces near people, broken slope and ledges beyond, cliffs at the water.

        level fixes which garden terrace the points belong to, so both sides of a terrace edge can be asked for."""
        h0 = self.sample("h", e, s)
        t, wild = self.sample("terrace", e, s), self.sample("wild", e, s)
        k = np.floor(h0 / STEP) if level is None else level
        frac = np.clip(h0 / STEP - k, -0.3, 1.3)
        stepped = (k + 0.42 + 0.10 * frac) * STEP
        u = np.clip((t - 0.26) / 0.14, 0, 1)                          # a terrace edge is a real wall or nothing, never a low cut
        t = t * u * u * (3 - 2 * u)
        g = h0 * (1 - t) + stepped * t
        g = g + self._rough(e, s, wild)
        if np.any(wild > 0.01):
            gully = ridged(e, s, 74, 1, 7)
            cut = np.clip((gully - 0.55) / 0.45, 0, 1)
            wide = 1.9 * fbm(e, s, 38, 4, 3) - 2.6 * cut * cut * np.clip(h0 / 14 - 0.4, 0, 1)
            fine = 0.55 * fbm(e, s, 6, 4, 4)
            out = h0 + wild * (wide + fine)
            # rock breaks through as ledges in bands across the hill
            rock = np.clip((fbm(e, s, 55, 3, 9) - 0.12) * 5, 0, 1) * wild
            led = 2.4
            q = (out + 0.6 * value(e, s, 9, 12)) / led
            f = q - np.floor(q)
            sharp = np.clip((f - 0.62) / 0.2, 0, 1)
            out = out + rock * led * (sharp - f) * 0.62
            g = g + (out - h0) * wild
        if self.berm:
            g = np.maximum(g, self._berm(e, s, g))
        d, slope, _ = self.coast_near(e, s)
        lim = np.isfinite(d) & (slope < 40)
        if lim.any():
            dd, sl = np.where(lim, d, 14.0), np.maximum(slope, 0.05)
            j = np.clip(sl / 2.3, 0, 1)
            dn = np.maximum(dd + j * np.minimum(1, 2.3 / sl) * (1.1 * value(e, s, 5.0, 41) + 0.5 * value(e, s, 1.8, 42) - 0.9
                                      - 1.8 * np.clip(ridged(e, s, 17, 2, 43) - 0.74, 0, 1) * 3) *
                            np.clip(dd / 1.2, 0, 1) * np.clip((12 - dd) / 5, 0, 1), dd * 0.35)
            up = dn * sl * np.where(j > .5, 1.18, 1.0 + 0.75 * fbm(e, s, 30, 3, 45))
            q = (up + 0.5 * value(e, s, 7, 44)) / 2.1
            f = q - np.floor(q)
            up = np.maximum(up + j * 2.1 * (np.clip((f - 0.45) / 0.35, 0, 1) - f) * 0.7, 0.02 + 0.1 * dd)
            # the crest is rounded over the last metre
            soft = 0.5 * j + 0.05
            m = np.clip(0.5 + (g - up) / (2 * soft), 0, 1)
            capped = g * (1 - m) + up * m - soft * m * (1 - m)
            g = np.where(lim, capped, g)
        return g

    def open_ground(self, e, s, level=None):
        g = self.natural(e, s, level)
        return self.verge(e, s, g, plain=g - self._rough(e, s, self.sample("wild", e, s)))

    @staticmethod
    def _rough(e, s, wild):
        return (0.05 * value(e, s, 0.9, 1) + 0.09 * fbm(e, s, 4.5, 3, 2)) * (0.45 + 0.55 * wild)

    def _berm(self, e, s, g):
        b = self.berm
        out = np.full(e.shape, -99.0)
        line = np.array(b["line"], float)
        for p, q in zip(line, line[1:]):
            d, t = seg_dist(p, q, e, s)
            side = (q[0] - p[0]) * (s - p[1]) - (q[1] - p[1]) * (e - p[0])  # >0 right of travel (landward)
            fade = np.clip((s - b["from"]) / 9, 0, 1) * np.clip((b["to"] - s) / 9, 0, 1)
            h = b["top"] - b["fall"] * (d - b["offset"]) + 0.12 * value(e, s, 2.2, 51)
            out = np.maximum(out, np.where((side > 0) & (d > b["offset"]) & (d < 9), g + (h - g) * fade, -99))
        return out

    def _street(self, e, s):
        """Height on the walked surface. Each street gives the level of its nearest leg, so flights keep their true
        profile. Where two streets overlap their levels are blended. Returns mask, height, stair mask."""
        best: dict[tuple, tuple] = {}
        for k in self._near(0, e, s):
            i, r, a, b, stair, deck = self.streets[k]
            m = r if stair or deck else r + SHOULDER
            box = (e >= min(a[0], b[0]) - m) & (e <= max(a[0], b[0]) + m) & \
                  (s >= min(a[1], b[1]) - m) & (s <= max(a[1], b[1]) + m)
            if not box.any():
                continue
            i = self.run[k]
            if i not in best:
                best[i] = (r, np.full(e.shape, np.inf), np.zeros(e.shape), np.zeros(e.shape, bool), np.zeros(e.shape, bool))
            _, dist, lev, tr, soft = best[i]
            d, t = seg_dist(a, b, e[box], s[box])
            win = np.flatnonzero(box)[d < dist[box] - 1e-9]
            sel = d < dist[box] - 1e-9
            dist[win] = d[sel]
            lev[win] = a[2] + (b[2] - a[2]) * t[sel]
            tr[win] = stair
            soft[win] = not (stair or deck)
        on, tread = np.zeros(e.shape, bool), np.zeros(e.shape, bool)
        inmost, near, own = np.full(e.shape, np.inf), np.zeros(e.shape), np.full(e.shape, -1)     # the street it lies on most squarely
        for i, (r, dist, lev, tr, _) in best.items():
            m = dist - r < inmost
            inmost[m], near[m], own[m] = (dist - r)[m], lev[m], i[0]
            on |= dist <= r
            tread |= tr & (dist <= r)
        w, h = np.zeros(e.shape), np.zeros(e.shape)
        for i, (r, dist, lev, tr, soft) in best.items():
            if i[0] == BOAT_STAIR:
                continue
            m = r + np.where(soft & ~tread, SHOULDER, 0)
            v = np.where(dist <= m, np.clip((m - dist) / m, 0, 1) ** 2 + 1e-6, 0)
            # a lane passing well above or below is no crossing, but two legs of one road always are
            v *= np.where((dist > r) & (own != i[0]), np.clip((0.6 - np.abs(lev - near)) / 0.25, 0, 1), 1)
            w += v
            h += v * lev
        h = np.where(w > 0, h / np.where(w > 0, w, 1), near)
        for i, (r, dist, lev, tr, _) in best.items():                 # last, so nothing blends over it
            if i[0] == BOAT_STAIR:                                    # it leaves the upper bank road square to its first riser
                a, b = next((q[2], q[3]) for q in self.streets if q[0] == BOAT_STAIR)
                u = (b - a)[:2] / math.dist(a[:2], b[:2])
                along, across = (e - a[0]) * u[0] + (s - a[1]) * u[1], (s - a[1]) * u[0] - (e - a[0]) * u[1]
                cut = (dist <= r) & (along >= 0)
                tread &= cut | (dist > r)
                head = np.hypot(along, np.maximum(np.abs(across) - r, 0))
                k = np.clip(head / HEAD_EASE, 0, 1)
                h = np.where(cut, lev, a[2] + (h - a[2]) * k * k * (3 - 2 * k))
        return on, np.where(on, h, 0), tread

    def _sunk(self, e, s, level):
        """A stair that runs down along a court keeps its whole width. The court ends at its cheek.

        Only the strip between the first riser and the court's own edge counts. The level approach above stays court."""
        out = np.zeros(e.shape, bool)
        for k in self._near(0, e, s):
            _, r, a, b, stair, _ = self.streets[k]
            if stair and min(a[2], b[2]) < level - 0.15 and max(a[2], b[2]) < level + 0.02:
                run = math.dist(a[:2], b[:2])
                u = (b - a)[:2] / run
                along, across = (e - a[0]) * u[0] + (s - a[1]) * u[1], (s - a[1]) * u[0] - (e - a[0]) * u[1]
                out |= (np.abs(across) <= r) & (along >= 0) & (along <= run)
        return out

    def _edges(self, e, s, pads: bool):
        """(distance, level) to every paved surface within VERGE of these points, and to yard aprons when asked."""
        legs: dict[int, tuple] = {}
        for k in self._near(0, e, s):
            i, r, a, b, _, _ = self.streets[k]
            m = r + VERGE
            box = (e >= min(a[0], b[0]) - m) & (e <= max(a[0], b[0]) + m) & (s >= min(a[1], b[1]) - m) & (s <= max(a[1], b[1]) + m)
            if not box.any():
                continue
            if i not in legs:
                legs[i] = (np.full(e.shape, np.inf), np.zeros(e.shape))
            d, t = seg_dist(a, b, e[box], s[box])
            near = np.maximum(d - r, 0)
            sel = near < legs[i][0][box] - 1e-9
            at = np.flatnonzero(box)[sel]
            legs[i][0][at], legs[i][1][at] = near[sel], (a[2] + (b[2] - a[2]) * t)[sel]
        yield from legs.values()

        def block(u, v, x0, y0, x1, y1):
            return np.hypot(np.maximum(np.maximum(x0 - u, u - x1), 0), np.maximum(np.maximum(y0 - v, v - y1), 0))
        lo, hi = (e.min() - VERGE, s.min() - VERGE), (e.max() + VERGE, s.max() + VERGE)
        for c in self.courts:
            if c["e"] < hi[0] and c["e"] + c["w"] > lo[0] and c["s"] < hi[1] and c["s"] + c["d"] > lo[1]:
                yield block(e, s, c["e"], c["s"], c["e"] + c["w"], c["s"] + c["d"]), np.full(e.shape, c["h"])
        for poly, north, south in [*self.planes, *((p, h, h) for p, h in self.terraces)]:
            p0, p1 = poly.min(0), poly.max(0)
            if (p0 < hi).all() and (p1 > lo).all():
                d = np.full(e.shape, np.inf)
                for a, b in zip(poly, np.roll(poly, -1, axis=0)):
                    d = np.minimum(d, seg_dist(a, b, e, s)[0])
                d[inside(poly, e, s)] = 0
                yield d, north + (south - north) * np.clip((s - p0[1]) / (p1[1] - p0[1]), 0, 1)
        if pads:
            for k in self._near(1, e, s):
                x = self.lots[k]
                n, so, ea, we = x["pad"]["margin"]
                u, v = lot_local(x, e, s)
                yield block(u, v, -x["w"] / 2 - we, -x["d"] / 2 - n, x["w"] / 2 + ea, x["d"] / 2 + so), np.full(e.shape, x["pad"]["h"])
            for q, a, b, lv, _ in self.paths:
                if (q.min(0) < hi).all() and (q.max(0) > lo).all():
                    d, t = seg_dist(a, b[:2], e, s)
                    yield np.maximum(d - 1.1, 0), lv + (b[2] - lv) * t

    def verge(self, e, s, g, apron: bool = False, plain=None):
        """Grade soil to meet a paved edge flush. Differences too tall for a bank are left for the recorded wall.
        plain is the ground without its small roughness, so wall or bank does not flicker along an edge."""
        plain = g if plain is None else plain
        if not len(e):
            return g
        total, share, close = np.zeros(e.shape), np.zeros(e.shape), np.full(e.shape, VERGE)
        for d, lev in self._edges(e, s, not apron):
            gap = lev - g
            size = np.abs(gap)
            w = np.clip(((0.62 if apron else 0.98) - np.abs(lev - plain)) / 0.05, 0, 1)
            w = w * w * (3 - 2 * w)
            width = np.clip(0.4 + 3.0 * size, 0.5, 1.2 if apron else VERGE)
            near = np.clip(1 - d / width, 0, 1) ** 2
            b = near / (d + 0.02)
            total += b * w * gap
            share += b
            close = np.minimum(close, d)
        # flush for the first 0.4 m, less where a long bank has to start sooner
        tall = 0 if apron else np.clip((np.abs(total) / np.maximum(share, 1e-9) - 0.25) / 0.35, 0, 1)
        out = total / (share + 0.02 + 0.33 * np.clip((close - 0.35 + 0.25 * tall) / (0.6 + 0.9 * tall), 0, 1))
        if apron:
            _, wall = self.reach(e, s, 2.0)
            u = np.clip((wall - 0.9) / 0.6, 0, 1)
            out = out * u * u * (3 - 2 * u)
        return self.settle(e, s, g + out)

    def settle(self, e, s, g):
        """Lay the soil beside a kerb flush with the paving that is really there, then let it bank away no steeper than SOFT.

        verge weighs every street within reach by its own grade. Where two of them blend, end or turn, that average is not
        the finished level at the kerb. Steps with a wall recorded between the point and its kerb keep their height."""
        out = self.bank(e, s, g)
        d, x, y = self.kerb(e, s)
        near = np.flatnonzero(d < 2.6)
        if not len(near):
            return out
        level, zone = self.surface(x[near], y[near])
        ok = zone >= 3
        near, gap = near[ok & (zone <= 5)], (level - out[near])[ok & (zone <= 5)]
        if not len(near):
            return out
        ease = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
        size = np.abs(gap)
        i = size > SOFT * np.maximum(d[near] - SHELF, 0)
        near, gap, size = near[i], gap[i], size[i]
        if not len(near):
            return out
        p, q, dist = e[near], s[near], d[near]
        _, wall = self.reach(p, q, 3.0)
        # Close to a house the slope takes all the room there is.
        most = np.maximum(SOFT, size / (0.9 * (dist + wall) + 1e-6)) * np.maximum(dist - SHELF, 0)
        hold, out_there = self._clear(p, q, x[near], y[near]), np.clip(dist / 0.4, 0, 1)
        w = ease((hold - 0.08 - 0.27 * out_there) / (0.14 + 0.46 * out_there)) * np.clip((1.7 - size) / 0.4, 0, 1)
        sea, steep, _ = self.coast_near(p, q)                         # over a sea cliff only the kerb strip is ours, the rest is rock
        w = np.where((sea < 14) & (steep > 1.2) & (steep < 40), w * (1 - ease((dist - 0.2) / 0.3)), w)
        for k in self._near(1, p, q):                                 # the way up to a door keeps its own grade
            a, b = self.doors[k]
            w = np.minimum(w, ease((seg_dist(a, b, p, q)[0] - 1.35) / 0.6))
        out[near] += np.sign(gap) * np.maximum(size - most, 0) * w
        return out

    def _clear(self, e, s, x, y):
        """How far the straight way from each point to its kerb stays from masonry. 0 where a wall stands between them."""
        out = np.full(e.shape, 9.0)
        side = lambda px, py, qx, qy, rx, ry: (qx - px) * (ry - py) - (qy - py) * (rx - px)
        for k in self._near(3, e, s):
            a, b = self.masonry[k]
            d = np.minimum(seg_dist(a, b, e, s)[0], seg_dist(a, b, x, y)[0])
            for q in (a, b):
                l2 = np.maximum((x - e) ** 2 + (y - s) ** 2, 1e-12)
                t = np.clip(((q[0] - e) * (x - e) + (q[1] - s) * (y - s)) / l2, 0, 1)
                d = np.minimum(d, np.hypot(q[0] - e - t * (x - e), q[1] - s - t * (y - s)))
            across = (side(a[0], a[1], b[0], b[1], e, s) * side(a[0], a[1], b[0], b[1], x, y) < 0) & \
                     (side(e, s, x, y, a[0], a[1]) * side(e, s, x, y, b[0], b[1]) < 0)
            out = np.minimum(out, np.where(across, 0, d))
        return out

    def bank(self, e, s, g):
        """Turn each low earth step into a slope that meets halfway up, except hard against a house."""
        out = g.copy()
        rows = self._near(5, e, s)
        if not len(rows):
            return out
        best, mid = np.full(e.shape, BANK), np.zeros(e.shape)
        for k in rows:
            a, b = self.low_steps[k]
            d, t = seg_dist(a, b, e, s)
            m = d < best
            best[m], mid[m] = d[m], ((a[2] + a[3]) / 2 + (b[2] + b[3] - a[2] - a[3]) / 2 * t)[m]
        i = np.flatnonzero(best < BANK)
        if len(i):
            _, wall = self.reach(e[i], s[i], 2.0)
            t, u = 1 - best[i] / BANK, np.clip((wall - 0.3) / 0.5, 0, 1)
            out[i] += (mid[i] - g[i]) * t * t * (3 - 2 * t) * u * u * (3 - 2 * u) * np.clip((0.7 - np.abs(mid[i] - g[i])) / 0.2, 0, 1)
        return out

    def kerb(self, e, s):
        """Distance to the nearest edge of the joined paving and the point 3 cm inside that edge."""
        best, x, y = np.full(e.shape, np.inf), np.zeros(e.shape), np.zeros(e.shape)

        def take(d, cx, cy):
            m = d < best
            best[m], x[m], y[m] = d[m], cx[m], cy[m]
        for k in self._near(0, e, s):
            _, r, a, b, _, deck = self.streets[k]
            if deck:
                continue
            d, t = seg_dist(a, b, e, s)
            cx, cy = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            f = (r - 0.03) / np.maximum(d, 1e-6)
            take(np.maximum(d - r, 0), cx + (e - cx) * f, cy + (s - cy) * f)
        for c in self.courts:
            cx = np.clip(e, c["e"] + 0.03, c["e"] + c["w"] - 0.03)
            cy = np.clip(s, c["s"] + 0.03, c["s"] + c["d"] - 0.03)
            take(np.maximum(np.hypot(e - cx, s - cy) - 0.03, 0), cx, cy)
        for poly in [p[0] for p in self.planes] + [p[0] for p in self.terraces]:
            if poly[:, 0].max() < e.min() - 1 or poly[:, 0].min() > e.max() + 1 or poly[:, 1].max() < s.min() - 1 or poly[:, 1].min() > s.max() + 1:
                continue
            for a, b in zip(poly, np.roll(poly, -1, axis=0)):
                d, t = seg_dist(a, b, e, s)
                u = (b - a) / max(math.dist(a, b), 1e-9)
                n = np.array([-u[1], u[0]]) * (0.03 if inside(poly, *((a + b) / 2 + np.array([-u[1], u[0]]) * 0.03)) else -0.03)
                take(d, a[0] + (b[0] - a[0]) * t + n[0], a[1] + (b[1] - a[1]) * t + n[1])
        return best, x, y

    def depth(self, e, s):
        """How far inside the joined paving a point lies, in metres."""
        out = np.zeros(e.shape)
        for k in self._near(0, e, s):
            _, r, a, b, _, _ = self.streets[k]
            out = np.maximum(out, r - seg_dist(a, b, e, s)[0])
        for c in self.courts:
            out = np.maximum(out, np.minimum(np.minimum(e - c["e"], c["e"] + c["w"] - e), np.minimum(s - c["s"], c["s"] + c["d"] - s)))
        for poly in [p[0] for p in self.planes] + [p[0] for p in self.terraces]:
            if poly[:, 0].max() > e.min() and poly[:, 0].min() < e.max() and poly[:, 1].max() > s.min() and poly[:, 1].min() < s.max():
                hit = inside(poly, e, s)
                if hit.any():
                    d = np.min([seg_dist(a, b, e[hit], s[hit])[0] for a, b in zip(poly, np.roll(poly, -1, axis=0))], axis=0)
                    out[hit] = np.maximum(out[hit], d)
        return out

    def reach(self, e, s, far=5.0):
        """Distance outside the nearest walked surface, and outside the nearest building wall. Both stop at `far`."""
        d, wall = np.full(e.shape, far), np.full(e.shape, far)
        if not len(e):
            return d, wall
        lo, hi = (e.min() - far, s.min() - far), (e.max() + far, s.max() + far)
        for _, r, a, b, _, _ in self.streets:
            if max(a[0], b[0]) + r < lo[0] or min(a[0], b[0]) - r > hi[0] or max(a[1], b[1]) + r < lo[1] or min(a[1], b[1]) - r > hi[1]:
                continue
            d = np.minimum(d, seg_dist(a, b, e, s)[0] - r)
        for c in self.courts:
            d = np.minimum(d, np.hypot(np.maximum(np.maximum(c["e"] - e, e - c["e"] - c["w"]), 0),
                                       np.maximum(np.maximum(c["s"] - s, s - c["s"] - c["d"]), 0)))
        for x in self.lots:
            m = (x["w"] + x["d"]) / 2
            if lo[0] - m < x["e"] < hi[0] + m and lo[1] - m < x["s"] < hi[1] + m:
                u, v = lot_local(x, e, s)
                wall = np.minimum(wall, np.hypot(np.maximum(np.abs(u) - x["w"] / 2, 0), np.maximum(np.abs(v) - x["d"] / 2, 0)))
        return np.clip(d, 0, far), wall

    def soil(self, e, s, zone, slope):
        """(gravel, turf) shares of the ground, the rest is bare earth. Feet, trade, slope and the tide decide, not chance."""
        ramp = lambda x, lo, hi: np.clip((x - lo) / (hi - lo), 0, 1) ** 2 * (3 - 2 * np.clip((x - lo) / (hi - lo), 0, 1))
        if not len(e):
            return np.zeros(0), np.zeros(0)
        walk, wall = self.reach(e, s)
        home = np.zeros(e.shape)                                  # 1 around houses with gardens, 0 around shops
        for x in self.lots:
            if e.min() - 30 < x["e"] < e.max() + 30 and s.min() - 30 < x["s"] < s.max() + 30:
                a, b = door_point(x), x["approach"]["to"]
                near = (np.abs(e - x["e"]) < 24) & (np.abs(s - x["s"]) < 24)
                walk[near] = np.minimum(walk[near], np.maximum(seg_dist(a, b, e[near], s[near])[0] - 0.9, 0))
                if x["family"] in ("hillside", "watch"):
                    u, w = lot_local(x, e, s)
                    far = np.hypot(np.maximum(np.abs(u) - x["w"] / 2, 0), np.maximum(np.abs(w) - x["d"] / 2, 0))
                    home = np.maximum(home, 1 - ramp(far, 2.0, 5.0))
        n1, n2, n3 = fbm(e, s, 9, 3, 61), value(e, s, 2.6, 62), value(e, s, 0.9, 63)
        isle = inside(self.rings["island"], e, s)
        worn = walk + 0.9 * n1 + 0.35 * n2 + 0.12 * n3
        turf = np.where(isle, ramp(worn + 0.6 * n1, 1.6, 4.0), ramp(worn, 0.3, 2.3))
        yard = 1 - ramp(wall + 0.7 * n1 + 0.4 * n2, 0.7 - 0.6 * home, 2.7 - 1.3 * home)      # drip lines and work beside walls
        yard = yard * (1 - ramp(slope, 0.3, 0.6))                   # nobody works or stands on a bank, so grass holds it
        turf = turf * (1 - 0.92 * yard) * (1 - ramp(slope + 0.18 * n1, 0.85, 1.35))
        gravel = np.where(isle, 0.85 * ramp(0.30 - n1 + 0.15 * n2, -0.15, 0.6), 0.45 * ramp(0.7 - worn, -0.3, 1.0))
        gravel = gravel + (np.clip(0.8 - 0.55 * home + 0.35 * n1, 0, 1) - gravel) * yard
        paved = (zone >= 3) & (zone <= 5)
        gravel, turf = np.where(paved, 1.0, gravel), np.where(paved, 0.0, turf)
        under = zone == 6
        gravel, turf = np.where(under, 0.0, gravel), np.where(under, 0.0, turf)
        turf = np.clip(turf, 0, 1) * np.where(isle, 0.2, 1.0)       # the trade island is worked ground, not lawn
        return np.clip(gravel, 0, 1) * (1 - turf), turf

    def _sill(self, lot, x, y, g, hit):
        """Keep the bed under a house below the ground outside, so no earth stands in the plane of its wall."""
        u, v = lot_local(lot, x[hit], y[hit])
        du, dv = lot["w"] / 2 - np.abs(u), lot["d"] / 2 - np.abs(v)
        ring = np.flatnonzero(np.minimum(du, dv) < SILL)
        if not len(ring):
            return
        u, v, side = u[ring], v[ring], du[ring] < dv[ring]
        u = np.where(side, np.where(u < 0, -1, 1) * (lot["w"] / 2 + 0.05), u)
        v = np.where(side, v, np.where(v < 0, -1, 1) * (lot["d"] / 2 + 0.05))
        r = math.radians(lot["yaw"])
        out, zone = self.surface(lot["e"] + u * math.cos(r) - v * math.sin(r), lot["s"] + u * math.sin(r) + v * math.cos(r))
        g[hit[ring]] = np.where(zone == 6, g[hit[ring]], np.minimum(g[hit[ring]], out - LIP))

    def surface(self, e, s, sub: bool = False):
        """(height, zone). Zones: 0 water, 1 open ground, 2 pad, 3 street, 4 stair, 5 court or terrace, 6 building."""
        e, s = np.asarray(e, float), np.asarray(s, float)
        shape = e.shape
        e, s = np.atleast_1d(e).ravel(), np.atleast_1d(s).ravel()
        h, zone = np.zeros(e.shape), np.zeros(e.shape, np.int8)
        land = self.land(e, s)
        if (~land).any():
            h[~land] = self.bed(e[~land], s[~land])
        if land.any():
            x, y = e[land], s[land]
            g, z = np.zeros(x.shape), np.ones(x.shape, np.int8)
            todo = np.ones(x.shape, bool)
            cand = self._near(1, x, y)
            local = {}
            for k in cand:                                            # buildings
                lot = self.lots[k]
                m = max(lot["pad"]["margin"])
                r = math.hypot(lot["w"] / 2 + m, lot["d"] / 2 + m)
                box = np.flatnonzero((np.abs(x - lot["e"]) <= r) & (np.abs(y - lot["s"]) <= r))
                if not len(box):
                    continue
                u, v = lot_local(lot, x[box], y[box])
                local[k] = (box, u, v)
                hit = box[(np.abs(u) <= lot["w"] / 2) & (np.abs(v) <= lot["d"] / 2)]
                g[hit], z[hit], todo[hit] = min(lot["pad"]["h"] - 0.02, lot["floor"] - FLOORS) if sub else lot["pad"]["h"], 6, False
                if sub:
                    self._sill(lot, x, y, g, hit)
            for c in self.courts:
                hit = todo & (x >= c["e"]) & (x <= c["e"] + c["w"]) & (y >= c["s"]) & (y <= c["s"] + c["d"])
                hit &= ~self._sunk(x, y, c["h"])
                g[hit], z[hit], todo[hit] = c["h"] - (PAVING if sub else 0), 5, False
            for poly, north, south in self.planes:                    # floors that fall evenly from north to south
                hit = todo & inside(poly, x, y)
                t = (y[hit] - poly[:, 1].min()) / np.ptp(poly[:, 1])
                g[hit], z[hit], todo[hit] = north + (south - north) * t - (PAVING if sub else 0), 5, False
            if todo.any():
                from tools.shuangjin.survey import forks              # it asks this model for the blended street
                on, hs, tread = self._street(x[todo], y[todo])
                hs = np.where(on, forks.split(self, x[todo], y[todo], hs), hs)
                i = np.flatnonzero(todo)[on]
                g[i] = hs[on] - (PAVING if sub else 0)
                z[i] = np.where(tread[on], 4, 3)
                todo[i] = False
            x0, x1, y0, y1 = x.min(), x.max(), y.min(), y.max()
            near = (self.path_hi[:, 0] >= x0) & (self.path_lo[:, 0] <= x1) & (self.path_hi[:, 1] >= y0) & (self.path_lo[:, 1] <= y1)
            for k in np.flatnonzero(near):
                q, a, b, lv, m = self.paths[k]
                hit = todo & inside(q, x, y)
                d = np.hypot(*(b[:2] - a))
                t = np.clip((((x[hit] - a[0]) * (b[0] - a[0]) + (y[hit] - a[1]) * (b[1] - a[1])) / d - m) / max(d - m, .1), 0, 1)
                paved = np.zeros(int(hit.sum()), bool)                 # across a paved terrace the path is part of the paving
                for poly, _ in self.terraces:
                    paved |= inside(poly, x[hit], y[hit])
                g[hit] = lv + (b[2] - lv) * t - (np.where(paved, PAVING, 0) if sub else 0)
                z[hit], todo[hit] = np.where(paved, 5, 2), False
            for poly, lv in self.terraces:
                if todo.any():
                    hit = todo & inside(poly, x, y)
                    g[hit], z[hit], todo[hit] = lv - (PAVING if sub else 0), 5, False
            for k, (box, u, v) in local.items():                       # aprons, first lot wins
                lot = self.lots[k]
                n, so, ea, we = lot["pad"]["margin"]
                ok = (u >= -lot["w"] / 2 - we) & (u <= lot["w"] / 2 + ea) & (v >= -lot["d"] / 2 - n) & (v <= lot["d"] / 2 + so)
                hit = box[ok & todo[box]]
                g[hit], z[hit], todo[hit] = lot["pad"]["h"], 2, False
            yard = z == 2
            if yard.any():
                g[yard] = self.verge(x[yard], y[yard], g[yard], apron=True)
            if todo.any():
                g[todo] = self.open_ground(x[todo], y[todo])
            if sub:
                flat = (z >= 3) & (z <= 5)
                if flat.any():
                    i = np.flatnonzero(flat)
                    i = i[self.depth(x[i], y[i]) < RIM]
                    g[i] += PAVING - LIP
            if sub:                                                   # clear of the cheek walls beside every flight
                for k in self._near(4, x, y):
                    r, a, b, u = self.flights[k]
                    along, run = (x - a[0]) * u[0] + (y - a[1]) * u[1], math.dist(a[:2], b[:2])
                    hit = (np.abs((y - a[1]) * u[0] - (x - a[0]) * u[1]) <= r) & (along >= -FOOT) & (along <= run + HEAD) & (z != 6)
                    g[hit] = np.minimum(g[hit], a[2] + (b[2] - a[2]) * np.clip(along[hit] / run, 0, 1) - TREADS)
                for c in self.shafts:
                    hit = np.hypot(x - c["e"], y - c["s"]) < c["radius"]
                    g[hit] = np.minimum(g[hit], c["floor"])
            h[land], zone[land] = g, z
        return h.reshape(shape), zone.reshape(shape)


@functools.lru_cache(maxsize=1)
def load() -> Ground:
    city = json.loads((SOURCE / "city.json").read_text(encoding="utf-8"))
    with np.load(GRID, allow_pickle=False) as z:
        return Ground(city, {k: z[k] for k in z.files})


def _out(v):
    return float(v) if np.ndim(v) == 0 else v


def height(e, s):
    return _out(load().surface(e, s)[0])


def subgrade(e, s):
    return _out(load().surface(e, s, sub=True)[0])


def zone(e, s):
    return load().surface(e, s)[1]


def soil(e, s):
    """(gravel, turf) shares 0..1 as painted on the terrain, so grass can follow turf."""
    x, y = np.atleast_1d(np.asarray(e, float)).ravel(), np.atleast_1d(np.asarray(s, float)).ravel()
    g = load()
    z, k = g.surface(x, y)
    slope = np.hypot(g.surface(x + .3, y)[0] - z, g.surface(x, y + .3)[0] - z) / .3
    a, b = g.soil(x, y, k, np.minimum(slope, 1.2))
    return (float(a[0]), float(b[0])) if np.ndim(e) == 0 else (a.reshape(np.shape(e)), b.reshape(np.shape(e)))


def on_land(e, s):
    r = load().land(np.atleast_1d(np.asarray(e, float)), np.atleast_1d(np.asarray(s, float)))
    return bool(r[0]) if np.ndim(e) == 0 else r.reshape(np.shape(e))
