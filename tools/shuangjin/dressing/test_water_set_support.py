"""Furniture regression. Use the real prop builder, with no library cache or DCC dependency."""
import unittest

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from tools.shuangjin.dressing import kit
import tools.shuangjin.dressing.props  # noqa: F401


def parts(mesh, slot):
    """Connected pieces of one material, as triangles in the builder's local metres."""
    v = np.vstack(mesh.v)
    faces = [f for f, mat in zip(mesh.faces, mesh.fmat) if mesh.slots[mat] == slot]
    tri = np.asarray([(f[0], a, b) for f in faces for a, b in zip(f[1:], f[2:])])
    a = tri.ravel()
    graph = coo_matrix((np.ones(len(a)), (a, np.roll(tri, 1, axis=1).ravel())), shape=(len(v), len(v)))
    _, labels = connected_components(graph, directed=False)
    ids = labels[tri[:, 0]]
    return [v[tri[ids == i]] for i in np.unique(ids)]


def span(piece, x, y):
    """Low and high faces hit by the same vertical line. A bounding-box overlap alone could miss a notch."""
    a = piece[:, 0]
    u, v = piece[:, 1] - a, piece[:, 2] - a
    det = u[:, 0] * v[:, 1] - v[:, 0] * u[:, 1]
    good = np.abs(det) > 1.e-12
    u, v, a, det = u[good], v[good], a[good], det[good]
    dx, dy = x - a[:, 0], y - a[:, 1]
    r = (dx * v[:, 1] - dy * v[:, 0]) / det
    s = (u[:, 0] * dy - u[:, 1] * dx) / det
    z = (a[:, 2] + r * u[:, 2] + s * v[:, 2])[(r >= -1.e-8) & (s >= -1.e-8) & (r + s <= 1 + 1.e-8)]
    if not len(z):
        raise AssertionError(f"No timber at ({x:.3f}, {y:.3f})")
    return z.min(), z.max()


class WaterSetSupport(unittest.TestCase):
    def test_each_board_bears_on_both_pairs_of_legs(self):
        m = kit.make("Water_Set")
        dark = parts(m, "Timber_Dark")
        legs = [p for p in dark if p[:, :, 2].min() < .001]
        rails = [p for p in dark if p[:, :, 2].min() > .001]
        boards = [p for p in parts(m, "Timber_Worn") if p[:, :, 2].max() < .5]
        self.assertEqual(len(legs), 4)
        self.assertEqual(len(boards), 3)
        self.assertEqual(len(rails), 2, "The separated middle board needs a crossrail at each end")
        for side in (-1, 1):
            x = side * .305
            rail, = (p for p in rails if p[:, :, 0].mean() * side > 0)
            for dx in (-.006, .006):
                for board in boards:
                    y = board[:, :, 1].mean()
                    seat = span(rail, x + dx, y)[1] - span(board, x + dx, y)[0]
                    self.assertGreaterEqual(seat, -1.e-6, "Gap under a board")
                    self.assertLessEqual(seat, .004, "Rail cuts too far into a 30 mm board")
                for end in (-1, 1):
                    y = end * .193  # Inside the leg and the end of the joint.
                    leg, = (p for p in legs if p[:, :, 0].mean() * side > 0 and p[:, :, 1].mean() * end > 0)
                    a, b = span(leg, x + dx, y)
                    c, d = span(rail, x + dx, y)
                    self.assertGreater(min(b, d) - max(a, c), .01, "Unconnected rail end")


if __name__ == "__main__":
    unittest.main()
