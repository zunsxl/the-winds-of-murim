"""The inspection stamp follows the map and every imported asset it looked at. No Unreal launch."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.shuangjin.engine import run

MESH = "Content/Shuangjin/Meshes/Houses/SM_House_D1_01.uasset"
SHELTER = "Content/Shuangjin/Textures/T_SJ_Shelter.uasset"


class InspectionStamp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in (MESH, SHELTER, "Content/Maps/L_ShuangjinCrossings.umap", "Content/Shuangjin/Materials/MI_Stone.uasset"):
            self.write(name, b"first")
        changes = patch.multiple(run, ROOT=self.root, CITY_MAP=self.root / "Content/Maps/L_ShuangjinCrossings.umap",
                                 DETAIL_MAP=self.root / "Content/Maps/L_ShuangjinCrossings_Detail.umap",
                                 INSPECTED=self.root / "Saved/Crossings/inspected.txt")
        changes.start()
        self.addCleanup(changes.stop)
        run.INSPECTED.parent.mkdir(parents=True)

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def inspect(self, code=0, during=lambda: None):
        def launch(*args, **kwargs):
            during()
            return code

        with patch.object(run, "launch", side_effect=launch), patch.object(sys, "argv", ["run.py", "inspect"]), \
                contextlib.redirect_stdout(io.StringIO()):
            return run.main()

    def test_a_changed_mesh_or_material_needs_a_new_inspection(self):
        self.assertFalse(run.map_is_inspected())
        self.assertEqual(self.inspect(), 0)
        self.assertTrue(run.map_is_inspected())
        for name in (MESH, "Content/Shuangjin/Materials/MI_Stone.uasset", "Content/Maps/L_ShuangjinCrossings.umap"):
            with self.subTest(name):
                self.write(name, b"second")
                self.assertFalse(run.map_is_inspected())
                self.write(name, b"first")
                self.assertTrue(run.map_is_inspected())
        added = self.write("Content/Shuangjin/Meshes/Houses/SM_New.uasset", b"x")
        self.assertFalse(run.map_is_inspected())
        added.unlink()

    def test_the_shelter_bake_that_follows_keeps_the_stamp(self):
        self.inspect()
        self.write(SHELTER, b"baked again")
        self.assertTrue(run.map_is_inspected())

    def test_the_detail_sublevel_is_tracked_by_the_inspection_stamp(self):
        detail = self.write("Content/Maps/L_ShuangjinCrossings_Detail.umap", b"v1")
        self.assertEqual(self.inspect(), 0)
        self.assertTrue(run.map_is_inspected())
        detail.write_bytes(b"v2")
        self.assertFalse(run.map_is_inspected())
        detail.write_bytes(b"v1")
        self.assertTrue(run.map_is_inspected())

    def test_the_runtime_runoff_packages_are_part_of_the_inspection(self):
        paths = [self.write("Content/VFX/Crossings/" + name + ".uasset", b"first")
                 for name in ("NS_CrossingsBankRunoff", "M_CityBankRunoff")]
        self.assertEqual(self.inspect(), 0)
        for path in paths:
            path.write_bytes(b"new")
            self.assertFalse(run.map_is_inspected())
            path.write_bytes(b"first")
            self.assertTrue(run.map_is_inspected())

    def test_a_failed_inspection_or_the_old_map_only_stamp_is_not_enough(self):
        run.INSPECTED.write_text(run.map_digest() + "\n")
        self.assertFalse(run.map_is_inspected())
        self.assertNotEqual(self.inspect(code=1), 0)
        self.assertFalse(run.map_is_inspected())
        for text in ("", "{", "[]", json.dumps({"mapSha256": run.map_digest()})):
            run.INSPECTED.write_text(text)
            self.assertFalse(run.map_is_inspected())

    def test_the_game_never_starts_on_modules_that_do_not_match_the_source(self):
        """Every capture and measurement goes through this one door. Import and inspection may still run."""
        from tools.shuangjin.engine import air_pass, capture, motion_pass, presets, weather_pass
        for module in (air_pass.capture, capture, motion_pass.capture, presets, weather_pass.capture):
            self.assertEqual(module.launch.__code__.co_filename, run.launch.__code__.co_filename)
        with patch.object(run, "run_editor", return_value=0) as editor, patch.object(run, "strip_editor_litter"), \
                patch.object(run, "LOGS", self.root / "logs"), contextlib.redirect_stdout(io.StringIO()) as out:
            with patch.object(run, "stale", return_value="Source changed") as check:
                self.assertNotEqual(run.launch(["/Game/Maps/M", "-game"], "x.log", {}), 0)
                editor.assert_not_called()
                self.assertIn("refusing to start the game: Source changed", out.getvalue())
                check.assert_called_once_with(self.root)
                self.assertEqual(run.launch([run.TEMPLATE, "-ExecutePythonScript=x"], "x.log", {}), 0)
            with patch.object(run, "stale", return_value=""):
                self.assertEqual(run.launch(["/Game/Maps/M", "-game"], "x.log", {}), 0)
        self.assertEqual(editor.call_count, 2)

    def test_assets_that_change_while_the_editor_looks_are_not_stamped(self):
        code = self.inspect(during=lambda: self.write(MESH, b"swapped"))
        self.assertNotEqual(code, 0)
        self.assertFalse(run.map_is_inspected())


if __name__ == "__main__":
    unittest.main()
