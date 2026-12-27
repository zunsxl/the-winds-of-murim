"""Probe saved Crossings collision with `python tools/shuangjin/engine/run.py traversal`.

This is a centreline clearance screen in the editor. It cannot prove locomotion,
moving doors, room circulation, shoulder or load clearance, or cooked collision.
Nothing in the level is moved, opened, saved or excluded from a query.

  python tools/shuangjin/engine/traversal.py --loaded     a person with a load, out and back (R-04)
  python tools/shuangjin/engine/traversal.py --plan       print the loaded routes and what they leave out

The loaded walk is a separate run with its own report, Saved/Crossings/loaded.json.
A box as wide as the load follows each route, turns in place at every corner, turns
round at the far end and comes back. Doors stay shut, so interior flights start inside.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import traceback
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.frame import (  # noqa: E402
    ROOT, SOURCE, STAGE, load_city, lot_to_plan, plan, ue as world_cm, write_json,
)
from tools.shuangjin.engine.district_views import (  # noqa: E402
    DISTRICT_APPROACH_TURNS, DISTRICT_OPEN_DOORS, DISTRICT_ROOM_TURNS, _ROOMS,
)

PROFILE = "MurimGhostCamera"  # Blocks WorldStatic, WorldDynamic and the closed door leaves.
PITCH, FOOT, STEP = 12., 4., 18.  # cm, less than half a 26 cm going between probes
RADIUS, HEAD = 40., 180.  # AC-010 width. 180 cm is a screening height.
REPORT = ROOT / "Saved/Crossings/traversal.json"

# The city documents ask for loaded passage but give no size for a loaded person. This is the tray carrier of the
# D4-01 teahouse door study: 1.2 m across the load, 0.5 m deep, 2.4 m to the top.
LOAD = dict(widthCm=120., depthCm=50., heightCm=240.)
LOAD_SOURCE = "D4-01 door study, Saved/Crossings/loaded/d4_check.py. No project document gives a loaded width."
SKIN, TURN = 2.5, 1.  # cm above the footing, degrees between poses in a turn. A corner of the load moves 1.1 cm.
WEAR = 3.  # cm a listed tread may stand above its drawn height: worn stone, ramp hulls and the query's own margin
RAMP_TOE = 5.  # cm the collision ramp of a timber flight starts before its foot, from arch/joinery.py stair()
LOADED_REPORT = ROOT / "Saved/Crossings/loaded.json"
# Interior flights from arch/landmarks/check_stairs.py: lot, foot east and north, yaw, low, high, rises, going.
FLIGHTS = {
    "den": ("D1-01", 10.9, -7.275, 90, -.513, 4, 26, .26),
    "guildhall-lower": ("D3-02", 11.42, 3.25, 0, 0, 2.3, 13, .27),
    "guildhall-upper": ("D3-02", 13.65, 6.49, 180, 2.3, 4.6, 13, 3.29 / 12),
    "warehouse": ("D2-01", -10.6, -2.9, 0, 0, 4.4, 25, .27),
    "customs-lower": ("D3-01", -12.64, 3.53, 0, 0, 1.225, 7, .25),
    "customs-upper": ("D3-01", -11.64, 6.075, -90, 1.225, 4.2, 17, .25),
    "teahouse-lower": ("D4-01", 8.5, -6.95, 180, 0, 2.2, 13, .28),
    "teahouse-middle": ("D4-01", 10.7, -10.31, 0, 2.2, 4.4, 13, .28),
    "teahouse-upper": ("D4-01", -5.2, 5.2, -90, 4.4, 8.8, 25, 6.55 / 24),
}
# The rest of that list, with the reason in UNLOADED.
TOWER_FLIGHTS = {
    "tower-store": ("D6-02", 2.9, 3.06, 90, 0, 3.75, 22, 5.45 / 21),
    "tower-timber-lower": ("D6-02", -2.5, -1.3, 0, 3.75, 6.05, 13, .25),
    "tower-timber-upper": ("D6-02", -1.7, 2.5, -90, 6.05, 8.35, 13, .25),
}
FLIGHT_MESH = {"D1-01": "SM_BlackMarketDen_Shell", "D2-01": "SM_CanalWarehouse_Interior",
               "D3-01": "SM_CustomsHouse_Interior", "D3-02": "SM_PortGuildhall_Interior",
               "D4-01": "SM_GrandTeahouse_Interior"}
# Where the drawn centre line grazes masonry that belongs there, a carrier keeps to the open side of the same way.
# Route, then drawn point -> the points walked instead.
CARRIED = {
    # ST-01a ends on the top riser of the boat stair. The cart road goes round the head of that stair.
    "hoist-to-teahouse": {(271, 208): [(272.2, 208, 10.8)],
                          (291, 227): [(292.5, 227, 10.55)], (291, 243): [(292.5, 243, 10.11)]},
    # The drawn line is 0.8 m from the west posts. The clear 3 m walk of the gallery is centred on E292.5.
    "court-to-tea": {(291, 247): [(292.5, 247, 10.)], (291, 243): [(292.5, 243, 10.11)],
                     (291, 227): [(292.5, 227, 10.55)], (293.455, 218): [(292.5, 218, 10.8)],
                     (294, 216): [(292.5, 216, 10.8)], (294, 206): [(292.5, 206, 10.8)]},
    # Lane 38 meets the pilgrim climb at the end of a cheek. It opens onto the landing in front of the first riser.
    "shore-lane": {(179, 431): [(184.5, 434.51, 12.4), (182.5, 431.8, 12.05), (181, 431, 12.), (179, 431, 12.)]},
}
# Every other street and every route of the ordinary check, with the reason a load does not use it.
UNLOADED = {
    "a walker's terrace, the carrier takes the garden road": (
        "ST-04a", "ST-04b", "ST-04c", "ST-04d", "ST-04e", "ST-20a", "ST-20b", "ST-21a", "ST-21b", "ST-21c", "ST-21d",
        "ST-23c", "ST-24a", "ST-24b", "ST-31", "ST-32", "ST-33a", "ST-33b", "ST-34a", "ST-34b", "ST-35", "ST-36a",
        "ST-36b", "ST-45a", "ST-45b", "ST-53"),
    "same flights as the loaded pilgrim climb": ("ST-40a",),
    "side path around the shrine or headland, the climb and the watch stair carry the loads": (
        "ST-37", "ST-40b", "ST-41", "ST-48"),
    "country or ridge path beyond the last delivery": ("ST-03c", "ST-30", "ST-59"),
    "lookout with no delivery": ("ST-25",),
    "house lane off the named freight and market walks, not tested under load": (
        "ST-14a", "ST-14b", "ST-14c", "ST-15", "ST-16", "ST-17", "ST-18", "ST-23a", "ST-23b", "ST-27a", "ST-27b",
        "ST-27c", "ST-27d", "ST-27e", "ST-28", "ST-29", "ST-42", "ST-46", "ST-51", "ST-52"),
    "inside the training hall, no delivery crosses the floor": ("hall-to-sliders",),
    "the braced signal tower takes one keeper with a load 1.9 m tall and 0.95 m wide, see the landmark departures": tuple(
        TOWER_FLIGHTS),
}


def haul(tread):
    """Distance from the lip in goings along the bank normal in infra/banks.py."""
    t = tread * .28 / math.hypot(7.2, 2.2)
    return (52.1 - t * 7.2, 294.2 - t * 2.2, 2. - max(0, tread) * 2.8 / 17)


def routes(city):
    """Use the actual grade breaks, including level rests and the offset court entry."""
    streets = {s["id"]: s["points"] for s in city["streets"]}

    def join(*ids):
        path = streets[ids[0]].copy()
        for sid in ids[1:]:
            if path[-1] != streets[sid][0]:
                raise ValueError(f"Broken route to {sid}")
            path.extend(streets[sid][1:])
        return path

    # ST-40a shares the final four flights of ST-05b. The two public exits
    # leave the practice floor without ever going through the hall.
    paths = {s["id"]: s["points"] for s in city["streets"]
             if s["kind"] == "stair" and s["id"] not in {"ST-05b", "ST-05d", "ST-40a"}}
    court = (291, 259, 10)
    edge, landing, nose = next(p["line"] for p in city["piers"] if p["id"] == "East quay pier")
    paths.update({
        "pilgrim-to-beacon": join("ST-05a", "ST-05b", "ST-05c", "ST-05d"),
        "freight-to-customs": join("ST-00b", "ST-00c") + streets["ST-00d"][1:3],
        "arch-to-hall": join("ST-58a", "ST-26") + [court, (302, 259, 10), (304, 259, 10.9), (305, 259, 10.9)],
        "hall-to-sliders": [(314, 259, 10.9), (307, 259, 10.9)],
        "court-to-tea": [court, *streets["ST-43"]],
        "court-to-high-street": [court, (285, 266, 10), (285, 273, 10), *reversed(streets["ST-58d"])],
        "west-walk": streets["ST-44"],
        "east-quay": [(206, 263, 4), edge, landing, (nose[0] - .6, *nose[1:])],
        "haul-steps-dry": [haul(-1.5), haul(0), haul(10.5)],  # turn on tread 11, 19 cm above water
    })
    for district, (room, street, inside, opening, yaw) in _ROOMS.items():
        turns = DISTRICT_APPROACH_TURNS.get(room, ())
        if yaw is None:
            paths[room] = [street, (*opening, inside[2]), *turns, inside]  # open sling shed
        else:
            x, y = DISTRICT_OPEN_DOORS[f"district-{district}-room-in"][0][:2]
            paths[room] = [street, *turns, (*plan(x, y)[:2], inside[2])]  # porch, outside the shut leaf
            if room in DISTRICT_ROOM_TURNS:
                paths[room + "-inside"] = [*DISTRICT_ROOM_TURNS[room], inside]  # crossing the door needs play
    return paths


def samples(path):
    points = [world_cm(*p) for p in path]
    yield points[0]
    for a, b in zip(points, points[1:]):
        n = math.ceil(math.dist(a[:2], b[:2]) / PITCH)
        if not n:
            raise ValueError(f"Zero run at {a}")
        for i in range(1, n + 1):
            yield tuple(x + (y - x) * i / n for x, y in zip(a, b))


def treads(city):
    """Expected support at tread centres. A bare bank can have the right grade."""
    for f in city["stairs"]:
        sid = f["street"]
        if sid == "ST-40a":  # built once as the wider ST-05b
            continue
        route = "pilgrim-to-beacon" if sid in {"ST-05b", "ST-05d"} else sid
        a, b = sorted((f["from"], f["to"]), key=lambda q: q[2])
        yield route, f["id"], "SM_Stair_" + sid.replace("-", ""), a, b, f["risers"], f["risers"]
    south = next(c for c in city["crossings"] if c["id"] == "South")
    for i, f in enumerate(south["flights"], 1):
        # The final rise is onto the arch landing, so n-1 intermediate treads.
        yield "arch-to-hall", f"arch-{i}", "SM_SouthArch_Deck", f["from"], f["to"], f["risers"], f["risers"] - 1
    pier = next(p for p in city["piers"] if p["id"] == "East quay pier")
    yield "east-quay", pier["id"], "SM_Pier_Eastquaypier", *pier["line"][:2], pier["risers"], pier["risers"]
    yield "haul-steps-dry", "wharf", "SM_HaulSteps", haul(0), haul(11), 11, 11


def check_treads(city, rows, trace):
    for route, name, mesh, a, b, rises, count in treads(city):
        row = rows[route]
        row["treads"] = row.get("treads", 0) + count
        for i in range(count):
            e, s = (p + (q - p) * (i + .5) / count for p, q in zip(a[:2], b[:2]))
            x, y, h = world_cm(e, s, a[2] + (b[2] - a[2]) * (i + 1) / rises)
            hit = trace((x, y, h + 50), (x, y, h - 30), FOOT)
            if not hit or hit["overlap"] or hit["mesh"] != mesh or abs(hit["z"] - FOOT - h) > 4:
                row["faults"] += 1
                row["examples"].append(dict(reason=f"{name} tread {i + 1} expected {mesh} within 4 cm",
                                            atCm=[round(v, 1) for v in (x, y, h)], hit=hit))


def check(path, trace):
    """A small sphere bridges paving joints. A second finds where the rounded
    base of a 40 cm capsule must lift over a nosing. Keep the head at 180 cm
    above measured footing even when the base has to clear the next tread.
    """
    result = dict(pointsM=path, stations=0, sweeps=0, maxRiseCm=0., faults=0, examples=[])
    previous = None

    def fault(reason, hit=None, **details):
        result["faults"] += 1
        result["examples"].append(dict(reason=reason, atCm=[round(v, 1) for v in point], hit=hit, **details))

    for point in samples(path):
        result["stations"] += 1
        x, y, z = point
        contacts = []
        for radius in (FOOT, RADIUS):
            hit = trace((x, y, z + radius + 60), (x, y, z + radius - 60), radius)
            if not hit or hit["overlap"]:
                fault(f"missing or overlapping support r={radius}", hit)
                break
            contacts.append(hit)
        if len(contacts) < 2:
            previous = None
            continue
        foot, body = contacts
        floor, base = foot["z"] - FOOT, body["z"] - RADIUS
        # On the steepest stair a 40 cm round base reaches two treads
        # ahead. Flag larger lifts instead of riding over an obstruction.
        lift = max(0., base - floor)
        if lift > 28:
            fault("obstruction below capsule", body, foot=foot, liftCm=round(lift, 3))
        if previous:
            a, b, h, last_lift, last_foot = previous
            rise = abs(floor - h)
            result["maxRiseCm"] = max(result["maxRiseCm"], round(rise, 3))
            if rise > STEP + .01:  # 0.1 mm query tolerance
                fault(f"support jump {rise:.3f} cm", foot, previous=last_foot, deltaCm=round(floor - h, 3))
            half = (HEAD - min(28., max(lift, last_lift)) - 3.) / 2  # 3 cm sweep skin
            start, end = (a, b, h + HEAD - half), (x, y, floor + HEAD - half)
            for direction, p, q in (("out", start, end), ("back", end, start)):
                result["sweeps"] += 1
                obstruction = trace(p, q, RADIUS, half)
                if obstruction:
                    fault(f"blocked {direction}", obstruction)
        previous = (x, y, floor, lift, foot)
    if not result["sweeps"]:
        fault("no supported segments")
    return result


def along(path, *more):
    """Join routes that share an end point."""
    path = [tuple(p) for p in path]
    for other in more:
        other = [tuple(p) for p in other]
        if math.dist(path[-1], other[0]) > .001:
            raise ValueError(f"Broken loaded route at {path[-1]} and {other[0]}")
        path += other[1:]
    return path


def flight(lots, name, before, after):
    """Centre line of one interior flight with level floor at both ends."""
    lot_id, x, north, yaw, low, high, rises, going = FLIGHTS[name]
    lot, a = lots[lot_id], math.radians(yaw)
    run = (rises - 1) * going  # The last rise is onto the floor above.

    def at(distance, height, aside=0.):
        east = x - math.sin(a) * distance - math.cos(a) * aside
        up = north + math.cos(a) * distance - math.sin(a) * aside
        return (*lot_to_plan(lot, east, -up), lot["floor"] + height)

    return [at(-before, low), at(0, low), at(run, high), at(run + after, high)], at


def loaded_routes(city):
    """name -> (points, turn round at the far end). Freight, market, both crossings, D6 and the named stairs."""
    street = {s["id"]: s["points"] for s in city["streets"]}
    lots = {lot["id"]: lot for lot in city["lots"]}
    walk = routes(city)
    court, gate = (291, 259, 10), (280, 259, 10)
    paths = {
        # The cart route of AC-003, over the north crossing and through the inspection yard.
        "hoist-to-teahouse": along(*(street["ST-" + k] for k in ("00a", "00b", "00c", "00d", "01a", "01b"))),
        "packing-lane": street["ST-02"],
        "quay-lane": street["ST-06"],
        "south-wharf": street["ST-07"],
        "market-loop": street["ST-08"],
        "north-quay": along(street["ST-09a"], street["ST-09b"], street["ST-09c"]),
        "market-lane-10": street["ST-10"],
        "market-lane-11": street["ST-11"],
        "market-lane-12": along(street["ST-56"], street["ST-12"]),
        "market-lane-57": street["ST-57"],
        "sling-lane": street["ST-54"],
        "market-water-stair": along(street["ST-55a"], street["ST-55b"]),
        "bank-quay": street["ST-13"],
        "customs-bypass": along(street["ST-50"], street["ST-19"]),
        # South crossing to the yard, by the bank walk and by the high street.
        "south-arch-to-court": along(street["ST-58a"], street["ST-26"], [gate, court]),
        "high-street": along(street["ST-58b"], street["ST-58c"], street["ST-58d"]),
        "court-to-tea": walk["court-to-tea"],
        "west-walk": walk["west-walk"],
        "gallery-to-well-branch": along(street["ST-22b"][::-1], street["ST-22a"][::-1]),
        "garden-road": along(street["ST-03a"], street["ST-03b"]),
        # D6. The way back is the descent.
        "pilgrim-to-beacon": walk["pilgrim-to-beacon"],
        "watch-stair": street["ST-39"],
        "shore-lane": along(street["ST-49"], street["ST-38"][::-1]),
        # Water stairs and piers.
        "teahouse-water-stair": street["ST-47"],
        "east-quay": walk["east-quay"],
        "haul-steps-dry": walk["haul-steps-dry"],
    }
    paths = {name: (path, True) for name, path in paths.items()}
    # Porches and the open sling shed end at the shut door. D4-24 also has its aisle.
    for district, (room, *_) in _ROOMS.items():
        paths[room] = (walk[room], True)
    paths["D4-24_R2-inside"] = (walk["D4-24_R2-inside"], True)
    # A level approach from the room, then the flight. The approach shows whether a load can reach the first step.
    points, at = flight(lots, "warehouse", .68, .8)
    paths["warehouse-stair"] = ([at(-.68, 0, -2.), *points], False)
    paths["den-stair"] = (flight(lots, "den", .7, .8)[0], False)  # outside, from the quay to the loft door
    lower, _ = flight(lots, "guildhall-lower", .8, .73)
    upper, _ = flight(lots, "guildhall-upper", .73, .8)
    paths["guildhall-stair"] = ([*lower, *upper], False)
    # Two flights with a quarter turn on the landing between them.
    lower, _ = flight(lots, "customs-lower", .7, 1.045)
    upper, _ = flight(lots, "customs-upper", 1., .8)
    paths["customs-stair"] = (along(lower, upper), False)
    lower, _ = flight(lots, "teahouse-lower", .8, .73)
    middle, _ = flight(lots, "teahouse-middle", .73, .8)
    paths["teahouse-stair-lower"] = ([*lower, *middle], False)  # both flights and the half landing between them
    paths["teahouse-stair-upper"] = (flight(lots, "teahouse-upper", .8, .8)[0], False)
    return paths


def load_stairs(city):
    """Every stair a loaded route climbs: mesh, foot and head in world cm, tread depth, rises, width and if it is a ramp.

    Only their own treads may lie more than one step above the feet, under the front of the load or as it swings round.
    """
    lots = {lot["id"]: lot for lot in city["lots"]}
    widths = {f["id"]: f["width"] for f in city["stairs"]}
    out = []

    def add(mesh, foot, head, going, rises, width, ramp=False):
        if foot[2] > head[2]:
            foot, head = head, foot
        out.append((mesh, world_cm(*foot), world_cm(*head), going * 100, rises, width * 100, ramp))

    for _, name, mesh, a, b, rises, count in treads(city):
        add(mesh, a, b, math.dist(a[:2], b[:2]) / count, rises, widths.get(name, 6.))
    for name, (lot_id, *_, rises, going) in FLIGHTS.items():
        (_, foot, head, _), _ = flight(lots, name, .5, .5)
        add(FLIGHT_MESH[lot_id], foot, head, going, rises, 2., True)
    # The porch steps in front of the rooms, as arch/houses.py builds them: one ramp of collision under stone treads.
    porches = {r["id"]: r for lot in json.loads((STAGE / "Placements/rooms_houses.json").read_text(encoding="utf-8"))[
        "lots"] for r in lot["rooms"] if r["purpose"] == "porch"}
    for room, *_ in _ROOMS.values():
        lot, porch = lots[room.split("_")[0]], porches.get(room.replace("_R2", "_R1"))
        height = lot["floor"] - lot["pad"]["h"]
        if porch is None or height < STEP / 100:
            continue
        door = next(o for o in porch["openings"] if o["kind"] == "door")
        rises = max(math.ceil(height / .17 - .15), math.ceil(height / .18 - 1e-9))
        run, outward = (rises - 1) * .31 + .2, 1 if door["side"] == "N" else -1  # rects run east and south
        edge = porch["rect"][3 if outward > 0 else 1] + outward * .3
        head, foot = ((*lot_to_plan(lot, door["at"][0], south), z) for south, z in (
            (edge, lot["floor"]), (edge + outward * run, lot["pad"]["h"])))
        add("SM_House_" + lot["id"].replace("-", "_"), foot, head, run / rises, rises, lot["approach"]["width"] + .5)
    return out


def ramp_height(distance, run, climb):
    """Top of the one collision ramp under a timber flight, above its foot. It meets the floor above at the last nosing.

    With the last rise folded in, it is steeper than the treads, most of all on a short flight.
    """
    return min(climb, max(0., (distance + RAMP_TOE) * climb / (run + RAMP_TOE)))


def tread_limit(stairs, mesh, point, yaw):
    """Highest collision of a listed stair under the load here, in cm, or None where no listed stair lies under it."""
    best = None
    for name, foot, head, going, rises, width, ramp in stairs:
        if name != mesh:
            continue
        run = math.dist(foot[:2], head[:2])
        ux, uy = (head[0] - foot[0]) / run, (head[1] - foot[1]) / run
        x, y = point[0] - foot[0], point[1] - foot[1]
        turn = math.radians(yaw) - math.atan2(uy, ux)
        c, s = abs(math.cos(turn)), abs(math.sin(turn))
        deep, wide = LOAD["depthCm"] / 2, LOAD["widthCm"] / 2
        along, reach = x * ux + y * uy, deep * c + wide * s
        if along + reach <= 0 or along - reach >= run or abs(y * ux - x * uy) - deep * s - wide * c >= width / 2:
            continue
        climb = head[2] - foot[2]
        top = ramp_height(along + reach, run, climb) if ramp else (
            climb * min(rises, math.floor((along + reach) / going) + 1) / rises)
        best = max(best or -math.inf, foot[2] + top + WEAR)
    return best


def carried(name, path):
    """The line a carrier takes along a drawn route."""
    swap = CARRIED.get(name, {})
    return [q for p in path for q in swap.get(tuple(p[:2]), [p])]


def poses(path, turn_round=False):
    """Centre and heading of the load at every step. A corner is turned on the spot, never skipped."""
    points = [world_cm(*p) for p in path]
    heading = None
    for a, b in zip(points, points[1:]):
        run = math.dist(a[:2], b[:2])
        if not run:
            raise ValueError(f"Zero run at {a}")
        yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        if heading is None:
            yield a, yaw
        else:
            turn = math.remainder(yaw - heading, 360)
            yield from turning(a, heading, turn)
            yaw = heading + turn  # stays continuous past 180 degrees
        for i in range(1, math.ceil(run / PITCH) + 1):
            f = i / math.ceil(run / PITCH)
            yield tuple(u + (v - u) * f for u, v in zip(a, b)), yaw
        heading = yaw
    if turn_round:
        yield from turning(points[-1], heading, 180.)


def turning(point, heading, angle):
    count = math.ceil(abs(angle) / TURN - 1e-9)
    for i in range(1, count + 1):
        yield point, heading + angle * i / count


def check_load(path, trace, box, turn_round=False, stairs=()):
    """Carry the box along the path and back. The feet follow the measured floor. The load clears what is under it."""
    result = dict(pointsM=[list(p) for p in path], stations=0, sweeps=0, turnPoses=0, maxLiftCm=0., overTreadsCm={},
                  faults=0, kinds={}, examples=[])
    kinds = Counter()
    steps = list(poses(path, turn_round))
    feet = [trace((x, y, z + FOOT + 60), (x, y, z + FOOT - 60), FOOT) for (x, y, z), _ in steps]

    def fault(reason, hit=None, **details):
        result["faults"] += 1
        kinds[f"{reason}: {hit['mesh'] or hit['actor'] if hit else 'nothing'}"] += 1
        if len(result["examples"]) < 12:
            result["examples"].append(dict(reason=reason, atCm=[round(v, 1) for v in point], yawDeg=round(yaw, 1),
                                           hit=hit, **details))

    previous = None
    for (point, yaw), foot in zip(steps, feet):
        result["stations"] += 1
        x, y, _ = point
        if not foot or foot["overlap"]:
            fault("no footing", foot)
            previous = None
            continue
        floor = foot["z"] - FOOT
        sole = box((x, y, floor + 64), (x, y, floor - 30), yaw, 2.)
        if not sole or sole["overlap"]:
            fault("load has no room to stand", sole)
            previous = None
            continue
        lift = max(0., sole["z"] - 2. - floor)
        result["maxLiftCm"] = max(result["maxLiftCm"], round(lift, 2))
        if lift > STEP + .1:
            # Only the treads of a listed stair may be higher, and no higher than that stair is under this load.
            limit = tread_limit(stairs, sole["mesh"], point, yaw)
            if limit is None or floor + lift > limit:
                fault("obstacle under the load", sole, liftCm=round(lift, 1))
                previous = None
                continue
            highest = result["overTreadsCm"].get(sole["mesh"], 0.)
            result["overTreadsCm"][sole["mesh"]] = max(highest, round(lift, 2))
        if previous:
            start, last_yaw, last_floor, last_lift = previous
            half = (LOAD["heightCm"] - max(lift, last_lift) - SKIN) / 2
            here = (x, y, floor + LOAD["heightCm"] - half)
            there = (*start, last_floor + LOAD["heightCm"] - half)
            if yaw != last_yaw:
                result["turnPoses"] += 1
                there = (x, y, here[2] + .1)  # A sweep has one heading. Test the turned pose where it stands.
            legs = [(there, here)]
            if yaw == last_yaw and abs(floor - last_floor) > 3:
                # The feet change treads between two stations. The load is carried level at the higher tread and only
                # then let down. One slanted sweep would push it through the nosing on any going under 28 cm.
                over = (*(here if floor < last_floor else there)[:2], max(there[2], here[2]))
                legs = [(there, over), (over, here)]
            for direction, a, b in [("out", *leg) for leg in legs] + [("back", b, a) for a, b in legs[::-1]]:
                if a == b:
                    continue
                result["sweeps"] += 1
                hit = box(a, b, yaw, half)
                if hit:
                    fault(f"load blocked {'turning' if yaw != last_yaw else direction}", hit)
                    break
        previous = (x, y), yaw, floor, lift
    if not result["sweeps"]:
        point, yaw = steps[0]
        fault("no clear stretch")
    result["kinds"] = dict(kinds.most_common())
    return result


def describe(ue, hit):
    if hit is None:
        return None
    fields = hit.to_tuple()  # native BreakHitResult
    if not fields[0]:
        return None
    actor, component = fields[9:11]
    mesh = component.get_editor_property("static_mesh") if isinstance(component, ue.StaticMeshComponent) else None
    return dict(z=fields[4].z, overlap=fields[1], actor=actor.get_actor_label() if actor else "",
                mesh=mesh.get_name() if mesh else "", impactCm=[round(v, 1) for v in fields[5].to_tuple()])


def queries(ue, world):
    options = (PROFILE, False, [], ue.DrawDebugTrace.NONE, True)

    def trace(a, b, radius, half=None):
        args = (world, ue.Vector(*a), ue.Vector(*b), radius)
        hit = (ue.SystemLibrary.sphere_trace_single_by_profile(*args, *options) if half is None else
               ue.SystemLibrary.capsule_trace_single_by_profile(*args, half, *options))
        return describe(ue, hit)
    return trace


def box_query(ue, world):
    def box(a, b, yaw, half):
        hit = ue.SystemLibrary.box_trace_single_by_profile(
            world, ue.Vector(*a), ue.Vector(*b), ue.Vector(LOAD["depthCm"] / 2, LOAD["widthCm"] / 2, half),
            ue.Rotator(roll=0, pitch=0, yaw=yaw), PROFILE, False, [], ue.DrawDebugTrace.NONE, True)
        return describe(ue, hit)
    return box


# On the first editor tick one can hit bare terrain through the ISMs.
# Check known deck and tread meshes, not just a plausible elevation.
CONTROLS = {"SM_SouthArch_Deck": (168.634, 344.902, 8.), "SM_NorthCrossing_Deck": (140.434, 158.827, 7.9),
            "SM_Stair_ST47": (270.87, 208, 10.8), "SM_Pier_Eastquaypier": (216.16, 263, 2.29)}


def settle(trace, controls):
    """Wait until the known meshes answer twice in a row."""
    stable = 0
    for _ in range(600):
        missing = {}
        for name, pos in controls.items():
            x, y, h = world_cm(*pos)
            hit = trace((x, y, h + 60), (x, y, h - 40), FOOT)
            if not hit or hit["mesh"] != name or hit["overlap"]:
                missing[name] = hit
        stable = 0 if missing else stable + 1
        if stable == 2:
            break
        yield
    else:
        raise RuntimeError(f"Unconfirmed collision after 600 ticks: {missing}")


def loaded_probe(trace, box, map_path, log):
    """R-04. Every named freight, market, crossing, descent and stair route with a load, out and back."""
    city = load_city()
    yield from settle(trace, CONTROLS)
    # A load that passes a shut door would prove nothing. D4-24 is closed in the saved map.
    _, street, inside, opening, yaw = _ROOMS["D4"]
    x, y, z = world_cm(*opening, inside[2])
    a = math.radians(yaw)
    front, behind = ((x + d * math.cos(a), y + d * math.sin(a), z + 125.) for d in (90., -90.))
    door = box(front, behind, yaw, 115.)
    if not door or door["overlap"] or not door["mesh"].startswith("SM_Door"):
        raise RuntimeError(f"The shut tea shop door did not stop the load: {door}")
    rows, stairs = {}, load_stairs(city)
    for name, (path, turn_round) in loaded_routes(city).items():
        rows[name] = r = check_load(carried(name, path), trace, box, turn_round, stairs)
        log(f"loaded: {name} {r['stations']} stations, {r['sweeps']} sweeps, {r['turnPoses']} turn poses, "
            f"{r['faults']} faults{', ' + str(r['kinds']) if r['faults'] else ''}")
        yield
    failed = [name for name, r in rows.items() if r["faults"]]
    write_json(LOADED_REPORT, dict(
        mapSha256=hashlib.sha256(map_path.read_bytes()).hexdigest(),
        surveySha256=hashlib.sha256((SOURCE / "city.json").read_bytes()).hexdigest(), profile=PROFILE, load=LOAD,
        loadSource=LOAD_SOURCE, pitchCm=PITCH, turnDeg=TURN, skinCm=SKIN, shutDoor=door,
        scope="Editor collision, doors shut, upright box, corners turned on the spot. No movement or cooked collision.",
        routes=rows, notLoaded={reason: list(names) for reason, names in UNLOADED.items()}, failed=failed))
    log(f"loaded: {len(rows)} routes, {sum(r['sweeps'] for r in rows.values())} sweeps, "
        f"{LOADED_REPORT.relative_to(ROOT)}")
    if failed:
        raise RuntimeError(f"Blocked under load: {failed}")
    log("loaded: PASS")


def probe(trace, map_path, log):
    city = load_city()
    targets = routes(city)
    yield from settle(trace, CONTROLS)
    rows = {}
    for route, path in targets.items():
        rows[route] = check(path, trace)
        yield
    check_treads(city, rows, trace)
    for route, r in rows.items():
        if r["faults"]:
            log(f"traversal: {route} {r['faults']} faults, first {r['examples'][0]}")
    failed = [name for name, r in rows.items() if r["faults"]]
    write_json(REPORT, dict(mapSha256=hashlib.sha256(map_path.read_bytes()).hexdigest(),
                            surveySha256=hashlib.sha256((SOURCE / "city.json").read_bytes()).hexdigest(),
                            profile=PROFILE, pitchCm=PITCH, footRadiusCm=FOOT, maxStepCm=STEP, radiusCm=RADIUS,
                            headCm=HEAD, scope="Editor centrelines, closed doors, adaptive base, no movement simulation",
                            routes=rows, failed=failed))
    log(f"traversal: {len(rows)} routes, {sum(r['sweeps'] for r in rows.values())} sweeps, {REPORT.relative_to(ROOT)}")
    if failed:
        raise RuntimeError(f"Review blocked routes: {failed}")
    log("traversal: PASS")


def main():
    import unreal as ue
    from ue_util import MAP, ensure_sublevels_loaded, log

    loaded = os.environ.get("SJX_TRAVERSAL") == "loaded"
    (LOADED_REPORT if loaded else REPORT).unlink(missing_ok=True)
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError(f"Cannot open {MAP}")
    ensure_sublevels_loaded()
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    trace, map_path = queries(ue, world), ROOT / "Content" / (MAP.removeprefix("/Game/") + ".umap")
    run = loaded_probe(trace, box_query(ue, world), map_path, log) if loaded else probe(trace, map_path, log)

    def tick(_dt):
        if run.gi_running:
            return
        try:
            next(run)
            return
        except StopIteration:
            pass
        except Exception:
            ue.log_error("[SJX] traversal failed\n" + traceback.format_exc())
        ue.unregister_slate_post_tick_callback(handle)
        ue.EditorPythonScripting.set_keep_python_script_alive(False)

    handle = ue.register_slate_post_tick_callback(tick)
    ue.EditorPythonScripting.set_keep_python_script_alive(True)


def command(argv=None):
    """Outside Unreal: print the plan, or start the loaded walk through the shared queue."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--loaded", action="store_true", help="run the loaded walk in the editor")
    choice.add_argument("--plan", action="store_true", help="print the loaded routes without starting Unreal")
    args = parser.parse_args(argv)
    if args.plan:
        print(f"load {LOAD['widthCm']:.0f} x {LOAD['depthCm']:.0f} x {LOAD['heightCm']:.0f} cm. {LOAD_SOURCE}")
        for name, (path, turn_round) in loaded_routes(load_city()).items():
            path = carried(name, path)
            length = sum(math.dist(a[:2], b[:2]) for a, b in zip(path, path[1:]))
            print(f"{name}: {length:.0f} m each way, {len(list(poses(path, turn_round)))} poses")
        for reason, names in UNLOADED.items():
            print(f"not loaded, {reason}: {', '.join(names)}")
        return 0
    from run import TEMPLATE, launch  # The plain interpreter only. Unreal enters through main().

    session = (ROOT / "tools/shuangjin/engine/session.py").as_posix()
    return launch([TEMPLATE, f"-ExecutePythonScript={session}", "-unattended", "-nop4", "-nosplash", "-nosound",
                   "-RenderOffscreen", "-stdout", "-FullStdOutLogOutput"], "loaded.log",
                  {"SJX_STEPS": "traversal.py", "SJX_TRAVERSAL": "loaded", "PYTHONDONTWRITEBYTECODE": "1"},
                  success="[SJX] loaded: PASS")


if __name__ == "__main__":
    raise SystemExit(command())
