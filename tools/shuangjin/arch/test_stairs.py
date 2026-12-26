"""Fast regressions for the two rise failures found in the ordinary shells."""
import json
import unittest

import numpy as np

from tools.shuangjin.arch import check_stairs, joinery
from tools.shuangjin.arch.geo import Fast, rz
from tools.shuangjin.arch.houses import ROT, House, context
from tools.shuangjin.common import frame


class StairTests(unittest.TestCase):
    def test_worn_timber_reaches_highest_board(self):
        mesh = Fast("test", 1)
        run = joinery.stair(mesh, 0, 0, 0, 4)
        self.assertAlmostEqual(run, 5.72)
        faces = np.asarray([f for f, slot in zip(mesh.faces, mesh.fmat)
                            if len(f) == 4 and mesh.slots[slot] == "Timber_Worn"])
        steps = check_stairs.profile(np.vstack(mesh.v)[faces], .28)
        self.assertEqual(len(steps), 22)
        self.assertLessEqual(check_stairs.measure(steps, 0, 4.004), .18)
        # The old final tread had a full centimetre of wear below its centre.
        steps[-1][1][3, 1] = 4 * 22 / 23 - .010
        with self.assertRaisesRegex(ValueError, "rise"):
            check_stairs.measure(steps, 0, 4.004)

    def test_single_stone_step_boundary(self):
        self.assertEqual(joinery.stone_risers(.180, .17), 1)
        self.assertEqual(joinery.stone_risers(.181, .17), 2)

    def test_open_step_does_not_count_as_supported(self):
        mesh = Fast("test", 1)
        joinery.stone_steps(mesh, 0, 0, 0, -.45, 2, cheeks=False)
        faces = np.vstack(mesh.v)[np.asarray([f for f in mesh.faces if len(f) == 4])]
        open_steps = faces[np.ptp(faces[:, :, 2], axis=1) != 0]
        with self.assertRaisesRegex(ValueError, "solid bases"):
            check_stairs.check_support(open_steps, 2, {}, np.eye(3))

    def test_downhill_end_of_civic_porch(self):
        lot = next(q for q in frame.load_city()["lots"] if q["id"] == "D3-47")
        house = House(lot)
        x, y, width = .54, -house.D / 2 - .05, 2.68
        foot, base, going, reserved = house.front_flight(x, y, width)
        count = joinery.stone_risers(-foot, .17)
        self.assertEqual(count, 5)
        self.assertLess((count - 1) * going, reserved)
        self.assertLess(base, foot)
        for dx in np.linspace(-width / 2, width / 2, 13):
            grade = house.ground(x + dx, y - (count - 1) * going - .15)
            self.assertLessEqual(foot * (count - 1) / count - grade, .18)


    def test_stair_openings_stay_in_their_rooms(self):
        # D3-47's shallow recess and D5-01's kitchen both overlap the stair
        # along its run. The flight itself is on the other side of the house.
        city = frame.load_city()
        neighbours = context(city)
        for lot_id, side_room in (("D3-47", "D3-47_R4"), ("D5-01", "D5-01_R6")):
            with self.subTest(lot=lot_id):
                lot = next(q for q in city["lots"] if q["id"] == lot_id)
                joined, canopy = neighbours[lot_id]
                house = House(lot, canopy, joined)
                house.build()
                rooms = house.rooms_out["rooms"]
                room = next(q for q in rooms if q["id"] == side_room)
                self.assertNotIn("stair", {o["kind"] for o in room["openings"]})
                self.assertIn("open", {o["kind"] for o in room["openings"]})
                self.assertEqual({r["storey"] for r in rooms for o in r["openings"]
                                  if o["kind"] == "stair"}, {0, 1})

    def test_published_stairs_have_local_keepouts_and_both_floors(self):
        path = frame.STAGE / "Placements/rooms_houses.json"
        for lot in json.loads(path.read_text(encoding="utf-8"))["lots"]:
            served = set()
            for room in lot["rooms"]:
                for opening in room["openings"]:
                    if opening["kind"] != "stair":
                        continue
                    served.add(room["storey"])
                    x0, y0, x1, y1 = room["rect"]
                    a, b, c, d = opening["keepout"]
                    self.assertTrue(x0 <= a < c <= x1 and y0 <= b < d <= y1, room["id"])
            self.assertEqual(served, {0, 1} if lot["stairs"] else set(), lot["lot"])

    def walk(self, lot_id, extra=None):
        city = frame.load_city()
        joined, canopy = context(city)[lot_id]
        house = House(next(q for q in city["lots"] if q["id"] == lot_id), canopy, joined)
        mesh = house.build()
        turn = rz(ROT[house.door_side]).round()
        ends = np.cumsum([len(f) for f in mesh.faces]) - 1
        tri = check_stairs.triangles(np.vstack(mesh.v) @ turn, np.concatenate([np.asarray(f) for f in mesh.faces]), ends)
        if extra:
            tri = np.concatenate([tri, extra(house)])
        return house, check_stairs.access(tri, house.rooms_out, turn)

    def test_a_body_reaches_every_upper_room(self):
        # The gallery of D3-04 closed off its landing, a sash narrowed D4-13's, D6-10 is too
        # shallow to arrive behind the gallery and D5-14 pinched the foot once moved.
        for lot_id in ("D3-04", "D4-13", "D6-10", "D5-14"):
            with self.subTest(lot=lot_id):
                house, widths = self.walk(lot_id)
                upper = {r["id"] for r in house.rooms_out["rooms"] if r["storey"] == 1}
                self.assertEqual(set(widths), {"foot"} | upper)
                self.assertEqual(set(widths.values()), {check_stairs.BODY})

    def test_open_street_door_leaves_the_stair_free(self):
        # Flights that rise from the shop start just behind the street door.
        from tools.shuangjin.arch.landmarks import doorways
        stock = doorways.built_leaves()

        def opened(house):
            d = house.door_rows(frame.lot_to_plan, frame.ue)[0]
            at, axes = doorways.door_frame({"lot": house.lot, "floor": house.lot["floor"]}, d)
            leaf, half, out = doorways.leaf_frame(stock[d["leaf"]]), d["width"] / 200, []
            for hinge, angle in ((-half, -105), (half, 285)):
                c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
                out.append((leaf @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + (hinge, 0, 0)) @ axes.T + at)
            return np.concatenate(out) @ rz(ROT[house.door_side]).round()

        for lot_id in ("D2-04", "D4-32"):
            with self.subTest(lot=lot_id):
                _, widths = self.walk(lot_id, opened)
                self.assertEqual(set(widths.values()), {check_stairs.BODY})

    def test_a_closed_foot_and_a_closed_landing_are_found(self):
        def wall(x0, x1, y, z):
            a, b, c, d = (x0, y, z), (x1, y, z), (x1, y, z + 2), (x0, y, z + 2)
            return np.array([(a, b, c), (a, c, d)], float)

        def foot(house):        # 0.28 m left beside the wall, as at the Customs House
            q = house.stair
            side = 1 if sum(q["x"]) > 0 else -1
            shut = sorted((q["x"][side > 0] - side * .28, q["x"][side < 0] - side * 9))
            return wall(*shut, q["foot"] - q["dir"] * .3, 0)

        def head(house):
            q = house.stair
            return wall(q["x"][0] - .4, q["x"][1] + .4, q["top"] + q["dir"] * .1, 4)

        _, widths = self.walk("D4-13", foot)
        self.assertLess(widths["foot"], .4)
        _, widths = self.walk("D4-13", head)
        self.assertEqual(widths["foot"], check_stairs.BODY)
        self.assertLess(max(w for k, w in widths.items() if k != "foot"), .3)


if __name__ == "__main__":
    unittest.main()
