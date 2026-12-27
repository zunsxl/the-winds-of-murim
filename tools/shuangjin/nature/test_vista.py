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


class CoastalSpurTests(unittest.TestCase):
    def test_lantern_ward_the_estuary_and_the_flats_keep_their_levels(self):
        e = np.array([vista.WARD[0], -600., -2040., -5440., -5440., 3260., 3260., 2850.])
        s = np.array([vista.WARD[1], 330., -180., -1090., -1090., 630., 630., 2000.])
        z = np.array([6., -5., 53., -4., 25., 3., 8., 1000.])
        shore = np.array([-500., -250., -50., -300., 60., -7., 90., 860.])
        distance = np.hypot(e - CENTRE[0], s - CENTRE[1])
        np.testing.assert_array_equal(vista.coastal_spurs(e, s, z, shore, distance), z)

    def test_keep_the_beacon_gap_and_both_flanks(self):
        bearings = np.radians(np.arange(200, 227))[:, None]
        distances = np.arange(500., 6501., 50.)[None, :]
        e = vista.COURT[0] + distances * np.sin(bearings)
        s = vista.COURT[1] - distances * np.cos(bearings)
        distance = np.hypot(e - CENTRE[0], s - CENTRE[1])
        # Even on high, dry ground these folds must leave the islands' profile alone.
        z = np.full(e.shape, 100.)
        np.testing.assert_array_equal(vista.coastal_spurs(e, s, z, np.full(e.shape, 500.), distance), z)

    def test_two_high_shoulders_above_the_east_road_leave_a_saddle(self):
        e, s, h, *_ = VIEWS["SJ-05-ridge"]
        a = np.radians([97.5, 110., 125.])[:, None]
        r = np.arange(2420., 3970., 25.)[None, :]
        x, y = e + np.sin(a) * r, s - np.cos(a) * r
        distance = np.hypot(x - CENTRE[0], y - CENTRE[1])
        terrain = np.full(x.shape, 90.)
        hills = vista.coastal_spurs(x, y, terrain, np.full(x.shape, 1100.), distance)
        left, saddle, right = np.degrees(np.arctan2(hills - h - EYE, r)).max(axis=1)
        self.assertGreater(min(left, right), saddle + 3.)
        self.assertTrue((hills >= terrain).all())


class PatternTests(unittest.TestCase):
    def test_cells_take_unrelated_pieces_of_the_sheet(self):
        i = np.arange(4000)
        k = vista._hash(i, i + 2881, i * 0 + 1, 93)
        u, v = (k & 0x3FF) / 1024, ((k >> 10) & 0x3FF) / 1024
        for q in (u, v):
            self.assertLess(abs(np.corrcoef(q[:-1], q[1:])[0, 1]), .05)
            self.assertGreater(len(np.unique(q)), 900)

    def test_rock_and_growth_meet_in_one_tone_below_the_level_where_the_material_blends_them(self):
        """Whole cells of pale rock beside dark canopy looked like torn paper on the mountain behind the town."""
        from tools.shuangjin.surface.slots import SLOTS

        def tone(slot, paint, z):
            """The far colour of build_materials.py for one slot, vertex paint and height."""
            r, g, b = paint[:, :3].T
            up = smooth(260, 520, z)
            ridge = np.array([.06, .07, .055])                         # the same for every slot up there
            land = (np.array(SLOTS[slot]["p"]["vista"]) * (1 - up)[:, None] + ridge * up[:, None]) * ((1 - .45 * r) * (1 + .35 * g))[:, None]
            land = land + (land * [.78, 1.08, .70] - land) * (b * .6)[:, None]
            return land @ [.2126, .7152, .0722]
        # three cells in a row at each height: growth, rock, rock. The first two share an edge.
        z = np.repeat([60., 150., 300., 390., 600.], 8)
        q = np.array([[8 * k + i, 8 * k + i + 1, 8 * k + i + 5, 8 * k + i + 4] for k in range(5) for i in range(3)])
        col = np.tile([.45, .25, .85, 0.], (len(z), 1))
        for growth, name, before in ((0, "Moss", 3.), (1, "Turf", 1.4)):
            kind = np.tile([growth, 2, 2], 5)
            seam = vista.rock_seams(q, kind, z)
            self.assertEqual(set(np.flatnonzero(seam) % 4), {1})        # only the shared edge
            self.assertTrue((seam[z > 520] == 0).all())
            at = np.arange(len(z)) % 4 == 1
            low = at & (z < 200)
            step = lambda paint: tone("Rock_Cliff", paint(2), z) / tone(name, paint(growth), z)  # noqa: E731
            self.assertGreater(step(lambda kd: col)[low].min(), before)
            after = step(lambda kd: vista.meeting(col, seam, kd))
            self.assertLess(np.maximum(after, 1 / after)[at].max(), 1.75)
            self.assertLess(np.maximum(after, 1 / after)[low].max(), 1.35)
        np.testing.assert_array_equal(vista.meeting(col, seam, 3), col)

    def test_leaf_litter_never_cuts_out_the_fruit_swatch(self):
        from tools.shuangjin.nature import atlas
        for u0, v0, _, _ in atlas.PERSIMMON["small"]:
            self.assertGreaterEqual(u0, .25)                          # column 0 has an orange patch in its corner


if __name__ == "__main__":
    unittest.main()
