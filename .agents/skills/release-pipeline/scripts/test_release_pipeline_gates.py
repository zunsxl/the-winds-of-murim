"""End-to-end tests for the gates: every finding in one report, and art that only the T3 host has."""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import release_pipeline_flow as flow
import release_pipeline_state as state_mod
from flow_fixture import BRANCH, GOOD_CODE, GOOD_TEST, TRAILER, TUPLE_ASSERT, FlowCase, finding, git


REAL_GATE_PYTHON = flow.gate_python


class GateTest(FlowCase):
    def test_a_good_change_is_clean_and_its_tests_ran(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n", "tools/test_calc.py": GOOD_TEST + "\n"})
        report = self.gate(sha)
        self.assertEqual((report["result"], report["findings"], report["headSha"]), ("clean", [], sha))
        self.assertEqual(report["gates"][-1]["gate"], "Test Impact")

    def test_every_gate_reports_even_after_an_early_failure(self) -> None:
        sha = self.push_change({
            "tools/check.py": TUPLE_ASSERT,
            "tools/data.json": b"\xef\xbb\xbf{}\n",
            "tools/test_calc.py": GOOD_TEST.replace("), 3)", "), 4)"),
        })
        report = self.gate(sha, code=1)
        found = {f["check"]: f["paths"] for f in report["findings"]}
        self.assertEqual(found["PY-3"], ["tools/check.py"])
        self.assertEqual(found["RH-4"], ["tools/data.json"])
        self.assertEqual(found["TI-2"], ["tools/test_calc.py"])

    def test_the_merged_result_is_what_gets_checked(self) -> None:
        sha = self.push_change({"tools/test_calc.py": GOOD_TEST + "\n"})
        main_sha = self.move_main({"tools/calc.py": GOOD_CODE.replace("sum(items)", "len(items)")})
        report = self.gate(sha, code=1)
        self.assertEqual(report["baseSha"], main_sha)
        self.assertEqual([f["check"] for f in report["findings"]], ["TI-2"], "main's change breaks this PR's test")

    def test_a_conflict_skips_deterministic_gates_until_resolved(self) -> None:
        sha = self.push_change({"tools/calc.py": "PR = 1\n", "tools/check.py": TUPLE_ASSERT})
        self.move_main({"tools/calc.py": "MAIN = 1\n"})
        with mock.patch.object(flow, "run_gates_on_pointers", side_effect=AssertionError("gates must not run before conflicts resolve")):
            report = self.gate(sha, code=1)
        self.assertTrue(report["conflictOnly"])
        self.assertEqual(report["conflicts"], ["tools/calc.py"])
        self.assertEqual(report["gates"], [])
        self.assertEqual([f["check"] for f in report["findings"]], ["CONFLICT"])

    def test_the_pipelines_own_push_is_not_checked_twice(self) -> None:
        sha = self.push_change({"tools/check.py": TUPLE_ASSERT}, message=f"fix\n\n{TRAILER}")
        output = self.root / "output"
        with mock.patch.dict("os.environ", {"GITHUB_OUTPUT": str(output)}):
            self.assertEqual(self.gate(sha, "--event", "pull_request"), {})
            self.assertEqual(output.read_text(encoding="utf-8"), "notify=false\n")
            self.assertEqual(self.gate(sha, "--event", "workflow_dispatch", code=1)["result"], "findings")

    def test_drafts_are_checked_but_do_not_wake_t3(self) -> None:
        sha, output = self.push_change({"tools/calc.py": GOOD_CODE + "\n"}), self.root / "output"
        with mock.patch.dict("os.environ", {"GITHUB_OUTPUT": str(output)}):
            self.gate(sha, "--draft", "true")
            self.gate(sha, "--draft", "false")
        self.assertEqual(output.read_text(encoding="utf-8"), "result=clean\nnotify=false\nresult=clean\nnotify=true\n")

    def test_a_parked_warning_does_not_come_back_until_it_changes_or_is_ticked_off(self) -> None:
        long_function = "def work(value: int) -> int:\n" + "    value += 1\n" * 130 + "    return value\n"
        warnings = self.gate(self.push_change({"tools/work.py": long_function}))["findings"]
        self.assertEqual([(f["check"], f["severity"]) for f in warnings], [("PY-5", "MEDIUM")])
        hidden = finding("tools/check.py")
        state_mod.append_tech_debt(self.work, "docs/tech-debt.md", 4, "a" * 40, flow.debt_items([*warnings, hidden]))
        debt = (self.work / "docs/tech-debt.md").read_text(encoding="utf-8")
        self.move_main({"docs/tech-debt.md": debt, "tools/work.py": long_function})

        longer = long_function.replace("    return", "    value += 2\n    return")
        report = self.gate(self.push_change({"tools/work.py": longer}))
        self.assertEqual((report["result"], report["parked"]), ("clean", 1))
        report = self.gate(self.push_change({"tools/work.py": longer + "\n\n" + longer.replace("work", "more")}))
        self.assertEqual(["`more`" in f["message"] for f in report["findings"]], [True], "a new one in the same file counts")
        self.move_main({"docs/tech-debt.md": debt.replace("- [ ]", "- [x]")})
        self.assertEqual(self.gate(self.push_change({"tools/work.py": longer}))["result"], "findings")

    def test_a_parked_failure_still_counts(self) -> None:
        sha = self.push_change({"tools/check.py": TUPLE_ASSERT})
        failures = self.gate(sha, code=1)["findings"]
        state_mod.append_tech_debt(self.work, "docs/tech-debt.md", 4, "a" * 40, flow.debt_items(failures))
        self.move_main({"docs/tech-debt.md": (self.work / "docs/tech-debt.md").read_text(encoding="utf-8")})
        self.assertEqual(self.gate(sha, code=1)["result"], "findings")

    def test_a_device_without_the_test_packages_gets_its_own_environment(self) -> None:
        ready, built, probes = {sys.executable: False}, [], []

        def fake_has_packages(python: str, pins: dict[str, str]) -> bool:
            probes.append(python)
            return "fonttools" in pins and ready.get(python, False)

        def fake_run(command: list[str], **_kwargs: Any) -> Any:
            built.append(command[1:3])
            python = Path(command[-1]) / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            if "venv" in command:
                python.parent.mkdir(parents=True)
                python.touch()
            else:
                ready[command[0]] = True
            return mock.Mock(returncode=0)

        with (
            mock.patch.object(flow, "gate_python", REAL_GATE_PYTHON),
            mock.patch.object(flow, "has_packages", fake_has_packages),
            mock.patch.object(state_mod, "DEFAULT_STATE_FILE", str(self.root / "state.json")),
            mock.patch.object(flow.subprocess, "run", fake_run),
        ):
            first = flow.gate_python()
            probes_after_first = len(probes)
            second = flow.gate_python()
            self.assertEqual(len(probes), probes_after_first, "second call hits cache without probing")
            Path(first).unlink()
            ready[sys.executable] = True
            self.assertEqual(flow.gate_python(), sys.executable)
        self.assertEqual(first, second)
        self.assertIn("murim-gates-python", first)
        self.assertEqual(built, [["-m", "venv"], ["-m", "pip"]], "built once, then reused")

    def test_gate_python_caches_in_memory_and_on_disk_and_invalidates(self) -> None:
        trusted = self.root / "trusted-cache-test"
        reqs = trusted / "quality-gates" / "requirements-ci.txt"
        reqs.parent.mkdir(parents=True)
        reqs.write_text("fonttools==4.69.1\n", encoding="utf-8")
        probes: list[str] = []

        def fake_has_packages(python: str, pins: dict[str, str]) -> bool:
            probes.append(python)
            return "fonttools" in pins

        with (
            mock.patch.object(flow, "gate_python", REAL_GATE_PYTHON),
            mock.patch.object(flow, "TRUSTED_ROOT", trusted),
            mock.patch.object(flow, "has_packages", fake_has_packages),
            mock.patch.object(state_mod, "DEFAULT_STATE_FILE", str(self.root / "state.json")),
        ):
            self.assertEqual(flow.gate_python(), sys.executable)
            self.assertEqual(len(probes), 1)
            # In-process hit avoids subprocess probe
            self.assertEqual(flow.gate_python(), sys.executable)
            self.assertEqual(len(probes), 1)
            # Clearing in-process cache still hits resolved.json on disk without probing
            flow._GATE_PYTHON_CACHE.clear()
            self.assertTrue((self.root / "murim-gates-python" / "resolved.json").is_file())
            self.assertEqual(flow.gate_python(), sys.executable)
            self.assertEqual(len(probes), 1)
            # Changing requirements-ci.txt invalidates both caches and re-probes
            reqs.write_text("fonttools==4.69.1\nnumpy==2.5.5\n", encoding="utf-8")
            self.assertEqual(flow.gate_python(), sys.executable)
            self.assertEqual(len(probes), 2)
            # Changing sys.executable mtime invalidates caches and re-probes
            with mock.patch.object(flow, "_gate_python_exe_mtime_ns", return_value=123456789):
                self.assertEqual(flow.gate_python(), sys.executable)
                self.assertEqual(len(probes), 3)

    def test_default_gate_cache_dir_precedence(self) -> None:
        with mock.patch.dict("os.environ", {"MURIM_GATE_CACHE_DIR": str(self.root / "override-cache")}):
            self.assertEqual(flow.default_gate_cache_dir(self.pipe), self.root / "override-cache")
        os.environ.pop("MURIM_GATE_CACHE_DIR", None)
        self.assertEqual(flow.default_gate_cache_dir(self.pipe), self.pipe.state_path.parent / "murim-gate-cache")
        with mock.patch.object(state_mod, "DEFAULT_STATE_FILE", str(self.root / "fallback" / "state.json")):
            self.assertEqual(flow.default_gate_cache_dir(), self.root / "fallback" / "murim-gate-cache")

    def test_run_gate_runner_forwards_cache_fail_fast_and_clamped_timeout(self) -> None:
        recorded: list[tuple[list[str], int]] = []

        def fake_run(command: list[str], **kwargs: Any) -> Any:
            recorded.append((list(command), kwargs["timeout"]))
            return mock.Mock(returncode=0, stdout='{"gates": []}', stderr="")

        cache_dir = self.root / "custom-cache"
        with mock.patch.object(flow, "run_bounded", fake_run):
            flow.run_gate_runner(
                self.work, ["repo-hygiene"], "--paths", "tools/calc.py",
                cache_dir=cache_dir, timeout_sec=100, fail_fast=True,
            )
            flow.run_gate_runner(
                self.work, ["repo-hygiene"], "--paths", "tools/calc.py",
                timeout_sec=20,
            )
            with mock.patch.dict("os.environ", {"MURIM_GATE_CACHE_DIR": str(self.root / "env-cache")}):
                flow.run_gate_runner(self.work, ["repo-hygiene"], "--paths", "tools/calc.py", timeout_sec=600)
            flow.run_all_gates(self.pipe, self.work, "HEAD", timeout_sec=180)
            with mock.patch.dict("os.environ"):
                os.environ.pop("GITHUB_ACTIONS", None)
                flow.run_gate_runner(self.work, ["test-impact"], timeout_sec=1200)

        cmd0, to0 = recorded[0]
        self.assertEqual(to0, 100)
        self.assertEqual(cmd0[cmd0.index("--test-timeout") + 1], "75")
        self.assertEqual(cmd0[cmd0.index("--cache-dir") + 1], str(cache_dir))
        self.assertIn("--fail-fast", cmd0)

        cmd1, to1 = recorded[1]
        self.assertEqual(to1, 20)
        self.assertEqual(cmd1[cmd1.index("--test-timeout") + 1], "15")
        self.assertNotIn("--cache-dir", cmd1)
        self.assertNotIn("--fail-fast", cmd1)

        cmd2, to2 = recorded[2]
        self.assertEqual(to2, 600)
        self.assertEqual(cmd2[cmd2.index("--test-timeout") + 1], "240")
        self.assertEqual(cmd2[cmd2.index("--cache-dir") + 1], str(self.root / "env-cache"))

        cmd3, to3 = recorded[3]
        self.assertEqual(to3, 180)
        self.assertEqual(cmd3[cmd3.index("--test-timeout") + 1], "135")
        self.assertEqual(cmd3[cmd3.index("--cache-dir") + 1], str(self.pipe.state_path.parent / "murim-gate-cache"))

        cmd4, to4 = recorded[4]
        self.assertEqual((to4, cmd4[cmd4.index("--test-timeout") + 1]), (1200, "400"))

    def test_a_command_over_its_limit_leaves_no_process_behind(self) -> None:
        started, survived = self.root / "started", self.root / "survived"
        inner = f"import pathlib, time; pathlib.Path({str(started)!r}).touch(); time.sleep(12); pathlib.Path({str(survived)!r}).touch()"
        outer = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {inner!r}])"
        begun = time.monotonic()
        with self.assertRaises(subprocess.TimeoutExpired):
            flow.run_bounded([sys.executable, "-c", outer], timeout=4, env=dict(os.environ))
        self.assertLess(time.monotonic() - begun, 11)
        self.assertTrue(started.exists(), "the inner process never ran")
        time.sleep(max(0.0, 14 - (time.monotonic() - begun)))
        self.assertFalse(survived.exists(), "the inner process outlived the limit")

    def test_run_gate_runner_warm_cache_hits_on_repeat_run(self) -> None:
        cache_dir = self.root / "warm-cache"
        gates = ["repo-hygiene", "security-privacy", "python-quality"]
        cold = flow.run_gate_runner(self.work, gates, "--paths", "tools/calc.py", cache_dir=cache_dir)
        warm = flow.run_gate_runner(self.work, gates, "--paths", "tools/calc.py", cache_dir=cache_dir)
        self.assertEqual([g["decision"] for g in cold["gates"]], ["PASS"] * len(gates))
        self.assertEqual([g["decision"] for g in warm["gates"]], ["PASS"] * len(gates))
        self.assertEqual([g["cache_hit"] for g in cold["gates"]], [False] * len(gates))
        self.assertEqual([g["cache_hit"] for g in warm["gates"]], [True] * len(gates))
        self.assertTrue(list(cache_dir.glob("twom-gate-*.json")))

    def test_a_broken_runner_is_reported_as_an_error_not_as_clean(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        output = self.root / "output"
        with (
            mock.patch.object(flow, "run_gate_runner", side_effect=RuntimeError("runner died")),
            mock.patch.dict("os.environ", {"GITHUB_OUTPUT": str(output)}),
        ):
            self.assertEqual(self.gate(sha, code=1)["result"], "error")
        self.assertEqual(output.read_text(encoding="utf-8"), "result=error\nnotify=false\n")

    def test_the_gates_need_no_github_login(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.move_main({"docs/note.md": "note\n"})
        self.gate(sha)
        for key in ("user.name", "user.email"):
            git(self.root / "runner", "config", "--unset", key)
        author = {f"GIT_{who}_{what}": "runner" for who in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")}
        nothing = {"GIT_CONFIG_GLOBAL": str(self.root / "none"), "GIT_CONFIG_NOSYSTEM": "1"}
        with (
            mock.patch.object(flow, "gh", side_effect=AssertionError("the runner has no gh login")),
            mock.patch.dict("os.environ", {**author, **nothing}),
        ):
            self.assertEqual(self.gate(sha)["result"], "clean")


class ArtTest(FlowCase):
    """GitHub's runner never downloads art. The T3 host finishes what needs it, without opening a thread."""

    pointer = "version https://git-lfs.github.com/spec/v1\noid sha256:" + "0" * 64 + "\nsize 4\n"

    def open_art_pr(self, expected: str) -> tuple[str, dict[str, Any], list[str]]:
        reads_art = (
            "import unittest\nfrom pathlib import Path\n\n\nclass ArtTest(unittest.TestCase):\n    def test_art(self) -> None:\n"
            f"        art = Path(__file__).with_name('tile.png').read_bytes()\n        self.assertEqual(art, b'{expected}')\n"
        )
        self.move_main({"tools/tile.png": self.pointer, "tools/unused.png": self.pointer})
        sha = self.push_change({"tools/test_art.py": reads_art})
        report = self.gate(sha)
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, report["findings"], artOwed=report["artOwed"])

        real_git, pulled = flow.git, []

        def cached_lfs(repo: Path, *args: str, **kwargs: Any) -> Any:
            if args[0] != "lfs":
                return real_git(repo, *args, **kwargs)
            pulled.extend(args[3].split(","))
            for rel in args[3].split(","):
                (repo / rel).write_bytes(b"real")
            return None

        patcher = mock.patch.object(flow, "git", cached_lfs)
        patcher.start()
        self.addCleanup(patcher.stop)
        return sha, report, pulled

    def next(self) -> dict[str, Any]:
        """Ask twice: the first call starts the art check, which then wakes the dispatcher for the second."""
        started: list[list[str]] = []
        with mock.patch.object(flow, "spawn_detached", lambda command, _log, _cwd: started.append(command)):
            first = self.run_flow("next", "--repo", str(self.work))
        self.assertEqual((first["action"], len(started)), ("idle", 1), first)
        self.assertIn("art is being checked", first["waiting"][0]["reason"])
        arguments = started[0][started[0].index("art-check"):]
        self.assertEqual(self.run_flow(*arguments), {"status": "done"})
        self.assertEqual(self.github.dispatched.pop(), "queue")
        return self.run_flow("next", "--repo", str(self.work))

    def test_an_art_check_never_runs_twice_at_once_and_holds_up_nobody(self) -> None:
        self.open_art_pr("real")
        self.push_change({"tools/calc.py": GOOD_CODE + "\n"}, branch="feat/clean")
        self.github.open_pr(6, "feat/clean")
        self.github.add_report(6, [])
        started: list[list[str]] = []
        with mock.patch.object(flow, "spawn_detached", lambda command, _log, _cwd: started.append(command)):
            step = self.run_flow("next", "--repo", str(self.work))
        self.assertEqual((step["action"], step["pr"]), ("merge", 6), "the clean PR goes ahead")
        request = Path(started[0][-1])
        with open(request.with_name("art-check.lock"), "a+b") as lock:
            lock.write(b"0")
            lock.flush()
            state_mod._lock_fd(lock.fileno())
            self.assertEqual(self.run_flow(*started[0][started[0].index("art-check"):]), {"status": "already running"})
            state_mod._unlock_fd(lock.fileno())

    def test_a_suite_that_only_lacked_its_art_does_not_open_a_thread(self) -> None:
        sha, report, pulled = self.open_art_pr("real")
        self.assertEqual((report["result"], report["artOwed"]), ("clean", ["tools/tile.png"]))
        self.assertEqual(report["gates"][-1]["decision"], "PENDING")
        step = self.next()
        self.assertEqual((step["action"], step["expectedHeadSha"]), ("merge", sha))
        self.assertEqual(pulled, ["tools/tile.png"], "only the file the test opened is fetched")
        self.assertEqual(len(git(self.work, "worktree", "list").splitlines()), 1)

    def test_art_that_only_shows_up_on_the_host_is_fetched_too(self) -> None:
        _, _, pulled = self.open_art_pr("real")
        self.github.artifacts.clear()
        self.move_main({"art/far.png": self.pointer, "art/other.png": self.pointer})
        self.github.add_report(5, [], artOwed=["art/far.png"])
        self.assertEqual(self.next()["action"], "merge")
        self.assertEqual(
            pulled, ["art/far.png", "tools/tile.png", "tools/unused.png"], "a missing file brings its whole folder, so one rerun is enough"
        )

    def test_a_checkout_left_by_a_crash_does_not_block_the_next_run(self) -> None:
        sha, _, _ = self.open_art_pr("real")
        git(self.work, "worktree", "add", "-q", "--detach", str(self.pipe.session_dir(5, sha) / "tree"), "origin/main")
        self.assertEqual(self.next()["action"], "merge")
        self.assertEqual(len(git(self.work, "worktree", "list").splitlines()), 1)

    def test_a_suite_that_fails_on_the_real_art_is_a_finding(self) -> None:
        self.open_art_pr("something else")
        step = self.next()
        self.assertEqual((step["action"], step["launch"]["title"]), ("remediate", "Fix PR #5: 1 gate finding"))

    def test_changed_art_is_checked_for_real_before_it_merges(self) -> None:
        sha = self.push_change({"ArtSource/tile.png": self.pointer})
        self.assertEqual(self.gate(sha)["artOwed"], ["ArtSource/tile.png"])
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [], artOwed=["ArtSource/tile.png"])
        step = self.next()
        self.assertEqual(step["action"], "remediate", "nobody can download this object")
        report = state_mod.load_json(self.pipe.session_dir(5, sha) / "report.json")
        self.assertEqual([f["check"] for f in report["findings"]], ["LFS"])

    @unittest.skipUnless(os.name == "nt", "Only Windows has short path names")
    def test_a_short_windows_path_still_matches_what_the_suites_opened(self) -> None:
        folder = self.root / "a folder with a long name"
        (folder / "traces").mkdir(parents=True)
        (folder / "tile.png").write_text(self.pointer, encoding="utf-8")
        (folder / "traces" / "1.txt").write_text(f"{(folder / 'tile.png').resolve()}\n", encoding="utf-8")
        buffer = ctypes.create_unicode_buffer(1024)
        ctypes.windll.kernel32.GetShortPathNameW(str(folder), buffer, len(buffer))
        short = Path(buffer.value)
        if "~" not in short.name:
            self.skipTest("This drive does not create short names")
        self.assertEqual(flow.opened_pointers(short, folder / "traces"), ["tile.png"])


if __name__ == "__main__":
    unittest.main()
