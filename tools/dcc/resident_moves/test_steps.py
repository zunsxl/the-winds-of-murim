"""Check the table of steps: its hash, its picture and its record. The proof on the 72 real meshes is steps.py verify."""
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
import steps  # noqa: E402


def here(path):
    """False for a Git LFS pointer, which stands in for a file that was not downloaded."""
    return path.is_file() and path.stat().st_size > 1024


@unittest.skipUnless(np, 'NumPy is not here')
class Table(unittest.TestCase):
    def test_every_place_gets_a_cell_of_its_own(self):
        places = np.unique(np.random.default_rng(3).integers(-32000, 32000, (5000, 3)), axis=0)
        number, where, size = steps.perfect(places)
        self.assertEqual(len(np.unique(where)), len(places))
        self.assertLess(where.max(), size)
        first, second = steps.hashes(places)
        again = steps.cell(second, number[(first % np.uint64(len(number))).astype('i8')].astype('u8'), size)
        np.testing.assert_array_equal(again.astype('i8'), where)

    def test_a_point_at_a_rim_is_entered_on_both_sides(self):
        inside, rim = np.array((1., 2., 3.)), np.array((1. + .5 / steps.GRID, 2., 3.))
        self.assertEqual(len(steps.grid([inside])[0]), 1)
        places, of = steps.grid([inside, rim])
        self.assertEqual((of == 1).sum(), 2)
        for nudge in (-3e-5, 3e-5):                      # cm, as far as Unreal moves a point
            at = np.floor((rim + (nudge, 0, 0)) * steps.GRID + .5).astype('i8')
            self.assertTrue((places[of == 1] == at).all(axis=1).any())

    def test_the_picture_gives_back_what_went_in(self):
        from PIL import Image
        points = np.random.default_rng(4).uniform((-90, -100, 0), (90, 50, 190), (3000, 3))
        rng = np.random.default_rng(5)
        rows = np.stack((np.rint(rng.uniform(-1., 6.9, 3000) * steps.SCALE) / steps.SCALE, rng.integers(0, 32, 3000) / steps.GAPS), 1)
        places, of = steps.grid(points)
        number, where, size = steps.perfect(places)
        entry = np.zeros(size + size % 2, 'i8')
        entry[where] = steps.pack(rows[of])
        pair = entry[::2] | entry[1::2] << 12
        head = np.zeros((steps.HEAD * 3, 3), 'u1')
        head[0], head[21:24] = steps.triple(45000), [steps.triple(v) for v in (len(head), len(number), size)]
        flat = np.concatenate((head, np.stack((number & 255, number >> 8, 0 * number), 1).astype('u1'), np.stack((pair & 255, pair >> 8 & 255, pair >> 16), 1).astype('u1')))
        with tempfile.TemporaryDirectory() as tmp:
            Image.fromarray(np.concatenate((flat, np.zeros((-len(flat) % 64, 3), 'u1'))).reshape(-1, 64, 3)).save(Path(tmp) / 'x.png')
            look = steps.Lookup(Path(tmp) / 'x.png')
        self.assertEqual(look.step(), 4.5)
        np.testing.assert_allclose(look.entry(7, points), rows, atol=1e-9)

    def test_nothing_is_exactly_nothing(self):
        self.assertEqual(steps.SCALE / steps.SCALE - 1., 0.)


class Shader(unittest.TestCase):
    def test_both_sides_use_the_same_numbers(self):
        source, code = Path(steps.__file__).read_text(encoding='utf8'), aside.STEPS
        for number in ('2c1b3c6d', '297a2d39', '9e3779b1', '85ebca77', '165667b1', '9e3779b9'):
            self.assertIn('0x' + number, source)
            self.assertIn('0x' + number, code)
        self.assertIn(f'Rest * {steps.GRID} ', code)
        self.assertIn(f'& 127) / {steps.SCALE}. - 1', code)
        self.assertIn(f'& 31) / {steps.GAPS}.;', code)
        self.assertIn(f'& {steps.WIDE - 1}, (i) >> {steps.WIDE.bit_length() - 1}', code)

    def test_no_strength_changes_nothing(self):
        self.assertLess(aside.STEPS.index('if (Strength <= 0 || Gone > .5) return Shift;'), aside.STEPS.index('who'))


@unittest.skipUnless(steps.RECORD.is_file(), 'No record yet')
class Record(unittest.TestCase):
    def test_all_levels_of_everybody_match(self):
        data = json.loads(steps.RECORD.read_text(encoding='utf8'))
        self.assertEqual([r['id'] for r in data['residents']], list(range(1, 25)))
        for row in data['residents']:
            self.assertEqual([level['missed'] for level in row['levels']], [0, 0, 0], row['key'])
            mesh = steps.CONTENT / row['key'] / f'SK_SJ2_{row["id"]:02d}_{row["key"]}.uasset'
            if here(mesh):
                self.assertEqual(steps.digest(mesh), row['mesh'], f'{row["key"]} has another mesh. Run steps.py')
        asset = ROOT / 'Content' / (data['asset'].removeprefix('/Game/') + '.uasset')
        if here(asset):
            self.assertEqual(hashlib.sha256(asset.read_bytes()).hexdigest(), data['assetSha256'])


if __name__ == '__main__':
    unittest.main()
