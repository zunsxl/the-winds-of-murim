"""Check what comes off the residents, the rule their surfaces follow and the meshes made of it. No Unreal, no Blender.

The full proof on all 24 is things_surface.py --check. Here is what runs without the scratch files, and one person as a sample.
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

try:
    import numpy as np
except ImportError:
    np = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for folder in (HERE, ROOT / 'tools/ue_import/resident_fits'):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import aside  # noqa: E402

DATA = json.loads((HERE / 'things.json').read_text(encoding='utf8'))['residents']
RECORD = ROOT / 'Staging/Characters/Residents/things.json'


def here(path):
    """False for a Git LFS pointer, which stands in for a file that was not downloaded."""
    return path.is_file() and path.stat().st_size > 1024


@unittest.skipUnless(np, 'NumPy is not here')
class Files(unittest.TestCase):
    def corners(self):
        import things_fbx
        rng = np.random.default_rng(5)
        return things_fbx.Corners(rng.normal(size=(12, 3)).round(3), rng.random((12, 2)), rng.random((12, 2)), rng.normal(size=(12, 3)),
                                  rng.random((12, 4)), np.full(12, 'X'))

    def test_a_written_mesh_reads_back_the_same(self):
        import things_fbx
        want = {'M_SJ2_Rope': self.corners(), 'M_SJ2_Timber': self.corners()}
        with tempfile.TemporaryDirectory() as tmp:
            things_fbx.write(Path(tmp) / 'x.fbx', 'X', want)
            got = things_fbx.read(Path(tmp) / 'x.fbx')
        self.assertEqual(set(got), {'Rope', 'Timber'})
        for slot, c in want.items():
            for field in ('rest', 'main', 'detail', 'normal', 'dye'):
                np.testing.assert_allclose(getattr(got[slot.removeprefix('M_SJ2_')], field), getattr(c, field), atol=1e-12)

    def test_the_bytes_are_the_same_every_time(self):
        import things_fbx
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp) / f'{k}.fbx' for k in range(2)]
            for path in paths:
                things_fbx.write(path, 'X', {'M_SJ2_Rope': self.corners()})
            self.assertEqual(*(path.read_bytes() for path in paths))


@unittest.skipUnless(np, 'NumPy is not here')
class Shared(unittest.TestCase):
    def test_sizes_and_origins(self):
        import things_shared
        size = {}
        for name, build in things_shared.BUILD.items():
            v, tri, rgb = things_shared.arrays(build())
            self.assertEqual(len(v), len(rgb))
            self.assertLess(tri.max(), len(v))
            size[name] = v.min(0) * 100., v.max(0) * 100.
        low, high = size['Bowl']
        np.testing.assert_allclose(high - low, (12., 12., 6.5), atol=.5)
        low, high = size['Chopsticks']
        self.assertAlmostEqual(high[1] - low[1], 24., delta=.2)
        self.assertAlmostEqual(low[1], -15.5, delta=.1)
        low, high = size['Bundle']
        np.testing.assert_allclose(high - low, (42., 30., 26.), atol=.6)
        np.testing.assert_allclose(high + low, 0., atol=1e-6)

    def test_the_leaning_broom_lies_flat_on_the_floor(self):
        import things_shared
        v = things_shared.arrays(things_shared.broom())[0]
        a = np.radians(-things_shared.LEAN)
        z = (v @ np.array(((1, 0, 0), (0, np.cos(a), -np.sin(a)), (0, np.sin(a), np.cos(a)))).T)[:, 2]
        floor = -things_shared.REACH * np.cos(a)
        tips = z[v[:, 2] < -things_shared.REACH + .06]
        self.assertGreater(z.min(), floor - .002)
        self.assertLess(np.median(tips), floor + .015)


class Rules(unittest.TestCase):
    def test_every_person_has_a_rule_and_the_same_key(self):
        rules = aside.rules()
        self.assertEqual(sorted(rules), list(range(1, 25)))
        self.assertEqual({i: r['key'] for i, r in rules.items()}, {int(i): r['key'] for i, r in DATA.items()})
        for i, row in DATA.items():
            loads = any(box['what'] == 'Load' for box in rules[int(i)]['boxes']) or bool(rules[int(i)]['charts'])
            self.assertEqual(loads, 'load' in row, row['key'])
            self.assertEqual(len(rules[int(i)].get('tuck', ())), len(row.get('tuck', ())))

    def test_the_shader_leaves_everybody_else_alone(self):
        code = aside.code()
        self.assertLess(code.index('if (who == 0) return float4(Shift, 0);'), code.index('who == 1)'))
        self.assertEqual(code.count('[branch] if (who == '), 25)

    @unittest.skipUnless(np, 'NumPy is not here')
    def test_a_cuff_inside_a_box_stays_and_a_rope_goes(self):
        import things_surface
        rule = dict(charts=[[2., 3.]], boxes=[dict(what='Left', at=[60., 0., 100.], half=[5., 5., 5.],
                                                   stay=[dict(chart=[0., 0.], at=[56., 0., 100.], half=[1., 5., 5.])])])
        rest = np.array([(60., 0., 100.), (56., 0., 100.), (60., 0., 100.), (0., 0., 100.), (0., 0., 100.), (56., 0., 100.)])
        chart = np.array([(1., 1.), (0., 0.), (0., 0.), (2., 3.0005), (2., 3.002), (.5, 0.)])
        self.assertEqual(things_surface.taken(rule, rest, chart).tolist(), [True, False, True, True, False, True])

    def test_the_rule_is_exact_on_a_real_person(self):
        try:
            import scipy  # noqa: F401
        except ImportError:
            self.skipTest('SciPy is not here')
        import person
        import things_fbx
        import things_surface
        legs = json.loads(aside.LEGS.read_text(encoding='utf8'))['residents']
        for i in (9, 13, 16):
            stem = f'SK_SJ2_{i:02d}_{DATA[str(i)]["key"]}.fbx'
            if not (person.PEOPLE / f'{i:02d}.npz').is_file() or not all(here(things_fbx.STAGE / level / stem) for level in things_fbx.LEVELS):
                self.skipTest('The dump or the delivered meshes are not here')
            self.assertEqual(things_surface.one(i, aside.rules()[i], legs.get(str(i)))[1], [])

    def test_legs_go_in_only_where_the_offline_rule_says(self):
        legs = json.loads(aside.LEGS.read_text(encoding='utf8'))
        code = aside.legs_code()
        self.assertLess(code.index('if (Strength <= 0) return Shift;'), code.index('who == '))
        if np is None:
            return
        import slim
        self.assertEqual(({int(i): r['hem'] for i, r in legs['residents'].items()}, legs['share']), ({i: round(100. * h, 1) for i, h in slim.HEM.items()}, slim.SHARE))
        import things_surface
        rule = dict(charts=[[2., 3.]], hem=20., hip=[[10., 0., 90.], [-10., 0., 90.]], knee=[[10., 0., 45.], [-10., 0., 45.]], ankle=[[10., 0., 9.], [-10., 0., 9.]])
        rest = np.array([(20., 0., 50.), (-20., 0., 50.), (20., 0., 50.), (20., 0., 21.), (20., 0., 83.), (20., 0., 50.)])
        out = np.array([(1., 0., 0.), (-1., 0., 0.), (1., 0., 0.), (1., 0., 0.), (1., 0., 0.), (-1., 0., 0.)])
        chart = np.array([(2., 3.), (2., 3.), (2., 3.1), (2., 3.), (2., 3.), (2., 3.)])
        np.testing.assert_allclose(things_surface.drawn(rule, rest, chart, out), (8.5, 8.5, 0., 0., 0., 0.), atol=1e-9)


@unittest.skipUnless(RECORD.is_file(), 'No record yet')
class Record(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(RECORD.read_text(encoding='utf8'))

    def test_every_thing_is_there(self):
        rules, names = aside.rules(), {(r['id'], r['what']) for r in self.data['things']}
        want = {(i, box['what']) for i, r in rules.items() for box in r['boxes']} | {(i, 'Load') for i, r in rules.items() if r['charts']}
        self.assertEqual(names, want | {(0, name) for name in ('Bowl', 'Chopsticks', 'Broom', 'Bundle')})

    def test_it_stands_for_these_rules_and_files(self):
        self.assertEqual(self.data['rulesSha256'], hashlib.sha256(aside.RULES.read_bytes()).hexdigest())
        for row in self.data['things']:
            for path, want in ((ROOT / row['source'], row['sourceSha256']),
                               (ROOT / 'Content' / (row['asset'].removeprefix('/Game/') + '.uasset'), row['assetSha256'])):
                if here(path):
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), want, path.name)


if __name__ == '__main__':
    unittest.main()
