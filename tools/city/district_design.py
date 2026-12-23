"""Settled-design contract for a district or street PR.

`docs/specs/vX.Y.Z-design.json` holds every creative decision a builder would otherwise invent: shop
layouts, street edges, land fixes, stall contents, new objects and "after" previews. `check()` reports
every gap at once, so nothing reaches the pipeline half-decided.
"""

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/city"), str(ROOT / "tools/dcc")]
import district_routes
import object_library
import shuangjin_common as sj
from shuangjin_street_levels import EAST_RIBBONS, WEST_RIBBONS

AISLE = 100  # half width of the clear 200 cm walk
REAR_BAY = 135  # the walk stops here, so a rear counter or display can close the view
LANDING = (140, 180)  # half width and depth kept clear inside a closed door
FLAT = 3  # floor coverings this thin may lie in the walk
EYE = 160
MAX_BARE = 0.50  # the product spec's own rejection line, measured from the doorway
MIN_LARGE = 4
MIN_ROUTE_SIDE = 1500
NEAR_ROUTE = 2600
SIMILAR = 0.80
SEAT_SPREAD = 30
MAX_CUT = 175
MAX_RISE = 18  # tallest single step on a walk
MIN_TREAD = 28
MAX_SLOPE = 18  # degrees
# Measured half width at ground level and at the crown, in cm.
PLANT_CM = {
    "Bamboo_Grove_01": (60, 333), "Bamboo_Grove_02": (69, 364), "Groundcover_Grass_01": (82, 82),
    "Groundcover_Shrub_01": (127, 127), "Groundcover_Wildflower_01": (67, 67), "Rock_Boulder_01": (189, 189),
    "Rock_Boulder_02": (196, 196), "Rock_Cliff_01": (1114, 1114), "Rock_Cliff_02": (958, 958),
    "Rock_Scree_01": (494, 494), "Rock_Scree_02": (354, 354), "Tree_Deciduous_01": (71, 634),
    "Tree_Deciduous_02": (57, 490), "Tree_Deciduous_03": (67, 536), "Tree_Pine_01": (159, 492),
    "Tree_Pine_02": (158, 518), "Tree_Willow_01": (90, 680), "Tree_Willow_02": (90, 569),
}
ON_TOP = 40  # outdoor pieces listed at least this high sit on another piece, not on the ground
STORY_FIELDS = ("interruptedTask", "materialExposure", "cleanVsDirt", "asymmetry", "repair", "maintenance")
PROBLEM_LAND = ("underdeveloped", "empty", "defective")
EDGE_KINDS = ("frontage", "work", "garden", "wall", "junction", "open", "view", "water")
OPEN_KINDS = ("open", "view", "water", "junction")
LIFE_KINDS = ("plants", "smoke", "steam", "cloth", "water", "light", "fire")
FILLER = re.compile(r"(?i)\b(tbd|todo|as needed|where appropriate|etc\.?|various|and so on|to be decided|n/a)\b")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def digest(design):
    body = {k: v for k, v in design.items() if k != "previews"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# The purpose selects the functional evidence. Furniture counts belong only to retail.
ROOM_ROLES = {
    "retail": ("counter", "stock"),
    "home": ("dailyUse", "storage"),
    "lodging": ("sleep", "belongings"),
    "workshop": ("workstation", "materials"),
    "warehouse": ("cargo", "handling"),
    "shrine": ("focus", "ritual"),
    "hospitality": ("service", "seating"),
    "office": ("desk", "records"),
}
PURPOSES = {
    "MerchantShop": "retail", "FamilyLiving": "home", "Bedroom": "lodging", "InnGuestroom": "lodging",
    "Kitchen": "workshop", "Workshop": "workshop", "DockWorkroom": "workshop",
    "StorageLoft": "warehouse", "Warehouse": "warehouse", "ShrineChamber": "shrine",
    "AncestralHall": "shrine", "TeaParlor": "hospitality", "Dining": "hospitality",
    "AdminOffice": "office", "PrivateStudy": "office", "Archive": "office",
}


def room_template(space):
    profile = PURPOSES.get(space["purpose"], "")
    room = dict(purpose=space["purpose"], profile=profile, roles=dict.fromkeys(ROOM_ROLES.get(profile, ()), ""),
                view="", circulation="", items=[])
    if space["floor"] or space["buildingId"].startswith("LM_"):
        room.update(eyeCm=[], yawDeg=0)
    else:
        room.update(sign=dict(object="", mount=""), door="")
    return room


def template(plan, survey):
    """Every entry a complete design needs, left blank."""
    active = {k for k, v in plan["protection"].items() if v in ("", "conditional", "open")}
    spaces = [r for r in sj.load_layout(ROOT)["Spaces"] if r["buildingId"] in active]
    return dict(
        schemaVersion=1,
        area=plan["area"],
        decisions=[],
        newObjects={},
        newLots={},
        rooms={r["id"]: room_template(r) for r in spaces if not r["floor"]},
        upperRooms={r["id"]: room_template(r) for r in spaces if r["floor"]},
        activities={},
        traces={k: {field: dict(subject=k, feature="", evidence="", view="") for field in STORY_FIELDS}
                for k in sorted(active)},
        routes={r["id"]: dict(left=[], right=[]) for r in survey["coverage"]["streets"]
                if plan["routes"].get(r["id"]) != "out_of_scope"},
        land={},
        places={},
        footings={},
        approaches={},
        planting={},
        life=[],
        joins={},
        builderRules=[],
        previews={},
    )


# ---------------------------------------------------------------- geometry
def turn(x, y, yaw):
    a = math.radians(yaw)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def box(x, y, size, yaw, z=0.0):
    """Axis-aligned envelope of a turned object."""
    a = math.radians(yaw)
    c, s = abs(math.cos(a)), abs(math.sin(a))
    w, d = size[0] * c + size[1] * s, size[0] * s + size[1] * c
    return x - w / 2, y - d / 2, z, x + w / 2, y + d / 2, z + size[2]


def hits(a, b, slack=0.5):
    return all(a[i] + slack < b[i + 3] and b[i] + slack < a[i + 3] for i in range(3))


def corners(center, yaw, size):
    return [tuple(center[i] + v for i, v in enumerate(turn(sx * size[0] / 2, sy * size[1] / 2, yaw)))
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def polygons_hit(a, b, slack=5.0):
    """Separating-axis test for two convex footprints."""
    for poly in (a, b):
        for i, p in enumerate(poly):
            q = poly[(i + 1) % len(poly)]
            n = (q[1] - p[1], p[0] - q[0])
            length = math.hypot(*n) or 1
            ra, rb = ([(v[0] * n[0] + v[1] * n[1]) / length for v in s] for s in (a, b))
            if max(ra) <= min(rb) + slack or max(rb) <= min(ra) + slack:
                return False
    return True


def nearest(point, line):
    """Distance, distance along, and side (+1 right, matching city_coverage.frontage) of a point against a polyline."""
    best, walked = (math.inf, 0.0, 1), 0.0
    for a, b in zip(line, line[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1
        t = max(0.0, min(1.0, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length**2))
        off = math.dist(point[:2], (a[0] + t * dx, a[1] + t * dy))
        if off < best[0]:
            cross = dx * (point[1] - a[1]) - dy * (point[0] - a[0])
            side = (cross > 0) - (cross < 0)
            best = (off, walked + t * length, side)
        walked += length
    return best


def street_height(line, along):
    """Height of a street centreline at a distance along it."""
    for a, b in zip(line, line[1:]):
        length = math.dist(a[:2], b[:2])
        if along <= length:
            return a[2] + (b[2] - a[2]) * along / (length or 1)
        along -= length
    return line[-1][2]


def line_length(line):
    return sum(math.dist(a[:2], b[:2]) for a, b in zip(line, line[1:]))


# ---------------------------------------------------------------- rooms
def keep_clear(space, lot):
    """What must stay empty: door landing, 200 cm walk, first treads and fixed architecture.

    The builder's own list reserves the whole walk to the back wall, the whole front of a closed shop and
    everything under the stairs. That caps furnishing at 28-56% of the floor, so `builderRules` replaces it.
    """
    import build_shuangjin_interiors as interiors

    x0, front, _, x1, back, top = space["clearBoxCm"]
    if lot["kind"] == "Landmark":
        # Landmark clear boxes are offset in the building frame and have bespoke stairs.
        mid = (x0 + x1) / 2
        return [(mid - 80, front, 0, mid + 80, back, 240)], None
    if space.get("floor"):
        # The full landing and the stair opening stay clear on every upper storey.
        return list(interiors.exclusion_boxes(space, lot)), None
    boxes = [tuple(b) for b in interiors.exclusion_boxes(space, lot)][1:]
    clear = [(-AISLE, front, 0, AISLE, back - REAR_BAY, 240)]
    if space["hasOpenFrontCounter"]:
        clear.append(boxes.pop(0))
    else:
        boxes.pop()
        clear.append((-LANDING[0], front, 0, LANDING[0], front + LANDING[1], 240))
    flight = None
    if space["stairLinkId"] != "None":
        a = boxes.pop(0)
        narrow = lot["typology"] == "PartyShophouse"
        flight = dict(x0=a[0], x1=a[3], low=a[4] if narrow else a[1], high=a[1] if narrow else a[4])
        low = flight["low"]
        step = -1 if narrow else 1
        # Level turn onto the first treads, at whichever end the climb starts.
        clear.append((a[0], min(low, low - 95 * step), 0, a[3], max(low, low - 95 * step), 240))
    # Shallow recess and court posts the kit itself occupies.
    clear += [b for b in boxes if b[3] - b[0] < 420 or b[4] - b[1] < 100]
    return clear, flight


def soffit(flight, b):
    """Free height below the stairs for a box, or None if it is clear of them."""
    if not flight or b[3] <= flight["x0"] or b[0] >= flight["x1"]:
        return None
    lo, hi = sorted((flight["low"], flight["high"]))
    if b[4] <= lo or b[1] >= hi:
        return None
    worst = b[1] if flight["low"] < flight["high"] else b[4]
    along = abs(worst - flight["low"]) / abs(flight["high"] - flight["low"])
    return max(0.0, 360 * min(1.0, max(0.0, along)) - 45)


def place_items(room, sizes):
    """Resolve each item to an envelope in the room frame."""
    placed, order = {}, []
    for it in room["items"]:
        size = sizes[it["object"]]["sizeCm"]
        mount = it["mount"]
        if mount.startswith("on:"):
            parent = placed[mount[3:]]
            dx, dy = turn(it["at"][0], it["at"][1], parent["yaw"])
            x, y, yaw, z = parent["x"] + dx, parent["y"] + dy, parent["yaw"] + it.get("yaw", 0), parent["box"][5]
        else:
            x, y, yaw = it["at"][0], it["at"][1], it.get("yaw", 0)
            z = 0.0 if mount == "floor" else float(it["at"][2])
            if mount == "hang":
                z -= size[2]
        placed[it["id"]] = dict(x=x, y=y, yaw=yaw, box=box(x, y, size, yaw, z), mount=mount, size=size, object=it["object"])
        order.append(it["id"])
    return placed, order


def bare_view(space, lot, placed, flight):
    """Share of the visible shop floor that is bare boards, seen from the doorway at eye height."""
    x0, front, _, x1, back, _ = space["clearBoxCm"]
    eye = (0.0, float(front) - 90, float(EYE))
    solids = [p["box"] for p in placed.values() if p["box"][5] - p["box"][2] > FLAT]
    flats = [p["box"] for p in placed.values() if p["box"][5] - p["box"][2] <= FLAT and p["box"][2] < FLAT]
    seen = bare = 0
    half = math.tan(math.radians(75 / 2))
    for row in range(1, 46):
        for col in range(-40, 41):
            ray = (half * col / 40, 1.0, -math.tan(math.radians(9)) - half * 9 / 16 * (row / 22.5 - 1))
            if ray[2] >= -0.01:
                continue
            t = eye[2] / -ray[2]
            x, y = eye[0] + ray[0] * t, eye[1] + ray[1] * t
            if not (x0 <= x <= x1 and front <= y <= back):
                continue
            seen += 1
            if any(b[0] <= x <= b[3] and b[1] <= y <= b[4] for b in flats):
                continue
            blocked = any(_ray(eye, ray, b, t) for b in solids)
            if not blocked and flight and flight["low"] < flight["high"]:
                blocked = _under(eye, ray, t, flight)
            bare += not blocked
    return bare / max(1, seen)


def _ray(eye, ray, b, far):
    near, far = 0.0, far * 0.999
    for i in range(3):
        if abs(ray[i]) < 1e-9:
            if not b[i] <= eye[i] <= b[i + 3]:
                return False
            continue
        a, c = sorted(((b[i] - eye[i]) / ray[i], (b[i + 3] - eye[i]) / ray[i]))
        near, far = max(near, a), min(far, c)
        if near > far:
            return False
    return True


def _under(eye, ray, far, flight):
    """The lowest closed treads hide the floor behind them."""
    n = 12
    for i in range(3):
        y0 = flight["low"] + (flight["high"] - flight["low"]) * i / n
        y1 = flight["low"] + (flight["high"] - flight["low"]) * (i + 1) / n
        if _ray(eye, ray, (flight["x0"], y0, 0, flight["x1"], y1, 360 * (i + 1) / n), far):
            return True
    return False


def check_room(key, room, space, lot, sizes):
    """Return (problems, facts) for one shop."""
    bad = []
    unknown = sorted({it["object"] for it in room["items"]} - set(sizes))
    if unknown:
        return [f"{key}: unknown objects {', '.join(unknown)}"], {}
    try:
        placed, order = place_items(room, sizes)
    except KeyError as exc:
        return [f"{key}: item sits on {exc}, which is not placed before it"], {}
    if len(order) != len(placed):
        bad.append(f"{key}: repeated item id")
    x0, front, _, x1, back, top = space["clearBoxCm"]
    top -= space["clearBoxCm"][2]
    clear, flight = keep_clear(space, lot)
    large, walls, hanging, rear = 0, set(), 0, 0
    for i, name in enumerate(order):
        p = placed[name]
        b, where = p["box"], f"{key} {name}"
        flat = b[5] - b[2] <= FLAT
        if b[2] < 0 or b[0] < x0 - 0.6 or b[1] < front - 0.6 or b[3] > x1 + 0.6 or b[4] > back + 0.6 or b[5] > top + 6:
            bad.append(f"{where}: outside the room {tuple(round(v) for v in b)}")
        if not flat and any(hits(b, c) for c in clear):
            bad.append(f"{where}: blocks the walk, door or first stair treads {tuple(round(v) for v in b)}")
        roof = soffit(flight, b)
        if roof is not None and b[5] > roof and not (flat and roof == 0 and b[0] >= flight["x1"]):
            bad.append(f"{where}: {b[5]:.0f} cm tall under a {roof:.0f} cm stair")
        if p["mount"].startswith("on:"):
            q = placed[p["mount"][3:]]["box"]
            if b[0] < q[0] - 1 or b[1] < q[1] - 1 or b[3] > q[3] + 1 or b[4] > q[4] + 1:
                bad.append(f"{where}: overhangs {p['mount'][3:]}")
        for other in order[:i]:
            q = placed[other]["box"]
            if hits(b, q) and flat == (q[5] - q[2] <= FLAT):
                bad.append(f"{where}: overlaps {other}")
        if p["mount"] == "floor" and p["size"][2] >= 50 and p["size"][0] * p["size"][1] >= 2200:
            large += 1
        touching = [w for w, gap in (("west", b[0] - x0), ("east", x1 - b[3]), ("back", back - b[4])) if gap <= 14]
        if p["mount"] == "wall" and not touching:
            bad.append(f"{where}: wall piece is not against a wall")
        walls.update(touching if b[5] > 80 or p["mount"] == "wall" else ())
        hanging += p["mount"] == "hang"
        rear += p["mount"] == "floor" and not flat and b[4] > back - REAR_BAY and b[0] < AISLE and b[3] > -AISLE
    bare = bare_view(space, lot, placed, flight)
    if room.get("profile", "retail") != "retail" or lot["kind"] == "Landmark" or space.get("floor"):
        return bad, dict(bare=bare, large=large, placed=placed)
    if large < MIN_LARGE:
        bad.append(f"{key}: {large} floor-standing pieces, needs {MIN_LARGE}")
    if len(walls) < 2:
        bad.append(f"{key}: furnish at least two walls")
    if not hanging:
        bad.append(f"{key}: nothing hangs overhead")
    if not rear:
        bad.append(f"{key}: nothing closes the view at the back")
    if bare >= MAX_BARE:
        bad.append(f"{key}: {bare:.0%} of the visible floor is bare from the doorway")
    return bad, dict(bare=bare, large=large, placed=placed)


def grounded(item):
    return len(item["at"]) < 3 or item["at"][2] < ON_TOP


def plant_room(family):
    """Clear radius a plant needs from walls and eaves. Crowns may reach halfway over a roof edge."""
    base, crown = PLANT_CM[family]
    return max(base, crown * 0.5)


def plant_hits(x, y, radius, poly):
    if math.dist(poly[0], (x, y)) > 2200 + radius:
        return False
    square = [(x - radius, y - radius), (x + radius, y - radius), (x + radius, y + radius), (x - radius, y + radius)]
    return polygons_hit(square, poly, 0)


def solid_structures(design, layout, catalog):
    """Footprints outdoor pieces must stay out of. Arcades and overhead spans can be walked under."""
    out = {}
    rows = [(r["id"], r) for r in layout["Connectives"]] + [(k, v) for k, v in design["places"].items() if "design" in v]
    for key, r in rows:
        if r["design"] in catalog and not re.search("MarketArcade|OverheadSpan|Paifang", r["design"]):
            out[key] = corners(r["centerCm"], r["yawDeg"], catalog[r["design"]]["spanCm"])
    lots = {r["design"]: r["footprintCm"] for r in layout["Lots"] if r["kind"] == "Modular"}
    for key, new in design["newLots"].items():
        out[key] = [tuple(new["centerCm"][i] + v for i, v in enumerate(turn(*p, new["yawDeg"]))) for p in lots[new["design"]]]
    return out


def check_place(key, place, sizes, layout, routes, solids=None):
    """Outdoor pieces: clear of the 200 cm lane, of building walls and of each other."""
    bad, boxes = [], []
    lines = [(r["id"], r["pointsCm"]) for r in layout["Links"] if r["id"] in routes and r["kind"] != "hub"]
    walls = [(r["id"], [tuple(r["centerCm"][i] + v for i, v in enumerate(turn(*p, r["yawDeg"]))) for p in r["footprintCm"]])
             for r in layout["Lots"] if r["kind"] == "Modular" and math.dist(r["centerCm"][:2], place["centerCm"][:2]) < 2200]
    walls += [(k, shape) for k, shape in (solids or {}).items() if math.dist(shape[0], place["centerCm"][:2]) < 2600]
    for n, it in enumerate(place.get("items") or []):
        size = sizes.get(it["object"], {}).get("sizeCm")
        if not size or not grounded(it):
            continue
        x, y = turn(it["at"][0], it["at"][1], place["yawDeg"])
        shape = corners((place["centerCm"][0] + x, place["centerCm"][1] + y), place["yawDeg"] + it.get("yaw", 0), size)
        for link, line in lines:
            if not place.get("spansLane") and min(nearest(p, line)[0] for p in shape) < AISLE:
                bad.append(f"{key} item {n + 1}: stands in the lane of {link}")
        for lot, wall in walls:
            if polygons_hit(shape, wall):
                bad.append(f"{key} item {n + 1}: runs into {lot}")
        if any(polygons_hit(shape, b, 1) for b in boxes):
            bad.append(f"{key} item {n + 1}: overlaps its neighbour")
        boxes.append(shape)
    return bad


def check_approach(key, new, footprint, link, record):
    """A new building's floor must be reachable from its street, not only near it on the map."""
    line = EAST_RIBBONS.get(link["id"], WEST_RIBBONS.get(link["id"], link["pointsCm"]))
    x, y = turn(0, min(p[1] for p in footprint), new["yawDeg"])
    door = (new["centerCm"][0] + x, new["centerCm"][1] + y)
    record = record or {}
    try:
        join = tuple(map(float, record.get("joinCm") or door))
        path = [door, *(tuple(map(float, p)) for p in record.get("viaCm") or []), join]
        if any(len(p) != 2 or not all(map(math.isfinite, p)) for p in path):
            raise ValueError
    except (TypeError, ValueError):
        return [f"{key}: approach points need finite [x, y] positions"]
    off, along, _ = nearest(join, line)
    half = link["widthCm"] / 2
    if record.get("joinCm") and off > half:
        return [f"{key}: the approach ends {off - half:.0f} cm short of {link['id']}"]
    street = street_height(line, along)
    rise = new["centerCm"][2] - street
    if abs(rise) <= MAX_RISE:
        return []
    where = f"{key}: floor is {abs(rise):.0f} cm {'above' if rise > 0 else 'below'} {link['id']}"
    if not record:
        return [f"{where}, record how the entrance reaches it under approaches"]
    bad = []
    settled(record.get("reads"), f"{key} approach", bad, 25)
    stated = record.get("streetCm")
    if type(stated) not in (int, float) or not abs(stated - street) <= 5:
        bad.append(f"{key}: approach records the street at {stated}, measured {street:.0f}")
    # From the door along the drawn path to the near edge of the street.
    run = line_length(path) + (off if not record.get("joinCm") else 0) - half
    if record.get("by") == "steps":
        need = math.ceil(abs(rise) / MAX_RISE)
        count = record.get("rises")
        if type(count) is not int or count < need:
            bad.append(f"{where}, needs at least {need} steps of {MAX_RISE} cm")
        elif run < (count - 1) * MIN_TREAD:
            bad.append(f"{where}, {count} steps do not fit in {max(0, run):.0f} cm")
    elif record.get("by") == "ramp":
        if run <= 0 or math.degrees(math.atan(abs(rise) / run)) > MAX_SLOPE:
            bad.append(f"{where}, a ramp over {max(0, run):.0f} cm is steeper than {MAX_SLOPE} degrees")
    else:
        bad.append(f"{key}: approach must use steps or ramp")
    return bad


# ---------------------------------------------------------------- words
def words(text):
    return frozenset(re.findall(r"[a-z]{3,}", re.sub(r"(BLD|SM|LNK|CONN|STL|SCN)_\w+", " ", str(text)).lower()))


def copied(texts):
    """Pairs of owners whose text is the same once IDs and numbers are ignored."""
    rows = [(k, words(v)) for k, v in texts.items()]
    out = []
    for i, (a, wa) in enumerate(rows):
        for b, wb in rows[:i]:
            if wa and wb and len(wa & wb) / len(wa | wb) >= SIMILAR:
                out.append((b, a))
    return out


def settled(value, where, bad, least=12):
    text = str(value or "").strip()
    if not isinstance(value, str) or len(text) < least:
        bad.append(f"{where}: missing decision")
    elif FILLER.search(text):
        bad.append(f"{where}: undecided wording '{FILLER.search(text).group(0)}'")


def city_life(root=ROOT):
    return load(Path(root) / "docs/references/shuangjin-city-life.json")["relationships"]


def check_life(design, plan, layout, known, active_routes, bad):
    """Bind history, daily use and future inhabitants to actual places and matched proof cameras."""
    links = {r["id"]: r for r in layout["Links"]}
    local = {r["id"] for group in ("Lots", "Connectives", "Stalls", "Scenes") for r in layout[group]
             if (r.get("districtId", "").split("_")[0] == plan["area"]
                 or (group == "Scenes" and r.get("linkId") in active_routes))}
    local.update(design["newLots"])
    local.update(design["places"])
    local.update(design.get("planting", {}))
    local.difference_update(design.get("removed", []))
    zones = set(plan["zones"])
    cams = {c["id"]: c for c in plan["referenceViews"]}
    witnesses = {c["id"]: c for c in plan.get("environmentalWitnesses", [])}
    network = city_life()
    activities = design.get("activities", {})
    active = {k for k, v in plan["protection"].items() if v in ("open", "conditional")}

    def located(key, zone, route):
        if (key not in local or key not in known or plan["protection"].get(key) == "out_of_scope"
                or route not in active_routes or active_routes[route] != zone or route not in links):
            return False
        return nearest(known[key], links[route]["pointsCm"])[0] <= NEAR_ROUTE

    if set(activities) != zones:
        bad.append("Provide an activity and inhabitant plan for every zone")
    for zone in zones:
        activity = activities.get(zone, {})
        route = activity.get("route")
        for kind in ("economic", "social"):
            rel = activity.get(kind)
            if rel not in network or plan["area"] not in network[rel][:2]:
                bad.append(f"{zone}: choose a connected {kind} relationship")
        for field in ("supply", "dispatch", "gathering", "routine", "access", "shelter", "sound", "domestic"):
            settled(activity.get(field), f"{zone} {field}", bad, 20)
        capacity = activity.get("capacity")
        if type(capacity) is not int or capacity < 1:
            bad.append(f"{zone}: missing occupancy capacity")
        for field in ("deliveryAt", "workAt", "waitAt", "shelterAt"):
            if not located(activity.get(field), zone, route):
                bad.append(f"{zone}: {field} must be on its active route")
        # Reserve body positions near building and stall anchors, including queue capacity.
        occupied = []
        for field in ("deliveryAt", "workAt", "waitAt", "shelterAt"):
            anchor = activity.get(field)
            poses = activity.get("positions", {}).get(field, [])
            if not poses or not located(anchor, zone, route):
                bad.append(f"{zone}: reserve {field} positions")
                continue
            for pose in poses:
                if len(pose) != 4 or not all(math.isfinite(x) for x in pose):
                    bad.append(f"{zone}: give {field} world XYZ and facing")
                    continue
                if math.dist(pose[:2], known[anchor][:2]) > 1200:
                    bad.append(f"{zone}: {field} position too far from its anchor")
                if field in ("workAt", "waitAt"):
                    if nearest(pose, links[route]["pointsCm"])[0] < AISLE + 30:
                        bad.append(f"{zone}: keep working and waiting positions out of the lane")
                    if any(math.dist(pose[:3], other[:3]) < 60 for other in occupied):
                        bad.append(f"{zone}: separate working and waiting positions")
                    occupied.append(pose)
        if type(capacity) is int and len(occupied) < capacity:
            bad.append(f"{zone}: insufficient work and waiting positions for capacity")
        rows = [r for r in design["life"] if r.get("zone") == zone]
        if len({r.get("kind") for r in rows}) < 3:
            bad.append(f"{zone}: needs three kinds of life")
        if len({r.get("at") for r in rows}) < 2:
            bad.append(f"{zone}: distribute life across separate locations")

    seen = set()
    for row in design["life"]:
        identity = (row.get("witness"), row.get("kind"))
        if identity in seen:
            bad.append(f"Duplicate effect on witness {identity}")
        seen.add(identity)
        at, zone = row.get("at"), row.get("zone")
        if row.get("kind") not in LIFE_KINDS or zone not in zones or not located(at, zone, row.get("route")):
            bad.append(f"Life {at}: needs a local place on its zone route and a supported kind")
        for field in ("what", "morning", "working", "closing", "closed", "weatherResponse"):
            settled(row.get(field), f"Life {at} {field}", bad, 16)
        if len({row.get(k) for k in ("morning", "working", "closing", "closed")}) != 4:
            bad.append(f"Life {at}: describe the change at closing")
        witness = witnesses.get(row.get("witness"), {})
        if witness.get("expectedSubjectId") != at or row.get("kind") not in witness.get("requiredFeatures", []):
            bad.append(f"Life {at}: require a matched environmental witness at the effect")

    traces = design.get("traces", {})
    for lot in active:
        for field in STORY_FIELDS:
            trace = traces.get(lot, {}).get(field, {})
            subject = trace.get("subject")
            camera = cams.get(trace.get("view"), {})
            if subject != lot and subject not in {
                key for section in ("rooms", "upperRooms") for key in design[section] if key.startswith(lot + "_Sp_")
            }:
                bad.append(f"{lot} {field}: trace must belong to its building")
            if camera.get("expectedSubjectId") != subject or trace.get("feature") not in camera.get("requiredFeatures", []):
                bad.append(f"{lot} {field}: trace needs a visible feature in a matching proof view")
            settled(trace.get("evidence"), f"{lot} {field} physical evidence", bad, 20)


def proof_digest(design, plan):
    # The technical planner only assigns tickets. A camera or brief edit invalidates approval.
    return digest(dict(network=city_life(), design=digest(design), plan={k: v for k, v in plan.items() if k != "tickets"}))


def room_camera(key, room, space, lot):
    base, yaw = lot["centerCm"], lot["yawDeg"]
    if space["floor"] or lot["kind"] == "Landmark":
        u, v, height = room["eyeCm"]
        angle = yaw + room["yawDeg"]
        name = "inside_" + key
        light = (u, v)
    else:
        u, v, height = 0, space["clearBoxCm"][1] - 90, EYE
        angle, name, light = yaw + 90, "door_" + key, (60, 40)
    x, y = turn(u, v, yaw)
    lx, ly = turn(*light, yaw)
    z = base[2] + space["clearBoxCm"][2]
    return dict(id=name, eye=[base[0]+x, base[1]+y, z+height], yaw=angle, pitch=-9,
                must=[key], lamp=[base[0]+lx, base[1]+ly, z+290])


def cameras(design, plan, spaces, lots):
    out = []
    for c in plan["referenceViews"]:
        out.append(dict(id=c["id"], eye=c["eyeCm"], yaw=c["yawDeg"], pitch=c.get("pitchDeg", -5),
                        must=c.get("mustShow", [])))
    for w in plan.get("environmentalWitnesses", []):
        # Blender checks framing and light. Precipitation must be witnessed in the package.
        for condition in w["conditions"]:
            out.append(dict(id=f'env_{w["id"]}_{condition}', eye=w["eyeCm"], yaw=w["yawDeg"],
                            pitch=w.get("pitchDeg", -5), light="night" if condition == "night" else "day",
                            must=w.get("mustShow", [])))
    for zone, study in plan["studies"].items():
        for key, eye, yaw, pitch in district_routes.detail_views({zone: study}):
            out.append(dict(id=key, eye=eye, yaw=yaw, pitch=pitch, must=study.get("mustShow", [])))
    for key, room in {**design["rooms"], **design["upperRooms"]}.items():
        space = spaces[key]
        out.append(room_camera(key, room, space, lots[space["buildingId"]]))
    if any(not re.fullmatch(r"[A-Za-z0-9_-]+", v["id"]) for v in out):
        raise ValueError("Unsafe preview camera ID")
    return out


def check_preview(key, camera, view, base, bad):
    from PIL import Image
    if view.get("cameraSha256") != digest(camera):
        bad.append(f"{key}: preview camera changed")
    if view.get("lensBlocked") is not False:
        bad.append(f"{key}: blocked or unmeasured lens")
    shows = view.get("shows") or {}
    if not camera["must"] or set(shows) != set(camera["must"]):
        bad.append(f"{key}: measured subjects do not match mustShow")
    for item, share in shows.items():
        if type(share) not in (int, float) or not 0.002 <= share <= 1:
            bad.append(f"Camera {key} does not show {item}")
    image = base / view.get("image", "")
    try:
        if image.name != key + ".jpg" or not image.is_file() or hashlib.sha256(image.read_bytes()).hexdigest() != view.get("sha256"):
            raise ValueError("image missing or changed")
        with Image.open(image) as im:
            if im.format != "JPEG" or im.width < 960 or im.height < 540:
                raise ValueError("expected a JPEG at least 960 by 540")
            lo, hi = im.convert("L").getextrema()
            if lo == hi:
                raise ValueError("blank image")
    except (OSError, ValueError) as exc:
        bad.append(f"After-preview {key}: {exc}")


# ---------------------------------------------------------------- whole plan
def spaces_for(design, layout):
    """All surveyed rooms plus the full floor stack of each newly proposed kit."""
    lots = {r["id"]: r for r in layout["Lots"]}
    spaces = {r["id"]: r for r in layout["Spaces"]}
    kits = {}
    for row in layout["Lots"]:
        if row["kind"] == "Modular":
            kits.setdefault(row["design"], row)
    for key, new in design["newLots"].items():
        if key in lots or new["design"] not in kits:
            continue
        like = kits[new["design"]]
        lots[key] = dict(like, id=key, centerCm=new["centerCm"], yawDeg=new["yawDeg"], apertureKind=new["apertureKind"],
                         streetLinkId=new["streetLinkId"], use=new["use"])
        for s in layout["Spaces"]:
            if s["buildingId"] == like["id"]:
                sid = s["id"].replace(like["id"], key, 1)
                spaces[sid] = dict(s, id=sid, buildingId=key,
                                   stairLinkId=s["stairLinkId"].replace(like["id"], key, 1),
                                   hasOpenFrontCounter=not s["floor"] and new["apertureKind"] == "OpenStorefront")
    return spaces, lots


def check(design, plan, survey, root=ROOT, *, layout=None, catalog=None, previews=True, spec_dir=None):
    """Return (problems, facts). An empty list means nothing is left for a builder to invent."""
    layout = layout or sj.load_layout(Path(root))
    catalog = catalog or sj.load_catalog(Path(root))
    bad, facts = [], {}
    if design.get("schemaVersion") != 1:
        return ["Unsupported settled design schema"], facts
    if design.get("area") != plan["area"]:
        return ["Design is for another district"], facts
    sizes = dict(object_library.load(root))
    uses = Counter()
    for key, new in design["newObjects"].items():
        for field in ("name", "sizeCm", "mount", "look", "materials", "reference", "why"):
            if not new.get(field):
                bad.append(f"New object {key}: missing {field}")
        if key in catalog:
            bad.append(f"New object {key} already exists")
        settled(new.get("look"), f"New object {key} look", bad, 40)
        sizes[key] = new
    if bad:
        return bad, facts

    links = {r["id"]: r for r in layout["Links"]}
    active_routes = {k: v for k, v in plan["routes"].items() if v != "out_of_scope"}
    new_lots = design["newLots"]
    for key, new in new_lots.items():
        if not re.fullmatch(r"BLD_" + plan["area"] + r"_[0-9]+", key):
            bad.append(f"{key}: use a building ID from this district")
        kind = next((r["typology"] for r in layout["Lots"] if r["kind"] == "Modular" and r.get("design") == new.get("design")), None)
        if kind is None:
            bad.append(f"{key}: unknown building kit")
        elif not any(r["typology"] == kind and r["apertureKind"] == new.get("apertureKind") for r in layout["Lots"]):
            bad.append(f"{key}: no {kind} building anywhere has a {new.get('apertureKind')} front")
        street = new.get("streetLinkId")
        if street not in links or street not in active_routes:
            bad.append(f"{key}: unknown or inactive street")
        elif nearest(new["centerCm"], links[street]["pointsCm"])[0] > 2200:
            bad.append(f"{key}: building outside its street")
        if any(r["id"] == key for r in layout["Lots"]):
            bad.append(f"{key}: infill ID already exists")
        if plan["protection"].get(key) != "open":
            bad.append(f"{key}: new building missing from protection as open")
        if key not in plan["histories"]:
            bad.append(f"{key}: new building has no story in the plan file")
    if bad:
        return bad, facts
    spaces, lots = spaces_for(design, layout)

    # 1. Complete occupied interiors, including the full stack of any infill kit.
    active = {k for k, mode in plan["protection"].items() if mode in ("open", "conditional")}
    need = {sid for sid, sp in spaces.items() if sp["buildingId"] in active}
    rooms = {**design["rooms"], **design["upperRooms"]}
    for key in sorted(active - {spaces[sid]["buildingId"] for sid in need}):
        bad.append(f"{key}: no surveyed accessible rooms")
    for key in sorted(need - rooms.keys()):
        bad.append(f"{key}: no room layout")
    signatures, facts["rooms"] = {}, {}
    for key, room in rooms.items():
        if key not in spaces or key not in need:
            bad.append(f"{key}: unknown or protected room")
            continue
        space = spaces[key]
        lot = lots[space["buildingId"]]
        upper = bool(space["floor"])
        if upper != (key in design["upperRooms"]) or upper == (key in design["rooms"]):
            bad.append(f"{key}: wrong room section")
        if not isinstance(room, dict) or not isinstance(room.get("items"), list):
            bad.append(f"{key}: incomplete room layout")
            continue
        profile = room.get("profile")
        if profile not in ROOM_ROLES or PURPOSES.get(room.get("purpose")) != profile:
            bad.append(f"{key}: choose a supported purpose and matching profile")
        if space["buildingId"] not in new_lots and room.get("purpose") != space["purpose"]:
            settled(room.get("conversion"), f"{key} change of use", bad, 25)
        roles = room.get("roles") or {}
        refs = [roles.get(k) for k in ROOM_ROLES.get(profile, ())]
        if len(set(refs)) != len(refs) or not set(refs) <= {it["id"] for it in room["items"]}:
            bad.append(f"{key}: assign distinct placed items to the {profile} roles")
        settled(room.get("circulation"), f"{key} access and working space", bad, 20)
        bespoke = lot["kind"] == "Landmark"
        if upper or bespoke:
            eye = room.get("eyeCm") or []
            x, y, z, X, Y, Z = space["clearBoxCm"]
            if not (len(eye) == 3 and x < eye[0] < X and y < eye[1] < Y and 100 <= eye[2] <= min(190, Z-z)
                    and math.isfinite(room.get("yawDeg", math.nan))):
                bad.append(f"{key}: supply an eye-level interior camera in local floor coordinates")
        problems, info = check_room(key, room, spaces[key], lot, sizes)
        bad += problems
        facts["rooms"][key] = info
        if (upper or bespoke) and len(eye) == 3:
            head = box(eye[0], eye[1], [60, 60, eye[2]+20], 0)
            if any(hits(head, item["box"]) and item["size"][2] > FLAT for item in info.get("placed", {}).values()):
                bad.append(f"{key}: camera inside furnishings")
        uses.update(it["object"] for it in room["items"])
        settled(room.get("view"), f"{key} view", bad, 40)
        if not upper and not bespoke and room.get("door") != ("open front" if spaces[key]["hasOpenFrontCounter"] else "closed, opens with E"):
            bad.append(f"{key}: state how the door stands")
        sign = room.get("sign") or {}
        if upper or bespoke or (profile != "retail" and not sign.get("object")):
            pass
        elif sizes.get(sign.get("object"), {}).get("group", "Sign") != "Sign" or sign.get("object") not in sizes:
            bad.append(f"{key}: name the shop sign")
        else:
            uses[sign["object"]] += 1
            width = sizes[sign["object"]]["sizeCm"][0]
            bay = lot["footprintCm"][2][0] - 17 - (210 if spaces[key]["hasOpenFrontCounter"] else 165)
            if sign.get("mount") not in ("beside door", "projecting"):
                bad.append(f"{key}: say how the sign is mounted")
            elif sign["mount"] == "beside door" and width + 12 > bay:
                bad.append(f"{key}: a {width} cm sign does not fit the {bay} cm bay beside the door")
            elif sign["mount"] == "projecting" and width > 95:
                bad.append(f"{key}: a {width} cm projecting sign reaches into the street")
        signature = tuple(sorted(it["object"] for it in room["items"]))
        for other, prior in signatures.items():
            a, b = Counter(signature), Counter(prior)
            if profile == rooms[other].get("profile") == "retail" and sum((a & b).values()) / max(1, sum((a | b).values())) >= 0.6:
                bad.append(f"{key}: nearly the same shop as {other}")
        signatures[key] = signature
    for (a, b) in copied({k: r.get("view") for k, r in rooms.items() if isinstance(r, dict)}):
        bad.append(f"{b}: room view repeats {a}")

    # 2. Building stories
    full = {k: h for k, h in plan["histories"].items() if plan["protection"].get(k) in ("open", "conditional")}
    for field in STORY_FIELDS:
        for a, b in copied({k: h.get(field, "") for k, h in full.items()}):
            bad.append(f"{b}: {field} is copied from {a}")

    # 3. Streets, both sides, end to end
    places = design["places"]
    known = {}
    for group in ("Lots", "Connectives", "Stalls", "Scenes"):
        for r in layout[group]:
            known[r["id"]] = r.get("centerCm") or r.get("workAnchorCm")
    known.update({k: v["centerCm"] for k, v in new_lots.items()})
    known.update({k: v["centerCm"] for k, v in places.items()})
    known.update({k: v["centerCm"] for k, v in design.get("planting", {}).items()})
    known.update({r["id"]: r.get("centerCm") or r["pointsCm"][0] for r in layout["Links"]})
    for key in design.get("removed", []):
        known.pop(key, None)
    subjects = set(known) | set(rooms) | {"water", "ground", "street"}
    subjects.update(key + "_Sign" for key, room in design["rooms"].items()
                    if isinstance(room, dict) and (room.get("sign") or {}).get("object"))
    for camera in [*plan["referenceViews"], *plan.get("environmentalWitnesses", []), *plan["studies"].values()]:
        for item in camera.get("mustShow", []):
            if item not in subjects:
                bad.append(f"Unknown preview subject {item}")
    for key in active_routes:
        line = links.get(key, {}).get("pointsCm")
        if not line or links[key]["kind"] == "hub":
            continue
        total = line_length(line)
        for side in ("left", "right"):
            rows = design["routes"].get(key, {}).get(side) or []
            at = 0.0
            for n, seg in enumerate(rows):
                where = f"{key} {side} {n + 1}"
                a, b = seg["m"]
                if b <= a or abs(a * 100 - at) > 60:
                    bad.append(f"{where}: gap or overlap at {at / 100:.1f} m")
                at = b * 100
                if seg.get("kind") not in EDGE_KINDS:
                    bad.append(f"{where}: unknown edge kind")
                settled(seg.get("reads"), where, bad, 25)
                if seg.get("kind") in OPEN_KINDS:
                    settled(seg.get("purpose"), where + " purpose", bad)
                    settled(seg.get("edge"), where + " edge", bad)
                elif (b - a) * 100 > MIN_ROUTE_SIDE * max(1, len(seg.get("by") or [])):
                    bad.append(f"{where}: {b - a:.0f} m carried by {len(seg.get('by') or [])} named things")
                if len(set(seg.get("by") or [])) != len(seg.get("by") or []):
                    bad.append(f"{where}: repeated edge ID")
                if not seg.get("by"):
                    bad.append(f"{where}: name what stands there")
                for item in seg.get("by") or []:
                    if item not in known:
                        bad.append(f"{where}: unknown {item}")
                        continue
                    off, along, sign = nearest(known[item], line)
                    if item == key or off == 0 or sign != (-1 if side == "left" else 1):
                        bad.append(f"{where}: {item} does not stand on this side")
                    if off > NEAR_ROUTE or not a * 100 - 1200 <= along <= b * 100 + 1200:
                        bad.append(f"{where}: {item} is {off / 100:.0f} m off, {along / 100:.0f} m along")
            if abs(at - total) > 100:
                bad.append(f"{key} {side}: covers {at / 100:.1f} of {total / 100:.1f} m")

    # 4. Problem land
    for cell, kind in plan["land"].items():
        if kind not in PROBLEM_LAND:
            continue
        fix = design["land"].get(cell) or {}
        settled(fix.get("do"), f"{cell} ({kind})", bad, 25)
        for item in fix.get("by") or []:
            if item not in known and item not in design.get("terrain", {}):
                bad.append(f"{cell}: unknown {item}")
        if not fix.get("by") and not fix.get("leave"):
            bad.append(f"{cell} ({kind}): name the fix, or the reason to leave it")

    # 5. Stalls, scenes and structures
    footprints = {}
    solids = solid_structures(design, layout, catalog)
    for key, place in places.items():
        if key.startswith(("STL_", "SCN_", "EDGE_")):
            if len(place.get("items") or []) < 3:
                bad.append(f"{key}: list at least three objects")
            for it in place.get("items") or []:
                if it["object"] not in sizes:
                    bad.append(f"{key}: unknown object {it['object']}")
                uses[it["object"]] += 1
            settled(place.get("story"), f"{key} story", bad, 40)
            bad += check_place(key, place, sizes, layout, active_routes, solids)
        else:
            row = catalog.get(place.get("design"))
            if not row:
                bad.append(f"{key}: unknown structure")
                continue
            footprints[key] = corners(place["centerCm"], place["yawDeg"], row["spanCm"])
    lists = {k: tuple(sorted(i["object"] for i in v.get("items") or [])) for k, v in places.items() if v.get("items")}
    for key, n in Counter(lists.values()).items():
        if n > 1:
            bad.append("Same contents: " + ", ".join(k for k, v in lists.items() if v == key))

    # 6. Positions, measured with eaves and porches rather than wall lines
    for key, new in new_lots.items():
        footprints[key] = corners(new["centerCm"], new["yawDeg"], catalog[new["design"]]["spanCm"])
    others = {r["id"]: corners(r["centerCm"], r["yawDeg"], catalog[r["design"]]["spanCm"])
              for r in layout["Lots"] + layout["Connectives"] if r.get("design") in catalog and r["id"] not in footprints}
    names = sorted(footprints)
    for i, key in enumerate(names):
        for other, poly in [*((k, footprints[k]) for k in names[:i]), *((k, v) for k, v in others.items() if k not in footprints)]:
            pair = "+".join(sorted((key, other)))
            if polygons_hit(footprints[key], poly) and pair not in design["joins"]:
                bad.append(f"{key} touches {other}: move it, or record the joint under joins")
    for pair, why in design["joins"].items():
        settled(why, f"Joint {pair}", bad, 20)

    # How each new building and structure meets real, uneven ground
    for key in sorted(footprints):
        foot = design.get("footings", {}).get(key)
        if not foot or len(foot.get("groundCm") or []) < 5 or len(foot.get("padCm") or []) != 2:
            bad.append(f"{key}: record the measured ground and how it is met")
            continue
        level = (new_lots.get(key) or places[key])["centerCm"][2]
        off = [z - level for z in foot["groundCm"]]
        if max(map(abs, off)) > 30:
            settled(foot.get("finish"), f"{key} footing", bad, 30)
        if max(map(abs, off)) > MAX_CUT:
            bad.append(f"{key}: {max(map(abs, off)):.0f} cm of cut or fill, find better ground")
    shapes = {r["design"]: r["footprintCm"] for r in layout["Lots"] if r["kind"] == "Modular"}
    approaches = design.get("approaches", {})
    for key, new in new_lots.items():
        bad += check_approach(key, new, shapes[new["design"]], links[new["streetLinkId"]], approaches.get(key))
    for key in sorted(approaches.keys() - new_lots.keys()):
        bad.append(f"{key}: approach for an unknown new building")
    solid_now = dict(solids, **{k: v for k, v in footprints.items() if k in new_lots})
    for key, group in design.get("planting", {}).items():
        settled(group.get("reads"), f"{key} planting", bad, 25)
        for family, x, y, _ in group["points"]:
            if family not in PLANT_CM:
                bad.append(f"{key}: unknown plant {family}")
                continue
            if any(nearest((x, y), links[r]["pointsCm"])[0] < AISLE + PLANT_CM[family][0] for r in active_routes if r in links):
                bad.append(f"{key}: {family} stands in a street")
            if any(plant_hits(x, y, plant_room(family), poly) for poly in [*solid_now.values(), *others.values()]):
                bad.append(f"{key}: {family} grows through a structure")

    # 7. Life, new objects in use, builder rules
    check_life(design, plan, layout, known, active_routes, bad)
    for key in design["newObjects"]:
        if not uses[key]:
            bad.append(f"New object {key} is never used")
    if design["rooms"] and not design["builderRules"]:
        bad.append("State the builder rule changes these layouts depend on")
    facts["uses"] = uses

    # 8. After-previews from every review camera
    if previews:
        shown = design.get("previews") or {}
        if shown.get("designSha256") != proof_digest(design, plan):
            bad.append("After-previews are missing or older than the design or plan")
        views = shown.get("views") or {}
        base = Path(root) if spec_dir is None else Path(spec_dir)
        try:
            expected = cameras(design, plan, spaces, lots)
        except (KeyError, ValueError, TypeError, IndexError) as exc:
            bad.append(f"Incomplete camera or room definitions: {exc}")
            expected = []
        if len({c["id"] for c in expected}) != len(expected):
            bad.append("Duplicate preview camera IDs")
        if set(views) != {c["id"] for c in expected}:
            bad.append("After-preview inventory must match all cameras")
        seen_images = set()
        for cam in expected:
            key = cam["id"]
            view = views.get(key)
            if not view:
                bad.append(f"No after-preview for {key}")
                continue
            check_preview(key, cam, view, base, bad)
            # Matched daylight framing can repeat across weather witnesses.
            if not key.startswith("env_"):
                if view.get("sha256") in seen_images:
                    bad.append(f"{key}: duplicate preview image")
                seen_images.add(view.get("sha256"))
        for key in footprints:
            real, foot = (shown.get("seats") or {}).get(key), design.get("footings", {}).get(key) or {}
            if not real or None in real or any(abs(a - b) > 15 for a, b in zip(real, foot.get("groundCm") or [math.inf])):
                bad.append(f"{key}: recorded ground does not match the measured ground")
        for key, place in places.items():
            ground = (shown.get("seats") or {}).get(key)
            if not place.get("items"):
                continue
            if not ground or None in ground:
                bad.append(f"{key}: ground height not measured")
                continue
            if max(ground) - min(ground) > SEAT_SPREAD:
                bad.append(f"{key}: ground falls {max(ground) - min(ground):.0f} cm across the group")
            for n, (it, z) in enumerate(zip([i for i in place["items"] if grounded(i)], ground)):
                off = place["centerCm"][2] + (it["at"][2] if len(it["at"]) > 2 else 0) - z
                if abs(off) > 5:
                    bad.append(f"{key} piece {n + 1}: planned {abs(off):.0f} cm {'above' if off > 0 else 'below'} the ground")
        for cam in plan["referenceViews"]:
            if not cam.get("mustShow"):
                bad.append(f"Camera {cam['id']}: list the IDs it must show")
    return bad, facts
