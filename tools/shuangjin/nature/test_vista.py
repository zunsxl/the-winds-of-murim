"""The far land: nothing a camera can see is left out, no comb at the survey edge, no crack between bands, no repeat."""
import math
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.common.frame import CENTRE
from tools.shuangjin.engine.views import EYE, VIEWS
from tools.shuangjin.nature import vista
from tools.shuangjin.nature.geo import smooth


def grid(height, nc=720):
    """A small polar land with the real spacing rule."""
    th = np.linspace(-math.pi, math.pi, nc, endpoint=False)
    rin = 500.0 / np.maximum(np.abs(np.cos(th)), np.abs(np.sin(th)))
    rows = [rin * (1250.0 / rin) ** t for t in np.linspace(0, 1, 84) ** 1.15] + [np.full(nc, 1250.0 * 1.02 ** k) for k in range(1, 60)]
    R = np.stack(rows)
    E, S = CENTRE[0] + R * np.cos(th), CENTRE[1] + R * np.sin(th)
    return E, S, height(E, S), R, rin


class VisibleTests(unittest.TestCase):
    def test_every_review_camera_counts_and_so_does_the_ceiling(self):
        points = vista.eyes()
        for name, (e, s, h, *_) in VIEWS.items():
            gap = np.hypot(*(points[:, :2] - (e, s)).T) + 4 * np.abs(points[:, 2] - h - EYE)
            self.assertLess(gap.min(), 45.1, name)
            self.assertLess(h + EYE, vista.CEILING, name)

    def test_a_high_camera_off_the_centre_keeps_the_slope_behind_a_ridge(self):
        # overview-north: a wall of hill 100 m high at 700 m east, a farther slope behind it. Hidden from the street, not from 97 m.
        ridge = lambda e, s: 100 * np.exp(-((e - 925) / 60) ** 2) + 60 * smooth(1000, 1100, e) + 120 * smooth(1400, 2200, e)
        E, S, H, R, rin = grid(ridge)
        inner = lambda e, s: np.full(np.shape(e), 5.0)
        spot = np.unravel_index(np.argmin((E - 2000) ** 2 + (S - 250) ** 2), E.shape)
        low = vista.visible(E, S, H, R, rin, inner, [(82, 229, 4)])
        high = vista.visible(E, S, H, R, rin, inner, [(82, 229, 4), (30, 40, 126)])
        self.assertFalse(low[spot])
        self.assertTrue(high[spot])
        self.assertTrue((high | ~low).all())
        crest = np.unravel_index(np.argmin((E - 925) ** 2 + (S - 250) ** 2), E.shape)
        self.assertTrue(low[crest])

    def test_the_row_index_inverts_the_ring_radius(self):
        _, _, _, R, rin = grid(lambda e, s: 0 * e)
        for row in (0, 17, 60, 83, 84, 120):
            for col in (0, 100, 333):
                self.assertAlmostEqual(float(vista.row_of(R, rin, np.array([R[row, col]]), np.array([col]))[0]), row, delta=.01)


class EdgeTests(unittest.TestCase):
    def setUp(self):
        self.land = object.__new__(vista.Land)
        self.land.ext = (-275.0, -225.0, 725.0, 775.0)
        self.land.edge = lambda e, s: 20 + 3 * np.sin(np.asarray(e) * 2 * math.pi / 16) + np.asarray(s) * .02

    def test_only_the_broad_level_of_the_border_reaches_outward(self):
        e = np.arange(0, 400, 4.0)
        rim = self.land.rim(e, np.full(e.shape, 775.0))
        self.assertLess(np.ptp(rim), .2)                              # the bumps along the border were 6 m high
        self.assertAlmostEqual(float(rim.mean()), 35.5, delta=.2)

    def test_the_rim_has_no_jump_round_a_corner(self):
        walk = np.array([(725 - t, 775.0) if t > 0 else (725.0, 775 + t) for t in np.arange(-60, 60, 2.0)])
        self.assertLess(np.abs(np.diff(self.land.rim(*walk.T))).max(), .3)


class PatternTests(unittest.TestCase):
    def test_cells_take_unrelated_pieces_of_the_sheet(self):
        i = np.arange(4000)
        k = vista._hash(i, i + 2881, i * 0 + 1, 93)
        u, v = (k & 0x3FF) / 1024, ((k >> 10) & 0x3FF) / 1024
        for q in (u, v):
            self.assertLess(abs(np.corrcoef(q[:-1], q[1:])[0, 1]), .05)
            self.assertGreater(len(np.unique(q)), 900)

    def test_leaf_litter_never_cuts_out_the_fruit_swatch(self):
        from tools.shuangjin.nature import atlas
        for u0, v0, _, _ in atlas.PERSIMMON["small"]:
            self.assertGreaterEqual(u0, .25)                          # column 0 has an orange patch in its corner


if __name__ == "__main__":
    unittest.main()
