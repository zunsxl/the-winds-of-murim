"""The landward side of the long bank wall on the approach to the beacon."""
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.infra import bank_stone, walls


class BankFaceTests(unittest.TestCase):
    def test_only_the_wide_cap_joint_leaks(self):
        caps = np.array([[0., .92], [.932, 1.60], [1.619, 2.54]])
        u = np.array([.926, 1.6095, 1.6095])
        down = np.array([.15, .15, 1.83])
        wet = bank_stone.seepage(u, down, caps)
        self.assertLess(wet[0], .01)
        self.assertGreater(wet[1], .8)
        self.assertLess(wet[2], .4)
        np.testing.assert_array_equal(bank_stone.seepage(u, down, caps[::-1]), wet)

    def test_the_laid_stones_cast_the_same_outline(self):
        def build():
            m = walls.Mesh("bank")
            b = walls.Length(0, 8.24, np.array([[277., 271.]]), np.array([-1., 0.]),
                             np.array([0., 1.]), lambda _: 10., 3.15)
            rng = np.random.default_rng(277)
            caps = walls.coping(m, b.r, lambda _: b.top, rng, .95, .16, .10)
            walls._beacon_length(m, b, lambda *_: 10., rng, caps)
            return m

        with patch.object(bank_stone, "facing") as baseline:
            before = build()
        with patch.object(bank_stone, "facing", wraps=bank_stone.facing) as trial:
            after = build()
        np.testing.assert_array_equal(np.vstack(before.v), np.vstack(after.v))
        np.testing.assert_array_equal(np.vstack(before.fuv), np.vstack(after.fuv))
        np.testing.assert_array_equal(before.hulls, after.hulls)
        self.assertEqual((before.faces, before.fmat, before.slots), (after.faces, after.fmat, after.slots))
        c0, c1 = np.vstack(before.c), np.vstack(after.c)
        np.testing.assert_array_equal(c0[:, 3], c1[:, 3])
        changed = np.any(c0 != c1, axis=1)
        self.assertTrue(changed.any())
        self.assertEqual({after.slots[k] for f, k in zip(after.faces, after.fmat)
                          if any(changed[i] for i in f)}, {"Stone_Ashlar"})
        # A worn rim and deeper recess occur on the same piece. Quiet rims
        # lose polish. No neighbouring ground or coping carries the new paint.
        delta = trial.call_args.args[1] - baseline.call_args.args[1]
        worn = (delta[..., 0] < 0) & (delta[..., 1] > .10)
        recess = (delta[..., 0] > .10) & (delta[..., 2] > .04)
        self.assertTrue((worn.any(1) & recess.any(1)).any())
        self.assertTrue((delta[..., 1] < -.04).any())
        self.assertEqual(changed.sum(), np.any(delta != 0., axis=2).sum())


if __name__ == "__main__":
    unittest.main()
