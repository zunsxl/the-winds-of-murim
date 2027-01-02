"""T-ART-21 · proves every standing place offline, against the exported collision, routes, doors, stairs and lamps.

  python -B -m tools.shuangjin.residents.survey              all 24, writes Saved/Residents/survey.json
  python -B -m tools.shuangjin.residents.survey --ids 2,24

The outline is the person in the work pose (bodies.json), with hat, staff and load. RULES holds the limits of AC-002
and of the ARCH-004 brief. The exit code is 1 for a fault, 3 if places only wait for the owner's decision, 0 if all pass. Distances are from that outline and not from the feet, so a wide cape needs more room.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from tools.shuangjin.residents import city  # noqa: E402

PLACES, BODIES = HERE / "places.json", HERE / "bodies.json"
REPORT = ROOT / "Saved/Residents/survey.json"
RULES = {
    "groundCm": 2.,      # soles to floor, under the middle and under the worst of the samples round both feet
    "routeCm": 120.,     # to the middle line of a street, pier or crossing
    "doorCm": 120.,      # to the nearest edge of a door's opening
    "stairCm": 120.,     # to the edge of a flight
    "wallCm": 60.,       # to buildings, walls, posts, rails, trees and moored boats
    "personCm": 60.,     # between two outlines
    "cartCm": 0.,        # outside the full width of a cart lane
    "thingCm": 4.,       # to loose pieces such as a counter or a basket: near is wanted, touching is not
    "lampLux": 1.7,      # survey lux before the city's 0.24 scale. At 1.75 a face could be judged, at 1.47 it could not
    "lampMaxLux": 15.,   # the strongest single lamp on the face from any side. Up to 14 no face burned out, from 18 all did
    "maxInView": 4,
}
HERO_RADIUS, HERO_TALL, STEP = 34., 180., 18.  # HeroMovement.json capsule and the city's walking step
CLIMB = 45.  # maxStepHeightCm of HeroMovement.json. It holds for ground and buildings, she never steps onto a loose piece
BODY_RADIUS = 30.  # the capsule that stops her, BodyRadiusCm in MurimResidentActor.cpp
CELL, FIELD = 8., 450.  # cm, the floor plan on which the hero must be able to pass
VIEW_CM = 2500.  # how far away a person still counts as part of one view
EYE = 160.
LANTERN = 35.  # cm around a lamp's centre that belong to the lantern itself
NEARS, INDOOR = (200., 600.), 400.


def load(path=PLACES):
    return json.loads(Path(path).read_text(encoding="utf-8"))["places"]


def bodies():
    return json.loads(BODIES.read_text(encoding="utf-8"))["people"]


def turned(points, place):
    """Actor axes to world. x is forward, y is right, as in Unreal."""
    a = math.radians(place["yawDeg"])
    c, s = math.cos(a), math.sin(a)
    points = np.atleast_2d(np.asarray(points, float))
    out = points[:, :2] @ np.array([[c, s], [-s, c]]) + place["feetCm"][:2]
    return np.c_[out, points[:, 2] + place["feetCm"][2]] if points.shape[1] == 3 else out


def to_ring(points, ring):
    """Distance from 2D points to a convex outline, negative inside."""
    ring = np.asarray(ring, float)
    side = np.roll(ring, -1, 0) - ring
    span = np.maximum((side ** 2).sum(1), 1e-9)
    rel = points[:, None] - ring[None]
    t = np.clip((rel * side).sum(2) / span, 0, 1)
    gap = np.linalg.norm(rel - side * t[..., None], axis=2).min(1)
    cross = side[:, 0] * rel[..., 1] - side[:, 1] * rel[..., 0]
    within = (cross >= 0).all(1) | (cross <= 0).all(1)
    return np.where(within, -gap, gap)


def whole(body):
    from scipy.spatial import ConvexHull
    ring = np.concatenate([b["outlineCm"] for b in body["bands"]])
    return ring[ConvexHull(ring).vertices]


def line_gap(ring, a, b):
    """Distance between an outline and a straight line on the plan."""
    count = max(2, int(math.dist(a[:2], b[:2]) / 5) + 1)
    return float(to_ring(np.linspace(a[:2], b[:2], count), ring).min())


def same_level(place, *points, slack=250.):
    z = place["feetCm"][2]
    return min(p[2] for p in points) - slack < z < max(p[2] for p in points) + slack


def nearest(items):
    return min(items, default=(math.inf, ""), key=lambda pair: pair[0])


def ground(place, body, spot):
    """Largest gap between the floor and the soles, over the middle and the outline of both feet."""
    x, y, z = place["feetCm"]
    feet = turned(np.asarray(body["bands"][0]["outlineCm"]), place)
    samples = [(x, y), *feet, *((feet + (x, y)) / 2)]
    middle, mesh = spot.floor(x, y)
    # Paving has joints, so the outline may dip or rise a little. The middle has to carry the person.
    drops = [abs(spot.floor(*p)[0] - z) for p in samples]
    return {"middleCm": float(abs(middle - z)), "worstCm": float(max(drops)), "on": mesh}


def clearances(place, body, spot):
    points, _, tags = spot.points
    height = points[:, 2] - place["feetCm"][2]
    walls = spot.is_wall()[tags]
    best = {True: (math.inf, ""), False: (math.inf, "")}
    for band in body["bands"]:
        ring = turned(band["outlineCm"], place)
        # What lies below the step is floor, kerb or mat.
        inside = (height > max(band["lowCm"], STEP)) & (height < band["highCm"] + 3)
        for wall in (True, False):
            pick = np.flatnonzero(inside & (walls == wall))
            if len(pick):
                # A point is at most this far from the outline and at least that minus the widest reach. Whatever cannot
                # be the nearest is left out before the exact and slow measurement.
                away = np.hypot(*(points[pick, :2] - ring.mean(0)).T)
                pick = pick[away <= away.min() + np.hypot(*(ring - ring.mean(0)).T).max() + .01]
                gap = to_ring(points[pick][:, :2], ring)
                at = int(gap.argmin())
                if gap[at] < best[wall][0]:
                    best[wall] = (float(gap[at]), spot.rows[tags[pick][at]]["mesh"])
    return best[True], best[False]


def passage(place, body, spot, others=()):
    """Do the people here cut off floor that the hero could reach before, or close the ways out of it?

    A plan of the floor, on which the middle of the hero's capsule fits, is walked with and without the capsules of this
    person and of everybody near. The drawn outlines do not stop her, they only count for what looks too close.
    """
    points, up, tags = spot.points
    x, y, z = place["feetCm"]
    solid = spot.solid_rows()[tags]
    size = int(2 * FIELD / CELL)
    where = ((points[:, :2] - (x - FIELD, y - FIELD)) / CELL).astype(int)
    fits = solid & ((where >= 0) & (where < size)).all(1)
    where, height, flat = where[fits], points[fits, 2] - z, abs(up[fits]) > .7
    most = np.where(spot.is_wall()[tags][fits], CLIMB, STEP)  # a rug or a low tray is floor, a crate or a bench is not
    floor = np.zeros((size, size), bool)
    level = flat & (abs(height) < most)
    floor[where[level, 1], where[level, 0]] = True
    floor = ndimage.binary_closing(np.pad(floor, 2, mode="edge"), iterations=1)[2:-2, 2:-2]
    wall = np.zeros_like(floor)
    high = (height > most) & (height < HERO_TALL)
    wall[where[high, 1], where[high, 0]] = True
    grid = (np.indices(floor.shape)[::-1].reshape(2, -1).T + .5) * CELL + (x - FIELD, y - FIELD)
    room = ndimage.distance_transform_edt(~wall & floor) * CELL
    before = room > HERO_RADIUS
    after = before.copy()
    for one in (place, *others):
        if abs(one["feetCm"][2] - z) < HERO_TALL:
            gap = np.hypot(*(grid - one["feetCm"][:2]).T).reshape(floor.shape)
            after &= gap > HERO_RADIUS + BODY_RADIUS
    label, _ = ndimage.label(before, np.ones((3, 3)))
    split, _ = ndimage.label(after, np.ones((3, 3)))
    front = turned([[body["maxCm"][0] + 100, 0]], place)[0]
    # The floor on which the person stands. What lies behind a wall in front of them does not count.
    own = np.where(before, np.hypot(*(grid - (x, y)).T).reshape(floor.shape), np.inf)
    mine = label == label[np.unravel_index(own.argmin(), own.shape)]
    near = np.hypot(*(grid - front).T).reshape(floor.shape)
    home = np.where(after & mine, near, np.inf)
    seed = np.unravel_index(home.argmin(), home.shape)
    if not np.isfinite(home[seed]):
        return {"cutOffM2": 0., "front": False}
    # Floor of the same piece as the person's front that lost its way to it.
    lost = after & mine & (split != split[seed])
    parts, count = ndimage.label(lost, np.ones((3, 3)))
    sizes = ndimage.sum(lost, parts, range(1, count + 1)) * CELL ** 2 / 1e4 if count else [0.]
    edge = np.ones_like(floor)
    edge[8:-8, 8:-8] = False
    leaves = bool((edge & (split == split[seed])).any())
    return {"cutOffM2": round(float(max(sizes)), 2), "front": leaves and bool(home[seed] <= 80)}


def lamps(place, body):
    """Comparative light at the face before the city dims lamps to 0.24. Count only sources with a clear line.
    Return the front-facing total, the strongest single lamp from any side and the lamps used."""
    eye = turned([body["eyeCm"]], place)[0]
    ahead = turned([[body["eyeCm"][0] + 100, body["eyeCm"][1], body["eyeCm"][2]]], place)[0] - eye
    total, strongest, used = 0., 0., []
    for row in city.lights():
        gap = np.asarray(row["at"], float) - eye
        reach = float(np.linalg.norm(gap))
        if reach >= row.get("radius", 600) or "lumens" not in row or "cone" in row or row["kind"] == "Window":
            continue
        facing = float(gap @ ahead) / reach / 100
        if facing < -.5:
            continue
        fade = max(0., 1 - (reach / row["radius"]) ** 4) ** 2  # Unreal's inverse square falloff
        bare = row["lumens"] / (4 * math.pi) / max(reach / 100, .2) ** 2 * fade
        lux = bare * max(.15, facing) if facing >= -.1 else 0.
        if bare > .1 and (
                reach < LANTERN + 12 or city.blocked(eye + gap / reach * 12, eye + gap * (1 - LANTERN / reach),
                                                            seen=False) is None):
            total += lux
            strongest = max(strongest, bare)
            used.append({"kind": row["kind"], "owner": row.get("owner", ""), "metres": round(reach / 100, 1),
                         "lux": round(lux, 2)})
    return round(total, 2), round(strongest, 2), sorted(used, key=lambda r: -r["lux"])[:4]


def looks(place, body, roof=False):
    """The clearest standing eye points 2 m and 6 m in front of the person, within 40 degrees to either side.

    A room is often shorter than 6 m and its door is shut, so under a roof 4 m will do for the far one.
    """
    out = {}
    for far in NEARS:
        seen = look(place, body, far)
        out[str(int(far))] = seen or (look(place, body, INDOOR) if roof and far > INDOOR else None)
    return out


def look(place, body, far):
    face = turned([body["eyeCm"]], place)[0]
    for side in (0, 12, -12, 25, -25, 40, -40):
        a = math.radians(place["yawDeg"] + side)
        x, y = face[0] + math.cos(a) * far, face[1] + math.sin(a) * far
        spot = city.Spot((x, y, place["feetCm"][2]), reach=60, down=200, up=260)
        floor, _ = spot.floor(x, y, above=120.)
        if not math.isfinite(floor):
            continue
        eye = np.array([x, y, floor + EYE])
        if crowded_point(spot, eye) or city.blocked(eye, face + 6 * np.array([math.cos(a), math.sin(a), 0])):
            continue
        if city.blocked(eye, np.array([*place["feetCm"][:2], place["feetCm"][2] + 45]), skip=25.):
            continue
        return {"farCm": far, "eyeCm": np.round(eye, 1).tolist(), "sideDeg": side, "floorCm": round(float(floor), 1)}
    return None


def crowded_point(spot, eye):
    """Too close to a surface for the hero to stand with her eyes here."""
    points = spot.points[0][spot.solid_rows()[spot.points[2]]]
    high = (points[:, 2] > eye[2] - EYE + 45) & (points[:, 2] < eye[2] + 20)
    return bool(high.any() and np.hypot(*(points[high, :2] - eye[:2]).T).min() < HERO_RADIUS)


def survey(place, body, others=()):
    """Everything about one place. `others` are the people near it, whose capsules stop the hero too."""
    spot = city.Spot(place["feetCm"], reach=FIELD)
    ring = turned(whole(body), place)
    wall, thing = clearances(place, body, spot)
    route, cart = [], []
    for name, points, width, carts, _ in city.streets():
        for a, b in zip(points, points[1:]):
            if same_level(place, a, b) and math.dist(a[:2], b[:2]) > 1:
                gap = line_gap(ring, a, b)
                route.append((gap, name))
                if carts:
                    cart.append((gap - width / 2, name))
    door = [(float(to_ring(np.array([at[:2]]), ring)[0]) - half, name) for name, at, half in city.doors()
            if same_level(place, at)]
    stair = [(line_gap(ring, a, b) - width / 2, name) for name, a, b, width in city.stairs() if same_level(place, a, b)]
    lux, strongest, used = lamps(place, body)
    x, y, z = place["feetCm"]
    roof = [name for name, (a, b, c, d, e, f) in city.covers() if a <= x <= d and b <= y <= e and c <= z + 100 <= f][:2]
    return {"id": place["id"], "key": place["key"], "district": city.district(x, y), "ground": ground(place, body, spot),
            "wall": wall, "thing": thing, "route": nearest(route), "cart": nearest(cart), "door": nearest(door),
            "stair": nearest(stair), "passage": passage(place, body, spot, others), "lampLux": lux, "lampMaxLux": strongest, "lamps": used,
            "underRoof": roof, "looks": looks(place, body, bool(roof))}


def faults(row, place):
    """Every broken rule in plain words."""
    out = []
    if not (row["ground"]["middleCm"] <= RULES["groundCm"]):
        out.append(f"soles are {row['ground']['middleCm']:.2f} cm from the floor")
    if not (row["ground"]["worstCm"] <= RULES["groundCm"]):
        out.append(f"the floor under a foot is off by {row['ground']['worstCm']:.2f} cm")
    for key, limit in (("route", "routeCm"), ("door", "doorCm"), ("stair", "stairCm"), ("wall", "wallCm"),
                       ("thing", "thingCm"), ("cart", "cartCm")):
        gap, name = row[key]
        if gap < RULES[limit]:
            out.append(f"{key} {name} is {gap:.0f} cm away, needs {RULES[limit]:.0f}")
    if row["district"] != place["district"]:
        out.append(f"stands in {row['district']} and not in {place['district']}")
    if row["passage"]["cutOffM2"] > .3:
        out.append(f"cuts off {row['passage']['cutOffM2']} m2 of floor from the hero")
    if not row["passage"]["front"]:
        out.append("the hero cannot walk up to the front and away again")
    if row["lampLux"] < RULES["lampLux"] and "dimAtNight" not in place:
        out.append(f"only {row['lampLux']} lux of lamp light on the face")
    if row["lampMaxLux"] > RULES["lampMaxLux"] and "brightAtNight" not in place:
        out.append(f"a lamp puts {row['lampMaxLux']:.0f} lux on the face, which burns out above {RULES['lampMaxLux']:.0f}")
    for far, seen in row["looks"].items():
        if seen is None:
            out.append(f"no clear standing view from {int(far) / 100:.0f} m in front")
    return out


def pending(row, place):
    """Broken light rules that wait for the owner. A note in places.json moves them here, it never makes them a pass."""
    out = []
    if row["lampLux"] < RULES["lampLux"] and "dimAtNight" in place:
        out.append(f"{row['lampLux']} lux at night, needs {RULES['lampLux']}. {place['dimAtNight']}")
    if row["lampMaxLux"] > RULES["lampMaxLux"] and "brightAtNight" in place:
        out.append(f"{row['lampMaxLux']} lux from one lamp, at most {RULES['lampMaxLux']:.0f}. {place['brightAtNight']}")
    return out


def together(places, people):
    """Faults between people: too close, or more than four in one view."""
    out = {p["id"]: [] for p in places}
    rings = {p["id"]: turned(whole(people[p["key"]]), p) for p in places}
    faces = {p["id"]: turned([people[p["key"]]["eyeCm"]], p)[0] for p in places}
    for i, one in enumerate(places):
        for two in places[i + 1:]:
            if math.dist(one["feetCm"][:2], two["feetCm"][:2]) > 600 or not same_level(one, two["feetCm"]):
                continue
            ring = rings[two["id"]]
            edge = np.concatenate([np.linspace(a, b, 12) for a, b in zip(ring, np.roll(ring, -1, 0))])
            gap = float(to_ring(edge, rings[one["id"]]).min())
            if gap < RULES["personCm"]:
                for row, other in ((one, two), (two, one)):
                    out[row["id"]].append(f"{other['key']} is {gap:.0f} cm away, needs {RULES['personCm']:.0f}")
    for place in places:
        a = math.radians(place["yawDeg"])
        for far in NEARS:
            eye = faces[place["id"]] + (math.cos(a) * far, math.sin(a) * far, 0)
            seen = [k for k, face in faces.items() if in_view(eye, place["yawDeg"] + 180, face)]
            if len(seen) > RULES["maxInView"]:
                clear = [k for k in seen if city.blocked(eye, faces[k], skip=15) is None]
                if len(clear) > RULES["maxInView"]:
                    out[place["id"]].append(f"{len(clear)} people share the view from {far / 100:.0f} m: {clear}")
    return out


def in_view(eye, yaw, face):
    gap = face - eye
    side = (math.degrees(math.atan2(gap[1], gap[0])) - yaw + 180) % 360 - 180
    return np.linalg.norm(gap) < VIEW_CM and abs(side) < 37.5


def _one(job):
    return survey(*job)


def check(places, workers=8, cast=None, pool=None):
    """[(row, faults)] for a list of places. Each row also holds what is `pending` with the owner. `cast` is everybody in
    the city: a place gets the same verdict alone as together with all others. `pool` lends workers that already run."""
    people, asked = bodies(), {p["id"] for p in places}
    everybody = [*places, *(o for o in cast or () if o["id"] not in asked)]
    jobs = [(p, people[p["key"]], [o for o in everybody if o["id"] != p["id"]
                                   and math.dist(o["feetCm"][:2], p["feetCm"][:2]) < 2 * FIELD]) for p in places]
    if pool:
        rows = list(pool.map(_one, jobs))
    elif workers == 1 or len(jobs) < 3:
        rows = [survey(*job) for job in jobs]
    else:
        with ProcessPoolExecutor(min(workers, len(jobs))) as pool:
            rows = list(pool.map(_one, jobs))
    for row, place in zip(rows, places):
        row["pending"] = pending(row, place)
    shared = together(everybody, people)
    return [(row, faults(row, place) + shared[place["id"]]) for row, place in zip(rows, places)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--places", default=str(PLACES))
    parser.add_argument("--ids", default="")
    parser.add_argument("--report", default=str(REPORT))
    args = parser.parse_args()
    wanted = {int(i) for i in args.ids.split(",") if i}
    everybody = load(args.places)
    places = [p for p in everybody if not wanted or p["id"] in wanted]
    results = check(places, cast=everybody)
    scale = "Survey lux before the city's 0.24 lamp multiplier"
    print(scale)
    bad = waiting = 0
    for row, wrong in results:
        bad += bool(wrong)
        waiting += bool(row["pending"]) and not wrong
        print(f"{row['id']:02d} {row['key']:<13}{'FAULT' if wrong else 'PENDING OWNER' if row['pending'] else 'ok':<14}floor {row['ground']['worstCm']:.2f} "
              f"wall {row['wall'][0]:.0f} thing {row['thing'][0]:.0f} route {row['route'][0]:.0f} "
              f"door {row['door'][0]:.0f} stair {row['stair'][0]:.0f} lamp {row['lampLux']:.1f} max {row['lampMaxLux']:.1f} lux "
              f"{'roof' if row['underRoof'] else 'open'}")
        for line in wrong:
            print(f"     - {line}")
        for line in row["pending"]:
            print(f"     ? PENDING OWNER: {line}")
    if not wanted and sorted(p["id"] for p in places) != list(range(1, 25)):
        print("the list must hold the ids 1 to 24 once each")
        bad += 1
    report = Path(args.report)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"lampScale": scale, "rules": RULES, "rows": [{**row, "faults": wrong} for row, wrong in results]},
                                 indent=1, default=float) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(results) - min(bad, len(results)) - waiting} of {len(results)} places keep every rule, {bad} faults, "
          f"{waiting} PENDING OWNER")
    return 1 if bad else 3 if waiting else 0


if __name__ == "__main__":
    raise SystemExit(main())
