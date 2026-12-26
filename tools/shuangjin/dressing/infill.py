"""Second outdoor pass: vignettes in the open ground beside the public ways, cloth and lines across the lanes, curtains on the beams.

Density follows the review routes. Between groups the ground is left alone, so a working edge reads as an edge.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.dressing import sites, vignettes
from tools.shuangjin.dressing.compose import Item, info

TILE = 24.0
GAP = {"D1": 5.0, "D2": 5.0, "D3": 7.5, "D4": 6.6, "D5": 6.6, "D6": 8.5}     # metres between the centres of two groups
QUIET = [(128, 443, 160, 466)]                 # plan metres. The shrine forecourt and the ground before the watch: written by hand or left open
IDLE = {"Lane 15": ("waiting",)}               # benches with a parcel lined the whole west lane. Its job is streets.y_west_lane
CLEAR_VIEW = (2.6, 11.0, 11.0)                 # radius round a camera, length and half angle of the cone kept low


@lru_cache(1)
def views():
    from tools.shuangjin.engine.views import VIEWS
    return [(n, v[0], v[1], math.atan2(v[4] - v[1], v[3] - v[0])) for n, v in VIEWS.items() if not n.startswith(("overview", "arrival"))]


def seen(e, s):
    """How strongly a point sits in the review cameras: 0 none, about 1 right in the picture."""
    best = 0.0
    for _, ve, vs, a in views():
        d = math.hypot(e - ve, s - vs)
        if 3 < d < 60:
            off = abs((math.atan2(s - vs, e - ve) - a + math.pi) % (2 * math.pi) - math.pi)
            if off < math.radians(46):
                best = max(best, (1 - d / 62) * (1.05 - off / math.radians(60)))
    return best


def in_lens(pe, ps):
    """Ground that would fill a review lens if something tall stood on it."""
    m = np.zeros(np.shape(pe), bool)
    r, length, half = CLEAR_VIEW
    for _, ve, vs, a in views():
        d = np.hypot(pe - ve, ps - vs)
        if d.min() > length:
            continue
        off = np.abs((np.arctan2(ps - vs, pe - ve) - a + math.pi) % (2 * math.pi) - math.pi)
        m |= (d < r) | ((d < length) & (off < math.radians(half)))
    return m


def district_at(e, s):
    return min(sites.city()["lots"], key=lambda q: math.dist((q["e"], q["s"]), (e, s)))["id"][:2]


def tiles():
    """Squares of ground that hold a public way, most looked-at first."""
    out = {}
    for name, h, a, b in sites.segments():
        n = max(1, int(np.linalg.norm(b - a) / 4))
        for t in np.linspace(0, 1, n + 1):
            p = a + (b - a) * t
            for dx in (-7, 0, 7):
                for dy in (-7, 0, 7):
                    out[(int((p[0] + dx) // TILE), int((p[1] + dy) // TILE))] = 1
    return sorted(k for k in out if -1 <= k[0] < 19 and 0 <= k[1] < 24)


def fill_tile(key):
    """Groups for one tile. Runs in its own process with every earlier footprint in sites.TAKEN."""
    from tools.shuangjin.survey import ground
    x0, y0 = key[0] * TILE, key[1] * TILE
    rng = random.Random(f"tile:{key}")
    g = np.mgrid[0:7, 0:7] * TILE / 6
    if not bool(np.any(ground.on_land(x0 + g[1], y0 + g[0]))):
        return None
    h = float(np.median(sites.height()(x0 + g[1], y0 + g[0])))
    lot = {"id": f"Ground-{key[0]}-{key[1]}", "e": 0.0, "s": 0.0, "yaw": 0.0, "floor": h, "use": "ground"}
    r = sites.Site(lot, f"Ground_{key[0]}_{key[1]}", (x0, y0, x0 + TILE, y0 + TILE), rng, "yard", 5.2, streets=.3, avoid=("CargoHoist",))
    r.keep |= in_lens(r.pe, r.ps) | ~ground.on_land(r.pe, r.ps)
    for e0, s0, e1, s1 in QUIET:
        r.keep |= (r.pe > e0) & (r.pe < e1) & (r.ps > s0) & (r.ps < s1)
    gap = sites.street_gap(r.pe, r.ps)
    free = ~(r.keep | r.occ[0] | r.occ[1])
    from scipy import ndimage
    room = ndimage.distance_transform_edt(np.pad(free, 1))[1:-1, 1:-1] * .1
    ok = (room > 1.0) & (gap > .4) & (gap < 7.5)
    idx = np.argwhere(ok)
    if not len(idx):
        return None
    cand = []
    for i, j in idx[rng.sample(range(len(idx)), min(len(idx), 520))]:
        e, s = float(r.pe[i, j]), float(r.ps[i, j])
        v = seen(e, s)
        cand.append((rng.uniform(0, .5) - v * 1.6 + abs(float(gap[i, j]) - 2.2) * .07, e, s, v))
    cand.sort()
    placed, last, misses = [], [], 0
    for _, e, s, v in cand:
        d = district_at(e, s)
        near = GAP[d] * (.86 if v > .35 else 1.0 if v > .1 else 1.45)
        if any(math.dist((e, s), p) < near for p in placed):
            continue
        way, a, b = nearest_way(e, s)
        yaw = round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) / 5) * 5
        side = (b[0] - a[0]) * (s - a[1]) - (b[1] - a[1]) * (e - a[0])         # positive: the ground lies to the right, south of an eastward lane
        yaw = yaw + (180 if side > 0 else 0)
        lib = [f for f in (vignettes.WHARF if d == "D1" and v > .1 else vignettes.LIB[d]) if f.__name__ not in last[-4:] and f.__name__ not in IDLE.get(way, ())]
        done = False
        for fn in rng.sample(lib, min(5, len(lib))):
            k = vignettes.make(fn, rng)
            if settle(r, k, e, s, (yaw, yaw + 90, yaw - 90)):
                placed.append((e, s))
                last.append(fn.__name__)
                done = True
                break
        misses = 0 if done else misses + 1
        if misses > 18:
            break
    return r if r.items else None


STEPS = sorted(((x * .4, y * .4) for x in range(-4, 5) for y in range(-4, 5)), key=lambda q: math.hypot(*q))


def settle(r, k, e, s, yaws):
    """Slide a group about until every piece has ground of its own. The middle of each piece is tested first, which costs nothing."""
    taken = r.keep | r.occ[0] | r.occ[1]
    parts = [(p["x"], -p["y"]) for p in k.parts if p["base"] is None and p["kind"] == "floor"]
    q = np.array(parts)
    for yaw in yaws:
        a = math.radians(yaw)
        x, y = q[:, 0] * math.cos(a) - q[:, 1] * math.sin(a), q[:, 0] * math.sin(a) + q[:, 1] * math.cos(a)
        for dx, dy in STEPS:
            i, j = ((y + s + dy - r.rect[1]) / .1).astype(int), ((x + e + dx - r.rect[0]) / .1).astype(int)
            if i.min() < 0 or j.min() < 0 or i.max() >= taken.shape[0] or j.max() >= taken.shape[1] or taken[i, j].any():
                continue
            items = r._place(k, e + dx, s + dy, yaw)
            if r._fits(items, clear=.2) is not None:
                r._commit(items)
                return True
    return False


def nearest_way(e, s):
    g = min(sites.segments(), key=lambda q: float(sites.seg_dist(e, s, q[2], q[3])))
    return g[0], g[2], g[3]


# -- across the lane ----------------------------------------------------------------------------------------------------------------------
SPAN = {"D1": ("Span_Shade", "Span_Laundry"), "D2": ("Span_Shade", "Span_Dyed", "Span_Shade", "Span_Laundry"), "D3": ("Span_Shade",), "D4": ("Span_Shade", "Span_Dyed", "Span_Laundry"),
        "D5": ("Span_Laundry", "Span_Dyed", "Span_Laundry"), "D6": ("Span_Laundry",)}


def walled(p, n):
    """Does a house stand within reach on this side? Footprints only."""
    for q in sites.near_lots(p[0], p[1], 7):
        a = math.radians(-q["yaw"])
        c, k = math.cos(a), math.sin(a)
        x, y = p[0] - q["e"], p[1] - q["s"]
        o, d = (x * c - y * k, x * k + y * c), (n[0] * c - n[1] * k, n[0] * k + n[1] * c)
        lo, hi = 0.0, 7.0
        for u, v, h in ((o[0], d[0], q["w"] / 2 - .3), (o[1], d[1], q["d"] / 2 - .3)):
            if abs(v) < 1e-6:
                if abs(u) > h:
                    hi = -1
                continue
            t0, t1 = sorted(((-h - u) / v, (h - u) / v))
            lo, hi = max(lo, t0), min(hi, t1)
        if lo < hi and q["family"] != "landmark" and q["storeys"] > 1:
            return True
    return False


def spans(ray):
    """Lines and shade cloths tied wall to wall. Both ends must meet a real shell at the same height."""
    out, used = [], []
    sight = np.array([291.0, 259.0]), np.array([151.0, 470.0])
    stops = []
    for name, h, a, b in sites.segments():
        L = float(np.linalg.norm(b - a))
        for t in np.arange(1.5, L, 1.5):
            p = a + (b - a) * t / L
            stops.append((-seen(*p), h, p, (b - a) / L))
    stops.sort(key=lambda q: q[0])
    for v, h, p, t in stops:
        d = district_at(*p)
        if any(math.dist(p, u) < (9 if v < -.2 else 15) for u in used) or sites.seg_dist(p[0], p[1], *sight) < 7:
            continue
        n = np.array([-t[1], t[0]])
        if len(out) >= 64 or not (walled(p, n) and walled(p, -n)):
            continue
        g = float(sites.height()(*p))
        lots = [q for q in sites.near_lots(p[0], p[1], 7) if q["family"] != "landmark"]
        for z in (4.3, 3.9, 4.8, 3.6):
            ends = []
            for sg in (-1, 1):
                hit = None
                for q in lots:
                    a = math.radians(-q["yaw"])
                    c, k = math.cos(a), math.sin(a)
                    de, ds = p[0] - q["e"], p[1] - q["s"]
                    o = (de * c - ds * k, de * k + ds * c, g + z - q["floor"])
                    dv = (sg * (n[0] * c - n[1] * k), sg * (n[0] * k + n[1] * c), 0.0)
                    w = ray(q["id"], o, dv, 7.5)
                    if w is not None and (hit is None or w < hit[0]):
                        hit = (w, q["id"])
                ends.append(hit)
            if None in ends:
                continue
            L = ends[0][0] + ends[1][0]
            if not 4.6 < L < 9.2:
                continue
            c = p + n * (ends[1][0] - ends[0][0]) / 2
            prop = SPAN[d][len(out) % len(SPAN[d])]
            yaw = math.degrees(math.atan2(n[1], n[0]))
            out.append(({"id": f"Span-{d}-{len(out)}", "e": 0.0, "s": 0.0, "yaw": 0.0, "floor": g, "use": "span", "ends": [ends[0][1], ends[1][1]]},
                        Item(prop, float(c[0]), float(c[1]), z, yaw, None, None, "span", (round(L / 6.0, 3), 1, 1))))
            used.append(p)
            break
    return out


# -- on the front beam ----------------------------------------------------------------------------------------------------------------------
def beam_cloth(q, L, T, rng, ray, side):
    """Split curtains over counters and blinds in the porch bays: they hang from the first beam a line straight up meets."""
    out = []
    n = np.array(side[q["door"]], float)
    t = np.array([-n[1], n[0]])
    half, depth = (q["w"] / 2, q["d"] / 2) if q["door"] in "NS" else (q["d"] / 2, q["w"] / 2)
    yaw = {"S": 0.0, "W": 90.0, "N": 180.0, "E": 270.0}[q["door"]]
    trade = T["kind"] in ("shop", "eat", "courier", "inn", "shelter")
    noren = {"Dye": "Noren_Indigo", "Tea": "Noren_Ochre", "Cook": "Noren_Indigo", "Noodle": "Noren_Flax", "Inn": "Noren_Indigo"}.get(T.get("sign"), rng.choice(("Noren_Indigo", "Noren_Flax", "Noren_Ochre")))
    picks = [noren, "Blind_Rolled"] if trade else ["Blind_Rolled", "Blind_Bamboo"]
    count = 0
    for x in np.arange(-half + .95, half - .8, .28):
        if count >= (3 if trade else 2):
            break
        if any(abs(x - u) < 1.6 for u in [w[0] for w in out]):
            continue
        for back in (.12, .2, .32):
            got = []
            for u in (-.6, 0, .6):
                p = t * (x + u) + n * (depth - back)
                got.append(ray(q["id"], (p[0], p[1], 2.2), (0, 0, 1), 1.9))
            if None in got or max(got) - min(got) > .02 or got[1] < .55:
                continue
            z = 2.2 + min(got)
            prop = picks[(count + (rng.random() < .35)) % 2]
            low = -info(prop)["min"][2]
            if z - low < 2.02:
                prop, low = noren, -info(noren)["min"][2]
            if z - low < 2.02 or prop == "Blind_Bamboo" and z - low < 1.0:
                continue
            p = t * x + n * (depth - back)
            if ray(q["id"], (p[0] - t[0] * .7, p[1] - t[1] * .7, z - .2), (t[0], t[1], 0), 1.4) is not None:
                continue
            out.append((x, Item(prop, float(p[0]), float(p[1]), z, yaw, None, None, "hook")))
            count += 1
            break
    return [i for _, i in out]
