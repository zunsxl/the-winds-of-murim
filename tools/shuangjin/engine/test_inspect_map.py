"""Saved instances must stand where the tables put them, inside the bounds the tables give. Unreal is stubbed."""
import importlib
import sys
import unittest
from unittest.mock import MagicMock, patch

STOCK = {"SM_Post": dict(min=[-.1, -.2, 0], max=[.1, .2, 2], group="Street"),
         "SM_Ridge": dict(min=[-900, -900, 0], max=[900, 900, 90], group="Vista")}
ROWS = [dict(mesh="SM_Post", at=[100 * i, 0, 50], yaw=90, group="Street") for i in range(5)]


def load():
    with patch.dict(sys.modules, {"unreal": MagicMock(), "ue_util": MagicMock()}):
        sys.modules.pop("tools.shuangjin.engine.inspect_map", None)
        return importlib.import_module("tools.shuangjin.engine.inspect_map")


class Placement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inspect = load()

    def found(self, rows=ROWS):
        out = {}
        for r in rows:
            out.setdefault(r["mesh"], []).append((*r["at"], r["yaw"]))
        return out

    def test_right_places_pass_in_any_order(self):
        self.assertEqual(self.inspect.misplaced(ROWS, self.found(ROWS[::-1])), {})
        near = [dict(r, at=[r["at"][0] + .4, .3, 50], yaw=-270) for r in ROWS]
        self.assertEqual(self.inspect.misplaced(ROWS, self.found(near)), {})

    def test_a_right_count_in_the_wrong_places_fails(self):
        moved = [*ROWS[1:], dict(ROWS[0], at=[0, 700, 50])]
        self.assertEqual(self.inspect.misplaced(ROWS, self.found(moved)), {"SM_Post": 1})
        self.assertEqual(self.inspect.misplaced(ROWS, self.found([*ROWS[1:], ROWS[1]])), {"SM_Post": 1})  # doubled
        turned = [*ROWS[1:], dict(ROWS[0], yaw=0)]
        self.assertEqual(self.inspect.misplaced(ROWS, self.found(turned)), {"SM_Post": 1})
        self.assertEqual(self.inspect.misplaced(ROWS, {}), {"SM_Post": 5})

    def test_bounds_come_from_the_tables_and_a_difference_is_a_fault(self):
        lo, hi = self.inspect.table_bounds([*ROWS, dict(mesh="SM_Ridge", at=[0, 0, 0], yaw=0, group="Vista")], STOCK)
        for got, want in zip((*lo, *hi), (-20, -10, 50, 420, 10, 250)):
            self.assertAlmostEqual(got, want)
        self.assertEqual(self.inspect.bounds_faults(lo, hi, lo, hi), [])
        self.assertEqual(len(self.inspect.bounds_faults(lo, hi, lo, [hi[0] + 5000, *hi[1:]])), 1)
        self.assertTrue(self.inspect.bounds_faults(lo, hi, [1e12] * 3, [-1e12] * 3))  # nothing drawn


if __name__ == "__main__":
    unittest.main()
