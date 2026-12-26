"""Where two ways part at different levels a low wall stands on the drop, and the paving on each side keeps to its own way."""
import math
import unittest

import numpy as np

from tools.shuangjin.common import frame
from tools.shuangjin.infra import forks as built
from tools.shuangjin.infra import paved_edges, streets
from tools.shuangjin.infra import stone as st
from tools.shuangjin.survey import forks, ground
from tools.shuangjin.survey.geom import seg_dist


def along(line, step=.2):
    out = []
    for a, b in zip(line, line[1:]):
        n = max(1, math.ceil(math.dist(a, b) / step))
        out += [(a + (b - a) * (k + .5) / n, (b - a) / math.dist(a, b)) for k in range(n)]
    return out


class ForkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city, cls.g = frame.load_city(), ground.load()
        cls.walls = forks.walls(cls.g)

    def test_every_fork_with_a_drop_within_a_slab_has_a_wall(self):
        """Measured over the plan, so a new way or a new grade cannot bring the broken lip back unseen."""
        # The cheeks of these flights already hold the drop, and lane 38 has to open onto the landing of the pilgrim climb.
        held = [(268.74, 206.50), (162.01, 469.90), (181.00, 434.06), (182.45, 431.43)]
        named = [f[3] for f in forks.FORKS]
        edges = []
        for t in self.city["streets"]:
            if t["kind"] == "deck":
                continue
            p = np.array(t["points"], float)
            for a, b in zip(p, p[1:]):
                run = math.dist(a[:2], b[:2])
                if run > .05:
                    d = (b - a)[:2] / run
                    edges += [(t["source"], t["width"] / 2, a, b, d, np.array([-d[1], d[0]]) * s, run) for s in (-1, 1)]
        missed = []
        for i, (s0, r0, a0, b0, d0, n0, l0) in enumerate(edges):
            for s1, r1, a1, b1, d1, n1, l1 in edges[i + 1:]:
                det = d0[0] * d1[1] - d0[1] * d1[0]
                if s0 == s1 or abs(det) < .1:
                    continue
                gap = a1[:2] + n1 * r1 - a0[:2] - n0 * r0
                t0, t1 = (gap[0] * d1[1] - gap[1] * d1[0]) / det, (gap[0] * d0[1] - gap[1] * d0[0]) / det
                if not (0 <= t0 <= l0 and 0 <= t1 <= l1):
                    continue
                x = a0[:2] + n0 * r0 + d0 * t0
                z0, z1 = a0[2] + (b0[2] - a0[2]) * t0 / l0, a1[2] + (b1[2] - a1[2]) * t1 / l1
                if abs(z0 - z1) < .18 or self.g.depth(x[:1], x[1:])[0] > .05:
                    continue
                inward = -(n0 + n1) / np.linalg.norm(n0 + n1)
                q = x + inward * .5
                on, h, _ = self.g._street(*(q + np.array([-inward[1], inward[0]]) * np.linspace(-.3, .3, 13)[:, None]).T)
                rise = np.abs(np.diff(h) / .05)[on[1:] & on[:-1]]
                if len(rise) and rise.max() > .7 and min(math.dist(x, k) for k in [*named, *held]) > .6:
                    missed.append((x.round(2).tolist(), round(abs(z0 - z1), 2), round(float(rise.max()), 2)))
        self.assertEqual(missed, [])

    def test_each_wall_stands_on_the_drop_with_the_lower_way_on_its_left(self):
        for w in self.walls:
            inner = [(p, d) for p, d in along(w["line"]) if min(forks._on(w["high"], p[None])[0][0], forks._on(w["low"], p[None])[0][0]) > .15]
            self.assertTrue(inner, w["name"])
            for p, d in inner:
                n = np.array([d[1], -d[0]])
                low, high = (float(self.g.surface(*(p + n * o))[0]) for o in (.2, -.2))
                self.assertGreater(high, low + .05, (w["name"], p))
            for k in (0, -1):
                self.assertLessEqual(w["top"][k] - w["foot"][k], .75, w["name"])
            tip = forks._tip(w)
            end = 0 if np.allclose(tip, w["line"][0]) else -1
            self.assertLess(w["top"][end] - forks._on(w["high"], tip[None])[1][0], .03, w["name"])  # it dies into the upper paving

    def test_beside_a_wall_the_ground_is_the_level_of_the_way_on_that_side(self):
        for w in self.walls:
            tip = forks._tip(w)
            for p, d in along(w["line"]):
                if math.dist(p, tip) < .8:
                    continue
                for way, n in ((w["low"], np.array([d[1], -d[0]])), (w["high"], np.array([-d[1], d[0]]))):
                    q = p + n * .3
                    deep, level = forks._on(way, q[None])
                    if deep[0] > .05 and self.g.surface(*q)[1] in (3, 4):
                        self.assertAlmostEqual(float(self.g.surface(*q)[0]), float(level[0]), delta=.005, msg=w["name"])

    def test_both_ways_keep_two_metres_beside_a_wall(self):
        for w in self.walls:
            for p, d in along(w["line"]):
                for (r, legs), n in ((w["low"], np.array([d[1], -d[0]])), (w["high"], np.array([-d[1], d[0]]))):
                    face = p + n * forks.HALF
                    deep = forks._on((r, legs), face[None])[0][0]
                    if deep <= 0:
                        continue                                          # outside this way
                    a, b = min(legs, key=lambda l: float(seg_dist(l[0][:2], l[1][:2], *face)[0]))
                    self.assertGreater(2 * r - deep, 2.0, (w["name"], p))

    def test_the_terrain_is_cut_along_every_parting_line(self):
        cuts = np.array([[*a, *b] for a, b in forks.cuts(self.g)])
        for w in self.walls:
            for p, _ in along(w["line"]):
                self.assertLess(min(float(seg_dist(c[:2], c[2:], *p)[0]) for c in cuts), .01, w["name"])

    def test_the_walls_are_built_with_the_paved_edges(self):
        rows = {r["edge"]: r for r in paved_edges.edges(self.city, self.g)}
        for name, line in built.rows():
            self.assertEqual(rows[name]["line"], line)

    def test_a_slab_across_a_wall_is_sawn_and_both_pieces_stay(self):
        w = self.walls[0]
        k = len(w["line"]) // 2
        a, b = w["line"][k], w["line"][k + 1]
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([d[1], -d[0]])
        mid = (a + b) / 2
        slab = np.array([mid - d * .3 - n * .7, mid + d * .3 - n * .7, mid + d * .3 + n * .7, mid - d * .3 + n * .7])
        cell = (slab, "lantern", "slab", 0., d, None, False)
        out = built.part([cell])
        self.assertEqual(len(out), 2)
        for q in out:
            self.assertGreater(np.abs((q[0] - mid) @ n).min(), forks.HALF - .02)
            self.assertAlmostEqual(abs(st.area(q[0])), .6 * (.7 - forks.HALF), delta=.03)
        far = (slab + 40, *cell[1:])
        self.assertIs(built.part([far])[0], far)


class LayoutTests(unittest.TestCase):
    """The passes that follow the layout: nothing lies double, no kerb runs through a floor, no paving ends in a raw edge."""

    @classmethod
    def setUpClass(cls):
        cls.city, cls.g = frame.load_city(), ground.load()

    @staticmethod
    def cell(x, y, w, d, kind="slab"):
        return np.array([[x, y], [x + w, y], [x + w, y + d], [x, y + d]], float), "lantern", kind, 0., np.array([1., 0.]), None, False

    def test_no_stone_is_left_under_another(self):
        fan, slab, touching = self.cell(0, 0, 1, 1, "fan"), self.cell(.7, .2, 1.4, .6), self.cell(0, 1.006, 1, .5)
        out = streets.unstack([slab, fan, touching])
        self.assertEqual(len(out), 3)
        np.testing.assert_array_equal(out[1][0], fan[0])
        self.assertIs(out[2], touching)
        self.assertGreater(out[0][0][:, 0].min(), 1.0)
        self.assertAlmostEqual(abs(st.area(out[0][0])), 1.094 * .6, delta=.01)
        gutter = self.cell(.98, 0, .3, 1, "gutter")
        self.assertIs(streets.unstack([self.cell(0, 0, 1, 1), gutter])[1], gutter)  # meant to run in under the slab

    def test_a_kerb_inside_another_way_is_laid_as_a_flag(self):
        t = next(s for s in self.city["streets"] if s["id"] == "ST-22a")
        a, b = (np.array(p[:2]) for p in t["points"][:2])
        m = a + (b - a) * .4
        cell = self.cell(*(m - .1), .2, .2, "kerb")
        self.assertEqual(streets.flush(self.city, [cell])[0][2], "flag")
        n = np.array([-(b - a)[1], (b - a)[0]]) / math.dist(a, b)
        edge = self.cell(*(m + n * (t["width"] / 2 - .08) - .05), .1, .1, "kerb")
        self.assertEqual(streets.flush(self.city, [edge])[0][2], "kerb")

    def test_open_edges_get_a_kerb_level_with_the_paving(self):
        rows = streets.edging(self.city, self.g, [self.cell(0, 0, 1, 1)])
        self.assertGreater(len(rows), 800)
        c = np.array([k[0].mean(0) for k in rows])
        self.assertLess(np.linalg.norm(c - (289.7, 273.4), axis=1).min(), 1.2)      # the yard edge at SJ-05
        self.assertTrue((self.g.surface(*c.T)[1] <= 5).all())
        self.assertGreater((self.g.surface(*c.T)[1] == 1).mean(), .8)

    def test_no_stone_lies_on_a_steep_bank(self):
        """A few stones on a slope read as loose scales. The bank beside ST-22a at district-D4-edge-back rises at 60 %."""
        height = lambda e, s: self.g.surface(np.asarray(e), np.asarray(s))[0]  # noqa: E731
        cells = [self.cell(e, 231.1, .35, .3, kind) for e in np.arange(335.1, 338.5, .5) for kind in ("apron", "verge")]
        _, _, ge, gs, worst = streets.misfit(cells, height)
        self.assertGreater(worst[::2].min(), .045)                  # the limits in streets.build: none of them is laid
        self.assertGreater(worst[1::2].min(), .035)
        self.assertLess(np.hypot(ge, gs).max(), .32)
        ctr = np.array([k[0].mean(0) for k in cells])
        self.assertTrue(streets.on_a_bank(self.city, self.g, cells, ctr).all())
        level = [self.cell(337.3, 229.7, .3, .2, "apron")]
        self.assertFalse(streets.on_a_bank(self.city, self.g, level, np.array([level[0][0].mean(0)])).any())

    def test_no_flag_hangs_over_the_edge_of_a_slope(self):
        cells = [self.cell(1, 1, 1, 1, "apron"), self.cell(4, 1, 1, 1, "apron"), self.cell(1, 1, 1, 1)]
        ctr = np.array([k[0].mean(0) for k in cells])
        ground_ = lambda e, s: np.where(np.asarray(e) > 2.05, 1.8, 2.)  # noqa: E731
        flat = np.zeros(3)
        self.assertEqual(streets.overhanging(self.city, cells, ctr, np.array([2., 1.8, 2.]), flat, flat, ground_).tolist(), [True, False, False])

    def test_no_grit_is_left_in_open_soil(self):
        """The beds of the city are measured against the exported terrain in check.py. This is the pass that keeps them down."""
        e, s = np.array([101.8, 102.2, 101.9]), np.array([240.65, 240.0, 240.1])      # behind the kerb at district-D1-return
        self.assertTrue(streets.off_masonry(self.city, e, s).all())
        z = np.asarray(self.g.surface(e, s)[0])
        m = streets.Mesh("bed")
        m.add(np.stack([e - 225, 275 - s, z + .02], 1), [(0, 1, 2)], "Gravel")
        streets.bury_grit(m, self.city)
        soil = np.isin(self.g.surface(e, s)[1], (1, 2))
        self.assertTrue(soil.any())
        self.assertTrue((np.vstack(m.v)[soil, 2] <= z[soil] - .099).all())
        wall = next(r for r in self.city["retaining"] if r["kind"] == "retaining")["line"][0]
        self.assertFalse(streets.off_masonry(self.city, [wall[0] + .2], [wall[1]])[0])


if __name__ == "__main__":
    unittest.main()
