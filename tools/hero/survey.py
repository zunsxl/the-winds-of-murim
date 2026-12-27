"""Where the city has steps, from its own survey and building tables. The rules judge her speed by this, never by what
her stair probe says it saw.

`python -m tools.hero.scripts` writes flights.json from here, and `python -m tools.hero.measure --flights` compares every
foot and head with the real collision.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from tools.shuangjin.arch import joinery
from tools.shuangjin.arch.geo import rz
from tools.shuangjin.arch.houses import ROT, House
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


class Porch(House):
    """Only as much of a house as its builder asks when it lays the entry flight: the lot, the side of the door and the
    ground. How deep the foundation goes does not matter here, and the builder asks for the same points several times."""

    def __init__(self, lot):  # none of the building, so the base class is not set up
        self.lot, self.door_side, self.known = lot, lot["door"], {}

    def ground(self, x, y, sub=False):
        if sub:
            return 0.0
        if (x, y) not in self.known:
            self.known[x, y] = super().ground(x, y)
        return self.known[x, y]


def porch(lot, rect):
    """(foot, head, width, going) of the entry flight of a house, in plan metres. None for a single riser, which is a sill.

    The table keeps only the space that a flight of 31 cm treads would need, also where the house has shorter ones: on a
    steep apron the builder falls back to 26 cm. So the builder's own rule is asked, and never a copy of it. The first
    version divided the space by 31 cm and was wrong at seven porches."""
    turn = rz(-ROT[lot["door"]])[:2, :2]  # the table is in lot metres. The builder has the entrance to the south
    corners = np.array([turn @ (east, -south) for east, south in (rect[:2], rect[2:])])
    (left, _), (right, wall) = corners.min(0), corners.max(0)
    middle, width, edge = (left + right) / 2, right - left - .5, wall - .05
    foot, _, going, _ = Porch(lot).front_flight(middle, edge, width)
    treads = joinery.stone_risers(-foot, .17) - 1
    if not treads:
        return None
    # The yard is levelled to the pad. Only where it falls away so steeply is the first stone set to the ground.
    low = lot["floor"] + foot if going < .31 else lot["pad"]["h"]
    ends = []
    for out, height in ((treads * going, low), (0.0, lot["floor"])):
        east, north = turn.T @ (middle, edge - out)
        ends.append((*lot_to_plan(lot, float(east), float(-north)), height))
    return *ends, width, going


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
            if found := porch(lot, house["steps"]["rect"]):
                add(f"{lot['id']}-porch", "porch", *found)
        for stair in house["stairs"]:
            run = math.dist(stair["foot"], stair["top"])
            add(f"{lot['id']}-stair", "indoor", local(lot, *stair["foot"], lot["floor"] + stair["from"]),
                local(lot, *stair["top"], lot["floor"] + stair["to"]), stair["width"], run / round(run / .26))
    return sorted(out, key=lambda f: f["name"])


def text(found):
    return "[\n" + ",\n".join(json.dumps(f, separators=(",", ":")) for f in found) + "\n]\n"


def load():
    return json.loads(FLIGHTS.read_text(encoding="utf-8"))
