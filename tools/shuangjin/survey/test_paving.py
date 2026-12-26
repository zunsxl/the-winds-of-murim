"""One finished level wherever two streets, two legs of a bend or a stair and a court share the same ground."""
import unittest

import numpy as np

from tools.shuangjin.common.frame import load_city
from tools.shuangjin.survey import ground
from tools.shuangjin.survey.geom import inside


class PavingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city, cls.g = load_city(), ground.load()

    def patch(self, e, s, half=2.5, step=.05):
        x, y = np.meshgrid(np.arange(e - half, e + half, step), np.arange(s - half, s + half, step))
        return (x, y, *self.g.surface(x, y))

    def worst(self, e, s, half=2.5):
        """Largest rise between street points 5 cm apart."""
        _, _, h, z = self.patch(e, s, half)
        street = z == 3
        return max(float(np.abs(np.diff(h, axis=k))[(street[1:] & street[:-1]) if k == 0 else (street[:, 1:] & street[:, :-1])].max(initial=0))
                   for k in (0, 1))

    def test_a_tight_bend_has_no_step_between_its_two_grades(self):
        for e, s in ((327.9, 154.0), (310.2, 133.6), (352.9, 121.2), (339.4, 99.7)):      # 48 to 66 cm before
            self.assertLess(self.worst(e, s), .08, (e, s))

    def test_streets_join_without_a_step_at_the_corner(self):
        for e, s in ((245.2, 136.6), (249.0, 104.0), (267.2, 328.0), (407.3, 26.7), (236.6, 370.0), (386.3, 78.9), (318.3, 347.2),
                     (249.6, 417.4), (341.4, 95.4), (250.9, 112.2), (123.0, 214.9), (273.8, 157.9), (218.0, 453.1)):     # 19 to 28 cm before
            self.assertLess(self.worst(e, s, 1.0), .14, (e, s))

    def test_the_cart_road_falls_evenly_to_the_head_of_the_boat_stair(self):
        a, b = np.array([279., 165.]), np.array([271., 208.])
        t = np.linspace(.9, 1, 220)[:, None]
        for off in (-.6, 0, .6):
            q = a + (b - a) * t + np.array([.983, .183]) * off
            q = q[q[:, 0] > 271.02]                                                        # beyond the head lies the stair itself
            h, z = self.g.surface(*q.T)
            self.assertTrue(np.isin(z, (3, 5)).all())
            self.assertLess(np.abs(np.diff(h)).max(), .02)                                 # 10 cm on the centreline before
        self.assertAlmostEqual(float(self.g.surface(271.05, 208)[0]), 10.8, delta=.01)

    def test_a_stair_beside_a_court_keeps_its_whole_width(self):
        # The Well court lay over the western metre of ST-53, 2.1 m above the lowest tread.
        for s in (156.5, 157.5, 158.5, 159.5):
            h, z = self.g.surface(np.array([366.1, 366.5, 367.4, 368.7]), np.full(4, s))
            self.assertTrue((z == 4).all(), s)
            self.assertLess(np.ptp(h), .08)                  # the flight runs 2 degrees off north
        self.assertEqual(int(self.g.surface(365.6, 158.5)[1]), 5)

    def test_the_well_court_gives_up_only_the_strip_drawn_over_the_stair(self):
        """Approved by the owner on 26 December 2026: 4.95 m2 between the first riser of ST-53 and the south edge of the court."""
        outline = np.array([(366.07, 155.14), (367, 155.18), (367, 160), (365.88, 160), (365.93, 158.74)])
        for c in self.g.courts:
            e, s = (q.ravel() for q in np.meshgrid(np.arange(c["e"] + .025, c["e"] + c["w"], .05), np.arange(c["s"] + .025, c["s"] + c["d"], .05)))
            lost = self.g._sunk(e, s, c["h"])
            if c["id"] != "Well":
                self.assertFalse(lost.any(), c["id"])
                continue
            self.assertAlmostEqual(lost.sum() * .0025, 4.95, delta=.10)
            wrong = lost != inside(outline, e, s)
            self.assertLess(wrong.sum() * .0025, .10)                      # nothing beyond the recorded outline
            z = self.g.surface(e, s)[1]
            np.testing.assert_array_equal(z == 4, lost)
            self.assertTrue((z[~lost] == 5).all())

    def test_every_drawn_level_and_every_flight_stays_where_it_was(self):
        for st in self.city["streets"]:
            if st["kind"] == "deck":
                continue
            p = np.array(st["points"], float)
            h, z = self.g.surface(p[:, 0], p[:, 1])
            ok = np.isin(z, (3, 4)) & (st["kind"] != "stair")
            self.assertLess(np.abs(h - p[:, 2])[ok].max(initial=0), .06, st["id"])
        for f in self.city["stairs"]:
            a, b = np.array(f["from"], float), np.array(f["to"], float)
            t = np.linspace(.05, .95, 9)[:, None]
            q = a + (b - a) * t
            h, z = self.g.surface(q[:, 0], q[:, 1])
            if (z == 4).all() and f["id"] != "ST-05d-F2":      # its last treads meet two lanes on the beacon terrace, as before
                np.testing.assert_allclose(h, q[:, 2], atol=.012, err_msg=f["id"])


if __name__ == "__main__":
    unittest.main()
