"""Exercise the measured street sections without writing the survey or running Blender."""
import math
import unittest
from unittest.mock import patch

from tools.shuangjin.common.frame import load_city, load_plan
from tools.shuangjin.survey import build_city, ground, levels, shore, verify


class StairSurveyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = load_city()
        plan = load_plan()
        streets, stairs = build_city.build_streets(plan, levels.solve(plan), shore.land_rings())
        cls.survey = build_city.clean({"streets": streets, "stairs": stairs, "piers": build_city.piers(),
                                       "crossings": build_city.crossings(shore.land_rings())})

    def test_rebuilt_sections_match_delivery(self):
        for key, values in self.survey.items():
            with self.subTest(key=key):
                self.assertEqual(values, self.city[key])
        with patch.object(verify, "check", side_effect=lambda name, ok, message: self.assertTrue(ok, f"{name}: {message}")):
            verify.stairs(self.survey)

    def test_rise_limit_is_measured_between_landing_edges(self):
        f = levels.flight([0, 0, 0], [2.6, 0, 1.8], 10)
        self.assertTrue(verify.valid_flight(f))
        self.assertFalse(verify.valid_flight(dict(f, to=[2.6, 0, 1.801])))
        self.assertFalse(verify.valid_flight(dict(f, to=[2.6, 0, 2.0], rise=.2)))
        self.assertFalse(verify.valid_flight(dict(f, rise=.181)))
        for p, n in (([2.6, 0, 2.0], 10), ([2.5, 0, 1.8], 10), ([5, 0, 2.2], 13)):
            with self.assertRaises(ValueError):
                levels.flight([0, 0, 0], p, n)

    def test_repaired_stair_keeps_every_lot_approach(self):
        for lot in self.city["lots"]:
            e, s, z = lot["approach"]["to"]
            actual = build_city.street_height(self.survey["streets"], self.city["courts"], e, s)
            self.assertAlmostEqual(actual, z, delta=.002, msg=lot["id"])
        # D5-33 used to approach the side of a steep run. Its threshold now
        # meets the middle of a 1.5 m landing, clear of both flights.
        door = next(lot for lot in self.city["lots"] if lot["id"] == "D5-33")["approach"]["to"]
        lane = next(st for st in self.survey["streets"] if st["id"] == "ST-21b")
        points = lane["points"]
        self.assertTrue(any(p[2] == q[2] == door[2] and math.dist(p, door) >= .748 and math.dist(q, door) >= .748
                            and abs(math.dist(p, door) + math.dist(q, door) - math.dist(p, q)) < .001
                            for p, q in zip(points, points[1:])))

    def test_bridge_landing_is_the_final_tread(self):
        south = next(c for c in self.survey["crossings"] if c["id"] == "South")
        for f in south["flights"]:
            self.assertTrue(verify.valid_flight(f, bridge=True))
            self.assertFalse(verify.valid_flight(f))

    def test_pier_stairs_begin_beyond_quay(self):
        pier = next(p for p in self.survey["piers"] if p["id"] == "East quay pier")
        g = ground.load()
        self.assertTrue(verify.pier_stair_clear(pier, g))
        buried = dict(pier, line=[[e - 4.9, s, h] for e, s, h in pier["line"]])
        self.assertFalse(verify.pier_stair_clear(buried, g))


if __name__ == "__main__":
    unittest.main()
