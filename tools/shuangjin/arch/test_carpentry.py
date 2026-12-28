"""Checks on changes at hand height, the hall steps and the plaster gable returns."""
import unittest

import numpy as np

from tools.shuangjin.arch import doors, joinery, roofs, sling_load, tea_ledge
from tools.shuangjin.arch.carpentry import Carpentry
from tools.shuangjin.arch.geo import Fast
from tools.shuangjin.arch.landmarks import hall_craft, kit
from tools.shuangjin.common.meshkit import Mesh


class DoorHardware(unittest.TestCase):
    def test_pulls_fit_inside_the_closed_pair_and_slider_tracks(self):
        for m in doors.leaves():
            with self.subTest(leaf=m.name):
                p = np.vstack(m.v)
                iron = p[[i for f, k in zip(m.faces, m.fmat) if m.slots[k] == "Iron" for i in f]]
                w = int(m.name.split("_")[3]) / 100
                for side in (-1, 1):
                    hand = iron[(iron[:, 2] > .86) & (iron[:, 2] < 1.33) & (side * iron[:, 1] > 0)]
                    self.assertGreater(len(hand), 0)
                    if "_Slide_" in m.name:
                        self.assertLessEqual((side * hand[:, 1]).max(), .035 + 1e-8)
                    else:
                        # The second hinge is mirrored by the actor. Crossing
                        # the meeting line puts the bows through one another.
                        self.assertLessEqual(hand[:, 0].max(), w - .006)
                        self.assertLessEqual((side * hand[:, 1]).max(), .058 + 1e-8)
                    # The plate is let into the wood beneath the handle.
                    depth = .0275 if "Paper_Window" in m.slots else .0195
                    self.assertLess((side * hand[:, 1]).min(), depth)


class StreetPosts(unittest.TestCase):
    def test_seller_ledge_stays_under_the_eave_beside_the_stair_and_broom(self):
        m = Fast("Tea seller")
        Carpentry("D4-10", 9).finish(m)
        p = np.vstack(m.v)
        # The wall face is y -4.99 and the eave drips at y -5.70. The ground
        # is 0.45 m below the floor. The broom leans on the corner post east
        # of x -2.72, and the stair ends at x -1.978.
        self.assertGreater(p[:, 1].min(), -5.60)
        self.assertLess(p[:, 1].max(), -4.95)
        self.assertLess(p[:, 0].max(), -2.72)
        top = tea_ledge.TOP + .45
        self.assertTrue(.85 < top < 1.05)  # worked standing up
        self.assertFalse(m.hulls)
        self.assertEqual(set(m.slots), {"Timber_Worn", "Timber_Dark", "Iron", "Paper_Plain", "Earth", "Stone_Step"})
        self.assertEqual(np.vstack(m.c)[:, 3].min(), 1)  # all of it is out of the rain
        other = Fast("Neighbour")
        Carpentry("D4-48", 9).finish(other)
        self.assertFalse(other.v)

    def test_hoisted_chest_clears_a_walker_and_the_middle_of_the_bay(self):
        m = Fast("Sling shed")
        Carpentry("D1-02", 18).finish(m)
        p = np.vstack(m.v)
        low = p[p[:, 2] < 2.35]
        self.assertGreater(sling_load.CLEAR, 2.35)
        # Only the fall of the rope and its cleat come down, along the post at x -1.776.
        self.assertLess(low[:, 0].max(), -1.1)
        self.assertLess(low[low[:, 2] < 1.9][:, 0].max(), -1.3)
        self.assertLess(np.abs(p[:, 1] + 4.38).max(), .45)
        self.assertLess(p[:, 2].max(), 5.2)
        self.assertFalse(m.hulls)

    def test_courier_west_header_clears_the_lane_shade(self):
        craft = Carpentry("D3-35", 12)
        craft.header(np.array([5.88, -4.88]), np.array([5.88, 4.88]), 3, 4)
        p = np.vstack(craft.fittings.v)
        # The spreader and bridle at this return rise to 3.80 m.
        self.assertGreater(p[:, 2].min(), 3.80)
        self.assertGreater(p[:, 2].max(), 3.99)

    def test_post_shoulders_leave_room_for_the_curtain_under_the_tie(self):
        for site, square in (("D2-04", True), ("D6-07", False)):
            with self.subTest(site=site):
                craft = Carpentry(site, 12)
                # Lean towards the shop. The nearest rod lies on the post
                # centre line, with the fabric folding 24 mm either side.
                top = (1.67, 3.67 * (.003 if square else .004), 3.67)
                craft._bearing(top, square)
                p = np.vstack(craft.fittings.v)
                self.assertLess(p[:, 1].max(), -.024)
                self.assertGreater(p[:, 2].max(), 3.66)
                self.assertLess(p[:, 2].min(), 3.66)

    def test_scarf_keeps_the_bearing_and_the_next_bays_random_stream(self):
        craft = Carpentry("D1-02", 18)
        old, new = (Fast("shed") for _ in range(2))
        joinery.post(old, -1.78, -4.38, 0, 4, .27, hull=True)
        joinery.post(new, -1.78, -4.38, 0, 4, .27, hull=True, shaft=craft.shaft)
        craft.finish(new)
        self.assertEqual(old.rng.getstate(), new.rng.getstate())
        np.testing.assert_array_equal(old.hulls, new.hulls)
        self.assertIn("Timber_Worn", new.slots)
        # All original bearing corners still lie on top of the stone shoe.
        foot = np.vstack(new.v)
        for p in old.v[-1][:8]:
            self.assertLess(np.linalg.norm(foot - p, axis=1).min(), 1e-9)


class StoneSteps(unittest.TestCase):
    def test_chips_leave_the_flat_treads_and_the_stair_hull_alone(self):
        base, worn = (Mesh("west") for _ in range(2))
        for m, block in ((base, None), (worn, lambda *a: hall_craft.ashlar(worn, *a))):
            kit.stone_steps(m, (-9, 0, -.9), (1, 0), 8, 6, .15, .4, base=-2.2, cheeks=.42, block=block)
        self.assertEqual(base.rng.getstate(), worn.rng.getstate())
        np.testing.assert_array_equal(np.vstack(base.hulls), np.vstack(worn.hulls))
        for before, after in zip(base.v, worn.v, strict=True):
            if len(before) == len(after):
                np.testing.assert_array_equal(before, after)
                continue
            # The new top subdivides the old rectangle, including all four corners.
            high = before[:, 2].max()
            self.assertAlmostEqual(after[:, 2].max(), high)
            for p in before[before[:, 2] == high]:
                self.assertLess(np.linalg.norm(after - p, axis=1).min(), 1e-9)


class Verge(unittest.TestCase):
    def test_returns_are_vertical_and_leave_each_original_tile_unchanged(self):
        def tiles(dressed):
            m = Fast("gable")
            roofs.Roof(-3, 3, -2, 2, 4, seed="eave", dressed_verges=dressed).build(m)
            p = np.vstack(m.v)
            return {tuple(p[list(f)].flat) for f, k in zip(m.faces, m.fmat) if m.slots[k] == "Tile_Roof"}

        old, new = tiles(False), tiles(True)
        self.assertTrue(old < new)
        for added in new - old:
            v = np.array(added).reshape(4, 3)
            np.testing.assert_array_equal(v[::2, :2], v[1::2, :2])
            self.assertLess(min(v[0, 2], v[1, 2]), max(v[0, 2], v[1, 2]))


if __name__ == "__main__":
    unittest.main()
