"""Resolve the authored destinations onto measured, connected floor samples."""
from __future__ import annotations

import math

import numpy as np

from tools.shuangjin.common.frame import lot_to_plan, plan, ue
from tools.shuangjin.survey.geom import line_dist
from .passages import RADIUS_CM
from .survey import outdoor_sites, residents, rooms


def site(lot, local, height):
    return ue(*lot_to_plan(lot, *local), height)


def room_site(ground, lot, block, room):
    """Within the room's own rectangle and on its own floor, even if a floor above is closer in XY."""
    x, y, u, v = room["rect"]
    centre = site(lot, ((x + u) / 2, (y + v) / 2), block["floor"] + room["floor"])
    rows = ground.around(centre, math.hypot(u - x, v - y) * 50, 18)
    theta = math.radians(lot["yaw"])
    dx, dy = (ground.xyz[rows, :2] - centre[:2]).T
    e = dx * math.cos(theta) + dy * math.sin(theta)
    s = -dx * math.sin(theta) + dy * math.cos(theta)
    inside = (abs(e) < (u - x) * 50) & (abs(s) < (v - y) * 50)
    return centre, rows[inside]


def sample_line(points, interval=700):
    """Every change of direction and grade, and intermediate points on long runs."""
    p = np.asarray([ue(*a) for a in points])
    for a, b in zip(p, p[1:]):
        n = max(1, math.ceil(np.linalg.norm(b - a) / interval))
        for i in range(n):
            yield a + (b - a) * (i / n)
    yield p[-1]


def flights(city, lots):
    """The city streets and bridges, timber flights, outside stairs and dry waterfront landings."""
    from tools.shuangjin.arch.landmarks.check_stairs import BLOCKS, ENTRIES, TIMBER
    from tools.shuangjin.engine.traversal import haul

    for flight in city["stairs"]:
        yield flight["id"], ue(*flight["from"]), ue(*flight["to"])
    arch = next(c for c in city["crossings"] if c["id"] == "South")
    for i, flight in enumerate(arch["flights"], 1):
        yield f"South/{i}", ue(*flight["from"]), ue(*flight["to"])
    pier = next(p for p in city["piers"] if p["id"] == "East quay pier")
    yield "EastQuay", ue(*pier["line"][0]), ue(*pier["line"][1])
    yield "Haul", ue(*haul(-1)), ue(*haul(10.5))

    for block in rooms():
        lot = lots[block["lot"]]
        for i, f in enumerate(block.get("stairs", []), 1):
            yield (f"{lot['id']}/indoor{i}", site(lot, f["foot"], block["floor"] + f["from"]),
                   site(lot, f["top"], block["floor"] + f["to"]))
        steps = block.get("steps")
        if not steps or block["family"] == "landmark":
            continue
        x, y, u, v = steps["rect"]
        side = steps["side"]
        if side in ("N", "S"):
            ends = [((x + u) / 2, j) for j in (y, v)]
        else:
            ends = [(i, (y + v) / 2) for i in (x, u)]
        if side in ("S", "E"):
            ends.reverse()
        yield (f"{lot['id']}/front", site(lot, ends[0], lot["grade"][side]),
               site(lot, ends[1], block["floor"]))

    ids = dict(BlackMarketDen="D1-01", CanalWarehouse="D2-01", CustomsHouse="D3-01", PortGuildhall="D3-02",
               GrandTeahouse="D4-01", MartialHall="D4-02", HarborShrine="D6-01", SignalTower="D6-02")
    for group, entries in (("timber", TIMBER), ("stone", BLOCKS), ("service", sum(ENTRIES.values(), ()))):
        for i, (mesh, x, north, yaw, low, high, rises, going) in enumerate(entries, 1):
            lot = lots[ids[mesh.split("_")[0]]]
            angle = math.radians(yaw)
            run = (rises - 1) * going
            head = (x - math.sin(angle) * run, -north - math.cos(angle) * run)
            yield (f"{lot['id']}/{group}{i}", site(lot, (x, -north), lot["floor"] + low),
                   site(lot, head, lot["floor"] + high))


def public_stops(city):
    """Street, quay, bridge and square positions with a search radius in cm."""
    for street in city["streets"]:
        for i, point in enumerate(sample_line(street["points"])):
            if street["id"] != "ST-47" or i:
                yield f"{street['id']}/{i}", point, 265 if street["cart"] else 190
    for pier in city["piers"]:
        for i, point in enumerate(sample_line(pier["line"])):
            yield f"pier/{pier['id'].replace(' ', '')}/{i}", point, 165
    for bridge in city["crossings"]:
        for i, point in enumerate(sample_line(bridge["deck"], 300)):
            yield f"bridge/{bridge['id']}/{i}", point, 260 if bridge["id"] == "North" else 150
    for yard in city["courts"]:
        middle = ue(yard["e"] + yard["w"] / 2, yard["s"] + yard["d"] / 2, yard["h"])
        yield f"court/{yard['id']}", middle, 300


def outdoor_stops(ground, city):
    """A named place can lie on the edge of the quay or under the clerk's awning."""
    quays = [bank["line"] for bank in city["banks"] if bank["kind"] == "quay"]
    for name, at in outdoor_sites():
        radius = 125 if name.startswith("post/") else 200
        rows = ground.around(at, radius, 42)
        # The D1 quay marker is on the coping, 8 cm from the drop. Keep the full
        # standing radius on the quay even when a foot could rest on the rim.
        e, s, _ = plan(*ground.xyz[rows].T)
        clear = np.ones(len(rows), dtype=bool)
        for line in quays:
            clear &= line_dist(line, e, s) * 100 >= RADIUS_CM
        yield name, at, rows[clear]


def destinations(ground, city, links):
    lots = {lot["id"]: lot for lot in city["lots"]}
    places, failed = {}, []
    # The upper tread meets the cart way on a bend. The closest dry spot by distance alone
    # would send a walker over the same road twice, rounding the elbow to get back to the stair.
    boat_landing = next(b for (_, b), name in links.items() if name == "ST-47/cross1")

    def record(name, row):
        if name in places:
            raise ValueError(f"Duplicate destination {name}")
        places[name] = int(row)

    def aim(name, centre, rows):
        rows = rows[ground.reached[rows]]
        if not len(rows):
            failed.append(name)
            return
        offset = ground.xyz[rows] - centre
        # Prefer the right level at a landing, and give walls a hand's breadth at a turn.
        cost = np.hypot(np.linalg.norm(offset[:, :2], axis=1), 3 * offset[:, 2])
        cost += 4 * (6 - ground.clearance[rows])
        record(name, rows[cost.argmin()])

    def near(name, centre, radius, height=42):
        aim(name, centre, ground.around(centre, radius, height))

    for block in rooms():
        for room in block["rooms"]:
            aim(room["id"], *room_site(ground, lots[block["lot"]], block, room))
    record("ST-47/0", boat_landing)
    for name, centre, radius in public_stops(city):
        near(name, centre, radius)
    for name, centre, rows in outdoor_stops(ground, city):
        aim(name, centre, rows)
    for name, a, b in flights(city, lots):
        low, high = sorted((np.array(a), np.array(b)), key=lambda p: p[2])
        near(f"stair/{name}/foot", low, 125, 25)
        if name == "ST-47-F1":
            record(f"stair/{name}/head", boat_landing)
        else:
            near(f"stair/{name}/head", high, 125, 25)
        if high[2] - low[2] >= 100:
            near(f"stair/{name}/middle", (low + high) / 2, 110, 30)
    for resident in residents():
        near(f"home/{resident['key']}", resident["feetCm"], 165, 12)
    for (a, b), name in links.items():
        if name is None:
            continue
        if not ground.reached[a] or not ground.reached[b]:
            failed.append(name)
            continue
        for end, row in zip(("a", "b") if name.startswith("ST-") else ("in", "out"), (a, b)):
            record(f"{name}/{end}", row)
    if failed:
        raise ValueError(f"Unreachable destinations ({len(failed)}): {', '.join(failed)}")
    return places
