"""Check the estuary sightline and both returns without regenerating any meshes."""
import copy
import unittest

import numpy as np

from tools.shuangjin.common.frame import load_city
from tools.shuangjin.survey import ground, verify
from tools.shuangjin.survey.geom import resample, seg_dist


class CourtSurveyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = load_city()
        cls.ground = ground.load()

    def test_estuary_requires_both_openings(self):
        for yaw, distance in ((152.5, 255), (152.75, 400), (153.5, 370)):
            self.assertTrue(verify.court_water_ray(self.city, self.ground, yaw, distance))
        for name in ("SJ-03-court", "SJ-03-slip"):
            city = copy.deepcopy(self.city)
            opening = next(o for w in city["walls"] for o in w.get("openings", []) if o["id"] == name)
            opening["sill"] = 11.05
            self.assertFalse(verify.court_water_ray(city, self.ground, 152.75, 265), name)

    def test_offset_window_and_inlet_window(self):
        city = copy.deepcopy(self.city)
        openings = {o["id"]: o for w in city["walls"] for o in w.get("openings", [])}
        moon = openings["Slip window"]
        self.assertEqual(moon["shape"], "round")
        self.assertAlmostEqual(moon["head"] - moon["sill"], 2.2)
        for key in ("mesh_from", "mesh_to"):
            openings["SJ-03-court"][key][1] += 1
        self.assertFalse(verify.court_water_ray(city, self.ground, 152.75, 265))

    def test_returns_keep_full_lane_width_and_meet_ground(self):
        walk = next(st for st in self.city["streets"] if st["id"] == "ST-26")
        for name in ("Court reveal", "Slip reveal"):
            wall = next(w for w in self.city["walls"] if w["id"] == name)
            line = resample(np.array(wall["line"]), .05)
            e, s, _, base = line.T
            terrain = self.ground.surface(e, s)[0]
            self.assertLess(np.max(np.abs(terrain - base)), .10)
            clearance = min(seg_dist(a, b, e, s)[0].min() for a, b in zip(walk["points"], walk["points"][1:]))
            self.assertGreater(clearance, (walk["width"] + wall["thickness"]) / 2)

    def test_west_walk_keeps_its_clearance_from_the_beacon_line(self):
        ray = self.city["sightline"]
        walk = next(row for row in self.city["covers"] if row["id"] == "West walk")
        corners = [(walk["e"] + x, walk["s"] + y) for x in (0, walk["w"]) for y in (0, walk["d"])]
        gap = min(seg_dist(ray["from"], ray["to"], *corner)[0] for corner in corners)
        self.assertAlmostEqual(gap, 4.60, places=2)


if __name__ == "__main__":
    unittest.main()
