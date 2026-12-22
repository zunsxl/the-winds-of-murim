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
import object_library
import shuangjin_common as sj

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


def template(plan, survey):
    """Every entry a complete design needs, left blank."""
    active = [k for k, v in plan["protection"].items() if v in ("", "open")]
    return dict(
        schemaVersion=1,
        area=plan["area"],
        decisions=[],
        newObjects={},
        newLots={},
        rooms={k + "_Sp_01": dict(purpose="", sign=dict(object="", mount=""), door="", view="", items=[]) for k in active},
        upperRooms={},
        routes={r["id"]: dict(left=[], right=[]) for r in survey["coverage"]["streets"]
                if plan["routes"].get(r["id"]) != "out_of_scope"},
        land={},
        places={},
        footings={},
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
    """Distance, distance along, and side (+1 left) of a point against a polyline."""
    best, walked = (math.inf, 0.0, 1), 0.0
    for a, b in zip(line, line[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1
        t = max(0.0, min(1.0, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length**2))
        off = math.dist(point[:2], (a[0] + t * dx, a[1] + t * dy))
        if off < best[0]:
            side = 1 if dx * (point[1] - a[1]) - dy * (point[0] - a[0]) >= 0 else -1
            best = (off, walked + t * length, side)
        walked += length
    return best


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
    clear, flight = keep_clear(space, lot)
    large, walls, hanging, rear = 0, set(), 0, 0
    for i, name in enumerate(order):
        p = placed[name]
        b, where = p["box"], f"{key} {name}"
        flat = b[5] - b[2] <= FLAT
        if b[0] < x0 - 0.6 or b[1] < front - 0.6 or b[3] > x1 + 0.6 or b[4] > back + 0.6 or b[5] > top + 6:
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
    if len(text) < least:
        bad.append(f"{where}: missing decision")
    elif FILLER.search(text):
        bad.append(f"{where}: undecided wording '{FILLER.search(text).group(0)}'")


# ---------------------------------------------------------------- whole plan
def spaces_for(design, layout):
    """Ground-floor spaces and lots, including buildings that do not exist yet."""
    lots = {r["id"]: r for r in layout["Lots"]}
    spaces = {r["id"]: r for r in layout["Spaces"]}
    kits = {}
    for s in layout["Spaces"]:
        lot = lots[s["buildingId"]]
        if lot["kind"] == "Modular" and not s["floor"]:
            kits.setdefault(lot["design"], (s, lot))
    for key, new in design["newLots"].items():
        if key in lots or new["design"] not in kits:
            continue
        s, like = kits[new["design"]]
        lots[key] = dict(like, id=key, centerCm=new["centerCm"], yawDeg=new["yawDeg"], apertureKind=new["apertureKind"],
                         streetLinkId=new["streetLinkId"], use=new["use"])
        spaces[key + "_Sp_01"] = dict(s, id=key + "_Sp_01", buildingId=key, purpose=new["use"],
                                      hasOpenFrontCounter=new["apertureKind"] == "OpenStorefront")
    return spaces, lots


def check(design, plan, survey, root=ROOT, *, layout=None, catalog=None, previews=True, spec_dir=None):
    """Return (problems, facts). An empty list means nothing is left for a builder to invent."""
    layout = layout or sj.load_layout(Path(root))
    catalog = catalog or sj.load_catalog(Path(root))
    bad, facts = [], {}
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
        kind = next((r["typology"] for r in layout["Lots"] if r.get("design") == new.get("design")), None)
        if kind is None:
            bad.append(f"{key}: unknown building kit")
        elif not any(r["typology"] == kind and r["apertureKind"] == new.get("apertureKind") for r in layout["Lots"]):
            bad.append(f"{key}: no {kind} building anywhere has a {new.get('apertureKind')} front")
        if new.get("streetLinkId") not in links:
            bad.append(f"{key}: unknown street")
        if plan["protection"].get(key) != "open":
            bad.append(f"{key}: new building missing from protection as open")
        if key not in plan["histories"]:
            bad.append(f"{key}: new building has no story in the plan file")
    if bad:
        return bad, facts
    spaces, lots = spaces_for(design, layout)

    # 1. Shops
    need = {k + "_Sp_01" for k, v in plan["protection"].items() if v == "open" and lots.get(k, {}).get("kind") == "Modular"}
    for key in sorted(need - set(design["rooms"])):
        bad.append(f"{key}: no shop layout")
    signatures, facts["rooms"] = {}, {}
    for key, room in design["rooms"].items():
        if key not in spaces:
            bad.append(f"{key}: unknown room")
            continue
        lot = lots[spaces[key]["buildingId"]]
        problems, info = check_room(key, room, spaces[key], lot, sizes)
        bad += problems
        facts["rooms"][key] = info
        uses.update(it["object"] for it in room["items"])
        settled(room.get("view"), f"{key} view", bad, 40)
        if room.get("door") != ("open front" if spaces[key]["hasOpenFrontCounter"] else "closed, opens with E"):
            bad.append(f"{key}: state how the door stands")
        sign = room.get("sign") or {}
        if sizes.get(sign.get("object"), {}).get("group", "Sign") != "Sign" or sign.get("object") not in sizes:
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
            if sum((a & b).values()) / max(1, sum((a | b).values())) >= 0.6:
                bad.append(f"{key}: nearly the same shop as {other}")
        signatures[key] = signature
    for (a, b) in copied({k: r.get("view") for k, r in design["rooms"].items()}):
        bad.append(f"{b}: doorway view repeats {a}")
    for key in new_lots:
        typology = lots[key]["typology"]
        for n in range(2, {"1StoryWork": 1, "TallBalcony3F": 3}.get(typology, 2) + 1):
            if f"{key}_Sp_{n:02}" not in design["upperRooms"]:
                bad.append(f"{key}_Sp_{n:02}: name the upstairs room")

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
                if abs(a * 100 - at) > 60:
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
                if not seg.get("by"):
                    bad.append(f"{where}: name what stands there")
                for item in seg.get("by") or []:
                    if item not in known:
                        bad.append(f"{where}: unknown {item}")
                        continue
                    off, along, _ = nearest(known[item], line)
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
    zones = set(plan["zones"])
    for row in design["life"]:
        if row.get("kind") not in LIFE_KINDS or row.get("zone") not in zones or row.get("at") not in known:
            bad.append(f"Life entry {row.get('at')}: needs a known place, zone and kind")
        settled(row.get("what"), f"Life {row.get('at')}", bad, 20)
    for zone in zones:
        kinds = {r["kind"] for r in design["life"] if r.get("zone") == zone}
        if len(kinds) < 3:
            bad.append(f"{zone}: needs three kinds of life, has {', '.join(sorted(kinds)) or 'none'}")
    for key in design["newObjects"]:
        if not uses[key]:
            bad.append(f"New object {key} is never used")
    if design["rooms"] and not design["builderRules"]:
        bad.append("State the builder rule changes these layouts depend on")
    facts["uses"] = uses

    # 8. After-previews from every review camera
    if previews:
        shown = design.get("previews") or {}
        if shown.get("designSha256") != digest(design):
            bad.append("After-previews are missing or older than the design")
        views = shown.get("views") or {}
        wanted = {c["id"] for c in plan["referenceViews"]} | {w["id"] for w in plan.get("environmentalWitnesses", [])}
        wanted |= {"study_" + z for z in plan["studies"]} | {"door_" + k for k in design["rooms"]}
        for key in sorted(wanted - set(views)):
            bad.append(f"No after-preview for {key}")
        base = Path(root) if spec_dir is None else Path(spec_dir)
        for key, view in views.items():
            image = base / view["image"]
            if not image.is_file() or hashlib.sha256(image.read_bytes()).hexdigest() != view["sha256"]:
                bad.append(f"After-preview {key}: image missing or changed")
            for item, share in (view.get("shows") or {}).items():
                if share < view.get("least", 0.002):
                    bad.append(f"Camera {key} does not show {item}")
            if view.get("lensBlocked"):
                bad.append(f"Camera {key} is blocked at the lens")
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
