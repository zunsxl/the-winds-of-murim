"""The edge of a repair should meet the bedding coat on both sides of each chip."""
import unittest
from collections import defaultdict

import numpy as np

from tools.shuangjin.infra import kit, walls


class RepairedWall(unittest.TestCase):
    def test_lime_breaks_within_the_grid_and_shares_bed_corners(self):
        x, z = np.meshgrid(np.arange(9) * .075, np.arange(9) * .075)
        uv = np.stack([x, z], axis=-1)
        f = .178 - np.hypot(x - .29, z - .31)
        _, pieces, edges = walls.broken_coat(f, np.ones((8, 8), bool), uv)
        grid = (uv.reshape(-1, 2), np.column_stack([x.ravel(), np.zeros(x.size), z.ravel()]),
                np.tile([.32, .12, .03, .5], (x.size, 1)))

        def plane(u, out, h):
            return np.stack([u, -out, h], axis=-1)

        for want in (True, False):
            m = kit.Mesh("gallery skim")
            walls._broken_edge(m, plane, .6, .0, .6, "Plaster_Lime", pieces, edges, grid, want, f, f, .5)
            self.assertFalse(m.hulls)
            self.assertEqual(m.slots, ["Plaster_Lime", "Plaster_Damp"])
            side = m.v[-1].reshape(-1, 4, 3)
            self.assertGreater(len(side), len(edges) * 2)
            corners = defaultdict(list)
            surface = {tuple(q) for q in m.v[0]}
            for quad in side:
                a, b, d, c = quad if quad[0, 1] == 0 else quad[::-1]
                for point, behind in ((a, c), (b, d)):
                    self.assertIn(tuple(point), surface)
                    self.assertAlmostEqual(behind[1], .035)
                    corners[tuple(point)].append(behind)
            for left, right in corners.values():
                np.testing.assert_allclose(left, right, atol=1.e-9)
            self.assertTrue(np.all(np.isfinite(np.vstack(m.c))))
            for face in m.faces:
                if min(face) >= len(m.v[0]):
                    continue
                u, v = m.v[0][list(face)][:, [0, 2]].T
                area = u @ np.roll(v, -1) - v @ np.roll(u, -1)
                self.assertGreater(area if want else -area, 1.e-8)


if __name__ == "__main__":
    unittest.main()
