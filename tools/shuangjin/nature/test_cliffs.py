"""Regression checks for the cliff lip at the Bank walk."""
import unittest

import numpy as np

from tools.shuangjin.common.frame import load_city
from tools.shuangjin.nature.cliffs import bed_bank_walk, bury_ends, lip_width


class BankWalkTests(unittest.TestCase):
    def test_tile_lane_gutter_and_paving_follow_the_survey(self):
        walk = next(row for row in load_city()["streets"] if row["id"] == "ST-26")
        # The hollow lip visible from SJ-02-1 and two high points inside the road.
        e = np.array([251.132, 251.552, 241.061])
        s = np.array([301.071, 301.086, 316.947])
        h = np.array([8.760, 8.718, 8.127])
        bed_bank_walk(e, s, h, walk)
        np.testing.assert_allclose(h, [8.48262, 8.49253, 7.87399], atol=.00001)

    def test_cut_fades_behind_the_wall_and_never_raises_rock(self):
        walk = {"points": [[0, 0, 7], [10, 0, 8]], "width": 4}
        s = np.array([[0, 2.66, 2.86, 3.06, 4.0]])
        e = np.full_like(s, 5.)
        h = np.array([[7.1, 7.8, 7.8, 7.8, 7.8]])
        bed_bank_walk(e, s, h, walk)
        np.testing.assert_allclose(h, [[7.1, 7.4, 7.6, 7.8, 7.8]])


class SheetTests(unittest.TestCase):
    """The skin of a cliff is open at its ends and along its back edge. None of that may stand in the air."""

    def test_a_lip_stops_on_a_berm_short_of_the_wall_at_its_edge(self):
        x = np.arange(-1.2, 13, .2)
        berm = np.where(x < 4, np.clip(2.2 * x, 0, 8.8), np.where(x < 5.2, 8.8, 7.0))
        flat = np.where(x < 4, np.clip(2.2 * x, 0, 8.8), 8.8)
        last = np.full(9, 3.5)
        self.assertTrue((last + lip_width(x, np.tile(berm, (9, 1)), last) < 4.6).all())
        np.testing.assert_allclose(lip_width(x, np.tile(flat, (9, 1)), last), 1.7)

    def test_both_ends_go_under_the_soil_and_the_middle_stays(self):
        class Flat:
            subgrade = staticmethod(lambda e, s: np.full(np.shape(e), 5.0))
        s = np.linspace(0, 20, 101)
        P, inland = np.stack([s, 0 * s], 1), np.tile([0.0, 1.0], (101, 1))
        X, H = np.tile(np.linspace(0, 3, 6)[:, None], 101), np.tile(np.linspace(1, 9, 6)[:, None], 101)
        out = bury_ends(Flat, s, P, inland, X, H)
        self.assertLessEqual(out[:, [0, -1]].max(), 4.61)
        np.testing.assert_array_equal(out[:, 40:60], H[:, 40:60])
        self.assertTrue((out <= H).all())


if __name__ == "__main__":
    unittest.main()
