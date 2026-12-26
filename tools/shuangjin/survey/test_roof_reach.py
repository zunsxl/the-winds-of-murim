"""The roof figures quoted in docs/flight-baseline.md."""
import unittest

import numpy as np

from tools.shuangjin.common.frame import load_city
from tools.shuangjin.survey.roof_reach import MOVES, Move, gaps, links, roofs, spread


class MoveTests(unittest.TestCase):
    def test_a_level_leap_matches_the_movement_baseline(self):
        self.assertAlmostEqual(Move().reach(0), 5.33, places=2)

    def test_a_landing_above_the_top_of_the_move_is_refused(self):
        self.assertEqual(Move(2, 4).reach(-3.5), -1.0)
        self.assertGreater(Move(2, 4).reach(-3.3), 0)

    def test_a_glide_covers_its_ratio_for_each_metre_down(self):
        self.assertAlmostEqual(Move(2, 4).reach(10) - Move(2, 4).reach(0), 40)


class CityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = roofs(load_city())
        cls.gap, cls.wall = gaps(cls.rows)
        cls.island = np.array([r["island"] for r in cls.rows])

    def two_way(self, name):
        ok = links(self.rows, self.gap, self.wall, MOVES[name])
        out = np.array([spread(ok, i) for i in range(len(ok))])
        return int((out & out.T).sum(1).max())

    def test_two_steps_and_a_short_glide_join_the_mainland_roofs(self):
        moves = ("Leap", "1 step, glide 4:1", "2 steps", "2 steps, glide 4:1", "2 steps, hang, glide 4:1")
        self.assertEqual([self.two_way(n) for n in moves], [6, 19, 126, 165, 172])

    def test_only_the_tower_clears_the_channel_at_four_to_one(self):
        for name in ("2 steps, glide 4:1", "2 steps, hang, glide 4:1"):
            with self.subTest(name):
                ok = links(self.rows, self.gap, self.wall, MOVES[name])
                over = ok[:, self.island].any(1) & ~self.island
                self.assertEqual([r["id"] for r, hit in zip(self.rows, over) if hit], ["D6-02"])


if __name__ == "__main__":
    unittest.main()
