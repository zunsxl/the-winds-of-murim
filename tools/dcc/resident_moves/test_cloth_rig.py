"""Check the patcher of the delivered FBX files. The proof on all 72 files is cloth_check.py."""
from pathlib import Path
import struct
import sys
import unittest
from unittest import mock

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    np = None

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if np:
    import cloth_build
    import cloth_rig as rig
    import person as people
    import things_fbx as fbx

STEM = 'SK_SJ2_05_TeaFactor'


def here(path):
    """False for a Git LFS pointer, which stands in for a file that was not downloaded."""
    return path.is_file() and path.stat().st_size > 1024


READY = bool(np) and here(fbx.STAGE / 'LOD2' / f'{STEM}.fbx') and here(people.PEOPLE / '05.npz') and here(rig.design_file(5))


@unittest.skipUnless(np, 'Needs NumPy and SciPy')
class Records(unittest.TestCase):
    def test_a_file_comes_out_as_it_went_in(self):
        inner = rig.record(b'Vertices', [np.arange(6, dtype='<f8')])
        nodes = [rig.record(b'Objects', [], [rig.record(b'Geometry', [fbx.Long(7), 'a\0\1Geometry', 'Mesh'], [inner])]), rig.record(b'Takes', [])]
        head = b'Kaydara FBX Binary  \0\x1a\0' + struct.pack('<I', 7400)
        foot = bytes(range(16)) + bytes(4) + bytes(9) + struct.pack('<I', 7400) + bytes(120) + bytes(16)
        data = rig.dump(head, nodes, foot)
        again, _, closed = rig.parse(data, 27, len(data))
        self.assertTrue(closed)
        self.assertEqual([n.name for n in again], [b'Objects', b'Takes'])
        self.assertEqual(rig.dump(head, again, foot), data)
        geometry = again[0].inside[0]
        self.assertEqual(geometry.values()[0], 7)
        np.testing.assert_array_equal(geometry.one(b'Vertices').values()[0], np.arange(6))

    def test_angles_give_back_the_turn(self):
        from scipy.spatial.transform import Rotation
        turns = Rotation.random(20, random_state=2).as_matrix()
        turns = [*turns, Rotation.from_euler('xyz', (20., 90., 0.), degrees=True).as_matrix(), rig.UPRIGHT[:3, :3]]
        for r in turns:
            np.testing.assert_allclose(Rotation.from_euler('xyz', rig.euler(r), degrees=True).as_matrix(), r, atol=1e-6)

    def test_a_point_keeps_the_share_of_each_delivered_joint(self):
        above = np.r_[0, 1, np.zeros(9, int), 1]                         # two joints, nine cloth joints on the first and one on the other
        given = np.zeros((3, 12))
        given[0, [2, 3, 11]] = .2, .2, .6
        given[1, 2:11] = np.arange(1., 10.) / 45.
        given[2, 0] = 1.
        own = np.array(((.5, .5), (.75, .25), (.25, .75)))
        ids, w = rig.divided(own, given, above)
        self.assertEqual({k: round(v, 6) for k, v in zip(ids[0], w[0]) if v}, {2: .25, 3: .25, 11: .5})
        out = rig.dense(above[ids], w, 2)
        np.testing.assert_allclose(out, own)
        self.assertEqual((w[1] > 0.).sum(), rig.SPLIT)                   # the smallest shares went back to the joint
        self.assertEqual({k: round(v, 6) for k, v in zip(ids[2], w[2]) if v}, {0: .25, 1: .75})

    def test_a_mesh_has_255_joints_at_most(self):
        known, names = [f'joint_{k}' for k in range(104)], [f'cloth_{k:03d}' for k in range(152)]
        rows = lambda n: dict(joints=np.array(names[:n]), parents=np.array(known[:1] * n), at=np.zeros((n, 3)))
        self.assertEqual(len(rig.read_joints(rows(151), known, STEM)[0]), 151)
        with self.assertRaisesRegex(ValueError, '256 joints'):
            rig.read_joints(rows(152), known, STEM)

    def test_a_reduced_point_asks_its_own_piece(self):
        old = np.array(((0., 0., 0.), (0., 1., 0.)))                    # apron and coat, a centimetre apart
        charts = np.array(((1., 0.), (2., 0.)))
        rest = np.array(((0., .1, 0.), (0., .9, 0.)))
        self.assertEqual(rig.nearest_of(old, charts, rest, charts[::-1], True).tolist(), [1, 0])
        self.assertEqual(rig.nearest_of(old, charts, rest, charts[::-1], False).tolist(), [0, 1])


@unittest.skipUnless(READY, 'The delivery, the dump or the design is not here')
class Patched(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.person = people.Person(5, cloth=False)
        cls.design = rig.read_design(5, cls.person)

    def test_the_smallest_file_gains_joints_and_loses_nothing(self):
        import tempfile
        import cloth_check
        with tempfile.TemporaryDirectory() as tmp:
            after = Path(tmp) / 'a.fbx'
            after.write_bytes(rig.patched(self.person, self.design, 'LOD2'))
            before = fbx.STAGE / 'LOD2' / f'{STEM}.fbx'
            changed, new = cloth_check.same_but_skin(before, after)
            self.assertEqual((changed, len(new)), ([], 2 * len(self.design['names'])))
            meshes, joints = cloth_check.skin_of(after)
            self.assertEqual({n: joints[n][0] for n in self.design['names']}, dict(zip(self.design['names'], self.design['parents'])))
            up = dict(zip(self.design['names'], self.design['parents']))
            for mesh, (v, clusters) in cloth_check.skin_of(before)[0].items():
                was, now = np.zeros((2, len(v), len(self.design['known'])))
                count = np.zeros(len(v), int)
                for into, of in ((was, clusters), (now, meshes[mesh][1])):
                    for name, (index, weight) in of.items():
                        np.add.at(into[:, self.design['known'].index(up.get(name, name))], index, weight)
                for index, _ in meshes[mesh][1].values():
                    np.add.at(count, index, 1)
                np.testing.assert_allclose(now, was, atol=1e-6)     # a joint and its cloth joints together carry what the joint carried
                self.assertLessEqual(count.max(), rig.SPLIT)

    def test_a_bad_design_is_refused(self):
        with np.load(rig.design_file(5)) as data:
            good = {k: data[k] for k in data.files}
        part = next(k.removesuffix('_which') for k in good if k.endswith('_which'))
        spoilt = {'names': dict(joints=np.array(['pelvis', *good['joints'][1:]])), 'hang': dict(parents=np.array(['tail', *good['parents'][1:]])),
                  'another share': {f'{part}_w': good[f'{part}_w'] * .5}, 'points twice': {f'{part}_which': good[f'{part}_which'] * 0}}
        for text, change in spoilt.items():
            store = mock.MagicMock()
            store.__enter__.return_value = mock.MagicMock(files=list(good), __getitem__=lambda _, k, change=change: {**good, **change}[k])
            real = np.load
            with self.subTest(text), mock.patch.object(rig.np, 'load', side_effect=lambda path, store=store: store if path == rig.design_file(5) else real(path)):
                self.assertRaisesRegex(ValueError, text, rig.read_design, 5, self.person)


@unittest.skipUnless(np, 'Needs NumPy and SciPy')
class Build(unittest.TestCase):
    def test_one_person_alone_leaves_the_shared_tables(self):
        import tempfile
        with tempfile.TemporaryDirectory(dir=cloth_build.ROOT / 'Saved') as tmp, mock.patch.object(cloth_build, 'OUT', Path(tmp)), \
                mock.patch.object(cloth_build.subprocess, 'run') as run, mock.patch.object(cloth_build, 'print', create=True):
            run.return_value.returncode = 0
            self.assertEqual(cloth_build.main(['--ids', '5', '--since', 'clips']), 0)
        called = [Path(c.args[0][2]).stem for c in run.call_args_list]
        self.assertEqual(called, ['import_resident_moves', 'import_residents', 'cloth_readback', 'things_proof', 'things_proof'])


if __name__ == '__main__':
    unittest.main()
