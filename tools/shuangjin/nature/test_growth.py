"""Growth and contact on the generated geometry, before staging or placing it."""
from collections import Counter
import unittest

import numpy as np

from tools.shuangjin.nature import atlas, paving, repair, trees, undergrowth
from tools.shuangjin.nature.geo import Flora


class WoodTests(unittest.TestCase):
    def test_a_flared_trunk_keeps_the_grain_at_the_same_scale(self):
        m = Flora("flared")
        m.tube([(0, 0, 0), (0, 0, 1), (.3, .2, 2)], [.55, .16, .08], 8, "Bark", (0, 0, 0, 0),
               metric=True, cap=False)
        p = m.v[0][np.array(m.faces)]
        uv = np.array(m.fuv)
        for a, b in ((0, 1), (2, 3)):
            width = np.linalg.norm(p[:, a] - p[:, b], axis=1)
            np.testing.assert_allclose(np.abs(uv[:, b, 0] - uv[:, a, 0]), width)

    def test_a_fork_and_its_sprays_follow_the_simplified_twig(self):
        sk = trees.Skeleton()
        sk.path([(0, 0, 0), (0, 0, 1), (.5, 0, 2), (0, 0, 3), (0, 0, 4), (0, 0, 5), (0, 0, 6)])
        sk.path([(.7, 0, 2)], 2)
        g = trees.Grown(sk, .018, .008, gnarl=(0, 0))
        m = Flora("short twig")
        trees.wood(m, g)
        # The missing bend at x=.5 is between two rings on the z axis.
        np.testing.assert_allclose(m.v[1][:3].mean(0), [0, 0, 2], atol=1e-8)
        sample = g.attachment(2, .5)
        np.testing.assert_allclose(sample[:3], [0, 0, 1.5])
        self.assertAlmostEqual(sample[3], .75 * g.sway[1] + .25 * g.sway[3])

    def test_linked_willow_sprays_share_both_edges_wind_and_seasonal_mask(self):
        m = trees.willow_one("links", [(0, 0, -.1), (0, 0, 2), (.7, .1, 5)], [], strands=45)
        v, c = np.vstack(m.v), np.vstack(m.c)
        n = np.zeros_like(v)
        for i, normals in m.nrm:
            n[i:i + len(normals)] = normals
        ends, joins = {}, 0
        for f, s, uv in zip(m.faces, m.fmat, m.fuv):
            if m.slots[s] != "Leaf_Willow":
                continue
            first, last = list(f[:2]), list(f[3:1:-1])
            column = int(uv[0, 0] * 4)
            key = v[first].tobytes()
            if key in ends:
                paint, normals, cell = ends.pop(key)
                np.testing.assert_array_equal(c[first], paint)
                np.testing.assert_array_equal(n[first], normals)
                self.assertEqual(column, cell)
                joins += 1
            ends[v[last].tobytes()] = c[last], n[last], column
        self.assertGreater(joins, 0)
        self.assertLessEqual(len(ends), 45)

    def test_a_bamboo_stem_is_fixed_at_the_cane_and_moves_with_the_tuft(self):
        m = Flora("isolated spray")
        m.cards([[0, 0, 0]], [[0, 0, 1]], np.array([[1., 0, 0]]), [[.6, .7]], [atlas.BAMBOO["full"][0]],
                "Leaf_Bamboo", np.zeros((1, 4)), np.array([[1., .4, 0, 0]]), camber=.15)
        trees.spray_stems(m, 1)
        w = m.c[-1].reshape(3, 3, 4)[:, :, 0]
        np.testing.assert_array_equal(w[0], 0)
        # The shader squares each vertex weight, then the rasterizer interpolates those offsets.
        up = trees.TUFTS[0, 1]
        np.testing.assert_allclose(w[-1] ** 2, np.interp(up, [0, .5, 1], [0, .25, 1]))
        np.testing.assert_allclose(np.linalg.norm(m.nrm[-1][1], axis=1), 1)
        uv = np.asarray(m.fuv[-6:], np.float16)
        self.assertTrue((uv[:, 1, 0] > uv[:, 0, 0]).all())

    def test_bamboo_sprays_play_at_eye_level_and_hold_at_the_cane(self):
        for m in trees.bamboo():
            v, c = np.vstack(m.v), np.vstack(m.c)
            cards = np.array([f for f, j in zip(m.faces, m.fmat) if m.slots[j] == "Leaf_Bamboo" and len(f) == 4])
            cards = cards[np.linalg.norm(v[cards[:, 1]] - v[cards[:, 0]], axis=1) > .1]                 # not the modelled stems
            tips = cards[~np.isin(cards[:, 3], cards[:, 0])][:, 2:]
            low = tips[v[tips][:, :, 2].max(1) < 3.5]
            self.assertGreater(len(low), 20, m.name)
            self.assertGreater(c[low, 0].min(), .6, m.name)                                             # squared in the shader
            np.testing.assert_array_equal(np.vstack(m.c)[cards[~np.isin(cards[:, 0], cards[:, 3])][:, 0], 0], 0)

    def test_bamboo_keeps_the_node_bands_together_within_the_tree_budget(self):
        for m in trees.bamboo():
            self.assertLessEqual(m.triangles, 62000, m.name)
            # Every swollen ring of the first cane must land on one of the three painted node bands.
            sides = m.faces[0][3]
            cane = m.v[0].reshape(-1, sides, 3)
            radii = np.linalg.norm(cane[:, 0] - cane.mean(1), axis=1)
            rings = np.flatnonzero((radii[1:-1] > radii[:-2]) & (radii[1:-1] > radii[2:])) + 1
            self.assertGreater(len(rings), 0)
            v = np.array([m.fuv[r * sides][0][1] for r in rings])
            err = np.abs(((1 - v[:, None]) % .90) - [.143, .462, .743])
            self.assertLess(err.min(1).max(), .001)

    def test_persimmon_skin_is_closed_and_calyx_has_area_in_the_atlas(self):
        m = Flora("fruit")
        trees.fruit(m, np.array([[0, 0, 1]]), np.array([.32]), 1)
        edges = Counter()
        for f, s, uv in zip(m.faces, m.fmat, m.fuv):
            if m.slots[s] == "Leaf_Persimmon":
                edges.update(tuple(sorted(edge)) for edge in zip(f, f[1:] + f[:1]))
            p = np.asarray(uv, np.float16).astype(float)
            for j in range(1, len(p) - 1):
                self.assertNotEqual(np.linalg.det(p[[j, j + 1]] - p[0]), 0)
        self.assertEqual(set(edges.values()), {2})
        np.testing.assert_allclose(m.v[0][:8].mean(0), m.v[1][0])
        np.testing.assert_allclose(m.c[-1][-3:, 0], .32)


class GroundTests(unittest.TestCase):
    def test_blades_are_planted_across_the_whole_root_and_fixed_in_wind(self):
        for m in undergrowth.grass() + undergrowth.ferns() + undergrowth.reeds() + undergrowth.joints():
            with self.subTest(mesh=m.name):
                faces = [f for f, j in zip(m.faces, m.fmat) if m.slots[j] in ("Grass_Blade", "Reed")]
                tips = {(f[3], f[2]) for f in faces}
                foot = np.array([f[:2] for f in faces if f[:2] not in tips])
                self.assertGreater(len(foot), 0)
                v = np.vstack(m.v)[foot]
                self.assertLessEqual(v[:, :, 2].max(), 0)
                np.testing.assert_array_equal(np.vstack(m.c)[foot, 0], 0)
                if m.name in paving.LENGTH:
                    self.assertLessEqual(np.abs(v[:, :, 0]).max(), paving.LENGTH[m.name] / 2)
                    self.assertLessEqual(np.abs(v[:, :, 1]).max(), paving.SPREAD)
                if m.name.startswith("SM_Grass_Patch"):
                    # The large patch plants the edge of the shore path from nearly two metres away. Trimmed to 3 m it left the
                    # path bare. Its size gives it no distance field, see import_assets.distance_field_scale.
                    self.assertLessEqual(np.ptp(np.vstack(m.v), axis=0).max(), 3.75 if m.name.endswith("B") else 3.0)

    def test_open_ground_grass_has_slender_blades_and_reaches_its_margin(self):
        # Radius that holds 95 % of the clump: that of the first city, and the most the clumps beside the orchard rill allow.
        reach = {"SM_Grass_Tall_A": (.463, .788), "SM_Grass_Tall_B": (.640, 1.635), "SM_Grass_Mid_A": (.368, .418), "SM_Grass_Mid_B": (.532, .607),
                 "SM_Grass_Short_A": (.377, .387), "SM_Grass_Short_B": (.579, .695), "SM_Grass_Turf_A": (1.234, 1.465),
                 "SM_Grass_Turf_B": (1.216, 1.222), "SM_Grass_Patch_A": (1.344, 3.2), "SM_Grass_Patch_B": (1.704, 1.891)}
        for m in undergrowth.grass():
            with self.subTest(mesh=m.name):
                v, c = np.vstack(m.v), np.vstack(m.c)
                first, most = reach[m.name]
                spread = np.percentile(np.hypot(v[:, 0], v[:, 1]), 95)
                self.assertGreater(spread, .85 * first)
                self.assertLess(spread, most)
                self.assertLessEqual(m.triangles, 2250)
                # Single blades are far narrower than the fans and weeds.
                foot = np.array([f[:2] for f in m.faces])
                wide = np.linalg.norm(v[foot[:, 0]] - v[foot[:, 1]], axis=1)
                blade = wide < .02
                self.assertGreater(blade.mean(), .3)
                self.assertLess(np.percentile(wide[blade], 95), .013)
                # What stands higher moves more, and the squared weight follows the height, so a blade bends from its root.
                up = v[:, 2] > .03
                self.assertGreater(np.corrcoef(c[up, 0] ** 2, v[up, 2])[0, 1], .5)

    def test_fern_stems_share_a_compact_crown(self):
        for m in undergrowth.ferns():
            if not m.name.startswith("SM_Fern"):
                continue
            tips = {(f[3], f[2]) for f in m.faces}
            feet = [f[:2] for f in m.faces if f[:2] not in tips]
            # The fold between the two halves of a frond is its stem.
            uses = Counter(i for edge in feet for i in edge)
            stem = np.vstack(m.v)[[i for i, n in uses.items() if n == 2]]
            self.assertEqual(2 * len(stem), len(feet))
            self.assertLessEqual(np.linalg.norm(stem[:, :2], axis=1).max(), .01801)
            self.assertGreaterEqual(stem[:, 2].min(), -.14)
            self.assertGreater(np.ptp(stem[:, 2]), .06)

    def test_curled_leaves_stay_inside_the_fitted_drift(self):
        for m in undergrowth.litter():
            v = np.vstack(m.v)
            self.assertLessEqual(np.linalg.norm(v[:, :2] / repair.LITTER[m.name], axis=1).max(), 1 + 1e-8)
            self.assertGreaterEqual(v[:, 2].min(), 0)
            self.assertLessEqual(v[:, 2].max(), repair.REST)
            np.testing.assert_array_equal(np.vstack(m.c)[:, 0], 0)


if __name__ == "__main__":
    unittest.main()
