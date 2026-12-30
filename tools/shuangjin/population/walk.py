"""How far people walk, in metres, from bed to workplace. Offline, from the survey and the room records alone.

    walk = Walk()                                    built once per process, about two seconds
    walk.metres(walk.node_bed("D2-02_R5_B1"), walk.node_room("D2-02_R2"))
    far = walk.from_node(walk.node_lot("D2-01"))     then far(node) for as many ends as you like
    walk.node_point(147, 246, 4)                     an outdoor spot, plan east and south, level if known

Outdoors people keep to surveyed ground: streets, stairs, bridge decks and piers up to EDGE from their sides, courts and
terraces up to EDGE from a wall. That ground is a raster of CELL. Two cells join if the step between them is at most CLIMB,
so a bank, a retaining wall or a bridge over a quay parts them. Indoors a leg crosses one room from opening to opening.
Only in the eight landmarks does it also cross a passage that the room records leave out, if no room lies in between.

Where it is uncertain the model errs on the long side:
  - Raster legs run in eight directions, up to 8 % longer than the straight line and never shorter.
  - Indoor legs follow the walls (east-west plus north-south), up to 41 % longer than the straight line. That stands for
    the furniture, which is not modelled.
  - Only the front of a house counts. Back doors would shorten some ways, but no record says what lies behind them.
  - Yards, gardens and gaps between houses are not walked, though the hero can cross many of them.
It leaves out what could lengthen a way: stalls and goods in the street, waiting for a cart, and closed shops. A spot
off the walkable ground is joined to it by a straight line of at most SNAP, which may cross soil or a gangway.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from typing import NamedTuple

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra

from tools.shuangjin.common.frame import STAGE, load_city, lot_to_plan, plan
from tools.shuangjin.engine.traversal import FLIGHTS, TOWER_FLIGHTS, routes
from tools.shuangjin.survey import geom
from tools.shuangjin.survey.ground import height as survey_height

BEDS = {"SM_Bed_Plank": "Plank", "SM_Bed_Made": "Made", "SM_Bed_Canopy": "Canopy", "SM_Pallet": "Pallet"}
CELL, EDGE = .5, .4  # m. EDGE is half the 80 cm a walker needs (dressing/ways.py)
CLIMB = .45          # m, maxStepHeightCm of HeroMovement.json. The steepest flight rises .42 over the diagonal of a cell
WINDOW = (-10., -30., 460., 560.)  # e0, s0, e1, s1. The two country roads go on beyond it
SNAP, LEVEL = 5., 1.  # m, how far and how much higher or lower the ground may lie from a spot that is asked for
LOOSE = .8           # m from the raster at which a spot needs ground of its own: a person beside a bridge stands on air
STAIR = 1.5          # m, clear width of the den's outside stair (arch/landmarks/den.py)
WALL = .6            # m, thickest wall between the two faces of one opening
OUT = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}
# Openings the builders in arch/landmarks make and the room records leave out: room -> (side, east, south) in lot metres.
OPENINGS = {
    "D4-01_Pit": [("N", -6.2, -.4), ("N", 6.2, -.4)],         # the aisles on both sides of the stage are kept clear
    "D4-01_Landing": [("W", 3.3, -5.2)],                      # the flight behind the stage arrives here
    "D2-01_LoftEast": [("W", 2.3, -4.1), ("S", 7., 3.)],      # one open floor round the hoist well, without partitions
}


class Node(NamedTuple):
    index: int
    lead: float  # m, from the spot asked for to the graph
    at: tuple    # plan east, south and height


class Spot(NamedTuple):
    index: int
    x: float     # lot metres east and south, height over the ground floor
    y: float
    z: float


@lru_cache(None)
def rooms():
    """lot -> its row of rooms and stairs."""
    return {row["lot"]: row for name in ("houses", "landmarks") for row in
            json.loads((STAGE / f"Placements/rooms_{name}.json").read_text(encoding="utf-8"))["lots"]}


@lru_cache(None)
def beds():
    """Every made up place to sleep. Bedding rolls and freight pallets are none."""
    found = {}
    for path in sorted((STAGE / "Placements").glob("rooms_dressing_D*.json")):
        for row in json.loads(path.read_text(encoding="utf-8"))["rows"]:
            if row["mesh"] in BEDS:
                found.setdefault(row["room"], []).append((row["at"], BEDS[row["mesh"]]))
    return {f"{room}_B{n}": {"lot": room.split("_")[0], "room": room, "type": kind, "atCm": at, "district": room[:2]}
            for room, rows in sorted(found.items()) for n, (at, kind) in enumerate(sorted(rows), 1)}


def flight_ends(x, north, yaw, low, high, rises, going):
    """Foot and head of a landmark flight in lot metres, from its row in traversal.py."""
    run, turn = (rises - 1) * going, math.radians(yaw)
    return (x, -north, low), (x - math.sin(turn) * run, -north - math.cos(turn) * run, high)


class Net:
    """Points in plan metres and the legs between them."""

    def __init__(self, points):
        self.points, self.legs = list(map(tuple, points)), {}

    def add(self, point):
        self.points.append(tuple(point))
        return len(self.points) - 1

    def join(self, i, j, metres):
        pair = (min(i, j), max(i, j))
        self.legs[pair] = max(min(metres, self.legs.get(pair, math.inf)), 1e-6)  # scipy may drop a zero


class Ground:
    """The outdoor raster: height of every cell that can be walked, and what shuts a straight line."""

    def __init__(self, city):
        e0, s0, e1, s1 = WINDOW
        self.e, self.s = np.meshgrid(np.arange(e0, e1, CELL) + CELL / 2, np.arange(s0, s1, CELL) + CELL / 2)
        self.lots = city["lots"]
        self.high, self.near = np.full(self.e.shape, np.nan), np.full(self.e.shape, np.inf)
        self.beside = np.zeros(self.e.shape, bool)
        self.wall, self.shut = (self._fill([geom.lot_rect(lot, (g,) * 4) for lot in self.lots]) for g in (EDGE, 0.))
        piers = [{**p, "points": p["line"]} for p in city["piers"]]
        # The quay between its court and its pier is paved, but only the engine's own walk across it says so.
        piers.append({"points": routes(city)["east-quay"][:2], "width": 4.})
        for way in city["streets"] + piers:
            for a, b in zip(way["points"], way["points"][1:]):
                self._way(a, b, way["width"] / 2 - EDGE)
        self._cut_ends()
        for c in city["courts"]:
            e, s = c["e"] + c["w"], c["s"] + c["d"]
            self._floor([(c["e"], c["s"]), (e, c["s"]), (e, s), (c["e"], s)], c["h"], c["h"])
        for t in city["terraces"]:
            self._floor(t["poly"], t["h"], t.get("hSouth", t["h"]), t.get("exclude", ()))
        for row in city["walls"] + city["retaining"]:
            for a, b in zip(row["line"], row["line"][1:]):
                if max(a[2] - a[3], b[2] - b[3]) > CLIMB:
                    self._barrier(a, b)
        self._outside_stairs()
        self.cells = np.flatnonzero(np.isfinite(self.high))
        self.points = np.c_[self.e.flat[self.cells], self.s.flat[self.cells], self.high.flat[self.cells]]
        i, j, _ = self.legs = self._legs()
        part = connected_components(coo_matrix((np.ones(len(i)), (i, j)), (len(self.cells),) * 2), directed=False)[1]
        self.reached = part == np.bincount(part).argmax()  # not the few pockets behind a wall that no way enters

    def _window(self, points, grow=0.):
        """The part of the raster round some points."""
        low, high = np.min(points, 0)[:2] - grow, np.max(points, 0)[:2] + grow
        (a, c), (b, d) = (((v - WINDOW[:2]) / CELL).astype(int).clip(0) for v in (low, high))
        return slice(c, d + 1), slice(a, b + 1)

    def _fill(self, polygons):
        out = np.zeros(self.e.shape, bool)
        for poly in polygons:
            part = self._window(poly)
            out[part] |= geom.inside(poly, self.e[part], self.s[part])
        return out

    def _way(self, a, b, half):
        """One straight piece. Where two ways meet, a cell takes the height of the nearer middle line."""
        part = self._window((a, b), half)
        gap, t = geom.seg_dist(a, b, self.e[part], self.s[part])
        mine = (gap <= half) & (gap < self.near[part])
        self.near[part] = np.where(mine, gap, self.near[part])
        self.high[part] = np.where(mine, a[2] + (b[2] - a[2]) * t, self.high[part])
        self.beside[part] |= (gap <= half) & (t > 0) & (t < 1)

    def _cut_ends(self):
        """Pieces have round ends, so that bends close. Past the end of a pier or a stair there is only water."""
        past = np.flatnonzero(np.isfinite(self.high) & ~self.beside)
        ground = survey_height(self.e.flat[past], self.s.flat[past])
        self.high.flat[past[abs(ground - self.high.flat[past]) > LEVEL]] = np.nan

    def _floor(self, poly, north, south, holes=()):
        """Open paving outside the ways. A sloping one falls evenly from north to south."""
        free = self._fill([poly]) & ~self.wall & np.isnan(self.high)
        for e0, s0, e1, s1 in holes:
            free &= ~((self.e >= e0) & (self.e <= e1) & (self.s >= s0) & (self.s <= s1))
        first, last = np.min(poly, 0)[1], np.max(poly, 0)[1]
        self.high = np.where(free, north + (south - north) * (self.s - first) / (last - first), self.high)

    def _outside_stairs(self):
        """Nobody walks through the underside of a flight that starts on the quay. Its foot stays open."""
        for owner, *row in FLIGHTS.values():
            foot, head = flight_ends(*row)
            if foot[2] < -.3:
                lot = next(q for q in self.lots if q["id"] == owner)
                a, b = (np.array(lot_to_plan(lot, *end[:2])) for end in (foot, head))
                half = STAIR / 2 + EDGE
                self._barrier(a + (b - a) * half / math.dist(a, b), b, half)

    def _barrier(self, a, b, half=EDGE):
        """Masonry too high to step over. Without the cells beside it no leg is long enough to cross it."""
        part = self._window((a, b), half)
        beside = geom.seg_dist(a, b, self.e[part], self.s[part])[0] < half
        self.high[part] = np.where(beside, np.nan, self.high[part])
        self.shut[part] |= beside

    def _legs(self):
        """(i, j, metres) between neighbouring cells."""
        number = np.full(self.high.shape, -1)
        number.flat[self.cells] = np.arange(len(self.cells))
        out = []
        for down, right in ((0, 1), (1, 0), (1, 1), (1, -1)):
            rows, cols = self.high.shape
            a = (slice(0, rows - down), slice(max(0, -right), cols - max(0, right)))
            b = (slice(down, rows), slice(max(0, right), cols + min(0, right)))
            with np.errstate(invalid="ignore"):
                rise = abs(self.high[b] - self.high[a])
                pick = rise <= CLIMB
            out.append((number[a][pick], number[b][pick], np.hypot(CELL * math.hypot(down, right), rise[pick])))
        return [np.concatenate(part) for part in zip(*out)]

    def crosses(self, a, b):
        """Does the straight line from an outdoor spot to the ground run through a building or masonry? The spot itself
        may lean against either."""
        far = math.dist(a[:2], b[:2])
        line = np.linspace(a[:2], b[:2], int(far / CELL * 4) + 2)
        line = line[np.linspace(0, far, len(line)) >= EDGE]
        col, row = ((line - WINDOW[:2]) / CELL).astype(int).T
        return bool(self.shut[row, col].any())

    def nearest(self, e, s, h=None, snap=SNAP):
        """(cell, metres to it) of the closest ground at this level in a straight line past walls, or None."""
        gap = np.hypot(self.points[:, 0] - e, self.points[:, 1] - s)
        rise = np.zeros(len(gap)) if h is None else abs(self.points[:, 2] - h)
        close = np.flatnonzero((gap <= snap) & (rise <= LEVEL) & self.reached)
        for i in close[np.argsort(gap[close])]:
            if not self.crosses((e, s), self.points[i]):
                return int(i), float(math.hypot(gap[i], rise[i]))
        return None


class House:
    """One lot: its rooms, openings and stairs joined to each other and to the street in front."""

    def __init__(self, net, ground, lot):
        row = rooms()[lot["id"]]
        self.net, self.ground, self.lot, self.rooms = net, ground, lot, row["rooms"]
        self.inside = {r["id"]: [self.spot(*np.mean(np.reshape(r["rect"], (2, 2)), 0).tolist(), r["floor"])]
                       for r in self.rooms}
        self.centres = {name: spots[0] for name, spots in self.inside.items()}
        self.loose, self.front = [], []
        for room in self.rooms:
            self.openings(room)
        for stair in row.get("stairs") or ():
            self.flight((*stair["foot"], stair["from"]), (*stair["top"], stair["to"]))
        for owner, *flight in (*FLIGHTS.values(), *TOWER_FLIGHTS.values()):
            if owner == lot["id"]:
                self.flight(*flight_ends(*flight))
        self.door = self.entrance(row.get("steps"))

    def spot(self, x, y, z):
        return Spot(self.net.add((*lot_to_plan(self.lot, x, y), self.lot["floor"] + z)), x, y, z)

    def bed(self, room, at):
        e, s, _ = plan(*at)
        x, y = geom.lot_local(self.lot, e, s)
        self.inside[room].append(self.spot(float(x), float(y), self.centres[room].z))
        return self.inside[room][-1]

    def leg(self, a, b):
        self.net.join(a.index, b.index, math.hypot(abs(a.x - b.x) + abs(a.y - b.y), a.z - b.z))

    def holding(self, x, y, z, slack=.05):
        """The rooms on this level that hold a point."""
        return [r for r in self.rooms if abs(r["floor"] - z) < .3 and r["rect"][0] - slack <= x <= r["rect"][2] + slack
                and r["rect"][1] - slack <= y <= r["rect"][3] + slack]

    def openings(self, room):
        """Every way out of a room leads into the rooms just behind it, to the street, or stays loose in a passage."""
        kinds = ("door", "open", "stair") if self.lot["family"] == "landmark" else ("door", "open")
        ways = [(o["side"], *o["at"]) for o in room["openings"] if o["kind"] in kinds and o["sill"] < .3]
        for side, x, y in ways + OPENINGS.get(room["id"], []):
            (dx, dy), z = OUT[side], room["floor"]
            here = self.spot(x, y, z)
            self.inside[room["id"]].append(here)
            behind = {r["id"] for t in np.linspace(.05, WALL, 6) for r in self.holding(x + dx * t, y + dy * t, z)}
            for name in behind - {room["id"]}:
                self.inside[name].append(here)
            outdoors = z < .3 and (abs(x + dx) > self.lot["w"] / 2 or abs(y + dy) > self.lot["d"] / 2)
            if behind - {room["id"]} or (outdoors and side != self.lot["door"]):
                continue  # a back door leads nowhere we know
            (self.front if outdoors else self.loose).append(here)

    def flight(self, foot, head):
        """A stair, along its slope. The ends stand in a room, in a passage or, under the ground floor, outdoors."""
        ends = [self.spot(*foot), self.spot(*head)]
        self.net.join(ends[0].index, ends[1].index, math.dist(foot, head))
        for end in ends:
            around = self.holding(end.x, end.y, end.z) or self.holding(end.x, end.y, end.z, .3)[:1]  # on the line of a wall
            for room in around:
                self.inside[room["id"]].append(end)
            if end.z < -.3:
                cell, lead = self.ground.nearest(*self.net.points[end.index])
                self.net.join(cell, end.index, lead)
            elif not around:
                self.loose.append(end)

    def entrance(self, steps):
        """Join the front to the foot of the steps, that to the end of the approach, and return the public door."""
        to = self.lot["approach"]["to"]
        dx, dy = OUT[self.lot["door"]]
        x, y = dx * (self.lot["w"] / 2 + 1), dy * (self.lot["d"] / 2 + 1)
        if steps:
            x0, y0, x1, y1 = steps["rect"]
            x, y = (x0 + x1 + dx * (x1 - x0)) / 2, (y0 + y1 + dy * (y1 - y0)) / 2
        foot = self.spot(x, y, to[2] - self.lot["floor"])
        doors = list(self.front)
        if not doors:  # a house has its door at the back of an open porch
            porch, = [r["id"] for r in self.rooms if r["purpose"] == "porch" and r["storey"] == 0]
            doors = self.inside[porch][1:]
            self.inside[porch].append(foot)
        for door in self.front:
            self.leg(door, foot)
        cell, lead = self.ground.nearest(*to)
        self.net.join(foot.index, cell, math.dist(self.net.points[foot.index], to) + lead)
        if court := self.ground.nearest(*self.net.points[foot.index], snap=1.):  # the steps end on open paving
            self.net.join(foot.index, *court)
        return min(doors, key=lambda d: math.dist(d[1:3], (x, y)))

    def finish(self):
        """Legs across every room, and through unrecorded passages where no room lies between two loose openings."""
        for spots in self.inside.values():
            for i, a in enumerate(spots):
                for b in spots[i + 1:]:
                    self.leg(a, b)
        for i, a in enumerate(self.loose):
            for b in self.loose[i + 1:]:
                if abs(a.z - b.z) < .3 and self.clear(a, b):
                    self.leg(a, b)

    def clear(self, a, b):
        return not any(self.holding(*(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t), a.z, slack=-.1)
                       for t in np.linspace(0, 1, 40))


@lru_cache(None)
def _built():
    """(ground, net, houses, bed -> spot, graph)"""
    city = load_city()
    ground = Ground(city)
    net = Net(ground.points)
    houses = {lot["id"]: House(net, ground, lot) for lot in city["lots"]}
    asleep = {name: houses[b["lot"]].bed(b["room"], b["atCm"]) for name, b in beds().items()}
    for house in houses.values():
        house.finish()
    i, j, far = ground.legs
    pairs = np.array(list(net.legs))
    i, j, far = np.r_[i, pairs[:, 0]], np.r_[j, pairs[:, 1]], np.r_[far, list(net.legs.values())]
    graph = coo_matrix((np.r_[far, far], (np.r_[i, j], np.r_[j, i])), (len(net.points),) * 2).tocsr()
    return ground, net, houses, asleep, graph


@lru_cache(400)
def _far(index):
    """Metres from one point of the graph to all others. A call takes some 30 ms and is kept for the next one."""
    return dijkstra(_built()[4], indices=index).astype(np.float32)


class Walk:
    def __init__(self):
        self.ground, self.net, self.houses, self.asleep, self.graph = _built()

    def _node(self, spot):
        return Node(spot.index, 0., self.net.points[spot.index])

    def node_bed(self, bed_id):
        return self._node(self.asleep[bed_id])

    def node_room(self, room_id):
        """The middle of a room."""
        return self._node(self.houses[room_id.split("_")[0]].centres[room_id])

    def node_lot(self, lot_id):
        """The public door, or the open bay nearest to the approach of a shed."""
        return self._node(self.houses[lot_id].door)

    def node_point(self, e, s, h=None):
        """An outdoor spot. A ValueError tells if it lies in a building or no walkable ground is near."""
        for lot in self.ground.lots:
            if geom.inside(geom.lot_rect(lot), e, s):
                raise ValueError(f"({e}, {s}) lies inside {lot['id']}: ask for its room")
        found = self.ground.nearest(e, s, h)
        if found is None:
            raise ValueError(f"no walkable ground within {SNAP} m of ({e}, {s}, {h})")
        cell, lead = found
        if lead > LOOSE and abs(survey_height(e, s) - self.net.points[cell][2]) > LEVEL:
            raise ValueError(f"({e}, {s}) has nothing under it at the level of the way beside it")
        return Node(cell, lead, (e, s, self.net.points[cell][2] if h is None else h))

    def from_node(self, a):
        """A function that gives the metres from here to any other node."""
        far = _far(a.index)
        return lambda b: 0. if a == b else a.lead + float(far[b.index]) + b.lead

    def metres(self, a, b):
        """Metres on foot, inf where no way leads. Quickest with the same `a` many times in a row."""
        return self.from_node(a)(b)


@lru_cache(None)
def city():
    return Walk()


@lru_cache(None)
def spot(room, at):
    """Where somebody spends time: the middle of a room, or an open place in world centimetres."""
    return city().node_room(room) if room else city().node_point(*plan(*at))
