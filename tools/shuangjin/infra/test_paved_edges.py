"""Every dangerous edge between two paved levels has masonry on it, and no route is narrowed by that masonry."""
import math
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import kit, paved_edges, streets
from tools.shuangjin.survey import ground
from tools.shuangjin.survey.forks import FORKS
from tools.shuangjin.survey.geom import door_point, seg_dist


class PavedEdgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city, cls.g = frame.load_city(), ground.load()
        parted = {f[0] for f in FORKS}                                    # those stand between two ways: test_forks.py
        cls.rows = [r for r in paved_edges.edges(cls.city, cls.g) if r["edge"] not in parted]

    def test_the_open_apron_edges_are_found_with_the_fall_on_the_left(self):
        for e, s in ((91.5, 241.0), (72.0, 260.3), (74.0, 298.4), (72.5, 301.8), (92.2, 222.4)):
            near = min(float(seg_dist(a[:2], b[:2], e, s)[0]) for r in self.rows for a, b in zip(r["line"], r["line"][1:]))
            self.assertLess(near, .6, (e, s))
        for r in self.rows[:-len(paved_edges.GAPS)]:
            a, b = np.array(r["line"][0]), np.array(r["line"][-1])
            left = np.array([(b - a)[1], -(b - a)[0]]) / math.dist(a[:2], b[:2])
            mid = np.array(r["line"][len(r["line"]) // 2])
            low, high = (float(self.g.surface(*(mid[:2] + left * k))[0]) for k in (.15, -.40))
            self.assertGreater(high - low, .12, r["id"])
            self.assertAlmostEqual(high + paved_edges.KERB, mid[2], delta=.06, msg=r["id"])

    def test_the_three_short_lips_have_a_kerb_and_the_doors_stay_open(self):
        rows = {r["edge"]: np.array(r["line"]) for r in self.rows}
        for name, (e, s), lip in (("D1-01 door ramp, west", (65.9, 254.0), .21), ("D1-01 door ramp, east", (68.1, 254.5), .21),
                                  ("D1-08 door path", (92.75, 228.9), .31), ("Market loop at the apron", (73.9, 273.6), .19)):
            line = rows[name]
            self.assertLess(min(float(seg_dist(a[:2], b[:2], e, s)[0]) for a, b in zip(line, line[1:])), .40, name)
            u = (line[-1] - line[0])[:2] / math.dist(line[0][:2], line[-1][:2])
            left = np.array([u[1], -u[0]])
            mid = (line[0] + line[1])[:2] / 2
            low, high = (float(self.g.surface(*(mid + left * k))[0]) for k in (.2, -.42))
            self.assertGreater(high - low, lip - .05, name)
            self.assertAlmostEqual(line[:2, 2].mean() - paved_edges.KERB, high, delta=.03, msg=name)
            self.assertAlmostEqual(line[:2, 3].mean(), low, delta=.02, msg=name)

    def test_no_wall_stands_on_a_way_a_door_path_or_a_recorded_wall(self):
        for r in self.rows:
            p = np.array(r["line"])
            for a, b in zip(p, p[1:]):
                for t in self.city["streets"]:
                    if t["kind"] == "deck":
                        continue
                    for u, v in zip(t["points"], t["points"][1:]):
                        d = min(float(seg_dist(u[:2], v[:2], *q[:2])[0]) for q in (a, (a + b) / 2, b))
                        self.assertGreater(d, t["width"] / 2 - .05, (r["id"], t["id"]))
                for x in self.city["lots"]:
                    d = min(float(seg_dist(door_point(x), x["approach"]["to"], *q[:2])[0]) for q in (a, (a + b) / 2, b))
                    self.assertGreater(d, x["approach"]["width"] / 2 + .24, (r["id"], x["id"]))      # the kerb is 25 cm deep

    def test_a_cheek_with_a_floor_above_the_treads_gets_a_rail(self):
        want = {("ST-05d-F1", -1), ("ST-05d-F2", 1), ("ST-05d-F2", -1), ("ST-47-F1", 1), ("ST-47-F1", -1), ("ST-53-F1", 1)}
        got = set()
        for f in self.city["stairs"]:
            if f["street"] == "ST-40a":
                continue
            a, b = sorted((np.array(f["from"], float), np.array(f["to"], float)), key=lambda p: p[2])
            ax, run = kit.Axis(*a[:2], *(b - a)[:2]), math.dist(a[:2], b[:2])
            x = np.linspace(-.25, run + .15, 9)
            nose = a[2] + (b[2] - a[2]) * np.clip(x / run, 0, 1)
            got |= {(f["id"], side) for side in (1, -1) if streets.floor_above(ax, x, nose, side, f["width"] / 2, self.g)}
        self.assertEqual(got, want)

    def test_the_boat_stair_rail_leaves_the_cart_road_open(self):
        f = next(q for q in self.city["stairs"] if q["id"] == "ST-47-F1")
        a, b = np.array(f["to"], float), np.array(f["from"], float)
        ax, run = kit.Axis(*a[:2], *(b - a)[:2]), math.dist(a[:2], b[:2])
        x = np.linspace(-.25, run + .15, 9)
        road = next(s["points"] for s in self.city["streets"] if s["id"] == "ST-01a")
        for side in (1, -1):
            lo, hi = streets.floor_above(ax, x, a[2] + (b[2] - a[2]) * np.clip(x / run, 0, 1), side, 1.5, self.g)
            end = streets.plan_of(np.array([ax(hi, side * 1.67, 0)]))[0]
            self.assertGreater(float(seg_dist(*road, *end)[0]), 1.0)             # half a 1.2 m load and a hand's width
            self.assertGreater(hi - lo, .6)

    def test_the_well_stair_rail_is_built_and_the_beacon_lane_stays_open(self):
        for street, flight, side, rail in (("ST-53", "ST-53-F1", 1, True), ("ST-05d", "ST-05d-F2", 1, False), ("ST-05d", "ST-05d-F2", -1, True)):
            city = frame.load_city()
            city["stairs"] = [f for f in city["stairs"] if f["id"] == flight]
            with patch.object(streets, "save") as save:
                streets.stairs(city, self.g, streets.Shelter(city), [], [])
            f = city["stairs"][0]
            a, b = sorted((np.array(f["from"], float), np.array(f["to"], float)), key=lambda p: p[2])
            m = save.call_args.args[2]
            timber = np.unique([i for q, k in zip(m.faces, m.fmat) if m.slots[k] == "Timber_Worn" for i in q]).astype(int)
            _, y, _ = kit.Axis(*a[:2], *(b - a)[:2]).local(np.vstack(m.v)[timber]).T
            self.assertEqual(bool((np.abs(y - side * (f["width"] / 2 + .17)) < .1).any()), rail, (flight, side))

    def test_the_mesh_covers_each_edge_and_its_collision_stops_a_wheel(self):
        with patch.object(paved_edges, "save") as save:
            self.assertEqual(paved_edges.build(self.city, self.g), ["SM_PavedEdges"])
        m = save.call_args.args[2]
        v = streets.plan_of(np.vstack(m.v))
        tops = np.vstack(m.v)[:, 2]
        for r in self.rows:
            for e, s, top, _ in r["line"]:
                near = np.hypot(v[:, 0] - e, v[:, 1] - s) < .75
                self.assertTrue(near.any(), r["id"])
                self.assertGreater(tops[near].max(), top - .05, r["id"])
        self.assertGreaterEqual(len(m.hulls), len(self.rows))


if __name__ == "__main__":
    unittest.main()
