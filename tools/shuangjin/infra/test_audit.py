"""The verdict of the court audit, without Blender."""
import importlib
import sys
import unittest
from unittest.mock import MagicMock, patch


class CourtVerdictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.dict(sys.modules, {"mathutils": MagicMock(), "mathutils.bvhtree": MagicMock()}):
            cls.faults = staticmethod(importlib.import_module("tools.shuangjin.infra.audit").court_faults)

    def test_a_hidden_yard_with_a_water_view_passes(self):
        self.assertEqual(self.faults(1, [("crown +9.6", 0, 0), ("landing +7.2", 0, 0)]), [])

    def test_one_visible_point_at_any_height_fails_and_names_the_view(self):
        for floor, standing in ((1, 0), (0, 1)):
            fault, = self.faults(175, [("crown +9.6", 0, 0), ("landing +7.8", floor, standing)])
            self.assertIn(f"landing +7.8 sees {floor} floor cells and {standing} standing-height", fault)

    def test_a_blocked_water_view_fails(self):
        self.assertEqual(len(self.faults(0, [("crown +9.6", 0, 0)])), 1)


if __name__ == "__main__":
    unittest.main()
