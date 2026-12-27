"""Writes tests/playtest/hero/*.json, the scripts for PT-36 to PT-51 on L_ShuangjinCrossings.

  python -m tools.hero.scripts            write them
  python -m tools.hero.scripts --check    fail if a committed script differs from what this file makes

Starts that need care come from tools/hero/spots.json, which tools/hero/measure.py chose on the real collision. Places come from the survey (ArtSource/Shuangjin/Crossings/city.json), the routes of tools/shuangjin/engine/traversal.py
and the placement tables, so a moved street moves its test. Every script says which logs it writes and which rule of
tools/hero/rules.py judges each one.
"""
from __future__ import annotations

import argparse
import json
import math

from tools.hero import measure, survey
from tools.hero.ground import Ground
from tools.shuangjin.common.frame import ROOT, STAGE, load_city, lot_to_plan, ue
from tools.shuangjin.engine import traversal

FOLDER = ROOT / "tests/playtest/hero"
MAX_BYTES = 60000  # the loader stops at 64 KiB
GAITS = ("walk", "jog", "sprint")
SPEED = {"walk": 140.0, "jog": 380.0, "sprint": 590.0}
ALL_STEPS = [30, 60, 120]
LOW = {"width": 1280, "height": 720}
CLEAR, RAIN = 0, 2
NOON = 21600


# Steps


def op(name, **values):
    return {"op": name, **values}


def hold(seconds, forward=0, right=0, gait="jog", **more):
    return op("hero_hold", durationSec=round(seconds, 4), forward=forward, right=right, gait=gait, **more)


def place(at, yaw):
    """Puts her down and gives her a second to stand. If she does not, the game reports the spot and blocks the log."""
    x, y, z = (round(v, 1) for v in at)
    return [op("hero_place", x=x, y=y, z=z, yaw=round(yaw, 2)), hold(1.1)]


def ready():
    """Waits until every shader, texture and mesh is built. A first run on a new machine may take half an hour."""
    return op("wait_ready", durationSec=1800)


def logged(name, steps):
    return [op("hero_log_begin", output=f"{name}.json"), hold(0.2), *steps, op("hero_log_end")]


def walk_line(points, gait, seconds=None, **more):
    """Follow points in world cm. The time limit is three times the walk at the set speed, stairs included."""
    length = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
    return op("hero_route", gait=gait, durationSec=round(seconds or 8 + 3 * length / SPEED[gait or "walk"], 1),
              waypointsCm=[[round(v, 1) for v in p] for p in points], **more)


def heading(a, b):
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def along(a, b, metres, aside=0.0):
    """A point so many metres from a towards b, moved to the right of the way."""
    length = math.dist(a[:2], b[:2])
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    share = metres * 100 / length
    return (a[0] + ux * metres * 100 - uy * aside * 100, a[1] + uy * metres * 100 + ux * aside * 100,
            a[2] + (b[2] - a[2]) * share)


class Script:
    def __init__(self, name, *, fps=None, view=None, headless=False, preset="Low", weather=CLEAR):
        self.name, self.checks, self.evidence = name, [], []
        view = view or (LOW["width"], LOW["height"])
        self.data = {"schemaVersion": 1, "id": name, "kind": "Measure", "playMode": "hero", "resolution": list(view),
                     "fps": fps or ALL_STEPS, "headless": headless}
        self.steps = [op("start_session"),
                      op("ui_set_graphics_preset", target=preset, upscaler="TSR", renderScale=100.0, sharpness=0.35),
                      op("force_clock", year=1, season=0, day=3, tickInDay=NOON, speed=1, flag=False),
                      op("force_weather", speed=weather, flag=True), op("wait_frames", frames=60)]

    def log(self, name, setup, steps, *checks):
        self.steps += [*setup, *logged(name, steps)]
        self.evidence.append(f"{name}.json")
        self.checks += [dict(rule=rule, log=f"{name}.json", params=params) for rule, params in checks]

    def picture(self, name):
        self.evidence.append(name)
        return op("capture_screenshot", output=name)

    def finish(self):
        return {**self.data, "evidence": self.evidence, "checks": self.checks, "steps": [*self.steps, op("quit_app")]}


# Places


class City:
    def __init__(self, spots=None):
        self.city, self.ground = load_city(), Ground()
        self.spots = json.loads(measure.SPOTS.read_text(encoding="utf-8")) if spots is None else spots
        self.streets = {s["id"]: [ue(*p) for p in s["points"]] for s in self.city["streets"]}
        self.lots = {lot["id"]: lot for lot in self.city["lots"]}
        self.rooms = {room["id"]: (lot, room) for table in ("rooms_houses", "rooms_landmarks") for lot in json.loads(
            (STAGE / f"Placements/{table}.json").read_text(encoding="utf-8"))["lots"] for room in lot["rooms"]}
        self.flat = self.streets["ST-00d"][:2]  # freight road, level, 37.6 m long and 6 m wide
        self.ramp = self.streets["ST-21a"]      # 39 m at 9.3%
        climb = self.streets["ST-05b"]
        self.stairs = climb[5:]                 # four straight flights of 47 risers, 4 m wide
        self.routes = {name: [ue(*p) for p in path] for name, path in self.registered().items()}

    def registered(self):
        """Every crossings route: the walked ones and the streets that only the loaded walk covers. Those were checked
        along the carrier's line, which goes round the ends of stair walls, so she takes that line too. Flights inside
        houses start behind shut doors and belong to PT-41."""
        walked = traversal.routes(self.city)
        inside = ("warehouse-stair", "den-stair", "guildhall-stair", "customs-stair", "teahouse-stair-lower",
                  "teahouse-stair-upper")
        loaded = {name: traversal.carried(name, path) for name, (path, _) in traversal.loaded_routes(self.city).items() if name not in inside}
        return {**loaded, **walked}

    def flat_start(self, metres=1.0, aside=0.0):
        return place(along(*self.flat, metres, aside), heading(*self.flat))

    def local(self, lot_id, east, south, height=0.0):
        """A point given in lot metres above the ground floor."""
        lot = self.lots[lot_id]
        return ue(*lot_to_plan(lot, east, south), lot["floor"] + height)

    def through_door(self, room_id):
        """Street, porch steps, door and the middle of the room, all on the line of the door."""
        lot_id = room_id.partition("_")[0]
        lot, (_, room) = self.lots[lot_id], self.rooms[room_id]
        door = next(o for o in room["openings"] if o["kind"] == "door")
        x0, y0, x1, y1 = room["rect"]
        side = 1 if door["side"] == "S" else -1
        east, south = door["at"]
        depth = min(2.6, abs(south - (y0 + y1) / 2) + 0.6)
        front = self.local(lot_id, east, south + side * 4.6, lot["pad"]["h"] - lot["floor"])
        return [front, self.local(lot_id, east, south), self.local(lot_id, east, south - side * depth)]

    def flight(self, name, reverse=False):
        (points, _) = traversal.flight(self.lots, name, 0.6, 0.6)
        points = [ue(*p) for p in points]
        return points[::-1] if reverse else points

    def corner_starts(self, room_id, east, south):
        """Clear floor near this corner of the room, nearest first, 0.9 m from it or more and off the stairs."""
        lot, room = self.rooms[room_id]
        x0, y0, x1, y1 = room["rect"]
        stairs = [o["at"] for o in room["openings"] if o["kind"] == "stair"]
        found = []
        for i in range(21):
            for j in range(21):
                spot = (x0 + .4 + (x1 - x0 - .8) * i / 20, y0 + .4 + (y1 - y0 - .8) * j / 20)
                gap = math.dist(spot, (east, south))
                at = self.local(lot["lot"], *spot, room["floor"])
                if .9 <= gap < 3.0 and all(math.dist(spot, stair) > 1.7 for stair in stairs) and self.ground.is_clear(at):
                    found.append((gap, at))
        return [at for _, at in sorted(found)]

    def box(self, room_id):
        """The room for the threshold rule: a lot-local box in cm, its turn and its origin."""
        lot_id = room_id.partition("_")[0]
        lot, (_, room) = self.lots[lot_id], self.rooms[room_id]
        x0, y0, x1, y1 = (v * 100 for v in room["rect"])
        px, py, _ = ue(lot["e"], lot["s"])
        floor = lot["floor"] * 100
        return [x0, y0, floor - 5, x1, y1, floor + 100 * room.get("ceiling", 3.0), lot["yaw"], round(px, 1), round(py, 1)]


# Movement


def pt36(city):
    s = Script("PT-36")
    for gait in GAITS:
        s.log(f"PT-36-{gait}", city.flat_start(), [hold(5, 1, gait=gait), hold(0.8, gait=gait)],
              ("speed_rhythm", {"gait": gait}), ("drawn_facing", {"subject": gait, "gait": gait}))
    s.log("PT-36-standing", city.flat_start(), [hold(2.5)], ("drawn_facing", {"subject": "standing"}))
    return [s]


def pt37(city):
    s = Script("PT-37")
    for gait in ("jog", "sprint"):
        s.log(f"PT-37-{gait}", city.flat_start(), [hold(2.5, 1, gait=gait), hold(1.5, gait=gait)],
              ("start_time", {"gait": gait}), ("stop_time", {"gait": gait}), ("input_delay", {"subject": gait}))
        s.log(f"PT-37-{gait}-reverse", city.flat_start(3), [hold(2.5, 1, gait=gait), hold(2.0, -1, gait=gait),
                                                            hold(1.0, gait=gait)], ("reverse_time", {"gait": gait}))
    s.log("PT-37-walk", city.flat_start(), [hold(1.5, 1, gait="walk"), hold(1.0, gait="walk")],
          ("input_delay", {"subject": "walk"}))
    s.log("PT-37-jump", city.flat_start(), [op("hero_jump"), hold(1.5)],
          ("input_delay", {"subject": "jump", "event": "key_jump"}))
    return [s]


def pt38(city):
    """The baseline's own list for planted feet: flat ground, a ramp and stairs, 90 and 180 degree turns and every gait
    change. PT-38-flat has the flat and the changes, PT-38-slopes the ramp and the stairs both ways, PT-38-turns the
    turns, each at every gait."""
    flat, turns = Script("PT-38-flat"), Script("PT-38-turns")
    slopes = Script("PT-38-slopes")
    for gait in GAITS:
        flat.log(f"PT-38-flat-{gait}", city.flat_start(), [hold(4, 1, gait=gait), hold(1.2, gait=gait)],
                 ("foot_contact", {"subject": f"flat {gait}", "gaits": [gait]}))
        for name, forward, right in (("90", 0, 1), ("180", -1, 0)):
            # A turn to the right crosses a 6 m road, so it starts on the left and runs for as long as there is road.
            spent = {"walk": 1.8, "jog": 1.0, "sprint": 0.6}[gait] if name == "90" else 1.6
            turns.log(f"PT-38-turn{name}-{gait}", city.flat_start(4, -2.0 if name == "90" else 0.0),
                      [hold(1.6, 1, gait=gait), hold(spent, forward, right, gait=gait), hold(1.0, gait=gait)],
                      ("foot_contact", {"subject": f"{name} degree turn {gait}", "gaits": [gait], "turned": int(name)}))
        for name, path in (("ramp", [along(*city.ramp, m) for m in (6, 20)]), ("stairs", city.stairs)):
            for way, points in (("up", path), ("down", path[::-1])):
                slopes.log(f"PT-38-{name}-{way}-{gait}", place(points[0], heading(*points[:2])),
                           [walk_line(points, gait), hold(0.8, gait=gait)],
                           ("foot_contact", {"subject": f"{name} {way} {gait}", "gaits": [gait]}))
    # Up, down, and straight between walk and sprint: all six changes between the three gaits.
    changes = [hold(1.4, 1, gait=g) for g in ("walk", "jog", "sprint", "jog", "walk", "sprint", "walk", "jog")]
    flat.log("PT-38-changes", city.flat_start(), [*changes, hold(1.0)],
             ("foot_contact", {"subject": "gait changes", "gaits": list(GAITS), "changes": True}))
    return [flat, turns, slopes]


def pt39_routes(city):
    """Out at a jog, back at a sprint."""
    out, script = [], None
    for name, points in city.routes.items():
        if name in {room for room, *_, yaw in traversal._ROOMS.values() if yaw is not None}:
            # These end at a shut door, on the leaf itself. She stops and starts 0.9 m before it, still on the level porch:
            # at 0.8 m two of the five leaves still touch her.
            points = [*points[:-1], (*along(points[-1], points[-2], 0.9)[:2], points[-1][2])]
        steps = []
        for way, line, gait in (("out", points, "jog"), ("back", points[::-1], "sprint")):
            steps.append((f"PT-39-{name}-{way}", place(line[0], heading(*line[:2])),
                          [walk_line(line, gait), hold(0.4, gait=gait)],
                          ("snagging", {"subject": f"{name} {way} {gait}"})))
        size = len(json.dumps(steps)) + 600
        if script is None or len(json.dumps(script.finish())) + size > MAX_BYTES or len(script.checks) >= 24:
            script = Script(f"PT-39-routes-{len(out) + 1}", headless=True)
            out.append(script)
        for step in steps:
            script.log(*step)
    return out


ANGLES, ASIDES, TURNS = (0, 30, 60), (-60, 0, 60), (0, 180)


def crossing(edge, square, turn, angle, aside, metres):
    """A point on one of the crossings of an edge: before it when negative."""
    way, side = math.radians(square + turn + angle), math.radians(square)
    return (edge[0] - math.sin(side) * aside + math.cos(way) * metres,
            edge[1] + math.cos(side) * aside + math.sin(way) * metres, edge[2])


def every_crossing():
    return [(turn, angle, aside) for turn in TURNS for angle in ANGLES for aside in ASIDES]


def height_on(line, at):
    """The height of a sloping way beside this point."""
    best = None
    for a, b in zip(line, line[1:]):
        length = math.dist(a[:2], b[:2])
        share = min(1.0, max(0.0, ((at[0] - a[0]) * (b[0] - a[0]) + (at[1] - a[1]) * (b[1] - a[1])) / length ** 2))
        spot = [p + (q - p) * share for p, q in zip(a, b)]
        gap = math.dist(spot[:2], at[:2])
        if best is None or gap < best[0]:
            best = (gap, spot[2])
    return best[1]


def edges(city):
    """name -> (point on the edge, heading square across it, the way it belongs to). The survey's own coordinates."""
    south = next(c for c in city.city["crossings"] if c["id"] == "South")
    arch = [ue(*p) for p in south["deck"]]
    step_up, step_down = ([ue(*south["flights"][i][k]) for k in ("from", "to")] for i in (0, 2))
    piers = {p["id"]: [ue(*q) for q in p["line"]] for p in city.city["piers"]}
    stair, sill = piers["East quay pier"], [city.local("D4-02", east, 0.0) for east in (-5.6, -4.98)]
    inland = lambda line: [along(line[0], line[1], -4.0)[:2] + (line[0][2],), *line]
    out = {"sill": (sill[1], heading(*sill), [city.local("D4-02", east, 0.0) for east in (-6.4, -1.0)]),
           "bridge-step-up": (step_up[0], heading(*step_up), arch),
           "bridge-step-down": (step_down[0], heading(*step_down), arch),
           "quay-stair-edge": (stair[0], heading(*stair[:2]), inland(stair))}
    return out


def pier_edges(city):
    """Where the quay ends and a level pier begins. The planks lie level with the paving, so this is a seam and an open
    edge on either side of 4 m of planks, not a step. The drop is at the quay stair."""
    lines = [[ue(*q) for q in p["line"]] for p in city.city["piers"]
             if p["id"] in ("West pier", "Hoist pier", "Yard pier", "South pier")]
    return [((x, y, 200.0), heading(*line[::-1])) for line in lines for x, y, _ in line[:1]]


def lone_pieces(city, meshes, count):
    """Pieces of these kinds that stand on the ground with the most room around them, stacks counted as one."""
    found = []
    for row in city.ground.rows:
        if row["mesh"] in meshes and row.get("solid", True):
            at = tuple(row["at"])
            under = any(city.ground.nearest((at[0], at[1], at[2] - down), -10, 5, but=at)[0] <= 0 for down in (20, 45))
            if not under:
                around = min(city.ground.nearest((at[0] + 140 * math.cos(a), at[1] + 140 * math.sin(a), at[2]), but=at)[0]
                             for a in (0, 1.05, 2.09, 3.14, 4.19, 5.24))
                found.append((around, at, row.get("yaw", 0.0) % 360))
    return [(at, yaw) for _, at, yaw in sorted(found, reverse=True)[:count]]


OBSTACLES = {"crates": ("SM_Crate",), "tea-chest": ("SM_TeaChest_Full",), "stone-bench": ("SM_Bench_Stone",)}
PIECES = {"stool": ("SM_Stool_Work", "SM_Stool_Square"), "tea chest": ("SM_TeaChest_Full",),
          "low table": ("SM_Table_Low",), "crates": ("SM_Crate",), "stone bench": ("SM_Bench_Stone",)}
RUN_UP_CM = 90  # what a jog covers in the 0.25 s of its start and the 0.1 s after it, from when a snag counts, and a little
REACH_CM = 34   # her capsule
CORNER_ROOMS = {"4 m room": "D3-05_R2", "3 m room": "D3-33_R7"}  # 3.98 m and 2.93 m on their short sides


def corners(city, room_id):
    x0, y0, x1, y1 = city.rooms[room_id][1]["rect"]
    return enumerate(((x0, y0), (x1, y0), (x1, y1), (x0, y1)), 1)


def meets_edge(angle):
    """How far before a straight edge, along her way, the capsule first touches it."""
    return REACH_CM / math.cos(math.radians(angle))


def meets_piece(city, at, square, turn, angle, aside, pile):
    """The same for a piece and what stands on or under it. A pallet under a crate reaches further out than the crate and
    lies lower than the crate's own base. 0 when she passes beside it all."""
    for metres in range(-300, 1, 3):
        if city.ground.nearest(crossing(at, square, turn, angle, aside, metres), low=-60, only=pile)[0] < REACH_CM:
            return -metres
    return 0


def crossing_line(edge, square, way, turn, angle, aside, before, after, meets=0.0, **more):
    """One line over an edge or a piece for measure.py, as stations every 15 cm. It may begin and end nearer, but never
    nearer than `least`, and every station between has to be clear. She has to be under way before she `meets` what the
    line is for. A start beside a crate once let her push against it for as long as she liked."""
    stations = []
    for metres in range(-before, after + 1, 15):
        x, y, z = crossing(edge, square, turn, angle, aside, metres)
        stations.append((metres, (x, y, height_on(way, (x, y)) if way else z)))
    return {"stations": stations, "least": (max(75, meets + RUN_UP_CM), 60), **more}


def candidates(city):
    """For measure.py: the places each test could use, best first."""
    out = {}
    for name, (edge, square, way) in edges(city).items():
        # The hall's own leaves are opened before she runs over its sill.
        ignore = ["SM_Door_Slide_120", "SM_Door_Slide_120_L"] if name == "sill" else []
        for turn, angle, aside in every_crossing():
            # 2.4 m between the jambs of the hall is too narrow for 60 degrees and 60 cm off centre: the jamb would come
            # within 21 cm of a body that needs 34. On the quay stair such a line has 75 cm of floor before the edge and
            # needs 90. There the widest offset that fits is used, and the test names it.
            asides = [aside, *(math.copysign(less, aside) for less in (45, 40, 35, 30, 25, 20))] \
                if name in ("sill", "quay-stair-edge") and angle == 60 and aside else [aside]
            # A quay step leads down and has more steps beyond it, so nothing touches her before her middle is over it.
            meets = 0.0 if name == "quay-stair-edge" else meets_edge(angle)
            out[f"{name} {turn} {angle} {aside}"] = [
                crossing_line(edge, square, way, turn, angle, real, 285, 165, meets, within=35,
                              keep={"ignore": ignore, "aside": int(real)}) for real in asides]
    for turn, angle, aside in every_crossing():
        out[f"quay-edge {turn} {angle} {aside}"] = [
            crossing_line(edge, square, None, turn, angle, aside, 285, 165, within=35, keep={"ignore": []})  # level planks
            for edge, square in pier_edges(city)]
    pads = kerbs(city)
    for turn, angle, aside in every_crossing():
        out[f"kerb {turn} {angle} {aside}"] = [
            crossing_line(edge, square, None, turn, angle, aside, 285, 105, meets_edge(angle), within=35, keep={"ignore": []})
            for edge, square in pads]
    for name, meshes in OBSTACLES.items():
        # No crate or chest has all 18 lines clear, so each line may use another piece of the same kind. At 60 degrees
        # some lines cut a corner of the piece, and their end has to lie further out than the piece itself.
        pieces = [(at, yaw, stacked(city, at)) for at, yaw in lone_pieces(city, meshes, 16)]
        for turn, angle, aside in every_crossing():
            out[f"{name} {turn} {angle} {aside}"] = [
                crossing_line(at, yaw + quarter, None, turn, angle, aside, 300, 165,
                              meets_piece(city, at, yaw + quarter, turn, angle, aside, pile), within=20, over=True,
                              keep={"ignore": pile, "piece": [round(v, 1) for v in at]})
                for at, yaw, pile in pieces for quarter in (0, 90)]
    return {**out, **other_candidates(city)}


def other_candidates(city):
    """Pieces to push against, the walks beside walls and the corners of the two rooms."""
    out = {}
    for name, meshes in PIECES.items():
        out[f"push {name}"] = [
            {**crossing_line(at, yaw + quarter, None, 0, 0, 0, 120, 0, within=20, over=True), "least": (120, 0),
             "keep": {"ignore": stacked(city, at), "at": at, "way": (yaw + quarter) % 360}}
            for at, yaw in lone_pieces(city, meshes, 24) for quarter in (0, 90, 180, 270)]
    out["beside wall end"] = [past_a_wall_end(city, "D5-19", -1, 1, 1.9), past_a_wall_end(city, "D5-17", -1, 1, 2.3)]
    out["beside post"] = past_a_post(city)
    for room_id in CORNER_ROOMS.values():
        for index, corner in corners(city, room_id):
            out[f"corner {room_id} {index}"] = [
                {"stations": [(0, at)], "least": (0, 0), "within": 20, "keep": {"ignore": []}}
                for at in city.corner_starts(room_id, *corner)[:120]]
    return out


def past(at, way, before, after):
    """A straight line of fixed length for the walks beside walls. She has to run all of it, so it is never cut shorter."""
    return {"stations": [(m, crossing(at, way, 0, 0, 0, m)) for m in range(-before, after + 1, 15)],
            "least": (before, after), "within": 20, "keep": {"ignore": []}}


def past_a_wall_end(city, lot_id, out, side, off):
    """Along the front or back of a house, `off` metres from it, 1.95 m before its corner to 3 m past it. With the view
    away from the house the lens stands against the wall, and in the open once she is past the corner."""
    lot = city.lots[lot_id]
    ground = lot["approach"]["to"][2] if (out < 0) == (lot["door"] == "N") else lot["pad"]["h"]
    corner_at, on = (ue(*lot_to_plan(lot, side * (lot["w"] / 2 + more), out * (lot["d"] / 2 + off)), ground) for more in (0, 1))
    return past(corner_at, heading(corner_at, on), 195, 300)


def past_a_post(city):
    """The landing lamps, posts 40 cm wide. She runs 3.5 m in front of one, so that the lens goes straight through it."""
    out = []
    for row in city.ground.rows:
        if row["mesh"] == "SM_LandingLamp":
            for turned in range(0, 360, 30):
                view = math.radians(row["yaw"] + turned)
                ahead, right = (math.cos(view), math.sin(view)), (-math.sin(view), math.cos(view))
                x, y, z = row["at"]
                middle = (x + 350 * ahead[0] - 75 * right[0], y + 350 * ahead[1] - 75 * right[1], z)
                out.append(past(middle, row["yaw"] + turned + 90, 195, 225))
    return out


def stacked(city, at):
    """The names of a piece and of what stands on or under it."""
    return sorted({row["mesh"] for row in city.ground.rows if math.dist(row["at"][:2], at[:2]) < 60
                   and abs(row["at"][2] - at[2]) < 150 and row["group"] in ("Furniture", "Trade", "Street")})


def kerbs(city):
    """Front edges of house pads, about 10 cm above the street, beside the porch steps, with 2.4 m of pad or more."""
    found = []
    for lot in city.lots.values():
        if lot["landmark"] or lot["door"] not in "NS" or not 0.05 <= lot["pad"]["h"] - lot["approach"]["to"][2] <= 0.15:
            continue
        out = -1 if lot["door"] == "N" else 1
        margin = lot["pad"]["margin"][0 if out < 0 else 1]
        if margin < 2.4:
            continue
        for east in (1.6 - lot["w"] / 2, lot["w"] / 2 - 1.6):
            edge, street = (ue(*lot_to_plan(lot, east, out * (lot["d"] / 2 + margin + more)), lot["pad"]["h"])
                            for more in (0.0, 1.0))
            square = heading(street, edge)
            around = [crossing(edge, square, *way, metres) for way in every_crossing() for metres in (-150, 90)]
            found.append((min(city.ground.nearest(p)[0] for p in around), edge, square))
    return [(edge, square) for _, edge, square in sorted(found, reverse=True)[:12]]


def pt39_obstacles(city):
    """At 0, 30 and 60 degrees, and 0.6 m either side of centre, in both directions. Every start and end is measured."""
    script = Script("PT-39-obstacles", headless=True)
    other = Script("PT-39-obstacles-back", headless=True)
    for name in (*edges(city), "quay-edge", "kerb", *OBSTACLES):
        if name == "sill":  # the two leaves of the hall slide apart, 2.4 m clear
            x, y, z = city.local("D4-02", -4.98, 0.0)
            for target in (script, other):
                for aside in (-60, 60):
                    target.steps += [*place((x - 180, y + aside, z), 0), op("hero_door"), hold(1.2)]
        for turn, angle, aside in every_crossing():
            spot = city.spots[f"{name} {turn} {angle} {aside}"]
            line = spot["points"]
            label = f"{name} {angle} deg {spot.get('aside', aside):+d} cm" + (" back" if turn else "")
            (other if turn else script).log(
                "PT-39-" + label.replace(" deg", "").replace(" cm", "").replace(" ", "_"),
                place(line[0], heading(*line)), [walk_line(line, "jog", 5.0)], ("snagging", {"subject": label}))
    return split(script) + split(other)


def split(script):
    """Cut a script that is over the loader's limit into parts, between logs."""
    if len(json.dumps(script.finish())) <= MAX_BYTES:
        return [script]
    begin = script.steps[:5]
    logs, block = [], []
    for step in script.steps[5:]:
        block.append(step)
        if step["op"] == "hero_log_end":
            logs.append(block)
            block = []
    parts, checks = [], {c["log"]: c for c in script.checks}
    for start in range(0, len(logs), 40):
        part = Script(f"{script.name}-{len(parts) + 1}", headless=script.data["headless"])
        part.steps = [*begin, *(step for one in logs[start:start + 40] for step in one)]
        part.evidence = [s["output"] for s in part.steps if s["op"] == "hero_log_begin"]
        part.checks = [checks[name] for name in part.evidence]
        parts.append(part)
    return parts


def pt40(city):
    """The key is held towards the piece for 2 s and more. She may stop at it or slide past, but never get onto it."""
    s = Script("PT-40", headless=True)
    for name in PIECES:
        spot = city.spots[f"push {name}"]
        for gait in ("jog", "sprint"):
            s.log(f"PT-40-{name.replace(' ', '-')}-{gait}", place(spot["points"][0], spot["way"]),
                  [hold(2.2, 1, gait=gait), hold(0.5, gait=gait)],
                  ("furniture", {"subject": f"{name} {gait}", "at": [round(v, 1) for v in spot["at"]]}))
    return [s]


ROOM = "D3-21_R2"  # the seal cutter's shop: a 1.6 m door, porch steps and clear floor behind it, on a registered route
DOORS = (ROOM, "D5-05_R2")  # and the highest porch of the surveyed rooms


def pt41(city):
    doors, stairs = Script("PT-41-doors"), Script("PT-41-stairs")
    for gait in GAITS:
        for room in DOORS:
            line = city.through_door(room)
            name = f"{room.partition('_')[0]}-{gait}"
            doors.steps += [op("return_to_title"), *Script("x").steps]  # every door is shut again
            doors.log(f"PT-41-door-{name}", place(line[0], heading(*line[:2])),
                      # Inside, the view turns round while she stands. So the walk out begins like any other start.
                      [walk_line(line, gait, doorWithinCm=330), hold(0.4, gait=gait), hold(1.0, gait=gait, lookYawDegPerSec=180),
                       hold(0.2, gait=gait), walk_line(line[::-1], gait), hold(0.4, gait=gait)],
                      ("walkway", {"subject": f"door and porch {name}", "stairs": True}),
                      ("snagging", {"subject": f"through the door {name}"}))
        for flight, up in (("public", city.stairs), ("indoor", city.flight("warehouse"))):
            for way, points in (("up", up), ("down", up[::-1])):
                stairs.log(f"PT-41-{flight}-{way}-{gait}", place(points[0], heading(*points[:2])),
                           [walk_line(points, gait), hold(0.4, gait=gait)],
                           ("walkway", {"subject": f"{flight} {way} {gait}", "stairs": True}),
                           ("snagging", {"subject": f"{flight} {way} {gait}"}))
    return [doors, stairs]


def pt42(city):
    s = Script("PT-42")
    line = city.through_door(ROOM)
    toggled, tail = op("hero_walk_toggle"), hold(1.3, 1, gait="")
    s.log("PT-42-door", place(line[0], heading(*line[:2])),
          [toggled, hold(0.1, gait=""), walk_line(line[:2], "", doorWithinCm=330), tail],
          ("walk_toggle", {"subject": "a door"}))
    s.log("PT-42-stairs", place(city.stairs[0], heading(*city.stairs[:2])),
          [toggled, hold(0.1, gait=""), walk_line(city.stairs, ""), tail], ("walk_toggle", {"subject": "a flight", "flight": True}))
    s.log("PT-42-jump", city.flat_start(), [toggled, hold(1.0, 1, gait=""), op("hero_jump"), hold(1.2, 1, gait=""), tail],
          ("walk_toggle", {"subject": "a jump"}))
    return [s]


def pier_end(city):
    a, b = next([ue(*q) for q in p["line"]] for p in city.city["piers"] if p["id"] == "West pier")
    return a, b


def pt43(city):
    s = Script("PT-43")
    s.log("PT-43-jump", city.flat_start(), [op("hero_jump"), hold(1.5)], ("jump", {}))
    s.log("PT-43-running", city.flat_start(), [hold(1.5, 1, gait="sprint"), op("hero_jump"), hold(1.5, 1, gait="sprint"),
                                              hold(0.6, gait="sprint")], ("jump", {}))
    for lead in (20, 50, 80, 110, 140, 200, 250):  # ms before landing. The last two must be refused
        s.log(f"PT-43-early-{lead:03d}", city.flat_start(), [op("hero_jump"), hold(0.67 - lead / 1000), op("hero_jump"),
                                                            hold(1.4)], ("jump_window", {"kind": "early"}))
    quay, end = pier_end(city)
    for late in (0, 30, 60, 85, 150, 200):  # ms after leaving the end of the pier. The last two must be refused
        s.log(f"PT-43-late-{late:03d}", place(along(end, quay, 2.5), heading(quay, end)),
              [hold(0.1, 1), op("hero_await", state="airborne", durationSec=4.0),
               *([hold(late / 1000, 1)] if late else []), op("hero_jump"), hold(3.5)],
              ("jump_window", {"kind": "late"}))
    return [s]


WATER_CM = json.loads((ROOT / "Content/Data/Crossings/ShuangjinBounds.json").read_text(encoding="utf-8"))["waterSurfaceZCm"]


def pt44(city):
    """Over the end of a pier with the key held. Then she stands, and a second push on the same key has to lead inland."""
    s = Script("PT-44")
    quay, end = pier_end(city)
    width = 100 * next(p["width"] for p in city.city["piers"] if p["id"] == "West pier")
    for gait in ("jog", "sprint"):
        s.log(f"PT-44-water-{gait}", place(along(end, quay, 4.0), heading(quay, end)),
              [hold(0.2, 1, gait=gait), op("hero_await", state="airborne", durationSec=4.0), hold(0.2, 1, gait=gait),
               hold(2.5, gait=gait), op("hero_mark", target="away"), hold(1.2, 1, gait=gait), hold(0.5, gait=gait)],
              ("water_return", {"water": WATER_CM, "end": [round(v, 1) for v in end], "quay": [round(v, 1) for v in quay],
                                "width": width}))
    x, y, z = along(*city.flat, 10)
    s.log("PT-44-fall", [op("hero_place", x=round(x, 1), y=round(y, 1), z=z + 600, yaw=0, state="airborne")], [hold(3.0), hold(1.0, 1)],
          ("fall_lands", {"ground": round(z, 1)}))
    return [s]


# Camera


def pt45(city):
    out = []
    for name, view in (("16x9", (2560, 1440)), ("21x9", (3440, 1440))):
        s = Script(f"PT-45-{name}", view=view)
        s.log(f"PT-45-{name}", city.flat_start(8), [hold(3.0)], ("resting_frame", {}))
        out.append(s)
    return out


def pt46(city):
    lens, hands = Script("PT-46-lens"), Script("PT-46-hands-off")
    gaits = [hold(1.5, 1, gait=g) for g in ("walk", "jog", "sprint")]
    lens.log("PT-46-gaits", city.flat_start(), [*gaits, hold(1.5), *gaits, hold(1.5)], ("steady_lens", {}), ("limit", {}))
    far = [op("hero_camera_option", target="distance_scale", minValue=1.25)]
    lens.log("PT-46-far", [*far, *city.flat_start()], [hold(4.5, 1, gait="sprint"), hold(1.5)], ("limit", {}))
    lens.steps.append(op("hero_camera_option", target="distance_scale", minValue=1.0))
    route = city.routes["arch-to-hall"]
    route = route[:next(i for i, p in enumerate(route) if math.dist(p, ue(274, 259, 10)) < 1) + 1]
    for way, points in (("out", route), ("back", route[::-1])):  # over the arch both ways, up and down its steps
        hands.log(f"PT-46-{way}", place(points[0], heading(*points[:2])), [walk_line(points, "jog", flag=True), hold(0.5)],
                  ("limit", {}))
    # Out is up the steps of the arch and back is down them, so the two walks are judged as one route.
    hands.data["together"] = [{"rule": "hands_off_pair", "logs": ["PT-46-out.json", "PT-46-back.json"]}]
    return [lens, hands]


def pt47(city):
    s = Script("PT-47")
    option = lambda on: op("hero_camera_option", target="recenter", flag=on)
    s.log("PT-47-mouse", [option(True), *city.flat_start(8, -2.0)],
          [hold(2.2, 1, 1, gait="walk"), op("hero_look", x=40, y=0), hold(0.3, 1, 1, gait="walk"),
           hold(2.0, 1, gait="walk"), hold(0.5, gait="walk")], ("mouse_wins", {}))
    s.steps.append(option(False))
    s.log("PT-47-path", city.flat_start(2, -1.0),
          [hold(1.5, 1), hold(1, 1, lookYawDegPerSec=15), hold(1, 1, lookYawDegPerSec=-15, lookPitchDegPerSec=-6),
           hold(1.2, 1, gait="sprint"), hold(1), hold(1.5, -1), hold(1, lookYawDegPerSec=60), hold(0.5)])
    s.data["across"] = [{"rule": "same_path", "log": "PT-47-path.json"}]
    return [s, pt47_beside_walls(city)]


def pt47_beside_walls(city):
    """The same comparison where walls and a post move the lens: fixed keys, no route to steer by, in whole thirtieths of a
    second. Past the corner of a house and back, past a post and back, and through a door and back."""
    s, asked = Script("PT-47-walls"), []
    for name, seconds, params in (("wall-end", 1.3, {"pulls": 2}), ("post", 1.1, {"passes": 2})):
        a, b = city.spots[f"beside {name.replace('-', ' ')}"]["points"]
        s.log(f"PT-47-{name}", place(a, heading(a, b) - 90),  # she goes to the right of the view, and back to the left
              [hold(seconds, 0, 1), hold(1.4), hold(seconds, 0, -1), hold(1.4)])
        asked.append((name, params))
    _, sill, middle = city.through_door(ROOM)
    porch, way = along(sill, middle, -2.0), heading(sill, middle)
    # From the porch, clear of the shut leaf, she walks 4.2 m to 2.2 m inside. Looking straight in, the lens has the
    # doorway behind it. 45 degrees to the left of that a wall stops it half way, so the view is pulled in and let go twice.
    aside = [hold(0.5, gait="walk", lookYawDegPerSec=-90), hold(0.4, gait="walk"),
             hold(0.5, gait="walk", lookYawDegPerSec=90), hold(1.6, gait="walk")]
    s.log("PT-47-door", [*place(porch, way), op("hero_door"), hold(1.6), *place(porch, way)],
          [hold(3.0, 1, gait="walk"), hold(0.6, gait="walk"), *aside, *aside, hold(3.0, -1, gait="walk"),
           hold(1.0, gait="walk")])
    asked.append(("door", {"pulls": 2}))
    s.data["across"] = [{"rule": "same_path", "log": f"PT-47-{name}.json", "params": params} for name, params in asked]
    return s


def pt48(city):
    s = Script("PT-48", weather=RAIN)
    room = ROOM
    street, sill, middle = city.through_door(room)
    just_in, just_out = along(sill, middle, 0.9), along(sill, street, 0.9)
    ways = {"in": [street, sill, just_in], "deep": [just_in, middle], "out": [middle, sill, just_out],
            "away": [just_out, street]}
    s.log("PT-48-threshold", [*place(street, heading(sill, middle)), ready()],
          [walk_line(ways["in"], "jog", doorWithinCm=330), hold(1.0), op("hero_mark", target="sill"),
           s.picture("PT-48-hero-in-lens-out.png"), hold(0.5), walk_line(ways["deep"], "walk"), hold(1.0, gait="walk"),
           walk_line(ways["out"], "jog"), hold(1.0), op("hero_mark", target="sill"),
           s.picture("PT-48-hero-out-lens-in.png"), hold(0.5), walk_line(ways["away"], "walk"), hold(0.5)],
          ("threshold", {"box": city.box(room)}))
    return [s]


def pt49(city):
    s = Script("PT-49", fps=[60])  # the baseline names 60 fps
    for label, room_id in CORNER_ROOMS.items():
        lot_id = room_id.partition("_")[0]
        for index, (east, south) in corners(city, room_id):
            start = city.spots[f"corner {room_id} {index}"]["points"][0]
            corner_at = city.local(lot_id, east, south)
            name = f"PT-49-{room_id}-{index}"
            s.log(name, place(start, heading(corner_at, start)),
                  [hold(1.6, -1, gait="walk"), hold(0.6, gait="walk"), op("hero_mark", target="turn_begin"),
                   hold(4.1, gait="walk", lookYawDegPerSec=90), op("hero_mark", target="turn_end"), hold(0.3, gait="walk")],
                  ("corner", {"subject": f"{label} corner {index}", "at": [round(v, 1) for v in corner_at[:2]]}))
    return [s]


def pt50(city):
    s = Script("PT-50")
    burst = lambda seconds, gait, turn: [step for i in range(10) for step in (
        hold(seconds, -1 if turn and i % 2 else 1, gait=gait), hold(seconds, gait=gait))]
    s.log("PT-50-open-jog", city.flat_start(), [*burst(0.7, "jog", False), hold(1.5)],
          ("pumping", {"subject": "open jog"}))
    s.log("PT-50-open-sprint", city.flat_start(12), [*burst(0.8, "sprint", True), hold(1.5)],
          ("pumping", {"subject": "open sprint"}))
    _, sill, middle = city.through_door(ROOM)
    s.log("PT-50-room", place(middle, heading(middle, sill)), [*burst(0.4, "walk", True), hold(1.5, gait="walk")],
          ("pumping", {"subject": "small room"}))
    return [s]


def wall_spot(city):
    """Clear floor 2.18 m in front of a wall without openings, so the 18 cm probe stops 2 m behind her."""
    best = None
    for room_id, (lot, room) in city.rooms.items():
        x0, y0, x1, y1 = room["rect"]
        if city.lots[lot["lot"]]["landmark"] or room["storey"] or room["purpose"] in ("porch", "gallery") or y1 - y0 < 3.8:
            continue
        for wall, back, way in (("N", y0, 1), ("S", y1, -1)):
            shut = [o for o in room["openings"] if o["side"] == wall]
            for i in range(11):
                east = x0 + 1.2 + (x1 - x0 - 2.4) * i / 10
                if any(abs(o["at"][0] - east) < o["width"] / 2 + 1.0 for o in shut):
                    continue
                if any(math.dist(o["at"], (east, back)) < 3.0 for o in room["openings"] if o["kind"] == "stair"):
                    continue
                spots = [city.local(lot["lot"], east + aside, back + way * south, room["floor"])
                         for aside, south in ((0, 2.18), (0, 0.3), (0, 3.6), (-.35 * way, 2.18), (-.35 * way, 0.3))]
                body, wall_at, ahead, side, side_wall = spots
                if city.ground.nearest(body)[0] < 60 or not city.ground.line_is_clear(body, wall_at, 25, 90, 200) \
                        or not city.ground.line_is_clear(side, side_wall, 25, 90, 200) \
                        or not city.ground.line_is_clear(body, ahead, 38, 8, 175):
                    continue
                open_door = any(o["kind"] == "door" and o["side"] != wall for o in room["openings"])
                rank = (open_door, y1 - y0 > 4.0, round(city.ground.nearest(body)[0]), room_id)
                if best is None or rank > best[0]:
                    best = (rank, body, ahead)
    return best


def pt51(city):
    """Pictures for the action row, HUD on. At 2 m a wall behind her holds the lens there, as it does in play. 6 m is a
    test-only distance: play stops at 4 m x 1.25, so that is taken as well."""
    out = []
    _, near, ahead = wall_spot(city)
    for preset, view in (("Epic", (2560, 1440)), ("Low", (1920, 1080))):
        tag = f"PT-51-{preset.lower()}"
        s = Script(tag, fps=[30], view=view, preset=preset)

        def shot(name):
            return [op("hero_mark", target="shot"), s.picture(f"{tag}-{name}.png")]

        def rehearsed(setup, steps):
            """Everything on the way is seen once and built before the pictures are taken from the same spots."""
            return [*setup, *(step for step in steps if step["op"].startswith("hero_h")), hold(0.5), ready(), *setup, hold(3.0),
                    ready()]
        close = [hold(1.0), *shot("2m-rest"), hold(1.0, lookPitchDegPerSec=-25), *shot("2m-feet"), hold(0.5)]
        s.log(f"{tag}-2m", rehearsed(place(near, heading(near, ahead)), close), close, ("framing", {"metres": 2}))
        street = [hold(1.0), *shot("3.5m-rest"), hold(1.2, 1), *shot("3.5m-jog"), hold(0.3, 0, 1), *shot("3.5m-turn"),
                  hold(1.0), *shot("3.5m-recover"), hold(0.5)]
        s.log(f"{tag}-3.5m", rehearsed(city.flat_start(3), street), street, ("framing", {"metres": 3.5}))
        widest = [hold(3.0, 1, gait="sprint"), *shot("5m-sprint-widest-in-play"), hold(1.0)]
        s.log(f"{tag}-5m", [op("hero_camera_option", target="distance_scale", minValue=1.25),
                            *rehearsed(city.flat_start(1), widest)], widest, ("framing", {"metres": 5}))
        s.steps.append(op("hero_camera_option", target="distance_scale", minValue=1.0))
        far = [hold(1.0), *shot("6m-test-distance-rest"), hold(2.5, 1, gait="sprint"), *shot("6m-test-distance-sprint"),
               hold(1.0)]
        s.log(f"{tag}-6m", [op("hero_camera_option", target="test_distance", minValue=600),
                            *rehearsed(city.flat_start(1), far)], far, ("framing", {"metres": 6, "test_only": True}))
        s.steps.append(op("hero_camera_option", target="test_distance", minValue=0))
        out.append(s)
    return out


MAKERS = (pt36, pt37, pt38, pt39_routes, pt39_obstacles, pt40, pt41, pt42, pt43, pt44, pt45, pt46, pt47, pt48, pt49, pt50,
          pt51)


def make():
    city = City()
    return {script.name: script.finish() for maker in MAKERS for script in maker(city)}


def text(data):
    return json.dumps(data, separators=(",", ":")) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    made = {FOLDER / f"{name}.json": text(data) for name, data in make().items()}
    large = [path.name for path, body in made.items() if len(body) > 65000]
    if large:
        raise SystemExit(f"over the loader's 64 KiB limit: {large}")
    present = set(FOLDER.glob("PT-*.json"))
    stale = [p.name for p, body in made.items() if p not in present or p.read_text(encoding="utf-8") != body]
    extra = present - set(made)
    made_flights = survey.text(survey.flights(load_city()))
    if args.check:
        if not survey.FLIGHTS.is_file() or survey.FLIGHTS.read_text(encoding="utf-8") != made_flights:
            raise SystemExit("run python -m tools.hero.scripts. flights.json differs from the survey")
        if stale or extra:
            raise SystemExit(f"run python -m tools.hero.scripts. Differs: {stale}, not made any more: "
                             f"{[p.name for p in extra]}")
        print(f"{len(made)} scripts match")
        return 0
    FOLDER.mkdir(parents=True, exist_ok=True)
    survey.FLIGHTS.write_text(made_flights, encoding="utf-8", newline="\n")
    for path, body in made.items():
        path.write_text(body, encoding="utf-8", newline="\n")
    for path in extra:
        path.unlink()
    print(f"wrote {len(made)} scripts, {sum(len(json.loads(b)['checks']) for b in made.values())} checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
