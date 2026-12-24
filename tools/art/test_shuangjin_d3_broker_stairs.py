"""Check the staged D3 broker flights, work counters and guild windows."""

from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / name) for name in ("art", "dcc", "city", "ue_import")]
import build_shuangjin_interiors as rooms
import regions.shuangjin as zones
from test_shuangjin_d4_approach import placed
from test_shuangjin_d4_court_interiors import RoomChecks
from test_shuangjin_sites import feet, landscape, surface, terrain, world


# Number, counter, cabinet (placement, design) and runner. The counters
# share a bearing height but each trade has its own opening and stock.
OFFICES = {
    3:  (24, "ArchiveShelf", 30, 45),
    7:  (25, "TeaCargoRack", 31, 46),
    44: (26, "Shelves", 32, 47),
    46: (27, "RearShelf", 33, 48),
    41: (28, "ScrollRack", 34, 49),
    52: (29, "Shelves", 35, 50),
}
PREVIOUS_BENCHES = {3: (-202, 232), 7: (-192, 224), 44: (-192, 224), 46: (-206, 224)}


class BrokerOffices(RoomChecks):
    district = 3

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.lots = {lot["id"]: lot for lot in cls.city["Lots"]}
        cls.spaces = {s["id"]: s for s in cls.city["Spaces"]}
        cls.specs = zones.collect_room_specs(cls.city)

    def test_counter_cabinet_and_runner_reach_the_right_room(self):
        spaces = [self.spaces[f"BLD_D3_{n:03}_Sp_01"] for n in OFFICES]
        self.check_placements(spaces, lambda s, *args: self.specs[s["id"]](s, *args))
        for n, (counter, name, shelf, mat) in OFFICES.items():
            key = f"BLD_D3_{n:03}"
            with self.subTest(office=key):
                self.check_mat(key, mat)
                for article, index in (("Counter", counter), (name, shelf)):
                    piece = self.plan[f"{key}_Sp_01_{article}"]
                    self.assertEqual(piece["variant"], f"SM_Int_Registry_{index}")
                    self.assertIn("collision", placed(piece))

    def test_every_article_rests_on_the_new_counter_or_moved_bench(self):
        for n in OFFICES:
            for name in ("Counter", "WorkBench"):
                key = f"BLD_D3_{n:03}_Sp_01_{name}"
                top = placed(self.plan[key])["visible"]
                stock = [p for p in self.plan.values() if p["supportId"] == key]
                self.assertTrue(stock, key)
                for item in stock:
                    rim = feet(item)
                    np.testing.assert_allclose(surface(top, rim, 5), rim[:, 2],
                                               atol=.2, rtol=0, err_msg=item["id"])

    def test_street_and_entry_have_a_two_metre_walk(self):
        height = terrain()
        for n in OFFICES:
            key = f"BLD_D3_{n:03}"
            shop = self.plan[key]
            depth = self.lots[key]["footprintCm"][2][1]
            x, y = np.meshgrid(np.arange(-100, 101, 10), np.arange(-240, 116, 4)-depth)
            points = world(np.c_[x.ravel(), y.ravel(), np.zeros(x.size)], shop)
            lo, hi = points[:, :2].min(axis=0), points[:, :2].max(axis=0)
            shell, front = placed(shop), placed(self.plan[key+"_Front"])
            for kind, street in self.ground.items():
                with self.subTest(office=key, shape=kind):
                    near = ((street[:, :, :2].min(axis=1) <= hi) &
                            (street[:, :, :2].max(axis=1) >= lo)).all(axis=1)
                    faces = np.vstack((street[near], shell[kind], front[kind]))
                    paving = surface(faces, points, 60)
                    # There is bare ground above the street and below the
                    # sill on some routes. Check both possible H16 diagonals.
                    for earth in landscape(height, points):
                        floor = np.maximum(paving, earth)
                        self.assertLessEqual(np.abs(floor-points[:, 2]).max(), 18.01)
                        strip = floor.reshape(x.shape)
                        for axis in (0, 1):
                            self.assertLessEqual(np.abs(np.diff(strip, axis=axis)).max(), 18.01)

    def test_visible_and_colliding_geometry_leave_the_lower_turn_open(self):
        for n in PREVIOUS_BENCHES:
            key = f"BLD_D3_{n:03}"
            shop = self.plan[key]
            half, depth = self.lots[key]["footprintCm"][2]
            inverse = dict(locationCm=(0, 0, 0), yawDeg=-shop["yawDeg"])
            # A 90 cm aisle centred 35 cm to the right of the doorway
            # connects to the full 200 cm turn at the back. Floor weaves
            # and shallow seams occupy less than the first centimetre.
            corridors = [(-10, -depth+32, 80, 232), (-half+28, 116, 80, 316)]
            for item in self.plan.values():
                if item["id"] != key and item["spaceId"] != key+"_Sp_01":
                    continue
                for kind, faces in placed(item).items():
                    local = world(faces-shop["locationCm"], inverse)
                    lo, hi = local.min(axis=1), local.max(axis=1)
                    for left, front, right, back in corridors:
                        hit = ((hi > (left, front, 1)) & (lo < (right, back, 214))).all(axis=1)
                        self.assertFalse(hit.any(), (item["id"], kind, front))

    def test_the_turn_leads_to_twenty_walkable_treads(self):
        for n in PREVIOUS_BENCHES:
            key = f"BLD_D3_{n:03}"
            shop = self.plan[key]
            middle = -self.lots[key]["footprintCm"][2][0]+128
            dx, rank = np.meshgrid(np.arange(-100, 101, 10), np.arange(20))
            y = 104-(rank+.5)*19
            feet_at = np.c_[middle+dx.ravel(), y.ravel(), (rank.ravel()+1)*18]
            points = world(feet_at, shop)
            for kind, faces in placed(shop).items():
                with self.subTest(office=key, shape=kind):
                    floor = surface(faces, points, 10)
                    # The raised outer cheeks are just above each board.
                    np.testing.assert_allclose(floor, points[:, 2], rtol=0, atol=3)
                    rises = np.diff(floor.reshape(rank.shape), axis=0)
                    np.testing.assert_allclose(rises, 18, rtol=0, atol=.01)
                    head = points.copy()
                    head[:, 2] = floor+160
                    flip = (1, 1, -1)
                    obstruction = surface(faces[:, ::-1]*flip, head*flip, 159.99)
                    self.assertFalse(np.isfinite(obstruction).any())

    def test_a_bench_cannot_return_to_the_stair_or_enter_the_soffit(self):
        for n, old in PREVIOUS_BENCHES.items():
            key = f"BLD_D3_{n:03}"
            room = self.spaces[key+"_Sp_01"]
            lot = self.lots[key]
            recipe = self.specs[room["id"]](room, lot, self.models)
            rooms.validate(recipe, room, self.models, lot)
            bench = next(row for row in recipe if row["id"] == "WorkBench")
            for pivot in ((*old, 0), (*bench["offsetCm"][:2], 70)):
                trial = [dict(r, offsetCm=pivot) if r is bench else r for r in recipe]
                with self.subTest(office=key, pivot=pivot):
                    with self.assertRaisesRegex(ValueError, "WorkBench: stair or swing exclusion"):
                        rooms.validate(trial, room, self.models, lot)
