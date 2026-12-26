"""Plan proofs on the resolved survey. Prints measured numbers and exits 1 on any failure.

  python -m tools.shuangjin.survey.verify
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict

import numpy as np

from tools.shuangjin.common.frame import load_city, load_plan
from tools.shuangjin.survey import drawing, ground
from tools.shuangjin.survey.build_city import JOINED
from tools.shuangjin.survey.geom import convex_overlap, door_point, inside, line_dist, lot_rect, resample, seg_dist, seg_hits
from tools.shuangjin.survey.levels import FLIGHT, MAX_RISE, MIN_GOING

FAILS: list[str] = []


def check(name, ok, detail):
    print(f"{'ok  ' if ok else 'FAIL'} {name:34s} {detail}")
    if not ok:
        FAILS.append(name)


def segments(city, decks=True):
    for st in city["streets"]:
        if decks or st["kind"] != "deck":
            for a, b in zip(st["points"], st["points"][1:]):
                if math.dist(a[:2], b[:2]) > 1e-6:
                    yield st, a, b


def poly_seg_dist(poly, a, b):
    """Shortest distance between a convex polygon and a segment."""
    if inside(poly, np.array([a[0]]), np.array([a[1]]))[0]:
        return 0.0
    best = 1e9
    for p, q in zip(poly, np.roll(poly, -1, axis=0)):
        if seg_hits(a[:2], b[:2], p, q):
            return 0.0
        best = min(best, float(seg_dist(a, b, *p)[0]), float(seg_dist(p, q, a[0], a[1])[0]), float(seg_dist(p, q, b[0], b[1])[0]))
    return best


def fits(city, plan, g):
    lots = city["lots"]
    check("213 footprints", len(lots) == 213, f"{len(lots)}")
    keep = all(all(a[k] == b[k] for k in ("id", "use", "e", "s", "yaw", "w", "d", "storeys", "door", "te", "ts"))
               for a, b in zip(sorted(lots, key=lambda x: x["id"]), sorted(plan["lots"], key=lambda x: x["id"])))
    # load_plan carries more decimals than city.json for the joined rows
    dev = max(max(abs(a[k] - b[k]) for k in ("e", "s", "yaw", "te", "ts"))
              for a, b in zip(sorted(lots, key=lambda x: x["id"]), sorted(plan["lots"], key=lambda x: x["id"])))
    check("plan values unchanged", keep or dev < 1e-6, f"largest difference {dev:.1e}")
    wet, shore_gap = [], 1e9
    for x in lots:
        r = lot_rect(x)
        p = resample(np.vstack([r, r[:1]]), 0.5)
        if not g.land(p[:, 0], p[:, 1]).all():
            wet.append(x["id"])
        shore_gap = min(shore_gap, min(float(line_dist(ring, p[:, 0], p[:, 1], True).min()) for ring in g.rings.values()))
    check("lots on land", not wet, f"{213 - len(wet)}/213, closest wall to water {shore_gap:.2f} m {wet}")
    joined = {frozenset(p) for p in JOINED}
    hits, near = [], 1e9
    for i, a in enumerate(lots):
        for b in lots[i + 1:]:
            if math.dist((a["e"], a["s"]), (b["e"], b["s"])) > 40:
                continue
            ra, rb = lot_rect(a), lot_rect(b)
            if convex_overlap(ra, rb, 1e-3):
                hits.append((a["id"], b["id"]))
            elif frozenset((a["id"], b["id"])) not in joined:
                d = min(min(float(line_dist(np.vstack([rb, rb[:1]]), *p)) for p in ra), min(float(line_dist(np.vstack([ra, ra[:1]]), *p)) for p in rb))
                if d < near:
                    near, pair = d, (a["id"], b["id"])
    check("no lot/lot overlap", not hits, f"closest separate walls {near:.2f} m {pair} {hits}")
    cut, clear, who = [], 1e9, ""
    for x in lots:
        r = lot_rect(x)
        for st, a, b in segments(city):
            if min(abs(x["e"] - a[0]), abs(x["e"] - b[0]), abs(x["e"] - (a[0] + b[0]) / 2)) > 60:
                continue
            d = poly_seg_dist(r, a, b) - st["width"] / 2
            if d < clear:
                clear, who = d, f"{x['id']} / {st['id']} {st['name']}"
            if d < -1e-6:
                cut.append((x["id"], st["id"], round(d, 2)))
    check("full street widths clear of walls", not cut, f"tightest wall to street edge {clear:.2f} m at {who} {cut[:6]}")
    bad = [(x["id"], k) for x in lots for k, v in x["eaves"].items() if v < 0 or v > 1.5]
    n = sum(v < 0.25 for x in lots for v in x["eaves"].values())
    check("eaves inside the rule", not bad, f"{n} sides under 0.25 m, {sum(v >= .99 for x in lots for v in x['eaves'].values())} at 1 m or more")


def ways(city, g):
    lots = city["lots"]
    short, far = [], 0
    for x in lots:
        d = min(float(seg_dist(a, b, x["te"], x["ts"])[0]) - st["width"] / 2 for st, a, b in segments(city))
        c = min(max(c["e"] - x["te"], x["te"] - c["e"] - c["w"], c["s"] - x["ts"], x["ts"] - c["s"] - c["d"]) for c in city["courts"])
        d = min(d, c)
        far = max(far, d)
        if d > 0.05:
            short.append((x["id"], round(d, 2)))
    check("door approach ends on public way", not short, f"largest gap {far:.2f} m {short}")
    steep = []
    for x in lots:
        p = np.linspace(door_point(x), (x["te"], x["ts"]), 40)
        z = g.surface(p[:, 0], p[:, 1])[0]
        rise = x["floor"] - z.min()
        jump = float(np.abs(np.diff(z)).max())
        if jump > MAX_RISE or rise > 1.25 or rise < 0.10:
            steep.append((x["id"], round(jump, 2), round(rise, 2)))
    check("door approach walkable", not steep, f"no step over {MAX_RISE} m on the path, floor above path 0.10 to 1.25 m {steep}")
    # connected network over street capsules, courts and decks
    segs = [(st["width"] / 2, a, b) for st, a, b in segments(city)]
    parent = list(range(len(segs) + len(city["courts"])))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i, (r, a, b) in enumerate(segs):
        for j, (q, c, d) in enumerate(segs[:i]):
            if seg_hits(a[:2], b[:2], c[:2], d[:2]) or min(float(seg_dist(a, b, *c[:2])[0]), float(seg_dist(a, b, *d[:2])[0]),
                                                           float(seg_dist(c, d, *a[:2])[0]), float(seg_dist(c, d, *b[:2])[0])) < 0.05:
                parent[find(i)] = find(j)
        for k, c in enumerate(city["courts"]):
            box = np.array([(c["e"], c["s"]), (c["e"] + c["w"], c["s"]), (c["e"] + c["w"], c["s"] + c["d"]), (c["e"], c["s"] + c["d"])], float)
            if poly_seg_dist(box, a, b) <= r:
                parent[find(i)] = find(len(segs) + k)
    n = len({find(i) for i in range(len(parent))})
    check("public network connected", n == 1, f"{len(segs)} runs and {len(city['courts'])} courts in {n} component(s)")
    # heights agree at every shared junction
    at = defaultdict(list)
    for st, a, b in segments(city):
        for p in (a, b):
            at[round(p[0], 2), round(p[1], 2)].append(p[2])
    gap = max(max(v) - min(v) for v in at.values())
    check("junction heights agree", gap < 0.011, f"largest mismatch {gap:.3f} m over {len(at)} points")
    worst = defaultdict(lambda: (0.0, ""))
    for st, a, b in segments(city):
        grade = abs(b[2] - a[2]) / math.dist(a[:2], b[:2])
        k = "stair" if st["kind"] == "stair" else "stepped bridge" if st["source"] == 58 and st["kind"] == "deck" else \
            "cart route" if st["cart"] else "carrier road" if st["source"] == 3 else "walking street"
        worst[k] = max(worst[k], (grade, f"{st['id']} {st['name']}"))
    print("     steepest: " + ", ".join(f"{k} {v[0] * 100:.1f}% ({v[1]})" for k, v in sorted(worst.items())))
    check("cart route gradient", worst["cart route"][0] <= 0.081, f"{worst['cart route'][0] * 100:.1f}% from the hoist to the teahouse")
    check("streets under 10 %", max(worst["walking street"][0], worst["carrier road"][0]) <= 0.10, "steeper legs are stairs")
    stairs(city)


def valid_flight(f, bridge=False):
    """Check the actual profile as well as its rounded millimetre metadata."""
    n = f["risers"]
    if type(n) is not int or not 1 <= n <= FLIGHT:
        return False
    modules = n - 1 if bridge else n  # The bridge's final riser ends on its landing.
    height = abs(f["to"][2] - f["from"][2])
    run = math.dist(f["from"][:2], f["to"][:2])
    return (0 < modules and 0 < f["rise"] <= MAX_RISE
            and f["going"] >= MIN_GOING and 0 < height <= MAX_RISE * n + 1e-9
            and run >= MIN_GOING * modules - .002
            and abs(height - n * f["rise"]) <= .001 + n * .0005
            and abs(run - modules * f["going"]) <= .002 + modules * .0005)


def stairs(city):
    flights = city["stairs"]
    rows = {(f["street"], tuple(f["from"]), tuple(f["to"])): f for f in flights}
    bad = [f["id"] for f in flights if not valid_flight(f) or f["width"] < 2]
    if len(rows) != len(flights) or len({f["id"] for f in flights}) != len(flights):
        bad.append("duplicate flight")
    for st in city["streets"]:
        if st["kind"] != "stair":
            continue
        previous_flight = False
        for a, b in zip(st["points"], st["points"][1:]):
            row = rows.pop((st["id"], tuple(a), tuple(b)), None)
            if row is not None:
                if row["width"] != st["width"] or previous_flight:
                    bad.append(row["id"])
            elif abs(b[2] - a[2]) > .06 * math.dist(a[:2], b[:2]) + .001:
                bad.append(f"{st['id']} unstepped drop at {a}")
            previous_flight = row is not None
    bad.extend(f["id"] for f in rows.values())
    check("public stairs", bool(flights) and not bad,
          f"{len(flights)} flights, {sum(f['risers'] for f in flights)} risers, max rise "
          f"{max((f['rise'] for f in flights), default=0):.3f} m {bad}")

    for sid, counts in (("ST-47", [11, 11, 12, 11, 11]), ("ST-55b", [11, 11]), ("ST-05d", [12, 12])):
        run = [f for f in flights if f["street"] == sid]
        rests = [(a["to"], b["from"]) for a, b in zip(run, run[1:])]
        ok = [f["risers"] for f in run] == counts and all(
            a[2] == b[2] and abs(math.dist(a, b) - 1.5) < .002 for a, b in rests)
        if sid == "ST-47" and ok:
            landing = next(p for p in city["piers"] if p["id"] == "Teahouse landing")
            ok = (run[0]["from"] == [271, 208, 10.8] and run[-1]["to"] == [250.44, 208, .8]
                  and landing["line"][0] == [250.64, 208, .8])
        check(f"{sid} flights and landings", ok, f"{sum(f['risers'] for f in run)} risers, {len(rests)} level rests")

    south = next(c for c in city["crossings"] if c["id"] == "South")
    arch = south["flights"]
    ok = ([f["risers"] for f in arch] == [12, 12, 7, 7] and all(valid_flight(f, bridge=True) for f in arch)
          and all(f["from"] in south["deck"] and f["to"] in south["deck"] for f in arch)
          and arch[1]["to"][2] == arch[2]["from"][2] == 8 and abs(math.dist(arch[1]["to"], arch[2]["from"]) - 8) < .002)
    check("south arch flights and crown", ok, f"{[f['risers'] for f in arch]} risers at an 8 m level crown")
    quay = next(p for p in city["piers"] if p["id"] == "East quay pier")
    a, b = quay["line"][:2]
    check("east quay stair", 0 < abs(a[2] - b[2]) <= MAX_RISE * quay["risers"] and quay["going"] >= MIN_GOING
          and abs(math.dist(a[:2], b[:2]) - quay["risers"] * quay["going"]) < .002,
          f"{quay['risers']} risers, {quay['going']:.2f} m going")


def levels(city, plan, g):
    lots = city["lots"]
    low = [(x["id"], round(x["floor"] - x["gradeMax"], 2)) for x in lots if x["floor"] < x["gradeMax"] + 0.10]
    high = max(x["floor"] - x["gradeMin"] for x in lots)
    check("floors above grade, none buried", not low, f"least {min(x['floor'] - x['gradeMax'] for x in lots):.2f} m, greatest plinth {high:.2f} m {low}")
    z = lambda e, s: float(g.surface(e, s)[0])
    prof = [(p["name"], p["h"], z(p["e"], p["s"])) for p in city["profile"] if p["name"] not in ("Crown", "North seat", "South seat")]
    err = max(abs(a - b) for _, a, b in prof)
    if err > 0.03:
        print("     ", prof)
    check("measured walk levels", err < 0.03, f"{len(prof)} ground stations, largest error {err:.3f} m")
    known = {"D1 82/229": (82, 229, 2), "D2 178/284": (178, 284, 4), "D3 178/93": (178, 93, 8), "D4 291/259": (291, 259, 10),
             "D5 387/82": (387, 82, 32), "D6 tower door": (159, 470, 24), "stair head": (271, 208, 10.8),
             "tea gallery N": (294, 206, 10.8), "tea gallery S": (291, 247, 10)}
    err = {k: z(e, s) - h for k, (e, s, h) in known.items()}
    check("district levels", max(map(abs, err.values())) < 0.05, ", ".join(f"{k} {known[k][2] + v:+.2f}" for k, v in err.items()))
    north = next(c for c in city["crossings"] if c["id"] == "North")["deck"]
    check("north crest", abs(max(p[2] for p in north[:-1]) - 7.95) < 0.1, f"+{north[0][2]:.2f} at the bridgehead, +{next(p[2] for p in north if abs(p[1] - 158.827) < .1):.2f} over the boat, +{north[-1][2]:.2f} at the scales")
    ray = city["sightline"]
    a, b = np.array(ray["from"][:2]), np.array(ray["to"][:2])
    dev = [(d, h, z(*(a + (b - a) * d / ray["length"]))) for d, h in ray["horizon"]]
    print("     section B ground (doc/survey): " + ", ".join(f"{d:g} m {h:g}/{v:.1f}" for d, h, v in dev))


def masonry(city, g):
    """Every step in the finished ground over half a metre must have a wall, quay, berm or earth bank recorded on it."""
    from tools.shuangjin.survey.build_city import contour_pieces, street_outline
    pieces = street_outline(city["streets"], city["courts"], g.rings) + contour_pieces(g.base)
    polys = [np.array(t["poly"], float) for t in city["terraces"]]
    polys += [np.array([(c["e"], c["s"]), (c["e"] + c["w"], c["s"]), (c["e"] + c["w"], c["s"] + c["d"]), (c["e"], c["s"] + c["d"])], float) for c in city["courts"]]
    polys += [lot_rect(x, x["pad"]["margin"]) for x in city["lots"]]
    for p in polys:
        r = resample(np.vstack([p, p[:1]]), 1.0)
        pieces += list(zip(r, r[1:]))
    a, b = np.array([p[0] for p in pieces]), np.array([p[1] for p in pieces])
    ln = np.hypot(*(b - a).T)
    a, b, ln = a[ln > .02], b[ln > .02], ln[ln > .02]
    m, n = (a + b) / 2, np.stack([(b - a)[:, 1], -(b - a)[:, 0]], 1) / ln[:, None]
    z0, k0 = g.surface(*(m + n * .05).T)
    z1, k1 = g.surface(*(m - n * .05).T)
    tall = (np.abs(z0 - z1) > 0.5) & (k0 > 0) & (k1 > 0) & ~((k0 == 6) & (k1 == 6))
    near = np.full(len(m), 9.0)
    for r in city["retaining"]:
        q = np.array(r["line"])
        lo, hi = q.min(0)[:2] - 1, q.max(0)[:2] + 1
        i = np.flatnonzero(tall & np.all((m >= lo) & (m <= hi), axis=1))
        if len(i):
            near[i] = np.minimum(near[i], line_dist(q, m[i, 0], m[i, 1]))
    open_ = tall & (near > 0.12)
    where = [(round(float(x), 1), round(float(y), 1), round(float(abs(p - q)), 1)) for (x, y), p, q in zip(m[open_], z0[open_], z1[open_])]
    total, bare = float(ln[tall].sum()), float(ln[open_].sum())
    check("steps over 0.5 m have masonry", bare < 0.01 * total, f"{total:.0f} m of steps, {bare:.1f} m without a line {where[:8]}")


def verges(city, g):
    """Soil beside every walked edge is flush, or a wall is recorded there."""
    from tools.shuangjin.survey.build_city import street_outline
    p = np.array([(a, b) for a, b in street_outline(city["streets"], city["courts"], g.rings)])
    ln = np.hypot(*(p[:, 1] - p[:, 0]).T)
    p, ln = p[ln > .02], ln[ln > .02]
    m, n = p.mean(1), np.stack([(p[:, 1] - p[:, 0])[:, 1], -(p[:, 1] - p[:, 0])[:, 0]], 1) / ln[:, None]
    wall = np.full(len(m), 9.0)
    for r in city["retaining"]:
        q = np.array(r["line"])
        i = np.flatnonzero(np.all((m >= q.min(0)[:2] - 1) & (m <= q.max(0)[:2] + 1), axis=1))
        if len(i):
            wall[i] = np.minimum(wall[i], line_dist(q, m[i, 0], m[i, 1]))
    for off in (0.05, 0.40):
        worst, bad, total = 0.0, 0.0, 0.0
        z0, k0 = g.surface(*(m + n * .03).T)
        z1, k1 = g.surface(*(m - n * .03).T)
        for sg, kin, kout, zin in ((1, k1, k0, z1), (-1, k0, k1, z0)):
            z, k = g.surface(*(m + n * sg * off).T)
            ok = np.isin(kin, (3, 5)) & np.isin(kout, (1, 2)) & np.isin(k, (1, 2)) & (wall > 0.12 + off)
            gap = np.abs(z - zin)[ok]
            total += ln[ok].sum()
            bad += ln[ok][gap > 0.05].sum()
            worst = max(worst, float(gap.max(initial=0)))
        if off < .1:
            check("soil flush with paved edges", bad < 0.01 * total, f"{total:.0f} m of open edge, {bad:.1f} m off by more than 5 cm, worst {worst:.2f} m")
        else:
            print(f"     at 0.40 m from the edge: {bad / total * 100:.1f} % of {total:.0f} m differs by more than 5 cm")


def court_water_ray(city, g, yaw, distance):
    """From the court eye, through both screens to an actual point on the estuary."""
    ray = city["sightline"]
    p, eye = np.array(ray["from"][:2]), ray["eye"]
    tower = np.subtract(ray["to"][:2], p)
    if not 0 < yaw - math.degrees(math.atan2(tower[1], tower[0])) < 37.5:
        return False
    angle = math.radians(yaw)
    q = p + distance * np.array([math.cos(angle), math.sin(angle)])
    sea = next(w for w in city["water"]["polygons"] if w["id"] == "Estuary")
    if not inside(sea["outer"], *q) or any(inside(h, *q) for h in sea["holes"]):
        return False
    dz = city["water"]["level"] - eye
    through = set()
    for wall in city["walls"]:
        for a, b in zip(wall["line"], wall["line"][1:]):
            hit = seg_hits(p, q, a[:2], b[:2])
            if not hit or eye + dz * hit[0] > wall["top"]:
                continue
            opening = next((o for o in wall.get("openings", []) if o["shape"] == "rect"
                            and seg_hits(p, q, o["from"], o["to"])), None)
            if opening is None:
                return False
            # Both faces of the masonry must clear the ray, including any offset
            # of the built wall from the underlying terrain break line.
            lo = np.array(opening.get("mesh_from", opening["from"]))
            hi = np.array(opening.get("mesh_to", opening["to"]))
            half = np.array([hi[1] - lo[1], lo[0] - hi[0]]) * wall["thickness"] / (2 * math.dist(lo, hi))
            for side in (-half, half):
                cut = seg_hits(p, q, lo + side, hi + side)
                if not cut or not opening["sill"] < eye + dz * cut[0] < opening["head"]:
                    return False
            through.add(wall["id"])
    if through != {"Bank wall", "Slip screen"}:
        return False
    for lot in city["lots"]:
        r = lot_rect(lot)
        if any(seg_hits(p, q, a, b) for a, b in zip(r, np.roll(r, -1, axis=0))):
            return False
    t = np.linspace(0, 1, math.ceil(distance / .2) + 1)
    terrain = g.surface(*(p + t[:, None] * (q - p)).T)[0]
    return bool(np.all(terrain < eye + t * dz))


def views(city, g):
    screens = [([p[:2] for p in w["line"]], w["id"]) for w in city["walls"]]
    holes = [(np.array(o["from"][:2], float), np.array(o["to"][:2], float), o["sill"], o["head"], w["id"])
             for w in city["walls"] for o in w.get("openings", [])]
    cells = [(282.5 + i, 247.5 + j) for i in range(18) for j in range(24)]
    rects = [(x["id"], lot_rect(x)) for x in city["lots"]]

    def blocked(p, q, eye=None, floor=10.0, cut=True):
        """Any screen or building on the segment. With an eye height, a recorded opening only hides what its sill hides.

        A floor level with or above the eye is never seen, so such a sight line through an opening counts as hidden."""
        for line, wall in screens:
            for a, b in zip(line, line[1:]):
                hit = seg_hits(p, q, a, b)
                if not hit:
                    continue
                at = np.add(p, np.subtract(q, p) * hit[0])
                hole = next((o for o in (holes if cut else ()) if o[4] == wall and float(seg_dist(o[0], o[1], *at)[0]) < 0.03), None)
                if hole is None:
                    return True
                if eye is not None and (eye <= floor + 0.02 or not hole[2] < eye + (floor - eye) * hit[0] < hole[3]):
                    return True
        for _, r in rects:
            if any(seg_hits(p, q, a, b) for a, b in zip(r, np.roll(r, -1, axis=0))):
                return True
        return False
    for name, p, level in (("Crown", (168.634, 344.902), 8.0), ("Landing", (183, 388), 5.6)):
        n = sum(blocked(p, c) for c in cells)
        m = sum(blocked(p, c, level + 1.6) for c in cells)
        check(f"yard hidden from the {name.lower()}", n == m == 432, f"{n}/432 cells screened in plan, {m}/432 floor cells hidden from a "
              f"+{level + 1.6:.1f} m eye with {len(holes)} opening(s)")
    # the turn at the gate stays the reveal: no floor from the bank walk through an opening
    walk = resample(np.array([(p["e"], p["s"], p["h"]) for p in city["profile"] if p["name"] in
                              ("Lantern turn", "Freight stair", "Rain bend", "Tiled walk", "Wall end")], float), 2.0)
    rows = [(sum(not blocked(p[:2], c, p[2] + 1.6) for c in cells), sum(not blocked(p[:2], c, cut=False) for c in cells), p) for p in walk]
    more = max(a - b for a, b, _ in rows)
    first = next((p for a, _, p in rows if a), None)
    check("openings add no early view of the yard", more <= 0, f"at most {more} extra floor cells along the bank walk; first glimpse "
          + (f"at E{first[0]:.0f} S{first[1]:.0f}, {max(a for a, _, _ in rows)} of 432 cells at the wall end" if first is not None else "none"))
    n = sum(not blocked((280, 259), c) for c in cells)
    check("yard open at the gate", n == 432, f"{n}/432 cells clear from E280 S259")
    probes = [(152.5, 255), (152.75, 265), (152.75, 400), (153.5, 370), (153.5, 400)]
    lost = [r for r in probes if not court_water_ray(city, g, *r)]
    check("estuary through both screens", not lost, f"{len(probes) - len(lost)}/{len(probes)} clear in the survey, blocked yaw/range {lost}")
    ray = city["sightline"]
    a, b = np.array(ray["from"][:2]), np.array(ray["to"][:2])
    u = (b - a) / ray["length"]
    v = np.array([-u[1], u[0]])
    strip = np.array([a + v * 4, b - u * 5.8 + v * 4, b - u * 5.8 - v * 4, a - v * 4])
    hit, close = [], (9e9, "")
    for i, r in rects:
        if i == "D6-02":
            continue
        if convex_overlap(strip, r):
            hit.append(i)
        close = min(close, (min(poly_seg_dist(r, a, b), 1e9), i))
    check("beacon strip free of buildings", not hit, f"8 m x {ray['length']} m, nearest {close[1]} at {close[0]:.2f} m {hit}")
    returns = [w for w in city["walls"] if w.get("parent")]
    gap = min((float(seg_dist(a, b, *p[:2])[0]) - w["thickness"] / 2
               for w in returns for p in w["line"]), default=0)
    check("window returns clear of the strip", len(returns) == 2 and gap > ray["clear"], f"nearest edge {gap:.2f} m")
    c = city["covers"][0]
    corner = min(float(seg_dist(a, b, c["e"] + dx * c["w"], c["s"] + dy * c["d"])[0]) for dx in (0, 1) for dy in (0, 1))
    check("west walk roof clear of the strip", corner > 4, f"closest corner {corner:.2f} m")
    t, k = np.meshgrid(np.arange(0, ray["length"] - 6, 1.0), np.arange(-4, 4.01, 0.5))
    p = a + t[..., None] * u + k[..., None] * v
    z = g.surface(p[..., 0], p[..., 1])[0]
    sight = ray["eye"] + (ray["to"][2] - ray["eye"]) * t / ray["length"]
    m = sight - z
    i = np.unravel_index(m.argmin(), m.shape)
    check("ground under the sightline", m.min() > 1.4, f"least clearance {m.min():.2f} m at {t[i]:.0f} m")
    trees = [(x, y, r) for x, y, _, r in city["trees"] if float(seg_dist(a, b, x, y)[0]) < 4 + r * .5]
    check("planting clear of the strip", not trees, f"{len(trees)} crowns reach into it {trees}")
    wall = next(w for w in city["walls"] if w["id"] == "Bank wall")
    x = [seg_hits(a, b, p[:2], q[:2]) for p, q in zip(wall["line"], wall["line"][1:])]
    x = [h[0] * ray["length"] for h in x if h]
    if x:
        check("bank wall under the sightline", all(11.6 + 22.4 * d / ray["length"] > 15 for d in x), f"crosses at {x}")
    near = next(x for x in city["lots"] if x["id"] == "D4-49")
    rise = near["roof"]["pitch"]
    half = (near["d"] if near["roof"]["ridge"] == "w" else near["w"]) / 2
    ridge = near["floor"] + 3.3 + half * math.tan(math.radians(rise)) + 0.25
    check("D4-49 under +14.6", ridge <= 14.6, f"floor +{near['floor']:.2f}, ridge about +{ridge:.2f} at {rise} degrees and 3.3 m walls")


def pier_stair_clear(pier, g):
    """Test the descending run across its width. The approach alone may overlap the quay."""
    a, b = np.array(pier["line"][:2], float)[:, :2]
    normal = np.array([a[1] - b[1], b[0] - a[0]]) / math.dist(a, b)
    sides = np.linspace(-.5, .5, 9) * pier["width"]
    stations = np.linspace(a, b, 2 * pier["risers"] + 1)
    points = stations[:, None, :] + np.outer(sides, normal)
    return not g.land(*points.reshape(-1, 2).T).any()


def water(city, g):
    c = drawing.check()
    check("island and water cuts", True, f"island {c['island_m2']:.0f} m2, north {c['north'][0]:.1f} m, south {c['south'][0]:.1f} m")
    line = resample(np.array(city["water"]["skiff"], float), 1.0)
    keep = (line[:, 0] > 0)
    ok = ~g.land(line[:, 0], line[:, 1])
    check("skiff line over water", ok.all(), f"{len(line)} m of route")
    d = np.gradient(line, axis=0)
    d /= np.hypot(*d.T)[:, None]
    least = min(-float(g.surface(line[:, 0] + d[:, 1] * o, line[:, 1] - d[:, 0] * o)[0].max()) for o in np.arange(-4, 4.1, 1))
    check("skiff depth 2.5 m", least >= 2.5, f"least depth {least:.2f} m across an 8 m channel")
    for pier in city["piers"]:
        if pier.get("risers"):
            check(f"{pier['id']} stairs clear of quay", pier_stair_clear(pier, g),
                  f"{pier['risers']} risers from {pier['line'][0]} to {pier['line'][1]}")
    for cr in city["crossings"]:
        r = math.radians(cr["yaw"])
        u = np.array([-math.sin(r), math.cos(r)])
        a0 = np.array(cr["centre"])
        deck = np.array(cr["deck"])
        along = (deck[:, :2] - a0) @ u
        o = np.argsort(along)
        so = cr["soffit"]["centre"]
        half = 8.0 if cr["id"] == "North" else 10.0
        t = np.linspace(-4, 4, 33)
        # the drawn soffits are parabolas
        z = so["springing"] + (so["crown"] - so["springing"]) * (1 - (t / half) ** 2)
        dk = np.interp(t, along[o], deck[o, 2])
        check(f"{cr['id']} skiff opening 8 x 5 m", z.min() >= 5.0 and (dk - z).min() > 0.45,
              f"soffit {z.min():.2f} m at +/-4 m, {z.max():.2f} m at the crown, masonry above it {(dk - z).min():.2f} m")
        pier = min((abs(p["offset"]) - p["thick"] / 2 for p in cr.get("piers", [])), default=half)
        check(f"{cr['id']} supports outside the channel", pier >= 4, f"nearest support {pier:.1f} m from the axis")
        wet = [x["id"] for x in city["piers"] if min(float(seg_dist(x["line"][-2], x["line"][-1], *p)[0]) for p in line[keep]) < 4 + x["width"] / 2]
    check("piers clear of the skiff channel", not wet, f"{wet}")


def runtime(city):
    """Reads the pages back the way MurimConfigFileLoader does."""
    import hashlib
    import json
    from tools.shuangjin.survey.runtime_data import OUT, district_of, shelter_load
    bad, rows = [], defaultdict(list)
    for root in ("ShuangjinBuildings.json", "ShuangjinDoors.json"):
        if not (OUT / root).is_file():
            continue
        top = json.loads((OUT / root).read_bytes())
        for p in top["parts"]:
            raw = (OUT / f"SJ_{p['kind']}_D{p['district']}_{p['page']:02d}.json").read_bytes()
            page = json.loads(raw)
            if hashlib.sha256(raw).hexdigest() != p["sha256"] or len(raw) > 65536 or len(page["rows"]) != p["count"] or not 1 <= p["count"] <= 256 \
                    or any(page[k] != v for k, v in (("schemaVersion", top["schemaVersion"]), ("revision", top["revision"]), ("kind", p["kind"]), ("district", p["district"]), ("page", p["page"]))):
                bad.append(p)
            rows[p["kind"]] += page["rows"]
    dup = [k for k, v in rows.items() if len({r.get("id") or r.get("doorId") for r in v}) != len(v)]
    check("runtime pages", not bad and not dup, f"{ {k: len(v) for k, v in rows.items()} } hashes, counts and ids {bad} {dup}")
    wrong = [x["id"] for x in city["lots"] if district_of(x["e"], x["s"]) != int(x["id"][1])]
    check("district rectangles", not wrong, f"{213 - len(wrong)}/213 lots {wrong}")
    check("shelter grid", len(rows["Cover"]) <= 4096, f"{len(rows['Cover'])} boxes, at most {shelter_load({0: rows['Cover']})} of 32 per cell")
    known = {x["id"] for x in city["lots"]}
    lost = [r["doorId"] for r in rows["Doors"] if r["buildingId"] not in known]
    check("doors name a lot", not lost, f"{len(rows['Doors'])} doors {lost[:5]}")


def main() -> int:
    city, plan, g = load_city(), load_plan(), ground.load()
    for part in (lambda: fits(city, plan, g), lambda: ways(city, g), lambda: levels(city, plan, g), lambda: masonry(city, g), lambda: verges(city, g), lambda: views(city, g), lambda: water(city, g), lambda: runtime(city)):
        part()
    print(f"\n{'ALL PASS' if not FAILS else 'FAILED: ' + ', '.join(FAILS)}")
    return bool(FAILS)


if __name__ == "__main__":
    sys.exit(main())
