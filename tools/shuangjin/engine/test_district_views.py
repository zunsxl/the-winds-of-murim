"""Offline checks against the delivered survey, rooms, doors and furnishings."""
import json
import math
import unittest

from tools.shuangjin.common.frame import ROOT, STAGE, load_city, lot_to_plan, plan
from tools.shuangjin.engine import capture, traversal, views
from tools.shuangjin.engine.district_views import (
    DISTRICT_DOOR_IDS, DISTRICT_OPEN_DOORS, DISTRICT_PAIRS, DISTRICT_VIEWS, DISTRICT_WORK_VIEWS,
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
                    dx, dy, dz = door["locationCm"]
                    self.assertLess(math.hypot(x - dx, y - dy), reach)
                    self.assertAlmostEqual(z, dz + 160, delta=.51)
                    self.assertEqual(pitch, 0)
                    self.assertAlmostEqual((yaw - door["yawDeg"]) % 360, 180, delta=.01)
                    radians = math.radians(yaw)
                    self.assertLess(math.dist((x + 115 * math.cos(radians), y + 115 * math.sin(radians)), (dx, dy)), 1)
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


if __name__ == "__main__":
    unittest.main()
