"""Fast regressions for the two rise failures found in the ordinary shells."""
import unittest

import numpy as np

from tools.shuangjin.arch import check_stairs, joinery
from tools.shuangjin.arch.geo import Fast
from tools.shuangjin.arch.houses import House
from tools.shuangjin.common import frame


class StairTests(unittest.TestCase):
    def test_worn_timber_reaches_highest_board(self):
        mesh = Fast("test", 1)
        run = joinery.stair(mesh, 0, 0, 0, 4)
        self.assertAlmostEqual(run, 5.72)
        faces = np.asarray([f for f, slot in zip(mesh.faces, mesh.fmat)
                            if len(f) == 4 and mesh.slots[slot] == "Timber_Worn"])
        steps = check_stairs.profile(np.vstack(mesh.v)[faces], .28)
        self.assertEqual(len(steps), 22)
        self.assertLessEqual(check_stairs.measure(steps, 0, 4.004), .18)
        # The old final tread had a full centimetre of wear below its centre.
        steps[-1][1][3, 1] = 4 * 22 / 23 - .010
        with self.assertRaisesRegex(ValueError, "rise"):
            check_stairs.measure(steps, 0, 4.004)

    def test_single_stone_step_boundary(self):
        self.assertEqual(joinery.stone_risers(.180, .17), 1)
        self.assertEqual(joinery.stone_risers(.181, .17), 2)

    def test_open_step_does_not_count_as_supported(self):
        mesh = Fast("test", 1)
        joinery.stone_steps(mesh, 0, 0, 0, -.45, 2, cheeks=False)
        faces = np.vstack(mesh.v)[np.asarray([f for f in mesh.faces if len(f) == 4])]
        open_steps = faces[np.ptp(faces[:, :, 2], axis=1) != 0]
        with self.assertRaisesRegex(ValueError, "solid bases"):
            check_stairs.check_support(open_steps, 2, {}, np.eye(3))

    def test_downhill_end_of_civic_porch(self):
        lot = next(q for q in frame.load_city()["lots"] if q["id"] == "D3-47")
        house = House(lot)
        x, y, width = .54, -house.D / 2 - .05, 2.68
        foot, base, going, reserved = house.front_flight(x, y, width)
        count = joinery.stone_risers(-foot, .17)
        self.assertEqual(count, 5)
        self.assertLess((count - 1) * going, reserved)
        self.assertLess(base, foot)
        for dx in np.linspace(-width / 2, width / 2, 13):
            grade = house.ground(x + dx, y - (count - 1) * going - .15)
            self.assertLessEqual(foot * (count - 1) / count - grade, .18)


if __name__ == "__main__":
    unittest.main()
