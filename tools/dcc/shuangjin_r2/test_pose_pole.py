"""Pole contact through a moving shoulder, without Blender or asset files."""
import unittest
from unittest import mock

import numpy as np

import core
from pose_clips import Pole
from pose_rig import Rig, turn


class PoleContact(unittest.TestCase):
    def setUp(self):
        names = ['chest', 'upperarm_r', 'lowerarm_r', 'hand_r', 'middle_02_r']
        rest = np.tile(np.eye(4), (len(names), 1, 1))
        rest[:, :3, 3] = [(0., 0., 1.4), (-.18, 0., 1.4), (-.25, .06, 1.13),
                           (-.33, -.13, 1.2), (-.33, -.21, 1.2)]
        self.rig = Rig(names, [''] + names[:-1], rest)
        # The angled rim starts fractionally below the ground.
        self.points = np.array([[-.34, -.21, -.0004], [-.32, -.21, .0004], [-.38, -.24, 1.8]])
        self.pole = Pole(self.rig, 'r', self.points, height=.034, outward=.07, forward=.02)

    def test_carriers_keep_the_pole_hand_out_of_the_arm_swing(self):
        for resident, tool in ((15, 'staff'), (24, 'glaive')):
            pose = core.settings(resident, 'pose')
            prop, clips = pose['props'][tool], pose['clips']
            self.assertTrue(prop['planted'])
            self.assertGreater(prop['carry']['height'], .008)
            held = clips['walk']['hold']
            self.assertTrue(held is True or prop['hand'] in held)
            self.assertNotIn(prop['hand'], clips['raise'])

    def motion(self, t, walk):
        w = self.rig
        w.reset()
        k = 2. * np.pi * t
        w.set('chest', turn((0., 0., 1.), 4. * np.cos(k)), (.014 * np.sin(k), 0., -.06 if walk else .003))
        chest = w.world()[0].copy()
        self.pole.solve(w, t if walk else None)
        np.testing.assert_array_equal(w.world()[0], chest)
        np.testing.assert_array_equal(w.turns[-1], np.eye(3))
        m = w.world()[w.ids['hand_r']]
        return self.points @ m[:3, :3].T + m[:3, 3]

    def test_planted_during_turn(self):
        for t in np.linspace(0., 1., 13):
            placed = self.motion(t, False)
            np.testing.assert_allclose(placed[:, :2], self.points[:, :2], atol=1e-8)
            self.assertTrue(0. <= placed[:, 2].min() < .0002)

    def test_repeated_grip_does_not_add_curl(self):
        axis = (1., 0., 0.)
        self.rig.set('middle_02_r', turn(axis, 40.))
        with mock.patch('pose_clips.maths.Hand') as hand:
            hand.return_value.flex_axis.return_value = axis
            for _ in range(2):
                pole = Pole(self.rig, 'r', self.points, .03, .025, .035, curl={'middle': 40.8})
                pole.solve(self.rig)
                np.testing.assert_allclose(self.rig.turns[-1], turn(axis, 40.8))

    def test_walk_carries_the_whole_rim_clear_and_loops(self):
        poses = np.array([self.motion(t, True) for t in np.linspace(0., 1., 35)])
        z = poses[:, :, 2].min(axis=1)
        self.assertGreater(z.min(), .025)
        self.assertLess(z.max(), .043)
        self.assertGreater(np.ptp(z), .014)
        np.testing.assert_allclose(poses[0], poses[-1], atol=1e-8)


if __name__ == '__main__':
    unittest.main()
