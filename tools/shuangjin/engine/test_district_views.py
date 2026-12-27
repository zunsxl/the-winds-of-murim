"""Offline checks against the delivered survey, rooms, doors and furnishings."""
import json
import math
import unittest

from tools.shuangjin.common.frame import ROOT, STAGE, load_city, lot_to_plan, plan
from tools.shuangjin.engine import capture, traversal, views
from tools.shuangjin.engine.district_views import (
    DISTRICT_DOOR_IDS, DISTRICT_OPEN_DOORS, DISTRICT_PAIRS, DISTRICT_VIEWS, DISTRICT_WORK_VIEWS, RETURN_PAIRS,
    CRAFT, CRAFT_CM, CRAFT_VIEWS, LEAF_HANG, MOVED_VIEWS, RETURN_VIEWS, SHOP_VIEWS,
)
from tools.shuangjin.survey import ground
from tools.shuangjin.survey.geom import line_dist, lot_local

DATA = ROOT / "Content/Data/Crossings"
PLACEMENTS = STAGE / "Placements"
# Independently list the route, dressed room and task from the craft dossier.
STOPS = {
    "D1": ("ST-10", "ST-02", "D1-02_R1", "SM_Ledger_Open"),
    "D2": ("ST-12", "ST-00c", "D2-12_R2", "SM_Counter_Balance"),
    "D3": ("ST-15", "ST-00d", "D3-21_R2", "SM_Seal_Set"),
    "D4": ("ST-28", "ST-22a", "D4-24_R2", "SM_TeaCaddy_Row"),
    "D5": ("ST-30", "ST-03a", "D5-05_R2", "SM_Loom"),
    "D6": ("ST-38", "ST-58a", "D6-08_R2", "SM_Scroll_Open"),
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def prop_distance(item, mesh, point, height=0):
    """Distance from a point or vertical segment to a yawed prop's Blender bounds."""
    x, y, z = plan(*item["at"])
    dx, dy = point[0] - x, point[1] - y
    a = math.radians(item["yaw"])
    c, s = math.cos(a), math.sin(a)
    local = (dx * c + dy * s, dx * s - dy * c, point[2] - z)  # Blender Y points north.
    scale = item.get("scale", 1)
    factors = scale if isinstance(scale, list) else [scale] * 3
    return math.hypot(*(max(0, lo * k - value - span, value - hi * k)
                        for value, lo, hi, k, span in zip(local, mesh["min"], mesh["max"], factors, (0, 0, height))))


class DistrictViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        city = load_city()
        cls.streets = {row["id"]: row["points"] for row in city["streets"]}
        cls.lots = {row["id"]: row for row in city["lots"]}
        cls.decks = [tuple(p) for bridge in city["crossings"] for p in bridge["deck"]]
        cls.rooms = {r["id"]: r for house in read(PLACEMENTS / "rooms_houses.json")["lots"] for r in house["rooms"]}
        cls.placed_doors = {d["id"]: d for d in read(PLACEMENTS / "doors_houses.json")["rows"]}
        cls.meshes = {m["name"]: m for kind in ("Furniture", "Trade", "Street")
                      for m in read(STAGE / f"Manifest/{kind}.json")["meshes"]}
        cls.shots = views.VIEWS

    def test_pairs_and_transforms(self):
        self.assertEqual(DISTRICT_PAIRS.keys(), STOPS.keys())
        names = [n for pairs in DISTRICT_PAIRS.values() for pair in pairs for n in pair]
        self.assertEqual(len(set(names)), 6 * 3 * 2)
        self.assertTrue(DISTRICT_VIEWS.keys() <= set(names))
        self.assertTrue(set(names).isdisjoint(views.CONTROL_ONLY))
        self.assertTrue(DISTRICT_WORK_VIEWS.keys() <= set(views.CONTROL_ONLY))
        for name in names + list(DISTRICT_WORK_VIEWS):
            with self.subTest(view=name):
                e, s, h, le, ls, lh = self.shots[name]
                x, y, z, yaw, pitch = views.pose(name)
                self.assertLess(math.dist(plan(x, y, z), (e, s, h + 1.6)), .001)
                self.assertAlmostEqual(yaw, math.degrees(math.atan2(ls - s, le - e)), delta=.001)
                self.assertAlmostEqual(pitch, math.degrees(math.atan2(lh - h - 1.6, math.hypot(le - e, ls - s))),
                                       delta=.001)

    def test_street_and_bridge_heights(self):
        for district, (lane, edge, _, _) in STOPS.items():
            approach, (entry, _), connection = DISTRICT_PAIRS[district]
            for street, pair in ((lane, approach), (edge, connection)):
                a, b = (self.shots[name] for name in pair)
                self.assertEqual(a[:2], b[3:5])
                self.assertEqual(b[:2], a[3:5])
                for shot in (a, b):
                    self.assertLess(float(line_dist(self.streets[street], *shot[:2])), .05, street)
            for name in (*approach, entry, *connection):
                with self.subTest(view=name):
                    x, y, h = self.shots[name][:3]
                    if (x, y, h) in self.decks:
                        continue  # Ground under a bridge is the river bed.
                    self.assertIn(int(ground.zone(x, y)), (3, 4, 5))
                    self.assertAlmostEqual(ground.height(x, y), h, delta=.01)

    def test_room_and_work_positions(self):
        for district, (_, _, room_id, subject) in STOPS.items():
            with self.subTest(room=room_id):
                lot = self.lots[room_id.split("_")[0]]
                room = self.rooms[room_id]
                entry, back = (self.shots[n] for n in DISTRICT_PAIRS[district][1])
                work = DISTRICT_WORK_VIEWS[f"district-{district}-work"]
                self.assertEqual(entry[:3], tuple(lot["approach"]["to"]))
                self.assertEqual(entry[3:], back[3:])
                self.assertEqual(work[:3], back[:3])
                self.assertFalse(lot["landmark"])
                self.assertEqual(back[2], lot["floor"] + room["floor"])
                u, v = lot_local(lot, *back[:2])
                x0, y0, x1, y1 = room["rect"]
                self.assertGreater(min(u - x0, v - y0, x1 - u, y1 - v), .4)
                openings = [o for o in room["openings"] if o["side"] == lot["door"] and o["kind"] in ("open", "door")]
                self.assertTrue(any(math.dist(lot_to_plan(lot, *o["at"]), back[3:5]) < .001 and
                                    o["sill"] < back[5] - back[2] < o["head"] for o in openings))
                rows = read(PLACEMENTS / f"rooms_dressing_{district}.json")["rows"]
                props = [r for r in rows if r["room"] == room_id]
                self.assertTrue(any(prop_distance(r, self.meshes[subject], work[3:]) == 0
                                    for r in props if r["mesh"] == subject))
                for item in props:
                    self.assertFalse(item.get("pitch") or item.get("roll"), "Recheck bounds on a tilted prop")
                    foot = (*back[:2], back[2] + .08)
                    self.assertGreater(prop_distance(item, self.meshes[item["mesh"]], foot, 1.82), .4, item["mesh"])

    def test_interaction_reaches_the_real_door_from_its_porch(self):
        reach = read(DATA / "GhostCameraConfig.json")["doorInteractReachCm"]
        self.assertEqual(DISTRICT_OPEN_DOORS.keys(), DISTRICT_DOOR_IDS.keys())
        for district, (_, _, room_id, _) in STOPS.items():
            for name in (*DISTRICT_PAIRS[district][1], f"district-{district}-work"):
                with self.subTest(view=name):
                    if district == "D1":
                        self.assertNotIn(name, DISTRICT_OPEN_DOORS)
                        continue
                    lot_id = room_id.split("_")[0]
                    doors = read(DATA / f"SJ_Doors_{district}_01.json")["rows"]
                    door = next(d for d in doors if d["doorId"] == DISTRICT_DOOR_IDS[name])
                    self.assertEqual(door["buildingId"], lot_id)
                    self.assertEqual(door["initialState"], "Closed")
                    (x, y, z, yaw, pitch), = DISTRICT_OPEN_DOORS[name]
                    # The placement table is the source. The runtime page follows when it is written again.
                    dx, dy, dz = self.placed_doors[door["doorId"]]["at"]
                    self.assertLess(math.hypot(x - dx, y - dy), reach)
                    self.assertAlmostEqual(z, dz + 160, delta=.51)
                    self.assertEqual(pitch, 0)
                    self.assertAlmostEqual((yaw - door["yawDeg"]) % 360, 180, delta=.01)
                    radians = math.radians(yaw)
                    ahead = 115 + 100 * LEAF_HANG
                    self.assertLess(math.dist((x + ahead * math.cos(radians), y + ahead * math.sin(radians)), (dx, dy)), 1)
                    porch = self.rooms[f"{lot_id}_R1"]
                    u, v = lot_local(self.lots[lot_id], *plan(x, y)[:2])
                    x0, y0, x1, y1 = porch["rect"]
                    self.assertTrue(x0 < u < x1 and y0 < v < y1)

    def assert_aisle_clear(self, room, path):
        rows = read(PLACEMENTS / f"rooms_dressing_{room[:2]}.json")["rows"]
        props = [r for r in rows if r["room"] == room]
        self.assertTrue(props)
        for point in traversal.samples(path):
            e, s, h = plan(*point)
            for r in props:
                gap = prop_distance(r, self.meshes[r["mesh"]], (e, s, h + .08), 1.72)
                self.assertGreater(gap * 100, traversal.RADIUS, r["mesh"])

    def test_aisles_keep_the_receiving_bay_and_tea_room_entrance(self):
        paths = traversal.routes(load_city())
        shed = paths["D1-02_R1"]
        self.assertEqual(shed[1][:2], self.shots["district-D1-room-in"][3:5])
        self.assertEqual(shed[-1], self.shots["district-D1-room-out"][:3])
        self.assert_aisle_clear("D1-02_R1", shed[1:])

        tea = paths["D4-24_R2"]
        self.assertEqual(tea[0], self.shots["district-D4-room-in"][:3])
        for e, s, h in tea[1:-1]:
            self.assertAlmostEqual(ground.height(e, s), h, delta=.01)
        # End of the ST-04d cheek measured by the first editor sweep.
        for point in traversal.samples(tea):
            self.assertGreater(math.dist(point[:2], (12792., -4617.4)), traversal.RADIUS)
        door_x, _ = lot_local(self.lots["D4-24"], *self.shots["district-D4-room-in"][3:5])
        for point in tea[-2:]:
            u, _ = lot_local(self.lots["D4-24"], *point[:2])
            self.assertAlmostEqual(u, door_x, delta=.002)

    def test_tea_room_aisle_starts_just_inside_the_closed_door(self):
        path = traversal.routes(load_city())["D4-24_R2-inside"]
        self.assertEqual(path[-1], self.shots["district-D4-room-out"][:3])
        room = self.rooms["D4-24_R2"]
        door = next(o for o in room["openings"] if o["kind"] == "door" and o["side"] == "S")
        u, v = door["at"]
        start, turn = (lot_local(self.lots["D4-24"], *p[:2]) for p in path[:2])
        self.assertAlmostEqual(start[0], u, delta=.002)
        self.assertAlmostEqual(turn[0], u, delta=.002)
        self.assertAlmostEqual(v - start[1], .6, delta=.002)
        self.assertGreater(v - turn[1], door["width"] / 2 + traversal.RADIUS / 100)
        self.assertTrue(all(point[2] == path[-1][2] for point in path))
        self.assert_aisle_clear("D4-24_R2", path)

    def test_scripts_confirm_doors_before_and_after_each_capture(self):
        for name, door_id in DISTRICT_DOOR_IDS.items():
            for preset in ("low", "epic"):
                with self.subTest(view=name, preset=preset):
                    steps = capture.steps_for([name], "rain", preset)
                    relevant = [s for s in steps if s["op"] in ("interact_door", "capture_screenshot")
                                or s.get("target") == "door_fully_open"]
                    self.assertEqual([s["op"] for s in relevant],
                                     ["interact_door", "assert_state", "capture_screenshot",
                                      "interact_door", "assert_state"])
                    self.assertEqual([(s["output"], s["flag"]) for s in (relevant[1], relevant[4])],
                                     [(door_id, True), (door_id, False)])


class StudySetTests(unittest.TestCase):
    """The return and shop studies, requested by set name and kept out of the numbered walk."""

    @classmethod
    def setUpClass(cls):
        city = load_city()
        cls.streets = {row["id"]: row["points"] for row in city["streets"]}
        cls.lots = {row["id"]: row for row in city["lots"]}
        cls.meshes = {m["name"]: m for path in (STAGE / "Manifest").glob("*.json") for m in read(path)["meshes"]}
        cls.shops = {r["id"].split("_")[0]: r for house in read(PLACEMENTS / "rooms_houses.json")["lots"]
                     for r in house["rooms"] if r["id"][:2] in ("D2", "D3") and r["purpose"] == "shop"}
        cls.doors = {d["id"]: d for d in read(PLACEMENTS / "doors_houses.json")["rows"]}
        cls.props = {}
        for district in ("D2", "D3"):
            for row in read(PLACEMENTS / f"rooms_dressing_{district}.json")["rows"]:
                cls.props.setdefault(row["room"], []).append(row)

    def test_the_walk_and_its_committed_scripts_are_unchanged(self):
        self.assertEqual(len(views.VIEWS), 90)
        self.assertTrue(views.VIEWS.keys().isdisjoint(views.STUDIES))
        self.assertEqual(views.select("all"), list(views.VIEWS))
        stops = [v for v in views.VIEWS if v not in views.CONTROL_ONLY]
        for check, condition in capture.CHECKS.items():
            for preset in capture.PRESETS:
                name = f"{check}-{condition}-{preset}"
                self.assertEqual(read(capture.SCRIPTS / f"{name}.json"),
                                 json.loads(json.dumps(capture.script(name, stops, [condition], preset))), name)

    def test_hall_views_prove_both_leaves_open_and_shut_again(self):
        leaves = ("D4-02_Door_01", "D4-02_Door_02")
        for name in ("SJ-04-open-court", "SJ-04-open-exit"):
            steps = capture.steps_for([name], "noon", "epic")
            shot = next(i for i, s in enumerate(steps) if s["op"] == "capture_screenshot")
            for part, state in ((steps[:shot], True), (steps[shot:], False)):
                asserted = [(s["output"], s["flag"]) for s in part if s.get("target") == "door_fully_open"]
                self.assertEqual(asserted, [(leaf, state) for leaf in leaves], name)
            self.assertEqual(sum(s["op"] == "interact_door" for s in steps), 4)
        self.assertEqual(views.OPEN_DOORS.keys(), views.DOOR_IDS.keys())
        known = {d["id"] for f in ("doors_houses", "doors_landmarks") for d in read(PLACEMENTS / f"{f}.json")["rows"]}
        self.assertTrue({i for ids in views.DOOR_IDS.values() for i in ids} <= known)

    def test_sets_select_by_name_and_district(self):
        sizes = {"returns": 40, "returns-D3": 3, "returns-D5": 3, "returns-D6": 25, "shops": 80, "shops-D2": 46,
                 "shops-D3": 34, "craft": 44, "craft-D4": 12, "craft-D5": 4, "port": 13}
        for name, size in sizes.items():
            chosen = views.select(name)
            self.assertEqual(len(set(chosen)), size, name)
            self.assertTrue(set(chosen) <= views.STUDIES.keys() | (views.VIEWS.keys() if name == "port" else set()))
        self.assertEqual(views.select("lane-D3-hill,D3-hill-return,returns-D3")[:2], ["lane-D3-hill", "D3-hill-return"])
        self.assertEqual(views.select("lane-D3-hill"), ["lane-D3-hill"])
        self.assertNotIn("shops-D4", views.STUDY_SETS)
        with self.assertRaises(SystemExit):
            views.select("shops-D4")

    def test_returns_face_each_other_on_their_street(self):
        self.assertEqual({n for pair in RETURN_PAIRS for n in pair} - views.VIEWS.keys(), RETURN_VIEWS.keys())
        for pair, street in RETURN_PAIRS.items():
            a, b = (views.STUDIES.get(n) or views.VIEWS[n] for n in pair)
            self.assertEqual((a[:2], b[:2]), (b[3:5], a[3:5]), pair)
            lift = .08 if "-near-" in pair[0] else 1.4
            for name, here, there in zip(pair, (a, b), (b, a)):
                with self.subTest(view=name):
                    self.assertLess(float(line_dist(self.streets[street], *here[:2])), .05)
                    self.assertIn(int(ground.zone(*here[:2])), (3, 4, 5))
                    self.assertAlmostEqual(ground.height(*here[:2]), here[2], delta=.01)
                    if name in RETURN_VIEWS:
                        self.assertAlmostEqual(here[5] - there[2], lift, delta=.0101)

    def test_landing_to_tower_is_unbroken_both_ways(self):
        legs = ["D6-landing", "D6-west-flight", "D6-shrine-flight", "D6-tower-approach", "D6-tower-flight"]
        for first, second in zip(legs, legs[1:]):
            self.assertEqual(RETURN_VIEWS[first + "-back"][:3], RETURN_VIEWS[second + "-out"][:3])
        self.assertEqual(RETURN_VIEWS["D6-landing-out"][:3], views.VIEWS["SJ-01-landing"][:3])

    def test_every_surveyed_shop_has_both_cameras_and_its_own_door(self):
        self.assertEqual([sum(k.startswith(d) for k in self.shops) for d in ("D2", "D3")], [23, 17])
        self.assertEqual(SHOP_VIEWS.keys(), {f"shop-{lot}-{end}" for lot in self.shops for end in ("street", "inside")})
        reach = read(DATA / "GhostCameraConfig.json")["doorInteractReachCm"]
        for lot_id, room in self.shops.items():
            with self.subTest(shop=lot_id):
                lot, door = self.lots[lot_id], self.doors[lot_id + "_Door_01"]
                street, inside = (SHOP_VIEWS[f"shop-{lot_id}-{end}"] for end in ("street", "inside"))
                self.assertLess(math.dist(street[:3], lot["approach"]["to"]), .002)
                self.assertAlmostEqual(inside[2], lot["floor"] + room["floor"], delta=.001)
                a = math.radians(door["yaw"])
                hung = street[3] - LEAF_HANG * math.cos(a), street[4] - LEAF_HANG * math.sin(a)
                self.assertLess(math.dist(hung, plan(*door["at"])[:2]), .003)
                opening, = [o for o in room["openings"] if o["kind"] == "door"]
                self.assertLess(math.dist(street[3:5], lot_to_plan(lot, *opening["at"])), .003)
                for end in ("street", "inside"):
                    name = f"shop-{lot_id}-{end}"
                    self.assertEqual(DISTRICT_DOOR_IDS[name], door["id"])
                    (x, y, z, yaw, _), = views.OPEN_DOORS[name]
                    self.assertLess(math.hypot(x - door["at"][0], y - door["at"][1]), reach)
                    self.assertAlmostEqual(z, door["at"][2] + 160, delta=.51)
                    self.assertAlmostEqual((yaw - door["yaw"]) % 360, 180, delta=.01)

    def test_a_moved_layout_keeps_both_registrations(self):
        self.assertEqual(MOVED_VIEWS.keys(), {"lane-D1-packing", "district-D3-room-in", "district-D3-room-out",
                                              "district-D3-work", "shop-D3-21-street", "shop-D3-21-inside"})
        for name, before in MOVED_VIEWS.items():
            now = views.STUDIES.get(name) or views.VIEWS[name]
            self.assertNotEqual(before, now)
            # The same standing place. The lane only went down to its new paving, and the shop stop took a step aside.
            limit = .012 if name == "lane-D1-packing" else 1. if name.endswith("inside") else .001
            self.assertLess(math.dist(before[:3], now[:3]), limit, name)
            if name == "lane-D1-packing":
                self.assertEqual((*before[:2], *before[3:]), (*now[:2], *now[3:]))
            if "room" in name or "street" in name:
                self.assertLess(math.dist(before[3:], now[3:]), .3, name)  # facing the same door

    def test_shop_interiors_stand_clear_and_see_past_the_open_leaves(self):
        half_width = math.tan(math.radians(75 / 2))
        for lot_id, room in self.shops.items():
            with self.subTest(shop=lot_id):
                lot, view = self.lots[lot_id], SHOP_VIEWS[f"shop-{lot_id}-inside"]
                door = self.doors[lot_id + "_Door_01"]
                u, v = lot_local(lot, *view[:2])
                x0, y0, x1, y1 = room["rect"]
                self.assertGreater(min(u - x0, v - y0, x1 - u, y1 - v), .4)
                feet = (*view[:2], view[2] + .08)
                props = self.props[room["id"]]
                for item in props:
                    self.assertFalse(item.get("pitch") or item.get("roll"), "Recheck bounds on a tilted prop")
                    self.assertGreater(prop_distance(item, self.meshes[item["mesh"]], feet, 1.77), .4, item["mesh"])
                # In the opening's own frame. A leaf folded 105 degrees back on the inner face hides a flat approach.
                east, south = SHOP_VIEWS[f"shop-{lot_id}-street"][3:5]
                a = math.radians(door["yaw"])
                deep = -((view[0] - east) * math.cos(a) + (view[1] - south) * math.sin(a))
                aside = abs((view[1] - south) * math.cos(a) - (view[0] - east) * math.sin(a))
                self.assertGreater(deep, 1.6)
                self.assertLess(aside / deep, .85)
                # The doorway and at least one working surface are inside the frame.
                facing = math.atan2(view[4] - view[1], view[3] - view[0])

                def across(point):
                    turn = math.atan2(point[1] - view[1], point[0] - view[0]) - facing
                    return abs(math.tan(turn)) / half_width if math.cos(turn) > 0 else math.inf

                self.assertLess(across((east, south)), .8)
                # Goods lying on the service surface count too. A long counter's own centre can fall outside.
                surfaces = [i for i in props if i.get("role") in ("service", "counter", "desk", "records")]
                self.assertTrue(surfaces)
                work = [plan(*i["at"]) for i in props if i in surfaces or
                        any(prop_distance(s, self.meshes[s["mesh"]], plan(*i["at"])) < .03 for s in surfaces)]
                self.assertTrue(any(across(p) < .9 for p in work))

    def test_craft_studies_cover_every_district_at_the_four_registered_distances(self):
        self.assertEqual({k[:2] for k in CRAFT}, {f"D{i}" for i in range(1, 7)})
        self.assertEqual({k[3:] for k in CRAFT}, {
            "quay-stone", "shop-post", "shop-counter", "ceramics", "bridge-cap", "customs-desk", "practice-wall",
            "practice-mat", "lantern", "eave", "shrine-step"})
        self.assertEqual(CRAFT_CM, (300, 200, 100, 50))
        placed = {}
        for path in PLACEMENTS.glob("*.json"):
            for row in read(path).get("rows", []):
                placed.setdefault(row.get("mesh"), []).append(row)
        for study, (mesh, target, line) in CRAFT.items():
            self.assertAlmostEqual(math.hypot(*line), 1, delta=1e-4)
            # The point lies on the named mesh where the tables place it, not merely near it.
            self.assertLess(min(prop_distance(row, self.meshes[mesh], target) for row in placed[mesh]), .01, study)
            headings = set()
            for distance in CRAFT_CM:
                name = f"craft-{study}-{distance}cm"
                e, s, h, *aim = CRAFT_VIEWS[name]
                self.assertEqual(tuple(aim), tuple(target))
                self.assertAlmostEqual(math.dist((e, s, h + 1.6), target), distance / 100, delta=.001)
                headings.add(tuple(round(v) for v in views.pose(name)[3:]))
            self.assertEqual(len(headings), 1, study)

    def test_port_pairs_name_real_baselines_views_and_conditions(self):
        folder = ROOT / "tests/playtest/baselines/v0.2.0"
        for baseline, (view, condition) in views.PORT_PAIRS.items():
            self.assertTrue((folder / f"{baseline}.png").is_file(), baseline)
            self.assertIn(view, views.VIEWS.keys() | views.STUDIES.keys())
            self.assertIn(condition, capture.CONDITIONS)
        from tools.shuangjin.engine import round as sweep
        self.assertEqual(set(sweep.SETS["port"][1].split(",")), {c for _, c in views.PORT_PAIRS.values()})
        e, _, _, east, *_ = views.STUDIES["port-lantern-ward"]
        self.assertLess(east, e - 900)  # west across the open water

    def test_no_session_outlasts_the_hold_on_the_forced_weather(self):
        hold = read(ROOT / "Content/Data/WeatherConfig.json")["initialClearTicks"]
        self.assertEqual(hold, 7200)
        self.assertLess(capture.SESSION_TICKS, hold * .6)  # the rest is for shaders on a cold or slow machine

        def sessions(steps):
            """Ticks per session from the steps themselves, with the waits the game adds, and what each one set up."""
            used, ready, out = 0, set(), []
            for step in steps:
                op = step["op"]
                if op == "start_session":
                    out.append(used)
                    used, ready = 0, set()
                used += step.get("frames", 0) + math.ceil(30 * step.get("durationSec", 0)) + 2 * (op == "interact_door")
                if op in ("force_clock", "force_weather", "toggle_hud", "show_layer"):
                    ready.add(op)
                if op == "set_camera_pose":
                    used += 12
                if op == "capture_screenshot":
                    self.assertTrue({"force_clock", "force_weather", "toggle_hud", "show_layer"} <= ready)
                    used += 8 + 47 * step["output"].rsplit("__")[1].startswith(("rain", "snow"))
            return [*out[1:], used]

        for names, conditions in ((list(views.VIEWS), ["dawn"]), (list(views.VIEWS), ["rain"]),
                                  (views.select("shops-D2"), ["rain"]), (views.select("craft"), ["noon"]),
                                  (views.select("returns"), ["snow"]), (views.select("SJ-03"), ["rain", "noon", "rain-nohaze",
                                   "rain-nostreaks", "dawn", "night", "snow", "mist", "dusk", "rainnoon"])):
            for some, batch in capture.split_batches(names, conditions, "low", set()):
                plan = capture.script("x", some, batch, "low")
                spans = sessions(plan["steps"])
                self.assertLess(max(spans), 4600, (names[0], batch, spans))
                self.assertEqual([s["output"] for s in plan["steps"] if s["op"] == "capture_screenshot"], plan["evidence"])
        long_dawn = capture.script("x", list(views.VIEWS), ["dawn"], "low")["steps"]
        self.assertEqual(sum(s["op"] == "start_session" for s in long_dawn), 5)
        control = capture.script("x", list(views.VIEWS), ["rain-nostreaks"], "low")["steps"]
        hidden = [i for i, s in enumerate(control) if s.get("target") == "weather_sprites" and not s["flag"]]
        self.assertEqual(len(hidden), sum(s["op"] == "start_session" for s in control))  # the control returns with it

    def test_light_settles_at_the_requested_hour_however_long_shaders_take(self):
        """Every picture, with `wait_ready` at the longest the hook allows. The sidecar only shows the clock at the shot."""
        from tools.shuangjin.engine import motion_pass, presets, round as sweep
        longest = 400 * 16
        plans = []
        for wanted, conditions in sweep.SETS.values():
            for some, batch in capture.split_batches(views.select(wanted), conditions.split(","), "low", set()):
                plans.append(capture.script("x", some, batch, "low"))
        plans += [presets.script(), presets.script(presets.LOW_CONTROL, 600),
                  capture.script("x", ["SJ-03-centre"], ["rain-nolamps"], "low"),
                  *(motion_pass.script(name, "low", "night", "x") for name in motion_pass.CITY_ROUTES),
                  *({"steps": capture.motion_steps(name)} for name in capture.CLIPS)]
        shots = 0
        for plan in plans:
            asked = clock = None
            near = 0  # frames in a row, up to now, with the clock within five game minutes of the request
            for step in plan["steps"]:
                op = step["op"]
                if op == "force_clock":
                    asked, clock = step["tickInDay"], step["tickInDay"]
                    running = not step["flag"]
                elif op in ("start_session", "set_camera_pose"):
                    near = 0  # a cut, everything settles anew
                frames = {"wait_ready": longest, "wait_frames": step.get("frames", 0),
                          "wait_seconds": math.ceil(30 * step.get("durationSec", 0))}.get(op, 0)
                if clock is not None:
                    for _ in range(frames):
                        clock += running  # one tick a frame is more than the game's two in three
                        near = near + 1 if clock - asked <= 150 else 0
                if op in ("capture_screenshot", "record_begin"):
                    shots += 1
                    self.assertLessEqual(clock - asked, capture.CLOCK_TOLERANCE_TICKS, step)
                    self.assertGreaterEqual(near, capture.SETTLE_FRAMES + 12, step)
        self.assertGreater(shots, 800)

    def test_large_door_sets_split_into_loadable_scripts(self):
        for preset in capture.PRESETS:
            for names, conditions in ((views.select("shops"), ["noon", "rain"]), (views.select("returns"), ["noon"]),
                                      (list(views.VIEWS), ["dawn", "noon"]), (["SJ-01-crown"], ["noon", "rain"])):
                parts = capture.split_batches(names, conditions, preset, set())
                self.assertEqual(sorted((v, c) for vs, cs in parts for c in cs for v in vs),
                                 sorted((v, c) for c in conditions for v in names))
                for vs, cs in parts:
                    self.assertLessEqual(len(capture.script_text(capture.script("XC-run-99", vs, cs, preset))),
                                         capture.MAX_SCRIPT_BYTES)
        self.assertEqual(capture.split_batches(list(views.VIEWS), ["dawn", "noon"], "epic", set()),
                         [(list(views.VIEWS), ["dawn"]), (list(views.VIEWS), ["noon"])])


if __name__ == "__main__":
    unittest.main()
