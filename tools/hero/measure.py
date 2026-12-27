"""Measures the real floor and the room for a body at every spot where a hero test may begin, and keeps the good ones.

  python -m tools.hero.measure            choose the spots that tools/hero/spots.json lacks and add them
  python -m tools.hero.measure --again    choose all of them again (about two minutes)
  python -m tools.hero.measure --check    measure every start and obstacle line in the committed scripts, fail on a bad one
  python -m tools.hero.measure --flights  compare tools/hero/flights.json with the real steps

It reads the collision that the engine gets, as tools/shuangjin/engine/solids.py does: hulls, or triangles where the
manifest says so, and the door leaves, shut. Moored boats are not in it. Scripts only read spots.json.

A start is good when the floor is level under her whole body, nothing solid stands in it and no prop touches it. A line
is good when her body fits at every 15 cm of it. Three starts passed an earlier version of this and failed in the game: a
shut door was not in the tables, a stone narrower than her feet counted as the floor, and only the ends were measured.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from tools.shuangjin.common.frame import STAGE
from tools.shuangjin.engine import solids, tables

SPOTS = Path(__file__).with_name("spots.json")
UP_CM, DOWN_CM = 80.0, 80.0      # how far from the wanted height a floor is looked for
NEAR_CM = 35.0                   # PlaceAt finds a floor within one step of 45 cm
BODY_CM = 36.0                   # the 34 cm capsule and a little air
SPHERES = (60.0, 100.0, 144.0)   # up the capsule. The lowest leaves room for the next tread of a stair
LEVEL_CM = 10.0                  # the most the floor may differ under her. A street at 9% makes 6 cm
CHOOSE_LEVEL_CM = 8.0            # and for a new spot, so that rounding its place to a millimetre cannot tip it over
STEPS_CM = 45.0                  # beside a surveyed flight
RISER_CM = 3.0                   # how far a riser may stand from the survey. rules.SURVEY_CM builds on it
TREAD_CM = 1.0                   # and how far the depth of the treads may be from it. Her speed on stairs follows from that
# The den's treads are built 32 cm deep. The street covers the first step, and the landing reaches 5 cm over the last, so
# only one tread is seen and it looks 29 deep.
COVERED = ("D1-01-steps",)
RISE_CM = 7.0                    # a step. Less is a joint or a worn stone
FOOT = ((0, 0), (7, 3), (-3, 7), (-7, -3), (3, -7))  # one ray can fall into a joint of the paving, a foot cannot
WORKERS = 3
BATCH = 4                        # options measured at once for each place that still has none


def _under(points, world, low, high):
    """[(point index, z)] of these triangles above and below each point."""
    out = []
    for index, (x, y, z) in points:
        near = ((low[:, 0] <= x) & (high[:, 0] >= x) & (low[:, 1] <= y) & (high[:, 1] >= y)
                & (high[:, 2] >= z - DOWN_CM) & (low[:, 2] <= z + UP_CM))
        for a, b, c in world[near]:
            area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if abs(area) < 1e-6:
                continue
            u = ((b[0] - x) * (c[1] - y) - (b[1] - y) * (c[0] - x)) / area
            v = ((c[0] - x) * (a[1] - y) - (c[1] - y) * (a[0] - x)) / area
            w = 1 - u - v
            if min(u, v, w) >= -1e-6:
                out.append((index, float(u * a[2] + v * b[2] + w * c[2])))
    return out


def _heights(job):
    """Every level surface of one mesh above and below each point: [(point index, z)]."""
    name, info, copies = job
    faces, _ = solids.collision(name, info)
    out = []
    for row, points in copies:
        world = faces @ solids.axes(row) + np.asarray(row["at"], float)
        low, high = world.min(1), world.max(1)
        # First only what lies round a stretch of points. A drawn house has a hundred times the triangles of its hulls.
        for begin in range(0, len(points), 50):
            part = points[begin:begin + 50]
            spots = np.array([at for _, at in part])
            first, last = spots.min(0) - (0, 0, DOWN_CM), spots.max(0) + (0, 0, UP_CM)
            close = ((low <= last) & (high >= first)).all(1)
            out += _under(part, world[close], low[close], high[close])
    return out


def rays(points, drawn=False):
    """The surface straight under each point, or None: the highest one that the wanted height is on or a step from.
    `drawn` takes the mesh that is seen, as her stair probe does, and not the slopes that she walks on."""
    known = tables.manifest_rows()
    rows = [r for r in tables.read()[0]["mesh"] if r.get("solid", True) and known[r["mesh"]]["collision"] != "none"]
    where = np.asarray(points, float)
    size = np.array([[known[r["mesh"]][k] for k in ("min", "max")] for r in rows]) * 100
    turn = np.array([solids.axes(r) for r in rows])
    middle, half = size.mean(1) * (1, -1, 1), np.ptp(size, axis=1) / 2
    middle = np.einsum("ni,nij->nj", middle, turn) + np.array([r["at"] for r in rows], float)
    half = np.einsum("ni,nij->nj", half, abs(turn)) + (1, 1, UP_CM)
    jobs = defaultdict(list)
    for row, centre, extent in zip(rows, middle, half):
        close = np.flatnonzero((abs(where - centre) < extent).all(1))
        if len(close):
            jobs[row["mesh"]].append((row, [(int(i), tuple(where[i])) for i in close]))
    # solids.collision takes the hulls of a mesh only if its row says so, and otherwise the mesh itself.
    work = sorted(((name, {**known[name], "collision": "mesh"} if drawn else known[name], copies) for name, copies in jobs.items()),
                  key=lambda job: -(STAGE / job[1]["file"]).stat().st_size)
    found = defaultdict(list)
    with ProcessPoolExecutor(WORKERS) as pool:
        for heights in pool.map(_heights, work):
            for index, z in heights:
                found[index].append(z)
    return [max((z for z in found[i] if z <= points[i][2] + UP_CM), default=None) for i in range(len(points))]


def floors(points):
    """The floor under a foot at each point, or None where there is none at all."""
    found = rays([(x + dx, y + dy, z) for x, y, z in points for dx, dy in FOOT])
    size = len(FOOT)
    return [max((z for z in found[k:k + size] if z is not None), default=None) for k in range(0, len(found), size)]


def shut_doors():
    """Every leaf where the map puts it. A double door has a second one, turned round at the other jamb."""
    out = []
    for row in tables.read()[0]["doors"]:
        out.append({"mesh": row["leaf"], "at": row["at"], "yaw": row["yaw"]})
        if row["variant"] in ("DoubleHinged", "CourtyardGate"):
            yaw = math.radians(row["yaw"])
            x, y, z = row["at"]
            out.append({"mesh": row["leaf"], "at": [x + math.cos(yaw) * row["width"], y + math.sin(yaw) * row["width"], z],
                        "yaw": row["yaw"] + 180})
    return out


def measure(points):
    """[(floor or None, the names of what stands in the body)] for each (x, y, wanted z)."""
    ground = floors(points)
    body = [((i, up), (p[0], p[1], z + up), BODY_CM, ()) for i, (p, z) in enumerate(zip(points, ground)) if z is not None
            for up in SPHERES]
    met = defaultdict(set)
    for (index, _), mesh, _ in solids.hits(body, workers=WORKERS, rows=[*tables.read()[0]["mesh"], *shut_doors()]):
        met[index].add(mesh)
    return [(z, met[i]) for i, z in enumerate(ground)]


def level(points, flights, limit=LEVEL_CM):
    """True for each point (x, y, floor) whose floor is even under the rim of the body, not only under its middle."""
    around = [(x + dx, y + dy, z) for x, y, z in points for dx, dy in ((32, 0), (-32, 0), (0, 32), (0, -32))]
    rim, out = floors(around), []
    for index, point in enumerate(points):
        most = STEPS_CM if beside_steps(point, flights) else limit
        out.append(all(z is not None and abs(z - point[2]) <= most for z in rim[4 * index:4 * index + 4]))
    return out


def beside_steps(point, flights):
    for flight in flights:
        (ax, ay, _), (bx, by, _) = flight["foot"], flight["head"]
        run = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / run, (by - ay) / run
        along, aside = (point[0] - ax) * ux + (point[1] - ay) * uy, (point[1] - ay) * ux - (point[0] - ax) * uy
        if -60 <= along <= run + 60 and abs(aside) <= flight["width"] / 2 + 60:
            return True
    return False


def off_props(ground, point):
    """By the outlines, from the floor itself. The spheres start 24 cm up and cannot see a pallet, and she is never put
    down on or against a prop."""
    return ground.nearest(point)[0] >= BODY_CM


def read_stations(option, results, ground):
    """{metres: is it clear}, {metres: where she would stand, or None} for the stations of one line."""
    ignore, within, over = set(option["keep"]["ignore"]), option["within"], option.get("over", False)
    clear, stand = {}, {}
    for (metres, (x, y, z)), (floor, met) in zip(option["stations"], results):
        free = floor is not None and not met - ignore
        right = free and abs(floor - z) <= within
        clear[metres] = free if over else right  # over a piece under test, its own top may be the floor
        stand[metres] = (x, y, floor) if right and not met and off_props(ground, (x, y, floor)) else None
    # A slot under one station only, 30 cm at most, is less than half her width. The hall sill has one. She never starts
    # or ends on it, and two in a row are a hole.
    order, whole = sorted(clear), dict(clear)
    holes = {metres for (metres, _), (floor, _) in zip(option["stations"], results) if floor is None}
    for a, b, c in zip(order, order[1:], order[2:]):
        if b in holes and whole[a] and whole[c]:
            clear[b] = True
    return clear, stand


def furthest(clear, stand, sign, least, flat):
    """The spot furthest out on one side with every station between it and the middle clear."""
    for metres in sorted(clear, key=lambda m: -m * sign):
        between = (k for k in clear if 0 <= k * sign <= metres * sign)
        if metres * sign >= least and stand[metres] and all(clear[k] for k in between) and flat(stand[metres]):
            return [round(v, 1) for v in stand[metres]]
    return None


def pick(option, results, ground, flat):
    """The [start, end] of a line, or only the [start] when it needs no end, or None. A line may be cut shorter from
    either end but not broken: one bad station between start and end rules it out."""
    clear, stand = read_stations(option, results, ground)
    before, after = option["least"]
    points = [furthest(clear, stand, -1, before, flat), *([furthest(clear, stand, 1, after, flat)] if after else [])]
    return points if all(points) else None


def measure_options(wanted, ground, flights):
    """{name: the first good option as a spot} for {name: [options]}, all measured at once."""
    flat = [point for options in wanted.values() for option in options for _, point in option["stations"]]
    print(f"{len(wanted)} places, {len(flat)} points", flush=True)
    results = iter(measure(flat))
    rows = [(name, option, [next(results) for _ in option["stations"]]) for name, options in wanted.items()
            for option in options]
    # Every place where she could stand is then measured for an even floor, all at once.
    maybe = list(dict.fromkeys(point for _, option, found in rows
                               for point in read_stations(option, found, ground)[1].values() if point))
    even = dict(zip(maybe, level(maybe, flights, CHOOSE_LEVEL_CM))) if maybe else {}
    out = {}
    for name, option, found in rows:
        if name not in out and (points := pick(option, found, ground, lambda point: even.get(point, False))):
            out[name] = {**option["keep"], "points": points}
    return out


def offered(spot, options):
    """True while a candidate still allows this start. A longer run-up or a moved edge makes a new choice."""
    return any(metres <= -option["least"][0] and math.dist(at[:2], spot["points"][0][:2]) < 0.2
               for option in options for metres, at in option["stations"])


def choose(again):
    """Asks scripts.py for its candidates and measures them a few at a time, best first, until each place has a good one."""
    from tools.hero import scripts, survey
    city, flights = scripts.City(spots={}), survey.load()
    candidates = scripts.candidates(city)
    known = {} if again or not SPOTS.is_file() else json.loads(SPOTS.read_text(encoding="utf-8"))
    spots = {name: spot for name, spot in known.items() if offered(spot, candidates.get(name, ()))}
    for begin in range(0, max(map(len, candidates.values())), BATCH):
        wanted = {name: options[begin:begin + BATCH] for name, options in candidates.items() if name not in spots}
        if any(wanted.values()):
            spots.update(measure_options(wanted, city.ground, flights))
    SPOTS.write_text(json.dumps(dict(sorted(spots.items())), indent=0, separators=(",", ":")) + "\n", encoding="utf-8",
                     newline="\n")
    missing = [name for name in candidates if name not in spots]
    print(f"{len(spots)} spots in {SPOTS.name}")
    if missing:
        raise SystemExit(f"no good spot for {', '.join(missing)}")


def check():
    """Every start in the scripts, and every 15 cm of every obstacle line, on the collision and with the doors shut."""
    from tools.hero import scripts, survey
    places, flights = {}, survey.load()
    for name, data in scripts.make().items():
        for step in data["steps"]:
            if step["op"] == "hero_place" and step.get("state") != "airborne":
                places.setdefault((step["x"], step["y"], step["z"]), name)
    lines = [(name, set(spot["ignore"]), point) for name, spot in scripts.City().spots.items()
             if len(spot["points"]) == 2 for point in between(*spot["points"])]
    results = measure([*places, *(point for *_, point in lines)])
    starts = results[:len(places)]
    even = level([(at[0], at[1], at[2] if floor is None else floor) for at, (floor, _) in zip(places, starts)], flights)
    bad = 0
    for (at, name), (floor, met), flat in zip(places.items(), starts, even):
        if floor is None or met or abs(floor - at[2]) > NEAR_CM or not flat:
            bad += 1
            print(f"{name} at {at}: floor {floor}, {'even' if flat else 'uneven'}, body in {', '.join(met) or 'nothing'}")
    blocked = {}
    for (name, ignore, point), (_, met) in zip(lines, results[len(places):]):
        if met - ignore and name not in blocked:
            blocked[name] = point
            print(f"line {name}: {', '.join(met - ignore)} at {', '.join(f'{v:.0f}' for v in point)}")
    print(f"{len(places)} starts and {len({name for name, *_ in lines})} lines measured, {bad} and {len(blocked)} bad")
    return 1 if bad or blocked else 0


def between(a, b):
    count = max(1, math.ceil(math.dist(a, b) / 15))
    return [tuple(p + (q - p) * i / count for p, q in zip(a, b)) for i in range(count + 1)]


def riser_errors(flights):
    """{name: how far the first riser of a public flight is from where the survey puts it, and the last}. A riser is 7 cm
    or more within 9 cm. The joints of the paving are up to 6 deep. Porches and stairs in houses have a slope for a
    collision surface, so theirs cannot be measured here. The same table builds them."""
    places, points = [], []
    for flight in (f for f in flights if f["kind"] == "public" and f["name"] != "haul-steps"):  # that one goes on under water
        (ax, ay, az), (bx, by, bz) = flight["foot"], flight["head"]
        run = math.hypot(bx - ax, by - ay)
        for middle, z in ((-flight["first"], az), (run - flight["last"], bz)):
            line = [middle + step for step in range(-12, 13)]
            places.append(flight["name"])
            points += [(ax + (bx - ax) * at / run, ay + (by - ay) * at / run, z) for at in line]
    found, out = rays(points), defaultdict(list)
    for index, name in enumerate(places):
        heights = [z if z is not None else math.nan for z in found[25 * index:25 * index + 25]]
        rise, k = max(((heights[k + 9] - heights[k], k) for k in range(16)), key=lambda one: (one[0] >= 7, one[0]))
        # Where the ground passes the middle of the rise, between two centimetres.
        at = next((j for j in range(k, k + 9) if heights[j] < heights[k] + rise / 2 <= heights[j + 1]), None)
        out[name].append(None if at is None or rise < 7 else at + 0.5 - 12)
    return dict(out)


def risers(heights):
    """[(place, rise)] of every step up in a line of heights, one for each centimetre. A riser gains 7 cm or more within
    4 cm and stands where the ground passes half of that. A worn nose takes 3 cm, and the joints of the paving are up to 6
    deep."""
    out, k = [], 0
    while k + 4 < len(heights):
        rise = heights[k + 4] - heights[k]
        if rise >= RISE_CM:  # goes on while it still gains, and starts at the lowest point
            top = max(range(k, min(k + 9, len(heights))), key=lambda at: (round(heights[at], 1), -at))
            low = min(range(k, top + 1), key=lambda at: heights[at])
            half = (heights[low] + heights[top]) / 2
            out.append((next(at for at in range(low, top) if heights[at] < half <= heights[at + 1]) + 0.5, heights[top] - heights[low]))
            k = top
        k += 1
    return out


def drawn_steps(flights):
    """{name: [(cm from the surveyed foot, rise)]} of the risers that the drawn mesh has along the middle of each flight."""
    places, points = [], []
    for flight in flights:
        (ax, ay, az), (bx, by, bz) = flight["foot"], flight["head"]
        run = math.hypot(bx - ax, by - ay)
        line = range(-math.ceil(flight["first"]) - 14, math.ceil(run) + 15)
        places.append((flight["name"], line[0], len(line)))
        points += [(ax + (bx - ax) * at / run, ay + (by - ay) * at / run, az + (bz - az) * min(1, max(0, at / run))) for at in line]
    found, out, k = rays(points, drawn=True), {}, 0
    for name, begin, count in places:
        heights = [z if z is not None else math.nan for z in found[k:k + count]]
        out[name] = [(at + begin, rise) for at, rise in risers(heights)]
        k += count
    return out


def tread_depth(flight, steps):
    """The usual depth of the treads between the drawn risers, in cm, or None with fewer than two risers. More than 28 cm
    is not a step but something that stands there. Where that hides one, the gap counts as two treads."""
    at = [place for place, rise in steps if rise <= 28]
    gaps = [b - a for a, b in zip(at, at[1:])]
    return float(np.median([gap / max(1, round(gap / flight["tread"])) for gap in gaps])) if gaps else None


def check_flights():
    """The survey against the real steps: level ground before the first riser, the middle, and the floor after the last. On
    public ways also where the first and the last riser stand, because the rules judge by that how early she reads them.
    On all but the stairs inside houses, which have one fixed tread, also the depth of the treads in the drawn mesh,
    because her speed on stairs follows from it. Seven porches with
    treads of 26 cm stood in the survey with 31, and positions alone did not show it."""
    from tools.hero import survey
    found, points = survey.load(), []
    for flight in found:
        a, b = np.array(flight["foot"]), np.array(flight["head"])
        run = np.hypot(*(b - a)[:2])
        for share, z in ((-25 / run, a[2]), (0.5, (a[2] + b[2]) / 2), (1 + 25 / run, b[2])):
            x, y, _ = a + (b - a) * share
            points.append((float(x), float(y), float(z)))
    measured, bad = floors(points), 0
    for index, flight in enumerate(found):
        off = [None if z is None else round(z - p[2], 1)
               for z, p in zip(measured[3 * index:3 * index + 3], points[3 * index:3 * index + 3])]
        if any(gap is None or abs(gap) > most for gap, most in zip(off, (25, 30, 15))):
            bad += 1
            print(f"{flight['name']}: foot, middle and head are off by {off} cm")
    errors = riser_errors(found)
    for name, off in errors.items():
        if any(gap is None or abs(gap) > RISER_CM for gap in off):
            bad += 1
            print(f"{name}: the first and the last riser are off by {off} cm")
    most = max(abs(gap) for off in errors.values() for gap in off if gap is not None)
    varied = [flight for flight in found if flight["kind"] != "indoor"]
    drawn, unseen = drawn_steps(varied), []
    for flight in varied:
        depth = tread_depth(flight, drawn[flight["name"]])
        if depth is None:
            unseen.append(flight["name"])
        elif abs(depth - flight["tread"]) > TREAD_CM and flight["name"] not in COVERED:
            bad += 1
            print(f"{flight['name']}: treads of {depth:.1f} cm in the drawn mesh and {flight['tread']:.1f} in the survey")
    print(f"{len(found)} flights compared, risers of {len(errors)} within {most} cm, treads of {len(varied) - len(unseen)} "
          f"with the drawn mesh, {bad} bad" + (f". No two steps seen at {', '.join(unseen)}" if unseen else ""))
    return 1 if bad else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--flights", action="store_true")
    parser.add_argument("--again", action="store_true")
    args = parser.parse_args()
    if args.check or args.flights:
        return check() if args.check else check_flights()
    choose(args.again)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
