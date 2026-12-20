"""Exercise the city command line without launching an editor or modifying any package."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import run_ue_steps as runner


ROOT = Path(__file__).resolve().parents[2]


class CitySteps(unittest.TestCase):
    def test_city_maps_and_flags(self):
        for action, module, flag in (
            ("sj-connectives", "repair_shuangjin_connectives", None),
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
                # Default incremental runs keep warm Asset Registry cache (no -NoAssetRegistryCacheRead)
                self.assertNotIn("-NoAssetRegistryCacheRead", plan["editor_flags"])
                self.assertEqual(plan["sync_script"], "tools/sync_win_mirror.sh")
                if flag:
                    self.assertIn(flag, plan["editor_flags"])
                self.assertEqual("-SJBuildOnly" in plan["editor_flags"],
                                 action in {"sj-rebind", "sj-build", "sj-readback"})

        # Explicit --cold-asset-registry re-enables -NoAssetRegistryCacheRead on assemble/lock/handoff
        for action in ("sj-assemble", "sj-lock", "sj-handoff", "sj-preview"):
            with self.subTest(cold=action), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(runner.main(["--steps", action, "--cold-asset-registry", "--dry-run"]), 0)
                plan = json.loads(out.getvalue())
                self.assertEqual(
                    "-NoAssetRegistryCacheRead" in plan["editor_flags"],
                    action in {"sj-assemble", "sj-lock", "sj-handoff"},
                )

    def test_warm_single_session_city_chaining(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(
                runner.main(["--steps", "sj-import,sj-rebind,sj-assemble,sj-preview", "--dry-run"]),
                0,
            )
            plan = json.loads(out.getvalue())
            self.assertTrue(plan["chained_city"])
            self.assertEqual(plan["map"], "/Engine/Maps/Templates/Template_Default")
            self.assertEqual(
                plan["steps"],
                [
                    "tools/ue_import/import_shuangjin_assets.py",
                    "tools/ue_import/build_shuangjin_materials_vfx.py",
                    "tools/ue_import/assemble_shuangjin.py",
                    "tools/ue_import/assemble_shuangjin.py",
                ],
            )
            for f in ("-SJCitySurfaces", "-SJDeltaImport", "-SJRebind", "-SJBuildOnly", "-SJPreview"):
                self.assertIn(f, plan["editor_flags"])
            self.assertNotIn("-NoAssetRegistryCacheRead", plan["editor_flags"])

        # Verify _run_inside_unreal isolates per-step -SJ* flags and loads L_Shuangjin on map transition
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            ue_dir = root / "tools/ue_import"
            ue_dir.mkdir(parents=True)
            seen = []
            for fname in ("import_shuangjin_assets.py", "build_shuangjin_materials_vfx.py", "assemble_shuangjin.py"):
                (ue_dir / fname).write_text(
                    "import unreal\nif __name__ == '__main__':\n"
                    f"    unreal.record({fname!r}, unreal.SystemLibrary.get_command_line())\n",
                    encoding="utf8",
                )
            fake = mock.Mock()
            fake.SystemLibrary.get_command_line.return_value = (
                "-SJCitySurfaces -RenderOffscreen -SJDeltaImport -SJRebind -SJBuildOnly -SJPreview"
            )
            level_sub = mock.Mock()
            level_sub.load_level.return_value = True
            fake.get_editor_subsystem.return_value = level_sub
            fake.record.side_effect = lambda name, cmd: seen.append((name, cmd))
            with mock.patch.dict(sys.modules, {"unreal": fake}):
                rc = runner._run_inside_unreal(root, "sj-import,sj-rebind,sj-assemble,sj-preview")
            self.assertEqual(rc, 0)
            self.assertEqual(len(seen), 4)
            # Step 3 (sj-assemble) must NOT see -SJPreview from step 4!
            self.assertNotIn("-SJPreview", seen[2][1])
            self.assertIn("-SJPreview", seen[3][1])
            level_sub.load_level.assert_called_once_with("/Game/Maps/L_Shuangjin")

    def test_city_launch_uses_absolute_entry_point_and_propagates_failure(self):
        with mock.patch.dict("os.environ", {"UE_EDITOR_CMD": sys.executable, "TWOM_USE_WIN_MIRROR": "0"}), \
                mock.patch.object(runner, "_load_env_local", return_value={}), \
                mock.patch.object(runner, "_to_win_path", side_effect=lambda path: path), \
                mock.patch.object(runner.subprocess, "Popen") as run:
            child = run.return_value.__enter__.return_value
            child.stdout = io.BytesIO()
            child.wait.return_value = 4
            self.assertEqual(runner.main(["--steps", "sj-lock"]), 4)
            cmd = run.call_args.args[0]
            self.assertIn("-SJLock", cmd)
            self.assertIn("-SJCitySurfaces", cmd)
            self.assertIn("/Game/Maps/L_Shuangjin", cmd)
            self.assertIn(f"-ExecutePythonScript={(ROOT / 'tools/ue_import/assemble_shuangjin.py').as_posix()}", cmd)

    def test_zero_exit_requires_completion_without_python_errors(self):
        for step, marker in (
            ("sj-import", "[SJ] Batch import complete: 18 meshes imported"),
            ("sj-rebind", "[SJ] 799 mesh bindings verified"),
            ("sj-build", "[SJ] Build complete"),
            ("sj-readback", "[SJ] Serialized readback complete"),
            ("sj-swatches", "[SJ] Preview complete"),
            ("sj-assemble", "[SJ10] Saved 1432 actors"),
            ("sj-lock", "[SJ10] Reopened 12059 placements"),
            ("sj-preview", "[SJ] Preview complete"),
            ("sj-survey", "[SJ] Preview complete"),
            ("sj-handoff", "[SJ10] Handoff complete: signature"),
        ):
            flags = runner._city_launch(ROOT, step, runner.resolve_step_scripts(ROOT, step))
            success = f"LogPython: {marker}\n"
            for message, expected in (
                (success, 0),
                ("LogPython: started\nLogExit: Exiting.\n", 1),
                (success + "LogPython: Error: KeyError\n", 1),
                ("LogPython: Error: Traceback\n" + success, 1),
            ):
                with self.subTest(step=step, message=message), \
                        mock.patch.object(runner.subprocess, "Popen") as popen, \
                        contextlib.redirect_stdout(io.StringIO()) as out, \
                        contextlib.redirect_stderr(io.StringIO()):
                    child = popen.return_value.__enter__.return_value
                    child.stdout = io.BytesIO(message.encode())
                    child.wait.return_value = 0
                    self.assertEqual(runner._run_editor(["editor"], {}, flags), expected)
                    self.assertEqual(out.getvalue(), message)

    def test_handoff_waits_for_instanced_collision(self):
        with mock.patch.object(sys, "path", [str(ROOT / "tools/dcc"), *sys.path]):
            import shuangjin_framing as framing

        good = [dict(mesh=mesh, distanceCm=100.) for _, mesh in framing.GROUND_PROBES]
        self.assertEqual(len(good), 6)
        # The first frame misses the pier over water and hits landscape
        # through a street. A transient valid frame must also be rejected.
        cold = [None, dict(mesh="", distanceCm=116.), *good[2:]]
        stale = [dict(mesh=good[0]["mesh"], distanceCm=87.), *good[1:]]
        with mock.patch.object(framing, "trace", side_effect=cold+good+stale+good+good):
            self.assertEqual(len(list(framing.wait_for_collision(None, 5))), 4)
        with mock.patch.object(framing, "trace", return_value=None), \
                self.assertRaisesRegex(RuntimeError, "SM_Port_FreightPier_03"):
            list(framing.wait_for_collision(None, 3))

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
