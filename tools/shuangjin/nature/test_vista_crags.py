"""The upper rocks do not move the survey, the beacon gap or the seams between sectors and materials."""
from collections import Counter
import unittest

import numpy as np

from tools.shuangjin.common.frame import CENTRE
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
