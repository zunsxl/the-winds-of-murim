"""Exercise the terrain cuts and edge checks without Blender or mesh writes."""
import unittest

import numpy as np

from tools.shuangjin.common.frame import load_city
from tools.shuangjin.survey import terrain, terrain_check
from tools.shuangjin.survey.geom import line_dist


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

    def test_collinear_border_splits_leave_real_pads_in_place(self):
        segments = np.array([[[173, 103.828060], [173.021894, 103.808551]],
                             [[173, 103.828079], [173.021894, 103.808551]],
                             [[173, 103.829000], [175, 105]]])
        original = segments.copy()
        terrain.weld_border_splits(segments, (173, 95, 237, 159))
        np.testing.assert_equal(segments[0, 0], segments[1, 0])
        np.testing.assert_equal(segments[:, 1], original[:, 1])
        np.testing.assert_equal(segments[2], original[2])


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


if __name__ == "__main__":
    unittest.main()
