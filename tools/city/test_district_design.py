"""The settled-design check must fail closed on every gap that reached the D3 build."""

import copy
import math
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import district_design as dd
import district_review as review
import object_library
import render_design
import shuangjin_common as sj

LAYOUT = sj.load_layout(dd.ROOT)
CATALOG = sj.load_catalog(dd.ROOT)
SIZES = object_library.load(dd.ROOT)
LOTS = {r["id"]: r for r in LAYOUT["Lots"]}
SPACES = {r["id"]: r for r in LAYOUT["Spaces"]}
KEY = "BLD_D6_007_Sp_01"  # one-storey shop behind a closed door


def piece(name, obj, mount, *at, yaw=0):
    return dict(id=name, object=obj, mount=mount, at=list(at), yaw=yaw)


def shop():
    """A small stocked shop: rear counter, a work table each side of the walk, shelves and a hanging lamp."""
    return dict(items=[
        piece("Rear", "SM_Int_Furniture_29", "floor", 0, 207),
        piece("Kettle", "SM_Int_Decor_13", "on:Rear", 0, 0),
        piece("East", "SM_Int_Furniture_31", "floor", 182, -40, yaw=-90),
        piece("West", "SM_Int_Furniture_31", "floor", -182, -40, yaw=90),
        piece("Shelf", "SM_Int_Furniture_10", "floor", 243, 110, yaw=-90),
        piece("Chest", "SM_Trade_Freight_14", "floor", -236, 110, yaw=90),
        piece("Lamp", "SM_Light_StreetLantern_02", "hang", 0, 60, 332),
    ])


def problems(room, key=KEY):
    return dd.check_room(key, room, SPACES[key], LOTS[SPACES[key]["buildingId"]], SIZES)


class Shops(unittest.TestCase):
    def test_stocked_shop_is_only_short_of_floor_cover(self):
        bad, facts = problems(shop())
        self.assertTrue(all("bare" in b for b in bad), bad)
        self.assertGreaterEqual(facts["large"], 4)

    def test_released_shops_score_as_bare_as_reviewers_said(self):
        rows = [r for r in sj.read_table(dd.ROOT / "Staging/City/Placement_D6.json") if r["spaceId"] == "BLD_D6_021_Sp_01"]
        space, lot = SPACES["BLD_D6_021_Sp_01"], LOTS["BLD_D6_021"]
        placed = {}
        for r in rows:
            c, (x, y, z) = CATALOG[r["variant"]], r["offsetCm"]
            z -= c["spanCm"][2] if c.get("pivot") == "Suspension" else 0
            placed[r["id"]] = dict(box=dd.box(x, y, c["spanCm"], r["yawDeg"] - lot["yawDeg"], z))
        _, flight = dd.keep_clear(space, lot)
        self.assertGreater(dd.bare_view(space, lot, placed, flight), 0.7)

    def test_each_fault_is_named(self):
        cases = {
            "blocks the walk": piece("X", "SM_Trade_Freight_01", "floor", 0, 0),
            "outside the room": piece("X", "SM_Trade_Freight_01", "floor", 262, -100),
            "overlaps East": piece("X", "SM_Trade_Freight_01", "floor", 190, -40),
            "overhangs Rear": piece("X", "SM_Int_Decor_13", "on:Rear", 60, 0),
            "not against a wall": piece("X", "SM_Trade_Sign_05", "wall", 0, 0, 200),
        }
        for expected, extra in cases.items():
            room = shop()
            room["items"].append(extra)
            self.assertTrue(any(expected in b for b in problems(room)[0]), expected)
        room = shop()
        room["items"].append(piece("X", "SM_Made_Up", "floor", 0, 0))
        self.assertIn("unknown objects SM_Made_Up", problems(room)[0][0])

    def test_empty_shop_fails_every_way(self):
        text = " ".join(problems(dict(items=[]))[0])
        for part in ("floor-standing", "two walls", "overhead", "at the back", "bare from the doorway"):
            self.assertIn(part, text)

    def test_stairs_limit_height_from_the_correct_end(self):
        """Narrow houses climb toward the street, wide ones toward the back."""
        for key, tall in (("BLD_D6_009_Sp_01", -200), ("BLD_D6_018_Sp_01", 120)):
            _, flight = dd.keep_clear(SPACES[key], LOTS[key[:10]])
            x = (flight["x0"] + flight["x1"]) / 2
            here = dd.soffit(flight, dd.box(x, tall, (50, 50, 90), 0))
            other = dd.soffit(flight, dd.box(x, (flight["low"] * 3 + flight["high"]) / 4, (50, 50, 90), 0))
            self.assertGreater(here, 150)
            self.assertLess(other, 90)


class Words(unittest.TestCase):
    def test_copied_stories_and_filler(self):
        same = "Central aisle stays swept clean; shavings gather at plinth joints"
        rows = {"a": same, "b": same + " BLD_D6_004", "c": "Oil darkens the bench beside the door"}
        self.assertEqual(dd.copied(rows), [("a", "b")])
        bad = []
        dd.settled("Dress the yard as needed", "yard", bad)
        dd.settled("", "gate", bad)
        self.assertEqual(len(bad), 2)


class Outdoors(unittest.TestCase):
    def place(self, m, side):
        line = next(r["pointsCm"] for r in LAYOUT["Links"] if r["id"] == "LNK_D6_EastRidgeVillage")
        a, b = line[0], line[1]
        n = math.dist(a[:2], b[:2])
        u = ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
        return dict(centerCm=[a[0] + u[0] * m - u[1] * side, a[1] + u[1] * m + u[0] * side, a[2]], yawDeg=0,
                    items=[dict(object="SM_Trade_Freight_01", at=[0, 0, 0], yaw=0)])

    def test_lane_and_buildings_stay_clear(self):
        routes = {"LNK_D6_EastRidgeVillage"}
        self.assertTrue(any("lane" in b for b in dd.check_place("X", self.place(2600, 0), SIZES, LAYOUT, routes)))
        inside = dict(self.place(0, 0), centerCm=LOTS["BLD_D6_003"]["centerCm"])
        self.assertTrue(any("BLD_D6_003" in b for b in dd.check_place("X", inside, SIZES, LAYOUT, routes)))

    def test_eaves_count_as_part_of_a_building(self):
        a = dd.corners((0, 0), 0, (900, 800))
        self.assertTrue(dd.polygons_hit(a, dd.corners((850, 0), 0, (900, 800))))
        self.assertFalse(dd.polygons_hit(a, dd.corners((1000, 0), 0, (900, 800))))


class Ground(unittest.TestCase):
    """A height recorded only at the centre hid drops of 1.6 m under buildings and 3.3 m under walls."""

    def setUp(self):
        self.survey = review.audit("D6")
        self.plan = review.template(self.survey)
        self.plan["zones"] = dict(Z1={})
        self.design = dd.template(self.plan, self.survey)
        self.design["rooms"] = {}
        self.design["places"]["CONN_D6_999"] = dict(design="SM_Conn_CourtyardWall_09", centerCm=[-30000, 30000, 100], yawDeg=0)

    def found(self, **foot):
        if foot:
            self.design["footings"]["CONN_D6_999"] = foot
        bad, _ = dd.check(self.design, self.plan, self.survey, layout=LAYOUT, catalog=CATALOG, previews=False)
        return [b for b in bad if "CONN_D6_999" in b]

    def test_footing_is_required_and_must_explain_uneven_ground(self):
        self.assertIn("record the measured ground", self.found()[0])
        pad = [720, 141]
        self.assertEqual(self.found(groundCm=[100, 110, 95, 90, 100], padCm=pad), [])
        self.assertIn("missing decision", self.found(groundCm=[100, 190, 95, 90, 100], padCm=pad)[0])
        text = "Step the wall foot in three dressed courses to follow the slope"
        self.assertEqual(self.found(groundCm=[100, 190, 95, 90, 100], padCm=pad, finish=text), [])
        self.assertIn("find better ground", self.found(groundCm=[100, 430, 95, 90, 100], padCm=pad, finish=text)[0])

    def test_plants_keep_out_of_streets_and_buildings(self):
        road = next(r["pointsCm"] for r in LAYOUT["Links"] if r["id"] == "LNK_D6_EastRidgeVillage")[0]
        house = LOTS["BLD_D6_003"]["centerCm"]
        self.design["planting"]["PLANT_X"] = dict(centerCm=road, reads="Pines crowding the bank behind the first houses",
                                                  points=[["Tree_Pine_01", road[0], road[1], 0], ["Tree_Pine_01", house[0], house[1], 0]])
        bad, _ = dd.check(self.design, self.plan, self.survey, layout=LAYOUT, catalog=CATALOG, previews=False)
        text = "\n".join(bad)
        self.assertIn("stands in a street", text)
        self.assertIn("grows through a structure", text)


class WholePlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.survey = review.audit("D6")
        cls.plan = review.template(cls.survey)
        for key in cls.plan["protection"]:
            cls.plan["protection"][key] = "open"
        for key in cls.plan["land"]:
            cls.plan["land"][key] = "underdeveloped"
        for n, key in enumerate(cls.plan["routes"]):
            cls.plan["routes"][key] = "Z1" if n % 2 else "Z2"
        cls.plan["zones"] = dict(Z1={}, Z2={})

    def test_blank_design_lists_every_kind_of_gap(self):
        design = dd.template(self.plan, self.survey)
        # D6 has no native ground-floor retail rooms. Exercise an explicit conversion too.
        design["rooms"][KEY].update(profile="retail", purpose="MerchantShop")
        bad, _ = dd.check(design, self.plan, self.survey, layout=LAYOUT, catalog=CATALOG)
        text = "\n".join(bad)
        for part in ("shop sign", "view: missing decision", "left: covers 0.0", "name the fix",
                     "three kinds of life", "After-previews are missing", "bare from the doorway"):
            self.assertIn(part, text)
        self.assertGreater(len(bad), 200)

    def test_nonretail_room_keeps_access_and_role_checks_without_shop_rules(self):
        design = dd.template(self.plan, self.survey)
        room = design["rooms"][KEY]
        room.update(profile="workshop", purpose="Workshop")
        room["items"] = [piece("bench", "SM_Trade_Freight_01", "floor", 0, 0)]
        room["roles"] = dict(workstation="bench", materials="bench")
        bad, _ = dd.check(design, self.plan, self.survey, layout=LAYOUT, catalog=CATALOG, previews=False)
        findings = " ".join(msg for msg in bad if msg.startswith(KEY))
        self.assertIn("distinct placed items", findings)
        self.assertIn("blocks the walk", findings)
        self.assertIn("change of use", findings)
        self.assertNotIn("shop sign", findings)
        self.assertNotIn("bare from the doorway", findings)

    def test_missing_upper_room_is_reported(self):
        design = dd.template(self.plan, self.survey)
        key = next(iter(design["upperRooms"]))
        del design["upperRooms"][key]
        bad, _ = dd.check(design, self.plan, self.survey, layout=LAYOUT, catalog=CATALOG, previews=False)
        self.assertIn(key + ": no room layout", bad)

    def test_new_building_needs_story_and_protection(self):
        design = dd.template(self.plan, self.survey)
        design["newLots"]["BLD_D6_099"] = dict(design="SM_Kit_D6_02", centerCm=[0, 0, 0], yawDeg=0, use="IncenseShop",
                                                apertureKind="OpenStorefront", streetLinkId="LNK_D6_EastRidgeVillage")
        bad, _ = dd.check(design, self.plan, self.survey, layout=LAYOUT, catalog=CATALOG)
        self.assertIn("BLD_D6_099: new building missing from protection as open", bad)
        self.assertIn("BLD_D6_099: new building has no story in the plan file", bad)

    def test_plan_gate_requires_the_design_from_schema_three(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "v9.9.9-district.json"
            plan = dict(self.plan, design="v9.9.9-design.json")
            with self.assertRaisesRegex(ValueError, "Missing settled design"):
                review.check_design(plan, path, self.survey)
            review.save(path.with_name(plan["design"]), dd.template(plan, self.survey))
            with self.assertRaisesRegex(ValueError, "undecided or unworkable"):
                review.check_design(plan, path, self.survey)
            with self.assertRaisesRegex(ValueError, "schema 3"):
                review.check_design(dict(plan, schemaVersion=2), path, self.survey)

    def test_added_buildings_do_not_trip_the_baseline_after_they_are_built(self):
        built = copy.deepcopy(self.survey)
        lot = dict(built["entities"]["lots"][0], id="BLD_D6_099")
        built["entities"]["lots"].append(lot)
        self.assertNotEqual(review.baseline_lots(self.plan, built), self.plan["original"])
        self.assertEqual(review.baseline_lots(self.plan, built, {"BLD_D6_099": {}}), self.plan["original"])


class Previews(unittest.TestCase):
    def test_fingerprint_tracks_only_what_a_view_can_see(self):
        view = dict(id="door_X", eye=[0, 0, 160], yaw=0, pitch=0, must=[])
        near = dict(id="a", owner="o", size=[1, 1, 1], kind="floor", at=[100, 0, 0], yaw=0, inside=True)
        far = dict(near, id="b", at=[90000, 0, 0])
        base = dict(ground={}, water=0, size=[1, 1], samples=1)
        first = render_design.view_key(view, [near, far], base)
        self.assertEqual(first, render_design.view_key(view, [near, dict(far, yaw=9)], base))
        self.assertNotEqual(first, render_design.view_key(view, [dict(near, yaw=9), far], base))

    def test_unreadable_planting_file_does_not_stop_the_preview(self):
        with tempfile.TemporaryDirectory() as temp:
            broken = Path(temp) / "Sites.json"
            broken.write_text("{}", encoding="utf-8")
            design = dict(newLots={}, places={})
            for source in (broken, Path(temp) / "missing.json"):
                self.assertEqual(render_design.planting(design, dd.ROOT, source), [])

    def test_camera_and_activity_edits_invalidate_proof_but_ticket_assignment_does_not(self):
        design = dict(activities={"Z1": {"capacity": 3}})
        plan = dict(referenceViews=[dict(id="counter", yawDeg=10)], tickets={})
        proof = dd.proof_digest(design, plan)
        plan["tickets"]["craft"] = ["ARCH-001"]
        self.assertEqual(proof, dd.proof_digest(design, plan))
        design["activities"]["Z1"]["capacity"] = 4
        self.assertNotEqual(proof, dd.proof_digest(design, plan))
        design["activities"]["Z1"]["capacity"] = 3
        plan["referenceViews"][0]["yawDeg"] = 30
        self.assertNotEqual(proof, dd.proof_digest(design, plan))

    def test_design_edit_makes_previews_stale(self):
        a = dict(area="D6", rooms={}, previews=dict(designSha256="x"))
        self.assertEqual(dd.digest(a), dd.digest(dict(a, previews={})))
        self.assertNotEqual(dd.digest(a), dd.digest(dict(a, rooms={"r": 1})))


if __name__ == "__main__":
    unittest.main()
