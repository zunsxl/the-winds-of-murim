"""The scored wall at the south end of the practice yard. Build the real chipped coat."""
import unittest
from collections import Counter
from unittest.mock import patch

import numpy as np
from scipy.spatial import cKDTree

from tools.shuangjin.infra import practice, walls


def perimeter(faces):
    edges = Counter((a, b) for f in faces for a, b in zip(f, f[1:] + f[:1]))
    return Counter({edge: count for edge, count in edges.items() if edge[::-1] not in edges})


class PracticeWallTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        score = practice.score

        def capture(m, faces, strokes):
            cls.strokes = list(strokes)
            cls.before = np.vstack(m.v)
            cls.old_faces = set(m.faces)
            cls.full = {m.faces[i] for i in faces}
            cls.hulls = np.array(m.hulls)
            old = np.vstack(m.c)
            cls.kept = score(m, faces, cls.strokes)
            cls.original_colour = np.array_equal(np.vstack(m.c)[:len(old)], old)

        with patch.object(practice, "score", side_effect=capture):
            cls.wall = walls.court_walls()
        cls.after = np.vstack(cls.wall.v)
        cls.added = [i for i, f in enumerate(cls.wall.faces) if f not in cls.old_faces]
        cls.removed = cls.old_faces.difference(cls.wall.faces)
        cls.tri = [cls.wall.faces[i] for i in cls.added]

    def test_only_intact_limewash_is_cut(self):
        self.assertEqual(len(self.strokes), 26)
        self.assertEqual(len(practice.marks(self.strokes)), 15 + 26)
        self.assertEqual(self.kept, 35)  # three sweeps and three blade cuts lie where the coat has fallen
        self.assertTrue(self.removed <= self.full)
        self.assertTrue(self.original_colour)  # the staff-tip arcs stay in the old coat
        self.assertTrue(np.array_equal(self.before, self.after[:len(self.before)]))
        self.assertTrue(np.array_equal(self.hulls, np.array(self.wall.hulls)))
        self.assertEqual({self.wall.slots[self.wall.fmat[i]] for i in self.added}, {"Plaster_Lime"})

    def test_one_skin_with_the_same_edges_and_area(self):
        edges = Counter((a, b) for f in self.tri for a, b in zip(f, f[1:] + f[:1]))
        self.assertEqual(max(edges.values()), 1)
        self.assertEqual(perimeter(self.tri), perimeter(self.removed))
        p = self.after[np.array(self.tri)]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        self.assertGreater(n[:, 1].min(), 0.)  # front faces north into the yard
        old = self.before[np.array(list(self.removed))]
        area = np.prod(np.ptp(old, axis=1)[:, [0, 2]], axis=1).sum()
        self.assertAlmostEqual(n[:, 1].sum() * .5, area)
        # No new UV seam through the old arc or crack.
        uv = np.array([self.wall.fuv[i] for i in self.added])
        np.testing.assert_allclose(uv, p[:, :, [0, 2]] - [64., 0.], atol=1e-9)

    def test_cut_depth_follows_local_plaster_not_a_flat_wall(self):
        # Locate the original cells directly by their geometry, independently
        # of the builder's projection. No face may cross an exposed brick.
        q = self.before[np.array(list(self.removed))]
        extents = q[:, :, [0, 2]]
        cells = cKDTree(extents.mean(1))
        new = self.after[len(self.before):]
        centres = self.after[np.array(self.tri)].mean(1)
        samples = np.vstack([new, centres])[:, [0, 2]]
        idx = cells.query(samples)[1]
        quad = extents[idx]
        self.assertTrue((samples >= quad.min(1) - 1e-9).all())
        self.assertTrue((samples <= quad.max(1) + 1e-9).all())
        weights = 1. - np.abs(samples[:, None] - quad) / np.ptp(quad, axis=1)[:, None]
        skin = (q[idx, :, 1] * weights.prod(2)).sum(1)
        relief = new[:, 1] - skin[:len(new)]
        # The coat is 12 mm thick over the scratch coat. No mark goes through it.
        self.assertGreater(relief.min(), -.010)
        self.assertLess(relief.max(), .0015)
        lost = []
        for i, (uv, _) in enumerate(practice.marks(self.strokes)):
            d = cKDTree(new[:, [0, 2]] - [64., 0.]).query(uv)[0]
            if (d < 1e-9).sum() < 3:
                lost.append(i - 15)
        self.assertEqual(lost, [-10, -9, -4, 5, 8, 12])  # sweeps are numbered below 0

    def test_marks_are_deep_enough_to_read_from_three_metres_at_striking_height(self):
        for i, (centre, along, length) in enumerate(self.strokes):
            uv, relief = practice.groove(i, centre, along, length)
            self.assertLess(relief.min(), -.003)
            np.testing.assert_allclose(relief[[0, -1]], 0)  # flush, pointed tips
            self.assertAlmostEqual(np.linalg.norm(uv[-1] - uv[0]), length)
        floor = 10.
        sweeps = practice.marks([])
        for uv, relief in sweeps:
            self.assertLess(relief.min(), -.0025)
            self.assertGreater(np.linalg.norm(uv[-1] - uv[0]), .39)
            self.assertTrue(.75 < uv[:, 1].mean() - floor < 1.85)
        # Each bout draws nearly parallel arcs that all bend the same way.
        k = 0
        for _, _, count in practice.BOUTS:
            chord = np.array([uv[-1] - uv[0] for uv, _ in sweeps[k:k + count]])
            turn = np.degrees(np.arctan2(chord[:, 1], chord[:, 0]))
            self.assertLess(np.ptp(turn), 25)
            k += count


class CrumbledEdge(unittest.TestCase):
    """The lime broken off the foot of the south wall, against the same wall with the plain cut."""
    @classmethod
    def setUpClass(cls):
        made = []
        real = practice.Crumble

        def keep(*args):
            made.append(real(*args))
            return made[-1]

        with patch.object(practice, "Crumble", side_effect=keep):
            cls.wall = walls.court_walls()
        cls.breaks = made

    def test_no_flake_is_small_enough_to_read_as_a_peg(self):
        from scipy import ndimage
        self.assertEqual(len(self.breaks), 1)
        gone = self.breaks[0].lime > 0
        for mask, least in ((gone, .012), (~gone, .05)):
            lab, n = ndimage.label(mask)
            self.assertGreater(n, 0)
            self.assertGreater(np.bincount(lab.ravel())[1:].min() * practice.STEP ** 2, least)

    def test_edge_is_irregular_and_leaves_the_plaster_grid(self):
        c = self.breaks[0]
        p = c.outline(c.lime, .0105)
        cell = np.array([c.us[1] - c.us[0], c.zs[1] - c.zs[0]])
        off = np.abs((p - [c.us[0], c.zs[0]]) / cell - np.rint((p - [c.us[0], c.zs[0]]) / cell)) * cell
        self.assertGreater((off.min(1) > .004).mean(), .6)
        # The break wanders: far more edge than a plain oval of the same area would have.
        area = (c.lime > 0).sum() * practice.STEP ** 2
        self.assertGreater(len(p) * .0105, 2 * 2 * np.sqrt(np.pi * area))

    def test_lime_has_thickness_and_bricks_lie_behind_it(self):
        v = np.vstack(self.wall.v)
        c = self.breaks[0]
        depth = {}
        for name in ("Plaster_Lime", "Plaster_Damp", "Brick_Grey"):
            k = self.wall.slots.index(name)
            ids = np.unique([i for f, s in zip(self.wall.faces, self.wall.fmat) if s == k for i in f])
            q = v[ids]
            uv = q[:, [0, 2]] - [64., 0.]
            ok = (uv[:, 0] > c.us[0]) & (uv[:, 0] < c.us[-1]) & (uv[:, 1] > c.zs[0]) & (uv[:, 1] < c.zs[-1]) & (q[:, 1] > 4.05)
            ok[ok] &= np.abs(c.at(c.lime, uv[ok])) < .012 if name != "Brick_Grey" else c.at(c.render, uv[ok]) > 0
            depth[name] = np.median(q[ok, 1])
        self.assertGreater(depth["Plaster_Lime"] - depth["Brick_Grey"], .015)
        self.assertLess(depth["Plaster_Lime"] - depth["Brick_Grey"], .04)


if __name__ == "__main__":
    unittest.main()
