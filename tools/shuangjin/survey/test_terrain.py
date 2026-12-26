"""Exercise the terrain cuts and edge checks without Blender or mesh writes."""
import unittest
from unittest.mock import patch

import numpy as np

from tools.shuangjin.common.frame import load_city
from tools.shuangjin.survey import ground, terrain, terrain_check
from tools.shuangjin.survey.build_city import street_outline
from tools.shuangjin.survey.geom import line_dist, lot_rect, resample, seg_dist


class TerrainCutTests(unittest.TestCase):
    def test_garden_road_has_a_cut_under_both_grades(self):
        road = next(s for s in load_city()["streets"] if s["id"] == "ST-03a")
        cuts = np.array(list(terrain.hairpin_cuts(road)))
        # The first point originally lay under a triangle that interpolated
        # the higher return grade into the lower walking surface.
        for e, s in ((325.526316, 156.052632), (326.4, 150.6)):
            self.assertLess(min(line_dist(edge, e, s) for edge in cuts), .001)
        self.assertLessEqual(np.linalg.norm(cuts[:, 1] - cuts[:, 0], axis=1).max(), .500001)
        straight = dict(road, points=[[0, 0, 0], [1, 1, .1], [2, 2, .2]])
        self.assertEqual(list(terrain.hairpin_cuts(straight)), [])

    def test_check_probes_the_shortest_breach_between_walk_samples(self):
        road = next(s for s in load_city()["streets"] if s["id"] == "ST-03a")
        samples = terrain_check.street_samples(road)
        # The old tile protruded 29 mm above the road here, between the
        # standard samples that saw only a reduced subgrade clearance.
        offset = samples - [325.623515, 156.033939]
        self.assertLess(np.linalg.norm(offset, axis=1).min(), .025001)

    def test_two_hits_of_one_slot_tip_become_one_on_both_tiles(self):
        tip = [320.199954, 350.999690]
        lines = np.array([[[320.968954, 352.846690], tip], [[319.849146, 351.145749], tip],
                          [[318, 350.99969], [318, 352]], [[317, 350.98], [317, 352]]])
        for box in ((301, 287, 365, 351), (301, 351, 365, 415)):
            sample = lines.copy()
            terrain.snap_cut_tips(sample, box)
            np.testing.assert_equal(sample[:2, 1], [[tip[0], 351], [tip[0], 351]])
            np.testing.assert_equal(sample[2:], lines[2:])

    def test_a_cut_beside_a_tile_corner_crosses_both_borders_clear_of_it(self):
        # The rim of ST-39 passed 2.7 mm from E173 S479. The corner collapsed onto its 11 cm step on one tile only.
        rim = np.array([[172.68255, 478.8276], [173.52375, 479.2762]])
        cut = object.__new__(terrain.Cutter)
        for lines in (rim[None], rim[None, ::-1], np.array([[[172.5, 479.5], [173.5, 478.5]]])):   # the last runs straight through
            cut.lines, cut.lo, cut.hi = lines, lines.min(1), lines.max(1)
            seen = []
            for e, s in ((109, 415), (109, 479), (173, 415), (173, 479)):
                box = (e, s, e + 64, s + 64)
                points = np.array(cut.within((e - 4, s - 4, e + 68, s + 68), box)).reshape(-1, 2)
                on = points[(np.abs(points - (173, 479)) < 1e-9).any(1)]
                self.assertEqual(len(np.unique(on.round(9), axis=0)), 2)
                self.assertGreaterEqual(np.abs(on - (173, 479)).max(1).min(), 2 * terrain.CDT_EPSILON - 1e-9)
                seen.append(np.unique(on.round(9), axis=0))
            for other in seen[1:]:
                np.testing.assert_array_equal(seen[0], other)     # all four tiles agree
        # A crossing well away from the corner, or along a border, is left alone.
        np.testing.assert_array_equal(terrain.clear_corner(np.array([173., 478.9]), 0, (109, 415, 173, 479), (1, 1)), [173., 478.9])

    def test_no_cut_in_the_city_reaches_a_tile_corner(self):
        city, g = load_city(), ground.load()
        cut = terrain.Cutter(city, g)
        close = 0
        for _, e, s, size in terrain.tiles():
            box = (e, s, e + size, s + size)
            for x in (e, e + size):
                for y in (s, s + size):
                    m = (cut.lo < (x + .05, y + .05)).all(1) & (cut.hi > (x - .05, y - .05)).all(1)
                    if not m.any():
                        continue
                    near = object.__new__(terrain.Cutter)
                    near.lines, near.lo, near.hi = cut.lines[m], cut.lo[m], cut.hi[m]
                    for p, q in near.within((x - 1, y - 1, x + 1, y + 1), box):
                        if np.abs(q - p).min() < 1e-9:            # runs along a border and may end on the corner
                            continue
                        off = np.abs(np.array([p, q]) - (x, y))
                        on = off.min(1) < 1e-9
                        close += int(on.any())
                        self.assertGreater(off.max(1)[on].min(initial=1), terrain.CDT_EPSILON + .0001, (x, y))
        self.assertGreater(close, 0)                              # E109 S223 and E173 S479 are really exercised

    def test_collinear_border_splits_leave_real_pads_in_place(self):
        segments = np.array([[[173, 103.828060], [173.021894, 103.808551]],
                             [[173, 103.828079], [173.021894, 103.808551]],
                             [[173, 103.829000], [175, 105]]])
        original = segments.copy()
        terrain.weld_border_splits(segments, (173, 95, 237, 159))
        np.testing.assert_equal(segments[0, 0], segments[1, 0])
        np.testing.assert_equal(segments[:, 1], original[:, 1])
        np.testing.assert_equal(segments[2], original[2])


class GroundEdgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city, cls.g = load_city(), ground.load()
        cls.masonry = np.vstack([np.array(resample(r["line"], .2))[:, :2] for r in cls.city["retaining"] if r["kind"] in ("garden", "retaining")])

    def clear_of_walls(self, p, gap):
        from scipy.spatial import cKDTree
        return cKDTree(self.masonry).query(p)[0] > gap

    def edges(self):
        """Middle, outward normal and length of each piece of open paved edge with soil outside."""
        p = np.array(street_outline(self.city["streets"], self.city["courts"], self.g.rings))
        ln = np.hypot(*(p[:, 1] - p[:, 0]).T)
        p, ln = p[ln > .05], ln[ln > .05]
        n = np.stack([(p[:, 1] - p[:, 0])[:, 1], -(p[:, 1] - p[:, 0])[:, 0]], 1) / ln[:, None]
        m = p.mean(1)
        a, b = (self.g.surface(*(m + n * k).T)[1] for k in (.03, -.03))
        n = np.where((a >= 3)[:, None], -n, n)
        ok = np.isin(a, (1, 2)) & np.isin(b, (3, 5)) | np.isin(b, (1, 2)) & np.isin(a, (3, 5))
        return m[ok], n[ok], ln[ok]

    def test_soil_meets_the_kerb_unless_the_paving_itself_steps(self):
        m, n, ln = self.edges()
        level = self.g.surface(*(m - n * .03).T)[0]
        soil, zone = self.g.surface(*(m + n * .05).T)
        bad = np.isin(zone, (1, 2)) & (np.abs(soil - level) > .05) & self.clear_of_walls(m, .3)
        along = np.stack([-n[:, 1], n[:, 0]], 1)
        beside = np.stack([self.g.surface(*(m - n * .03 + along * k).T)[0] for k in np.arange(-.45, .5, .15)])
        beside = np.where(np.abs(beside - level) < .5, beside, level)
        # 97.6 m were out before. What is left lies where two streets meet at different levels.
        self.assertLess(ln[bad & (np.ptp(beside, axis=0) < .05)].sum(), 3.0)

    def test_a_landing_has_no_slot_beside_it_and_a_flight_keeps_its_bed(self):
        flights = [(np.array(f["from"]), np.array(f["to"]), f["width"] / 2) for f in self.city["stairs"]]
        q = []
        for st in self.city["streets"]:
            if st["kind"] == "stair" and st["id"] != "ST-47":
                p = resample(st["points"], .5)
                u = np.diff(p[:, :2], axis=0)
                u /= np.maximum(np.hypot(*u.T), 1e-9)[:, None]
                for side in (-1, 1):
                    q.append((p[1:, :2] + p[:-1, :2]) / 2 + np.stack([-u[:, 1], u[:, 0]], 1) * side * (st["width"] / 2 + .25))
        q = np.vstack(q)
        apart = np.min([seg_dist(f[:2], t[:2], *q.T)[0] - r for f, t, r in flights], axis=0)
        top, zone = self.g.surface(*q.T)
        rest = np.isin(zone, (1, 2)) & (apart > .45) & self.clear_of_walls(q, .4)
        self.assertGreater(rest.sum(), 100)
        self.assertLess((top - self.g.surface(*q.T, sub=True)[0])[rest].max(), .05)      # 36 to 45 cm before
        mid, level = [], []
        for f, t, r in flights:
            u = (t - f)[:2] / np.hypot(*(t - f)[:2])
            mid.append((f + t)[:2] / 2 + np.array([-u[1], u[0]]) * (r + .2))
            level.append((f + t)[2] / 2)
        bed = self.g.surface(*np.array(mid).T, sub=True)[0]
        self.assertTrue((bed <= np.array(level) - ground.TREADS + .001).all())

    def test_no_pit_in_the_open_corner_of_a_house_and_no_earth_in_its_wall(self):
        for lot in self.city["lots"]:
            x = np.linspace(-.44, .44, 7)
            u, v = (a.ravel() for a in np.meshgrid(x * lot["w"], x * lot["d"]))
            r = np.radians(lot["yaw"])
            bed = self.g.surface(lot["e"] + u * np.cos(r) - v * np.sin(r), lot["s"] + u * np.sin(r) + v * np.cos(r), sub=True)[0]
            self.assertLessEqual(bed.max(), lot["floor"] - .2 - 1e-6, lot["id"])
            inner = (np.abs(u) < lot["w"] / 2 - ground.SILL) & (np.abs(v) < lot["d"] / 2 - ground.SILL)
            self.assertGreaterEqual(bed[inner].min(), lot["pad"]["h"] - .07, lot["id"])
        # The west shed stands on the freight apron. Its bed used to fill the plane of the plaster 44 cm high.
        lot = next(x for x in self.city["lots"] if x["id"] == "D1-05")
        r = np.radians(lot["yaw"])
        u = np.linspace(-.45, .45, 21) * lot["w"]
        for out, sub in ((-.02, True), (.05, False)):
            v = np.full(21, -lot["d"] / 2 - out)
            z = self.g.surface(lot["e"] + u * np.cos(r) - v * np.sin(r), lot["s"] + u * np.sin(r) + v * np.cos(r), sub=sub)[0]
            if sub:
                bed = z
        self.assertLess((bed - z).max(), 0)

    def test_grading_leaves_every_walked_and_built_level_alone(self):
        rng = np.random.default_rng(3)
        p = np.concatenate([resample(s["points"], 2.0)[:, :2] for s in self.city["streets"] if s["kind"] != "deck"])
        p = p + rng.uniform(-3, 3, p.shape)
        z, zone = self.g.surface(*p.T)
        with patch.object(self.g, "verge", side_effect=lambda e, s, g, **_: g):
            raw, same = self.g.surface(*p.T)
        np.testing.assert_array_equal(zone, same)
        hard = zone >= 3
        self.assertGreater(hard.sum(), 500)
        np.testing.assert_array_equal(z[hard], raw[hard])
        self.assertTrue((z[~hard] != raw[~hard]).any())

    def test_soil_beside_paving_banks_away_or_has_a_wall(self):
        m, n, ln = self.edges()
        ok = (m[:, 0] > -60) & (m[:, 0] < 480) & (m[:, 1] > -60) & (m[:, 1] < 580)
        m, n, ln = m[ok], n[ok], ln[ok]
        off = np.arange(.05, 2.5, .15)
        q = m[:, None] + n[:, None] * off[None, :, None]
        z, zone = self.g.surface(q[..., 0], q[..., 1])
        soft = np.cumprod(np.isin(zone, (1, 2)), axis=1)[:, 1:].astype(bool)
        mid = (q[:, 1:] + q[:, :-1]).reshape(-1, 2) / 2
        free = self.clear_of_walls(mid, .35) & ~(self.g.coast_near(*mid.T)[0] < 8)
        berm = np.array(self.city["berm"]["line"], float)
        free &= seg_dist(berm[0], berm[1], *mid.T)[0] > 4
        rise = np.abs(np.diff(z, axis=1))
        steep = np.where(soft & free.reshape(soft.shape) & (rise > .15), rise, 0).sum(1) > .2
        self.assertLess(ln[steep].sum(), 125)   # 246 m stood steeper than 45 degrees before


class TerrainSeamTests(unittest.TestCase):
    def test_closed_wall_tip_inside_tile_needs_no_external_partner(self):
        vertices = np.array([[0, 0, 1], [0, 1, 1], [0, 2, 1], [0, 1, .2], [0, 1, .2], [0, 1, 1]])
        edges = np.array([[0, 1], [1, 2], [1, 3], [4, 5]])
        exposed, support = terrain_check.border_edges(vertices, edges, 0, 0)
        self.assertEqual(len(exposed), 2)
        self.assertEqual(len(support), 3)
        np.testing.assert_equal(exposed[:, :, 2], 1.)
        opposite = np.array([[[0., 0, 1], [0., 2, 1]]])
        np.testing.assert_equal(terrain_check.seam_distances(exposed.reshape(-1, 3), opposite), 0.)
        edges[-1] = [5, 4]  # Duplicate winding leaves the wall end open.
        exposed, _ = terrain_check.border_edges(vertices, edges, 0, 0)
        self.assertEqual(len(exposed), 3)

    def test_vertical_edge_must_have_an_actual_partner_segment(self):
        gap = np.array([[[0., 0, 1], [0., 1, 1]], [[0., 1, .4], [0., 2, .4]]])
        mid = np.array([[0., 1, .7]])
        self.assertAlmostEqual(terrain_check.seam_distances(mid, gap)[0], .3)
        sealed = np.vstack([gap, [[gap[0, 1], gap[1, 0]]]])
        self.assertAlmostEqual(terrain_check.seam_distances(mid, sealed)[0], 0.)

    def test_missing_interval_or_entire_span_fails(self):
        gap = np.array([[[0., 0, 1], [0., .2, 1]], [[0., .3, 1], [0., 2, 1]]])
        for spans in (gap, gap[:0]):
            with self.assertRaises(ValueError):
                terrain_check.check_span(spans, 0, 0, 2, "sample")


class MaterialLineTests(unittest.TestCase):
    """Rock used to be painted triangle by triangle, a torn sheet in the earth bank at the D6 shore foot."""

    def test_only_a_true_bluff_is_rock(self):
        from tools.shuangjin.survey import ground, terrain
        g = ground.load()
        e, s = (a.ravel() for a in np.meshgrid(np.arange(222, 236, .5), np.arange(340, 362, .5)))
        self.assertLess(terrain.bluff(g, e, s).max(), 0)               # the bank rises 1.1 m per metre
        e, s = (a.ravel() for a in np.meshgrid(np.arange(200, 300, 1.0), np.arange(500, 560, 1.0)))
        self.assertGreater(terrain.bluff(g, e, s).max(), 0)            # the south headland is a cliff

    def test_the_line_is_cut_through_the_triangles(self):
        from tools.shuangjin.survey import terrain, terrain_check
        n = 25
        x, y = (a.ravel() for a in np.meshgrid(np.arange(n) * 1.0, np.arange(n) * 1.0))
        i = np.arange(n * n).reshape(n, n)
        a, b, c, d = (q.ravel() for q in (i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]))
        tri = np.vstack([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        P = np.stack([x, y, 0 * x], 1)
        f = 8.3 - np.hypot(x - 12, y - 12)
        P2, _, _, _, t2, f2, part = terrain.cut_along(P, np.tile([0, 0, 1.0], (n * n, 1)), x, y, tri, f)
        area = lambda p, t: .5 * np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])[:, 2]
        self.assertAlmostEqual(area(P2, t2).sum(), area(P, tri).sum())
        self.assertGreater(area(P2, t2).min(), 0)                      # nothing turned over, nothing lost
        kinds = np.where(f2[t2].sum(1) > 0, "Rock_Cliff", "Earth")
        total, bad = terrain_check.ragged(P2, t2, kinds)
        self.assertLess(bad, .05 * total)
        raw = np.where(f[tri].mean(1) > 0, "Rock_Cliff", "Earth")
        total, bad = terrain_check.ragged(P, tri, raw)
        self.assertGreater(bad, .15 * total)


if __name__ == "__main__":
    unittest.main()
