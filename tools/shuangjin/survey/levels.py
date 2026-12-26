"""Street levels. One height per junction, solved along the whole street graph, then cut into flights where it is steep.

FIXED levels come from the documents. TARGET levels are my reading of the drawn form lines. The solver smooths between
them under a gradient limit, so every street that meets at a point agrees about its height.
"""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.survey.geom import seg_dist

# The study's contour interval fixes the positions of the existing terraces and
# door approaches. Each interval can contain several physical steps.
CONTOUR = 0.20
MAX_RISE, MIN_GOING = 0.18, 0.26
CART_GRADE, LANE_GRADE = 0.088, 0.095   # above LANE_GRADE a lane is cut into flights
REST_GRADE = 0.025
FLIGHT = 12

# Streets by index in the Study 02 dataset.
CART = {0, 1, 3}
NAMES = {0: "Freight road", 1: "Upper bank", 2: "Packing lane", 3: "Garden road", 4: "Terrace lane", 5: "Pilgrim climb",
         6: "Quay lane", 7: "South wharf", 8: "Market loop", 9: "North quay", 13: "Bank quay", 14: "Customs street",
         19: "Bypass", 20: "Accountants' rise", 21: "Well loop", 25: "Inlet overlook", 26: "Bank walk", 27: "Workshop bend",
         37: "Cliff lane", 40: "Shrine lane", 43: "Tea gallery", 44: "West walk", 45: "Well court cut", 47: "Boat stair",
         48: "Headland loop", 55: "Water stair", 58: "High street"}
PATHS = {30, 31, 34, 36, 40, 41, 42, 48, 49, 52}

FIXED = {
    # D1 apron, D2 market
    (82, 229): 2.0, (55, 226): 2.0, (42, 236): 2.0, (60, 259): 2.0, (69, 271): 2.0, (63, 299): 2.0, (118, 217): 3.6,
    (162, 325): 4.0, (178, 284): 4.0, (150, 277): 4.0, (149, 249): 4.0, (162, 245): 4.0, (196, 242): 4.0, (200, 268): 4.0,
    (194, 294): 4.0, (187, 213): 4.0, (143, 214): 4.0,
    # North crossing: +3.6 at the foot of the approach, +7.9 over the boat, +8 at the scales
    (140, 184): 6.23, (141, 126): 8.0, (178, 93): 8.0, (131, 91): 8.0,
    # Walk profile
    (183, 388): 5.6, (210, 367): 6.4, (274, 271): 10.0, (274, 259): 10.0, (280, 259): 10.0, (280, 243): 10.0,
    (280, 275): 10.0, (258, 243): 10.0, (249, 208): 0.8, (271, 208): 10.8, (294, 206): 10.8, (294, 216): 10.8,
    (291, 247): 10.0,
    (291, 227): 10.55, (291, 243): 10.11,   # tea gallery falls +10.8 to +10 between S218 and S247
    (209, 415): 8.0, (179, 431): 12.0, (179, 451): 20.0,   # section B, ground under the beacon ray
    (324, 262): 12.80,   # level with the terrace lane it runs beside
    (349, 156): 24.0, (387, 82): 32.0, (159, 470): 24.0, (159, 481): 24.0,
}
TARGET = {
    (98, 257): 3.2, (96, 277): 3.0, (96, 302): 2.8, (120, 285): 3.7, (112, 315): 3.3, (145, 318): 4.0, (105, 237): 3.0,
    (83, 201): 2.6, (125, 195): 4.6, (153, 200): 5.0,
    (104, 112): 7.8, (71, 117): 7.0, (55, 89): 7.0, (98, 81): 8.0, (86, 56): 8.4, (121, 65): 8.6, (137, 51): 9.2,
    (178, 34): 10.4, (184, 74): 9.6, (220, 78): 9.6, (215, 99): 9.0, (185, 118): 8.4, (132, 111): 8.0, (235, 33): 12.4,
    (257, 67): 12.8, (250, 107): 11.4, (246, 143): 11.3, (279, 165): 13.4,
    (331, 155): 18.0, (308, 133): 20.8, (355, 122): 25.0, (337, 99): 27.4, (413, 27): 33.4, (376, 11): 30.0,
    (310, 3): 24.4, (251, -23): 19.0, (405, 133): 30.0, (367, 170): 21.5, (395, 202): 21.0, (341, 234): 14.6,
    (320, 276): 12.0, (293, 74): 17.0, (310, 109): 20.6, (366, 58): 30.6, (378, 35): 32.0, (318, 62): 21.0,
    (301, 35): 19.0, (368, 144): 24.0, (431, 170): 30.5, (422, 210): 25.5, (351, 198): 17.5,
    (322, 201): 14.5, (317, 218): 13.0, (313, 166): 15.4, (323, 242): 12.6,
    (304, 282): 10.9, (302, 306): 9.7, (267, 324): 8.0, (232, 372): 6.8, (361, 268): 14.6,
    (345, 312): 13.6, (319, 345): 13.2, (287, 366): 11.0, (279, 403): 12.0, (248, 420): 10.6, (249, 395): 9.6, (321, 416): 16.5, (334, 381): 17.5, (314, 459): 16.5,
    (277, 467): 14.5, (215, 454): 14.0, (224, 481): 15.0, (251, 494): 13.5, (189, 486): 20.5, (133, 456): 20.0,
    (116, 477): 20.0, (126, 484): 20.5, (158, 398): 6.2, (110, 393): 6.6, (82, 405): 6.8,
}
COURT_LEVEL = {"Practice": 10.0, "Inspection": 8.0, "Council": 9.6, "Freight": 2.0, "Market": 4.0, "Well": 24.0,
               "Watch": 20.0, "Quay": 4.0, "Tea": 10.8}


GALLERY = (289.3, 218.0, 295.7, 247.0)         # tea gallery floor, one plane from +10.8 to +10.0


def gallery_level(s: float) -> float:
    return 10.8 - 0.8 * min(1.0, max(0.0, (s - GALLERY[1]) / (GALLERY[3] - GALLERY[1])))


def key(p) -> tuple[float, float]:
    return (round(float(p[0]), 3), round(float(p[1]), 3))


def _clip(a, b, r):
    """Parameter interval of segment ab inside rectangle r = (x, y, w, h)."""
    t0, t1 = 0.0, 1.0
    for k, (lo, hi) in enumerate(((r[0], r[0] + r[2]), (r[1], r[1] + r[3]))):
        d = b[k] - a[k]
        if abs(d) < 1e-12:
            if not lo - 1e-9 <= a[k] <= hi + 1e-9:
                return None
            continue
        u, v = sorted(((lo - a[k]) / d, (hi - a[k]) / d))
        t0, t1 = max(t0, u), min(t1, v)
    return (t0, t1) if t1 - t0 > 1e-6 else None


def network(plan: dict) -> tuple[list[list[tuple[float, float]]], dict]:
    """Polylines split wherever another street ends on them or a court edge crosses them."""
    lines = [[key(p) for p in pts] for _, pts in plan["streets"]]
    ends = {q for ln in lines for q in ln} | {key(p[:2]) for p in plan["profile"] if p[3] not in ("Market", "North seat", "Crown", "South seat")}
    fixed: dict[tuple[float, float], float] = {}
    out = []
    for i, ln in enumerate(lines):
        new = [ln[0]]
        for a, b in zip(ln, ln[1:]):
            ts: dict[float, tuple[float, float]] = {}
            for q in ends:
                if q not in (a, b):
                    d, t = seg_dist(a, b, q[0], q[1])
                    if float(d) < 0.06 and 1e-4 < float(t) < 1 - 1e-4:
                        ts[float(t)] = q
            if i not in (26, 44):   # the west walk skirts the practice floor, it does not enter it
                for name, *r in plan["courts"]:
                    hit = _clip(a, b, r)
                    if hit:
                        for t in hit:
                            p = key((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                            near = next((q for q in (a, b, *ts.values()) if math.dist(p, q) < 0.8), None)
                            if near is None:
                                ts[t] = near = p
                            fixed[near] = COURT_LEVEL[name]
            if i in (22, 23, 24) and (a[0] - 296.0) * (b[0] - 296.0) < 0:      # side lanes meet the gallery floor at its edge
                t = (296.0 - a[0]) / (b[0] - a[0])
                ts[t] = key((296.0, a[1] + (b[1] - a[1]) * t))
                fixed[ts[t]] = round(gallery_level(ts[t][1]), 3)
            new += [ts[t] for t in sorted(ts)] + [b]
        out.append(new)
    return out, fixed


def solve(plan: dict) -> dict:
    """{'lines': [[(e, s)...]...], 'h': {(e, s): height}, 'grades': [...]}"""
    from scipy.optimize import minimize
    lines, court_fixed = network(plan)
    profile = {key(p[:2]): p[2] for p in plan["profile"]}
    fixed = {key(k): v for k, v in FIXED.items()}
    for k, v in court_fixed.items():
        fixed.setdefault(k, v)
    fixed.update({k: v for k, v in profile.items() if any(k in ln for ln in lines)})
    nodes = sorted({p for ln in lines for p in ln})
    free = [n for n in nodes if n not in fixed]
    idx = {n: i for i, n in enumerate(free)}
    target = {key(k): v for k, v in TARGET.items()}
    edges = {}
    for i, ln in enumerate(lines):
        for a, b in zip(ln, ln[1:]):
            k = tuple(sorted((a, b)))
            edges[k] = min(edges.get(k, 1.0), CART_GRADE if i in CART else 0.33)
    ea, eb = zip(*edges)
    ln_ = np.array([math.dist(a, b) for a, b in edges])
    lim = np.array(list(edges.values()))
    x0 = np.array([target.get(n, 10.0) for n in free])
    A = np.zeros((len(edges), len(free)))
    c = np.zeros(len(edges))
    for r, (a, b) in enumerate(edges):
        for n, sg in ((a, -1), (b, 1)):
            if n in idx:
                A[r, idx[n]] += sg
            else:
                c[r] += sg * fixed[n]
    hard = [r for r in range(len(edges)) if A[r].any()]
    wt = np.array([5.0 if n in target else 0.0 for n in free])

    def cost(x):
        g = (A @ x + c) / ln_
        over = np.maximum(np.abs(g) - 0.06, 0)
        f = np.sum(60 * ln_ * over ** 2 + 4 * ln_ * g ** 2) + np.sum(wt * (x - x0) ** 2)
        dg = (120 * ln_ * over * np.sign(g) + 8 * ln_ * g) / ln_
        return f, A.T @ dg + 2 * wt * (x - x0)

    cons = [{"type": "ineq", "fun": lambda x: (lim * ln_ - (A @ x + c))[hard], "jac": lambda x: -A[hard]},
            {"type": "ineq", "fun": lambda x: (lim * ln_ + (A @ x + c))[hard], "jac": lambda x: A[hard]}]
    res = minimize(cost, x0, jac=True, constraints=cons, method="SLSQP", options={"maxiter": 400, "ftol": 1e-9})
    h = dict(fixed)
    h.update({n: round(float(v), 2) for n, v in zip(free, res.x)})
    h = {k: v for k, v in h.items() if k in set(nodes)}
    return {"lines": lines, "h": h, "ok": bool(res.success), "fixed": {k for k in fixed}}


def flight(p, q, count: int) -> dict:
    """One flight between landing edges, including the top tread."""
    if type(count) is not int or not 1 <= count <= FLIGHT:
        raise ValueError(f"Invalid riser count between {p} and {q}: {count}")
    rise = abs(q[2] - p[2]) / count
    going = math.dist(p[:2], q[:2]) / count
    if not (0 < rise <= MAX_RISE + 1e-9 and going >= MIN_GOING - 1e-9):
        raise ValueError(f"Invalid stair between {p} and {q}: {count} rises of {rise:g}, going {going:g}")
    return {"from": p, "to": q, "risers": count, "rise": rise, "going": going}


def flights(a, b, ha: float, hb: float, doorways=()) -> tuple[list[list[float]], list[dict]]:
    """Keep the surveyed terrace levels and fit smaller steps between them."""
    run, rise = math.dist(a, b), hb - ha
    up = 1 if rise > 0 else -1

    def at(d, z):
        return [a[0] + (b[0] - a[0]) * d / run, a[1] + (b[1] - a[1]) * d / run, z]

    if b == (159, 470) and ha == 20:  # Last rise between the Watch court and the beacon terrace.
        lead = (run - 24 * MIN_GOING - 1.5) / 2
        if lead < 0:
            raise ValueError("Watch stair would extend beyond the court or beacon terrace")
        p, q = at(lead, ha), at(run / 2 - .75, 22.0)
        r, s = at(run / 2 + .75, 22.0), at(run - lead, hb)
        return [at(0, ha), p, q, r, s, at(run, hb)], [flight(p, q, 12), flight(r, s, 12)]

    # Retain grade breaks on the streets flanked by already levelled houses.
    span = 0.36
    n = max(1, int(round((abs(rise) - REST_GRADE * run) / (CONTOUR - REST_GRADE * span))))
    k = max(1, math.ceil(n / FLIGHT))
    while n * span + (k + 1) * 1.2 > run and span > 0.28:
        span -= 0.01
    rests = run - n * span
    slope = (abs(rise) - n * CONTOUR) / rests if rests > 0 else 0.0
    if abs(slope) > 0.06:
        n = int(round(abs(rise) / CONTOUR))
        slope = 0.0
        rests = run - n * span
    counts = [n // k + (1 if i < n % k else 0) for i in range(k)]
    rest = rests / (k + 1)
    if rest < 1.2 or not all(counts):
        raise ValueError(f"No room for stair landings between {a} and {b}")
    d, z, pts, rows = 0.0, ha, [at(0, ha)], []
    interval = (abs(rise) - slope * rests) / n
    for c in counts:
        start, low = d + rest, z + up * slope * rest
        d, z = start + c * span, low + up * c * interval
        p, q = at(start, low), at(d, z)
        steps = math.ceil(abs(z - low) / MAX_RISE)
        if steps <= FLIGHT:
            rows.append(flight(p, q, steps))
            pts.extend((p, q))
            continue

        # Split long flights with a 1.5 m level rest. Centre it on a side
        # entrance where present (D5-33), retaining its exact threshold height.
        fraction = .5
        for e, s in doorways:
            gap, t = seg_dist(p, q, e, s)
            if gap < .05 and 0 < t < 1:
                fraction = float(t)
                break
        mid, level = start + (d - start) * fraction, low + (z - low) * fraction
        left, right = at(mid - .75, level), at(mid + .75, level)
        # Borrow length from the adjacent gently sloping approaches.
        before, after = math.ceil(abs(level - low) / .17), math.ceil(abs(z - level) / .17)
        begin, end = mid - .75 - before * .28, mid + .75 + after * .28
        if begin < start - rest / 2 or end > d + rest / 2:
            raise ValueError(f"No room to split stair at {p}")
        first = at(begin, low + up * slope * (begin - start))
        last = at(end, z + up * slope * (end - d))
        rows.extend((flight(first, left, before), flight(right, last, after)))
        pts.extend((first, left, right, last))
    pts.append(at(run, hb))
    return pts, rows


if __name__ == "__main__":
    from tools.shuangjin.common.frame import load_plan
    net = solve(load_plan())
    print("solved", net["ok"], len(net["h"]), "junctions")
    for i, ln in enumerate(net["lines"]):
        row = []
        for a, b in zip(ln, ln[1:]):
            g = (net["h"][b] - net["h"][a]) / math.dist(a, b)
            row.append(f"{a[0]:g},{a[1]:g}={net['h'][a]:.2f} [{g * 100:+.1f}%]" + ("*" if abs(g) > LANE_GRADE else ""))
        print(i, " ".join(row), f"{ln[-1][0]:g},{ln[-1][1]:g}={net['h'][ln[-1]]:.2f}")
