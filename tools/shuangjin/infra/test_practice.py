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
        self.assertEqual(self.kept, 23)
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
        self.assertGreater(relief.min(), -.005)
        self.assertLess(relief.max(), .001)
        # The three strokes over the fallen patch leave no mark. All the
        # others have a real hollow, a fine raised lip and flush pointed tips.
        for i, (centre, along, length) in enumerate(self.strokes):
            delta = new[:, [0, 2]] - (centre + [64., 0.])
            dist = np.abs(delta @ along)
            side = np.abs(delta @ [along[1], -along[0]])
            core = (dist < .25 * length) & (side < .002)
            lips = (dist < .30 * length) & (side < .007)
            if i in (5, 8, 12):
                self.assertFalse(core.any())
                continue
            self.assertLess(relief[core].min(), -.0015)
            self.assertGreater(relief[lips].max(), .0002)
            tips = (np.abs(dist - .5 * length) < 1e-9) & (side < 1e-9)
            self.assertEqual(tips.sum(), 2)
            self.assertLess(np.abs(relief[tips]).max(), 1e-9)


if __name__ == "__main__":
    unittest.main()
