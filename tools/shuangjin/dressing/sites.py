"""Outdoor ground as the composer sees it: a room without walls, with streets, approaches, shells and neighbours' works kept clear."""
from __future__ import annotations

import json
import math
from functools import lru_cache

import numpy as np
from scipy import ndimage

from tools.shuangjin.common import frame
from tools.shuangjin.dressing import compose, shells
from tools.shuangjin.dressing.compose import CELL, Room
from tools.shuangjin.dressing.inputs import folder

SLING = (35.9, 226.2, 4.2)                     # the load swings here
OWN = ("dressing_", "rooms_", "lights_", "effects_", "doors", "berths", "nature", "houses", "landmarks")


@lru_cache(1)
def city():
    return frame.load_city()


@lru_cache(1)
def height():
    from tools.shuangjin.survey import ground
    return ground.height


@lru_cache(1)
def segments():
    """(source name, half width, a, b) for every public way."""
    out = []
    for s in city()["streets"]:
        p = np.array(s["points"], float)[:, :2]
        out += [(s["name"], s["width"] / 2, a, b) for a, b in zip(p, p[1:])]
    return out


def seg_dist(e, s, a, b):
    d = b - a
    t = np.clip(((e - a[0]) * d[0] + (s - a[1]) * d[1]) / max(float(d @ d), 1e-9), 0, 1)
    return np.hypot(e - a[0] - t * d[0], s - a[1] - t * d[1])


def street_gap(e, s, skip=()):
    """Distance outside the nearest public clear width, negative inside it."""
    e, s = np.asarray(e, float), np.asarray(s, float)
    out = np.full(np.broadcast(e, s).shape, 99.0)
    x0, x1, y0, y1 = e.min(), e.max(), s.min(), s.max()
    for name, h, a, b in segments():
        if name in skip or min(a[0], b[0]) - 9 > x1 or max(a[0], b[0]) + 9 < x0 or min(a[1], b[1]) - 9 > y1 or max(a[1], b[1]) + 9 < y0:
            continue
        out = np.minimum(out, seg_dist(e, s, a, b) - h)
    return out


@lru_cache(1)
def approaches():
    out = []
    for q in city()["lots"]:
        k = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}[q["door"]]
        half = (q["d"] if k[1] else q["w"]) / 2
        a = np.array(frame.lot_to_plan(q, k[0] * half, k[1] * half))
        out.append((q["id"], q["approach"]["width"] / 2, a, np.array(q["approach"]["to"][:2])))
    return out


def reserved(e, s, tall=True):
    """True where nothing may stand: approaches, probed routes, practice floor, sling sweep, rill, the beacon sightline."""
    e, s = np.asarray(e, float), np.asarray(s, float)
    m = np.zeros(np.broadcast(e, s).shape, bool)
    cx, cy = e.mean(), s.mean()
    for _, h, a, b in approaches():
        if abs(a[0] - cx) < 60 and abs(a[1] - cy) < 60:
            m |= seg_dist(e, s, a, b) < h
    m |= (e > 281.9) & (e < 300.1) & (s > 246.9) & (s < 271.1)
    m |= (e > 260) & (e < 278.6) & (s > 243.5) & (s < 273.2)          # the last turn before the gate: walls, paving, light, nothing else
    m |= (e > 278.5) & (e < 282) & (s > 251.5) & (s < 260.7)              # the walk's open bay, and the look from the court to the round window
    m |= np.hypot(e - SLING[0], s - SLING[1]) < SLING[2]
    p = np.array(city()["rill"]["line"])[:, :2]
    for a, b in zip(p, p[1:]):
        if abs(a[0] - cx) < 40 and abs(a[1] - cy) < 40:
            m |= seg_dist(e, s, a, b) < .75
    from tools.shuangjin.dressing import ways
    m |= ways.inside(e, s)                                                  # every walked and carried route the engine probes
    if tall:
        a, b = np.array([291.0, 259.0]), np.array([151.0, 470.0])
        m |= seg_dist(e, s, a, b) < 4.0
    return m


@lru_cache(1)
def works():
    """Everybody else's free-standing pieces as plan-space oriented boxes (centre e, s, half sizes, yaw, z0, z1, mesh)."""
    man = {}
    for p in folder("Manifest").glob("*.json"):
        if p.stem not in ("Furniture", "Trade", "Street", "Mass", "Houses", "Landmarks"):
            man.update({r["name"]: r for r in json.loads(p.read_text(encoding="utf-8")).get("meshes", [])})
    out = []
    for p in folder("Placements").glob("*.json"):
        nature = p.stem.startswith("nature")
        if p.stem.startswith(OWN) and not nature:
            continue
        for r in json.loads(p.read_text(encoding="utf-8")).get("rows", []):
            m = man.get(r.get("mesh"))
            if not m or r["at"][:2] == [0, 0]:
                continue
            if nature and "Boulder" not in r["mesh"]:                       # trees are not boxes, see wood()
                continue
            e, s, h = frame.plan(*r["at"])
            lo, hi = np.array(m["min"]), np.array(m["max"])
            k = r.get("scale", 1.0)
            k = max(k) if isinstance(k, list) else k
            a = math.radians(r.get("yaw", 0))
            c = (lo + hi) / 2 * k
            out.append((e + c[0] * math.cos(a) + c[1] * math.sin(a), s + c[0] * math.sin(a) - c[1] * math.cos(a), (hi[0] - lo[0]) / 2 * k, (hi[1] - lo[1]) / 2 * k, a, h + lo[2] * k, h + hi[2] * k, r["mesh"]))
    return out


@lru_cache(1)
def trees():
    """[(plan e, s, h, yaw, scale, mesh)] of every tree near the houses, from nature's table."""
    out = []
    for r in json.loads((folder("Placements") / "nature.json").read_text(encoding="utf-8"))["rows"]:
        if r["mesh"].startswith("SM_Tree_"):
            k = r.get("scale", 1.0)
            out.append((*frame.plan(*r["at"]), math.radians(r.get("yaw", 0)), np.array(k if isinstance(k, list) else [k] * 3, float), r["mesh"]))
    return out


@lru_cache(None)
def timber(name):
    """Points no more than 2.5 cm apart over the trunk and limbs of a tree mesh below 7 m. Leaves are left out."""
    from tools.shuangjin.common import cache_data
    m = cache_data.loads((folder("trees") / f"{name}.sjc").read_bytes())
    v = np.vstack(m.v)
    t = np.array([v[[f[0], f[i], f[i + 1]]] for f, k in zip(m.faces, m.fmat) if m.slots[k] in ("Bark", "Bamboo") for i in range(1, len(f) - 1)])
    t = t[t[..., 2].min(1) < 7]
    n = np.clip(np.ceil(np.linalg.norm(t - np.roll(t, 1, 1), axis=2).max(1) / .025), 1, 60).astype(int)
    out = []
    for k in np.unique(n):
        a, b = np.meshgrid(np.arange(k + 1) / k, np.arange(k + 1) / k)
        u, w = a[a + b <= 1.0001], b[a + b <= 1.0001]
        q = t[n == k]
        out.append((q[:, None, 0] * (1 - u - w)[:, None] + q[:, None, 1] * u[:, None] + q[:, None, 2] * w[:, None]).reshape(-1, 3))
    p = np.concatenate(out)
    return p[np.unique(np.round(p / .015).astype(np.int64) @ [1 << 40, 1 << 20, 1], return_index=True)[1]]


def wood(lo, hi):
    """[(tree mesh, plan e, s, points)] of the trunks and limbs that enter a box in plan metres. A trunk leans, its roots flare and a
    bamboo clump has twenty stems, so no box round the root can stand for them."""
    out = []
    for e, s, h, a, k, name in trees():
        if not (lo[0] - 7 < e < hi[0] + 7 and lo[1] - 7 < s < hi[1] + 7):
            continue
        p = timber(name) * k
        x, y = p[:, 0], -p[:, 1]
        q = np.stack([e + x * math.cos(a) - y * math.sin(a), s + x * math.sin(a) + y * math.cos(a), h + p[:, 2]], 1)
        q = q[((q > lo) & (q < hi)).all(1)]
        if len(q):
            out.append((name, e, s, q))
    return out


@lru_cache(None)
def hulls_plan(lot_id):
    """Shell collision in plan metres."""
    m = shells.mesh(lot_id)
    if m is None:
        return []
    q = next(x for x in city()["lots"] if x["id"] == lot_id)
    out = []
    for h in m.hulls:
        e, s = frame.lot_to_plan(q, h[:, 0], -h[:, 1])
        out.append(np.stack([e, s, h[:, 2] + q["floor"]], 1))
    return out


def near_lots(e, s, r):
    return [q for q in city()["lots"] if math.dist((q["e"], q["s"]), (e, s)) < r + math.hypot(q["w"], q["d"]) / 2 + 2]


@lru_cache(None)
def outline(raw):
    """Edge equations of a hull seen from above."""
    from scipy.spatial import ConvexHull, QhullError
    try:
        return ConvexHull(np.frombuffer(raw).reshape(-1, 3)[:, :2]).equations
    except QhullError:
        return None


class Site(Room):
    """rect is local to `lot` (any dict with id, e, s, yaw, floor). keep_streets names ways that may be stood on (a wide court lane)."""

    def __init__(self, lot, sid, rect, rng, purpose="yard", ceiling=3.2, openings=(), keep=(), over=(), avoid=(), streets=.12, lanes=()):
        data = {"id": sid, "storey": 0, "floor": 0.0, "ceiling": ceiling, "rect": list(rect), "purpose": purpose, "openings": list(openings), "runs": [], "lit": True, "keep": list(keep)}
        super().__init__(lot, data, rng)
        n = self.keep.shape
        yy, xx = np.mgrid[0:n[0], 0:n[1]]
        lx, ly = self.rect[0] + (xx + .5) * CELL, self.rect[1] + (yy + .5) * CELL
        self.pe, self.ps = frame.lot_to_plan(lot, lx, ly)
        self.gz = height()(self.pe, self.ps) - lot["floor"]
        self.keep |= (street_gap(self.pe, self.ps, over) < streets) | reserved(self.pe, self.ps)
        for r in lanes:
            self._keep(r)
        ce, cs = float(self.pe.mean()), float(self.ps.mean())
        rad = math.hypot(self.w, self.d) / 2
        base = lot["floor"]
        for q in near_lots(ce, cs, rad):
            for h in hulls_plan(q["id"]):
                self._poly(h, base)
        for e, s, hx, hy, a, z0, z1, name in works():
            if math.dist((e, s), (ce, cs)) > rad + math.hypot(hx, hy) or any(w in name for w in avoid):
                continue
            u = (self.pe - e) * math.cos(a) + (self.ps - s) * math.sin(a)
            v = -(self.pe - e) * math.sin(a) + (self.ps - s) * math.cos(a)
            self._block((np.abs(u) < hx + .05) & (np.abs(v) < hy + .05), z0 - base, z1 - base)
        lo, hi = np.array([self.pe.min(), self.ps.min(), -9]), np.array([self.pe.max(), self.ps.max(), 99])
        a = math.radians(-lot["yaw"])
        for _, _, _, p in wood(lo, hi):
            x, y = p[:, 0] - lot["e"], p[:, 1] - lot["s"]
            i = np.floor((x * math.sin(a) + y * math.cos(a) - self.rect[1]) / CELL).astype(int)
            j = np.floor((x * math.cos(a) - y * math.sin(a) - self.rect[0]) / CELL).astype(int)
            ok = (i >= 0) & (i < n[0]) & (j >= 0) & (j < n[1])
            for z in np.unique(np.floor(p[ok, 2] * 2)):
                m = np.zeros(n, bool)
                q = ok & (np.floor(p[:, 2] * 2) == z)
                m[i[q], j[q]] = True
                self._block(ndimage.binary_dilation(m, iterations=1), z / 2 - base, z / 2 + .5 - base)
        for w in city()["walls"]:
            p = np.array(w["line"])[:, :2]
            for a, b in zip(p, p[1:]):
                self._block(seg_dist(self.pe, self.ps, a, b) < .3, -1, 5)
        from tools.shuangjin.survey import forks, ground
        for w in forks.walls(ground.load()):                            # the low walls where two ways part
            p = np.array(w["line"], float)[:, :2]
            for a, b in zip(p, p[1:]):
                self._block(seg_dist(self.pe, self.ps, a, b) < forks.HALF + .08, -1, 5)
        near = np.array([ce, cs])
        for bank in city()["banks"] + city()["retaining"]:              # stand clear of quay lips, cliffs and garden walls
            p = np.array(bank["line"])[:, :2]
            for a, b in zip(p, p[1:]):
                if min(np.abs(a - near).max(), np.abs(b - near).max()) < rad + 3:
                    self.keep |= seg_dist(self.pe, self.ps, a, b) < (.75 if "kind" in bank else .5)
        for st in city()["stairs"]:                                     # cheeks and handrails
            self.keep |= seg_dist(self.pe, self.ps, np.array(st["from"][:2]), np.array(st["to"][:2])) < st["width"] / 2 + .65
        for sl in blocked_items(self):
            self._block(*sl)
        self.route0 = (9, 9, 9)

    def _block(self, m, z0, z1):
        if m.any():
            g = self.gz[m]
            for i in self._bands(z0 - float(g.min()), z1 - float(np.median(g)), True):
                self.occ[i] |= m

    def _poly(self, h, base):
        lo, hi = h.min(0), h.max(0)
        if hi[2] - base < float(self.gz.min()) + .06 or lo[2] - base > float(self.gz.max()) + self.ceiling:
            return
        m = (self.pe > lo[0] - .05) & (self.pe < hi[0] + .05) & (self.ps > lo[1] - .05) & (self.ps < hi[1] + .05)
        if not m.any():
            return
        eq = outline(h.tobytes())
        if eq is None:
            return
        q = np.stack([self.pe[m], self.ps[m]], 1)
        m2 = m.copy()
        m2[m] = ((q @ eq[:, :2].T + eq[:, 2]) < .06).all(1)
        self._block(m2, lo[2] - base, hi[2] - base)

    def ground(self, e, s):
        p = frame.lot_to_plan(self.lot, np.asarray(e, float), np.asarray(s, float))
        return height()(*p) - self.lot["floor"]

    def near_ground(self, e, s):
        """The same surface from the site's own 10 cm grid: quick, a hand out at a paving edge."""
        i = np.clip(((np.asarray(s) - self.rect[1]) / CELL).astype(int), 0, self.gz.shape[0] - 1)
        j = np.clip(((np.asarray(e) - self.rect[0]) / CELL).astype(int), 0, self.gz.shape[1] - 1)
        return self.gz[i, j]

    def _fits(self, items, clear=0.0):
        z = [it.z for it in items]
        got = self._seat(items, clear, self.near_ground)
        if got is None:
            return None
        for it, q in zip(items, z):
            it.z = q
        return self._seat(items, clear, self.ground)

    def _seat(self, items, clear, ground):
        """Coarse survey fit. The final pass seats each stack against the exported FBX surfaces."""
        dz = [0.0] * len(items)
        for i, it in enumerate(items):
            if it.base is None and it.kind == "floor":
                c = it.corners()
                pts = np.vstack([c, c.mean(0), (c + np.roll(c, 1, 0)) / 2])
                g = ground(pts[:, 0], pts[:, 1])
                size = math.dist(c[0], c[2])
                if np.ptp(g) > (.05 if size < 1 else .075):
                    return None
                dz[i] = float(np.sort(g)[len(g) // 3])
            elif it.base is not None and it.kind != "cord":
                dz[i] = dz[it.base]
        for it, d in zip(items, dz):
            it.z += d
        got = super()._fits(items, clear)
        if got is None:
            for it, d in zip(items, dz):
                it.z -= d
        return got

    def rel(self, it):
        g = float(self.near_ground(it.e, it.s))
        z0, z1 = it.zr()
        return z0 - g, z1 - g

    def _routes(self, extra=None):
        return 0, 0, 0


TAKEN: list = []                               # footprints already placed by other sites, plan space


def blocked_items(site):
    for e, s, r, corners, z0, z1 in TAKEN:
        if abs(e - site.pe.mean()) < 60 and abs(s - site.ps.mean()) < 60:
            m = np.ones(site.pe.shape, bool)
            for a, b in zip(corners, np.roll(corners, -1, 0)):
                m &= (b[0] - a[0]) * (site.ps - a[1]) - (b[1] - a[1]) * (site.pe - a[0]) >= -.05
            if m.any():
                yield m, z0 - site.lot["floor"], z1 - site.lot["floor"]


def remember(site):
    for it in site.items:
        if it.kind in ("cord",) or compose.info(it.prop).get("flat"):
            continue
        c = np.array([frame.lot_to_plan(site.lot, *q) for q in it.corners()])
        u, v = c[1] - c[0], c[2] - c[1]
        if u[0] * v[1] - u[1] * v[0] < 0:
            c = c[::-1]
        z0, z1 = it.zr()
        m = c.mean(0)
        TAKEN.append((m[0], m[1], 0, c, z0 + site.lot["floor"], z1 + site.lot["floor"]))
