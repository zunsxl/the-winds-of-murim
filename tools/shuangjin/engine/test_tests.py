"""The automation run counts as a pass only when the editor finished the whole queue. No Unreal launch."""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools.shuangjin.engine import tests as runner

NAMES = ("MurimCore.City.T_A", "MurimGame.Runtime.T_B", "MurimGame.UI.T_C")


def log(done=NAMES, found=len(NAMES), result="Success", end="**** TEST COMPLETE. EXIT CODE: 0 ****"):
    lines = [f"LogAutomationCommandLine: Display: Found {found} automation tests based on 'Murim'"]
    lines += [f"LogAutomationController: Display: Test Completed. Result={{{result}}} Name={{x}} Path={{{p}}}" for p in done]
    return "\n".join([*lines, f"LogAutomationCommandLine: Display: {end}"]) + "\n"


class AutomationRun(unittest.TestCase):
    def run_with(self, text, code=0, args=(), stale=("", "")):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "Source/MurimGame/Tests.cpp"
            source.parent.mkdir(parents=True)
            source.write_text("\n".join(f'IMPLEMENT_SIMPLE_AUTOMATION_TEST(F{i}, "{n}",\n  Flags)' for i, n in enumerate(NAMES))
                              + '\nIMPLEMENT_SIMPLE_AUTOMATION_TEST(FS, "MurimTools.Sheet",\n  Flags | EAutomationTestFlags::NonNullRHI)')

            def editor(cmd, cwd, stdin, stdout, stderr, check, **_kwargs):
                stdout.write(text)
                return SimpleNamespace(returncode=code)

            with patch.object(runner, "ROOT", root), patch.object(runner, "strip_editor_litter"), \
                    patch.object(runner, "stale", side_effect=stale), \
                    patch.object(runner.subprocess, "run", side_effect=editor) as self.editor, \
                    patch.object(sys, "argv", ["tests.py", *args]), contextlib.redirect_stdout(io.StringIO()) as out:
                return runner.main(), out.getvalue()

    def test_a_complete_run_passes(self):
        import os
        import subprocess

        code, text = self.run_with(log())
        self.assertEqual(code, 0, text)
        self.assertIn("3 passed, 0 failed, exit 0", text)
        if os.name == "nt":
            self.assertEqual(
                self.editor.call_args.kwargs["creationflags"],
                subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW,
            )

    def test_source_that_was_never_compiled_cannot_pass(self):
        code, text = self.run_with(log(), stale=["Source changed since the editor modules were compiled"])
        self.assertNotEqual(code, 0)
        self.editor.assert_not_called()
        self.assertIn("RUN NOT STARTED: Source changed", text)
        code, text = self.run_with(log(), stale=["", "Source changed since the editor modules were compiled"])
        self.assertNotEqual(code, 0)  # edited while the tests ran
        self.assertIn("RUN NOT VALID: Source changed", text)

    def test_a_crash_after_the_first_test_fails(self):
        crash = log(done=NAMES[:1], end="").replace("LogAutomationCommandLine: Display: \n", "Fatal error: access violation\n")
        for code in (3, 0):
            with self.subTest(exit=code):
                self.assertNotEqual(self.run_with(crash, code)[0], 0)

    def test_exit_code_count_and_queue_end_are_each_required(self):
        for name, text, code in (
                ("editor exit", log(), 3), ("unfinished queue", log(end="Shutting down"), 0),
                ("critical exit", log(end="**** TEST COMPLETE. EXIT CODE: -1 ****"), 0),
                ("fewer than found", log(done=NAMES[:2]), 0), ("same test twice", log(done=(*NAMES[:2], NAMES[0])), 0),
                ("count unknown", log().replace("Found 3 automation tests", "Found some tests"), 0),
                ("engine error", log() + "LogPython: Error: x\n", 0), ("a failure", log(result="Fail"), 0),
                ("nothing ran", log(done=(), found=0), 0)):
            with self.subTest(name):
                self.assertNotEqual(self.run_with(text, code)[0], 0)

    def test_a_test_in_the_source_that_the_editor_never_found_fails(self):
        code, text = self.run_with(log(done=NAMES[:2], found=2))
        self.assertNotEqual(code, 0)
        self.assertIn(NAMES[2], text)
        self.assertEqual(self.run_with(log(done=NAMES[1:], found=2), args=["MurimGame"])[0], 0)

    def test_a_test_that_needs_a_renderer_is_named_but_not_expected(self):
        code, text = self.run_with(log())
        self.assertEqual(code, 0)
        self.assertIn("not covered, needs a renderer: MurimTools.Sheet", text)


if __name__ == "__main__":
    unittest.main()
