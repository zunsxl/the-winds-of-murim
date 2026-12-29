"""Keep only fitted cards, in packed order, when constructing detail levels."""
import unittest
from types import SimpleNamespace

import numpy as np

import finish_levels as levels
from test_finish_hair import Buffer, ribbon


class Thinning(unittest.TestCase):
    def setUp(self):
        colours = np.array([[.10, .08, .04, .3], [.13, .09, .03, .2], [.14, .12, .095, .37]], 'f')
        self.solved = dict(dye=colours, layer=np.array([2, 4, 3]), rank=np.array([.8, .9, .2]),
                           tag=np.array([3, 1, 4]), nose=np.array([0., .1, 1.6]))

    def test_dropped_cards_and_changed_order(self):
        result = levels.priorities(self.solved, self.solved['dye'][[2, 0]], np.zeros((2, 3)))
        for key in ('layer', 'rank', 'tag'):
            np.testing.assert_array_equal(result[key], self.solved[key][[2, 0]])

    def test_mismatched_or_ambiguous_dyes_do_not_silently_move_a_lock(self):
        colours = self.solved['dye']
        with self.assertRaisesRegex(ValueError, 'does not match'):
            levels.priorities(self.solved, colours + .01, np.zeros((3, 3)))
        with self.assertRaisesRegex(ValueError, 'Two packed'):
            levels.priorities(self.solved, colours[[2, 2]], np.zeros((2, 3)))
        self.solved.update(dye=colours[[0, 0, 1]], root=np.array([[0., 1., 0.], [0., 2., 0.], [0., 0., 0.]]))
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            levels.priorities(self.solved, colours[:1], [[0., 1.5, 0.]])
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            levels.priorities(self.solved, colours[:1], [[0., 4., 0.]])
        result = levels.priorities(self.solved, colours[[0, 0]], [[0., 2.1, 0.], [0., .93, 0.]])
        np.testing.assert_array_equal(result['tag'], [1, 3])

    def test_fitted_geometry_in_solver_coordinates(self):
        p, n, uv, t, dye, tri = ribbon('beard')
        loops = tri.ravel()
        p[-1] += [.001, .002, .001]
        root = np.tile([.001, 0., .003], (len(p), 1))
        mesh = SimpleNamespace(
            vertices=Buffer('co', p.astype('f')), loops=Buffer('vertex_index', loops),
            corner_normals=Buffer('vector', n[loops]), uv_layers={'UVMap': SimpleNamespace(uv=Buffer('vector', uv[loops]))},
            color_attributes={'Dye': SimpleNamespace(data=Buffer('color', dye))},
            attributes={'root_t': SimpleNamespace(data=Buffer('value', t)),
                        'root_at': SimpleNamespace(data=Buffer('vector', root))})
        out = levels.packed(SimpleNamespace(data=mesh), self.solved)
        np.testing.assert_array_equal(out['size'], [[11, 3]])
        np.testing.assert_array_equal(out['tag'], [4])
        np.testing.assert_allclose(out['uv'], uv, atol=1e-7)
        np.testing.assert_allclose(out['n'], n)
        np.testing.assert_allclose(out['p'] * .001 + out['nose'], p, atol=1e-7)
        np.testing.assert_allclose(out['root'] * .001 + out['nose'], root[:1], atol=1e-7)


if __name__ == '__main__':
    unittest.main()
