"""The second export must start with the same source as the first."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import core
import refine


class PackedSource(unittest.TestCase):
    def test_uses_verified_source_even_after_assembly(self):
        reviewed = b'reviewed rig'
        sha = hashlib.sha256(reviewed).hexdigest()
        pointer = f'version https://git-lfs.github.com/spec/v1\noid sha256:{sha}\nsize {len(reviewed)}\n'
        with tempfile.TemporaryDirectory() as tmp, patch.object(core, 'ROOT', Path(tmp)):
            rig = core.ROOT / 'rig.blend'
            cache = core.ROOT / 'source'
            with patch('refine.subprocess.check_output', return_value=pointer.encode()) as git, \
                    patch('refine.subprocess.run') as smudge:
                rig.write_bytes(reviewed)
                self.assertEqual(refine.original(rig, cache), rig)
                self.assertIn(f'{refine.SOURCE}:rig.blend', git.call_args.args[0])
                smudge.assert_not_called()
                rig.write_bytes(b'new delivery')
                smudge.side_effect = lambda *args, **kw: kw['stdout'].write(reviewed)
                recovered = refine.original(rig, cache)
                self.assertEqual(recovered.read_bytes(), reviewed)
                self.assertEqual(refine.original(rig, cache), recovered)
                smudge.assert_called_once()
                recovered.write_bytes(b'damaged cache')
                smudge.side_effect = lambda *args, **kw: kw['stdout'].write(pointer.encode())
                with self.assertRaisesRegex(ValueError, 'Cannot recover'):
                    refine.original(rig, cache)
                self.assertEqual(rig.read_bytes(), b'new delivery')

    def test_weaver_fade_covers_the_break_and_ends_inside_the_atlas_patch(self):
        fade = core.hook(18, 'jaw')._blend()[:, :, 0]
        for x, y in [(3907, 3223), (3916, 3267), (3960, 3312)]:
            self.assertEqual(fade[y - 3160, x - 3840], 1.)
        np.testing.assert_array_equal(fade[[0, -1], :], 0.)
        np.testing.assert_array_equal(fade[:, [0, -1]], 0.)
        for axis in (0, 1):
            self.assertLess(np.max(np.abs(np.diff(fade, axis=axis))), .07)


if __name__ == '__main__':
    unittest.main()
