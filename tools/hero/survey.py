"""Where the city has steps, from its own survey and building tables. The rules judge her speed by this, never by what
her stair probe says it saw.

`python -m tools.hero.scripts` writes flights.json from here, and `python -m tools.hero.measure --flights` compares every
foot and head with the real collision.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from tools.shuangjin.common.frame import STAGE, lot_to_plan, ue
from tools.shuangjin.engine import traversal

FLIGHTS = Path(__file__).with_name("flights.json")

# The stone steps in front of the landmarks, as arch/landmarks/*.py builds them, in lot metres (east, south):
# lot, foot, the way up, width, treads, going.
LANDMARK_STEPS = (
    ("D1-01", (0, 7.14), (0, -1), 6.6, 2, .32), ("D3-01", (0, 7.42), (0, -1), 3.6, 3, .36),
    ("D3-02", (0, 10.06), (0, -1), 4.4, 3, .36), ("D4-01", (-1.05, 12.72), (0, -1), 5.4, 2, .36),
    ("D4-02", (-9, 0), (1, 0), 8.0, 5, .40), ("D6-01", (0, 7.12), (0, -1), 4.2, 3, .38),
    ("D6-02", (5.72, 0), (-1, 0), 2.6, 2, .36),
)


def flights(city):
    """[{name, kind, foot, head, width, tread, first, last}] in world cm. Kinds: public, porch, indoor.

    `foot` and `head` are the ends as the survey states them. `first` says how far before the foot the first step really
    is, and `last` how far before the head the last one is. measure.py --flights holds both to 3 cm on public ways."""
    lots, out = {lot["id"]: lot for lot in city["lots"]}, []

    def add(name, kind, foot, head, width, tread, first=0.0, last=0.0):
        if foot[2] > head[2]:
            foot, head = head, foot
        out.append({"name": name, "kind": kind, "foot": [round(v, 1) for v in ue(*foot)],
                    "head": [round(v, 1) for v in ue(*head)], "width": round(width * 100, 1), "tread": round(tread * 100, 2),
                    "first": first, "last": round(last * 100, 1)})

    def local(lot, east, south, height):
        return (*lot_to_plan(lot, east, south), height)

    for f in city["stairs"]:
        # The run has a going for every riser, so the last tread ends at the head and the last riser is one going before it.
        going = math.dist(f["from"][:2], f["to"][:2]) / f["risers"]
        add(f["id"], "public", f["from"], f["to"], f["width"], going, last=going)
    south = next(c for c in city["crossings"] if c["id"] == "South")
    for i, f in enumerate(south["flights"], 1):
        add(f"south-arch-{i}", "public", f["from"], f["to"], south["width"],
            math.dist(f["from"][:2], f["to"][:2]) / (f["risers"] - 1))
    pier = next(p for p in city["piers"] if p["id"] == "East quay pier")
    a, b = pier["line"][:2]
    # The last plank ends 19.5 cm out on the pier, 8 cm above its deck.
    add("east-quay-pier", "public", a, b, 3.2, math.dist(a[:2], b[:2]) / pier["risers"], first=19.5)
    a, b = traversal.haul(0), traversal.haul(11)
    add("haul-steps", "public", a, b, 6.0, math.dist(a[:2], b[:2]) / 11)

    for lot_id, foot, (ux, uy), width, treads, going in LANDMARK_STEPS:
        lot, run = lots[lot_id], treads * going
        add(f"{lot_id}-steps", "porch", local(lot, *foot, lot["pad"]["h"]),
            local(lot, foot[0] + ux * run, foot[1] + uy * run, lot["floor"]), width, going)
    for name, (lot_id, *_, rises, going) in {**traversal.FLIGHTS, **traversal.TOWER_FLIGHTS}.items():
        lookup = {**traversal.FLIGHTS, **traversal.TOWER_FLIGHTS}[name]
        _, x, north, yaw, low, high, *_ = lookup
        lot, turn, run = lots[lot_id], math.radians(yaw), (rises - 1) * going
        add(name, "indoor", local(lot, x, -north, lot["floor"] + low),
            local(lot, x - math.sin(turn) * run, -(north + math.cos(turn) * run), lot["floor"] + high),
            1.6 if name.startswith("tower") else 2.0, going)
    for house in json.loads((STAGE / "Placements/rooms_houses.json").read_text(encoding="utf-8"))["lots"]:
        lot = lots[house["lot"]]
        if house["steps"]:
            # houses.py stores the wall line, 5 cm outside it the last riser, then the run, then 30 cm before the first.
            x0, y0, x1, y1 = house["steps"]["rect"]
            out_way = 1 if house["steps"]["side"] == "S" else -1
            near, far = (y0, y1) if out_way > 0 else (y1, y0)
            run = abs(far - near) - .35
            if run > .2:  # a single riser is a sill, not a flight
                treads = max(1, round(run / .31))
                east = (x0 + x1) / 2
                add(f"{lot['id']}-porch", "porch", local(lot, east, near + out_way * (.05 + run), lot["pad"]["h"]),
                    local(lot, east, near + out_way * .05, lot["floor"]), x1 - x0 - .5, run / treads)
        for stair in house["stairs"]:
            run = math.dist(stair["foot"], stair["top"])
            add(f"{lot['id']}-stair", "indoor", local(lot, *stair["foot"], lot["floor"] + stair["from"]),
                local(lot, *stair["top"], lot["floor"] + stair["to"]), stair["width"], run / round(run / .26))
    return sorted(out, key=lambda f: f["name"])


def text(found):
    return "[\n" + ",\n".join(json.dumps(f, separators=(",", ":")) for f in found) + "\n]\n"


def load():
    return json.loads(FLIGHTS.read_text(encoding="utf-8"))
