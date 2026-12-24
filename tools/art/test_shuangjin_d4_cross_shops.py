"""Ground-floor merchandise, shelf bearings and turning space on Lantern Cross."""

from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("art", "dcc", "city", "ue_import")]
import build_shuangjin_interiors as interior
from regions.shuangjin.d4 import subzone_a
from test_shuangjin_d4_approach import placed
from test_shuangjin_d4_court_interiors import RoomChecks
from test_shuangjin_sites import feet, surface, world


# The first room is a shop even when the shell's generic purpose is a study.
# Keep its trade, covering, counter and work articles independent of the seed.
SHOPS = {
    3: ("SweetShop", 40, dict(Counter=37, Hawthorn=32, FruitTray=33, Shelves=34, Caramel=35)),
    39: ("LanternCraft", 40, dict(Counter=1, PinkLotus=41, EightRibs=2, Shelves=39, Frame=40)),
    53: ("SweetShop", 43, dict(Counter=37, GiftCase=36, Tasting=33, Shelves=34, Mould=21)),
    54: ("LanternCraft", 39, dict(Carp=38, Lotus=41, Hoops=40, Shelves=42, Frame=3)),
    56: ("NoodleHouse", 41, dict(Noodles=44, Shelves=43, Dough=45)),
}


class CrossShops(RoomChecks):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.specs = subzone_a.build_room_specs(cls.city)
        cls.lots = {lot["id"]: lot for lot in cls.city["Lots"]}
        cls.spaces = {s["id"]: s for s in cls.city["Spaces"]}

    def test_issued_shops_reach_the_staged_district(self):
        spaces = [self.spaces[f"BLD_D4_{n:03}_Sp_01"] for n in SHOPS]
        self.check_placements(spaces, lambda s, *args: self.specs[s["id"]](s, *args))
        for n, (trade, mat, goods) in SHOPS.items():
            key = f"BLD_D4_{n:03}"
            with self.subTest(building=key):
                self.assertEqual(self.lots[key]["use"], trade)
                self.check_mat(key, mat)
                for name, index in goods.items():
                    article = self.plan[f"{key}_Sp_01_{name}"]
                    self.assertEqual(article["variant"], f"SM_Int_Atelier_{index:02}", article["id"])

    def test_shelf_lamps_bear_on_the_made_to_measure_tops(self):
        for n in SHOPS:
            key = f"BLD_D4_{n:03}_Sp_01"
            shelf, lamp = self.plan[key+"_Shelves"], self.plan[key+"_ShelfLamp"]
            self.assertEqual(lamp["supportId"], shelf["id"])
            rim = feet(lamp)
            top = surface(placed(shelf)["visible"], rim, 5)
            np.testing.assert_allclose(top, rim[:, 2], atol=.2, rtol=0, err_msg=key)

    def test_deep_bays_leave_a_level_two_metre_turn(self):
        # The last 200 cm before the stair apron must connect to the aisle.
        # Include the assembly lamps and use the final world transforms.
        for n in (3, 54):
            key = f"BLD_D4_{n:03}"
            shop = self.plan[key]
            inverse = dict(locationCm=(0, 0, 0), yawDeg=-shop["yawDeg"])
            for item in self.plan.values():
                if item["spaceId"] != key+"_Sp_01":
                    continue
                for kind, faces in placed(item).items():
                    local = world(faces-shop["locationCm"], inverse)
                    lo, hi = local.min(axis=1), local.max(axis=1)
                    blocks = ((hi > (-236, 118, 1)) & (lo < (100, 318, 214))).all(axis=1)
                    self.assertFalse(blocks.any(), (item["id"], kind))

    def test_only_low_benches_fit_under_these_two_flights(self):
        for n in (3, 54):
            owner = f"BLD_D4_{n:03}"
            key = owner+"_Sp_01"
            space, lot = self.spaces[key], self.lots[owner]
            recipe = self.specs[key](space, lot, self.models)
            interior.validate(recipe, space, self.models, lot)
            bench = next(row for row in recipe if row["id"] == "WorkBench")
            for offset in ((-195, -180, 0), (-195, -191, 60)):
                shifted = [dict(row, offsetCm=offset) if row is bench else row for row in recipe]
                with self.assertRaisesRegex(ValueError, "WorkBench: stair or swing exclusion"):
                    interior.validate(shifted, space, self.models, lot)
        # 007 shares the kit but keeps its earlier full stair reservation.
        old = "BLD_D4_007"
        box = interior.envelope(bench, self.models)
        keepouts = interior.exclusion_boxes(self.spaces[old+"_Sp_01"], self.lots[old])
        self.assertTrue(any(interior.overlaps(box, b) for b in keepouts))
