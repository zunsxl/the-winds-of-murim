"""Bind the east terrace residents to their own furniture. No editor or local survey cache.

python -B -m tools.shuangjin.population.lane_furniture --write
python -B -m tools.shuangjin.population.lane_furniture --check
"""
import argparse
import json
import math

import numpy as np
from scipy.spatial.transform import Rotation

from tools.dcc.resident_moves import things_shared
from tools.shuangjin.common.frame import ROOT, STAGE, load_city, ue
from tools.shuangjin.dressing import kit, shells
import tools.shuangjin.dressing.props  # noqa: F401 - register the builders with kit
from tools.shuangjin.navigation.dressing import bounds
from tools.shuangjin.navigation.passages import RADIUS_CM
from tools.shuangjin.population import check, walk

OUTPUT = ROOT / "Source/MurimGame/Private/Residents/MurimLaneFurniture.inl"
# Side of the tea table in lot degrees. The two housemates eat on opposite sides.
SIDE = {17: -90, 19: 0, 170: 90, 173: 90, 174: 180}
# Move along the plank to clear the headboard. Fold flax over the bolster up to
# the measured back of each head. The grower dozes upright at the open edge.
# (shift towards foot in cm, pillow above floor in cm)
SLEEP = {17: (0, 0), 19: (7.5, 66.75), 170: (0, 65.75), 173: (1.5, 66.75), 174: (0, 68.75)}
PAD_TOP = 62.0
# Turn from directly facing the table, cm out from drum centre, approach from
# drum centre in lot XY. Come in beside the stool: the table has a solid hull
# down to the floor. A straight approach would put the knees inside that hull.
DINING = {
    17: (-53, 10, (84, -14)),
    19: (59, 10, (20, -91)),
    170: (61, 10, (99, -9)),
    173: (78, 8, (102, 1)),
    174: (-55, 10, (-26, -85)),
}
# Bowl and grip offsets across the tea table in cm, positive to the diner's
# right. The mending on 17's side leaves only the right corner free.
SETTING = {17: (26.5, 35.56), 19: (12, 22), 170: (18, 28), 173: (23, 32), 174: (-25, -15)}


def rotate(xy, yaw):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return np.asarray(xy) @ [[c, s], [-s, c]]


def quilt_vertices():
    """The mesh builder stores a separate collision box below the raised quilt."""
    plank = kit.make("Bed_Plank")
    if len(plank.hulls) != 1 or not np.allclose(plank.hulls[0].max(axis=0), [1, .475, .50]):
        raise ValueError("Recheck LieAt against the plank bed hull")
    vertices = np.vstack(plank.v) * [100, -100, 100]
    quilt = {i for face, material in zip(plank.faces, plank.fmat) if plank.slots[material] == kit.INDIGO for i in face}
    return vertices[list(quilt)].T


def quilt_top(vertices, facts, scale):
    """Highest quilt vertex supporting the torso, or hips for the seated sleeper.

    moves.py seat() places the hips 3.5 cm forward of the stool centre. bed_hip()
    moves them back 30 cm for lying. LieAt takes a single flat height, so this
    keeps the torso clear of the crest but cannot follow folds down to the feet.
    """
    x, y, z = vertices
    ahead, right = facts["bedCm"]
    hip = -ahead - facts["seatBackCm"] + 3.5
    if facts.get("doze"):
        contact = (abs(x - right * scale) <= 16) & (abs(y - hip * scale) <= 7)
    else:
        contact = (x >= -55) & (x <= 10) & (abs(y - (hip - 30) * scale) <= 18)
    return z[contact].max()


def stool(rows, room, yaw):
    table, = [r for r in rows if r["room"] == room and r["mesh"] == "SM_Table_Tea"]
    stools = [r for r in rows if r["room"] == room and r["mesh"] == "SM_Stool_Drum"]
    drum = max(stools, key=lambda r: rotate(np.subtract(r["at"][:2], table["at"][:2]), -yaw)[0])
    return drum, table


def dining_place(person, lot, drum, table, table_mesh, facts, scale):
    """Keep the hips on the drum and the seated elbows and feet outside the table.

    These are clearance probes, not a skinned-mesh test. seat() and _sitting()
    in resident_moves/moves.py place the hips 3.5 cm forward of the centre and
    the feet 11.5 cm each side. The grower, buyer and drier sit feet forward.
    """
    who = person["id"]
    turn, out, by = DINING[who]
    side = lot["yaw"] + SIDE[who]
    yaw = side + 180 + turn
    middle = np.asarray(drum["at"][:2])
    at = (middle + rotate([out, 0], side)).round(2)
    approach = (middle + rotate(by, lot["yaw"])).round(2)
    center, half, table_yaw = bounds(table, table_mesh)
    to_table = center[:2] - at
    if rotate(to_table, -yaw)[0] < math.cos(math.radians(80)) * np.linalg.norm(to_table):
        raise ValueError(f"{who}: facing away from the tea table")
    ankle = facts["seatBackCm"] + {17: 10, 12: 7, 18: 5}.get(person["model"], 0)
    for sign in (-1, 1):
        hip = at + scale * rotate([3.5, sign * 8], yaw)
        if math.dist(hip, middle) > 17:  # drum rim at 17.2 cm
            raise ValueError(f"{who}: off the drum")
        for ahead, across, radius in ((12, 24, 9), (40, 12, 8), (ankle + 16, 11.5, 6)):
            probe = scale * rotate([ahead, sign * across], yaw)
            gap = abs(rotate(probe - to_table, -table_yaw)) - half[:2]
            if np.linalg.norm(np.maximum(gap, 0)) < radius * scale:
                raise ValueError(f"{who}: elbow, knee or foot meets table")
    seat = dict(drum, at=(*at, drum["at"][2]), approach=approach)
    feet, approach = pose(person, seat, yaw, facts, scale)
    if np.dot(feet - middle, approach - feet) < 0:
        raise ValueError(f"{who}: approach crosses the occupied stool")
    return seat["at"], yaw, feet, approach


def table_boards(height):
    """The broad faces of the tea table planks sit at slightly different heights."""
    table = kit.make("Table_Tea")
    vertices = np.vstack(table.v) * [100, -100, 100]
    for face in table.faces:
        points = vertices[list(face)]
        z = points[:, 2]
        if abs(z[0] - height) < .5 and np.ptp(z) < .001:
            yield points[:, :2], z[0]


def board_height(boards, vertices):
    """Every point of the bowl's foot or the sticks' support triangle must rest on wood."""
    xy = vertices[:, :2]
    above = vertices[:, 2] - vertices[:, 2].min()
    levels = np.full(len(xy), np.nan)
    for face, level in boards:
        # The Y reflection from the kit to Unreal makes each top face clockwise.
        dx, dy = (np.roll(face, -1, axis=0) - face).T
        x, y = np.moveaxis(xy[:, None] - face, -1, 0)
        levels[(dx * y <= dy * x + 1e-6).all(axis=1)] = level
    foot = levels[above <= .001]
    if not np.allclose(foot, foot[0]) or (levels > foot[0] + above + .001).any():
        raise ValueError("Meal spans uneven boards or lacks support")
    return foot[0]


def table_clutter(table, furniture, meshes):
    """Render bounds in table axes, including non-blocking cups, jars and cloth."""
    for row in furniture:
        if row is table or row["room"] != table["room"]:
            continue
        center, half, yaw = bounds(row, meshes[row["mesh"]])
        center -= table["at"]
        center[:2] = rotate(center[:2], -table["yaw"])
        half[:2] = half[:2] @ abs(rotate(np.eye(2), yaw - table["yaw"]))
        yield center - half, center + half, row["mesh"]


def meal_setting(who, facing, table, furniture, meshes, settings):
    """Unit scale. Native +Y runs to the tips. Pitch and roll as in the lane subsystem
    put both handles and one midshaft down. The bowl stays upright.
    """
    room = table["room"]
    if table.get("scale", 1) != 1 or table.get("pitch") or table.get("roll"):
        raise ValueError(f"{room}: expected an unscaled, level tea table")
    if room not in settings:
        settings[room] = list(table_clutter(table, furniture, meshes))
    (left, bottom, right, top, height), = meshes[table["mesh"]]["tops"]
    boards = list(table_boards(height * 100))
    bowl = np.vstack(things_shared.bowl().v) * [100, -100, 100]
    sticks = np.vstack(things_shared.chopsticks().v) * [100, -100, 100]
    # Unreal FRotator(-82.744, StickYaw, -.361) negates the right-handed pitch and roll.
    sticks = Rotation.from_euler("YX", (82.744, .361), degrees=True).apply(sticks)
    stick_yaw = (facing - 90 + 180) % 360 - 180
    across, grip = SETTING[who]
    places = []
    for prop, yaw, offset in ((bowl, 0, (-30.5, across)), (sticks, stick_yaw, (-28, grip))):
        at = (table["at"][:2] + rotate(offset, facing)).round(2)
        prop[:, :2] = rotate(at - table["at"][:2] + rotate(prop[:, :2], yaw), -table["yaw"])
        low, high = prop.min(axis=0), prop.max(axis=0)
        if (low[:2] < np.array([left, -top]) * 100).any() or (high[:2] > np.array([right, -bottom]) * 100).any():
            raise ValueError(f"{who}: meal overhangs the tea table")
        lift = board_height(boards, prop) - low[2]
        low[2] += lift
        high[2] += lift
        for start, end, name in settings[room]:
            if (low < end + .5).all() and (high > start - .5).all():
                raise ValueError(f"{who}: meal meets {name}")
        settings[room].append((low, high, f"meal of {who}"))
        places.append((*at, table["at"][2] + lift))
    return *places, stick_yaw


def pose(person, item, yaw, facts, scale):
    """Mirror SitAt/LieAt, then leave room to stand back up and return to clear floor."""
    who = person["id"]
    bed = item["mesh"] == "SM_Bed_Plank"
    offset = facts["bedCm"] if bed else [-facts["seatBackCm"], 0]
    feet = -(np.array(facts["feetCm"]) + offset) * scale
    if bed:
        feet[1] -= SLEEP[who][0]
        # Approach 170 from the foot to miss the folding screen. A work stool faces 173's bed.
        approach = {170: (109, -54), 173: (100, 9)}.get(who, feet + [40, 0])
    else:
        return np.array(item["at"][:2]) + rotate(feet, yaw), item["approach"]
    origin = np.array(item["at"][:2])
    return origin + rotate(feet, yaw), (origin + rotate(approach, yaw)).round(2)


def clear(start, end, lot, room, boxes):
    """A reversible straight walk inside this room. Expand by half a sample step between 0.5 cm probes."""
    path = np.linspace(start, end, 1 + max(1, math.ceil(math.dist(start, end) * 2)))
    local = rotate(path - ue(lot["e"], lot["s"])[:2], -lot["yaw"])
    radius = RADIUS_CM + .25
    x, y = local.T
    west, north, east, south = np.array(room["rect"]) * 100
    if x.min() < west + radius or y.min() < north + radius or x.max() > east - radius or y.max() > south - radius:
        return False
    for door in shells.swings(lot):
        if abs(door[1] - room["floor"]) < .1 and shells.swept(door, x / 100, y / 100, radius / 100).any():
            return False
    for center, half, yaw in boxes:
        gap = np.maximum(0, abs(rotate(path - center[:2], -yaw)) - half[:2])
        if (np.sum(gap * gap, axis=1) <= radius ** 2).any():
            return False
    return True


def validate(item, feet, approach, lot, furniture, meshes, points, floor):
    """Use the shipped survey for the join. Only the last two metres may ignore the occupied piece."""
    name = item["room"]
    room, = [r for r in walk.rooms()[lot["id"]]["rooms"] if r["id"] == name]
    if abs(item["at"][2] - floor) > 3 or not item.get("solid", True) or item.get("scale", 1) != 1:
        raise ValueError(f"{name}: expected unscaled, solid furniture on the surveyed floor")
    boxes = []
    for other in furniture:
        center, half, yaw = bounds(other, meshes[other["mesh"]])
        # FMurimFooting sweeps between 22 and 172 cm above the measured floor.
        if other is item or center[2] + half[2] < floor + 22 or center[2] - half[2] > floor + 172:
            continue
        boxes.append((center, half, yaw))
    if math.dist(feet, approach) > 200 or not clear(approach, feet, lot, room, boxes):
        raise ValueError(f"{name}: blocked last steps or return at {item['mesh']}")
    # Before the short last steps even the target is an obstacle. The hull of the bed
    # extends slightly past the timber. The drum's hull is its render bounds.
    if item["mesh"] == "SM_Bed_Plank":
        boxes.append((np.array(item["at"]), [100, 47.5], item["yaw"]))
    else:
        boxes.append(bounds(item, meshes[item["mesh"]]))
    distance = np.linalg.norm(points[:, :2] - approach, axis=1)
    near = np.flatnonzero((abs(points[:, 2] - floor) <= 3) & (distance <= 500))
    if not any(clear(points[i, :2], approach, lot, room, boxes) for i in near[np.argsort(distance[near])]):
        raise ValueError(f"{name}: no clear route from measured footpaths to {item['mesh']}")


def vector(xyz):
    return "FVector(" + ", ".join(f"{a:.2f}" for a in xyz) + ")"


def survey():
    """Shipped floor samples and the exact named room points, as consumed by WalkTo."""
    pages = [json.loads(f.read_bytes()) for f in sorted((ROOT / "Content/Data/Footpaths").glob("[0-9][0-9][0-9].json"))]
    return np.array([p for page in pages for p in page["points"]]), dict(p for page in pages for p in page["places"])


def check_surfaces(meshes):
    """Confirm both supporting surfaces still have the measured geometry and collision."""
    flax = meshes["SM_Cloth_Folded_Flax"]
    if flax["collision"] != "none" or not np.allclose(flax["max"], [.1908, .1525, .1492]):
        raise ValueError("Recheck the flax folds on the occupied planks")
    drum_mesh = meshes["SM_Stool_Drum"]
    seat_top = 100 * drum_mesh["tops"][0][-1]
    if drum_mesh["hulls"] != 1 or seat_top != 100 * drum_mesh["max"][2] or not 37 <= seat_top <= 50:
        raise ValueError("Recheck SitAt against the drum stool hull")
    return seat_top


def bed_height(who, quilt, facts, scale):
    top = quilt_top(quilt, facts, scale)
    if not SLEEP[who][1]:
        return top
    if quilt[2].max() + 1.0 >= PAD_TOP or facts.get("doze"):
        raise ValueError(f"{who}: remeasure the top and bolster under the sleeper")
    return PAD_TOP


def build():
    rows = json.loads((STAGE / "Placements/rooms_dressing_D5.json").read_bytes())["rows"]
    meshes = {m["name"]: m for group in ("Furniture", "Trade", "Street")
              for m in json.loads((STAGE / f"Manifest/{group}.json").read_bytes())["meshes"]}
    people, _, beds, _ = check.load()
    people = {r["id"]: r for r in people}
    beds = {b["id"]: b for b in beds}
    looks = {r["id"]: r for r in json.loads((check.DATA / "Looks.json").read_bytes())["rows"]}
    moves = {r["id"]: r for r in json.loads((ROOT / "Content/Data/ResidentMoves.json").read_bytes())["people"]}
    lots = {lot["id"]: lot for lot in load_city()["lots"]}
    points, places = survey()
    quilt = quilt_vertices()
    seat_top = check_surfaces(meshes)
    occupied = set()
    settings = {}
    lines = ["// Generated by python -B -m tools.shuangjin.population.lane_furniture --write"]
    for who, side in SIDE.items():
        person = people[who]
        home, bed = person["household"], beds[person["bed"]]
        lot, facts = lots[home], moves[person["model"]]
        if bed["lot"] != home or bed["use"] != "Resident" or looks[who]["model"] != person["model"]:
            raise ValueError(f"{who}: check household, bed assignment and appearance")
        furniture = [r for r in rows if r["owner"] == home]
        plank, = [r for r in furniture if r["room"] == bed["room"] and r["at"] == bed["atCm"]
                  and r["mesh"] == "SM_Bed_Plank"]
        drum, table = stool(furniture, home + "_R2", lot["yaw"] + side)
        shift, pillow = SLEEP[who]
        lines.append(f'{{{who}, TEXT("{bed["id"]}"), {shift:.1f}, {pillow:.1f},')
        # The open edge is Blender -Y, UE +Y. The sleeper's right points to the bolster at -X.
        scale = looks[who]["height"] / 100
        for item in (plank, drum):
            name = item["room"]
            at = tuple(item["at"])
            if at in occupied:
                raise ValueError(f"{name}: two residents share the same {item['mesh']}")
            occupied.add(at)
            if item is drum:
                at, yaw, feet, approach = dining_place(person, lot, drum, table, meshes[table["mesh"]], facts, scale)
                top = seat_top
            else:
                yaw = plank["yaw"] + 90
                top = bed_height(who, quilt, facts, scale)
                feet, approach = pose(person, item, yaw, facts, scale)
            floor = points[places[name], 2]
            validate(item, feet, approach, lot, furniture, meshes, points, floor)
            yaw = (yaw + 180) % 360 - 180
            # With both feet still beside the table, turn at the waist towards the bowl.
            turn = f'{np.clip(-DINING[who][0], -38, 38):.2f}, ' if item is drum else ''
            lines.append(f' TEXT("{name}"), {vector(at)}, {yaw:.2f}, {turn}{top:.2f}, {vector((*approach, floor))},')
        bowl, sticks, stick_yaw = meal_setting(who, lot["yaw"] + side + 180, table, furniture, meshes, settings)
        lines.append(f' {vector(bowl)}, {vector(sticks)}, {stick_yaw:.2f}}},')
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--write", action="store_true")
    args = parser.parse_args()
    text = build()
    if args.write:
        OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    elif OUTPUT.read_text(encoding="utf-8") != text:
        raise SystemExit("Regenerate MurimLaneFurniture.inl with --write")
