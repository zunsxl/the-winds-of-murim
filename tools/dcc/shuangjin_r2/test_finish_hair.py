"""Synthetic bind cards for finish_hair. No Blender, LFS files or solver."""
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np

import finish_hair as finish
import hair_atlas


def ribbon(kind, width=6., length=80., mirror=False, tucked=False):
    """A straight card descending in front of the cheek, measured in mm."""
    rails = 3 if kind in ('beard', 'lip', 'base') else 2
    t = np.linspace(0., 1., 11)
    across = np.linspace(-.5, .5, rails)
    left, right, top, bottom = hair_atlas.lanes(kind)[0]
    if mirror:
        left, right = right, left
    x, z = np.meshgrid(across*width, -t*length)
    p = np.stack([x, np.zeros_like(z), z], axis=-1).reshape(-1, 3)*.001
    n = np.tile([0., -1., 0.], (len(p), 1))
    v = (1. - t if tucked else t)*(bottom - top) + top
    uv = np.stack(np.meshgrid(np.linspace(left, right, rails), v), axis=-1).reshape(-1, 2)
    dye = np.tile([.14, .12, .095, .37], (len(p), 1)).astype('f')
    row = np.arange(len(p)).reshape(-1, rails)
    a, b, c, d = row[:-1, :-1], row[1:, :-1], row[1:, 1:], row[:-1, 1:]
    tri = np.stack([a, b, c, a, c, d], axis=-1).reshape(-1, 3)
    return p, n, uv, np.repeat(t, rails), dye, tri


def clear(tips, end=None):
    return np.full(len(tips), .018)


def seated(tips, end=None):
    return np.zeros(len(tips))


class Buffer:
    """The bulk reads and writes of one Blender data layer."""
    def __init__(self, field, values):
        self.field, self.values = field, values.copy()

    def __len__(self):
        return len(self.values)

    def foreach_get(self, field, out):
        if field != self.field:
            raise AttributeError(field)
        out[:] = self.values.ravel()

    def foreach_set(self, field, data):
        if field != self.field:
            raise AttributeError(field)
        self.values[:] = data.reshape(self.values.shape)


class Finish(unittest.TestCase):
    def test_atlas_families(self):
        for kind in hair_atlas.LAYOUT:
            for left, right, top, bottom in hair_atlas.lanes(kind):
                uv = np.array([[left, top], [left, bottom], [right, top], [right, bottom]])
                want = 'fine' if kind in ('fly', 'wire') else kind
                self.assertTrue(np.all(finish._kind(uv) == want))

    def test_multiple_cards_repeat_without_dye_or_root_drift(self):
        a, b = ribbon('lock'), ribbon('beard')
        joined = [np.concatenate((x, y)) for x, y in zip(a[:-1], b[:-1])]
        tri = np.vstack((a[-1], b[-1] + len(a[0])))
        t, dye = joined[3:5]
        before = dye.copy()
        delta, dyed, report = finish.comb(*joined, tri, clear)
        again, replay, _ = finish.comb(*joined, tri, clear)
        self.assertEqual(report['cards'], 2)
        self.assertEqual(report['held'], 0)
        np.testing.assert_array_equal(delta[t == 0], 0.)
        np.testing.assert_array_equal(dyed[t == 0], dye[t == 0])
        np.testing.assert_array_equal(delta, again)
        np.testing.assert_array_equal(dyed, replay)
        np.testing.assert_array_equal(dye, before)
        np.testing.assert_array_equal(dyed[:, 3], dye[:, 3])
        np.testing.assert_allclose(dyed.mean(0, dtype='d'), dye[0], atol=1e-7)
        ratio = dyed[:, :3]/dye[:, :3]
        self.assertGreater(np.ptp(ratio), .15)
        self.assertLess(np.abs(ratio - 1.).max(), .2)
        np.testing.assert_allclose(np.ptp(ratio, axis=1), 0., atol=2e-7)

    def test_taper_and_free_beard_end(self):
        for kind in ('lock', 'fly', 'wire', 'lip', 'beard', 'baby', 'base'):
            data = ribbon(kind)
            change, _, _ = finish.comb(*data, clear)
            p = data[0] + change
            t = data[3]
            width = np.ptp(p[t == 1., 0])
            self.assertGreater(width, .001)
            self.assertLess(width, .005)
            if kind == 'beard':
                self.assertLess(p[-1, 2], data[0][-1, 2] - .002)
            if kind == 'baby':
                self.assertLess(p[t == .5, 1].max(), 0.)

    def test_silver_stays_within_colour_range(self):
        data = ribbon('beard')
        data[4][:, :3] = [.99, .97, .92]
        _, dyed, _ = finish.comb(*data, clear)
        self.assertLessEqual(dyed.max(), 1.)
        np.testing.assert_allclose(dyed.mean(0, dtype='d'), data[4][0], atol=1e-7)

    def test_protected_brow_base_and_skin_hugging_temple(self):
        for kind in ('base', 'lip', 'brow'):
            data = ribbon(kind, tucked=True)
            change, colour, _ = finish.comb(*data, seated)
            np.testing.assert_array_equal(change, 0.)
            if kind == 'brow':
                np.testing.assert_array_equal(colour, data[4])

    def test_mirrored_uv_directs_sweep_but_never_swaps_root_and_tip(self):
        a, _, _ = finish.comb(*ribbon('lock', tucked=True), seated)
        b, _, _ = finish.comb(*ribbon('lock', mirror=True, tucked=True), seated)
        np.testing.assert_array_equal(a[:2], 0.)
        self.assertGreater(a[6:8, 0].mean(), .001)
        self.assertLess(a[16:18, 0].mean(), 0.)
        np.testing.assert_allclose(a.reshape(-1, 2, 3), -b.reshape(-1, 2, 3)[:, ::-1])

    def test_turn_softens_across_comb_without_moving_ends_or_depth(self):
        center = np.array([[0., 0., 0.], [.004, .002, .02], [0., .001, .04]])
        across = np.tile([1., 0., 0.], (3, 1))
        delta = finish._fair(center, across, np.array([0., .5, 1.]), np.full(3, 90.))
        self.assertLess(delta[1, 0], -.001)
        np.testing.assert_array_equal(delta[[0, 2]], 0.)
        np.testing.assert_array_equal(delta[:, 1:], 0.)

    def test_fold_protects_whole_card_only(self):
        points, normals, _, _, _, tri = ribbon('beard')
        delta = np.zeros_like(points)
        delta[3:6, 2] = .02
        delta[10:, 1] = .001
        owner = np.zeros(len(points), int)
        owner[18:] = 1
        np.testing.assert_array_equal(finish._folds(points, delta, normals, tri, owner), [0])

    def test_reverse_at_tip_is_distinct_from_jump_between_cards(self):
        p, _, _, t, _, _ = ribbon('lock')
        two = np.vstack((p, p))
        first, _, _, start, _, _ = finish._rows(np.tile(t, 2))
        np.testing.assert_array_equal(finish._turned(two, first, start), [False, False])
        two[-2:] = two[-6:-4]
        np.testing.assert_array_equal(finish._turned(two, first, start), [False, True])

    def test_keep_strips_that_would_sink_or_bridge_above_the_skin(self):
        for gap in (-.0004, .016):
            def probe(points, end=None):
                distances = np.full(len(points), gap)
                if gap > 0:
                    distances[-3:] = .0035
                return distances
            delta, _, report = finish.comb(*ribbon('beard'), probe)
            self.assertEqual(report['held'], 1)
            np.testing.assert_array_equal(delta, 0.)

    def test_tip_by_sharp_corner_must_clear_both_faces(self):
        body = SimpleNamespace(vertices=Buffer('co', np.zeros((4, 3))),
                               loop_triangles=Buffer('vertices', np.array([[0, 1, 2], [0, 2, 3]])),
                               calc_loop_triangles=mock.Mock())
        tree = mock.Mock()
        near = (np.zeros(3), [0., 1., 0.], 0, .016)
        other = (np.zeros(3), [1., 0., 0.], 1, .016)
        tree.find_nearest.return_value = near
        tree.find_nearest_range.return_value = [near, other]
        api = SimpleNamespace(BVHTree=SimpleNamespace(FromPolygons=mock.Mock(return_value=tree)))
        with mock.patch.dict('sys.modules', {'mathutils.bvhtree': api}):
            measure = finish._clearance(body)
        points = np.array([[-.0096, .0128, 0.], [-.0096, .0128, 0.], [.0096, .0128, 0.]])
        np.testing.assert_array_equal(measure(points, [False, True, True]), [.016, -.016, .016])
        self.assertEqual(tree.find_nearest_range.call_count, 2)

    def test_missing_rows_and_rails_are_rejected(self):
        for t in ([0., 0., .5, .5], [0., 0., .5, .5, 1., 1., 1.], [.5, .5, 1., 1.]):
            with self.assertRaises(ValueError):
                finish._rows(np.array(t))

    def test_apply_keeps_expressions_and_custom_normals(self):
        p, n, uv, t, dye, tri = ribbon('beard')
        loops = tri.ravel()
        delta = np.array([.002, .001, -.003])
        keys = [SimpleNamespace(data=Buffer('co', xyz.astype('f'))) for xyz in (p, p + delta)]
        mesh = SimpleNamespace(
            materials=[SimpleNamespace(name='M_SJ2_Hair')],
            vertices=Buffer('co', p.astype('f')), loop_triangles=Buffer('vertices', tri),
            loops=Buffer('vertex_index', loops), corner_normals=Buffer('vector', n[loops]),
            color_attributes={'Dye': SimpleNamespace(data=Buffer('color', dye))},
            attributes={'root_t': SimpleNamespace(data=Buffer('value', t))},
            uv_layers={'UVMap': SimpleNamespace(uv=Buffer('vector', uv[loops]))},
            shape_keys=SimpleNamespace(key_blocks=keys), calc_loop_triangles=mock.Mock(),
            normals_split_custom_set=mock.Mock(), update=mock.Mock())
        ctx = SimpleNamespace(object=lambda name: SimpleNamespace(data=mesh),
                              body=SimpleNamespace(data=None), notes={})
        with mock.patch.object(finish, '_clearance', return_value=clear):
            report = finish.apply(ctx)
        self.assertGreater(report['moved'], 0)
        np.testing.assert_array_equal(mesh.vertices.values, keys[0].data.values)
        np.testing.assert_array_equal(mesh.vertices.values[t == 0], p.astype('f')[t == 0])
        np.testing.assert_allclose(keys[1].data.values, mesh.vertices.values + delta, atol=1e-8)
        mesh.normals_split_custom_set.assert_called_once_with(n[loops].tolist())
        mesh.materials[0].name = 'M_SJ2_HuaYan_Hair'
        with self.assertRaises(ValueError):
            finish.apply(ctx)


if __name__ == '__main__':
    unittest.main()
