"""Packed garment corrections on a small synthetic skin. No Blender required."""
from types import SimpleNamespace
import unittest
from unittest import mock

import numpy as np

import core
import finish_drape as drape


class DrapeTest(unittest.TestCase):
    def test_front_and_rear_hem_move_with_their_trim(self):
        rules = core.settings(18, 'drape')
        names = np.array(['Pleated skirt', 'Pleated skirt hem band', 'Long apron',
                          'Long apron darn', 'Long apron darn stitches', 'Trouser leg_l',
                          'Pleated skirt', 'Pleated skirt'])
        v = np.tile([.15, -.2, .2], (len(names), 1))
        v[-2] = [-.15, .21, .2]
        v[-1, 2] = .85
        pull, move = drape._field(v, names, **rules)
        np.testing.assert_allclose(pull, [.235] * 5 + [0., -.08, 0.])
        np.testing.assert_allclose(move, [-.008] * 5 + [0., .011, 0.])

    def test_fold_stays_fixed_at_both_ends(self):
        v = np.array([[.06, -.1, z] for z in [.40, .59, .625, .70, .855, .88]])
        pull, move = drape._field(v, np.repeat('Under coat front fold', len(v)),
                                  **core.settings(24, 'drape'))
        np.testing.assert_allclose(pull, [0., 0., .355, .71, 0., 0.])
        np.testing.assert_array_equal(move, 0.)

    def test_robe_and_under_skirt_follow_the_same_leg(self):
        names = np.array(['Robe', 'Under skirt'] * 3)
        points = np.array([[x, y, .22] for x in [-.14, -.012, .14] for y in [-.24, -.2]])
        pull, move = drape._field(points, names, **core.settings(22, 'drape'))
        np.testing.assert_allclose(pull, [-.2, -.2, 0., 0., .2, .2])
        np.testing.assert_array_equal(move, 0.)

    def test_full_skirt_responds_at_the_front_and_back_but_leaves_sides_free(self):
        points = np.array([[.1, y, .3] for y in [-.23, 0., .23]])
        pull, move = drape._field(points, np.repeat('Full skirt', 3), **core.settings(5, 'drape'))
        np.testing.assert_allclose(pull, [.21, 0., .225])
        np.testing.assert_array_equal(move, 0.)

    def test_unknown_pieces_trousers_and_excess_transfer_fail(self):
        v = np.array([[.1, -.15, .60]])
        names = np.array(['Trouser leg_r'])
        with self.assertRaises(ValueError):
            drape._field(v, names, **core.settings(6, 'drape'))
        with self.assertRaises(ValueError):
            drape._field(v, names, names.tolist(), [])
        rules = core.settings(6, 'drape')
        with self.assertRaises(ValueError):
            drape._field(v, np.array(rules['pieces']), rules['pieces'], rules['zones'] * 4)

    def test_only_existing_joint_pairs_on_the_apron_change(self):
        joints = ['pelvis', 'thigh_r', 'thigh_l', 'calf_r', 'calf_l']
        groups = {name: SimpleNamespace(index=k) for k, name in enumerate(joints)}
        points = np.array([[x, -.15, .60] for x in [.1, -.1, .1, -.1]])
        vertices = mock.MagicMock()
        rows = [[SimpleNamespace(group=k, weight=w) for k, w in enumerate(weights)]
                for weights in ((.25, .25, .5), (.25, .25, .5), (.25, .75), (.25, .25, .5))]
        vertices.__getitem__.side_effect = lambda i: SimpleNamespace(groups=rows[i])
        data = SimpleNamespace(vertices=vertices, update=mock.Mock())
        part = SimpleNamespace(obj=SimpleNamespace(data=data, vertex_groups=groups), v=points,
                               notes={'names': np.array(['Oilcloth apron'] * 3 + ['Trouser leg_r'])})
        bones = [SimpleNamespace(name=name) for name in reversed(joints)]
        ctx = SimpleNamespace(settings=lambda key: core.settings(6, key),
                              arm=SimpleNamespace(data=SimpleNamespace(bones=bones)))
        with mock.patch.object(drape.rig_skin, 'gather', return_value=[part]) as gather:
            drape.apply(ctx)
        gather.assert_called_once_with(ctx, list(reversed(joints)), ('Garments',))
        self.assertEqual([[g.weight * 1024 for g in row] for row in rows],
                         [[256, 174, 594], [256, 420, 348], [256, 768], [256, 256, 512]])
        np.testing.assert_allclose(points[:, 1], [-.161, -.161, -.161, -.15])
        vertices.foreach_set.assert_called_once()
        data.update.assert_called_once()

    def test_other_residents_need_no_mesh_access(self):
        drape.apply(SimpleNamespace(settings=lambda key: {}))


if __name__ == '__main__':
    unittest.main()
