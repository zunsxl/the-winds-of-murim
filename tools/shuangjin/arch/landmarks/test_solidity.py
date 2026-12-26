"""Nothing a walker can see at body height lets them through."""
import unittest
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from tools.shuangjin.arch.landmarks import solidity
from tools.shuangjin.arch.landmarks.build import NAMES
from tools.shuangjin.common.meshkit import Mesh


class SolidityTests(unittest.TestCase):
    def test_finds_a_screen_without_collision(self):
        m = Mesh("probe")
        m.box((0, 0, -.05), (6, 6, .1), "Timber_Worn")
        m.box((0, 0, 1), (2, .06, 2), "Timber_Dark")
        v = np.vstack(m.v)
        place = {"parts": {"probe": solidity.doorways.triangles(m.faces, v)}, "hulls": [], "levels": [0.0], "rooms": [{"floor": 0, "rect": [-3, -3, 3, 3]}]}
        (level, box, parts), = solidity.survey(place)
        self.assertEqual((level, parts), (0.0, ["probe"]))
        self.assertAlmostEqual(box[2] - box[0], 2, delta=.1)
        m.hull_box((0, 0, 1), (2, .06, 2))
        self.assertEqual(solidity.survey({**place, "hulls": m.hulls}), [])

    def test_landmarks_are_solid(self):
        with ProcessPoolExecutor(4) as ex:
            for name, rows in zip(NAMES, ex.map(solidity.measured, NAMES)):
                with self.subTest(landmark=name):
                    self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
