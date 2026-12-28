#!/usr/bin/env python3
"""Focused coverage tests for tools/ue_import/run_ue_steps.py."""

from __future__ import annotations

import builtins
import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

UE_DIR = Path(__file__).resolve().parent
if str(UE_DIR) not in sys.path:
    sys.path.insert(0, str(UE_DIR))

import run_ue_steps as runner  # noqa: E402


def _make_unreal_mock() -> tuple[types.ModuleType, list[str]]:
    logs: list[str] = []
    mod = types.ModuleType("unreal")
    mod.log = logs.append  # type: ignore[attr-defined]
    mod.log_error = logs.append  # type: ignore[attr-defined]
    mod.LevelEditorSubsystem = object  # type: ignore[attr-defined]
    mod.SystemLibrary = types.SimpleNamespace(get_command_line=lambda: "")  # type: ignore[attr-defined]
    return mod, logs


def _setup_temp_ue_repo(root: Path) -> Path:
    ue = root / "tools" / "ue_import"
    ue.mkdir(parents=True)
    for fname in (
        "import_all_assets.py",
        "build_materials_vfx.py",
        "assemble_home_valley.py",
        "import_shuangjin_assets.py",
        "build_shuangjin_materials_vfx.py",
        "assemble_shuangjin.py",
        "repair_shuangjin_connectives.py",
    ):
        (ue / fname).write_text("def main():\n    return 0\n", encoding="utf-8")
    (root / "tools" / "sync_win_mirror.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    ue_exe = root / "UnrealEditor-Cmd.exe"
    ue_exe.write_text("stub", encoding="utf-8")
    return ue_exe


class TestRunUeStepsHelpers(unittest.TestCase):
    def test_inside_unreal_env_and_path_helpers(self) -> None:
        orig_import = builtins.__import__

        def _block_unreal(name, *args, **kwargs):
            if name == "unreal":
                raise ImportError("no unreal")
            return orig_import(name, *args, **kwargs)

        with mock.patch.dict(sys.modules), mock.patch.object(builtins, "__import__", side_effect=_block_unreal):
            sys.modules.pop("unreal", None)
            self.assertFalse(runner._is_inside_unreal())

        fake_unreal, _ = _make_unreal_mock()
        with mock.patch.dict(sys.modules, {"unreal": fake_unreal}):
            self.assertTrue(runner._is_inside_unreal())

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            repo = base / "wt"
            repo.mkdir()
            self.assertEqual(runner._load_env_local(repo), {})
            sib = base / "the-winds-of-murim"
            sib.mkdir()
            (sib / ".env.local").write_text(
                "# note\n\nBADLINE\nUE_EDITOR_CMD='C:/UE/UnrealEditor-Cmd.exe'\n", encoding="utf-8"
            )
            self.assertEqual(runner._load_env_local(repo), {"UE_EDITOR_CMD": "C:/UE/UnrealEditor-Cmd.exe"})

        self.assertEqual(runner._to_win_path("D:/a/b"), "D:\\a\\b")
        with mock.patch.object(runner.shutil, "which", return_value=None):
            self.assertEqual(runner._to_win_path("/mnt/c/proj"), "/mnt/c/proj")
        with (
            mock.patch.object(runner.shutil, "which", return_value="/usr/bin/wslpath"),
            mock.patch.object(runner.subprocess, "check_output", return_value="C:\\proj\n"),
        ):
            self.assertEqual(runner._to_win_path("/mnt/c/proj"), "C:\\proj")

    def test_resolve_scripts_diff_env_and_kv_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            with self.assertRaises(ValueError):
                runner.resolve_step_scripts(repo, " , , ")
            with self.assertRaises(FileNotFoundError):
                runner.resolve_step_scripts(repo, "tools/ue_import/missing.py")

            bad = mock.Mock(returncode=128, stdout="", stderr="fatal: bad rev")
            with mock.patch.object(runner.subprocess, "run", return_value=bad):
                with self.assertRaisesRegex(RuntimeError, "git diff failed"):
                    runner.compute_diff_scoped_import_env(repo, "BADSHA")

            ok = mock.Mock(
                returncode=0,
                stdout="Staging/Meshes/A.fbx\nStaging/Terrain/T_H.png\nStaging/Textures/T_A.png\nREADME.md\n",
                stderr="",
            )
            with mock.patch.object(runner.subprocess, "run", return_value=ok):
                scoped = runner.compute_diff_scoped_import_env(repo, "HEAD~1")
            self.assertEqual(scoped, {"MURIM_ONLY_MESHES": "A", "MURIM_ONLY_TEXTURES": "T_A,T_H"})

            empty = mock.Mock(returncode=0, stdout="README.md\n", stderr="")
            with mock.patch.object(runner.subprocess, "run", return_value=empty):
                self.assertEqual(runner.compute_diff_scoped_import_env(repo, "HEAD~1"), {})

        self.assertEqual(runner._parse_kv_overrides(["K=1", " X = a=b "]), {"K": "1", "X": "a=b"})
        with self.assertRaisesRegex(ValueError, "Invalid --env"):
            runner._parse_kv_overrides(["NO_EQUALS"])

    def test_build_command_prepare_env_and_windows_kwargs(self) -> None:
        cmd = runner._build_ue_launch_command("ue.exe", "P.uproject", "run.py", True, ("/Game/M", "-SJLock"))
        self.assertIn("-nullrhi", cmd)
        self.assertIn("-SJLock", cmd)

        with mock.patch.dict("os.environ", {"WSLENV": "PRIOR"}, clear=True):
            env = runner._prepare_ue_run_env({"A": "1"}, "C:/ddc", True)
        self.assertEqual(env["UE-LocalDataCachePath"], "C:\\ddc")
        self.assertEqual(env["WSLENV"], "PRIOR:A:UE-LocalDataCachePath")

        with mock.patch.dict("os.environ", {}, clear=True):
            env_posix = runner._prepare_ue_run_env({"A": "1"}, "", False)
        self.assertNotIn("WSLENV", env_posix)

        with mock.patch.object(runner.os, "name", "posix"):
            self.assertEqual(runner._windows_background_kwargs(piped=True), {})

        bad_stream = mock.Mock()
        bad_stream.isatty.side_effect = OSError("closed")
        with (
            mock.patch.object(runner.os, "name", "nt"),
            mock.patch.object(runner.subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0x4000, create=True),
            mock.patch.object(runner.subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True),
            mock.patch.object(sys, "stdout", bad_stream),
            mock.patch.object(sys, "stderr", bad_stream),
        ):
            kw = runner._windows_background_kwargs(piped=False)
            self.assertEqual(kw["creationflags"], 0x4000 | 0x08000000)

        with (
            mock.patch.object(runner.os, "name", "posix"),
            mock.patch.object(runner.shutil, "which", return_value=None),
        ):
            self.assertEqual(runner._resolve_bash_bin(), "bash")


class TestRunInsideUnrealAndEditor(unittest.TestCase):
    def test_in_unreal_system_exit_spec_none_and_map_failure(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td).resolve()
            _setup_temp_ue_repo(repo)
            (repo / "ok_exit.py").write_text("raise SystemExit(0)\n", encoding="utf-8")
            (repo / "none_exit.py").write_text("raise SystemExit(None)\n", encoding="utf-8")
            (repo / "str_exit.py").write_text("raise SystemExit('bad')\n", encoding="utf-8")
            (repo / "no_main.py").write_text("X = 1\n", encoding="utf-8")

            fake_unreal, logs = _make_unreal_mock()
            with mock.patch.dict(sys.modules, {"unreal": fake_unreal}):
                self.assertEqual(runner._run_inside_unreal(repo, "ok_exit.py,none_exit.py,no_main.py"), 0)
                self.assertEqual(runner._run_inside_unreal(repo, "str_exit.py"), 1)

            with (
                mock.patch.dict(sys.modules, {"unreal": fake_unreal}),
                mock.patch.object(runner.importlib.util, "spec_from_file_location", return_value=None),
            ):
                self.assertEqual(runner._run_inside_unreal(repo, "no_main.py"), 1)
            self.assertTrue(any("Could not load module spec" in msg for msg in logs))

            fake_unreal.SystemLibrary.get_command_line = lambda: "-SJCitySurfaces -SJDeltaImport -SJPreview"
            level_sub = mock.Mock()
            level_sub.load_level.return_value = False
            fake_unreal.get_editor_subsystem = mock.Mock(return_value=level_sub)
            with mock.patch.dict(sys.modules, {"unreal": fake_unreal}):
                self.assertEqual(runner._run_inside_unreal(repo, "sj-import,sj-preview"), 1)

    def test_run_editor_valley_chained_and_buffer_streaming(self) -> None:
        with mock.patch.object(runner.subprocess, "run", return_value=mock.Mock(returncode=0)) as run_mock:
            self.assertEqual(runner._run_editor(["ue"], {}, ()), 0)
            run_mock.assert_called_once()

        buf_target = io.BytesIO()
        fake_stdout = types.SimpleNamespace(buffer=buf_target)
        with (
            mock.patch.object(runner.subprocess, "Popen") as popen,
            mock.patch.object(sys, "stdout", fake_stdout),
        ):
            child = popen.return_value.__enter__.return_value
            child.stdout = io.BytesIO(b"LogPython: [UE-STEPS] SUCCESS: All 2 step(s) finished\n")
            child.wait.return_value = 0
            rc = runner._run_editor(["ue"], {}, ("/Game/Maps/L_Shuangjin", "-SJLock"), chained_city=True)
        self.assertEqual(rc, 0)
        self.assertIn(b"[UE-STEPS] SUCCESS:", buf_target.getvalue())

        with (
            mock.patch.object(runner.subprocess, "Popen") as popen,
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            child = popen.return_value.__enter__.return_value
            child.stdout = io.BytesIO(b"Fatal error: crash\nLogPython: [SJ10] Saved 1\n")
            child.wait.return_value = 0
            rc_fatal = runner._run_editor(["ue"], {}, ("/Engine/Maps/Templates/Template_Default",))
        self.assertEqual(rc_fatal, 1)

    def test_invoke_ue_process_unc_powershell_and_direct(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            run_env: dict[str, str] = {"WSLENV": "BASE"}
            with (
                mock.patch.object(runner.shutil, "which", return_value="powershell.exe"),
                mock.patch.object(runner, "_to_win_path", side_effect=lambda s: s),
                mock.patch.object(runner, "_run_editor", return_value=0) as ed_mock,
            ):
                rc = runner._invoke_ue_process(
                    "C:/UE/UnrealEditor-Cmd.exe",
                    r"\\wsl$\Ubuntu\repo",
                    "tools/ue_import/run_ue_steps.py --in-unreal --steps import",
                    run_env,
                    (repo, True),
                    (),
                )
            self.assertEqual(rc, 0)
            self.assertEqual(ed_mock.call_args.args[0][0], "powershell.exe")
            self.assertIn("MURIM_WIN_REPO", run_env["WSLENV"])

            with (
                mock.patch.object(runner, "_run_editor", return_value=0) as ed_posix,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                rc2 = runner._invoke_ue_process(
                    "/opt/ue/UnrealEditor-Cmd",
                    str(repo),
                    "tools/ue_import/run_ue_steps.py --in-unreal --steps import",
                    {},
                    (repo, False),
                    (),
                )
            self.assertEqual(rc2, 0)
            self.assertTrue(ed_posix.call_args.args[0][1].endswith("TheWindsOfMurim.uproject"))


class TestRunUeStepsLauncher(unittest.TestCase):
    def test_launcher_dry_run_missing_ue_mirror_and_pull(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td).resolve()
            ue_exe = _setup_temp_ue_repo(repo)
            mirror = repo / "mirror"
            mirror.mkdir()

            with (
                mock.patch.object(runner, "compute_diff_scoped_import_env", return_value={"MURIM_ONLY_MESHES": "M1"}),
                mock.patch.dict("os.environ", {"TWOM_WIN_MIRROR_DIR": str(mirror), "TWOM_UE_DDC_DIR": str(repo / "ddc")}),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                rc = runner.main(
                    [
                        "--repo-root", str(repo),
                        "--steps", "import",
                        "--diff-base", "HEAD~1",
                        "--env", "EXTRA=1",
                        "--use-mirror",
                        "--nullrhi",
                        "--dry-run",
                    ]
                )
            self.assertEqual(rc, 0)
            plan = json.loads(out.getvalue())
            self.assertTrue(plan["use_mirror"])
            self.assertEqual(plan["env_overrides"], {"MURIM_ONLY_MESHES": "M1", "EXTRA": "1"})

            with (
                mock.patch.dict("os.environ", {"UE_EDITOR_CMD": ""}, clear=False),
                mock.patch.object(runner, "_load_env_local", return_value={}),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(runner.main(["--repo-root", str(repo), "--steps", "import"]), 2)

            env_mirror = {"UE_EDITOR_CMD": str(ue_exe), "TWOM_WIN_MIRROR_DIR": str(mirror)}
            with (
                mock.patch.dict("os.environ", env_mirror, clear=False),
                mock.patch.object(runner, "_load_env_local", return_value={}),
                mock.patch.object(runner.subprocess, "run", return_value=mock.Mock(returncode=9)),
            ):
                self.assertEqual(runner.main(["--repo-root", str(repo), "--steps", "import", "--use-mirror"]), 9)

            with (
                mock.patch.dict("os.environ", env_mirror, clear=False),
                mock.patch.object(runner, "_load_env_local", return_value={}),
                mock.patch.object(runner.subprocess, "run", return_value=mock.Mock(returncode=0)) as sub_mock,
                mock.patch.object(runner, "_invoke_ue_process", return_value=0) as inv_mock,
            ):
                rc_pull = runner.main(
                    [
                        "--repo-root", str(repo),
                        "--steps", "sj-import,sj-rebind",
                        "--use-mirror",
                        "--pull-paths", "Content/Shuangjin",
                    ]
                )
            self.assertEqual(rc_pull, 0)
            self.assertEqual(sub_mock.call_count, 2)
            self.assertTrue(inv_mock.call_args.kwargs["chained_city"])

            with (
                mock.patch.dict("os.environ", env_mirror, clear=False),
                mock.patch.object(runner, "_load_env_local", return_value={}),
                mock.patch.object(runner.subprocess, "run", return_value=mock.Mock(returncode=0)),
                mock.patch.object(runner, "_invoke_ue_process", return_value=5),
            ):
                self.assertEqual(
                    runner.main(["--repo-root", str(repo), "--steps", "import", "--use-mirror", "--pull-paths", "Content/A"]),
                    5,
                )

    def test_launcher_non_mirror_valley_and_in_unreal_dispatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td).resolve()
            ue_exe = _setup_temp_ue_repo(repo)
            with (
                mock.patch.dict("os.environ", {"UE_EDITOR_CMD": str(ue_exe), "TWOM_USE_WIN_MIRROR": "0"}, clear=False),
                mock.patch.object(runner, "_load_env_local", return_value={}),
                mock.patch.object(runner, "_invoke_ue_process", return_value=0) as inv_mock,
            ):
                self.assertEqual(runner.main(["--repo-root", str(repo), "--steps", "import"]), 0)
            self.assertIn("--in-unreal --steps tools/ue_import/import_all_assets.py", inv_mock.call_args.args[2])

            fake_unreal, _ = _make_unreal_mock()
            with mock.patch.dict(sys.modules, {"unreal": fake_unreal}):
                self.assertEqual(runner.main(["--repo-root", str(repo), "--steps", "import", "--in-unreal"]), 0)

    def test_city_flags_completion_and_single_city_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td).resolve()
            ue_exe = _setup_temp_ue_repo(repo)
            (repo / "fail_main.py").write_text("def main():\n    return 4\n", encoding="utf-8")

            scripts_mix = runner.resolve_step_scripts(repo, "sj-import,import")
            with self.assertRaisesRegex(ValueError, "cannot be mixed"):
                runner._resolve_city_entries(repo, "sj-import,import", scripts_mix)

            cold_scripts = runner.resolve_step_scripts(repo, "sj-assemble")
            self.assertIn("-NoAssetRegistryCacheRead", runner._city_launch(repo, "sj-assemble", cold_scripts, cold_asset_registry=True))
            self.assertNotIn("-NoAssetRegistryCacheRead", runner._city_launch(repo, "sj-assemble", cold_scripts, cold_asset_registry=False))

            expected_markers = (
                (("-SJDeltaImport",), b"[SJ] Batch import complete:"),
                (("-SJBuildOnly", "-SJRebind"), b"mesh bindings verified"),
                (("-SJBuildOnly", "-SJPreviewOnly"), b"[SJ] Serialized readback complete"),
                (("-SJBuildOnly",), b"[SJ] Build complete"),
                (("-SJPreview",), b"[SJ] Preview complete"),
                (("-SJHandoff",), b"[SJ10] Handoff complete"),
                (("-SJLock",), b"[SJ10] Reopened "),
                ((), b"[SJ10] Saved "),
            )
            for flags, marker in expected_markers:
                self.assertEqual(runner._city_completion(flags), marker)

            with self.assertRaisesRegex(ValueError, "active RHI"):
                runner.main(["--repo-root", str(repo), "--steps", "sj-lock", "--nullrhi", "--dry-run"])

            with (
                mock.patch.dict("os.environ", {"UE_EDITOR_CMD": str(ue_exe), "TWOM_USE_WIN_MIRROR": "0"}, clear=False),
                mock.patch.object(runner, "_load_env_local", return_value={}),
                mock.patch.object(runner, "_invoke_ue_process", return_value=0) as inv_mock,
            ):
                self.assertEqual(runner.main(["--repo-root", str(repo), "--steps", "sj-lock"]), 0)
            self.assertTrue(inv_mock.call_args.args[2].endswith("tools/ue_import/assemble_shuangjin.py"))

            fake_unreal, _ = _make_unreal_mock()
            fake_unreal.SystemLibrary.get_command_line = lambda: "-SJCitySurfaces"
            with mock.patch.dict(sys.modules, {"unreal": fake_unreal}):
                self.assertEqual(runner._run_inside_unreal(repo, "sj-lock"), 1)
                self.assertEqual(runner._run_inside_unreal(repo, "fail_main.py"), 4)

            fake_unreal.SystemLibrary.get_command_line = lambda: "-SJCitySurfaces -SJDeltaImport -SJPreview"
            level_sub = mock.Mock()
            level_sub.load_level.return_value = True
            fake_unreal.get_editor_subsystem = mock.Mock(return_value=level_sub)
            with mock.patch.dict(sys.modules, {"unreal": fake_unreal}):
                self.assertEqual(runner._run_inside_unreal(repo, "sj-import,sj-preview"), 0)
            level_sub.load_level.assert_called_once_with("/Game/Maps/L_Shuangjin")

            with (
                mock.patch.object(runner.subprocess, "Popen") as popen,
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                child = popen.return_value.__enter__.return_value
                child.stdout = io.BytesIO(b"LogPython: started\n")
                child.wait.return_value = 3
                self.assertEqual(runner._run_editor(["ue"], {}, ("/Game/Maps/L_Shuangjin", "-SJLock")), 3)
                child.stdout = io.BytesIO(b"LogPython: started\n")
                child.wait.return_value = 0
                self.assertEqual(runner._run_editor(["ue"], {}, ("/Game/Maps/L_Shuangjin", "-SJLock")), 1)


if __name__ == "__main__":
    unittest.main()
