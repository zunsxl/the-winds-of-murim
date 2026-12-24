"""Follow the work in each court room from its table page to the placed FBX."""

from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("art", "dcc", "city", "ue_import")]
from build_shuangjin_interiors import ROOMS
from regions.shuangjin.d4 import court_rooms
from test_shuangjin_d4_approach import placed
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_sites import catalog, feet, mesh, placements, sj, surface, world


class RoomChecks(unittest.TestCase):
    """Compare the room recipe with its placement, mesh and support surfaces."""

    district = 4

    @classmethod
    def setUpClass(cls):
        cls.plan = placements(cls.district)
        cls.city = sj.load_layout()
        cls.ground = placed(cls.plan[f"Street_D{cls.district}"])
        cls.models = catalog()

    def check_placements(self, spaces, furnish):
        lots = {lot["id"]: lot for lot in self.city["Lots"]}
        ids = {s["id"] for s in spaces}
        apps = {a["spaceId"]: a["furniture"] for r in sj.read_table(ROOMS)
                for a in r["applications"] if a["spaceId"] in ids}
        for space in spaces:
            name = space["id"]
            owner = space["buildingId"]
            lot = lots[owner]
            built = furnish(space, lot, self.models)
            self.assertEqual(apps[name], built, name)
            self.assertTrue({"Primary", "Functional", "Incidental"} <= {o["layer"] for o in built})
            center = sj.transform_cm(space["anchorCm"], lot["centerCm"], lot["yawDeg"])
            angle = lot["yawDeg"]+space["yawDeg"]
            for item in built:
                key = name+"_"+item["id"]
                row = self.plan[key]
                self.assertEqual(row["spaceId"], name)
                self.assertEqual(row["ownerId"], owner)
                self.assertEqual(row["variant"], item["variant"], key)
                self.assertEqual(row["layer"], item["layer"], key)
                self.assertTrue(row["shelteredInterior"], key)
                self.assertEqual(row["materialClass"], "Dry", key)
                bearing = item["supportId"]
                self.assertEqual(row["supportId"], bearing if bearing == "Ground" else name+"_"+bearing)
                np.testing.assert_allclose(row["locationCm"], sj.transform_cm(item["offsetCm"], center, angle),
                                           rtol=0, atol=.001, err_msg=key)
                self.assertAlmostEqual((row["yawDeg"]-angle-item["yawDeg"]+180) % 360-180, 0, places=3)

    def check_mat(self, key, name):
        variant = f"SM_Trace_Wear_{name}"
        mat, = (p for p in self.plan.values() if p["variant"] == variant and p["ownerId"] == key)
        self.assertEqual(mat["spaceId"], key+"_Sp_01")
        self.assertFalse(mesh(variant).collision_hulls)
        self.assertLessEqual(self.models[variant]["spanCm"][2], 1)
        rim = feet(mat)
        for shape, faces in placed(self.plan[key]).items():
            with self.subTest(building=key, shape=shape):
                foot = np.maximum(surface(faces, rim, 5), surface(self.ground[shape], rim, 5))
                np.testing.assert_allclose(foot, rim[:, 2], atol=1, rtol=0)


class CourtRooms(RoomChecks):
    def test_recipe_room_page_and_district_placement_agree(self):
        spaces = [s for s in self.city["Spaces"] if s["buildingId"] in sj.COURT_LOTS]
        self.assertEqual(len(spaces), 11)
        self.check_placements(spaces, court_rooms.furnish)

    def test_tools_and_heat_belong_to_the_trade(self):
        # The printing, binding and shade-making rooms keep paper on open racks.
        trades = {
            65: (1, 2, 3, 4, 5, 6, 7), 66: (8, 9, 10, 11, 12, 13, 14),
            67: (15, 16, 17, 18), 68: (19, 20, 21, 22),
            69: (23, 24, 25, 26), 70: (27, 28, 29, 30, 31),
        }
        for n, models in trades.items():
            key = f"BLD_D4_{n:03d}"
            front = key+"_Sp_01"
            with self.subTest(building=key):
                uses = {o["variant"] for o in self.plan.values() if o["ownerId"] == key}
                for i in models:
                    self.assertIn(f"SM_Int_Atelier_{i:02d}", uses)
                kind = "HearthEmbers" if n in (68, 69) else "InteriorLamp"
                self.assertEqual(self.models[self.plan[front+"_Light"]["variant"]]["category"], kind)
                self.assertEqual(front+"_TradeLamp" in self.plan, n in (65, 66, 67, 69))

    def test_threshold_matting_has_no_collision_lip(self):
        for n, name in enumerate(range(39, 45), 65):
            self.check_mat(f"BLD_D4_{n:03d}", name)

    def test_rice_cakes_seat_in_the_hood_and_can_be_reached_from_both_sides(self):
        key = "BLD_D4_068"
        shop = self.plan[key]
        cakes = self.plan["CakeWindow_Rice"]
        self.assertEqual(cakes["supportId"], key)
        self.assertEqual(cakes["variant"], "SM_Int_Atelier_19")
        self.assertTrue(cakes["shelteredInterior"])
        shell = placed(shop)
        rim = feet(cakes)
        seat = surface(shell["visible"], rim, 5)
        np.testing.assert_allclose(seat, rim[:, 2], atol=.05, rtol=0)
        # Test the real tray on all sides. Missing a tray corner, clipping
        # the jamb or losing a clear standing place will break this check.
        self.assertFalse(_bvh_tris_intersect(shell["visible"], placed(cakes)["visible"]))
        foot = world([[220, -377, 0], [220, -163, 0]], shop)
        distance = np.linalg.norm(foot[:, None, :2]-rim[None, :, :2], axis=2)
        self.assertTrue(np.all(distance.min(axis=1) < 80))
        for shape, body in shell.items():
            with self.subTest(surface=shape):
                pad = surface(self.ground[shape], foot, 18)
                deck = surface(body, foot, 18)
                self.assertTrue(np.all(np.abs(np.maximum(pad, deck)-foot[:, 2]) <= 18))
                flip = (1, 1, -1)
                blocked = surface(body[:, ::-1]*flip, (foot+(0, 0, 107))*flip, 106)
                self.assertFalse(np.isfinite(blocked).any())
