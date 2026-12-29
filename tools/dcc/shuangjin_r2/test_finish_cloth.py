"""The cloth pass preserves existing work outside the selected cuts and bends."""
import unittest

import numpy as np

import core
import finish_cloth as cloth
import surface_palette as palette


class Cloth(unittest.TestCase):
    def test_elbow_take_up_stops_at_the_cuff_and_skirt(self):
        shape = core.hook(5, 'lining')._shape
        points = np.array([[290., 4., 1000.], [300., 6., 1005.], [285., 5., 1010.],
                           [400., 7., 1000.], [280., 0., 920.], [-290., 4., 1000.]])
        edges = np.array([[0, 1], [1, 2], [2, 0], [1, 3], [2, 4], [4, 5]])
        fitted = shape(points, edges)
        self.assertTrue((fitted[:3, 2] > points[:3, 2]).all())
        np.testing.assert_array_equal(fitted[3:], points[3:])
        np.testing.assert_allclose(shape(points, edges[:, ::-1]), fitted)

    def test_fish_seller_shortens_the_cloth_without_fusing_the_layers(self):
        fold = core.hook(6, 'grip').fold
        points = np.array([[x, 0., z] for z in range(30, 35) for x in (16., 85., 154.)])
        layers = fold(points).reshape(5, 3, 3)
        self.assertLess(np.ptp(layers[:, :, 0]), 90.)
        self.assertTrue((np.diff(layers[:, :, 2], axis=0) > 1.).all())
        self.assertTrue((layers[:, 2, 2] > layers[:, 1, 2]).all())

    def test_mender_wrap_uses_only_the_left_band_and_stays_local_across_the_seam(self):
        wrap_uv = core.hook(19, 'finish').wrap_uv
        # The back seam crosses the discontinuity in atan2 at +/- pi.
        back = np.array([[153., 90., 165.], [155., 90., 165.], [154., 90., 194.]])
        mask, uv = wrap_uv(np.stack((back, back * [-1., 1., 1.], back + [0., 0., 40.],
                                     back - [0., 0., 35.])))
        np.testing.assert_array_equal(mask, [True, False, False, False])
        pixels = 4096. * uv[0]
        self.assertTrue(((pixels[:, 0] > 1295.) & (pixels[:, 0] < 1357.)).all())
        self.assertLess(np.ptp(pixels[:, 1]), 1.)
        self.assertGreater(abs(np.linalg.det(pixels[1:] - pixels[0])), 1.)

    def test_median_changes_but_weave_contrast_and_wear_survive(self):
        rgba = np.array([[.08, .06, .04, .8], [.09, .07, .06, .2], [.11, .08, .07, .1], [.4, .2, .2, 0.]])
        colour = cloth.dye(np.zeros((4, 3)), rgba, ['Body', 'Body', 'Body seam'], np.array([0, 0, 1, 2]),
                           {'swatches': {'Body': '354448'}})
        changed = palette.lab(colour[:3, :3])
        np.testing.assert_allclose(np.median(changed, axis=0), palette.lab(palette.linear('354448')), atol=1e-8)
        np.testing.assert_allclose(np.diff(changed, axis=0), np.diff(palette.lab(rgba[:3, :3]), axis=0), atol=1e-8)
        np.testing.assert_array_equal(colour[:, 3], rgba[:, 3])
        np.testing.assert_array_equal(colour[3], rgba[3])

    def test_mark_fades_and_stops_at_the_stitched_edge(self):
        xyz = np.array([[0, 0, 0], [0, 0, 4], [2, 0, 2], [0, 0, 1]])
        colour = np.tile([.22, .2, .15, .25], (4, 1))
        mark = {'piece': 'Hem', 'from': [0, 0, 0], 'to': [0, 0, 4], 'radius': [2, 5, 2],
                'lab': [-6, 0, 1], 'wear': .6}
        args = (xyz, colour, ['Hem', 'Hem stitches'], np.array([0, 0, 0, 1]))
        after = cloth.dye(*args, {'swatches': {}, 'marks': [mark]})
        np.testing.assert_allclose(after[:, 3], [.7, .4975, .25, .25])
        np.testing.assert_allclose(after[2:], colour[2:])
        self.assertLess(after[0, 0], after[1, 0])
        with self.assertRaisesRegex(ValueError, 'misses'):
            cloth.dye(*args, {'swatches': {}, 'marks': [dict(mark, to=[20]*3, **{'from': [10]*3})]})
        with self.assertRaisesRegex(ValueError, 'no Collar'):
            cloth.dye(*args, {'swatches': {'Collar': '808080'}})

    def test_sleeve_pulls_towards_the_bend_and_keeps_ends_fixed(self):
        points = np.array([[-240, -45, 0], [240, -45, 0], [0, -150, 0], [0, 0, 0],
                           [43, -45, 0], [43, 45, 0], [43, -45, 0]], 'd')
        arm = np.array([[-240., 0, 0], [0., 0, 0], [240., 0, 0]])
        delta = cloth.sleeve(points, *arm, 5.)
        np.testing.assert_array_equal(delta[:4], 0.)
        self.assertLess(delta[4, 1], -3.)
        np.testing.assert_array_equal(delta[5], 0.)
        np.testing.assert_array_equal(delta[4], delta[6])
        np.testing.assert_array_equal(cloth.sleeve(points, *arm, 0.), 0.)

    def test_cook_moves_sewn_threads_together_and_leaves_the_knot(self):
        cook = core.hook(8, 'finish')
        pts = np.array([[55., -10., 989.], [55., -10., 989.], [55., -10., 1080.],
                        [205., -108., 402.], [205., -108., 402.]])
        labels = np.array(['Sling knot tail 1', 'Sling knot tail 1 fray', 'Sling knot tail 1', 'Long apron', 'Cord'])
        change = cook.shape(pts, labels) - pts
        np.testing.assert_array_equal(change[0], change[1])
        np.testing.assert_array_equal(change[[2, 4]], 0.)
        self.assertLess(change[0, 2], -3.)
        self.assertGreater(change[3, 0], 8.)

    def test_florist_tuck_lifts_front_layers_together_and_leaves_back_and_hem(self):
        tuck = core.hook(21, 'finish')._tuck
        points = np.array([[48., -143., 1141.], [48., -151., 1141.], [48., 65., 1141.],
                           [0., -155., 660.], [355., -56., 1254.]])
        depth = tuck(points)
        self.assertGreater(depth[0], 4.)
        self.assertEqual(depth[0], depth[1])
        np.testing.assert_allclose(depth[2:], 0., atol=1e-6)

    def test_peonies_keep_both_cap_rings_and_follow_the_stalk(self):
        whorl = core.hook(21, 'blooms')._whorl
        # The inner and outer whorls have different spoke counts.
        for inner, spokes in enumerate((18, 15)):
            angle = np.arange(spokes) * (2. * np.pi / spokes)
            ring = np.column_stack((np.cos(angle), np.sin(angle), np.zeros(spokes)))
            rows = np.concatenate([ring + [0., 0., z] for z in (0., .2, .7, .7, .3, .15)])
            points = np.vstack([rows, [0., 0., 0.], [0., 0., .25]])
            shape, rgb = whorl(points, 0, inner)
            for k in (0, 5):
                np.testing.assert_allclose(shape[k, ::2], rows.reshape(6, spokes, 3)[k])
            self.assertTrue(np.all((rgb > 0.) & (rgb < 1.)))
            self.assertGreater(rgb[3].mean(), rgb[0].mean())
            # A rigid reorientation must carry the fitted petals and their colours with it.
            turned, tint = whorl(np.roll(points, 1, axis=1) + [2., 1., 4.], 0, inner)
            np.testing.assert_allclose(turned, np.roll(shape, 1, axis=2) + [2., 1., 4.], atol=1e-10)
            np.testing.assert_allclose(tint, rgb)


if __name__ == '__main__':
    unittest.main()
