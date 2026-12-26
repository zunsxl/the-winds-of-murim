"""Every timber flight in the landmarks can be entered and left with a load. BuiltStairs needs no export, StagedStairs does."""
import unittest
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from tools.shuangjin.arch.landmarks import check_stairs, doorways, stairways

NAMES = [n for n, _ in stairways.LOT.values()]


def room(foot_gap):
    """A floor 6 m square, walled on the west side, with a post foot_gap metres from that wall."""
    def slab(x0, y0, x1, y1, z0, z1):
        p = np.array([[x, y, z] for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], float)
        f = [(4, 5, 6, 7), (3, 2, 1, 0), *[(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]]
        return doorways.triangles(f, p)
    return np.concatenate([slab(0, 0, 6, 6, -.1, 0), slab(-.1, 0, 0, 6, 0, 3), slab(foot_gap, 2.9, 6, 3.1, 0, 3)])


class RouteWidth(unittest.TestCase):
    def test_measures_a_known_gap(self):
        for gap in (.3, 1.2, 1.6):
            found, at = stairways.width(room(gap), 0, (.1, 4, gap, 5), (3, 1))
            self.assertLessEqual(found, gap + stairways.CELL)
            self.assertGreaterEqual(found, gap - 3 * stairways.CELL)
            self.assertLess(abs(at[1] - 3), .8)

    def test_closed_wall_gives_no_route(self):
        self.assertEqual(stairways.width(room(-.05), 0, (1, 4, 2, 5), (3, 1))[0], 0)


class StairChecks:
    def test_foot_and_head_admit_a_carrier(self):
        self.assertEqual(sum(map(len, self.found.values())), len(check_stairs.TIMBER))
        for name, rows in self.found.items():
            for r in rows:
                with self.subTest(landmark=name, flight=r["flight"]):
                    self.assertTrue(r["ok"], f"foot {r['foot']:.2f} m near {r['at'][0]}, head {r['head']:.2f} m near {r['at'][1]}")

    def test_customs_approach(self):
        # The first flight of 24 began 0.32 m from the west wall. The hall door on the way is 1.6 m wide and reads up to 5 cm short.
        low, high = self.found["customs"]
        self.assertGreater(low["foot"], 1.55)
        self.assertGreater(min(low["head"], high["foot"]), 1.9)     # a landing as deep as the stair is wide

    def test_customs_stair_is_two_metres_wide(self):
        # The primary stair rule in architecture.md. The lower flight was once 1.6 m.
        for r in self.found["customs"]:
            self.assertGreaterEqual(round(r["clear"], 3), 2.0, r["flight"])


class BuiltStairs(StairChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ProcessPoolExecutor(4) as ex:
            cls.found = dict(zip(NAMES, ex.map(stairways.measured, NAMES)))


class StagedStairs(StairChecks, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.found = {n: stairways.survey(doorways.staged(i), n) for n, i in stairways.LOT.values()}


if __name__ == "__main__":
    unittest.main()
