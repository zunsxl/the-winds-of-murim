"""Check packed garment weight transfers without Blender."""
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import finish_strain


class Strain(unittest.TestCase):
    def setUp(self):
        groups = [SimpleNamespace(name=n) for n in ('thigh_l', 'calf_l', 'pelvis', 'thigh_twist_02_l')]
        vertices = [SimpleNamespace(groups=[SimpleNamespace(group=i, weight=q / 1024)
                                            for i, q in enumerate((528, 473, 15, 8))]) for _ in range(2)]
        self.obj = SimpleNamespace(vertex_groups=groups, data=SimpleNamespace(vertices=vertices, update=Mock()))
        self.row = [0, 'calf_l', 473, 'thigh_l', 528, 15]

    def weights(self, index):
        return [g.weight * 1024 for g in self.obj.data.vertices[index].groups]

    def test_transfer_preserves_support_sum_and_other_vertices(self):
        ctx = SimpleNamespace(settings=lambda name: {'Trouser': [self.row]}, notes={}, object=Mock(return_value=self.obj))
        surface = SimpleNamespace(pieces=lambda obj: (['Trouser'], [0, 0]))
        with patch.dict(sys.modules, surface=surface):
            finish_strain.apply(ctx)
            with self.assertRaisesRegex(ValueError, 'original weights'):
                finish_strain.apply(ctx)
        ctx.object.assert_called_with('Garments')
        self.assertEqual(ctx.notes['strain'], {'vertices': 1})
        self.assertEqual(self.weights(0), [543, 458, 15, 8])
        self.assertEqual(self.weights(1), [528, 473, 15, 8])
        self.obj.data.update.assert_called_once_with()

    def test_invalid_stroke_does_not_partially_paint(self):
        for row in (self.row, [-1, *self.row[1:]], [2, *self.row[1:]],
                    [1, 'missing', 473, 'thigh_l', 528, 15],
                    [1, 'calf_l', 473, 'thigh_l', 527, 15],
                    [1, 'calf_l', 473, 'calf_l', 473, 15],
                    *([1, *self.row[1:-1], q] for q in (0, 473, -1, 1.5))):
            with self.subTest(row=row), self.assertRaises(ValueError):
                finish_strain._paint(self.obj, ['Trouser'], [0, 0], {'Trouser': [self.row, row]})
        with self.assertRaisesRegex(ValueError, 'Expected Trouser'):
            finish_strain._paint(self.obj, ['Cuff'], [0, 0], {'Trouser': [self.row]})
        self.assertEqual(self.weights(0), [528, 473, 15, 8])
        self.obj.data.update.assert_not_called()

    def test_other_residents_need_no_garments(self):
        finish_strain.apply(SimpleNamespace(settings=lambda name: {}))


if __name__ == '__main__':
    unittest.main()
