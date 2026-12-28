"""Check the Crossings interior lighting against the staged survey and furniture."""
from collections import defaultdict
import json
import math
from types import SimpleNamespace
import unittest

from tools.shuangjin.common import frame
from tools.shuangjin.dressing import footing, interior_lights, kit, lampfit, passage_lamps, shells, warehouse_lamps


def staged(name):
    return json.loads((frame.STAGE / "Placements" / f"{name}.json").read_text(encoding="utf-8"))


def flame(prop):
    """Authored wick in world centimetres, before clearance or leak fitting."""
    x, y, z = kit.REG[prop["mesh"].removeprefix("SM_")]["meta"]["light"]
    offset = footing.rotation(SimpleNamespace(**prop)).apply([x, -y, z])
    return prop["at"] + offset * 100 * prop.get("scale", 1)


class InteriorLights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lots = {lot["id"]: lot for lot in frame.load_city()["lots"]}
        cls.rooms = {r["id"]: r for lot in shells.published().values() for r in lot["rooms"]}
        cls.occupied = set(staged("occupied")["lots"])
        cls.existing = staged("lights_dressing")["rows"] + staged("lights_landmarks")["rows"]
        cls.served = lampfit.shares(cls.existing)
        cls.rows = staged("lights_interiors")["rows"]
        cls.tasks = [r for r in cls.rows if "fixture" in r]

    def test_generator_reproduces_both_staged_tables_in_order(self):
        meshes, lights = interior_lights.compose()
        for name, rows in (("rooms_lanterns", meshes), ("lights_interiors", lights)):
            table = staged(name)
            self.assertEqual((table["schemaVersion"], table["table"]), (1, name))
            self.assertEqual(len(rows), len(table["rows"]), name)
            for i, (actual, expected) in enumerate(zip(rows, table["rows"])):
                self.assertEqual(actual, expected, f"{name}[{i}]")

    def test_day_and_night_reach_all_six_districts(self):
        districts = {f"D{i}" for i in range(1, 7)}
        windows = [r for r in self.rows if r["kind"] == "Window"]
        self.assertEqual({r["owner"][:2] for r in windows}, districts)
        self.assertGreater(min(r["kelvin"] for r in windows),
                           max(r["kelvin"] for r in self.rows if r["kind"] != "Window"))
        # D1's den and tally room already have lamps. The open wharf sheds need none.
        shares = lampfit.shares(self.tasks)
        self.assertEqual({room[:2] for room, share in (self.served | shares).items() if share > 0}, districts)
        for row in self.tasks:
            self.assertGreater(shares[row["room"]], 0, row)
        self.assertTrue(any(r["owner"] not in self.occupied for r in windows))
        for row in self.rows:
            with self.subTest(owner=row["owner"], at=row["at"]):
                self.assertNotEqual(self.lots[row["owner"]]["family"], "shed")
                self.assertGreater(row["radius"], 0)
                self.assertGreater(row["diffuse"] if "diffuse" in row else row["lumens"], 0)
                if row["kind"] == "Window":
                    self.assertFalse(row["shadow"])
                    self.assertIn("cone", row)
                else:
                    self.assertIn(row["kind"], ("Room", "Hearth"))
                    self.assertIn(row["owner"], self.occupied)

    def test_existing_shopfronts_and_halls_keep_their_light(self):
        protected = {rid for rid in self.served if self.rooms[rid]["purpose"] in ("shop", "hall", "tea")}
        self.assertLessEqual({"D2-04_R2", "D4-01_Entry", "D4-02_Training"}, protected)
        for row in self.rows:
            room = lampfit.room_of(self.lots[row["owner"]], row)[0]
            self.assertNotIn(room["id"], protected, row)
            if "room" in row:
                self.assertEqual(room["id"], row["room"], row)
                self.assertFalse(lampfit.outdoors(room) or room.get("openAir"), row)

    def test_one_pool_per_unserved_occupied_room_with_a_practical(self):
        fixtures = defaultdict(list)
        for prop in staged("rooms_lanterns")["rows"]:
            if prop["role"] == "bedside":
                fixtures[prop["room"]].append(prop)
        for district in range(1, 7):
            for prop in staged(f"rooms_dressing_D{district}")["rows"]:
                name = prop["mesh"].removeprefix("SM_")
                if name not in interior_lights.SOURCES or prop["owner"] not in self.occupied:
                    continue
                room = self.rooms[prop["room"]]
                if room["id"] in self.served or lampfit.outdoors(room) or room.get("openAir"):
                    continue
                if self.lots[prop["owner"]]["family"] != "shed":
                    fixtures[room["id"]].append(prop)
        self.assertCountEqual([row["room"] for row in self.tasks], fixtures.keys())
        self.assertEqual({row["kind"] for row in self.tasks}, {"Room", "Hearth"})
        for row in self.tasks:
            with self.subTest(room=row["room"]):
                name = row["fixture"]
                matches = [p for p in fixtures[row["room"]]
                           if p["owner"] == row["owner"] and p["mesh"] == f"SM_{name}"]
                self.assertTrue(matches, row)
                # Allow dish clearance, the 40 cm fit and one millimetre of rounding.
                forward, lift = interior_lights.SOURCES[name][-2:]
                distance = min(math.dist(flame(prop), row["at"]) for prop in matches)
                self.assertLessEqual(distance, 100 * math.hypot(forward, lift) + 40.1)
                self.assertFalse(row["shadow"])
                for surface, leak in lampfit.leaks(row).items():
                    self.assertLessEqual(leak, lampfit.MORE.get(surface, lampfit.LIMIT), surface)

    def test_bracket_mounts_and_spill_survive_composition_together(self):
        # The landmark tests measure each mount and its pool against the actual mesh.
        stairs, warehouse = warehouse_lamps.placements()
        passages, lamps = passage_lamps.placements()
        self.assertCountEqual([r for r in staged("rooms_lanterns")["rows"] if r["mesh"] == "SM_Lantern_Bracket"],
                              stairs + passages)
        expected = [r for r in warehouse + lamps if r["kind"] == "Room"]
        actual = [r for r in self.rows if r["kind"] != "Window" and "fixture" not in r]
        self.assertCountEqual(actual, expected)

    def test_bedside_dishes_rest_on_closed_chests_in_occupied_sleeping_rooms(self):
        bedsides = [p for p in staged("rooms_lanterns")["rows"] if p["role"] == "bedside"]
        self.assertIn("D5-42_R6", {p["room"] for p in bedsides})
        for prop in bedsides:
            self.assertEqual(self.rooms[prop["room"]]["purpose"], "sleep")
            self.assertIn(prop["owner"], self.occupied)
            self.assertEqual(prop["mesh"], "SM_Lamp_Oil")
            supports = staged("rooms_dressing_" + prop["owner"][:2])["rows"]
            chest, = [p for p in supports if p["room"] == prop["room"] and p["mesh"] in interior_lights.LIDS
                      and math.dist(p["at"][:2], prop["at"][:2]) < 8]
            vertices, _ = footing.geometry(frame.STAGE / f"Meshes/Furniture/{chest['mesh']}.fbx")
            self.assertAlmostEqual(prop["at"][2] - chest["at"][2], 100 * vertices[:, 2].max(), delta=.2)

    def test_shadow_nominations_fit_before_the_assembler_ranks_them(self):
        rows = self.existing + staged("lights_infra")["rows"] + self.rows
        self.assertLessEqual(sum(row["shadow"] for row in rows), 32)
