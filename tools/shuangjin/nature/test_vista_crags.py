"""The upper rocks do not move the survey, the beacon gap or the seams between sectors and materials."""
from collections import Counter
import json
import unittest

import numpy as np

from tools.shuangjin.common.frame import CENTRE, STAGE
from tools.shuangjin.nature import vista
from tools.shuangjin.nature.geo import Flora


def borders(v, cells):
    edges = Counter()
    for cell in cells:
        for a, b in zip(cell, np.roll(cell, 1)):
            edges[tuple(sorted((tuple(v[a]), tuple(v[b]))))] += 1
    return edges


class CragTests(unittest.TestCase):
    def test_the_beacon_and_the_wooded_ground_get_no_relief(self):
        bearings, ranges = np.meshgrid(np.radians(np.arange(200, 227)), np.arange(500, 6501, 50))
        e = vista.COURT[0] - CENTRE[0] + ranges * np.sin(bearings)
        n = CENTRE[1] - vista.COURT[1] + ranges * np.cos(bearings)
        high = np.stack([e, n, np.full_like(e, 1000)], -1).reshape(-1, 3)
        self.assertFalse(vista.crag_weight(high).any())
        summits = np.array([[2949., -562., 1065.], [-5520., -261., 921.], [-5644., 1376., 1216.]])
        self.assertTrue((vista.crag_weight(summits) == 1).all())
        summits[:, 2] = 520
        self.assertFalse(vista.crag_weight(summits).any())

    def test_refined_cells_share_edges_and_leave_the_sector_and_summit_fixed(self):
        # A cap rising out of wooded land. Three material slots all meet on the crest.
        x, y = np.meshgrid(np.arange(-80., 81., 20.), np.arange(-80., 81., 20.))
        v = np.stack([x + 2949, y - 562, 860 - .045 * (x*x + y*y)], -1).reshape(-1, 3)
        i = np.arange(len(v)).reshape(x.shape)
        q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        kind = np.arange(len(q)) % 3
        paint = np.tile([.4, .2, .3, 0], (len(v), 1))
        mesh = Flora("crag")
        vista.land_tile(mesh, v, q, v[q, :2], kind, paint, vista.rock_seams(q, kind, v[:, 2]))
        p = np.vstack(mesh.v)
        self.assertEqual(mesh.slots, ["Moss", "Turf", "Rock_Cliff"])
        self.assertGreater(mesh.triangles, 2 * len(q))
        self.assertFalse(mesh.hulls)
        open_before, after = borders(v, q), borders(p, mesh.faces)
        self.assertEqual({e for e, n in after.items() if n == 1}, {e for e, n in open_before.items() if n == 1})
        self.assertEqual(max(after.values()), 2)
        np.testing.assert_array_equal(p[p[:, 2].argmax()], v[v[:, 2].argmax()])
        np.testing.assert_array_equal(np.unique(p[p[:, 2] <= 520], axis=0), np.unique(v[v[:, 2] <= 520], axis=0))
        triangles = p[np.array([f for f in mesh.faces if len(f) == 3])]
        normal = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
        self.assertTrue((normal[:, 2] > 0).all())
        self.assertTrue((triangles[:, :, 2] > 520).all())
        self.assertTrue((np.vstack(mesh.c)[:, 3] == 0).all())

    def test_a_face_loses_its_ribs_and_its_needle_but_planted_ground_stays(self):
        # A ridge across the bearings with a rib on every second column and one cell standing over the crest.
        r, col = np.meshgrid(np.linspace(1000, 2600, 81), np.arange(240), indexing="ij")
        high = 700 - np.abs(r - 2000) * 1.6 + 14 * (col % 2)
        high[50, 120] += 90
        out = vista.ease_faces(high, vista.on_faces((np.abs(r - 2000) > 60) * (r > 1700) * 1., r))
        ribs = lambda h, on: np.abs(np.diff(h, axis=1))[on[:, 1:]].mean()  # noqa: E731
        face = (r > 1780) & (r < 1920) & (np.abs(col - 120) > 40)
        self.assertLess(ribs(out, face), .05 * ribs(high, face))
        self.assertLess(out[50, 120] - out[50, 90], 45)
        np.testing.assert_array_equal(out[r < 1350], high[r < 1350])

    def test_a_face_is_sampled_at_even_points_and_the_woods_at_shaken_ones(self):
        """One shaken column on a slope of 2 stands metres above the next, which drew a rib down every column of the grid."""
        class Cone:
            def height(self, e, s):
                r = np.hypot(e - CENTRE[0], s - CENTRE[1])
                return np.maximum(0, 2 * (r - 2000)), {"face": (r > 2050) * 1.}
        r, th = np.meshgrid(np.linspace(1500, 2600, 60), np.linspace(-np.pi, np.pi, 720, endpoint=False), indexing="ij")
        rng = np.random.default_rng(3)
        lift, turn = rng.uniform(-8, 8, r.shape), rng.uniform(-.003, .003, r.shape)
        e, s, h, _ = vista.sample(Cone(), r, th[0], lift, turn)
        at = np.hypot(e - CENTRE[0], s - CENTRE[1])
        np.testing.assert_allclose(at[r > 2200], r[r > 2200], atol=1e-6)
        np.testing.assert_allclose(at[r < 1800], (r + lift)[r < 1800], atol=1e-6)
        self.assertLess(np.abs(np.diff(h, axis=1))[r[:, 1:] > 2200].max(), 1e-6)

    def test_far_crowns_keep_the_ground_they_were_planted_on(self):
        rows = [r for r in json.loads((STAGE / "Placements/nature.json").read_text(encoding="utf-8"))["rows"] if r["mesh"].startswith("SM_FarTree")]
        at = np.array([r["at"] for r in rows[::7]]) / 100
        ground = vista.Land().height(at[:, 0] + CENTRE[0], at[:, 1] + CENTRE[1], detail=False)[0]
        rooted = at[:, 2] - ground
        self.assertAlmostEqual(np.median(rooted), -.6, delta=.1)
        self.assertGreater(np.mean(np.abs(rooted + .6) < 1.5), .97)

    def test_cells_cut_out_of_space_do_not_hang_down_a_wall(self):
        t = np.arange(0, 60, .25)
        wall = np.stack(np.broadcast_arrays(t[:, None], .3, t[None]), -1)
        near, tint = vista.cells3(wall, 85)
        self.assertGreaterEqual(near.min(), 0)
        self.assertLess(near.max(), 1.5)
        self.assertTrue(((tint >= 0) & (tint < 1)).all())
        across, down = (np.corrcoef(near.take(range(len(t) - 2), k).ravel(), near.take(range(2, len(t)), k).ravel())[0, 1] for k in (0, 1))
        self.assertAlmostEqual(across, down, delta=.05)
        self.assertLess(down, .9)                                            # cells drawn in plan would give 1


class CrownTests(unittest.TestCase):
    def test_the_forest_edge_is_uneven_and_keeps_its_planted_spacing(self):
        trees = {m.name[-1]: m for m in vista.far_trees()}
        top = np.array([np.vstack(trees[k].v)[:, 2].max() for k in "ABCD"])
        self.assertGreater(top.max() / top.min(), 1.6)
        self.assertEqual([trees[k].meta["crown"] for k in "ABCD"], [3.3, 2.5, 3.9, 2.9])
        self.assertTrue(all(m.triangles < 1400 for m in trees.values()))
