"""Check the rubbed edge and riser joint on both freight stairs."""
import unittest

import numpy as np

from tools.shuangjin.arch import joinery
from tools.shuangjin.arch.landmarks import freight, kit
from tools.shuangjin.common import cache_data
from tools.shuangjin.common.meshkit import Mesh


FLIGHTS = ((0, 25, .27, .176, 22), (0, 7, .25, .175, 5), (-90, 17, .25, .175, 15))


class PortersStairs(unittest.TestCase):
    def boards(self, yaw, count, going, rise):
        original, trial = Mesh("boards"), Mesh("boards")
        joints = []
        for m, capture in ((original, None), (trial, joints)):
            joinery.stair(m, 0, 0, 0, rise * count, yaw, going=going, rise=rise, joints=capture)
            kit.finish(m, [(-20, 20, -20, 20, 20)], seed=23)
        self.assertEqual(len(joints), count - 1)
        self.assertEqual(cache_data.dumps(trial), cache_data.dumps(original))
        freight.finish(trial, joints)
        return original, trial, joints

    def test_only_the_loaded_edge_loses_its_film(self):
        for yaw, count, going, rise, _ in FLIGHTS:
            with self.subTest(yaw=yaw, count=count):
                original, trial, joints = self.boards(yaw, count, going, rise)
                noses = np.stack([t for t, r in joints]).reshape(count - 1, 5, 7)[:, 1:4]
                before, after = np.vstack(original.c), np.vstack(trial.c)
                changed = np.flatnonzero(np.any(before != after, axis=1))
                # The loaded part lies between the two quarter-width marks.
                np.testing.assert_array_equal(changed, np.stack(noses)[:, :, 2:5].ravel())
                np.testing.assert_array_equal(after[:, 2:], before[:, 2:])
                self.assertTrue((after[changed, 0] < before[changed, 0]).all())
                self.assertTrue((after[changed, 1] > before[changed, 1]).all())
                for edge in noses:
                    np.testing.assert_array_equal(after[edge[1, 3]], [0, 1, 0, 1])
                trial.v, trial.c = original.v, original.c
                self.assertEqual(cache_data.dumps(trial), cache_data.dumps(original))

    def test_only_open_joints_receive_a_deeper_riser(self):
        for yaw, count, going, rise, gaps in FLIGHTS:
            with self.subTest(yaw=yaw, count=count):
                original, trial, joints = self.boards(yaw, count, going, rise)
                before, after = np.vstack(original.v), np.vstack(trial.v)
                expected = before.copy()
                moved = 0
                for tread, riser in joints:
                    rear = before[tread[-7:], 2].min()
                    base = sorted(riser, key=lambda i: before[i, 2])[:4]
                    if before[base[0], 2] > rear:
                        expected[base, 2] = rear - .001
                        moved += 1
                    self.assertLessEqual(after[base, 2].max(), rear - .001)
                self.assertEqual(moved, gaps)
                np.testing.assert_array_equal(after, expected)

    def test_single_rise_has_no_tread_joint(self):
        original, trial, joints = self.boards(0, 1, .27, .176)
        self.assertEqual(joints, [])
        self.assertEqual(cache_data.dumps(trial), cache_data.dumps(original))


if __name__ == "__main__":
    unittest.main()
