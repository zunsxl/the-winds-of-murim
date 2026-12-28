"""Tests for the Git lookup shared by the release pipeline integration suites."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline_git_fixture as fixture


@unittest.skipUnless(os.name == "nt", "Git for Windows layout")
class UseNativeGitOnWindowsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.git_root = Path(tmp.name) / "Git"
        self.launcher = self.git_root / "cmd" / "git.exe"
        self.native_bin = self.git_root / "mingw64" / "bin"
        self.exec_path = self.git_root / "mingw64" / "libexec" / "git-core"
        for exe in (self.launcher, self.native_bin / "git.exe"):
            exe.parent.mkdir(parents=True)
            exe.touch()

    def path_during_and_after(self, probe: object, env: dict[str, str] | None = None) -> tuple[str, str]:
        """Return PATH while a test class runs and after its cleanup."""

        class Case(unittest.TestCase):
            pass

        with mock.patch.dict(os.environ, {"PATH": "original", **(env or {})}):
            if env is None:
                os.environ.pop("GIT_EXEC_PATH", None)
            with (
                mock.patch.object(fixture.shutil, "which", return_value=str(self.launcher)),
                mock.patch.object(fixture.subprocess, "check_output", side_effect=[probe]),
            ):
                fixture.use_native_git_on_windows(Case)
            during = os.environ["PATH"]
            Case.doClassCleanups()
            return during, os.environ["PATH"]

    def test_standard_layout_is_used_and_path_is_restored(self) -> None:
        during, after = self.path_during_and_after(f"{self.exec_path}\n")
        self.assertEqual(during, f"{self.native_bin}{os.pathsep}original")
        self.assertEqual(after, "original")

    def test_probe_errors_keep_the_launcher(self) -> None:
        for error in (
            OSError("blocked"),
            subprocess.TimeoutExpired("git", 30),
            subprocess.CalledProcessError(1, "git"),
            UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad byte"),
        ):
            with self.subTest(error=type(error).__name__):
                self.assertEqual(self.path_during_and_after(error), ("original", "original"))

    def test_custom_layouts_and_git_exec_path_are_left_alone(self) -> None:
        elsewhere = self.git_root.parent / "Other" / "mingw64" / "libexec" / "git-core"
        other_native = elsewhere.parent.parent / "bin" / "git.exe"
        other_native.parent.mkdir(parents=True)
        other_native.touch()
        self.assertEqual(self.path_during_and_after(str(elsewhere)), ("original", "original"))
        self.assertEqual(
            self.path_during_and_after(str(self.git_root / "mingw64" / "custom" / "git-core")),
            ("original", "original"),
        )
        (self.native_bin / "git.exe").unlink()
        self.assertEqual(self.path_during_and_after(str(self.exec_path)), ("original", "original"))
        (self.native_bin / "git.exe").touch()

        class Case(unittest.TestCase):
            pass

        with mock.patch.dict(os.environ, {"PATH": "original", "GIT_EXEC_PATH": str(self.exec_path)}):
            with (
                mock.patch.object(fixture.shutil, "which", return_value=str(self.launcher)),
                mock.patch.object(fixture.subprocess, "check_output") as probe_mock,
            ):
                fixture.use_native_git_on_windows(Case)
                probe_mock.assert_not_called()
            self.assertEqual(os.environ["PATH"], "original")

    def test_non_windows_missing_launcher_and_non_cmd_launcher_return_early(self) -> None:
        class Case(unittest.TestCase):
            pass

        with mock.patch.dict(os.environ, {"PATH": "original"}):
            os.environ.pop("GIT_EXEC_PATH", None)
            with mock.patch.object(fixture.os, "name", "posix"), mock.patch.object(fixture.shutil, "which") as which_mock:
                fixture.use_native_git_on_windows(Case)
                which_mock.assert_not_called()
            self.assertEqual(os.environ["PATH"], "original")

            for candidate in (None, "relative/cmd/git.exe", str(self.git_root / "bin" / "git.exe")):
                with self.subTest(launcher=candidate):
                    with (
                        mock.patch.object(fixture.shutil, "which", return_value=candidate),
                        mock.patch.object(fixture.subprocess, "check_output") as probe_mock,
                    ):
                        fixture.use_native_git_on_windows(Case)
                        probe_mock.assert_not_called()
                    self.assertEqual(os.environ["PATH"], "original")

    def test_probe_uses_30_second_timeout(self) -> None:
        class Case(unittest.TestCase):
            pass

        with mock.patch.dict(os.environ, {"PATH": "original"}):
            os.environ.pop("GIT_EXEC_PATH", None)
            with (
                mock.patch.object(fixture.shutil, "which", return_value=str(self.launcher)),
                mock.patch.object(fixture.subprocess, "check_output", return_value=f"{self.exec_path}\n") as probe_mock,
            ):
                fixture.use_native_git_on_windows(Case)
                probe_mock.assert_called_once_with([str(self.launcher), "--exec-path"], text=True, timeout=30)
            Case.doClassCleanups()


if __name__ == "__main__":
    unittest.main()
