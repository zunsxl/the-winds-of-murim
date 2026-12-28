"""ST-38 retaining end by the headland climb. Generated geometry only."""
import unittest

import numpy as np
from scipy.spatial import ConvexHull

from tools.shuangjin.common import frame
from tools.shuangjin.infra import kit, walls
from tools.shuangjin.infra.test_bridges import pieces
from tools.shuangjin.survey import ground


class ClimbFootTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        row = next(row for row in frame.load_city()["retaining"] if row["id"] == "RW-242")
        run = walls.Run(row["line"])
        cls.mesh = kit.Mesh("toe")
        walls.climb_foot(cls.mesh, run)
        a, tip = run.a[-2:, :2]
        cls.axis = kit.Axis(*tip, *(tip - a))
        cls.v = np.vstack(cls.mesh.v)
        cls.stones = [q for q, _ in pieces(cls.mesh)]

    def grade(self, u, out):
        p = self.axis(np.asarray(u, float), np.asarray(out, float), 0)
        return ground.height(frame.CENTRE[0] + p[..., 0], frame.CENTRE[1] - p[..., 1])

    def test_the_apron_lies_on_soil_clear_of_the_climb_and_changes_no_collision(self):
        self.assertEqual(self.mesh.slots, ["Stone_Rubble"])
        self.assertFalse(self.mesh.hulls)
        e, s = frame.CENTRE[0] + self.v[:, 0], frame.CENTRE[1] - self.v[:, 1]
        self.assertGreater(ground.load().kerb(e, s)[0].min(), .025)
        self.assertTrue((ground.zone(e, s) == 1).all())
        along, out, _ = self.axis.local(self.v).T
        self.assertLess(along.min(), -.5)                      # it wraps the dressed end
        self.assertGreater(along.max(), .5)                    # and follows the step until it has died out
        self.assertLess(out.max(), .62)

    def test_it_fills_the_notch_and_no_stone_perches_or_floats(self):
        # At stations down the lip the garden stands above the lower bank. Halfway up that step there must be stone.
        u = np.arange(.03, .50, .06)
        hi, lo = self.grade(u, 0 * u - .05), self.grade(u, 0 * u + .05)
        points = self.axis(u, 0 * u, (hi + lo) / 2)
        held = np.zeros(len(points), bool)
        for q in self.stones:
            eq = ConvexHull(q).equations
            held |= np.all(points @ eq[:, :3].T + eq[:, 3] <= .008, axis=1)
            along, out, z = self.axis.local(q).T
            soil = self.grade(along, np.maximum(out, .06))
            self.assertLess((z - soil).min(), -.05)             # each is bedded
            self.assertLess(z.max(), max(self.grade(along, 0 * along - .05).max(), soil.max()) + .05)
        self.assertTrue(held.all(), u[~held])

    def test_its_edge_is_broken(self):
        # The old pair of slabs ended on one ruled line. The outer stones must not fall on another.
        rim = np.array([self.axis.local(q)[:, :2][self.axis.local(q)[:, 1].argmax()] for q in self.stones])
        outer = rim[[i for i, (u, o) in enumerate(rim) if o >= rim[np.abs(rim[:, 0] - u) < .10][:, 1].max() - 1e-9]]
        self.assertGreater(len(outer), 4)
        line = np.polyval(np.polyfit(*outer.T, 1), outer[:, 0])
        self.assertGreater(np.abs(outer[:, 1] - line).max(), .03)


if __name__ == "__main__":
    unittest.main()
