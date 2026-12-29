"""The tool swings clear with the arm while its grip stays fixed."""
import unittest

import numpy as np

import core
from pose_rig import DIGITS, Rig, turn


class CarrySwing(unittest.TestCase):
    def test_carrier_elbow_behind_wrist(self):
        # A left arm with the carrier's reach. The packed grip and opposite
        # hand must keep their local rotations when solving the new stance.
        names = ['clavicle_l', 'upperarm_l', 'lowerarm_l', 'hand_l',
                 'lowerarm_twist_01_l', 'lowerarm_twist_02_l', 'hand_r']
        parents = ['', *names[:3], 'lowerarm_l', 'lowerarm_l', '']
        points = [(.14, 0., 1.45), (.306, 0., 1.43), (.56, 0., 1.22), (.73, -.13, 1.11),
                  (.62, -.04, 1.18), (.67, -.09, 1.15), (-.1, -.24, 1.32)]
        for row, digit in enumerate(DIGITS):
            for k in range(1, 4):
                parents.append('hand_l' if k == 1 else names[-1])
                names.append(f'{digit}_{k:02d}_l')
                points.append((.78 + .02 * k, -.16 + .015 * row, 1.1))
        rest = np.tile(np.eye(4), (len(names), 1, 1))
        rest[:, :3, 3] = points
        rig = Rig(names, parents, rest)
        rig.set('index_02_l', turn((0., 1., 0.), 60.))
        rig.set('hand_r', turn((1., 0., 0.), 25.))
        before = rig.turns.copy()
        finish = core.hook(20, 'finish')
        finish.stance(rig)
        shoulder, elbow, wrist = (rig.posed(name) for name in names[1:4])
        self.assertGreater(shoulder[2], elbow[2])
        self.assertGreater(elbow[2], wrist[2])
        self.assertGreater(elbow[1], wrist[1])
        np.testing.assert_array_equal(rig.turns[6:], before[6:])
        self.assertEqual(set(finish.CLIPS), {'Idle', 'Walk', 'Raise'})

    def test_close_passes_and_loop(self):
        for resident, side, close, clear in ((3, 'r', (15 / 34, .5), 0.), (20, 'l', (1 / 6, 5 / 6), .5)):
            with self.subTest(resident=resident):
                finish = core.hook(resident, 'finish')
                names = [f'{part}_{side}' for part in ('upperarm', 'lowerarm', 'hand', 'index_01')]
                rest = np.tile(np.eye(4), (len(names), 1, 1))
                rest[:, 2, 3] = [1.45, 1.14, .9, .84]
                rig = Rig(names, [''] + names[:-1], rest)
                rig.set(names[0], turn((1., 0., 0.), 12.))
                rig.set(names[-1], turn((1., 0., 0.), 60.))
                initial = rig.turns.copy()
                wrist = rig.posed(names[2])
                for t in (*close, clear):
                    rig.turns = initial.copy()
                    finish.walk(rig, t)
                    np.testing.assert_array_equal(rig.turns[1:], initial[1:])
                    if t == clear:
                        np.testing.assert_array_equal(rig.turns, initial)
                    else:
                        outward = (rig.posed(names[2]) - wrist)[0] * (1. if side == 'l' else -1.)
                        self.assertGreater(outward, .01)
                self.assertAlmostEqual(finish.angle(0.), finish.angle(1.))


if __name__ == '__main__':
    unittest.main()
