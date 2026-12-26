"""Where things grow, and why. python tools/shuangjin/nature/placement.py  ->  Staging/Crossings/Placements/nature.json

Fields are sampled on a half-metre lattice from the survey: zone, height, slope and distance to paving, walls and water.
Every rule draws from its own seeded stream, so adding one kind of plant never moves another.
Use --replant after local survey or paving changes to correct only the affected plants in the existing table. It reads the
staged Streets and Plants meshes, so run it after their export.
"""
from __future__ import annotations

import argparse
import functools
import json
import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import numpy as np  # noqa: E402
from scipy.ndimage import distance_transform_edt, map_coordinates  # noqa: E402
from scipy.spatial import cKDTree  # noqa: E402

from tools.shuangjin.common.frame import CENTRE, STAGE, load_city, lot_to_plan, ue, write_json  # noqa: E402
from tools.shuangjin.nature.geo import CACHE, fbm3, load, noise3, p2, seed_of, smooth  # noqa: E402
from tools.shuangjin.nature.planting import FOOTINGS, LEDGES, MOVED, RESEATED, in_moon_view  # noqa: E402
from tools.shuangjin.nature.memo import ground  # noqa: E402

E0, S0, E1, S1, C = -40.0, -60.0, 520.0, 640.0, 0.5
WATER, OPEN, PAD, STREET, STAIR, COURT, BUILT = range(7)


class Site:
    def __init__(self):
        self.city = load_city()
        g = ground.load()
        self.e, self.s = np.meshgrid(np.arange(E0, E1, C), np.arange(S0, S1, C))
        self.h, self.z = g.surface(self.e, self.s)
        gy, gx = np.gradient(self.h, C)
        self.slope = np.hypot(gx, gy)
        dist = lambda m: distance_transform_edt(~m) * C
        paved = np.isin(self.z, (STREET, STAIR, COURT))
        for c in self.city["crossings"]:
            paved |= self._near_line([p[:2] for p in c["deck"]], c["width"] / 2 + .3)
        for c in self.city["piers"]:
            paved |= self._near_line([p[:2] for p in c["line"]], c["width"] / 2 + .3)
        for c in self.city["covers"]:
            paved |= (self.e > c["e"] - .3) & (self.e < c["e"] + c["w"] + .3) & (self.s > c["s"] - .3) & (self.s < c["s"] + c["d"] + .3)
        self.d_paved = dist(paved)
        self.d_built = dist(self.z == BUILT)
        self.d_water = dist(self.z == WATER)
        self.d_land = dist(self.z != WATER)
        door = np.zeros_like(paved)
        for l in self.city["lots"]:
            de, ds = {"N": (0, -l["d"] / 2), "S": (0, l["d"] / 2), "E": (l["w"] / 2, 0), "W": (-l["w"] / 2, 0)}[l["door"]]
            a = lot_to_plan(l, de, ds)
            to = l.get("approach", {}).get("to") or [l["te"], l["ts"]]
            door |= self._near_line([a, to[:2]], 1.5)
        self.d_door = dist(door)
        self.d_wall = dist(self._lines([w["line"] for w in self.city["walls"]], .3))
        sl = self.city["sightline"]
        self.ray0, self.ray1 = np.array(sl["from"][:2]), np.array(sl["to"][:2])
        self.eye, self.tip, self.clear = sl["eye"], sl["to"][2], sl["clear"]
        from tools.shuangjin.survey.geom import inside
        self.isle = inside(np.array(self.city["water"]["shore"]["island"], float), self.e, self.s)
        self.turf = ground.soil(self.e, self.s)[1]
        self.trees = []
        self.rows = []
        self.count = Counter()

    def _near_line(self, line, r):
        m = np.zeros_like(self.e, bool)
        for a, b in zip(line, line[1:]):
            a, b = np.asarray(a, float), np.asarray(b, float)
            i0, i1 = int((min(a[0], b[0]) - r - E0) / C), int((max(a[0], b[0]) + r - E0) / C) + 2
            j0, j1 = int((min(a[1], b[1]) - r - S0) / C), int((max(a[1], b[1]) + r - S0) / C) + 2
            i0, j0 = max(i0, 0), max(j0, 0)
            e, s = self.e[j0:j1, i0:i1], self.s[j0:j1, i0:i1]
            d = b - a
            t = np.clip(((e - a[0]) * d[0] + (s - a[1]) * d[1]) / max(float(d @ d), 1e-9), 0, 1)
            m[j0:j1, i0:i1] |= np.hypot(e - a[0] - t * d[0], s - a[1] - t * d[1]) <= r
        return m

    def _lines(self, lines, r):
        m = np.zeros_like(self.e, bool)
        for l in lines:
            m |= self._near_line([p[:2] for p in l], r)
        return m

    def at(self, field, e, s, order=1):
        return map_coordinates(field, [(np.atleast_1d(s) - S0) / C, (np.atleast_1d(e) - E0) / C], order=order, mode="nearest")

    def zone(self, e, s):
        """Exact survey zone. The half-metre lattice only proposes."""
        return ground.zone(np.atleast_1d(np.asarray(e, float)), np.atleast_1d(np.asarray(s, float)))

    def ray(self, e, s):
        """Height of the beacon sightline over a point and the distance across it."""
        d = self.ray1 - self.ray0
        L = float(np.hypot(*d))
        x = np.stack([np.atleast_1d(e) - self.ray0[0], np.atleast_1d(s) - self.ray0[1]], 1)
        t = x @ d / L
        across = np.abs(x @ np.array([-d[1], d[0]]) / L)
        inside = (t > -2) & (t < L + 2)
        return np.where(inside, self.eye + (self.tip - self.eye) * t / L, 999.0), np.where(inside, across, 999.0)

    def add(self, mesh, e, s, h, yaw=0.0, scale=1.0, normal=None, **kw):
        x, y, z = ue(e, s, h)
        row = {"mesh": mesh, "at": [round(x, 1), round(y, 1), round(z, 1)], "yaw": round(yaw % 360, 1)}
        if normal is not None:  # lay the plant into the slope, keeping its heading
            nx, ny, nz = normal
            c, si = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            fz = -(c * nx + si * ny) / max(nz, .2)
            ln = math.sqrt(1 + fz * fz)
            fx, fy, fz = c / ln, si / ln, fz / ln
            yz = nx * fy - ny * fx  # z of Z x X, Unreal's left-handed Y axis
            row["yaw"] = round(math.degrees(math.atan2(fy, fx)) % 360, 1)
            row["pitch"] = round(math.degrees(math.asin(max(-1, min(1, fz)))), 1)
            row["roll"] = round(math.degrees(math.atan2(-yz, nz)), 1)
        if np.ndim(scale) or abs(scale - 1) > .004:
            row["scale"] = [round(float(q), 3) for q in scale] if np.ndim(scale) else round(float(scale), 3)
        row.update(kw)
        self.rows.append(row)
        self.count[mesh] += 1

    def normal(self, e, s, r=.6):
        h = ground.height(np.array([e - r, e + r, e, e]), np.array([s, s, s - r, s + r]))
        n = np.array([-(h[1] - h[0]) / (2 * r), -(h[3] - h[2]) / (2 * r), 1.0])
        return n / np.linalg.norm(n)

    def normals(self, e, s, r=.7):
        a = ground.height(np.concatenate([e - r, e + r, e, e]), np.concatenate([s, s, s - r, s + r])).reshape(4, -1)
        n = np.stack([-(a[1] - a[0]) / (2 * r), -(a[3] - a[2]) / (2 * r), np.ones(len(e))], 1)
        return n / np.linalg.norm(n, axis=1, keepdims=True)


CROWN = {}


def crown(mesh):
    if mesh not in CROWN:
        m = load(mesh)
        top = max(float(v[:, 2].max()) for v in m.v)
        CROWN[mesh] = (m.meta.get("crown", 1.0), top)
    return CROWN[mesh]


SPREAD = {}


def spread(mesh):
    """Radius of a plant about its origin, 95th percentile."""
    if mesh not in SPREAD:
        SPREAD[mesh] = float(np.percentile(np.hypot(*np.vstack(load(mesh).v)[:, :2].T), 95))
    return SPREAD[mesh]


def lot_dist(site, e, s):
    best = (1e9, None)
    for l in site.city["lots"]:
        d = math.hypot(l["e"] - e, l["s"] - s) - max(l["w"], l["d"]) / 2
        if d < best[0]:
            best = (d, l)
    return best


def pick(rng, table):
    names, w = zip(*table)
    return names[int(rng.choice(len(names), p=np.array(w) / sum(w)))]


def variant(rng, base, letters):
    return f"{base}_{letters[int(rng.integers(len(letters)))]}"


def plan_trees(site):
    """The 332 drawn positions. Species follows the ground: water, orchard, wind, shade or street."""
    rng = np.random.default_rng(seed_of("plan-trees"))
    for e, s, h, r in site.city["trees"]:
        h = float(ground.height(e, s))
        dw = float(site.at(site.d_water, e, s)[0])
        db = float(site.at(site.d_built, e, s)[0])
        dp = float(site.at(site.d_paved, e, s)[0])
        dl, lot = lot_dist(site, e, s)
        near = lot["district"][:2] if lot and dl < 22 else ""
        island = 40 < e < 222 and 180 < s < 345 and h < 6
        if island:
            kind = "Willow"
        elif s > 405 and e < 262:
            kind = pick(rng, [("Pine", .86), ("Bare", .14)])
        elif near == "D5" or (e > 300 and s < 180 and dl < 30):
            kind = pick(rng, [("Persimmon", .74), ("Bare", .1), ("Bamboo", .08), ("Maple", .08)])
        elif dw < 26 and h < 7.5:
            kind = pick(rng, [("Willow", .6), ("Camphor", .4)])
        elif dw < 34:
            kind = "Camphor"
        elif s < 130 and e < 300:
            kind = pick(rng, [("Camphor", .5), ("Street", .2), ("Maple", .15), ("Bare", .15)])
        elif dl < 14:
            kind = pick(rng, [("Maple", .32), ("Camphor", .28), ("Bamboo", .2), ("Bare", .2)])
        else:
            kind = pick(rng, [("Camphor", .36), ("Maple", .2), ("Bamboo", .1), ("Bare", .1), ("Pine", .24)])
        letters = {"Willow": "ABC", "Pine": "ABC", "Bare": "AB", "Persimmon": "ABC", "Bamboo": "ABC", "Maple": "ABC", "Camphor": "BC", "Street": "AB"}[kind]
        tree(site, rng, f"SM_Tree_{variant(rng, kind, letters)}", e, s, h, r, db, dp, dw)


def tree(site, rng, mesh, e, s, h, r, db, dp, dw=99.0, yaw=None, limit=(.72, 1.18), owner=None):
    cr, top = crown(mesh)
    k = float(np.clip(r / cr * 1.18, *limit)) * rng.uniform(.94, 1.06)
    if db < cr * k * .55:  # keep the crown out of the eaves by staying small, never by moving a drawn tree
        k = max(limit[0] * .8, min(k, (db + 1.6) / (cr * .72)))
    ray, across = (float(a[0]) for a in site.ray(e, s))
    if across < site.clear + cr * k and h + top * k > ray - 1.0:
        k = min(k, max(0, (ray - 1.0 - h)) / top)
        if across < site.clear + 1.5 or k < .45:
            for _ in range(2):
                site.add(variant(rng, "SM_Shrub", "AB"), e + rng.normal() * .5, s + rng.normal() * .5, h - .05, rng.random() * 360, .7, cull=26000)
            return
    top_ok = beacon_halo(site, e, s) - h
    if top_ok < 90 and across - cr * k < 10 and top * k > top_ok:
        k = max(0.0, top_ok / top)
        if k < .45:
            site.add(variant(rng, "SM_Shrub", "AB"), e, s, h - .05, rng.random() * 360, float(np.clip(top_ok / 2.4, .4, .8)), cull=26000)
            return
    if yaw is None:
        yaw = rng.random() * 360
        if dw < 24 and ("Camphor" in mesh or "Willow" in mesh):  # lean for the light over the water
            j, i = int((s - S0) / C), int((e - E0) / C)
            gy, gx = np.gradient(site.d_water[max(j - 6, 0):j + 7, max(i - 6, 0):i + 7])
            yaw = math.degrees(math.atan2(-gy.mean(), -gx.mean())) + rng.normal() * 24
        elif "Pine" in mesh:  # sheared by the onshore wind, leaning inland
            yaw = -20 + rng.normal() * 35
    kw = {"owner": owner} if owner else {}
    site.add(mesh, e, s, h - .06, yaw, k, cull=0, **kw)
    site.trees.append((e, s, h, cr * k, mesh))


def beacon_halo(site, e, s):
    """Highest top allowed near the tower, 2 m under the court sightline carried on past the brazier. 999 elsewhere."""
    d = site.ray1 - site.ray0
    L = float(np.hypot(*d))
    t = float((np.array([e, s]) - site.ray0) @ d) / L
    return site.eye + (site.tip - site.eye) * t / L - 2.0 if L - 110 < t < L + 90 else 999.0


def free_tree(site, rng, mesh, e, s, r, **kw):
    f = lambda a: float(site.at(a, e, s)[0])
    tree(site, rng, mesh, e, s, ground.height(e, s), r, f(site.d_built), f(site.d_paved), f(site.d_water), **kw)


def feature_trees(site):
    """The few that make a view: old camphors leaning from the high bank, willows on the quays, one courtyard tree per house group."""
    rng = np.random.default_rng(seed_of("feature-trees"))
    cand = np.stack([site.e.ravel(), site.s.ravel()], 1)
    f = lambda a: a.ravel()
    ok = (f(site.z) == OPEN) & (f(site.d_built) > 3.2) & (f(site.d_paved) > 1.3) & (f(site.d_door) > 2.5) & (f(site.d_wall) > 1.2)
    have = [np.array([t[0], t[1]]) for t in site.trees]

    def place(mesh, mask, want, gap, r, lift=None, **kw):
        idx = np.flatnonzero(ok & mask)
        rng.shuffle(idx)
        n = 0
        for i in idx:
            if n >= want:
                break
            p = cand[i]
            if have and min(np.hypot(*(p - q)) for q in have) < gap:
                continue
            if site.zone(*p)[0] not in (OPEN, PAD):
                continue
            free_tree(site, rng, mesh() if callable(mesh) else mesh, float(p[0]), float(p[1]), r, **kw)
            have.append(p)
            n += 1
        return n

    e, s = f(site.e), f(site.s)
    bank = (f(site.d_water) > 1.0) & (f(site.d_water) < 5.5) & (f(site.h) > 4.5)
    place("SM_Tree_Camphor_A", bank & (e > 170) & (e < 262) & (s > 150) & (s < 400), 7, 24, 6.6, limit=(.8, 1.05))
    place("SM_Tree_Camphor_A", bank & (e > 60) & (e < 200) & (s > 350) & (s < 420), 3, 26, 6.6, limit=(.8, 1.05))
    place(lambda: variant(rng, "SM_Tree_Camphor", "BC"), bank & (s > 60) & (s < 400), 8, 17, 4.2)
    place(lambda: variant(rng, "SM_Tree_Pine", "AB"), (f(site.d_water) > .8) & (f(site.d_water) < 7) & (f(site.h) > 7) & (e < 300) & (s > 405), 16, 9, 3.6)
    place(lambda: variant(rng, "SM_Tree_Willow", "ABC"), (f(site.d_water) < 9) & (f(site.h) < 5) & (f(site.h) > .8) & (e < 230) & (s < 370), 9, 13, 3.8)
    # orchard rows on the terraces behind the houses
    orchard = (e > 318) & (e < 452) & (s > -12) & (s < 178) & (f(site.slope) < .5) & (f(site.d_built) < 24)
    place(lambda: variant(rng, "SM_Tree_Persimmon", "ABC"), orchard, 46, 6.2, 3.1)
    place(lambda: variant(rng, "SM_Tree_Bamboo", "ABC"), (f(site.d_built) > 3.5) & (f(site.d_built) < 14) & (f(site.h) > 6), 22, 11, 2.4)
    place(lambda: variant(rng, "SM_Tree_Maple", "ABC"), (e > 230) & (f(site.d_paved) < 5) & (f(site.h) > 6), 16, 15, 3.2)
    ok |= (f(site.z) == PAD) & (f(site.d_built) > 1.7) & (f(site.d_door) > 1.6) & (f(site.d_paved) > .7) & (f(site.d_wall) > 1)
    place("SM_Tree_Court_Pruned", (f(site.z) == PAD) & (f(site.h) > 6), 24, 20, 1.6, limit=(.85, 1.15))
    place(lambda: variant(rng, "SM_Tree_Street", "AB"), (f(site.d_paved) < 2.6) & (f(site.h) > 2.5), 24, 17, 1.9)
    # trained fruit on the sunny south walls of the terraces
    n = 0
    for l in site.city["lots"]:
        if l["district"][:2] != "D5" or l["door"] == "S" or rng.random() > .5 or l["w"] < 7:
            continue
        a = lot_to_plan(l, rng.uniform(-.2, .2) * l["w"], l["d"] / 2 + .16)
        if site.at(site.d_door, *a)[0] > 2.6 and site.zone(*a)[0] in (OPEN, PAD) and site.at(site.d_paved, *a)[0] > .5:
            site.add("SM_Tree_Court_Espalier", *a, ground.height(*a) - .04, l["yaw"], .95, owner=l["id"], cull=22000)
            n += 1
    return n


def forest(site):
    """Closed hillside from the last garden to the survey edge, thinning along gullies and rock. Nearer trees branch, distant ones are crowns."""
    rng = np.random.default_rng(seed_of("forest"))
    g = 5.6
    x0, y0, x1, y1 = ground.EXTENT
    e, s = np.meshgrid(np.arange(x0 + 4, x1 - 3, g), np.arange(y0 + 4, y1 - 3, g))
    e = (e + rng.uniform(-.46, .46, e.shape) * g).ravel()
    s = (s + rng.uniform(-.46, .46, s.shape) * g).ravel()
    h = ground.height(e, s)
    z = ground.zone(e, s)
    inner = (e > E0) & (e < E1 - 1) & (s > S0) & (s < S1 - 1)
    dp, db = np.where(inner, site.at(site.d_paved, e, s), 200), np.where(inner, site.at(site.d_built, e, s), 200)
    dw = np.where(inner, site.at(site.d_water, e, s), 40)
    dn = np.minimum(dp, db)
    wood = fbm3(p2(e / 62, s / 62), 3, 7) + .32 * smooth(6, 40, dn) + .35 * smooth(20, 70, h) - .5 * smooth(9, 3, h) - .06
    lowland = (s < 40) & (h < 24)
    keep = (z == OPEN) & (h > 2.6) & (dp > 3.4) & (db > 4.6) & (dw > 1.5) & (wood > np.where(lowland, .22, -.02))
    orchard = (e > 312) & (e < 455) & (s > -14) & (s < 180) & (db < 20)
    keep &= ~orchard | (rng.random(len(e)) < .12)
    keep &= rng.random(len(e)) < np.where(dn < 90, .8, .92)
    ray, across = site.ray(e, s)
    keep &= ~((across < site.clear + 5) & (h + 12.5 > ray - 1))
    halo = np.array([beacon_halo(site, a, b) if abs(a - 151) < 160 and abs(b - 470) < 160 else 999.0 for a, b in zip(e, s)])
    d = site.ray1 - site.ray0
    off = np.abs((e - site.ray0[0]) * -d[1] + (s - site.ray0[1]) * d[0]) / np.hypot(*d)
    keep &= ~((off < 15) & (h + 14.5 > halo))
    if site.trees:
        t = cKDTree(np.array([[q[0], q[1]] for q in site.trees]))
        d, i = t.query(np.stack([e, s], 1))
        keep &= d > np.array([q[3] for q in site.trees])[i] * .75 + 1.4
    idx = np.flatnonzero(keep)
    kind = fbm3(p2(e / 90, s / 90, 4), 2, 8) + rng.normal(size=len(e)) * .16
    for i in idx:
        near = dn[i] < 175
        ridge = h[i] > 55 or (s[i] > 420 and dw[i] < 30)
        if near:
            m = "SM_Forest_Pine" if kind[i] > (.02 if ridge else .3) else "SM_Forest_D" if kind[i] < -.32 else variant(rng, "SM_Forest", "ABC")
            k, sink = rng.uniform(.72, 1.12), .15
        else:
            m = "SM_FarTree_D" if kind[i] > (.02 if ridge else .3) else variant(rng, "SM_FarTree", "ABC")
            k, sink = rng.uniform(.8, 1.35), .5
        site.add(m, e[i], s[i], h[i] - sink, rng.random() * 360, (k, k, k * rng.uniform(.88, 1.15)), cull=0, **({} if near else {"solid": False}))
        if near:
            site.trees.append((e[i], s[i], h[i], 3.4 * k, m))


def scatter(site, rng, n_per_m2, mask, box=(E0, S0, E1, S1)):
    """Points drawn per lattice cell from a density field in plants per square metre."""
    lam = np.where(mask, n_per_m2, 0) * C * C
    inb = (site.e >= box[0]) & (site.e < box[2]) & (site.s >= box[1]) & (site.s < box[3])
    k = rng.poisson(np.where(inb, lam, 0))
    j, i = np.nonzero(k)
    rep = np.repeat(np.arange(len(j)), k[j, i])
    e = site.e[j, i][rep] + rng.uniform(-C / 2, C / 2, len(rep))
    s = site.s[j, i][rep] + rng.uniform(-C / 2, C / 2, len(rep))
    ok = np.isin(site.zone(e, s), (OPEN, PAD))
    return e[ok], s[ok]


def ground_cover(site):
    rng = np.random.default_rng(seed_of("ground-cover"))
    z, dp, db, dd, dw = site.z, site.d_paved, site.d_built, site.d_door, site.d_water
    x, y = site.e, site.s
    damp = fbm3(p2(x / 9, y / 9), 3, 3)
    patch = fbm3(p2(x / 5, y / 5, 2), 3, 4)
    shade = np.zeros_like(x)
    if site.trees:
        t = np.array([(a, b, r) for a, b, _, r, _ in site.trees])
        d, i = cKDTree(t[:, :2]).query(np.stack([x.ravel(), y.ravel()], 1), k=2)
        shade = np.clip(1.15 - (d / np.maximum(t[i, 2], .5)).min(1), 0, 1).reshape(x.shape)
    town = np.minimum(dp, db)
    close = smooth(70, 12, town)            # plant detail falls away from where anyone can stand
    open_ = (z == OPEN) & (dd > .9) & (dp > .25) & (db > .3)
    steep = site.slope

    # Tufts follow the turf the terrain paints. The trade island is trodden bare: growth keeps to wall feet and kerbs.
    sward = smooth(.25, .7, site.turf) * ~site.isle

    def lay(mesh, dens, mask, scale, cull, tilt=True, shadow=False, sink=.03, tall=0.0):
        e, s = scatter(site, rng, dens, mask)
        if not len(e):
            return
        h = ground.height(e, s)
        ray, across = site.ray(e, s)
        ok = ~((across < site.clear) & (h + tall > ray - 1.2)) & (h > .35)
        e, s, h = e[ok], s[ok], h[ok]
        nrm = site.normals(e, s) if tilt and len(e) else None
        for i in range(len(e)):
            if nrm is not None and nrm[i][2] < .5:
                continue
            m = mesh(e[i], s[i]) if callable(mesh) else mesh
            n = None if nrm is None or nrm[i][2] > .995 else nrm[i] * [.85, .85, 1]
            kw = {"cull": cull, "solid": False}
            if not shadow:
                kw["shadow"] = False
            site.add(m, e[i], s[i], h[i] - sink, rng.random() * 360, rng.uniform(*scale), n, **kw)

    v = lambda base, letters: (lambda *_: variant(rng, base, letters))
    # open slopes: a matted sward with taller drifts where it is damp and nobody walks
    lay(v("SM_Grass_Patch", "AB"), .16 * sward * (1 - .75 * shade) * np.clip(.65 + patch, .1, 1.4) * smooth(130, 20, town), open_ & (dp > 1.5) & (db > 1.6), (.7, 1.25), 11000, tall=.8)
    lay(v("SM_Grass_Turf", "AB"), .3 * sward * smooth(34, 10, town) * np.clip(.8 + patch, .2, 1.3) * (1 - .55 * shade), open_ & (dp > 1.15) & (db > 1.2) & (steep < .7), (.7, 1.2), 5500, tall=.2)
    lay(v("SM_Grass_Tall", "AB"), .42 * sward * np.clip(damp + .2, 0, 1) * close * (1 - .6 * shade), open_ & (dp > .7) & (db > .5) & (patch > -.12), (.65, 1.2), 7000, tall=.9)
    lay(v("SM_Grass_Mid", "AB"), .2 * sward * np.clip(.5 + patch, 0, 1) * close, open_, (.6, 1.2), 5500)
    lay(v("SM_Fern", "ABC"), .42 * ~site.isle * np.maximum(sward, shade) * (shade * .9 + .5 * np.clip(damp, 0, 1)) * close * smooth(.06, .5, shade + np.clip(damp, 0, 1) * smooth(.25, .8, steep)), open_, (.6, 1.25), 7000)
    lay(v("SM_Weed_Broad", "AB"), .17 * (.1 + .9 * sward) * close * np.clip(.6 + damp, 0, 1.3), open_ & (town < 9), (.6, 1.3), 4000)
    # wall feet and verges carry the most growth in any town
    foot = (z != BUILT) & (db < .62) & (dd > 1.0) & (dp > .45) & np.isin(z, (OPEN, PAD))
    lay(v("SM_Grass_Mid", "AB"), .7 * (1 - .5 * site.isle) * np.clip(.35 + patch * 1.6, 0, 1), foot, (.45, .95), 4500)
    lay(v("SM_Weed_Broad", "AB"), .6 * np.clip(.3 + damp * 1.6, 0, 1), foot, (.5, 1.1), 3500)
    lay(v("SM_Fern", "AB"), .35 * np.clip(damp * 2.2, 0, 1), foot, (.45, .9), 4500)
    lay(v("SM_Moss", "ABC"), .5 * np.clip(.2 + damp * 2, 0, 1), foot | (open_ & (shade > .4) & (dp < 5)), (.6, 1.5), 3000, sink=.015)
    verge = np.isin(z, (OPEN, PAD)) & (dp > .12) & (dp < 1.1) & (dd > 1.1) & (db > .3)
    lay(v("SM_Grass_Short", "AB"), .8 * np.where(site.isle, 1.5 * (dp < .7), 1) * np.clip(.35 + patch * 1.5, 0, 1), verge, (.7, 1.3), 4000)
    lay(v("SM_Grass_Mid", "AB"), .3 * np.where(site.isle, .9 * (dp < .8), 1) * np.clip(patch * 2.4, 0, 1), verge & (dp > .4), (.55, 1.0), 5000)
    # shrubs: thickets on slopes, singles at the backs of plots
    thick = fbm3(p2(x / 17, y / 17, 9), 3, 12)
    lay(v("SM_Shrub", "ABCD"), .045 * ~site.isle * smooth(-.05, .3, thick) * smooth(150, 30, town) * (1 - .4 * shade), open_ & (dp > 2.4) & (db > 2.2) & (site.d_wall > 1.5) & (dd > 2.5), (.6, 1.15), 26000, tilt=False, shadow=True, tall=2.6, sink=.08)
    lay(v("SM_Shrub", "AB"), .03, open_ & (dp > 1.4) & (db > 1.3) & (db < np.where(site.isle, 2.1, 5)) & (dd > 2.4), (.5, .85), 20000, tilt=False, shadow=True, tall=1.8, sink=.06)
    # leaf fall under crowns, blown into the angles
    lay(v("SM_Litter", "AB"), .24 * shade * close, np.isin(z, (OPEN, PAD)) & (dd > .8) & (dp > .15), (.7, 1.3), 3500, sink=.0)


def edge_growth(site):
    """Weeds and leaf drifts proposed along each paved edge. repair.joints then roots the weeds in the joints really laid."""
    rng = np.random.default_rng(seed_of("edges"))
    for st in site.city["streets"]:
        if st["kind"] == "deck":
            continue
        p = np.array(st["points"], float)
        run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
        for side in (-1, 1):
            for d in np.arange(rng.random() * 1.5, run[-1], 1.15):
                d = min(run[-1] - .01, d + rng.uniform(-.4, .4))
                if d < 0:
                    continue
                q = [np.interp(d, run, p[:, k]) for k in range(3)]
                i = max(0, min(len(p) - 2, int(np.searchsorted(run, d)) - 1))
                t = (p[i + 1, :2] - p[i, :2]) / max(np.hypot(*(p[i + 1, :2] - p[i, :2])), 1e-6)
                off = st["width"] / 2 - rng.uniform(.02, .12)
                e, s = q[0] - t[1] * off * side, q[1] + t[0] * off * side
                if site.zone(e, s)[0] not in (STREET, STAIR) or site.at(site.d_door, e, s)[0] < 1.2:
                    continue
                # an edge that opens on another paved area is a junction, not an edge
                e2, s2 = q[0] - t[1] * (off + .5) * side, q[1] + t[0] * (off + .5) * side
                if site.zone(e2, s2)[0] in (STREET, STAIR, COURT, WATER):
                    continue
                w = float(noise3(np.array([[e * .22, s * .22, 1.0]]), 5)[0])
                yaw = math.degrees(math.atan2(t[1], t[0]))
                h = ground.height(e, s)
                if rng.random() < .42 + .7 * w:
                    m = "SM_Joint_Weed_C" if rng.random() < .3 else variant(rng, "SM_Joint_Weed", "AB")
                    site.add(m, e, s, h - .004, yaw + rng.normal() * 5, rng.uniform(.7, 1.2), cull=2800, shadow=False, solid=False)
                elif rng.random() < .16 + .3 * w:
                    m = "SM_Litter_Drift_A" if rng.random() < .55 else "SM_Litter_B"
                    site.add(m, e, s, h + .002, yaw + rng.normal() * 8, rng.uniform(.5, .95), cull=3500, shadow=False, solid=False)
    # court margins, leaving the practice floor swept
    for c in site.city["courts"]:
        if c["id"] == "Practice":
            continue
        for _ in range(int((c["w"] + c["d"]) * .5)):
            if rng.random() < .5:
                e, s, yaw = c["e"] + rng.random() * c["w"], c["s"] + (.1 if rng.random() < .5 else c["d"] - .1), 0
            else:
                e, s, yaw = c["e"] + (.1 if rng.random() < .5 else c["w"] - .1), c["s"] + rng.random() * c["d"], 90
            de, ds = (0, -.6 if s < c["s"] + 1 else .6) if yaw == 0 else (-.6 if e < c["e"] + 1 else .6, 0)
            if site.zone(e + de, s + ds)[0] in (STREET, STAIR, COURT) or site.at(site.d_door, e, s)[0] < 1.4 or site.zone(e, s)[0] != COURT:
                continue
            site.add(variant(rng, "SM_Joint_Weed", "ABC"), e, s, ground.height(e, s) - .004, yaw, rng.uniform(.7, 1.1), cull=2800, shadow=False, solid=False)


def walls(site):
    """Ferns and grass at wall feet, thickest where the ivy (creeper_bl.py) also grows."""
    rng = np.random.default_rng(seed_of("walls"))
    lines = [(r["line"], .5, 0) for r in site.city["retaining"] if r.get("kind") not in ("bund", "kerb")] \
        + [(w["line"], .28, .24) for w in site.city["walls"] if w["id"] in ("Bank wall", "Sling lane")]
    for L, want, thick in lines:
        p = np.array(L, float)
        if len(p) < 2:
            continue
        run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
        d = rng.random() * 2
        while d < run[-1]:
            q = [np.interp(d, run, p[:, k]) for k in range(4)]
            i = max(0, min(len(p) - 2, int(np.searchsorted(run, d)) - 1))
            t = p[i + 1, :2] - p[i, :2]
            t = t / max(np.hypot(*t), 1e-6)
            tall = q[2] - q[3]
            clump = float(fbm3(np.array([[q[0] / 13, q[1] / 13, 3.0]]), 2, 9)[0])
            gap = rng.uniform(1.0, 2.4)
            out = np.array([t[1], -t[0]])          # low side is on the left walking the line
            foot = thick + .05 + .03 * tall
            e, s = q[0] + out[0] * (thick + .09), q[1] + out[1] * (thick + .09)
            fe, fs = q[0] + out[0] * (foot + .3), q[1] + out[1] * (foot + .3)
            d += gap
            if tall < .75 or clump < .16 - want * .4 or rng.random() > .72:
                continue
            if site.at(site.d_door, e, s)[0] < 1.6 or site.at(site.d_built, e, s)[0] < .5:
                continue
            fz = site.zone(fe, fs)[0]
            up = site.zone(q[0] - out[0] * .7, q[1] - out[1] * .7)[0]
            if STAIR in (fz, up) or site.zone(q[0] + out[0] * 1.2, q[1] + out[1] * 1.2)[0] == STAIR:
                continue
            if fz in (OPEN, PAD) and rng.random() < .7:
                fe += rng.normal() * .3
                m = variant(rng, "SM_Fern", "AB") if rng.random() < .6 else variant(rng, "SM_Grass_Mid", "AB")
                if site.zone(fe, fs)[0] in (OPEN, PAD):
                    site.add(m, fe, fs, ground.height(fe, fs) - .03, rng.random() * 360, rng.uniform(.6, 1.05), cull=6000, shadow=False, solid=False)


def shore(site):
    """Reeds on soft ground at the tide line, weed skirts on masonry, blocks and boulders under the cliffs."""
    rng = np.random.default_rng(seed_of("shore"))
    skiff = np.array(site.city["water"]["skiff"], float)
    keepout = [np.array(p["line"], float)[:, :2] for p in site.city["piers"]] + [np.array(c["deck"], float)[:, :2] for c in site.city["crossings"]]

    def blocked(e, s, r):
        for line, m in [(skiff, 9.0)] + [(k, 5.0) for k in keepout]:
            for a, b in zip(line, line[1:]):
                d = b - a
                t = np.clip(((e - a[0]) * d[0] + (s - a[1]) * d[1]) / max(float(d @ d), 1e-9), 0, 1)
                if math.hypot(e - a[0] - t * d[0], s - a[1] - t * d[1]) < m + r:
                    return True
        return any(math.hypot(e - k["at"][0], s - k["at"][1]) < 7 for k in berths)

    path = STAGE / "Placements/berths.json"
    berths = []
    if path.is_file():
        for r in json.loads(path.read_text(encoding="utf-8")).get("rows", []):
            if "at" in r:
                berths.append({"at": (r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1])})
    for b in site.city["banks"]:
        p = np.array(b["line"], float)
        run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
        step = {"quay": 1.5, "cliff": 3.2, "slope": 1.5, "flat": 1.3, "landing": 1.6}[b["kind"]]
        for d in np.arange(.8, run[-1] - .8, step):
            d += rng.uniform(-.4, .4)
            q = [np.interp(d, run, p[:, k]) for k in range(4)]
            if not (-200 < q[0] < 640 and -210 < q[1] < 760):
                continue
            i = max(0, min(len(p) - 2, int(np.searchsorted(run, d)) - 1))
            t = p[i + 1, :2] - p[i, :2]
            t = t / max(np.hypot(*t), 1e-6)
            out = np.array([t[1], -t[0]])
            yaw = math.degrees(math.atan2(out[1], out[0])) - 90
            w = float(fbm3(np.array([[q[0] / 16, q[1] / 16, 8.0]]), 3, 14)[0])
            near = 0 < q[0] < 460 and -20 < q[1] < 600
            if b["kind"] in ("quay", "landing"):
                if rng.random() < .8:
                    a, z = variant(rng, "SM_Algae_Skirt", "AB"), rng.uniform(-.06, .04)
                    site.add(a, q[0] + out[0] * .03, q[1] + out[1] * .03, z, yaw, (rng.uniform(.9, 1.25), 1, rng.uniform(.8, 1.15)), cull=6000, shadow=False, solid=False)
                if rng.random() < .1 + .25 * max(w, 0):
                    r = rng.uniform(.6, 1.3)
                    e, s = q[0] + out[0] * r, q[1] + out[1] * r
                    if not blocked(e, s, 1.5):
                        site.add(variant(rng, "SM_Riprap", "AB"), e, s, -.35, yaw, rng.uniform(.7, 1.0), cull=30000)
            elif b["kind"] == "cliff":
                if rng.random() < .62:
                    r = rng.uniform(.3, 2.6)
                    e, s = q[0] + out[0] * r, q[1] + out[1] * r
                    big = rng.random()
                    m = "SM_TidalRock_C" if big > .8 else variant(rng, "SM_TidalRock", "AB") if big > .35 else "SM_TidalRock_D"
                    if not blocked(e, s, 2.5):
                        k = rng.uniform(.75, 1.5)
                        site.add(m, e, s, rng.uniform(-.35, .1), rng.random() * 360, (k, k, k * rng.uniform(.8, 1.25)), cull=60000)
                # climb the face: the survey ground is a steep slope, so step inland and dress ledges and crest
                last = 0.0
                for x in np.arange(.4, 11, .55):
                    e, s = q[0] - out[0] * x, q[1] - out[1] * x
                    h = float(ground.height(e, s))
                    if site.zone(e, s)[0] not in (OPEN, WATER) or h < 1.6:
                        last = h
                        continue
                    crest = h > q[2] - .7 or (h - last < .35 and h > .5 * q[2])
                    last = h
                    ray, across = (float(a[0]) for a in site.ray(e, s))
                    room = 9.0 if across > site.clear + 1.2 else ray - h - 1.2
                    if crest:
                        if rng.random() < .62:
                            m = pick(rng, [("SM_Shrub_B", .26), ("SM_Shrub_A", .14), ("SM_Fern_C", .2), ("SM_Grass_Tall_B", .2)])
                            k = rng.uniform(.7, 1.1)
                            if crown(m)[1] * k < room:
                                site.add(m, e, s, h - .03, rng.random() * 360, k, cull=16000, solid=False)
                        break
                    if rng.random() < .11:
                        m = pick(rng, [("SM_Fern_A", .3), ("SM_Fern_C", .2), ("SM_Shrub_B", .18), ("SM_Grass_Tall_A", .12)])
                        k = rng.uniform(.55, .95)
                        if crown(m)[1] * k < room:
                            site.add(m, e + out[0] * .6, s + out[1] * .6, h + .1, rng.random() * 360, k, cull=14000, shadow="Shrub" in m, solid=False)
                if q[2] > 13 and rng.random() < .16:  # pillars leaning on the high headland
                    e, s = q[0] - out[0] * .6, q[1] - out[1] * .6
                    k = rng.uniform(1.0, 1.5)
                    site.add("SM_Cliff_C", e, s, -.8, yaw + rng.normal() * 12, (k * 1.15, k, k * rng.uniform(1.0, 1.35)), cull=0)
                if rng.random() < .1 and q[2] > 4:  # a great block standing out of the face at the water
                    e, s = q[0] + out[0] * .4, q[1] + out[1] * .4
                    if not blocked(e, s, 3.5):
                        k = min(1.1, q[2] / 7.5)
                        site.add("SM_Cliff_E", e, s, -.3, yaw + rng.normal() * 14, (k, k, k * rng.uniform(.85, 1.15)), cull=0)
            else:
                if not near and rng.random() < .5:
                    continue
                for _ in range(3 if w > .1 else 1):
                    r = rng.normal() * 1.4 - .2
                    e, s = q[0] + out[0] * r + rng.normal() * .5, q[1] + out[1] * r + rng.normal() * .5
                    h = float(ground.height(e, s))
                    if not -.55 < h < .9 or blocked(e, s, .5) or w < -.22:
                        continue
                    m = variant(rng, "SM_Reed", "ABC") if w > -.02 else variant(rng, "SM_Rush", "AB")
                    site.add(m, e, s, h - .05, rng.random() * 360, rng.uniform(.7, 1.15), cull=14000, solid=False)
                if rng.random() < .16:
                    e, s = q[0] + out[0] * rng.uniform(-.8, 1.6), q[1] + out[1] * rng.uniform(-.8, 1.6)
                    if not blocked(e, s, 1.5):
                        site.add(variant(rng, "SM_TidalRock", "ABD"), e, s, float(ground.height(e, s)) + .1, rng.random() * 360, rng.uniform(.5, 1.0), cull=30000)


def rocks(site):
    """Outcrops where the hill is steepest, with their own fallen blocks and scree below."""
    rng = np.random.default_rng(seed_of("rocks"))
    ok = (site.z == OPEN) & (site.d_paved > 5.5) & (site.d_built > 6) & (site.d_door > 5) & (site.slope > .55) & (site.d_water > 14) & (site.d_wall > 14)
    j, i = np.nonzero(ok)
    order = rng.permutation(len(j))
    done = []
    for k in order:
        e, s = float(site.e[j[k], i[k]]), float(site.s[j[k], i[k]])
        if done and min(math.hypot(e - a, s - b) for a, b in done) < 15 + 14 * (fbm3(np.array([[e / 60, s / 60, 5.0]]), 2, 6)[0] < 0):
            continue
        h = float(ground.height(e, s))
        ray, across = (float(a[0]) for a in site.ray(e, s))
        if across < site.clear + 5 and h + 5 > ray:
            continue
        n = site.normal(e, s, 1.6)
        yaw = math.degrees(math.atan2(n[1], n[0])) - 90
        m = pick(rng, [("SM_Cliff_D", .45), ("SM_Cliff_B", .25), ("SM_Cliff_A", .2), ("SM_Boulder_D", .1)])
        q = rng.uniform(.5, .85)
        site.add(m, e, s, h - .55, yaw + rng.normal() * 15, (q, q, q * rng.uniform(.75, 1.05)), cull=0)
        done.append((e, s))
        for _ in range(int(rng.integers(2, 6))):
            r = rng.uniform(1.8, 5.5)
            a = math.atan2(n[1], n[0]) + rng.normal() * .6
            fe, fs = e + math.cos(a) * r, s + math.sin(a) * r
            if site.zone(fe, fs)[0] == OPEN and site.at(site.d_paved, fe, fs)[0] > 1.2 and site.at(site.d_built, fe, fs)[0] > 1:
                b = variant(rng, "SM_Boulder", "BCF") if rng.random() < .7 else variant(rng, "SM_Scree", "AB")
                site.add(b, fe, fs, float(ground.height(fe, fs)) - .06, rng.random() * 360, rng.uniform(.6, 1.2), cull=16000)
        if len(done) > 130:
            break


def gardens(site):
    """Kitchen rows on level plot ground behind houses, squared to the house, reached from a wall or a path."""
    rng = np.random.default_rng(seed_of("gardens"))
    used = []
    for l in site.city["lots"]:
        want = {"D5": 3, "D4": 1, "D6": 1, "D3": 1}.get(l["district"][:2], 0)
        if not want or l["family"] in ("landmark", "shed", "gallery") or rng.random() > (.95 if want > 1 else .4):
            continue
        spots = []
        for side, (u, v, a) in {"N": (0, -1, 0), "S": (0, 1, 0), "E": (1, 0, 90), "W": (-1, 0, 90)}.items():
            if side == l["door"]:
                continue
            half = l["d"] / 2 if u == 0 else l["w"] / 2
            for out in np.arange(1.4, 8.0, .5):
                for along in (-3.2, 0, 3.2):
                    p = lot_to_plan(l, u * (half + out) + (along if u == 0 else 0), v * (half + out) + (along if u else 0))
                    r = math.radians(l["yaw"] + a)
                    c = np.array([[x * math.cos(r) - y * math.sin(r), x * math.sin(r) + y * math.cos(r)] for x in (-1.6, -.8, 0, .8, 1.6) for y in (-.45, 0, .45)]) + p
                    z = site.zone(c[:, 0], c[:, 1])
                    if not np.isin(z, (OPEN, PAD)).all() or (site.at(site.d_paved, c[:, 0], c[:, 1]) < .5).any() or (site.at(site.d_built, c[:, 0], c[:, 1]) < .5).any() \
                            or (site.at(site.d_door, c[:, 0], c[:, 1]) < .7).any():
                        continue
                    h = ground.height(c[:, 0], c[:, 1])
                    if h.max() - h.min() > .3:
                        continue
                    spots.append((out + abs(along) * .1, p, l["yaw"] + a, float(h.mean())))
        n = 0
        for _, p, yaw, h in sorted(spots, key=lambda q: q[0]):
            if n >= want + int(rng.integers(0, 2)):
                break
            if any(abs((p[0] - a) * math.cos(math.radians(y)) + (p[1] - b) * math.sin(math.radians(y))) < 3.1 and
                   abs(-(p[0] - a) * math.sin(math.radians(y)) + (p[1] - b) * math.cos(math.radians(y))) < .98 for a, b, y in used if math.hypot(p[0] - a, p[1] - b) < 5):
                continue
            if any(math.hypot(p[0] - t[0], p[1] - t[1]) < 1.2 for t in site.trees):
                continue
            m = pick(rng, [("SM_Garden_Cabbage", .36), ("SM_Garden_Beans", .26), ("SM_Garden_Leek", .2), ("SM_Garden_Mixed", .18)])
            site.add(m, p[0], p[1], h, yaw, 1.0, owner=l["id"], cull=12000, solid=False)
            used.append((p[0], p[1], yaw))
            n += 1
    site.beds = used


def pots(site):
    """Two or three kept plants beside some doors, against the wall and clear of the swing."""
    rng = np.random.default_rng(seed_of("pots"))
    for l in site.city["lots"]:
        if l["family"] in ("landmark", "shed") or rng.random() > .42:
            continue
        side = 1 if rng.random() < .5 else -1
        if any(l["joined"].values()) and rng.random() < .5:
            continue
        w = l["w"] if l["door"] in "NS" else l["d"]
        half = l["d"] / 2 if l["door"] in "NS" else l["w"] / 2
        x = side * min(w / 2 - .5, rng.uniform(1.75, 2.4))
        for k in range(int(rng.integers(1, 4))):
            u, v = x + side * k * .48, half + .34 + rng.uniform(0, .08)
            if abs(u) > w / 2 - .3:
                break
            de, ds = {"N": (-u, -v), "S": (u, v), "E": (v, -u), "W": (-v, u)}[l["door"]]
            e, s = lot_to_plan(l, de, ds)
            if site.zone(e, s)[0] not in (PAD, OPEN) or site.at(site.d_paved, e, s)[0] < .3:
                continue
            face = {"N": 180, "S": 0, "E": -90, "W": 90}[l["door"]]
            m = pick(rng, [("SM_Pot_Shrub", .4), ("SM_Pot_Orchid", .35), ("SM_Pot_Herbs", .25)])
            site.add(m, e, s, float(ground.height(e, s)), l["yaw"] + face + rng.normal() * 6, rng.uniform(.85, 1.1), owner=l["id"], cull=6000)


def ledges(site):
    """Growth in the bank wall ledges, spilling a hand's width over the lane, and over the bastion copings at the water."""
    rng = np.random.default_rng(seed_of("ledges"))
    along, out = np.array([.555, -.832]), np.array([-.832, -.555])
    yaw = math.degrees(math.atan2(out[1], out[0])) - 90
    for e0, s0, z in LEDGES:
        full = rng.uniform(.55, 1)
        for a in np.arange(-3.45, 3.46, .36):
            if rng.random() > full:
                continue
            a += rng.uniform(-.12, .12)
            b = rng.uniform(-.24, .2)
            m = pick(rng, [("SM_Fern_B", .3), ("SM_Fern_A", .16), ("SM_Grass_Mid_A", .2), ("SM_Grass_Short_A", .14), ("SM_Weed_Broad_B", .12), ("SM_Moss_B", .08)])
            site.add(m, e0 + along[0] * a + out[0] * b, s0 + along[1] * a + out[1] * b, z + .02, rng.random() * 360, rng.uniform(.45, .8), cull=6000, shadow=False, solid=False, kept=True)
    for bid, s0, s1, top in FOOTINGS:
        p = np.array(next(b["line"] for b in site.city["banks"] if b["id"] == bid), float)
        run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
        for d in np.arange(0, run[-1], .9):
            q = np.array([np.interp(d, run, p[:, k]) for k in range(2)])
            if q[0] < 160 or not s0 + 2.6 < q[1] < s1 - 2.6 or rng.random() > .6:
                continue
            i = max(0, min(len(p) - 2, int(np.searchsorted(run, d)) - 1))
            t = p[i + 1, :2] - p[i, :2]
            t = t / max(np.hypot(*t), 1e-6)
            o = np.array([t[1], -t[0]])
            if rng.random() < .6:
                site.add(variant(rng, "SM_Fern", "AB"), *(q - o * 1.15), top + .02, rng.random() * 360, rng.uniform(.6, 1), cull=6000, shadow=False, solid=False, kept=True)


def rill(site):
    """Damp fringe along the orchard rill."""
    rng = np.random.default_rng(seed_of("rill"))
    r = site.city["rill"]
    p = np.array(r["line"], float)
    run = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p[:, :2], axis=0).T))])
    for d in np.arange(0, run[-1], .42):
        q = [np.interp(d, run, p[:, k]) for k in range(3)]
        i = max(0, min(len(p) - 2, int(np.searchsorted(run, d)) - 1))
        t = p[i + 1, :2] - p[i, :2]
        t = t / max(np.hypot(*t), 1e-6)
        side = rng.choice([-1, 1])
        off = r["width"] / 2 + .22 + abs(rng.normal()) * .3
        e, s = q[0] - t[1] * off * side, q[1] + t[0] * off * side
        if site.zone(e, s)[0] not in (OPEN, PAD) or site.at(site.d_door, e, s)[0] < .8:
            continue
        m = pick(rng, [("SM_Fern_A", .2), ("SM_Fern_B", .2), ("SM_Weed_Broad_A", .2), ("SM_Moss_A", .15), ("SM_Grass_Mid_A", .15), ("SM_Rush_B", .1)])
        site.add(m, e, s, float(ground.height(e, s)) - .02, rng.random() * 360, rng.uniform(.5, 1.0), cull=5000, shadow=False, solid=False)


def in_place(site):
    for p in sorted(CACHE.glob("SM_*.sjc")):
        meta = load(p.stem).meta
        if meta.get("inPlace"):
            kw = {"cull": 0}
            if meta.get("vista"):
                kw.update(shadow=False, solid=False)
            if meta.get("night"):
                kw["night"] = True
            if meta.get("at"):       # modelled about its own cell, in Blender metres
                x, y, z = meta["at"]
                kw.update(cull=18000, solid=False)
                site.rows.append({"mesh": p.stem, "at": [round(x * 100, 1), round(-y * 100, 1), round(z * 100, 1)], "yaw": 0, **kw})
            else:
                site.rows.append({"mesh": p.stem, "at": [0, 0, 0], "yaw": 0, **kw})
            site.count[p.stem] += 1


def vista(site):
    """Sails on the reaches and closed crowns on the first hills beyond the survey."""
    rng = np.random.default_rng(seed_of("sails"))
    for m, e, s, yaw, k in (("A", -330, 520, 35, 1.0), ("B", -210, 330, 205, 1.0), ("C", -560, 250, 80, 1.0), ("A", -760, 640, 150, 1.05), ("B", -480, 80, 20, 1.0),
                            ("A", -1150, 980, 60, 1.1), ("C", -300, 860, 285, 1.0), ("B", 60, 980, 190, 1.0), ("A", -1500, 40, 95, 1.1), ("A", 170, 1500, 230, 1.1), ("B", -120, 1120, 330, 1.1)):
        b = np.array([math.cos(math.radians(yaw)), math.sin(math.radians(yaw))])
        site.add(f"SM_Vista_Junk_{m}", e, s, -.05, yaw, k, cull=0, solid=False)
    site.rows += far_crowns()
    site.count.update(r["mesh"] for r in site.rows if r["mesh"].startswith("SM_FarTree"))


def far_crowns(high=False):
    """Closed crowns on the first hills. The slopes only a high camera sees draw from a stream of their own, so opening the
    view there moved no crown that was already placed. high returns those alone."""
    f = CACHE.parent / "polar.npz"
    if not f.is_file():
        return []
    d = np.load(f)
    wood = (d["forest"] > .35) & (d["R"] < 1350)
    first = [] if high else _crowns(d, wood & d["town"], "far-crowns")
    return first + _crowns(d, wood & d["see"] & ~d["town"], "far-crowns-high")


def _crowns(d, pick_, seed):
    from tools.shuangjin.nature.vista import Land, beacon_ridges
    r = np.random.default_rng(seed_of(seed))
    E, S = d["E"], d["S"]
    area = np.abs(np.gradient(d["R"], axis=0)) * d["R"] * 2 * math.pi / E.shape[1]
    n = r.poisson(np.where(pick_, area / 88.0, 0))
    j, i = np.nonzero(n)
    rep = np.repeat(np.arange(len(j)), n[j, i])
    a = r.random(len(rep)) - .5
    b = r.random(len(rep)) - .5
    dr, dt = np.gradient(d["R"], axis=0)[j, i][rep], 2 * math.pi / E.shape[1]
    R = d["R"][j, i][rep] + a * dr
    th = np.arctan2(S[j, i][rep] - CENTRE[1], E[j, i][rep] - CENTRE[0]) + b * dt
    e, s = CENTRE[0] + R * np.cos(th), CENTRE[1] + R * np.sin(th)
    x0, y0, x1, y1 = ground.EXTENT
    out = (e < x0 - 2) | (e > x1 + 2) | (s < y0 - 2) | (s > y1 + 2)
    e, s = e[out], s[out]
    quiet = beacon_ridges(e, s)[1] > 0
    e, s = e[~quiet], s[~quiet]
    h = Land().height(e, s, detail=False)[0]
    rows = []
    for k in range(len(e)):
        q = r.uniform(.95, 1.55)
        mesh, yaw = variant(r, "SM_FarTree", "ABCD"), r.random() * 360
        x, y, z = ue(e[k], s[k], h[k] - .6)
        rows.append({"mesh": mesh, "at": [round(float(x), 1), round(float(y), 1), round(float(z), 1)], "yaw": round(yaw, 1),
                     "scale": [round(q, 3), round(q, 3), round(q * r.uniform(.85, 1.15), 3)], "cull": 0, "solid": False, "shadow": False})
    return rows


def small_pad(r):
    """How far a small plant must stand off a prop, in metres. Below zero, flat things may lie under it."""
    m, k = r["mesh"], r.get("scale", 1)
    k = k[0] if isinstance(k, list) else k
    if m.startswith(("SM_Litter", "SM_Moss")):
        return -1.0
    if m.startswith(("SM_Shrub", "SM_Garden")):
        return .7 * spread(m) * k
    return .22 if m.startswith("SM_Pot") else .5 * spread(m) * k


@functools.lru_cache(1)
def prop_boxes():
    """Every outdoor prop as (x, y, z, cos, sin, x0, x1, y0, y1, z0, z1) in metres about the city centre."""
    man = {}
    for f in (STAGE / "Manifest").glob("*.json"):
        if f.stem in ("Furniture", "Trade", "Street"):
            man.update({r["name"]: r for r in json.loads(f.read_text(encoding="utf-8"))["meshes"]})
    out = []
    for f in sorted((STAGE / "Placements").glob("dressing_*.json")):
        for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
            q = man.get(r["mesh"])
            if q is None:
                continue
            k = r.get("scale", 1)
            kx, ky, kz = k if isinstance(k, list) else (k, k, k)
            yaw = math.radians(r.get("yaw", 0))
            out.append((*(v / 100 for v in r["at"]), math.cos(yaw), math.sin(yaw), q["min"][0] * kx, q["max"][0] * kx,
                        -q["max"][1] * ky, -q["min"][1] * ky, q["min"][2] * kz, q["max"][2] * kz))   # Unreal y runs south
    return out


def in_props(e, s, h, pad):
    """True where a plant at plan (e, s), height h, would stand in an outdoor prop. Boxes come from the manifests."""
    x, y = e - CENTRE[0], s - CENTRE[1]
    tree = cKDTree(np.stack([x, y], 1))
    hit = np.zeros(len(e), bool)
    for px, py, pz, c, n, x0, x1, y0, y1, z0, z1 in prop_boxes():
        i = np.array(tree.query_ball_point([px, py], math.hypot(max(-x0, x1), max(-y0, y1)) + 2.5), int)
        if not len(i):
            continue
        dx, dy = x[i] - px, y[i] - py
        u, v = dx * c + dy * n, -dx * n + dy * c
        level = (pz + z0 < h[i] + 1.5) & (pz + z1 > h[i] + .03)   # not hung overhead, not a flat mat
        m = pad[i]
        hit[i] |= (m >= 0) & level & (u > x0 - m) & (u < x1 + m) & (v > y0 - m) & (v < y1 + m)
    return hit


def in_channel(rows):
    """Rows whose roots or leaves would stand in the orchard rill or the village well (footprint from verify_bl.py)."""
    pts = np.load(CACHE.parent / "keepout.npy")
    d = cKDTree(pts).query(np.array([[r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1]] for r in rows]))[0]
    flat = lambda r: r["mesh"].startswith(("SM_Litter", "SM_Moss", "SM_Joint"))
    size = lambda r: r["scale"][0] if isinstance(r.get("scale", 1), list) else r.get("scale", 1)
    return np.array([a < (.12 if r["mesh"].startswith(("SM_Tree", "SM_Forest", "SM_FarTree")) else .1 + (.25 if flat(r) else .45) * spread(r["mesh"]) * size(r))
                     for a, r in zip(d, rows)]) & (d < 3)


def moon(r):
    k = r.get("scale", 1)
    kx, kz = (k[0], k[2]) if isinstance(k, list) else (k, k)
    return bool(in_moon_view(r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1], r["at"][2] / 100 + crown(r["mesh"])[1] * kz, spread(r["mesh"]) * kx))


def settle(rows, city):
    """Last look at every small plant: nothing on paving or floors, nothing off the ground."""
    small = ("SM_Grass", "SM_Fern", "SM_Weed", "SM_Moss", "SM_Shrub", "SM_Garden", "SM_Pot", "SM_Litter_A", "SM_Litter_B")
    idx = [i for i, r in enumerate(rows) if r["mesh"].startswith(small)]
    e = np.array([rows[i]["at"][0] / 100 + CENTRE[0] for i in idx])
    s = np.array([rows[i]["at"][1] / 100 + CENTRE[1] for i in idx])
    h = np.array([rows[i]["at"][2] / 100 for i in idx])
    z, g = ground.load().surface(e, s)[::-1]
    paving = np.isin(z, (STREET, STAIR, COURT)) & np.array([not rows[i]["mesh"].startswith("SM_Litter") for i in idx])
    cliff = cKDTree(np.array([p[:2] for b in city["banks"] if b["kind"] == "cliff" for p in b["line"]])).query(np.stack([e, s], 1))[0] < 14
    bad = paving | (z == BUILT) | ((np.abs(h - g) > .4) & ~cliff)
    # props win over plants, over their whole footprint
    pad = np.array([small_pad(rows[i]) for i in idx])
    bad |= in_props(e, s, h, pad)
    shrub = np.array([rows[i]["mesh"].startswith("SM_Shrub") for i in idx])
    for j in np.flatnonzero(shrub & ~bad):
        r = rows[idx[j]]
        k = r.get("scale", 1)
        wide = spread(r["mesh"])
        a = np.linspace(0, 2 * math.pi, 16, endpoint=False)
        for q in (1.0, .8, .62, .48):
            z_ = ground.zone(e[j] + np.cos(a) * wide * k * q * .82, s[j] + np.sin(a) * wide * k * q * .82)
            if not np.isin(z_, (STREET, STAIR, COURT, BUILT)).any():
                r["scale"] = round(float(k * q), 3)
                break
        else:
            bad[j] = True
    drop = {i for i, b in zip(idx, bad) if b and not rows[i].pop("kept", False)}
    for r in rows:
        r.pop("kept", None)
    return [r for i, r in enumerate(rows) if i not in drop]


def replant(rows):
    """The new survey can change the scatter. Move an original root only where it still exists."""
    moves = {(mesh, *(round(v, 1) for v in ue(*old)[:2])): (new, edits) for mesh, old, new, edits in MOVED + RESEATED}
    for r in rows:
        move = moves.get((r["mesh"], *r["at"][:2]))
        if move is None:
            continue
        new, edits = move
        if len(new) == 2:
            sink = .06 if r["mesh"].startswith("SM_Tree") else .03
            new = (*new, float(ground.height(*new)) - sink)
        r["at"] = [round(v, 1) for v in ue(*new)]
        r.pop("pitch", None)
        r.pop("roll", None)
        r.update(edits)


def main():
    site = Site()
    plan_trees(site)
    print("plan trees", len(site.trees), flush=True)
    feature_trees(site)
    gardens(site)
    forest(site)
    rocks(site)
    shore(site)
    walls(site)
    ground_cover(site)
    edge_growth(site)
    rill(site)
    ledges(site)
    pots(site)
    vista(site)
    in_place(site)
    beds = site.beds
    if beds:  # nothing wild on a worked bed
        t = cKDTree(np.array([(a, b) for a, b, _ in beds]))
        keep = []
        for r in site.rows:
            if r["mesh"].startswith(("SM_Grass", "SM_Fern", "SM_Shrub", "SM_Weed", "SM_Moss", "SM_Boulder")):
                e, s = r["at"][0] / 100 + CENTRE[0], r["at"][1] / 100 + CENTRE[1]
                hit = False
                for i in t.query_ball_point([e, s], 1.9):
                    a, b, y = beds[i]
                    y = math.radians(y)
                    u, v = (e - a) * math.cos(y) + (s - b) * math.sin(y), -(e - a) * math.sin(y) + (s - b) * math.cos(y)
                    hit |= abs(u) < 1.75 and abs(v) < .52
                if hit:
                    continue
            keep.append(r)
        site.rows = keep
    replant(site.rows)
    ground.save()
    site.rows = [r for r in settle(site.rows, site.city) if r["at"][:2] == [0, 0] or r["mesh"].startswith("SM_Ivy") or not moon(r)]
    loose = [i for i, r in enumerate(site.rows) if r["at"][:2] != [0, 0] and not r["mesh"].startswith("SM_Ivy")]
    wet = {i for i, b in zip(loose, in_channel([site.rows[i] for i in loose])) if b}
    print("cleared from rill and well:", dict(Counter(site.rows[i]["mesh"].split("_")[1] for i in wet)))
    from tools.shuangjin.nature.window import estuary
    masked = estuary(site.rows)
    print("cleared from the paired court windows:", len(masked))
    from tools.shuangjin.nature.repair import repair
    site.rows = repair([r for i, r in enumerate(site.rows) if i not in wet and i not in masked])
    write_json(STAGE / "Placements/nature.json", {"schemaVersion": 1, "table": "nature", "rows": site.rows})
    c = Counter(r["mesh"].rsplit("_", 1)[0] if not r["mesh"].startswith("SM_Vista") else "Vista" for r in site.rows)
    print(len(site.rows), "rows")
    print("\n".join(f"  {n:28s} {k}" for n, k in c.most_common()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replant", action="store_true", help="apply local planting changes to the staged rows")
    if parser.parse_args().replant:
        path = STAGE / "Placements/nature.json"
        table = json.loads(path.read_text(encoding="utf-8"))
        replant(table["rows"])
        from tools.shuangjin.nature.repair import repair
        table["rows"] = repair(table["rows"])
        write_json(path, table)
    else:
        main()
