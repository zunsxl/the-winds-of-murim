"""Regression checks for the cliff lip at the Bank walk."""
import unittest

import numpy as np

from tools.shuangjin.common.frame import load_city
from tools.shuangjin.nature.cliffs import bed_bank_walk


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


if __name__ == "__main__":
    unittest.main()
