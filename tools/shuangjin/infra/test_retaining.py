"""Every recorded retaining wall is built or held by the cheek of a flight. Plain Python, no meshes."""
import math
import unittest

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import walls
from tools.shuangjin.infra.streets import Strip
from tools.shuangjin.survey import ground
from tools.shuangjin.survey.geom import door_point

# The survey steps the edge of the well court across the stair street ST-53. The steps are the way through.
OPENINGS = {"RW-067": 3.4}


def length(p):
    return float(np.linalg.norm(np.diff(np.asarray(p)[:, :2], axis=0), axis=1).sum())


class RetainingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = frame.load_city()
        cls.ways, cls.cheeks = walls.ways_and_cheeks(cls.city)
        cls.rows = [r for r in cls.city["retaining"] if r["kind"] not in ("bund", "kerb")]
        cls.built = {r["id"]: walls.wall_parts(r["line"], cls.ways, cls.cheeks) for r in cls.rows}

    def test_every_recorded_wall_is_built_or_held_by_a_cheek(self):
        """Walls on the edge of a street, a rest or a landing used to be dropped with those beside the flights: 380 m of them."""
        total = 0.
        for r in self.rows:
            parts, why = self.built[r["id"]]
            opening = .2 * np.sum(why == "opening")
            self.assertLessEqual(opening, OPENINGS.get(r["id"], 0.), r["id"])
            # A stub shorter than a stone is not laid. It has to touch the cheek that takes over from it.
            for p in (p for p in parts if length(p) < .25):
                ends = p[[0, -1], :2]
                self.assertLess(min(np.abs(c.sdf(ends)).min() for c in self.cheeks), .25, f"{r['id']} at {ends[0]}")
            total += sum(map(length, parts))
        self.assertGreater(total, 7900.)

    def test_only_a_flight_holds_its_own_ground(self):
        for r in self.rows:
            line = np.array(r["line"], float)
            for p, q in zip(line, line[1:]):
                mid = (p + q)[:2] / 2
                if min(c.sdf(mid[None])[0] for c in self.cheeks) < .3 or r["id"] in OPENINGS:
                    continue
                got = np.vstack(self.built[r["id"]][0])[:, :2]
                self.assertLess(np.linalg.norm(got - mid, axis=1).min(), math.dist(p[:2], q[:2]) / 2 + .7, f"{r['id']} at {mid.round(1)}")

    def test_built_walls_stand_outside_the_ways_and_the_doors(self):
        pts = np.vstack([(p[1:, :2] + p[:-1, :2]) / 2 for parts, _ in self.built.values() for p in parts])
        self.assertGreater(min(w.sdf(pts).min() for w in self.ways), 0.)
        for lot in self.city["lots"]:
            a, b = np.array(door_point(lot)), np.array(lot["approach"]["to"][:2], float)
            if math.dist(a, b) > .05:
                self.assertGreater(Strip([a, b], 1.6).sdf(pts).min(), 0., lot["id"])

    def test_no_wall_doubles_a_cheek(self):
        pts = np.vstack([(p[1:, :2] + p[:-1, :2]) / 2 for parts, _ in self.built.values() for p in parts])
        self.assertGreater(min(c.sdf(pts).min() for c in self.cheeks), 0.)

    def test_no_wall_stands_up_like_a_slab_in_open_ground(self):
        """RW-214, RW-077 and some eighty short lengths stood up to 3 m over the soil on both sides."""
        built, bare = 0., []
        for r in self.rows:
            for part in self.built[r["id"]][0]:
                if len(part) < 2:
                    continue
                for low in walls.settled(part, ground.height, ground.on_land):
                    built += length(low)
                    d = np.gradient(low[:, :2], axis=0)
                    left = np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
                    k = slice(2, -2)
                    behind = np.max([ground.height(*(low[k, :2] - left[k] * o).T) for o in (.45, .7, 1.)], axis=0)
                    dry = np.min([ground.on_land(*(low[k, :2] - left[k] * o).T) for o in (.45, .7, 1.)], axis=0) > 0
                    bare += (low[k, 2] - .15 - behind)[dry].tolist()
        self.assertLess(np.mean(np.array(bare) > .75), .002)
        self.assertGreater(built, 7840.)  # it trims walls, it does not take them away

    def test_the_upstands_on_the_quay_stay(self):
        """RW-474 and RW-476 hold a ridge of earth half a metre wide in front of the water. Past it the ground drops 6 m."""
        for name in ("RW-474", "RW-476"):
            parts = [p for p in self.built[name][0] if len(p) > 1]
            low = [q for p in parts for q in walls.settled(p, ground.height, ground.on_land)]
            self.assertAlmostEqual(sum(map(length, low)), sum(map(length, parts)), delta=.05, msg=name)

    def test_a_top_follows_the_ground_it_holds(self):
        wall = np.array([[0., 0., 3., 1.], [10., 0., 3., 1.]])  # going east the low side, on the left, is north
        bank = lambda e, s: np.where(np.asarray(s) > 0, np.where(np.asarray(e) < 5, 2.85, np.where(np.asarray(e) < 7.5, 2., 1.1)), 1.)  # noqa: E731
        got = walls.settled(wall, bank)
        self.assertEqual(len(got), 1)
        self.assertAlmostEqual(got[0][0, 2], 3.)
        self.assertAlmostEqual(got[0][-1, 0], 7.25, delta=.6)
        self.assertLess(got[0][-1, 2], 2.4)
        self.assertLess(np.abs(np.diff(got[0][:, 2]) / np.diff(got[0][:, 0])).max(), .61)
        same = walls.settled(wall, lambda e, s: np.where(np.asarray(s) > 0, 2.85, 1.))
        np.testing.assert_array_equal(same[0], wall)

    def test_a_bend_has_one_guard_and_no_bunched_posts(self):
        row = {"guard": True}
        bend = [walls.Run([[*p, 4., 2.], [*q, 4., 2.]]) for p, q in (((0, 0), (3, 0)), ((3, 0), (3.2, .3)), ((3.2, .3), (3.2, 4)))]
        apart = walls.Run([[9, 0, 4., 2.], [9, .5, 4., 2.]])
        got = walls.guard_runs([(row, r, None) for r in (*bend, apart)])
        self.assertEqual(list(got), [2])
        self.assertAlmostEqual(got[2].len, sum(r.len for r in bend))

    def test_a_wall_across_a_way_leaves_it_open_and_one_along_it_is_set_back(self):
        way = [Strip([[0., 0.], [10., 0.]], 3.)]
        parts, why = walls.wall_parts([[5., -4., 2., 1.], [5., 4., 2., 1.]], way, [])
        self.assertEqual(len(parts), 2)
        self.assertGreater(min(abs(p[:, 1]).min() for p in parts), 1.4)
        self.assertEqual(set(why), {"", "opening"})
        parts, why = walls.wall_parts([[2., 1.42, 2., 1.], [8., 1.42, 2., 1.]], way, [])
        self.assertEqual(len(parts), 1)
        self.assertAlmostEqual(length(parts[0]), 6., places=2)
        self.assertGreater(parts[0][:, 1].min(), 1.5)
        self.assertEqual(walls.wall_parts([[2., 1.42, 2., 1.], [8., 1.42, 2., 1.]], way, [], recorded=False)[0], [])


if __name__ == "__main__":
    unittest.main()
