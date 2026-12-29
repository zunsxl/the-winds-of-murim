"""Rules for growth that broke in review: weeds on slab faces, crowns in rooms, plants off the ground, rock through a way."""
import copy
import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from tools.shuangjin.common.frame import CENTRE, load_city, ue
from tools.shuangjin.nature import cliffs, paving, repair


def slabs(e, s):
    """Slabs 1.2 m by .45 m with 3 cm joints, continuous along east. A solid kerb fills the first 15 cm north of S 10."""
    e, s = np.asarray(e, float), np.asarray(s, float)
    return (s < 10) & ((s > 9.85) | (np.mod(9.85 - s, .48) > .03))


class JointTests(unittest.TestCase):
    def test_a_weed_on_a_kerb_moves_to_the_first_joint_behind_it(self):
        weed = {"mesh": "SM_Joint_Weed_A", "at": [0, 0, 0], "yaw": 0, "scale": 1.0}
        with patch.object(paving, "on_stone", side_effect=slabs):
            self.assertLess(paving.rooted(weed, (5, 9.9)), .1)
            e, s, yaw, k, wide = paving.seat("SM_Joint_Weed_A", 5, 9.9, 0, 1.0, (0, -1))
            self.assertAlmostEqual(s, 9.835, delta=.012)
            self.assertAlmostEqual(e, 5, delta=.41)
            self.assertGreater(paving.rooted(dict(weed, yaw=yaw, scale=[k, wide, k]), (e, s)), .9)

    def test_the_stored_pose_is_the_one_that_was_checked(self):
        # Fourteen weeds fitted their joint, then lost it when the pose was rounded for the table.
        weed = {"mesh": "SM_Joint_Weed_B", "at": list(ue(5.013, 9.9, 8)), "yaw": 0, "scale": 1.0}
        city = {"streets": [{"kind": "paved", "width": 3, "points": [[0, 8.5, 8], [10, 8.5, 8]]}], "courts": []}
        with patch.object(paving, "on_stone", side_effect=slabs), patch.object(repair.ground, "height", return_value=8.0):
            rows, count = repair.joints([dict(weed)], city, workers=1)
            self.assertEqual(count, (1, 0))
            self.assertGreaterEqual(paving.rooted(rows[0], repair.plan(rows[0])[:2]), .93)
            self.assertEqual(repair.joints(rows, city, workers=1)[1], (0, 0))
        with patch.object(paving, "on_stone", side_effect=slabs), patch.object(paving, "rooted", return_value=.5), \
                patch.object(repair.ground, "height", return_value=8.0):
            self.assertEqual(repair.joints([dict(weed)], city, workers=1)[1], (0, 1))     # never store a pose that fails

    def test_paving_without_a_joint_keeps_no_weed(self):
        with patch.object(paving, "on_stone", side_effect=lambda e, s: np.ones(np.shape(e), bool)):
            self.assertIsNone(paving.seat("SM_Joint_Weed_C", 5, 9.9, 0, 1.0, (0, -1)))

    def test_the_customs_canopy_weeds_leave_the_slab_faces(self):
        # Two runs reported in review stood at S 100.90 on the solid margin course of the inspection yard.
        rows = [{"mesh": m, "at": list(ue(e, 100.9, 7.996)), "yaw": 0, "scale": k}
                for m, e, k in (("SM_Joint_Weed_A", 146.41, 1.057), ("SM_Joint_Weed_B", 145.57, .717))]
        for r in rows:
            self.assertLess(paving.rooted(r, repair.plan(r)[:2]), .5)
        rows, (moved, removed) = repair.joints(rows, load_city(), workers=1)
        self.assertEqual(moved + removed, 2)
        for r in rows:
            self.assertGreaterEqual(paving.rooted(r, repair.plan(r)[:2]), .9)


class SeatTests(unittest.TestCase):
    def test_plants_follow_the_ground_and_cliff_growth_stays(self):
        city = load_city()
        e, s = next(t[:2] for t in city["trees"] if t[0] > 330 and repair.ground.zone(np.array([t[0]]), np.array([t[1]]))[0] == repair.OPEN)
        level = float(repair.ground.height(e, s))
        rows = [{"mesh": "SM_Fern_A", "at": list(ue(e, s, level + .2)), "yaw": 0},
                {"mesh": "SM_Fern_A", "at": list(ue(e, s, level - .03)), "yaw": 0},
                {"mesh": "SM_Boulder_B", "at": list(ue(e, s, level - .4)), "yaw": 0}]
        bank = next(b for b in city["banks"] if b["kind"] == "cliff")["line"][40]
        rows.append({"mesh": "SM_Fern_A", "at": list(ue(*bank[:2], 9)), "yaw": 0})
        before = copy.deepcopy(rows)
        self.assertEqual(repair.reseat(rows, city), 1)
        self.assertAlmostEqual(rows[0]["at"][2] / 100, level - .03, delta=.002)
        self.assertEqual(rows[1:], before[1:])

    def test_a_crown_turns_out_of_a_house_before_it_shrinks(self):
        lot = {"e": 104.0, "s": 100.0, "w": 6, "d": 8, "yaw": 0, "floor": 0.0, "storeys": 2, "roof": {"ridge": "w", "pitch": 30}}
        limb = np.stack([np.linspace(0, 3, 50), np.zeros(50), np.full(50, 4.0)], 1)
        tree = {"mesh": "T", "at": list(ue(99.5, 100, 0)), "yaw": 0.0}
        self.assertTrue(repair.rooms(lot, np.array([104.]), np.array([100.]), np.array([4.]))[0])
        rows, result = repair.indoors([tree], {"lots": [lot]}, {"T": limb})
        self.assertEqual(result, (1, 0))
        self.assertNotIn("scale", rows[0])
        self.assertFalse(repair.rooms(lot, *repair.posed(limb, rows[0], rows[0]["yaw"], 1)).any())


class RegrowthTests(unittest.TestCase):
    def test_every_creeper_row_comes_from_this_growth(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "Manifest").mkdir()
            row = lambda n, at: {"name": n, "at": at, "group": "Plants"}
            (folder / "Manifest/Plants.json").write_text(json.dumps({"meshes": [
                row("SM_Ivy_29_70", [-492.0, 492.0, 8.9]), row("SM_Ivy_31_69", [-444.0, 468.0, 7.2]), row("SM_Ivy_45_40", [1, 2, 3]),
                {"name": "SM_Fern_A"}]}))
            for n in ("SM_Ivy_29_70", "SM_Ivy_31_69"):              # 45_40 is still staged but did not grow again
                (folder / f"{n}.sjc").touch()
            rows = [{"mesh": "SM_Ivy_29_70", "at": [-49200.0, -49200.0, 900.0], "yaw": 0}, {"mesh": "SM_Fern_A", "at": [1, 1, 1], "yaw": 5},
                    {"mesh": "SM_Ivy_45_40", "at": [1, 2, 3], "yaw": 0}]
            with patch.object(repair, "STAGE", folder), patch("tools.shuangjin.nature.geo.CACHE", folder):
                out, count = repair.ivy(rows)
                self.assertEqual(count, (2, 1))
                self.assertEqual([r["mesh"] for r in out], ["SM_Fern_A", "SM_Ivy_29_70", "SM_Ivy_31_69"])
                self.assertEqual(out[1]["at"], [-49200.0, -49200.0, 890.0])
                self.assertEqual(repair.ivy(out)[0], out)
                (folder / "SM_Ivy_50_50.sjc").touch()                # grown but never exported
                with self.assertRaisesRegex(RuntimeError, "Export the creepers"):
                    repair.ivy(rows)


class ClearTests(unittest.TestCase):
    """Two kitchen beds and some grass on level ground, with a crate set down on them."""

    def setUp(self):
        soil = SimpleNamespace(surface=lambda e, s: (np.full(np.shape(e), 12.0), np.where(np.asarray(s) > 90, 1, 3)), _near=lambda *_: [], doors=[])
        self.at = patch.multiple(repair.ground, load=lambda: soil, EXTENT=(0, 0, 500, 500))
        self.at.start()
        self.addCleanup(self.at.stop)
        sizes = patch("tools.shuangjin.nature.placement.spread", return_value=.4)
        sizes.start()
        self.addCleanup(sizes.stop)
        self.city = {"banks": [{"kind": "cliff", "line": [[400, 400, 5, 0], [410, 400, 5, 0]]}]}
        self.open = lambda e, s, h: np.zeros(len(e), bool)

    @staticmethod
    def crate(e0, e1, s0, s1):
        return lambda e, s, h, pad: (pad >= 0) & (e > e0 - pad) & (e < e1 + pad) & (s > s0 - pad) & (s < s1 + pad)

    def test_a_bed_slides_along_its_row_and_keeps_off_its_neighbour(self):
        bed = lambda e, s: {"mesh": "SM_Garden_Cabbage", "at": list(ue(e, s, 12)), "yaw": 0}
        rows, count = repair.clear([bed(100, 100), bed(100, 101)], self.city, self.open, self.crate(101, 101.6, 99.7, 100.2))
        self.assertEqual(count, (1, 0))
        (e, s, _), (e2, s2, _) = map(repair.plan, rows)
        self.assertEqual((e2, s2), (100, 101))
        self.assertAlmostEqual(s, 100)                               # still on its own line, moved toward the free end
        self.assertLess(e, 99.5)

    def test_grass_steps_aside_and_goes_only_where_there_is_no_soil(self):
        tuft = {"mesh": "SM_Grass_Mid_A", "at": list(ue(100, 100, 11.97)), "yaw": 30}
        rows, count = repair.clear([dict(tuft)], self.city, self.open, self.crate(99.8, 100.2, 99.8, 100.2))
        self.assertEqual(count, (1, 0))
        e, s, h = repair.plan(rows[0])
        self.assertLess(np.hypot(e - 100, s - 100), 1.3)
        self.assertAlmostEqual(h, 11.97)
        self.assertFalse(self.crate(99.8, 100.2, 99.8, 100.2)(np.array([e]), np.array([s]), np.array([h]), np.array([.2]))[0])
        self.assertEqual(repair.clear([dict(tuft)], self.city, self.open, self.crate(95, 105, 95, 105))[1], (0, 1))
        self.assertEqual(repair.clear([dict(tuft)], self.city, self.open, self.crate(200, 201, 200, 201))[1], (0, 0))

    def test_a_plant_leaves_a_new_wall_but_not_a_planted_ledge(self):
        wall = lambda e, s, h: np.abs(np.asarray(s) - 100) < .25
        fern = {"mesh": "SM_Fern_A", "at": list(ue(100, 100, 11.97)), "yaw": 0}
        on_rock = {"mesh": "SM_Fern_A", "at": list(ue(405, 401, 4)), "yaw": 0}
        nothing = lambda e, s, h, pad: np.zeros(len(e), bool)
        rows, count = repair.clear([fern, on_rock], self.city, wall, nothing)
        self.assertEqual(count, (1, 0))
        self.assertGreater(abs(repair.plan(rows[0])[1] - 100), .25)
        self.assertEqual(repair.plan(rows[1])[:2], (405, 401))


class LitterTests(unittest.TestCase):
    """A kerb 9 cm high runs east at S 100. The soil beyond it falls 10 cm in the metre."""

    @staticmethod
    def top(p):
        e, s = np.asarray(p, float).T
        return np.where(s < 100, 8.0, np.where(s < 100.2, 8.09, 8.0 - .1 * (s - 100.2)))

    def drift(self, s, yaw=90.0, mesh="SM_Litter_Drift_A"):
        return {"mesh": mesh, "at": list(ue(50, s, 8.09)), "yaw": yaw, "scale": .889}

    def test_a_drift_across_a_kerb_shrinks_and_one_beside_it_does_not(self):
        rows, count = repair.lay([self.drift(100.75), self.drift(97.0), self.drift(102.5)], self.top)
        self.assertEqual(count, (3, 1, 0))
        self.assertLess(rows[0]["scale"][0], .7)
        self.assertEqual([r["scale"] for r in rows[1:]], [.889, .889])
        self.assertAlmostEqual(rows[1]["at"][2], 800.2, delta=.1)     # flat paving
        self.assertNotIn("pitch", rows[1])
        self.assertAlmostEqual(math.degrees(math.atan(.1)), abs(rows[2]["pitch"]), delta=.2)

    def test_nothing_hangs_over_or_sinks_in(self):
        from scipy.spatial.transform import Rotation
        rows, _ = repair.lay([self.drift(s, yaw) for s in np.arange(98, 103, .13) for yaw in (0, 37, 90)], self.top)
        self.assertGreater(len(rows), 80)
        for r in rows:
            a, b = np.array(repair.LITTER[r["mesh"]]) * repair.size(r)[:2]
            q = np.array([(0, 0, 0), (a, 0, 0), (-a, 0, 0), (0, b, 0), (0, -b, 0)])
            turn = Rotation.from_euler("ZYX", (r["yaw"], -r.get("pitch", 0), -r.get("roll", 0)), degrees=True)
            p = turn.apply(q) + repair.plan(r)
            beside = np.array([self.top(p[:, :2] + (0, k)) for k in (-.036, 0, .036)])          # a leaf may lip over an arris
            self.assertLess(np.abs(p[:, 2] - beside).min(0).max(), .045, r)

    def test_laying_twice_changes_nothing(self):
        rows, _ = repair.lay([self.drift(100.75), self.drift(102.5)], self.top)
        before = copy.deepcopy(rows)
        again, count = repair.lay(rows, self.top)
        self.assertEqual(count[1:], (0, 0))
        self.assertEqual(again, before)


class RepeatTests(unittest.TestCase):
    def test_neighbouring_twins_turn_and_strangers_do_not(self):
        shrub = lambda mesh, e, yaw: {"mesh": mesh, "at": list(ue(e, 100, 5)), "yaw": yaw}
        rows = [shrub("SM_Shrub_A", 100, 10.), shrub("SM_Shrub_A", 102, 14.), shrub("SM_Shrub_B", 103, 12.), shrub("SM_Shrub_A", 120, 10.)]
        self.assertEqual(repair.vary(rows), 1)
        self.assertEqual([r["yaw"] for r in rows][::2] + [rows[3]["yaw"]], [10., 12., 10.])
        self.assertGreater(abs((rows[1]["yaw"] - 10 + 180) % 360 - 180), 25)
        self.assertEqual(repair.vary(rows), 0)


class BedTests(unittest.TestCase):
    row = staticmethod(lambda m, h: {"mesh": m, "at": [1000, 1000, h * 100], "yaw": 30, "scale": .6})

    @classmethod
    def setUpClass(cls):
        # Built here, because a fresh checkout has no mesh cache.
        from tools.shuangjin.nature import geo, rocks
        built = {m.name: m for m in (*rocks.boulders(), *rocks.modules())}
        held = patch.object(geo, "load", built.__getitem__)
        held.start()
        cls.addClassCleanup(held.stop)

    def test_an_outcrop_goes_down_until_its_rim_is_hidden_on_the_low_side(self):
        slope = lambda e, s: 20 + .8 * (np.asarray(e) - (10 + CENTRE[0]))
        rows = [self.row("SM_Cliff_A", 19.45)]
        self.assertEqual(repair.bed(rows, slope)[0], 1)
        v, rim = repair.underside("SM_Cliff_A")
        self.assertTrue(rim)
        q, a = v * .6, np.radians(30)
        x = 10 + CENTRE[0] + q[:, 0] * np.cos(a) - q[:, 1] * np.sin(a)
        self.assertLess((rows[0]["at"][2] / 100 + q[:, 2] - slope(x, x)).max(), .03)
        self.assertEqual(repair.bed(rows, slope)[0], 0)

    def test_a_stone_that_touches_stays(self):
        rows = [self.row("SM_Boulder_B", 20)]
        self.assertEqual(repair.bed(rows, lambda e, s: np.full(np.shape(e), 20.0))[0], 0)

    def test_an_outcrop_steps_out_of_a_wall_built_through_it(self):
        city = {"banks": [{"line": [[-900, -900, 0], [-901, -900, 0]]}]}
        place = {"mesh": "SM_Boulder_C", "at": [(381 - CENTRE[0]) * 100, (262 - CENTRE[1]) * 100, 0], "yaw": 0, "scale": .8}
        place["at"][2] = float(repair.ground.height(381.0, 262.0)) * 100
        wall = lambda e, s, h: np.abs(np.asarray(e) - 381.0) < .2
        rows, (moved, gone) = repair.stand_off([place], city, wall)
        self.assertEqual((moved, gone), (1, 0))
        self.assertFalse(repair.crossed(rows, [repair.plan(rows[0])], wall)[0])


class PerchTests(unittest.TestCase):
    def test_growth_follows_the_rock_and_a_fern_on_a_face_holds(self):
        from scipy.spatial import cKDTree
        city = {"banks": [{"kind": "cliff", "line": [[0, 0, 0], [20, 0, 0]]}]}
        rock = cKDTree(np.array([[5, 1, 8.0], [10, 1, 5.0], [15, 1, 3.0]]))
        at = lambda e, s, h: {"mesh": "SM_Fern_A", "at": [(e - CENTRE[0]) * 100, (s - CENTRE[1]) * 100, h * 100]}
        rows = [at(5, 1.2, 8), at(10, 1, 5.4), at(15, 1.6, 3.2)]
        under = lambda p: np.array([2.0, 5.0, 0.0])[:len(p)]
        self.assertEqual(repair.perch(rows, city, under=under, rock=lambda: rock), (1, 1))
        got = np.round([repair.plan(r) for r in rows], 2)
        np.testing.assert_allclose(got, [[5, 1.2, 8], [10, 1, 4.97], [15, 1, 2.97]], atol=.011)


class BankTests(unittest.TestCase):
    """D4 bank to the right of district-D4-edge-back."""

    @classmethod
    def setUpClass(cls):
        from tools.shuangjin.nature import banks
        cls.banks = banks
        cls.q = banks.banks((320, 224, 351, 255))

    def test_the_bank_is_found_and_grown_over(self):
        found = self.banks.choose(self.q)
        self.assertGreater(len(self.q), 60)
        self.assertGreater(len(found), .2 * len(self.q))
        self.assertLess(max(p[5] * p[8] for p in found), .81)          # nothing tall enough to hide a lamp, door or sign

    def test_growth_keeps_off_the_paving_and_thins_out_at_the_kerb(self):
        found = self.banks.choose(self.q)
        at = np.array([p[1:3] for p in found])
        walk, _ = repair.ground.load().reach(at[:, 0], at[:, 1])
        self.assertTrue((walk >= [.74 * p[5] * p[7] for p in found]).all())
        foot, above = self.q[:, 4] < self.banks.BARE, self.q[:, 4] > 1
        self.assertLess((walk < self.banks.BARE).sum() / max(foot.sum(), 1), .5 * (walk > 1).sum() / max(above.sum(), 1))

    def test_the_same_points_come_back(self):
        np.testing.assert_array_equal(self.q, self.banks.banks((320, 224, 351, 255)))


class RockTests(unittest.TestCase):
    def test_no_lip_rises_through_a_bridge_stair_or_pier(self):
        # Highest rock found above the bridge seat, the boat stair and the inlet overlook.
        e, s = np.array([[173.84, 256.76, 261.0]]), np.array([[368.31, 208.89, 241.6]])
        h = np.array([[5.80, 4.34, 10.16]])
        city = load_city()
        ways = list(cliffs.public_ways(city))
        self.assertEqual(len(ways), len(city["streets"]) + len(city["crossings"]) + len(city["piers"]))
        cliffs.bed_ways(e, s, h, city)
        self.assertTrue((h[0] <= [5.61, 4.12, 9.90]).all(), h)

    def test_a_face_beside_a_way_is_not_cut(self):
        city = {"streets": [{"points": [[0, 0, 5], [10, 0, 5]], "width": 3, "kind": "paved"}], "crossings": [], "piers": []}
        h = np.array([[5.4, 9.0, 4.0]])
        cliffs.bed_ways(np.array([[5., 5., 5.]]), np.array([[1.6, 1.6, 0.]]), h, city)
        np.testing.assert_allclose(h, [[4.88, 9.0, 4.0]])


if __name__ == "__main__":
    unittest.main()
