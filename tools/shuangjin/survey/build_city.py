"""Resolve Study 02 into ArtSource/Shuangjin/Crossings/city.json and the staged ground grid.

  python -m tools.shuangjin.survey.build_city
"""
from __future__ import annotations

import math
import random

import numpy as np

from tools.shuangjin.common.frame import SOURCE, load_plan, write_json
from tools.shuangjin.survey import base as base_mod
from tools.shuangjin.survey import levels, shore
from tools.shuangjin.survey.drawing import water_cut
from tools.shuangjin.survey.geom import (convex_overlap, inside, lot_local, lot_rect, resample, seg_dist,
                                         seg_hits, side_vec, simplify)
from tools.shuangjin.survey.ground import EXTENT, GRID, STEP, Ground, approach_poly

DISTRICTS = {1: "D1_TwinFordWharves", 2: "D2_CanalMarket", 3: "D3_GuildCustoms", 4: "D4_LanternTeahouse",
             5: "D5_TerracedResidential", 6: "D6_HarborShrine"}
# City design, "Materials by district". First entries are the more common ones.
UPKEEP = {1: ("CanalExposure", "DailyTrade"), 2: ("DailyTrade", "DailyTrade", "CanalExposure"),
          3: ("FineUpkeep", "FineUpkeep", "DailyTrade"), 4: ("FineUpkeep", "DailyTrade"),
          5: ("DailyTrade", "DailyTrade", "CanalExposure"), 6: ("FineUpkeep", "DailyTrade")}
FRONTAGE = {1: ("CanvasMarket", "CanvasMarket", "TimberArcade"), 2: ("CanvasMarket", "TimberArcade"),
            3: ("TimberArcade", "LimeStone"), 4: ("TimberArcade", "TimberArcade", "LimeStone"),
            5: ("LimeStone", "LimeStone", "LimeStone", "TimberArcade"), 6: ("LimeStone", "LimeStone", "TimberArcade")}
LANDMARKS = {"D1-01": 0.30, "D2-01": 0.30, "D3-01": 0.60, "D3-02": 0.60, "D4-01": 0.45, "D4-02": 0.90, "D6-01": 0.60,
             "D6-02": 0.45}
PLINTH = {"shed": 0.15, "merchant": 0.30, "civic": 0.60, "gallery": 0.45, "hillside": 0.45, "watch": 0.45}
SIDES = "NSEW"
JOINED = [("D4-10", "D4-48"), ("D4-31", "D4-32"), ("D4-32", "D4-33"), ("D4-33", "D4-34"), ("D2-03", "D2-04"),
          ("D2-04", "D2-05")]
CART_WAY = {0, 1}


def clean(v, n=3):
    if isinstance(v, dict):
        return {k: clean(x, n) for k, x in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [clean(x, n) for x in v]
    if isinstance(v, (float, np.floating)):
        return round(float(v), n) + 0.0
    if isinstance(v, np.integer):
        return int(v)
    return v


def family(lot: dict) -> str:
    use, d = lot["use"].lower(), int(lot["id"][1])
    if lot["id"] in LANDMARKS:
        return "landmark"
    if any(k in use for k in ("shed", "sail", "boatwright", "net loft", "rope")):
        return "shed"
    if any(k in use for k in ("training", "sword school")):
        return "gallery"
    if d == 6:
        return "merchant" if any(k in use for k in ("shop", "repair")) else "watch"
    if d == 3:
        return "merchant" if any(k in use for k in ("ink", "seal", "hostel", "courier")) else "civic"
    if d == 5 or "home" in use:
        return "hillside"
    return "merchant"


# -- streets ----------------------------------------------------------------------------------------------------
def north_profile() -> list[list[float]]:
    """Cart line from the bridgehead (140,184) to the scales (141,126). One grade, then a rounded, nearly level crest."""
    a, b = np.array([140.0, 184.0]), np.array([141.0, 126.0])
    run = float(np.hypot(*(b - a)))
    crest = float(np.dot(np.array([140.434, 158.827]) - a, (b - a) / run))
    grade = (7.9 - 6.23) / crest
    rows = []
    for d in sorted({0.0, 3.0, 6.0, 10.0, 14.0, 18.0, 21.0, 23.0, crest, 27.5, 30.0, 34.0, 40.0, 46.0, 52.0, run}):
        g = 6.23 + grade * d
        if d > crest - 5:                      # vertical curve about the crest
            u = d - (crest - 5)
            g = 6.23 + grade * (crest - 5) + grade * u - (grade / 20) * u * u if u < 10 else 0
        if d >= crest:
            g = 7.9 + 0.1 * (d - crest) / (run - crest)
        g = min(g, 7.9 + 0.1 * max(0.0, d - crest) / (run - crest))
        p = a + (b - a) * d / run
        rows.append([p[0], p[1], g])
    return rows


def south_profile() -> tuple[list[list[float]], list[dict]]:
    """Market seat to mainland seat. Metres from the crown centre along the axis; treads follow the drawn parapet line."""
    a, b, c = np.array([162.78, 327.35]), np.array([176.03, 367.09]), np.array([168.634, 344.902])
    u = (b - a) / np.hypot(*(b - a))
    first, last = float((a - c) @ u), float((b - c) @ u)
    # Here the landing itself is the final tread, so n risers span n - 1 goings.
    legs = [(-16.30, 4.0, -11.35, 6.0, 12), (-8.95, 6.0, -4.0, 8.0, 12),
            (4.0, 8.0, 9.0, 6.8, 7), (14.0, 6.8, 19.0, 5.6, 7)]
    at = lambda x: c + u * x
    marks = [(first, 4.0)]
    for p, z, q, y, _ in legs:
        marks += [(p, z), (q, y)]
        if q == -4.0:
            marks.append((0.0, 8.0))
    marks.append((last, 5.6))
    fl = [{"from": [*at(p), z], "to": [*at(q), y], "risers": n, "rise": abs(y - z) / n, "going": (q - p) / (n - 1)}
          for p, z, q, y, n in legs]
    return [[*at(x), z] for x, z in marks], fl


BOAT_GOING, BOAT_REST = 0.26, 1.5
BOAT_FLIGHTS = (11, 11, 12, 11, 11)
BOAT_FOOT = 271.0 - sum(BOAT_FLIGHTS) * BOAT_GOING - (len(BOAT_FLIGHTS) - 1) * BOAT_REST


def build_streets(plan: dict, net: dict, rings) -> tuple[list[dict], list[dict]]:
    lines, h = net["lines"], net["h"]
    doorways = [(lot["te"], lot["ts"]) for lot in plan["lots"]]
    streets, stairs = [], []
    for i, ((width, _), ln) in enumerate(zip(plan["streets"], lines)):
        name = levels.NAMES.get(i, f"Lane {i}")
        parts: list[tuple[str, list, list]] = []
        for a, b in zip(ln, ln[1:]):
            ha, hb, run = h[a], h[b], math.dist(a, b)
            grade = abs(hb - ha) / run
            flight_rows: list[dict] = []
            pts = [[*a, ha], [*b, hb]]
            if i == 0 and a == (140.0, 184.0):
                kind, pts = "deck", north_profile()
            elif i == 58 and a == (162.0, 325.0):
                deck, _ = south_profile()
                kind, pts = "deck", [[162.0, 325.0, 4.0], *deck, [183.0, 388.0, 5.6]]
            elif i == 47:
                kind = "stair"
                # Extend over the pier apron, keeping the bank road and the four level rests.
                pts, d, z = [], 271.0, 10.8
                for n in BOAT_FLIGHTS:
                    p = [d, 208.0, z]
                    d, z = d - n * BOAT_GOING, z - n * 10 / sum(BOAT_FLIGHTS)
                    q = [d, 208.0, z]
                    pts.extend((p, q))
                    flight_rows.append(levels.flight(p, q, n))
                    d -= BOAT_REST
                pts.append([249.0, 208.0, 0.8])
            elif grade > levels.LANE_GRADE and abs(hb - ha) > 0.5:
                kind = "stair"
                pts, flight_rows = levels.flights(a, b, ha, hb, doorways)
            elif i in levels.PATHS or (i == 3 and min(a[1], b[1]) < 20):
                kind = "path"
            else:
                kind = "ramp" if grade > 0.06 else "paved"
            if i == 26:                          # short level landings at the turns of the measured walk
                u = 1.5 / run
                pts = [[*a, ha], [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, ha],
                       [b[0] - (b[0] - a[0]) * u, b[1] - (b[1] - a[1]) * u, hb], [*b, hb]]
            if parts and parts[-1][0] == kind and kind != "deck":
                parts[-1][1].extend(pts[1:])
                parts[-1][2].extend(flight_rows)
            else:
                parts.append((kind, pts, flight_rows))
        if i == 55:                              # goods steps from the packing lane down to the skiffs
            a, b = np.array([178.0, 284.0]), np.array([194.0, 294.0])
            u = (b - a) / np.hypot(*(b - a))
            isl = rings["island"]
            t = max(seg_hits(a, a + u * 60, p, q)[0] * 60 for p, q in zip(isl, np.roll(isl, -1, axis=0))
                    if seg_hits(a, a + u * 60, p, q))
            foot = t - 1.4
            top = foot - 7.5
            at = lambda d: [*(a + u * d)]
            parts[-1] = ("paved", [[*a, 4.0], [*at(top), 4.0]], [])
            pts = [[*at(top), 4.0], [*at(top + 3.0), 2.2], [*at(foot - 3.0), 2.2], [*at(foot), 0.4], [*at(t), 0.4]]
            parts.append(("stair", pts, [levels.flight(pts[j], pts[j + 1], 11) for j in (0, 2)]))
        for k, (kind, pts, fl) in enumerate(parts):
            sid = f"ST-{i:02d}" + ("" if len(parts) == 1 else "abcdefghijkl"[k])
            streets.append({"id": sid, "source": i, "name": name, "width": width, "kind": kind, "points": pts,
                            "cart": i in CART_WAY})
            for j, f in enumerate(fl):
                stairs.append({"id": f"{sid}-F{j + 1}", "street": sid, "width": width, **f})
    beyond = [(205, -58, 15.6), (150, -95, 12.2), (70, -135, 10.0), (-30, -160, 8.6), (-140, -180, 7.6), (-290, -208, 7.0)]
    end = next(st for st in reversed(streets) if st["source"] == 3)["points"][-1]
    streets.append({"id": "ST-59", "source": 59, "name": "Goldrice road", "width": 4, "kind": "path", "points": [end, *map(list, beyond)],
                    "cart": False})
    return streets, stairs


# -- lots -------------------------------------------------------------------------------------------------------
def face_points(lot, side, n=13, inset=0.02):
    x, y = side_vec(side)
    half = lot["w"] / 2 if y else lot["d"] / 2
    t = np.linspace(-half + inset, half - inset, n)
    u = t if y else np.full(n, x * lot["w"] / 2)
    v = t if x else np.full(n, y * lot["d"] / 2)
    r = math.radians(lot["yaw"])
    c, k = math.cos(r), math.sin(r)
    return np.stack([lot["e"] + u * c - v * k, lot["s"] + u * k + v * c], 1), np.array([x * c - y * k, x * k + y * c])


def first_hit(mask_fn, lot, side, reach, step=0.1):
    """Distance outward from a wall at which each sampled ray first enters the mask. inf where it never does."""
    p, d = face_points(lot, side)
    t = np.arange(step / 2, reach, step)
    x, y = p[:, :1] + d[0] * t, p[:, 1:] + d[1] * t
    m = mask_fn(x, y)
    return np.where(m.any(1), t[m.argmax(1)] - step / 2, np.inf)


def grown(lot, side, m):
    return lot_rect(lot, tuple(m if k == side else 0 for k in SIDES))


def lot_gap(lot, side, lots, reach=6.0):
    best = reach
    for o in lots:
        if o is lot or math.dist((o["e"], o["s"]), (lot["e"], lot["s"])) > 34 + reach:
            continue
        r = lot_rect(o)
        if not convex_overlap(grown(lot, side, best), r):
            continue
        lo, hi = 0.0, best
        for _ in range(14):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if convex_overlap(grown(lot, side, mid), r) else (mid, hi)
        best = hi
    return best


def pave_mask(streets, courts, terraces=()):
    segs = [(st["width"] / 2, np.array(a), np.array(b)) for st in streets for a, b in zip(st["points"], st["points"][1:])]

    def fn(e, s, slack=0.0):
        m = np.zeros(np.shape(e), bool)
        lo, hi = (e.min(), s.min()), (e.max(), s.max())
        for r, a, b in segs:
            if max(a[0], b[0]) + r < lo[0] or min(a[0], b[0]) - r > hi[0] or max(a[1], b[1]) + r < lo[1] or min(a[1], b[1]) - r > hi[1]:
                continue
            m |= seg_dist(a, b, e, s)[0] <= r - slack
        for c in courts:
            m |= (e > c["e"] + slack) & (e < c["e"] + c["w"] - slack) & (s > c["s"] + slack) & (s < c["s"] + c["d"] - slack)
        for t in terraces:
            m |= inside(np.array(t["poly"]), e, s)
        return m
    return fn


def street_height(streets, courts, e, s):
    for c in courts:
        if c["e"] - .01 <= e <= c["e"] + c["w"] + .01 and c["s"] - .01 <= s <= c["s"] + c["d"] + .01:
            return c["h"]
    best = (1e9, 0.0)
    for st in streets:
        for a, b in zip(st["points"], st["points"][1:]):
            d, t = seg_dist(a, b, e, s)
            best = min(best, (float(d) - st["width"] / 2, a[2] + (b[2] - a[2]) * float(t)))
    return best[1]


def roofs(lots):
    """Neighbours differ. Joined shops run one ridge along the street."""
    done: list[dict] = []
    joined = {x for p in JOINED for x in p}
    for lot in lots:
        rng = random.Random("roof:" + lot["id"])
        fam, long_w = lot["family"], lot["w"] >= lot["d"]
        front = "w" if lot["door"] in "NS" else "d"          # ridge parallel to the entrance front
        if lot["id"] in joined:
            opts = [("gable", front)]
        elif lot["id"] == "D4-49":
            opts = [("gable", "w")]                           # 8 m ridge over the short span, kept low
        elif lot["id"] == "D6-02":
            opts = [("hip", "w")]
        elif fam == "landmark":
            opts = [("halfhip" if lot["id"] in ("D3-01", "D3-02", "D4-01", "D4-02", "D6-01") else "gable", "w" if long_w else "d")]
        elif fam == "shed":
            opts = [("gable", "w" if long_w else "d")]
        elif fam == "civic":
            opts = [("halfhip", front), ("gable", front), ("hip", front), ("gable", "d" if front == "w" else "w")]
        elif fam == "watch":
            opts = [("gable", "w" if long_w else "d"), ("halfhip", front), ("gable", front)]
        else:
            other = "d" if front == "w" else "w"
            opts = [("gable", front), ("gable", other), ("halfhip", front), ("gable", front), ("halfhip", other), ("hip", front)]
        span = {"w": lot["d"], "d": lot["w"]}
        near = [o for o in done if math.dist((o["e"], o["s"]), (lot["e"], lot["s"])) < 17]

        def world(o, ridge):
            return (o["yaw"] + (0 if ridge == "w" else 90)) % 180

        def score(opt):
            v = rng.random() * 0.8 - 0.12 * opts.index(opt)
            for o in near:
                turn = abs(world(o, o["roof"]["ridge"]) - world(lot, opt[1]))
                turn = min(turn, 180 - turn)
                v += -0.5 * (o["roof"]["form"] == opt[0]) + 0.6 * min(turn, 60) / 60
            return v - (0.8 if span[opt[1]] > 13 else 0)
        form, ridge = max(dict.fromkeys(opts), key=score)
        lo, hi = {"shed": (24, 28), "civic": (28, 33), "landmark": (28, 32), "watch": (26, 31), "gallery": (28, 32)}.get(fam, (26, 34))
        lot["roof"] = {"form": form, "pitch": 25 if lot["id"] == "D4-49" else rng.randint(lo, hi), "ridge": ridge}
        done.append(lot)
    by = {x["id"]: x for x in lots}
    for a, b in JOINED:                                        # one shared pitch per row, so shared gables meet
        by[b]["roof"] = dict(by[a]["roof"])


# -- edges ------------------------------------------------------------------------------------------------------
def street_outline(streets, courts, rings):
    segs = [(st["width"] / 2, np.array(a[:2]), np.array(b[:2])) for st in streets
            for a, b in zip(st["points"], st["points"][1:]) if math.dist(a[:2], b[:2]) > 1e-6]
    inner = pave_mask(streets, courts)
    out = []
    for r, a, b in segs:
        d = (b - a) / np.hypot(*(b - a))
        n = np.array([d[1], -d[0]])
        rail = [resample(np.array([a + n * r * k, b + n * r * k]), 1.0) for k in (1, -1)]
        arc = lambda c: np.array([c + r * np.array([math.cos(t), math.sin(t)]) for t in np.linspace(0, 2 * math.pi, 29)])
        for line in (*rail, arc(a), arc(b)):
            mid = (line[1:] + line[:-1]) / 2
            keep = ~inner(mid[:, 0], mid[:, 1], 0.03)
            out += [(line[i], line[i + 1]) for i in np.flatnonzero(keep)]
    # the same edge can come from two consecutive segments
    seen, uniq = set(), []
    for p, q in out:
        k = tuple(sorted((tuple(np.round(p, 2)), tuple(np.round(q, 2)))))
        if k not in seen and k[0] != k[1]:
            seen.add(k)
            uniq.append((p, q))
    return uniq


def contour_pieces(grid):
    """Marching squares on the staged hillside at every garden terrace level."""
    h, tw = grid["h"].astype(float), grid["terrace"]
    ny, nx = h.shape
    cell = 2.5
    out = []
    lo = np.minimum.reduce([h[:-1, :-1], h[1:, :-1], h[:-1, 1:], h[1:, 1:]])
    hi = np.maximum.reduce([h[:-1, :-1], h[1:, :-1], h[:-1, 1:], h[1:, 1:]])
    act = np.maximum.reduce([tw[:-1, :-1], tw[1:, :-1], tw[:-1, 1:], tw[1:, 1:]]) > 0.12
    for j, i in np.argwhere(act & (np.floor(lo / STEP) < np.floor(hi / STEP))):
        c = [h[j, i], h[j, i + 1], h[j + 1, i + 1], h[j + 1, i]]
        xy = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        for k in range(int(math.floor(min(c) / STEP)) + 1, int(math.floor(max(c) / STEP)) + 1):
            lv, cut = k * STEP, []
            for m in range(4):
                a, b = c[m], c[(m + 1) % 4]
                if (a < lv) != (b < lv):
                    t = (lv - a) / (b - a)
                    p, q = xy[m], xy[(m + 1) % 4]
                    cut.append(np.array([EXTENT[0] + cell * (p[0] + (q[0] - p[0]) * t), EXTENT[1] + cell * (p[1] + (q[1] - p[1]) * t)]))
            if len(cut) == 2:
                out.append((cut[0], cut[1]))
            elif len(cut) == 4:
                out += [(cut[0], cut[1]), (cut[2], cut[3])]

    # the ground is bilinear inside a cell, so its contour is a curve: split each chord and pull the points onto it
    def level(p):
        x, y = (p[:, 0] - EXTENT[0]) / cell, (p[:, 1] - EXTENT[1]) / cell
        i, j = np.clip(x.astype(int), 0, nx - 2), np.clip(y.astype(int), 0, ny - 2)
        u, v = x - i, y - j
        a, b, c, d = h[j, i], h[j, i + 1], h[j + 1, i], h[j + 1, i + 1]
        z = (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v
        return z, np.stack([(b - a) * (1 - v) + (d - c) * v, (c - a) * (1 - u) + (d - b) * u], 1) / cell
    fine = []
    for p, q in out:
        r = resample(np.array([p, q]), 0.6)
        if len(r) > 2:
            mid = r[1:-1].copy()
            for _ in range(3):
                z, g = level(mid)
                off = np.round(z / STEP) * STEP - z
                mid += g * (off / np.maximum(np.sum(g * g, 1), 1e-4))[:, None]
            if np.abs(mid - r[1:-1]).max() < 0.8:
                r[1:-1] = mid
        fine += list(zip(r, r[1:]))
    return fine


def chain(pieces, tol=0.04):
    """Join oriented pieces (p, q, data...) end to start."""
    from collections import defaultdict
    key = lambda p: (int(round(p[0] / tol)), int(round(p[1] / tol)))
    starts = defaultdict(list)
    for i, pc in enumerate(pieces):
        starts[key(pc[0])].append(i)
    ends = defaultdict(int)
    for pc in pieces:
        ends[key(pc[1])] += 1
    used = [False] * len(pieces)
    runs = []

    def find(p):
        kx, ky = key(p)
        for dx in (0, -1, 1):
            for dy in (0, -1, 1):
                for i in starts.get((kx + dx, ky + dy), ()):
                    if not used[i]:
                        return i
        return None

    order = sorted(range(len(pieces)), key=lambda i: ends[key(pieces[i][0])] > 0)
    for i in order:
        if used[i]:
            continue
        run = []
        while i is not None:
            used[i] = True
            run.append(pieces[i])
            i = find(pieces[i][1])
        runs.append(run)
    return runs


def bridge(runs, gap=1.0):
    """Join wall runs that continue each other across a short graded spot, so a wall is not left as a row of stubs."""
    runs = [list(r) for r in runs]
    way = lambda p, q: (q - p) / max(float(np.hypot(*(q - p))), 1e-6)
    changed = True
    while changed:
        changed = False
        starts = np.array([r[0][0] for r in runs])
        for i, r in enumerate(runs):
            if not r:
                continue
            end, u = r[-1][1], way(r[max(0, len(r) - 3)][0], r[-1][1])
            for j in np.argsort(np.hypot(*(starts - end).T))[:4]:
                o = runs[j]
                span = o[0][0] - end if o and j != i else None
                if span is None or not 1e-6 < np.hypot(*span) <= gap:
                    continue
                v = way(o[0][0], o[min(2, len(o) - 1)][1])
                if u @ v > 0.6 and way(end, o[0][0]) @ u > 0.6 and abs(r[-1][3] - o[0][3]) < 0.8:
                    a, b = r[-1], o[0]
                    runs[i] = [*r, (a[1], b[0], max(a[2], b[2]), min(a[3], b[3]), a[4], a[5]), *o]
                    runs[j] = []
                    starts[j] = 1e6
                    changed = True
                    break
        runs = [r for r in runs if r]
    return runs


def walls_from_steps(city, g: Ground, grid, rings):
    pieces = street_outline(city["streets"], city["courts"], rings)
    polys = [np.array(t["poly"], float) for t in city["terraces"]]
    polys += [np.array([(c["e"], c["s"]), (c["e"] + c["w"], c["s"]), (c["e"] + c["w"], c["s"] + c["d"]), (c["e"], c["s"] + c["d"])],
                       float) for c in city["courts"]]
    polys += [lot_rect(x, x["pad"]["margin"]) for x in city["lots"]] + [q for q in (approach_poly(x) for x in city["lots"]) if q is not None]
    for p in polys:
        ring = resample(np.vstack([p, p[:1]]), 1.0)
        pieces += list(zip(ring, ring[1:]))
    pieces += contour_pieces(grid)
    a, b = np.array([p for p, _ in pieces]), np.array([q for _, q in pieces])
    ln = np.hypot(*(b - a).T)
    ok = ln > 0.02
    a, b, ln = a[ok], b[ok], ln[ok]
    mid, n = (a + b) / 2, np.stack([(b - a)[:, 1], -(b - a)[:, 0]], 1) / ln[:, None]
    hl, zl = g.surface(*(mid + n * 0.05).T)
    hr, zr = g.surface(*(mid - n * 0.05).T)
    keep = (np.abs(hl - hr) > 0.12) & (zl > 0) & (zr > 0) & ~((zl == 6) & (zr == 6))
    rows = []
    for i in np.flatnonzero(keep):
        flip = hl[i] > hr[i]
        lo, hi = (hr[i], hl[i]) if flip else (hl[i], hr[i])
        zlo, zhi = (zr[i], zl[i]) if flip else (zl[i], zr[i])
        rows.append((b[i], a[i], hi, lo, zhi, zlo) if flip else (a[i], b[i], hi, lo, zhi, zlo))
    build = [np.array([(x["e"], x["s"])]) for x in city["lots"]] + [resample(np.array(st["points"])[:, :2], 4.0) for st in city["streets"]]
    build = np.vstack(build)
    near_people = lambda e, s: float(np.hypot(build[:, 0] - e, build[:, 1] - s).min())
    zone_only = lambda run, z: all(r[4] == z and r[5] == z for r in run)
    out = []
    for run in bridge(chain(rows)):
        tall = max(r[2] - r[3] for r in run)
        length = sum(math.dist(r[0], r[1]) for r in run)
        if tall < 0.32 or length < (0.2 if tall > 0.6 else 0.8):
            continue
        kind = "kerb" if tall < 0.5 else "garden" if tall < 1.25 else "retaining"
        cap = 0.0 if kind == "kerb" else 0.15
        pts = []
        for k in range(len(run) + 1):
            nb = [run[j] for j in (k - 1, k) if 0 <= j < len(run)]
            p = run[k][0] if k < len(run) else run[-1][1]
            pts.append([*p, max(r[2] for r in nb) + cap, min(r[3] for r in nb)])
        line = simplify(np.array(pts), 0.06)
        hz = [r[4] for r in run]
        lz = [r[5] for r in run]
        public = sum(z in (3, 4, 5) for z in hz) > len(hz) / 2
        earth = zone_only(run, 1) and all(near_people(*r[0]) > 13 for r in run[:: max(1, len(run) // 12)])
        out.append({"line": line, "kind": "bund" if earth else kind, "low": "left", "height": tall, "length": length,
                    "guard": bool(public and tall > 0.9), "above": max(set(hz), key=hz.count), "below": max(set(lz), key=lz.count)})
    out.sort(key=lambda r: (-r["height"] * r["length"]))
    names = {1: "garden", 2: "yard", 3: "street", 4: "stair", 5: "court", 6: "building"}
    for i, r in enumerate(out):
        r["above"], r["below"] = names[int(r["above"])], names[int(r["below"])]
    return [{"id": f"RW-{i + 1:03d}", **r} for i, r in enumerate(out)]


def bank_rows(rings, g: Ground):
    """Shoreline runs with the water on the left. Cliffs also carry the crest line where the face tops out."""
    out = []
    c = g.coast
    runs, cur = [], []
    for k in range(len(c["a"])):
        a, b, kd = c["a"][k], c["b"][k], str(c["kind"][k])
        if cur and (kd != cur[-1][2] or math.dist(cur[-1][1], a) > 0.05):
            runs.append(cur)
            cur = []
        cur.append((a, b, kd))
    runs.append(cur)
    for run in runs:
        pts = np.array([r[0] for r in run] + [run[-1][1]])
        ok = (pts[:, 0] > EXTENT[0] - 9) & (pts[:, 1] < EXTENT[3] + 9)
        if ok.sum() < 2:
            continue
        pts = pts[ok]
        kd = run[0][2]
        d = pts[1] - pts[0]
        n = np.array([d[1], -d[0]]) / np.hypot(*d)
        m = (pts[0] + pts[1]) / 2 + n * 0.4
        if g.land(np.array([m[0]]), np.array([m[1]]))[0]:
            pts = pts[::-1]
        t = np.gradient(pts, axis=0)
        n = np.stack([t[:, 1], -t[:, 0]], 1) / np.hypot(*t.T)[:, None]        # towards the water
        foot = g.surface(*(pts + n * 0.25).T)[0]
        rows, crest = [], []
        for p, q, f in zip(pts, n, foot):
            if kd in ("quay", "landing"):
                top = 0.8 if kd == "landing" else max(float(g.surface(*(p - q * x))[0]) for x in (0.6, 1.1))
                rows.append([*p, top + 0.02, min(f, -0.6)])
            else:
                ray = p - q * np.arange(0.5, 22, 0.5)[:, None]
                z = g.surface(*ray.T)[0]
                flat = np.flatnonzero((np.diff(z) < 0.5 * 0.55) & (z[:-1] > 0.75 * z.max()))
                k = int(flat[0]) if len(flat) else len(z) - 1
                rows.append([*p, float(z[k]), min(f, -0.3)])
                crest.append([*ray[k], float(z[k])])
        row = {"id": f"BK-{len(out) + 1:02d}", "kind": kd, "low": "left", "line": rows}
        if crest:
            row["crest"] = crest
        out.append(row)
    return out


# -- assembly ---------------------------------------------------------------------------------------------------
def build() -> dict:
    plan = load_plan()
    rings = shore.land_rings()
    net = levels.solve(plan)
    streets, stairs = build_streets(plan, net, rings)
    courts = [{"id": n, "e": x, "s": y, "w": w, "d": d, "h": levels.COURT_LEVEL[n]} for n, x, y, w, d in plan["courts"]]
    x0, y0, x1, y1 = levels.GALLERY
    terraces = [
        {"id": "Tea gallery floor", "h": 10.8, "hSouth": 10.0, "surface": "paved", "poly": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]},
        {"id": "Court precinct", "h": 10.0, "surface": "paved",
         "poly": [[270.9, 256.2], [277, 252], [277, 243], [304, 243], [304, 273.4], [270.6, 273.4]]},
        {"id": "Beacon terrace", "h": 24.0, "surface": "paved", "poly": [[143.2, 464.6], [161.2, 464.6], [161.2, 485.5], [143.2, 485.5]]},
        {"id": "Shrine forecourt", "h": 20.0, "surface": "paved",
         "poly": [[134.6, 446], [157.4, 446], [157.4, 449.05], [153, 449.05], [153, 453.9], [134.6, 455.9]],
         "exclude": [[143.5, 446.0, 148.5, 447.45]]},                  # the shrine's own steps stand here
        {"id": "Freight apron", "h": 2.0, "surface": "paved",
         "poly": [[28, 214], [66, 199.5], [93, 200], [93, 243.5], [73, 262], [77, 298], [66, 313], [40, 313], [56, 275], [27, 252]]},
    ]
    lots = plan["lots"]
    joined = {x["id"]: {"left": None, "right": None} for x in lots}
    by = {x["id"]: x for x in lots}
    for a, b in JOINED:
        for p, q in ((a, b), (b, a)):
            u, _ = lot_local(by[p], by[q]["e"], by[q]["s"])
            # left and right as seen standing in the street facing the entrance
            east = float(u) > 0
            joined[p]["right" if east == (by[p]["door"] == "S") else "left"] = q
    shared_sides: dict[str, dict] = {}
    on_pave, on_street = pave_mask(streets, courts), pave_mask(streets, [])
    for lot in lots:
        lot["district"] = DISTRICTS[int(lot["id"][1])]
        lot["family"] = family(lot)
        lot["landmark"] = lot["id"] in LANDMARKS
        rng = random.Random("lot:" + lot["id"])
        d = int(lot["id"][1])
        lot["upkeep"], lot["frontage"] = rng.choice(UPKEEP[d]), rng.choice(FRONTAGE[d])
        lot["joined"] = joined[lot["id"]]
        shared = {}
        for q in joined[lot["id"]].values():
            if q:
                u, _ = lot_local(lot, by[q]["e"], by[q]["s"])
                shared["E" if float(u) > 0 else "W"] = q
        shared_sides[lot["id"]] = shared
        at = street_height(streets, courts, lot["te"], lot["ts"])
        paved_door = any(c["e"] <= lot["te"] <= c["e"] + c["w"] and c["s"] <= lot["ts"] <= c["s"] + c["d"] for c in courts)
        margin, eaves, gaps, setback = {}, {}, {}, {}
        for side in SIDES:
            gap = 0.0 if side in shared else lot_gap(lot, side, lots)
            hit = first_hit(on_pave, lot, side, 8.0)
            near = float(hit.min())
            gaps[side], setback[side] = gap, near
            if side in shared:
                margin[side] = eaves[side] = 0.0
                continue
            far = float(hit[np.isfinite(hit)].max()) if np.isfinite(hit).any() else np.inf
            if side == lot["door"]:
                m = min(far, 4.5) + 0.25 if np.isfinite(far) else 1.5
            elif far < 2.6:
                m = far + 0.25
            else:
                m = 1.2
            if gap < 6:
                m = min(m, gap / 2 if gap < 3.2 else max(1.2, gap - 1.6))
            margin[side] = m
            e = min(1.0, gap / 2 - 0.25)
            if lot["landmark"] and gap >= 4:
                e = 1.5
            over = float(first_hit(on_street, lot, side, 8.0).min())      # courts are open yards, streets are not
            eaves[side] = max(0.0, min(e, over - 0.25))
        lot["eaves"], lot["_gaps"], lot["setback"] = eaves, gaps, {k: (v if math.isfinite(v) else None) for k, v in setback.items()}
        lot["pad"] = {"h": at + (0.0 if paved_door or lot["landmark"] else 0.10), "margin": [margin[k] for k in SIDES]}
        if lot["id"] == "D6-02":
            lot["pad"]["h"] = 24.0
        if lot["id"] == "D4-01":
            eaves["S"] = 1.0                                     # meets the public tea gallery overhead
        p = LANDMARKS.get(lot["id"], PLINTH.get(lot["family"], 0.3))
        if not lot["landmark"]:
            p += rng.choice((0, 0, 0.15)) if lot["family"] != "shed" else 0
        if lot["id"] == "D4-49":                                 # keeps the ridge under the +14.6 cap
            lot["pad"]["h"], p = at, 0.15
        lot["approach"] = {"to": [lot["te"], lot["ts"], at], "width": 2.2}
        lot["_plinth"] = p
    for a, b in JOINED:                                        # one floor through a joined row when the street allows it
        if abs(by[a]["pad"]["h"] - by[b]["pad"]["h"]) < 0.22:
            by[b]["pad"]["h"], by[b]["_plinth"] = by[a]["pad"]["h"], by[a]["_plinth"]
    roofs(lots)

    prof = plan["profile"]
    ray = {"from": [291.0, 259.0, 10.0], "eye": 11.6, "to": [151.0, 470.0, 34.0], "length": 253.22, "clear": 4.0,
           "horizon": plan["horizon"]}
    berm = {"id": "Bank wall backing", "line": [[213.2, 367.0], [277.2, 271.0]], "top": 11.6, "fall": 1.10, "offset": 1.5, "from": 292.0, "to": 362.0}
    city = {"schemaVersion": 1, "revision": 20261225, "extent": list(EXTENT), "lots": lots, "streets": streets, "stairs": stairs,
            "courts": courts, "terraces": terraces, "berm": berm, "sightline": ray}
    grid = base_mod.solve(city, rings)
    places = []
    for x in lots:
        r = resample(np.vstack([lot_rect(x), lot_rect(x)[:1]]), 1.0)
        places += [(*q, x["pad"]["h"]) for q in r]
    for st in streets:
        if st["kind"] != "deck" and st["source"] not in (25, 47, 55):
            for q in resample(st["points"], 1.0):
                for t in np.linspace(0, 2 * math.pi, 9)[:-1]:
                    places.append((q[0] + st["width"] / 2 * math.cos(t), q[1] + st["width"] / 2 * math.sin(t), q[2]))
    coast = shore.steepen(shore.coast_segments(rings), places)
    data = {**grid, **{f"coast_{k}": v for k, v in coast.items()}}
    est = [tuple(p) for p in rings["mainland"] if not (p[0] > 900 or p[1] < -300)]
    k = next(i for i, p in enumerate(est) if p[0] <= -420)
    city["water"] = {"level": 0.0, "shore": {n: r for n, r in rings.items()},
                     "polygons": [{"id": "Estuary", "outer": [*est[:k + 1], (-420, 920), *est[k + 1:]], "holes": [rings["island"]]},
                                  {"id": "Inlet", "outer": rings["inlet"], "holes": []}],
                     "skiff": plan["water"], "skiffDepth": 2.5}
    exact = {x["id"]: {k: x[k] for k in ("e", "s", "w", "d", "yaw", "te", "ts")} for x in lots}
    city = clean(city)
    for x in city["lots"]:
        x.update(exact[x["id"]])                               # the plan's own numbers, unrounded
    g = Ground(city, data)

    for lot in city["lots"]:
        marg = lot["pad"]["margin"]
        e = []
        grade = {}
        for side in SIDES:
            p, d = face_points(lot, side, 9)
            z = g.surface(*(p + d * 0.12).T)[0]
            grade[side] = float(z.mean())
            if side not in shared_sides[lot["id"]]:
                e += list(z)
        lot["gradeMin"], lot["gradeMax"], lot["grade"] = min(e), max(e), grade
        lot["floor"] = lot["pad"]["h"] + lot.pop("_plinth")
        gaps = lot.pop("_gaps")
        lot["gaps"] = {k2: v for k2, v in gaps.items()}
        lot["roof"]["ridgeCap"] = 14.6 if lot["id"] == "D4-49" else None
    city["walls"] = [{"id": n, "line": [[p[0], p[1], z, float(g.surface(p[0], p[1])[0])] for p in resample(np.array(line, float), 4.0)],
                      "top": z, "thickness": 0.30} for n, z, line in plan["walls"]]
    south = {"id": "Court south wall", "line": [[289, 271, 13, 10], [300, 271, 13, 10]], "top": 13.0, "thickness": 0.30}
    north = [{"id": "Court north wall west", "line": [[282, 247, 13, 10], [289.5, 247, 13, 10]], "top": 13.0, "thickness": 0.30},
             {"id": "Court north wall east", "line": [[295.5, 247, 13, 10], [300, 247, 13, 10]], "top": 13.0, "thickness": 0.30}]
    city["walls"] += [south, *north]
    walls = {w["id"]: w for w in city["walls"]}
    # Keep the round inlet window. Two lower openings frame the estuary to the right
    # of the beacon. The built court wall sits 15 cm east of the survey alignment.
    walls["Bank wall"]["openings"] = [
        {"id": "SJ-03-court", "shape": "rect", "from": [277.2, 265.52], "to": [277.2, 266.52],
         "mesh_from": [277.35, 265.45], "mesh_to": [277.35, 266.45], "sill": 10.76, "head": 11.39}]
    walls["Slip screen"]["openings"] = [
        {"id": "Slip window", "shape": "round", "from": [277.31, 252.23], "to": [275.57, 253.58], "sill": 10.9, "head": 13.1},
        {"id": "SJ-03-slip", "shape": "rect", "from": [271.8, 268.17], "to": [271.8, 269.45], "sill": 10.44, "head": 11.27}]
    # Short angled returns hide the court from the bridge and the bank approach.
    for name, parent, top, line in [
        ("Court reveal", "Bank wall", 12.2, [(277.35, 266.55), (276.15, 267.10)]),
        ("Slip reveal", "Slip screen", 12.0, [(271.8, 269.55), (269.8, 270.56)]),
    ]:
        city["walls"].append({"id": name, "parent": parent, "top": top, "thickness": .14,
                              "line": [[e, s, top, float(g.surface(e, s)[0])] for e, s in line]})
    city["covers"] = [{"id": n, "e": x, "s": y, "w": w, "d": d, "top": z, "clear": 3.4,
                       "floor": [10.0, 10.0] if n == "West walk" else [10.8, 10.0]} for n, x, y, w, d, z in plan["covers"]]
    city["retaining"] = walls_from_steps(city, g, grid, rings)
    city["banks"] = bank_rows(rings, g)
    city["piers"] = piers()
    city["crossings"] = crossings(rings)
    city["profile"] = [{"e": p[0], "s": p[1], "h": p[2], "name": p[3], "d": p[4]} for p in prof]
    city["stations"] = stations(g)
    city["trees"] = [[x, y, float(g.surface(x, y)[0]), r] for x, y, r in plan["trees"]]
    city["roofLinks"] = plan["edges"]
    city["rill"] = rill(g)
    # openings in the ground mesh that masonry lines; the walking surface over them is unchanged
    city["shafts"] = [{"id": "Village well", "e": 361.60, "s": 154.60, "radius": 0.80, "floor": 20.5}]
    city["conflicts"] = CONFLICTS
    write_grid(data)
    city = clean(city)
    for x in city["lots"]:
        x.update(exact[x["id"]])
    write_json(SOURCE / "city.json", city)
    return city


def piers():
    west = [("West pier", [[49, 220], [15, 209]]), ("Hoist pier", [[42, 237], [8, 231]]), ("Yard pier", [[63, 279], [25, 285]]),
            ("South pier", [[55, 300], [26, 310]])]
    rows = [{"id": n, "width": 4.0, "line": [[*p, 1.9] for p in ln]} for n, ln in west]
    rows.append({"id": "Teahouse landing", "width": 4.0, "line": [[BOAT_FOOT + .20, 208, 0.8], [243, 208, 0.8]]})
    # The timber approach crosses the BK-11 coping at +4. All descending treads sit over water.
    rows.append({"id": "East quay pier", "width": 4.0,
                 "line": [[213.5, 263, 4.0], [217.42, 263, 1.6], [223.9, 263, 1.6]], "risers": 14, "going": 0.28})
    rows.append({"id": "Inlet overlook nose", "width": 3.0, "line": [[260.5, 243, 10.0], [258, 243, 10.0]], "guard": True})
    return rows


def crossings(rings):
    s_pts, s_fl = south_profile()
    n_cut = water_cut((140, 184), (141, 126), {"mainland": rings["mainland"], "island": rings["island"]})
    s_cut = water_cut((162, 325), (183, 388), {"mainland": rings["mainland"], "island": rings["island"]})
    nav = {"width": 8.0, "height": 5.0}
    return [
        {"id": "North", "name": "Freight bridge", "width": 6.0, "stepped": False, "centre": [140.434, 158.827], "yaw": 0.988,
         "water": n_cut[0], "seats": [[*n_cut[1]], [*n_cut[2]]], "between": 47.0, "spans": [13.5, 2.0, 16.0, 2.0, 13.5],
         "deck": north_profile(), "approach": [[118, 217, 3.6], [140, 184, 6.23]], "crest": 7.9, "navigation": nav,
         "soffit": {"side": {"springing": 1.9, "crown": 4.75}, "centre": {"springing": 2.1, "crown": 6.5}},
         "piers": [{"offset": -9.0, "length": 12.0, "thick": 2.0}, {"offset": 9.0, "length": 12.0, "thick": 2.0}]},
        {"id": "South", "name": "Pilgrim arch", "width": 5.0, "stepped": True, "centre": [168.634, 344.902], "yaw": -18.435,
         "water": s_cut[0], "seats": [[162.78, 327.35], [176.03, 367.09]], "between": 41.9, "spans": [8.5, 20.0, 13.4],
         "deck": s_pts, "flights": s_fl, "crown": 8.0, "crownLength": 8.0, "navigation": nav,
         "soffit": {"centre": {"springing": 1.5, "crown": 6.75}}}]


def stations(g):
    z = lambda e, s: float(g.surface(e, s)[0])
    walk = [(210, 367), (250, 307), (264, 286), (274, 271), (274, 259), (280, 259)]
    return [
        {"id": "SJ-01", "e": 168.634, "s": 344.902, "h": 8.0, "look": [183, 388, 5.6],
         "path": [[168.634, 344.902, 8.0], [176.03, 367.09, 5.6], [183, 388, 5.6]]},
        {"id": "SJ-02", "e": 210, "s": 367, "h": 6.4, "look": [230, 337, 7.2], "path": [[e, s, z(e, s)] for e, s in walk]},
        {"id": "SJ-03", "e": 291, "s": 259, "h": 10.0, "look": [151, 470, 34.0],
         "path": [[291, 259, 10.0], [285, 259, 10.0], [282, 259, 10.0]]},
        {"id": "SJ-04", "e": 291, "s": 259, "h": 10.0, "look": [312, 259, 12.2],
         "path": [[291, 259, 10.0], [302, 259, 10.0], [304, 259, 10.9], [312, 259, 10.9]]},
        {"id": "SJ-05", "e": 293.5, "s": 227.35, "h": z(293.5, 227.35), "look": [341, 234, 16.5],
         "path": [[293.5, 227.35, z(293.5, 227.35)], [310, 229.7, z(310, 229.7)]]}]


def rill(g):
    """Irrigation rill down the uphill edge of the terrace roads, from the orchard to the well, then to the inlet side."""
    raw = [(414.8, 30), (392, 79), (386.5, 85.6), (360, 95.2), (338.6, 102.8), (353.2, 119.3), (366, 142), (359, 146.5)]
    pts = resample(np.array(raw, float), 4.0)
    return {"id": "Orchard rill", "width": 0.5, "line": [[*p, float(g.surface(p[0], p[1])[0])] for p in pts]}


def write_grid(data):
    GRID.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(GRID, **data)


CONFLICTS = [
    {"id": "north-approach", "document": "+3.6 m at the island bridgehead, +7.9 m crest, cart route",
     "problem": "3.6 to 7.9 m over the 25 m between E140 S184 and the crest is 17 %.",
     "resolved": "The +3.6 m point is the foot of the approach at E118 S217. The ramp climbs at 6.6 % through +6.23 m at E140 S184 to the +7.9 m crest over the boat."},
    {"id": "bank-wall", "document": "Bank wall is a retaining wall with its top at +15 m",
     "problem": "The section B ground 5 m behind it is +8.4 to +6 m, so nothing at +15 m is retained.",
     "resolved": "The wall keeps its line and +15 m top. An earth backing rises to about +11.6 m, 1.5 m behind its lane face, and falls to the section level at the ray."},
    {"id": "watch-court", "document": "Section B passes +18 to +23 m across the Watch court, which is drawn level",
     "problem": "A level court cannot follow the section.",
     "resolved": "Watch court +20 m, 24 risers to the +24 m beacon terrace. Ground stays at least 10 m below the sightline."},
    {"id": "headland-climb", "document": "Pilgrim climb from +5.6 to +24 m in 119 m of drawn street",
     "problem": "Average 15 %, up to 30 % on the last legs.", "resolved": "Public flights with rises at most 0.18 m and rests. Not a cart route."},
    {"id": "boat-stair", "document": "Water stair from E271 to E252, at S208",
     "problem": "The 19 m run cannot fit 56 goings and four 1.5 m rests.",
     "resolved": "Extend the stair to E250.44 over the pier apron. The 56 risers span 10 m vertically with 0.26 m goings."},
    {"id": "garden-road", "document": "D5 at +32 m by long bends",
     "problem": "215 m of drawn road climbs 18.4 m: 8.6 % average.", "resolved": "Carrier road at 8.3 to 8.8 %."}]


if __name__ == "__main__":
    import time
    t = time.time()
    c = build()
    print(f"{len(c['lots'])} lots, {len(c['streets'])} streets, {len(c['stairs'])} flights, {len(c['retaining'])} wall runs, "
          f"{len(c['banks'])} banks in {time.time() - t:.1f}s")
