"""Exercise the city command line without launching an editor or modifying any package."""

import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import run_ue_steps as runner


ROOT = Path(__file__).resolve().parents[2]


class CitySteps(unittest.TestCase):
    def test_city_maps_and_flags(self):
        for action, module, flag in (
            ("sj-import", "import_shuangjin_assets", "-SJDeltaImport"),
            ("sj-rebind", "build_shuangjin_materials_vfx", "-SJRebind"),
            ("sj-build", "build_shuangjin_materials_vfx", "-SJBuildOnly"),
            ("sj-readback", "build_shuangjin_materials_vfx", "-SJPreviewOnly"),
            ("sj-swatches", "build_shuangjin_materials_vfx", "-SJPreviewOnly"),
            ("sj-assemble", "assemble_shuangjin", None),
            ("sj-lock", "assemble_shuangjin", "-SJLock"),
            ("sj-preview", "assemble_shuangjin", "-SJPreview"),
            ("sj-survey", "assemble_shuangjin", "-SJSurvey"),
            ("sj-handoff", "assemble_shuangjin", "-SJHandoff"),
        ):
            with self.subTest(action=action), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(runner.main(["--steps", action, "--dry-run"]), 0)
                plan = json.loads(out.getvalue())
                self.assertEqual(plan["steps"], [f"tools/ue_import/{module}.py"])
                city = action in {"sj-lock", "sj-preview", "sj-survey", "sj-handoff"}
                expected = "/Game/Maps/L_Shuangjin" if city else "/Engine/Maps/Templates/Template_Default"
                self.assertEqual(plan["map"], expected)
                self.assertIn("-SJCitySurfaces", plan["editor_flags"])
                if flag:
                    self.assertIn(flag, plan["editor_flags"])
                self.assertEqual("-SJBuildOnly" in plan["editor_flags"],
                                 action in {"sj-rebind", "sj-build", "sj-readback"})

    def test_city_launch_uses_absolute_entry_point_and_propagates_failure(self):
        with mock.patch.dict("os.environ", {"UE_EDITOR_CMD": sys.executable, "TWOM_USE_WIN_MIRROR": "0"}), \
                mock.patch.object(runner, "_load_env_local", return_value={}), \
                mock.patch.object(runner, "_to_win_path", side_effect=lambda path: path), \
                mock.patch.object(runner.subprocess, "run", return_value=types.SimpleNamespace(returncode=4)) as run:
            self.assertEqual(runner.main(["--steps", "sj-lock"]), 4)
            cmd = run.call_args.args[0]
            self.assertIn("-SJLock", cmd)
            self.assertIn("-SJCitySurfaces", cmd)
            self.assertIn("/Game/Maps/L_Shuangjin", cmd)
            self.assertIn(f"-ExecutePythonScript={ROOT / 'tools/ue_import/assemble_shuangjin.py'}", cmd)

    def test_explicit_path_and_isolation(self):
        steps = "tools/ue_import/import_shuangjin_assets.py"
        files = runner.resolve_step_scripts(ROOT, steps)
        self.assertIn("-SJDeltaImport", runner._city_launch(ROOT, steps, files))
        with self.assertRaisesRegex(ValueError, "separate editor"):
            runner.main(["--steps", "sj-import,assemble", "--dry-run"])
        with self.assertRaisesRegex(ValueError, "active RHI"):
            runner.main(["--steps", "sj-preview", "--dry-run", "--nullrhi"])

    def test_guarded_step_runs_once_and_cannot_fall_through_to_assembly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            script = root / "tools/ue_import/assemble_shuangjin.py"
            script.parent.mkdir(parents=True)
            script.write_text("import unreal\nif __name__ == '__main__':\n    unreal.hit()\n", encoding="utf8")
            fake = mock.Mock()
            initial = sys.argv
            with mock.patch.dict(sys.modules, {"unreal": fake}), mock.patch.object(sys, "path", sys.path.copy()):
                fake.SystemLibrary.get_command_line.return_value = "-SJCitySurfaces"
                self.assertEqual(runner._run_inside_unreal(root, "sj-lock"), 1)
                fake.hit.assert_not_called()
                fake.SystemLibrary.get_command_line.return_value += " -SJLock"
                self.assertEqual(runner._run_inside_unreal(root, "sj-lock"), 0)
                fake.hit.assert_called_once_with()
                self.assertIs(sys.argv, initial)


if __name__ == "__main__":
    unittest.main()
