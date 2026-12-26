"""Post caps on both crossings, seen from the deck and from a boat underneath. Plain Python."""
import unittest
from unittest.mock import patch

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from tools.shuangjin.infra import bridges, kit, walls


def pieces(mesh):
    """Every connected solid with its vertices and the number of open edges."""
    v = np.vstack(mesh.v)
    a = np.fromiter((i for f in mesh.faces for i in f), np.int64)
    b = np.fromiter((i for f in mesh.faces for i in f[1:] + f[:1]), np.int64)
    label = connected_components(coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(len(v),) * 2), directed=False)[1]
    loose = ~np.isin(a * len(v) + b, b * len(v) + a) & (np.linalg.norm(v[a] - v[b], axis=1) > .001)  # a lathe closes on a pinhole
    n = label.max() + 1
    open_ = np.bincount(label[a[loose]], minlength=n)
    order = np.argsort(label, kind="stable")
    return list(zip(np.split(v[order], np.cumsum(np.bincount(label, minlength=n))[:-1]), open_))


def caps_on_posts(mesh, width, tall):
    """(post, everything carried on its head, open edges) for each square post of this section."""
    parts = pieces(mesh)
    lo, hi = np.array([p.min(0) for p, _ in parts]), np.array([p.max(0) for p, _ in parts])
    size, mid = hi - lo, (hi + lo) / 2
    for i in np.flatnonzero((abs(size[:, 2] - tall) < .2) & (size[:, :2].max(1) < width * 1.5)):
        near = (np.linalg.norm(mid[:, :2] - mid[i, :2], axis=1) < .06) & (abs(lo[:, 2] - hi[i, 2]) < .12) & (hi[:, 2] > hi[i, 2] + .01)
        yield parts[i][0], [parts[k] for k in np.flatnonzero(near)]


class PostCapTests(unittest.TestCase):
    def check(self, mesh, width, tall, count):
        posts = list(caps_on_posts(mesh, width, tall))
        self.assertEqual(len(posts), count)
        for post, carried in posts:
            where = np.round(post.mean(0), 2)
            self.assertEqual(len(carried), 1, f"one cap expected on the post at {where}")
            cap, loose = carried[0]
            self.assertEqual(loose, 0, f"the cap at {where} is open, so the sky shows through it")
            self.assertLess(cap[:, 2].min(), post[:, 2].max() - .004, f"the cap at {where} floats")
            # The part that meets the post has to be wide enough to carry the cap and hide the joint.
            foot = cap[cap[:, 2] < post[:, 2].max()]
            self.assertGreater(np.linalg.norm(foot[:, :2] - foot[:, :2].mean(0), axis=1).max(), width * .35)

    def test_south_arch_caps_are_closed_and_seated(self):
        with patch.object(bridges, "save") as save:
            bridges.south()
        deck, = [c.args[2] for c in save.call_args_list if c.args[0] == "SM_SouthArch_Deck"]
        self.check(deck, .27, 1.4, 42)

    def test_north_crossing_caps_are_closed_and_seated(self):
        with patch.object(bridges, "save") as save:
            bridges.north()
        deck, = [c.args[2] for c in save.call_args_list if c.args[0] == "SM_NorthCrossing_Deck"]
        self.check(deck, .19, 2.18, 42)

    def test_quay_guard_caps_are_closed_and_seated(self):
        m = kit.Mesh("guard")
        run = walls.Run([[225., 275., 2., 0.], [245., 275., 2., 0.]])
        walls.guard_rail(m, run, lambda u: 2., np.random.default_rng(4), 0., 20.)
        self.check(m, .22, 1.14, 11)


if __name__ == "__main__":
    unittest.main()
