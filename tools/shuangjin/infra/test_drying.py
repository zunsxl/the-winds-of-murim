"""Check the visible clay and timber after forming the stock."""
import unittest
from collections import Counter

import numpy as np
from scipy.spatial import ConvexHull

from tools.shuangjin.infra import kit, stone, walls


def contact(a, b):
    """Fraction of the lower face of a stack resting on the tile immediately below."""
    p, q = a[ConvexHull(a).vertices], b[ConvexHull(b).vertices]
    area = stone.area(p)
    for v, w in zip(q, np.roll(q, -1, axis=0)):
        normal = (w - v)[::-1] * [1, -1]
        p = stone.clip(p, normal, normal @ v)
        if len(p) < 3:
            return 0.
    return stone.area(p) / area


class DryingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ax, rng = kit.Axis(245.47, 309., 15.33, -23.), np.random.default_rng(309)
        length = np.hypot(15.33, 23.) / 7 - .4
        cls.shelves = []
        for bay in range(7):
            m = kit.Mesh("rack")
            walls.drying_shelf(m, ax, bay, 0., length, 0., rng)
            slots = np.empty(m.count, int)
            for f, mat in zip(m.faces, m.fmat):
                slots[list(f)] = mat
            ends = np.cumsum([len(p) for p in m.v]) - 1
            parts = [(m.slots[slots[i]], ax.local(p)) for i, p in zip(ends, m.v)]
            cls.shelves.append((m, parts))

    def test_a_closed_shell_with_room_for_the_stops_and_a_flat_seat(self):
        upright = flat = 0
        for m, parts in self.shelves:
            edges = Counter((a, b) for f, i in zip(m.faces, m.fmat) if m.slots[i] in ("Tile_Roof", "Timber_Worn")
                            for a, b in zip(f, f[1:] + f[:1]))
            self.assertTrue(all(n == 1 and edges[b, a] == 1 for (a, b), n in edges.items()))
            for i, (slot, p) in enumerate(parts):
                if slot != "Tile_Roof":
                    continue
                bottom, top = p[:, 2].min(), p[:, 2].max()
                bed = .0175 if bottom < .4 else .6375
                foot = p[abs(p[:, 2] - bottom) < 1e-7, :2]
                if top - bottom < .10:
                    flat += 1
                    self.assertAlmostEqual(top - bottom, .018)
                    if bottom > bed + 1e-7:
                        material, below = parts[i - 1]
                        self.assertEqual(material, "Tile_Roof")
                        self.assertAlmostEqual(below[:, 2].max(), bottom)
                        self.assertGreater(contact(foot, below[abs(below[:, 2] - bottom) < 1e-7, :2]), .85)
                    else:
                        self.assertAlmostEqual(bottom, bed)
                    continue
                upright += 1
                self.assertAlmostEqual(bottom, bed)
                # Recover the actual long edge of the seat, including the two turned tiles.
                centre = foot.mean(axis=0)
                along, across = np.linalg.svd(foot - centre, full_matrices=False)[2]
                self.assertGreater(np.ptp(foot @ along), .20)
                offset = abs((p[:, :2] - centre) @ across)
                self.assertLessEqual(offset[p[:, 2] <= bed + .024001].max(), .009001)
                self.assertGreater(offset.max(), .018)  # the pan curves above the comb
                for material, stop in parts[i + 1:i + 3]:
                    self.assertEqual(material, "Timber_Worn")
                    self.assertAlmostEqual(stop[:, 2].min(), bed)
                    self.assertAlmostEqual(stop[:, 2].max(), bed + .024)
                    self.assertAlmostEqual(abs((stop[:, :2] - centre) @ across).min(), .009)
        # This is the isolated seven-bay fixture, without the preceding masonry draws.
        self.assertEqual((upright, flat), (276, 124))

    def test_worked_board_edges_and_bearers_stay_in_contact(self):
        for _, parts in self.shelves:
            timber = [p for mat, p in parts if mat == "Timber_Worn"]
            boards = [p for p in timber if np.ptp(p[:, 0]) > 1.]
            bearers = [p for p in timber if abs(np.ptp(p[:, 2]) - .075) < 1e-7]
            self.assertEqual((len(boards), len(bearers)), (2, 2))
            upper = boards[1]
            bed = upper[:, 2].min()
            self.assertAlmostEqual(bed, .6025)
            for bearer in bearers:
                self.assertAlmostEqual(bearer[:, 2].max(), bed)
                self.assertAlmostEqual(contact(bearer[abs(bearer[:, 2] - bed) < 1e-7, :2],
                                               upper[abs(upper[:, 2] - bed) < 1e-7, :2]), 1.)
