"""Tests for the live playtest. Unreal, its tools and the engine queue are faked, and no art is needed."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verification_playtest as vp  # noqa: E402

REPO = Path(__file__).resolve().parents[4]
SHA = "a" * 40
HAS_PILLOW = importlib.util.find_spec("PIL") is not None
HERO = {"startFeetCm": [-17700.0, -3400.0, 200.0], "startYawDeg": -26.0,
        "walkSpeedCmPerSec": 140.0, "jogSpeedCmPerSec": 380.0, "sprintSpeedCmPerSec": 590.0}
CAMERA = {"mouseDegPerCount": 0.14}
BOOT = f"LogInit: Build\n[2026.12.27-01.02.03:004][  0]LogLoad: Load map complete {vp.GAME_MAP}\n"
DONE = BOOT + f"LogMurimGame: Display: {vp.SCRIPT_PASS}\n"
CRASH = BOOT + (
    "LogWindows: Error: === Critical error: ===\nLogWindows: Error: Fatal error!\n"
    "LogWindows: Error: [Callstack] UnrealEditor-MurimGame.dll!Foo() [{root}\\Source\\MurimGame\\Private\\Foo.cpp:12]\n"
)
NOISE = (
    "LogEditorDataStorageUI: Warning: Unable to register widget factory 'X' as purpose '3' isn't registered.\n"
    "LogConsoleManager: Warning: Setting the console variable 'r.AOQuality' with 'SetByScalability' was ignored\n"
    "LogMurimGame: Warning: Playtest assertion failed: wait_ready (At the wait limit: shaders 1)\n"
)


def settings(checkout: Path, **changes: Any) -> dict[str, Any]:
    game = {"checkout": str(checkout), "preset": "epic", "conditions": ["noon", "rain"], "tourViews": ["tower", "gone", "shrine"],
            "rotatingViews": 2, "maxViews": 9, "timeoutMinutes": 1, "minFreeGb": 0, **changes}
    auditor = {"providerInstanceId": "codex", "model": "m", "options": {"reasoningEffort": "high"}, "rolePrompt": "roles/a.md",
               "fallback": {"providerInstanceId": "claudeAgent", "model": "n", "options": {}}, "description": "x"}
    return {"artAudit": {"auditor": auditor, "playtest": game}}


class TempCase(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name).resolve()
        self.checkout = self.tmp / "game"
        source = self.checkout / "Source/MurimGame/Private/Foo.cpp"
        source.parent.mkdir(parents=True)
        source.write_text("int x;\n", encoding="utf-8")
        self.game = vp.Game(self.checkout, self.tmp / "out", "epic", vp.Clock(1))

    def write(self, path: Path, text: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def fake_runs(self, *answers: Any) -> list[str]:
        """Answers for Game.run in order: (exit code, output, engine log) or an exception. Returns the names that ran."""
        names: list[str] = []
        queue = list(answers)

        def run(name: str, command: list[str]) -> tuple[int, str]:
            names.append(name)
            answer = queue.pop(0)
            if isinstance(answer, Exception):
                raise answer
            code, output, *log = answer
            for text in log:
                self.write(self.checkout / vp.GAME_LOGS / "walk.log", text.replace("{root}", str(self.checkout)))
            return code, output

        patcher = mock.patch.object(self.game, "run", run)
        patcher.start()
        self.addCleanup(patcher.stop)
        return names


class CompileTests(TempCase):
    def broken_build(self, output: str) -> vp.BrokenCommit:
        self.fake_runs((2, "stale"), (6, output))
        with self.assertRaises(vp.BrokenCommit) as caught:
            vp.build(self.game)
        return caught.exception

    def test_current_modules_are_not_built_again(self) -> None:
        names = self.fake_runs((0, "the editor modules match the source"))
        vp.build(self.game)
        self.assertEqual(names, ["compiled"])

    def test_a_compiler_error_names_file_and_line(self) -> None:
        line = f"{self.checkout}\\Source\\MurimGame\\Private\\Foo.cpp(41): error C2143: syntax error: missing ';'"
        error = self.broken_build(f"{line}\n{line}\nResult: Failed (OtherCompilationError)")
        self.assertEqual([(f["severity"], f["location"]) for f in error.findings],
                         [("CRITICAL", "Source/MurimGame/Private/Foo.cpp:41")])
        self.assertIn("missing ';'", error.findings[0]["message"])
        self.assertEqual(error.findings[0]["paths"], ["Source/MurimGame/Private/Foo.cpp"])

    def test_the_header_tool_and_a_column_are_understood(self) -> None:
        error = self.broken_build(f"{self.checkout.as_posix()}/Source/MurimGame/Private/Foo.cpp(7,3): fatal error: Unknown specifier")
        self.assertEqual(error.findings[0]["location"], "Source/MurimGame/Private/Foo.cpp:7")

    def test_a_missing_symbol_is_the_commits_fault(self) -> None:
        self.assertIn("LNK2019", self.broken_build("Foo.obj : error LNK2019: unresolved external symbol Bar").findings[0]["message"])

    def test_limits_of_the_host_never_blame_the_commit(self) -> None:
        place = f"{self.checkout}\\Source\\MurimGame\\Private\\Foo.cpp(1)"
        for output in (f"{place}: fatal error C1060: compiler is out of heap space", "LINK : fatal error LNK1104: cannot open file 'x.dll'",
                       "error: There is not enough space on the disk.", "Result: Failed (OtherCompilationError)"):
            with self.subTest(output=output):
                self.fake_runs((2, ""), (6, output))
                with self.assertRaises(vp.HostProblem):
                    vp.build(self.game)

    def test_wrong_build_rules_are_found_in_the_full_output(self) -> None:
        batch = self.write(self.tmp / "ue/Engine/Build/BatchFiles/Build.bat", "")
        self.write(self.checkout / ".env.local", f"UE_ROOT={batch.parents[3].as_posix()}\n")
        detail = "Could not find definition for module 'Nope' (referenced via Target -> MurimGame.Build.cs)"
        names = self.fake_runs((2, ""), (6, "Result: Failed (RulesError)"), (6, detail))
        with self.assertRaises(vp.BrokenCommit) as caught:
            vp.build(self.game)
        self.assertIn("module 'Nope'", caught.exception.findings[0]["message"])
        self.assertEqual(names, ["compiled", "build", "build-detail"])

    def test_a_missing_library_is_the_commits_fault(self) -> None:
        self.assertEqual(len(self.broken_build("LINK : fatal error LNK1104: cannot open file 'Foo.lib'").findings), 1)

    def test_a_skipped_compile_is_done_again_in_full(self) -> None:
        names = self.fake_runs((2, ""), (1, "No receipt written. Run build_cpp.py --fresh."), (0, "receipt"))
        vp.build(self.game)
        self.assertEqual(names, ["compiled", "build", "build"])


class LaunchTests(TempCase):
    def launch(self, *answers: Any) -> tuple[str, list[dict[str, Any]]]:
        self.names = self.fake_runs(*answers)
        return vp.launch(self.game, "walk", ["x"], "walk.log")

    def test_a_finished_run_is_judged_by_its_findings(self) -> None:
        for end in (vp.SCRIPT_PASS, vp.SCRIPT_FAIL):
            log, once = self.launch((1, "", BOOT + end))
            self.assertIn(end, log)
            self.assertEqual(once, [])

    def test_a_crash_after_a_script_that_passed_still_counts(self) -> None:
        with self.assertRaises(vp.BrokenCommit):
            self.launch((3, "", DONE + CRASH), (3, "", DONE + CRASH))
        failed_check = DONE + "LogMurimGame: Error: Playtest assertion failed: door_open\n"
        self.assertEqual(self.launch((0, "", failed_check))[1], [])

    def test_a_crash_must_repeat_before_it_blames_the_commit(self) -> None:
        with self.assertRaises(vp.BrokenCommit) as caught:
            self.launch((3, "", CRASH), (3, "", CRASH))
        found = caught.exception.findings[0]
        self.assertEqual((found["severity"], found["location"]), ("CRITICAL", "Source/MurimGame/Private/Foo.cpp:12"))
        self.assertNotIn(str(self.tmp), found["message"])
        _, once = self.launch((3, "", CRASH), (0, "", DONE))
        self.assertEqual([f["severity"] for f in once], ["HIGH"])

    def test_a_map_that_does_not_load_is_broken(self) -> None:
        log = "LogInit: Build\nLogLoad: Error: Failed to load /Game/Maps/L_ShuangjinCrossings\n"
        with self.assertRaises(vp.BrokenCommit) as caught:
            self.launch((1, "", log), (1, "", log))
        self.assertIn("does not load the city", caught.exception.findings[0]["message"])

    def test_an_engine_that_never_started_is_the_hosts_fault(self) -> None:
        for answer in ((2, "[dcc] UE_EDITOR_CMD", "[dcc] UE_EDITOR_CMD is not configured in .env.local or environment\n"),
                       (1, "[SJX] refusing to start the game: stale"), (3, "", BOOT + "LogD3D12RHI: Error: GPU crash detected\n")):
            with self.subTest(answer=answer), self.assertRaises(vp.HostProblem):
                self.launch(answer)

    def test_unfinished_shaders_repeat_the_launch(self) -> None:
        log, once = self.launch((1, "", BOOT + NOISE + vp.SCRIPT_FAIL), (0, "", DONE))
        self.assertEqual((self.names, once), (["walk", "walk"], []))
        self.assertEqual(vp.log_findings(BOOT + NOISE + vp.SCRIPT_FAIL, self.checkout), [])
        self.assertIn(vp.SCRIPT_PASS, log)

    def timeout(self, log: str, silent: float) -> Exception:
        def run(name: str, command: list[str]) -> tuple[int, str]:
            self.write(self.checkout / vp.GAME_LOGS / "walk.log", log)
            raise vp.TimeUp("late")

        with mock.patch.object(self.game, "run", run), mock.patch.object(self.game, "minutes_silent", lambda: silent), \
                self.assertRaises((vp.TimeUp, vp.BrokenCommit)) as caught:
            vp.launch(self.game, "walk", ["x"], "walk.log")
        return caught.exception

    def test_only_a_silent_game_counts_as_hanging(self) -> None:
        self.assertIsInstance(self.timeout(BOOT, 60), vp.BrokenCommit)
        self.assertIsInstance(self.timeout(BOOT, 2), vp.TimeUp)
        self.assertIsInstance(self.timeout(BOOT + "LogMurimGame: Waiting for render data: shaders 1", 60), vp.TimeUp)
        self.assertIsInstance(self.timeout("[dcc] waiting for host slot on X", 60), vp.TimeUp)


class LogTests(TempCase):
    def test_a_healthy_log_is_silent(self) -> None:
        self.assertEqual(vp.log_findings(DONE + NOISE, self.checkout), [])

    def test_lines_that_matter_become_findings_once(self) -> None:
        self.write(self.checkout / "Content/City/SM_Roof.uasset", "x")
        log = "\n".join([
            f"[2026.12.27-01.02.03:004][ 17]LogOutputDevice: Error: Ensure condition failed: X [File:{self.checkout}\\Source\\MurimGame\\Private\\Foo.cpp] [Line: 9]",
            "LogMurimGame: Warning: Playtest assertion failed: door_fully_open (D4-02_Door_01)",
            "LogMurimGame: Error: Bad value 3", "LogMurimGame: Error: Bad value 4",
            "LogUObjectGlobals: Warning: Failed to find object 'StaticMesh /Game/City/SM_Roof.SM_Roof'",
            "LogAudio: Error: No device",
        ])
        found = {(f["check"], f["severity"], f["location"]) for f in vp.log_findings(log, self.checkout)}
        self.assertEqual(found, {
            ("PT-ENSURE", "HIGH", "Source/MurimGame/Private/Foo.cpp:9"), ("PT-ASSERT", "HIGH", ""), ("PT-LOG", "HIGH", ""),
            ("PT-ASSET", "HIGH", "Content/City/SM_Roof.uasset"), ("PT-LOG", "MEDIUM", ""),
        })
        self.assertEqual(sum("Bad value" in f["message"] for f in vp.log_findings(log, self.checkout)), 1)


class ViewTests(unittest.TestCase):
    known = {"walk": ["tower", "shrine", "lane-D1-a", "lane-D1-b", "district-D1-c", "district-D1-d", "lane-D4-a"], "studies": ["s1", "s2", "s3"]}

    def pick(self, changed: list[str], day: int = 0, quick: bool = False, **changes: Any) -> list[str]:
        return vp.pick_views(vp.playtest_cfg(settings(Path("x"), **changes)), self.known, changed, day, quick)

    def test_tour_then_changed_districts_then_a_rotating_slice(self) -> None:
        changed = ["Staging/Crossings/Placements/dressing_D1.json", "ArtSource/Characters/Shuangjin/previews/D4.webp", "docs/ID42.md"]
        self.assertEqual(vp.changed_districts(changed), ["D1"])
        chosen = self.pick(changed)
        self.assertEqual(chosen[:5], ["tower", "shrine", "lane-D1-a", "lane-D1-b", "district-D1-c"])
        self.assertEqual(len(chosen), 7)

    def test_the_slice_reaches_every_view(self) -> None:
        seen = {view for day in range(4) for view in self.pick([], day)}
        self.assertEqual(seen, {*self.known["walk"], *self.known["studies"]})

    def test_limits(self) -> None:
        self.assertEqual(len(self.pick(["a/D1/b"], maxViews=3)), 3)
        self.assertEqual(self.pick(["a/D1/b"], quick=True), ["tower", "shrine", "lane-D1-a", "lane-D1-b", "district-D1-c"])
        self.assertEqual(self.pick([], rotatingViews=0), ["tower", "shrine"])

    def test_diff_scoped_views_prioritize_changed_district_and_respect_global_visuals(self) -> None:
        dry = ["Staging/Crossings/Placements/dressing_D1.json"]
        scoped = self.pick(dry, diffScopedMaxViews=4)
        self.assertEqual(scoped, ["lane-D1-a", "lane-D1-b", "district-D1-c", "tower"])
        global_change = [*dry, "Content/Data/Crossings/Atmosphere.json"]
        full = self.pick(global_change, diffScopedMaxViews=4)
        self.assertEqual(len(full), 7)
        self.assertEqual(full[:2], ["tower", "shrine"])


class WalkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.walk = vp.walk_steps(HERO, CAMERA, "epic")

    def records(self, **changes: Any) -> list[dict[str, Any]]:
        """What the game would record if she did exactly what the keys say."""
        rows = []
        for shot in self.walk.shots[1:]:
            body = {"kind": "hero", "xCm": shot["x"], "yCm": shot["y"], "zCm": 200.0, "speedCmPerSec": 380.0,
                    "grounded": True, "hasBody": True, "rescues": 0, **changes}
            rows.append({**shot, "file": shot["name"], "meta": {"actorPose": body, "nearPlaneHitDistanceCm": 300}})
        return rows

    def test_the_script_only_uses_steps_that_the_hook_knows(self) -> None:
        hook = (REPO / vp.HOOK_CPP).read_text(encoding="utf-8")
        for step in self.walk.steps:
            self.assertIn(f'TEXT("{step["op"]}")', hook)

    def test_she_uses_every_gait_and_reaches_the_end(self) -> None:
        keys = [step for step in self.walk.steps if step["op"] == "inject_key" and step["forward"]]
        self.assertTrue({"alt"} & keys[0].keys() and any(key.get("flag") for key in keys))
        end = self.walk.shots[-1]
        self.assertLess(((end["x"] - vp.STREET[-1][0]) ** 2 + (end["y"] - vp.STREET[-1][1]) ** 2) ** 0.5, 400)
        self.assertLess(sum(step.get("frames", 0) for step in self.walk.steps), 2400)
        self.assertTrue(all("y" in step for step in self.walk.steps if step["op"] == "inject_look"))

    def test_a_good_walk_has_no_findings(self) -> None:
        measured, findings = vp.judge_walk(self.records())
        self.assertEqual(findings, [])
        self.assertGreater(measured["distanceCm"], 8000)
        self.assertFalse(measured["fell"])

    def test_a_hero_against_a_wall_is_stuck(self) -> None:
        _, findings = vp.judge_walk(self.records(xCm=-17700.0, yCm=-3400.0))
        self.assertEqual({f["check"] for f in findings}, {"PT-STUCK"})
        self.assertTrue(all(f["severity"] == "HIGH" and f["evidence"] for f in findings))

    def test_a_fall_is_told_once(self) -> None:
        rows = self.records()
        for row in rows[4:]:
            row["meta"]["actorPose"]["rescues"] = 1
        measured, findings = vp.judge_walk(rows)
        self.assertEqual([f["check"] for f in findings], ["PT-FALL"])
        self.assertTrue(measured["fell"])

    def test_other_faults(self) -> None:
        self.assertEqual({f["check"] for f in vp.judge_walk(self.records(grounded=False, hasBody=False))[1]}, {"PT-FALL", "PT-ASSET"})
        rows = self.records()
        rows[2]["meta"]["nearPlaneHitDistanceCm"] = 0
        self.assertEqual([f["check"] for f in vp.judge_walk(rows)[1]], ["PT-CAMERA"])
        self.assertEqual([f["check"] for f in vp.judge_walk(self.records(kind="ghostCamera"))[1]], ["PT-WALK"])


class EngineTestTests(TempCase):
    def setUp(self) -> None:
        super().setUp()
        self.write(self.checkout / vp.ENGINE / "tests.py", "")

    def run_tests(self, code: int, output: str, log: str = "") -> list[dict[str, Any]]:
        def run(name: str, command: list[str]) -> tuple[int, str]:
            self.write(self.checkout / vp.GAME_LOGS / "tests.log", log)
            return code, output

        with mock.patch.object(self.game, "run", run):
            return vp.engine_tests(self.game)

    def test_a_pass_reports_nothing(self) -> None:
        self.assertEqual(self.run_tests(0, "155 passed, 0 failed, exit 0, log tests.log"), [])

    def test_each_failed_test_is_one_finding_that_can_be_recognised_again(self) -> None:
        name = "MurimCore.Hero.T_CORE_24_Jump"
        errors = [f"LogAutomationController: Error: {name}: height was {n} [Source/MurimGame/Private/Foo.cpp(12)]" for n in ("118.2", "119.7")]
        first, again = (self.run_tests(1, f"FAIL {name}\n154 passed, 1 failed", error)[0] for error in errors)
        self.assertEqual((first["severity"], first["location"]), ("HIGH", "Source/MurimGame/Private/Foo.cpp:12"))
        self.assertIn("118.2", first["fix"])
        self.assertEqual(vp.flow.finding_id(first), vp.flow.finding_id(again))

    def test_a_run_without_a_valid_end_is_a_finding_unless_the_host_is_to_blame(self) -> None:
        found = self.run_tests(1, "RUN NOT VALID: the test queue did not finish cleanly")
        self.assertIn("did not finish cleanly", found[0]["fix"])
        with self.assertRaises(vp.HostProblem):
            self.run_tests(1, "RUN NOT VALID: the editor exited with 3", "Ran out of memory allocating 64 bytes")

    def test_engine_tests_forwards_custom_filter(self) -> None:
        seen: list[list[str]] = []

        def run(name: str, command: list[str]) -> tuple[int, str]:
            seen.append(command)
            return 0, "4 passed, 0 failed"

        with mock.patch.object(self.game, "run", run):
            self.assertEqual(vp.engine_tests(self.game, "MurimCore.Clock"), [])
            self.assertEqual(vp.engine_tests(self.game), [])
        self.assertIn("MurimCore.Clock", seen[0])
        self.assertIn("Murim", seen[1])


class PlayTests(TempCase):
    def play(self, quick: bool = False, **fakes: Any) -> dict[str, Any]:
        shot = {"file": "x.png", "view": "walk", "condition": "walk", "preset": "epic"}
        parts: dict[str, Any] = {
            "require_host": self.tmp, "prepare_checkout": None, "build": None, "list_views": ViewTests.known,
            "play_walk": ([shot], [], {"steps": [1]}), "inspect_map": [], "engine_tests": [], "take_stills": ([{**shot, "condition": "noon"}], []), **fakes,
        }
        with contextlib.ExitStack() as stack:
            for name, answer in parts.items():
                effect = {"side_effect": answer} if isinstance(answer, Exception) else {"return_value": answer}
                stack.enter_context(mock.patch.object(vp, name, **effect))
            result = vp.play(settings(self.checkout), REPO, SHA, self.tmp / "run", "before", [], quick=quick)
        saved = json.loads((self.tmp / "run/playtest-before.json").read_text(encoding="utf-8"))
        self.assertEqual(saved, result)
        return result

    def test_a_night_that_works(self) -> None:
        result = self.play()
        self.assertEqual((result["status"], result["reason"], len(result["captures"])), ("played", "", 2))

    def test_each_failure_has_its_status(self) -> None:
        proof = [vp.finding("PT-BUILD", "CRITICAL", "Source/a.cpp:1", "x", "y")]
        self.assertEqual(self.play(build=vp.BrokenCommit("no", proof))["status"], "broken")
        for error in (vp.HostProblem("no disk"), vp.TimeUp("late"), ZeroDivisionError("own fault")):
            result = self.play(build=error)
            self.assertEqual(result["status"], "unavailable")
            self.assertIn(str(error), result["reason"])

    def test_the_walk_counts_when_the_views_run_out_of_time(self) -> None:
        result = self.play(take_stills=vp.TimeUp("late"))
        self.assertEqual((result["status"], len(result["captures"])), ("played", 1))
        self.assertTrue(result.get("partial"), "partial playtest must flag partial=True so watermark does not advance")
        self.assertIn("Part of the playtest is missing", result["reason"])

    def test_missing_test_runner_raises_host_problem(self) -> None:
        with self.assertRaises(vp.HostProblem):
            vp.engine_tests(self.game)

    def test_a_check_of_fixes_has_to_be_complete(self) -> None:
        for part in ("take_stills", "engine_tests"):
            self.assertEqual(self.play(**{part: vp.TimeUp("late")})["status"], "played")
            self.assertEqual(self.play(quick=True, **{part: vp.TimeUp("late")})["status"], "unavailable")

    def test_a_refused_map_is_a_finding(self) -> None:
        result = self.play(inspect_map=[vp.finding("PT-MAP", "HIGH", "Content/a.umap", "x", "y")])
        self.assertEqual((result["status"], [f["check"] for f in result["findings"]]), ("played", ["PT-MAP"]))

    def test_a_missing_engine_is_unavailable(self) -> None:
        with mock.patch.object(vp, "main_worktree", return_value=self.tmp):
            result = vp.play(settings(self.checkout), REPO, SHA, self.tmp / "run", "after-1", [], quick=True)
            self.assertIn(".env.local", result["reason"])
            self.write(self.tmp / ".env.local", "UE_ROOT=Z:/none\nUE_EDITOR_CMD=Z:/none\n")
            result = vp.play(settings(self.checkout), REPO, SHA, self.tmp / "run", "after-1", [], quick=True)
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("UE_ROOT", result["reason"])

    def test_non_game_diff_skips_playtest_and_cli_exits_zero(self) -> None:
        with mock.patch.object(vp, "require_host", side_effect=AssertionError("host must not be touched")):
            result = vp.play(settings(self.checkout), REPO, SHA, self.tmp / "run", "before", ["docs/README.md"], quick=False)
        self.assertEqual(result["status"], "skipped")
        self.assertEqual((result["captures"], result["findings"], result["minutes"]), ([], [], {"total": 0.0}))
        self.assertFalse(result["scope"]["needsPlaytest"])

        cfg_file = self.write(self.tmp / "cfg.json", json.dumps(settings(self.checkout)))
        changed_file = self.write(self.tmp / "changed.json", json.dumps(["docs/README.md"]))
        scope_file = self.write(self.tmp / "scope.json", json.dumps(result["scope"]))
        stdout = io.StringIO()
        with mock.patch.object(vp, "require_host", side_effect=AssertionError("host must not be touched")), \
                contextlib.redirect_stdout(stdout):
            code = vp.main([
                "--config", str(cfg_file), "play", "--repo", str(REPO), "--sha", SHA, "--run-dir", str(self.tmp / "cli"),
                "--label", "before", "--changed-files", str(changed_file), "--scope", str(scope_file),
            ])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "skipped")

    def test_quick_reverify_fast_fails_when_cpp_tests_fail(self) -> None:
        called: list[str] = []
        filters: list[str] = []

        def fake_tests(_game: Any, test_filter: str = "Murim") -> list[dict[str, Any]]:
            called.append("engine_tests")
            filters.append(test_filter)
            return [vp.finding("PT-TEST", "HIGH", "Source/MurimCore/Private/MurimHeroLocomotionModel.cpp", "T_CORE_21 fails", "Fix it.")]

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(vp, "require_host", return_value=self.tmp))
            stack.enter_context(mock.patch.object(vp, "prepare_checkout", return_value=None))
            stack.enter_context(mock.patch.object(vp, "build", side_effect=lambda _g: called.append("build")))
            stack.enter_context(mock.patch.object(vp, "engine_tests", side_effect=fake_tests))
            stack.enter_context(mock.patch.object(vp, "play_walk", side_effect=AssertionError("walk must be skipped on C++ fail")))
            stack.enter_context(mock.patch.object(vp, "inspect_map", side_effect=AssertionError("inspect must be skipped")))
            stack.enter_context(mock.patch.object(vp, "take_stills", side_effect=AssertionError("stills must be skipped")))
            result = vp.play(
                settings(self.checkout), REPO, SHA, self.tmp / "run", "after-1",
                ["Source/MurimCore/Private/MurimHeroLocomotionModel.cpp"], quick=True,
            )
        self.assertEqual((result["status"], called), ("played", ["build", "engine_tests"]))
        self.assertIn("MurimCore.Hero", filters[0].split("+"))
        self.assertEqual([f["check"] for f in result["findings"]], ["PT-TEST"])
        self.assertTrue(result.get("fastFailed"))
        self.assertTrue(result.get("visualStepsSkipped"))

    def test_quick_reverify_does_not_skip_visual_steps_on_preexisting_cpp_failure(self) -> None:
        called: list[str] = []
        old_finding = vp.finding("PT-TEST", "HIGH", "Source/MurimCore/Private/MurimHeroLocomotionModel.cpp", "T_CORE_21 fails", "Fix it.")
        known_ids = {vp.flow.finding_id(old_finding)}

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(vp, "require_host", return_value=self.tmp))
            stack.enter_context(mock.patch.object(vp, "prepare_checkout", return_value=None))
            stack.enter_context(mock.patch.object(vp, "build", side_effect=lambda _g: called.append("build")))
            stack.enter_context(mock.patch.object(vp, "engine_tests", side_effect=lambda _g, _f="Murim": (called.append("tests"), [old_finding])[1]))
            stack.enter_context(mock.patch.object(vp, "play_walk", side_effect=lambda _g: (called.append("walk"), ([], [], {"steps": [1]}))[1]))
            result = vp.play(
                settings(self.checkout), REPO, SHA, self.tmp / "run", "after-2",
                ["Source/MurimCore/Private/MurimHeroLocomotionModel.cpp"], quick=True, known_finding_ids=known_ids,
            )
        self.assertEqual((result["status"], called), ("played", ["build", "tests", "walk"]))
        self.assertFalse(result.get("fastFailed", False))
        self.assertFalse(result.get("visualStepsSkipped", False))

    def test_hang_detection_scales_with_shipped_timeout_budget(self) -> None:
        self.assertEqual(vp.effective_stalled_minutes(vp.Clock(120)), 25.0)
        self.assertEqual(vp.effective_stalled_minutes(vp.Clock(10)), 4.0)
        self.assertEqual(vp.effective_stalled_minutes(vp.Clock(8)), 3.2)
        self.assertEqual(vp.effective_stalled_minutes(vp.Clock(20)), 8.0)
        self.game.clock = vp.Clock(10)

        def run(name: str, command: list[str]) -> tuple[int, str]:
            self.write(self.checkout / vp.GAME_LOGS / "walk.log", BOOT)
            raise vp.TimeUp("late")

        with mock.patch.object(self.game, "run", run), mock.patch.object(self.game, "minutes_silent", lambda: 4.5), \
                self.assertRaises(vp.BrokenCommit) as caught:
            vp.launch(self.game, "walk", ["x"], "walk.log")
        self.assertEqual(caught.exception.findings[0]["check"], "PT-HANG")

    def test_playtest_timeout_scales_by_scope_heaviness(self) -> None:
        cfg = {
            **settings(self.checkout, timeoutMinutes=20),
            "timeouts": {
                "playtestMinutes": 10, "fullPlaytestMinutes": 20,
                "reverifyMinutes": 8, "fullReverifyMinutes": 16,
            },
        }
        light = vp.scope_mod.analyze_diff_scope(["Source/MurimGame/Private/UI/MurimHudBarWidget.cpp"])
        heavy = vp.scope_mod.analyze_diff_scope(["Config/DefaultGame.ini"])
        st = vp.playtest_cfg(cfg)
        self.assertEqual(vp._playtest_timeout(cfg, st, False, light), 10.0)
        self.assertEqual(vp._playtest_timeout(cfg, st, True, light), 8.0)
        self.assertEqual(vp._playtest_timeout(cfg, st, False, heavy), 20.0)
        self.assertEqual(vp._playtest_timeout(cfg, st, True, heavy), 16.0)

    def test_pure_core_clock_change_skips_visual_steps_and_scopes_cpp_filter(self) -> None:
        seen_filters: list[str] = []

        def fake_tests(_game: Any, test_filter: str = "Murim") -> list[dict[str, Any]]:
            seen_filters.append(test_filter)
            return []

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(vp, "require_host", return_value=self.tmp))
            stack.enter_context(mock.patch.object(vp, "prepare_checkout", return_value=None))
            stack.enter_context(mock.patch.object(vp, "build", return_value=None))
            stack.enter_context(mock.patch.object(vp, "engine_tests", side_effect=fake_tests))
            stack.enter_context(mock.patch.object(vp, "list_views", side_effect=AssertionError("views not needed")))
            stack.enter_context(mock.patch.object(vp, "play_walk", side_effect=AssertionError("walk not needed")))
            stack.enter_context(mock.patch.object(vp, "inspect_map", side_effect=AssertionError("inspect not needed")))
            stack.enter_context(mock.patch.object(vp, "take_stills", side_effect=AssertionError("stills not needed")))
            result = vp.play(
                settings(self.checkout), REPO, SHA, self.tmp / "run", "before",
                ["Source/MurimCore/Private/MurimClockModel.cpp"], quick=False,
            )
        self.assertEqual(result["status"], "played")
        tokens = set(seen_filters[0].split("+"))
        self.assertIn("MurimCore.Clock", tokens)
        self.assertIn("MurimGame.Runtime", tokens)
        self.assertNotIn("Murim.Runtime.Hero", tokens)

    def test_combined_walk_and_stills_triggers_when_capture_supports_prepend(self) -> None:
        self.write(self.checkout / vp.ENGINE / "capture.py", 'parser.add_argument("--prepend-script")\n')
        shot = {"file": "x.png", "view": "tower", "condition": "noon", "preset": "epic"}
        combined_calls: list[tuple[list[str], list[str]]] = []

        def fake_combined(_game: Any, views: list[str], conditions: list[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
            combined_calls.append((views, conditions))
            return [shot], [], {"steps": [1], "distanceCm": 9000, "fell": False}

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(vp, "require_host", return_value=self.tmp))
            stack.enter_context(mock.patch.object(vp, "prepare_checkout", return_value=None))
            stack.enter_context(mock.patch.object(vp, "build", return_value=None))
            stack.enter_context(mock.patch.object(vp, "list_views", return_value=ViewTests.known))
            stack.enter_context(mock.patch.object(vp, "inspect_map", return_value=[]))
            stack.enter_context(mock.patch.object(vp, "engine_tests", return_value=[]))
            stack.enter_context(mock.patch.object(vp, "play_walk_and_stills", side_effect=fake_combined))
            result = vp.play(settings(self.checkout), REPO, SHA, self.tmp / "run", "before", [], quick=False)
        self.assertEqual((result["status"], len(combined_calls), len(result["captures"])), ("played", 1, 1))
        self.assertEqual(combined_calls[0][1], ["noon", "rain"])


class StillTests(TempCase):
    def take(self, output: str, pictures: list[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        def launch(game: vp.Game, name: str, command: list[str], log_name: str) -> tuple[str, list[dict[str, Any]]]:
            self.write(game.out / "logs" / f"{name}.log", output)
            for path in pictures:
                self.write(self.checkout / vp.SHOTS / path, "png")
                self.write((self.checkout / vp.SHOTS / path).with_suffix(".json" if "/" in path else ".meta.json"), "{}")
            return DONE, []

        with mock.patch.object(vp, "launch", launch), mock.patch.object(vp, "picture_findings", return_value=[]):
            return vp.take_stills(self.game, ["tower", "shrine"], ["noon"])

    def test_refused_pictures_are_kept_and_missing_ones_reported(self) -> None:
        self.write(self.checkout / vp.SHOTS / "crossings/epic/shrine__noon.png", "of last night")
        captures, findings = self.take("XC-epic-tower__noon.png: clear lens not confirmed\n", ["XC-epic-tower__noon.png"])
        self.assertEqual([shot["view"] for shot in captures], ["tower"])
        self.assertTrue(Path(captures[0]["file"]).with_suffix(".json").is_file())
        messages = " ".join(f["message"] for f in findings)
        self.assertIn("clear lens not confirmed", messages)
        self.assertIn("no picture of shrine__noon", messages)

    def test_accepted_pictures(self) -> None:
        captures, findings = self.take("", ["crossings/epic/tower__noon.png", "crossings/epic/shrine__noon.png"])
        self.assertEqual((len(captures), findings), (2, []))

    @unittest.skipUnless(HAS_PILLOW, "needs Pillow")
    def test_empty_pictures_and_sheets(self) -> None:
        from PIL import Image

        for name, colour, wanted in (("black", 0, "black"), ("flat", 128, "flat colour")):
            Image.new("L", (64, 36), colour).save(self.tmp / f"{name}.png")
            self.assertIn(wanted, vp.picture_findings(self.tmp / f"{name}.png", name)[0]["message"])
        good = Image.linear_gradient("L")
        good.save(self.tmp / "good.png")
        self.assertEqual(vp.picture_findings(self.tmp / "good.png", "good"), [])
        shots = [{"file": str(self.tmp / "good.png"), "view": "v", "condition": c} for c in ("noon", "rain")]
        self.assertEqual(len(vp.contact_sheets(shots, self.tmp / "sheets")), 2)

    def test_play_walk_and_stills_runs_single_batch_launch(self) -> None:
        self.write(self.checkout / "Content/Data/HeroMovement.json", json.dumps(HERO))
        self.write(self.checkout / "Content/Data/HeroCamera.json", json.dumps(CAMERA))
        launched: list[tuple[str, list[str], str]] = []
        walk = vp.walk_steps(HERO, CAMERA, "epic")

        def fake_launch(game: vp.Game, name: str, command: list[str], log_name: str) -> tuple[str, list[dict[str, Any]]]:
            launched.append((name, command, log_name))
            self.write(game.out / "logs" / f"{name}.log", "XC-epic-shrine__noon.png: clear lens not confirmed\n")
            for shot in walk.shots:
                self.write(self.checkout / vp.SHOTS / f"XC-walk-{shot['name']}.png", "png")
                meta = {"actorPose": {"kind": "hero", "xCm": shot["x"], "yCm": shot["y"], "zCm": 200.0,
                                      "speedCmPerSec": 380.0, "grounded": True, "hasBody": True, "rescues": 0}}
                self.write(self.checkout / vp.SHOTS / f"XC-walk-{shot['name']}.meta.json", json.dumps(meta))
            self.write(self.checkout / vp.SHOTS / "crossings/epic/tower__noon.png", "png")
            self.write(self.checkout / vp.SHOTS / "XC-epic-shrine__noon.png", "png")
            return DONE, []

        with mock.patch.object(vp, "launch", fake_launch), mock.patch.object(vp, "picture_findings", return_value=[]):
            captures, findings, measured = vp.play_walk_and_stills(self.game, ["tower", "shrine"], ["noon"])
        self.assertEqual(len(launched), 1)
        self.assertEqual((launched[0][0], launched[0][2]), ("walk-and-stills", "capture-epic.log"))
        self.assertIn("--prepend-script", launched[0][1])
        self.assertIn("Saved/Crossings/scripts/verification_walk.json", launched[0][1])
        self.assertTrue((self.checkout / "Saved/Crossings/scripts/verification_walk.json").is_file())
        self.assertEqual(len(captures), len(walk.shots) + 2)
        self.assertGreater(measured["distanceCm"], 8000)
        self.assertTrue(any("clear lens not confirmed" in f["message"] for f in findings))


class CheckoutTests(TempCase):
    def git(self, *args: str, cwd: Path) -> str:
        done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd, capture_output=True,
                              text=True, check=True)
        return done.stdout.strip()

    def test_the_checkout_is_made_once_and_keeps_its_build(self) -> None:
        repo, checkout, env = self.tmp / "repo", self.tmp / "night/game", self.write(self.tmp / "env", "UE_ROOT=x\n")
        for folder in ("Source", "Config", "Content", "tools"):
            self.write(repo / folder / "a.txt", "one\n")
        self.write(repo / ".gitignore", "Binaries/\n.env.local\n")
        self.git("init", "-q", ".", cwd=repo)
        self.git("add", ".", cwd=repo)
        self.git("commit", "-qm", "one", cwd=repo)
        first = self.git("rev-parse", "HEAD", cwd=repo)
        self.write(repo / "Source/a.txt", "two\n")
        self.git("commit", "-qam", "two", cwd=repo)
        second = self.git("rev-parse", "HEAD", cwd=repo)

        vp.prepare_checkout(repo, checkout, first, env, vp.Clock(1))
        self.assertEqual((checkout / "Source/a.txt").read_text(encoding="utf-8"), "one\n")
        self.write(checkout / "Binaries/kept.dll", "x")
        self.write(checkout / "Source/leftover.cpp", "x")
        self.write(checkout / "Config/a.txt", "changed by the editor")
        vp.prepare_checkout(repo, checkout, second, env, vp.Clock(1))
        self.assertEqual((checkout / "Source/a.txt").read_text(encoding="utf-8"), "two\n")
        self.assertTrue((checkout / "Binaries/kept.dll").is_file() and (checkout / ".env.local").is_file())
        self.assertFalse((checkout / "Source/leftover.cpp").exists())
        self.assertEqual(self.git("status", "--porcelain", cwd=checkout), "")
        with self.assertRaises(vp.HostProblem):
            vp.prepare_checkout(repo, checkout, "b" * 40, env, vp.Clock(1))
        with self.assertRaises(vp.HostProblem):
            vp.prepare_checkout(repo, self.checkout, second, env, vp.Clock(1))  # a folder that holds something else

    def test_two_plays_never_share_it(self) -> None:
        with vp.checkout_lock(self.checkout, vp.Clock(1)):
            with self.assertRaises(vp.HostProblem), vp.checkout_lock(self.checkout, vp.Clock(0.01)):
                self.fail("entered twice")
        with vp.checkout_lock(self.checkout, vp.Clock(0.01)):
            pass

    def test_time_up_ends_the_whole_tree(self) -> None:
        beat = self.tmp / "beat.txt"
        child = f"import time, pathlib\nwhile True:\n    pathlib.Path({str(beat)!r}).write_text(str(time.time())); time.sleep(0.05)"
        parent = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}])"
        real_wait = subprocess.Popen.wait

        def wait_once_beating(proc: subprocess.Popen[bytes], timeout: float | None = None) -> int:
            """Start the time limit only when the grandchild runs, however slowly a busy machine starts it."""
            give_up = time.monotonic() + 60
            while not beat.exists() and proc.poll() is None and time.monotonic() < give_up:
                time.sleep(0.02)
            return real_wait(proc, timeout)

        with mock.patch.object(subprocess.Popen, "wait", wait_once_beating), self.assertRaises(vp.TimeUp):
            vp.run_logged([sys.executable, "-c", parent], self.tmp, self.tmp / "log.txt", vp.Clock(0.03))
        self.assertTrue(beat.exists())
        time.sleep(0.2)
        last = beat.read_text(encoding="utf-8")
        time.sleep(0.4)
        self.assertEqual(beat.read_text(encoding="utf-8"), last)

    def test_prepare_checkout_skips_redundant_checkout_when_clean_at_sha(self) -> None:
        repo, checkout, env = self.tmp / "repo2", self.tmp / "night2/game", self.write(self.tmp / "env2", "UE_ROOT=x\n")
        self.write(repo / "Source/a.txt", "one\n")
        self.write(repo / ".gitignore", ".env.local\n")
        self.git("init", "-q", ".", cwd=repo)
        self.git("add", ".", cwd=repo)
        self.git("commit", "-qm", "one", cwd=repo)
        head = self.git("rev-parse", "HEAD", cwd=repo)
        cfg = {**settings(checkout), "cache": {"ddcDir": str(self.tmp / "ddc"), "warmBuildSeed": True}}
        vp.prepare_checkout(repo, checkout, head, env, vp.Clock(1), cfg=cfg)

        calls: list[tuple[str, ...]] = []
        real_git = vp.flow.git

        def spy_git(path: Path, *args: str, **kwargs: Any) -> Any:
            calls.append(args)
            return real_git(path, *args, **kwargs)

        with mock.patch.object(vp.flow, "git", side_effect=spy_git):
            vp.prepare_checkout(repo, checkout, head, env, vp.Clock(1), cfg=cfg)
        self.assertFalse(any(args and args[0] in ("checkout", "clean") for args in calls), calls)

    def test_seed_warm_caches_and_shared_ddc_wiring(self) -> None:
        mirror = self.tmp / "mirror"
        self.write(mirror / "Binaries/Win64/UnrealEditor.modules", '{"Modules": {"MurimCore": "a.dll"}}')
        self.write(mirror / "Intermediate/Build/x.obj", "obj")
        self.write(mirror / "Saved/Crossings/editor_build.json", '{"sourceSha256": "1"}')
        self.write(mirror / "Saved/Crossings/inspected.txt", '{"mapSha256": "1"}')
        ddc_dir = self.tmp / "shared-ddc"
        env_file = self.write(self.tmp / "src.env", f"UE_ROOT=x\nTWOM_WIN_MIRROR_DIR={mirror.as_posix()}\n")

        fresh = self.tmp / "fresh-checkout"
        fresh.mkdir()
        self.assertFalse(vp.seed_warm_caches(self.tmp, fresh, env_file, enabled=False))
        self.assertTrue(vp.seed_warm_caches(self.tmp, fresh, env_file, enabled=True))
        self.assertTrue((fresh / "Binaries/Win64/UnrealEditor.modules").is_file())
        self.assertFalse((fresh / "Intermediate/Build/x.obj").exists(), "Intermediate/ is checkout-path-specific and must not be copied")
        self.assertTrue((fresh / "Saved/Crossings/editor_build.json").is_file())
        self.assertTrue((fresh / "Saved/Crossings/inspected.txt").is_file())
        self.assertFalse(vp.seed_warm_caches(self.tmp, fresh, env_file, enabled=True))

        cfg = {**settings(fresh), "cache": {"ddcDir": str(ddc_dir), "warmBuildSeed": True}}
        resolved = vp.ensure_shared_ddc(cfg, fresh, env_file)
        self.assertEqual(resolved, ddc_dir)
        self.assertTrue(ddc_dir.is_dir())
        self.assertEqual(vp.read_env(fresh / ".env.local").get("TWOM_UE_DDC_DIR"), ddc_dir.as_posix())
        self.assertNotIn("TWOM_UE_DDC_DIR", env_file.read_text(encoding="utf-8"))

        # A cache path set on the host wins over .env.local, so this check runs without one.
        host_env = {key: value for key, value in os.environ.items() if key.upper() != "UE-LOCALDATACACHEPATH"}
        with mock.patch.dict(os.environ, host_env, clear=True):
            code, out = vp.run_logged(
                [sys.executable, "-c", "import os; print(os.environ.get('UE-LocalDataCachePath', ''))"],
                fresh, self.tmp / "ddc.log", vp.Clock(1),
            )
        self.assertEqual(code, 0)
        self.assertEqual(Path(out.strip()), ddc_dir)


class AuditTests(TempCase):
    def setUp(self) -> None:
        super().setUp()
        self.picture = str(self.write(self.tmp / "p.png", "x"))
        captures = [{"file": self.picture, "view": "tower", "condition": "noon"}]
        self.write(self.tmp / "playtest-before.json", json.dumps({"status": "played", "captures": captures}))
        self.write(self.tmp / "context.json", json.dumps({"repo": str(self.checkout)}))
        self.good = {"check": "floating-object", "severity": "MEDIUM", "location": "Source/MurimGame/Private/Foo.cpp:1",
                     "message": "A crate floats a hand above the quay.", "fix": "Lower the crate to the ground.", "evidence": [self.picture]}

    def submit(self, *findings: Any, pictures: Any = None, summary: str = "Looked at everything there was.") -> dict[str, Any]:
        report = {"summary": summary, "pictures": [self.picture] if pictures is None else pictures, "findings": list(findings)}
        target = vp.submit_audit(self.tmp, self.write(self.tmp / "draft.json", json.dumps(report)))
        saved: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
        return saved

    def test_a_report_before_the_game_was_played_is_refused(self) -> None:
        (self.tmp / "playtest-before.json").unlink()
        with self.assertRaisesRegex(ValueError, "still being played"):
            self.submit(pictures=[])

    def test_a_good_report_is_saved_in_the_shared_shape(self) -> None:
        saved = self.submit(self.good, {**self.good, "location": "", "owner": True})
        self.assertEqual(saved["findings"][0]["gate"], "art-audit")
        self.assertEqual(saved["findings"][0]["paths"], ["Source/MurimGame/Private/Foo.cpp"])
        self.assertNotIn("owner", saved["findings"][0])
        self.assertTrue(saved["findings"][1]["owner"])

    def test_every_problem_is_listed_at_once(self) -> None:
        with self.assertRaises(ValueError) as caught:
            self.submit({**self.good, "severity": "BAD", "evidence": ["p.png"], "location": "../x"}, {**self.good, "message": "x", "evidence": []},
                        {**self.good, "location": "Source/none.cpp"}, "text", pictures=[], summary="")
        told = str(caught.exception)
        for part in ("summary", "not opened 1 pictures", "findings[0]: `severity`", "findings[0]: `location`", "findings[0]: `evidence`",
                     "findings[1]: `message`", "findings[1]: `evidence`", "findings[2]: `location`", "findings[3]: must be"):
            self.assertIn(part, told)
        self.assertFalse((self.tmp / "art-audit.json").exists())

    def test_text_that_is_no_report_is_refused(self) -> None:
        for text in ("{", "[]", '{"findings": 1}'):
            with self.assertRaises(ValueError):
                vp.submit_audit(self.tmp, self.write(self.tmp / "draft.json", text))

    def test_the_brief_holds_the_role_and_every_command(self) -> None:
        self.write(self.tmp / "trusted/roles/a.md", "# Role: Art Auditor\n")
        context = {"runId": "r", "baseSha": SHA, "headSha": "b" * 40, "trustedSha": SHA, "trustedRoot": str(self.tmp / "trusted"),
                   "repo": str(self.checkout), "runDir": str(self.tmp), "commits": ["aaaaaaaa x"], "script": "S.py", "config": "C.json",
                   "changedFiles": ["ArtSource/a.png", "Source/b.cpp"]}
        entry = vp.write_auditor_brief(settings(self.checkout), self.tmp, context)
        self.assertEqual(entry["target"], {"providerInstanceId": "codex", "model": "m", "options": {"reasoningEffort": "high"}})
        self.assertEqual(entry["fallback"]["providerInstanceId"], "claudeAgent")
        brief = (self.tmp / "brief-art-auditor.md").read_text(encoding="utf-8")
        for part in ("# Role: Art Auditor", "--stage playtest", " look ", "--stage art-audit"):
            self.assertIn(part, brief)
        self.assertIn("brief-art-auditor.md", entry["task"])
        self.assertEqual((self.tmp / "changed-art.txt").read_text(encoding="utf-8"), "ArtSource/a.png\n")

    def test_a_closer_look_needs_a_game_that_was_played(self) -> None:
        self.write(self.tmp / "playtest-before.json", json.dumps({"status": "broken"}))
        errors = io.StringIO()
        config = self.write(self.tmp / "c.json", json.dumps(settings(self.checkout)))
        with contextlib.redirect_stderr(errors):
            code = vp.main(["--config", str(config), "look", "--run-dir", str(self.tmp), "--views", "tower"])
        self.assertEqual(code, 2)
        self.assertIn("not played", errors.getvalue())

    def test_skipped_playtest_is_accepted_by_submit_audit(self) -> None:
        self.write(self.tmp / "playtest-before.json", json.dumps({"status": "skipped", "captures": []}))
        saved = self.submit(pictures=[], summary="Reviewed all changed source art previews; no live game files changed.")
        self.assertEqual(saved["pictures"], [])
        self.assertEqual(saved["findings"], [])

    def test_brief_includes_scope_and_timeout_notice(self) -> None:
        self.write(self.tmp / "trusted/roles/a.md", "# Role: Art Auditor\n")
        cfg = {**settings(self.checkout), "timeouts": {"artAuditMinutes": 5}}
        context = {
            "runId": "r", "baseSha": SHA, "headSha": "b" * 40, "trustedSha": SHA, "trustedRoot": str(self.tmp / "trusted"),
            "repo": str(self.checkout), "runDir": str(self.tmp), "commits": ["aaaaaaaa x"], "script": "S.py", "config": "C.json",
            "changedFiles": ["ArtSource/a.png", "Staging/Crossings/Placements/dressing_D1.json"],
        }
        vp.write_auditor_brief(cfg, self.tmp, context)
        brief = (self.tmp / "brief-art-auditor.md").read_text(encoding="utf-8")
        self.assertIn("Diff scope:", brief)
        self.assertIn("within 5 minutes", brief)
        self.assertIn("immediately while the playtest runs", brief)
        self.assertIn("`skipped`", brief)

    def test_background_launch_flags_and_nosplash_walk(self) -> None:
        import os

        if os.name == "nt":
            self.assertEqual(
                vp._windows_background_kwargs(),
                {"creationflags": subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW},
            )
            with mock.patch.object(vp.subprocess, "Popen") as popen:
                popen.return_value.wait.return_value = 0
                code, _ = vp.run_logged(["echo"], self.tmp, self.tmp / "run.log", vp.Clock(1))
            self.assertEqual(code, 0)
            self.assertEqual(
                popen.call_args.kwargs["creationflags"],
                subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW,
            )
        else:
            self.assertEqual(vp._windows_background_kwargs(), {})

        self.write(self.checkout / "Content/Data/HeroMovement.json", json.dumps(HERO))
        self.write(self.checkout / "Content/Data/HeroCamera.json", json.dumps(CAMERA))
        seen_args: list[list[str]] = []

        def fake_launch(_game: Any, _name: str, command: list[str], _log: str) -> tuple[str, list[dict[str, Any]]]:
            seen_args.append(json.loads(command[command.index("-c") + 2]))
            return DONE, []

        with (
            mock.patch.object(vp, "launch", side_effect=fake_launch),
            mock.patch.object(vp, "_collect_walk", return_value=([], [], {})),
        ):
            vp.play_walk(self.game)
        self.assertEqual(len(seen_args), 1)
        self.assertIn("-RenderOffscreen", seen_args[0])
        self.assertIn("-MurimNoCursorWarp", seen_args[0])
        self.assertIn("-nosplash", seen_args[0])


if __name__ == "__main__":
    unittest.main()
