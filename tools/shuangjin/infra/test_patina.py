"""Painted wear and silt on hand-laid public stone."""
import unittest

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import kit, patina, stone


def strip(slot="Stone_Paver", broken=.15):
    """Five rows at the centre line, wheel gauge and shoulders of a six-metre way."""
    m = kit.Mesh("wear")
    centres = np.array([kit.P(40. + x, 220. + y, 8.) for y in (-2.2, -.78, 0., .78, 2.2) for x in range(-6, 7)])
    q = centres[:, None] + np.array([[-.44, -.23, 0.], [.44, -.23, 0.], [.44, .23, 0.], [-.44, .23, 0.]])
    stone.slabs(m, q, mat=slot, color=(.26, .15, .08, .41), rough=0., vary=0., broken=broken, seed=13)
    m.hull_box(kit.P(40., 220., 7.75), (14., 6., .5))
    return m


def paint(m, cart=False):
    patina.finish(m, frame.load_city(), (np.array([[30., 220.], [50., 220.]]), 3., cart))
    return np.vstack(m.c)


def centres(m, colours):
    """Sample only interiors, at least 8 cm from the original edge."""
    p = np.vstack(m.v) - kit.P(40., 220., 8.)
    inside = np.abs(p[:, 0] - np.rint(p[:, 0])) < .36
    return [colours[inside & (np.abs(np.abs(p[:, 1]) - y) < .15)] for y in (0., .78, 2.2)]


class UseTests(unittest.TestCase):
    def test_wheels_and_feet_follow_different_tracks(self):
        a, b = strip(), strip()
        foot, shoulder, verge = centres(a, paint(a))
        centre, wheel, outside = centres(b, paint(b, True))
        self.assertGreater(foot[:, 1].mean(), shoulder[:, 1].mean())
        self.assertLess(foot[:, 0].mean(), verge[:, 0].mean())
        self.assertGreater(wheel[:, 1].mean(), centre[:, 1].mean())
        self.assertGreater(wheel[:, 1].mean(), outside[:, 1].mean())
        self.assertGreater(np.std(foot[:, 0]), .02)  # different flags under the same feet

    def test_chips_hold_silt_and_keep_the_original_surface(self):
        m = strip(broken=1.)
        p = np.vstack(m.v)
        old, faces, uv = np.vstack(m.c), list(m.faces), np.vstack(m.fuv)
        hull = np.vstack(m.hulls)
        new = paint(m)
        inset = (p[:, 2] > 7.96) & (p[:, 2] < 7.982)
        self.assertTrue(inset.any())
        self.assertGreater(new[inset, 0].mean(), old[inset, 0].mean() + .1)
        self.assertTrue(np.array_equal(new[:, 3], old[:, 3]))
        self.assertTrue(np.array_equal(new, paint(strip(broken=1.))))
        self.assertTrue(np.array_equal(np.vstack(m.v), p))
        self.assertTrue(np.array_equal(np.vstack(m.hulls), hull))
        self.assertEqual(m.faces, faces)
        self.assertTrue(np.array_equal(np.vstack(m.fuv), uv))

    def test_no_new_drains_or_gravel_paint(self):
        m = strip("Stone_Step")
        old = np.vstack(m.c)
        new = paint(m)
        drain = old[:, 0] >= .42
        self.assertTrue(drain.any())
        self.assertTrue(np.array_equal(old[drain], new[drain]))
        self.assertFalse((new[~drain, 0] >= .42).any())
        m = strip("Gravel")
        self.assertTrue(np.array_equal(np.vstack(m.c), paint(m)))


if __name__ == "__main__":
    unittest.main()
