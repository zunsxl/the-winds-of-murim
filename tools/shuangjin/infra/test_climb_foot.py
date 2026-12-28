"""ST-38 retaining end by the headland climb. Generated geometry only."""
import unittest

import numpy as np
from scipy.spatial import ConvexHull

from tools.shuangjin.common import frame
from tools.shuangjin.infra import kit, walls
from tools.shuangjin.infra.test_bridges import pieces
from tools.shuangjin.survey import ground


class ClimbFootTests(unittest.TestCase):
    def test_the_bank_is_held_to_the_end_of_the_cut_clear_of_the_climb(self):
        # The garden terrace continues past the last stone as a 17 cm triangular earth step towards the kerb.
        row = next(row for row in frame.load_city()["retaining"] if row["id"] == "RW-242")
        run = walls.Run(row["line"])
        m = kit.Mesh("toe")
        walls.climb_foot(m, run)
        self.assertEqual(m.slots, ["Stone_Rubble"])
        self.assertFalse(m.hulls)
        a, tip = run.a[-2:, :2]
        axis = kit.Axis(*tip, *(tip - a))
        v = np.vstack(m.v)
        e, s = frame.CENTRE[0] + v[:, 0], frame.CENTRE[1] - v[:, 1]
        self.assertGreater(ground.load().kerb(e, s)[0].min(), .025)
        self.assertTrue((ground.zone(e, s) == 1).all())
        along, out, _ = axis.local(v).T
        self.assertLess(along.min(), -.02)                     # engaged in the dressed end
        self.assertLess(out.max(), walls.OVER)                 # no wider than the existing coping

        # At stations down the unsupported lip, stone spans the drop between the two soil grades.
        u = np.arange(.04, .54, .07)
        samples = axis(u[:, None], np.array([-.05, .05]), 0)
        hi, lo = ground.height(frame.CENTRE[0] + samples[:, :, 0], frame.CENTRE[1] - samples[:, :, 1]).T
        points = axis(u, 0, (hi + lo) / 2)
        held = np.zeros(len(points), bool)
        for q, loose in pieces(m):
            self.assertEqual(loose, 0)
            eq = ConvexHull(q).equations
            section = np.all(points @ eq[:, :3].T + eq[:, 3] <= 0, axis=1)
            self.assertTrue(section.any())                      # each stone retains soil
            self.assertLess(q[:, 2].min(), lo[section].min() - .04)
            self.assertLess(q[:, 2].max(), hi[section].max() + .035)
            held |= section
        self.assertTrue(held.all(), u[~held])
