"""Exercise input selection without launching Blender or Unreal.

    python -B tools/dcc/shuangjin_r2/engine/test_capture.py
"""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

import capture
import core
import guest


class CaptureInputs(unittest.TestCase):
    def test_walk_review_uses_six_distinct_phases_of_each_imported_clip(self):
        marks = {20: {'frames': {'Walk': 35}}, 21: {}, 25: {'frames': {'Walk': 35}}}
        shots = capture.shots(list(marks), 'r2', ['steps'], ['shade'], marks)
        frames = [s for s in shots if s.get('clip') == 'Walk']
        self.assertEqual(len(frames), 18)
        self.assertEqual(len(set(s['file'] for s in shots)), len(shots))
        for angle in (0, 90, 180):
            self.assertEqual([s['at'] for s in frames if s['spin'] == angle], [34 * k / 180. for k in range(6)])
        self.assertTrue(all(s['who'] == [[20, 'r2']] for s in frames))
        self.assertFalse(any(s['who'] == [[25, 'r2']] for s in shots))

    def ticket(self, *args):
        """Use a fresh lab cache and inspect the job the editor would receive."""
        argv = ['capture.py', '--prepare', '--source', 'r2', '--ids', '20', *args]
        with tempfile.TemporaryDirectory() as folder, patch.object(sys, 'argv', argv), \
                patch.object(capture, 'STAMPS', Path(folder) / 'stamps.json'), \
                patch.object(capture, 'python') as run, patch.object(capture.lab, 'launch') as launch, \
                patch.object(core, 'STAGE', core.STAGE), patch.object(core, 'MAPS', core.MAPS):
            capture.main()
            export = run.call_args.args
            scenes = export[export.index('--scenes') + 1]
            job = launch.call_args.args[1]
            self.assertEqual(Path(job['maps']), core.MAPS)
            return guest.scene(20, 'r2', scenes), guest.textures(20, 'r2'), guest.textures(25, 'r2')

    def test_delivery(self):
        self.assertEqual(self.ticket(), (
            core.ART / 'rig' / 'SK_SJ2_20_WaterCarrier.blend',
            core.STAGE / 'Textures' / 'WaterCarrier',
            core.STAGE / 'Textures' / 'HuaYan'))

    def test_working_build(self):
        self.assertEqual(self.ticket('--scenes', 'working', '--stage', 'build'), (
            Path('working').resolve() / '20.blend',
            core.WORK / 'maps' / 'WaterCarrier',
            core.WORK / 'hero' / 'maps'))

    def test_reference_is_independent_of_working_scene(self):
        self.assertEqual(guest.scene(20, 'pinned', Path('working')),
                         core.PINNED_ART / 'rig' / 'SK_SJ_20_WaterCarrier.blend')
        self.assertEqual(guest.textures(20, 'pinned'), core.PINNED_STAGE / 'Textures' / 'WaterCarrier')

    def test_copy_in_a_different_tree_invalidates_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            first, second = [Path(folder) / name / 'map.png' for name in ('working', 'delivered')]
            first.parent.mkdir()
            second.parent.mkdir()
            first.write_bytes(b'first')
            shutil.copy2(first, second)
            self.assertNotEqual(capture.digest([first]), capture.digest([second]))


if __name__ == '__main__':
    unittest.main()
