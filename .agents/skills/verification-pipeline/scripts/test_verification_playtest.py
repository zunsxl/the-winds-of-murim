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
)
WAIT_READY_FAIL = "LogMurimGame: Warning: Playtest assertion failed: wait_ready (At the wait limit: shaders 1)\n"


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
        log, once = self.launch((0, "", BOOT + vp.SCRIPT_PASS))
        self.assertIn(vp.SCRIPT_PASS, log)
        self.assertEqual(once, [])
        log_fail, once_fail = self.launch((1, "", BOOT + vp.SCRIPT_FAIL))
        self.assertIn(vp.SCRIPT_FAIL, log_fail)
        self.assertEqual(once_fail, [])
        # run.py returns 1 with exit=0 when ERROR_MARKS fired (reported via log_findings, not a teardown crash).
        atmo_log = BOOT + "LogMurimGame: Warning: City atmosphere rejected\n" + vp.SCRIPT_PASS
        log_err, once_err = self.launch((1, "[SJX] FAILED exit=0 errors=1 finished=True", atmo_log))
        self.assertEqual(once_err, [])
        self.assertEqual([f["check"] for f in vp.log_findings(log_err, self.checkout)], ["PT-ATMOSPHERE"])

    def test_nonzero_teardown_exit_and_runner_traceback_raise_broken_commit(self) -> None:
        with self.assertRaises(vp.BrokenCommit) as caught:
            self.launch((3, "", DONE), (3, "", DONE))
        self.assertIn("exited with code 3", str(caught.exception))
        # Even when capture.py allows exit=1 for refused stills, a non-zero UE exit code must fail closed.
        self.fake_runs(
            (1, "[SJX] FAILED exit=3 errors=0 finished=True", DONE),
            (1, "[SJX] FAILED exit=3 errors=0 finished=True", DONE),
        )
        with self.assertRaises(vp.BrokenCommit) as caught_ue:
            vp.launch(self.game, "stills", ["x"], "walk.log", allow_capture_exit=True)
        self.assertIn("Unreal exited with code 3", str(caught_ue.exception))
        # Unhandled Python traceback in capture runner must fail immediately instead of passing on stale logs.
        tb = "Traceback (most recent call last):\n  File \"capture.py\", line 1\nRuntimeError: boom\n"
        self.fake_runs((1, tb, DONE), (1, tb, DONE))
        with self.assertRaises(vp.BrokenCommit) as caught_tb:
            vp.launch(self.game, "stills", ["x"], "walk.log", allow_capture_exit=True)
        self.assertEqual([f["check"] for f in caught_tb.exception.findings], ["PT-CAPTURE"])

    def test_launch_reads_actual_batch_json_and_summary_mismatch_and_rotates_run_id_on_retry(self) -> None:
        def write_batch_run(scripts: list[str], log_text: str) -> tuple[list[str], int]:
            seen_run_ids: list[str] = []
            retries = 0

            def run(_name: str, command: list[str]) -> tuple[int, str]:
                seen_run_ids.append(command[-1])
                self.write(self.checkout / "Saved/Crossings/scripts/batch.json", json.dumps({"scripts": scripts}))
                self.write(self.checkout / vp.GAME_LOGS / "walk.log", log_text)
                return 0, ""

            def before_retry() -> None:
                nonlocal retries
                retries += 1

            with mock.patch.object(self.game, "run", run):
                vp.launch(
                    self.game, "walk-and-stills", ["cmd", "init"], "walk.log",
                    cmd_for_run_id=lambda rid: ["cmd", rid],
                    before_retry=before_retry,
                )
            return seen_run_ids, retries

        # Exact 2-script batch in batch.json passes when 2 scripts finish and summary matches (2/2).
        rids, retries = write_batch_run(["a.json", "b.json"], DONE + DONE + "Playtest batch finished: PASS (2/2)\n")
        self.assertEqual((len(rids), retries), (1, 0))
        self.assertEqual(self.game.last_run_id, rids[0])

        # Short batch (batch.json lists 3, only 2 finished) fails closed and rotates run_id + calls before_retry on attempt 2.
        seen_rids: list[str] = []
        cleaned = 0

        def short_run(_name: str, command: list[str]) -> tuple[int, str]:
            seen_rids.append(command[-1])
            self.write(self.checkout / "Saved/Crossings/scripts/batch.json", json.dumps({"scripts": ["a.json", "b.json", "c.json"]}))
            self.write(self.checkout / vp.GAME_LOGS / "walk.log", DONE + DONE + "Playtest batch finished: FAIL (2/3)\n")
            return 1, ""

        def on_retry() -> None:
            nonlocal cleaned
            cleaned += 1

        with mock.patch.object(self.game, "run", short_run), self.assertRaises(vp.BrokenCommit) as caught:
            vp.launch(
                self.game, "walk-and-stills", ["cmd", "init"], "walk.log",
                cmd_for_run_id=lambda rid: ["cmd", rid],
                before_retry=on_retry,
            )
        self.assertEqual(len(seen_rids), 2)
        self.assertNotEqual(seen_rids[0], seen_rids[1], "retry attempt must allocate a fresh run_id")
        self.assertEqual(cleaned, 1, "retry attempt must invoke before_retry cleanup")
        self.assertIn("2/3", str(caught.exception))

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

    def test_unfinished_shaders_repeat_the_launch_and_never_mask_final_wait_ready_failure(self) -> None:
        log, once = self.launch((1, "", BOOT + NOISE + WAIT_READY_FAIL + vp.SCRIPT_FAIL), (0, "", DONE))
        self.assertEqual((self.names, once), (["walk", "walk"], []))
        self.assertIn(vp.SCRIPT_PASS, log)
        # If wait_ready still fails on attempt 2, log_findings MUST report PT-READY (never silently pass).
        log2, _ = self.launch(
            (1, "", BOOT + WAIT_READY_FAIL + vp.SCRIPT_FAIL),
            (1, "", BOOT + WAIT_READY_FAIL + vp.SCRIPT_FAIL),
        )
        self.assertEqual([f["check"] for f in vp.log_findings(log2, self.checkout)], ["PT-READY"])

    def test_incomplete_batch_raises_broken_commit(self) -> None:
        # Multi-script batch expects 2 finished scripts; only 1 finished must NOT false-pass!
        self.fake_runs((1, "", DONE), (1, "", DONE))
        with self.assertRaises(vp.BrokenCommit) as caught:
            vp.launch(self.game, "walk-and-stills", ["x"], "walk.log", expected_scripts=2)
        self.assertIn("Only 1 of 2", str(caught.exception))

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


def _good_walk_records(walk: vp.Walk, **changes: Any) -> list[dict[str, Any]]:
    """Build synthetic sidecar records matching every scenario contract in the expanded walk."""
    rows = []
    for idx, shot in enumerate(walk.shots):
        checks = shot.get("checks") or {}
        name = shot["name"]
        z_cm = 200.0
        grounded = True
        speed = 380.0
        walk_toggled = bool(checks.get("expectWalkToggled", False))
        side_offset = -75.0 if checks.get("shoulder") == "left" else 75.0
        shoulder_dist = 250.0 if checks.get("expectRoomCamera") else 350.0
        if checks.get("expectAirborne"):
            z_cm = 248.0
            grounded = False
            speed = 140.0
        elif checks.get("expectLanded"):
            speed = 140.0
        elif checks.get("minSpeed"):
            speed = float(checks["minSpeed"]) + 20.0
        elif checks.get("maxSpeed") is not None:
            speed = 0.0
        role = checks.get("stairRole")
        on_stairs = False
        if role == "base":
            z_cm = 400.0
        elif role == "climb":
            z_cm = 600.0
            on_stairs = True
        elif role == "crown":
            z_cm = 800.0
        elif role == "descent":
            z_cm = 560.0
            on_stairs = True
        x_cm, y_cm = shot["x"], shot["y"]
        if checks.get("expectHome"):
            x_cm, y_cm, z_cm = HERO["startFeetCm"]
        body: dict[str, Any] = {
            "kind": "hero" if checks.get("live", True) else "ghostCamera",
            "xCm": x_cm, "yCm": y_cm, "zCm": z_cm,
            "yawDeg": 179.0 if checks.get("expectPivot") else 0.0,
            "phase": "Pivot" if checks.get("expectPivot") else "Move",
            "speedCmPerSec": speed, "grounded": grounded, "hasBody": True, "rescues": 0,
            "walkToggled": walk_toggled, "onStairs": on_stairs, "stuckEvents": 0,
            "shoulderSideOffsetCm": side_offset,
        }
        if checks.get("live", True):
            body.update(changes)
        meta: dict[str, Any] = {
            "frameId": 100 + idx * 10,
            "sessionState": checks.get("session", "LiveCity"),
            "hudHidden": checks.get("hudHidden", False),
            "missingMaterialCount": 0,
            "actorPose": body,
            "cameraPose": {"fovDeg": 75.0},
            "nearPlaneHitDistanceCm": 300.0,
            "shoulderDistanceCm": shoulder_dist,
            "weather": {"state": checks.get("expectWeather", "Clear")},
            "sheltered": bool(checks.get("expectSheltered", False)),
            "openDoors": [{"id": checks["expectOpenDoor"], "open": 1, "moving": False}] if checks.get("expectOpenDoor") else [],
        }
        rows.append({**shot, "file": name, "meta": meta})
    return rows


class WalkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.walk = vp.walk_steps(HERO, CAMERA, "epic")

    def records(self, **changes: Any) -> list[dict[str, Any]]:
        """What the game would record if Hua Yan completed every scenario in the expanded walk cleanly."""
        return _good_walk_records(self.walk, **changes)

    def test_the_script_only_uses_steps_that_the_hook_knows(self) -> None:
        hook = (REPO / vp.HOOK_CPP).read_text(encoding="utf-8")
        for step in self.walk.steps:
            self.assertIn(f'TEXT("{step["op"]}")', hook)

    def test_she_uses_every_gameplay_mechanic_and_stays_within_frame_budget(self) -> None:
        ops = {step["op"] for step in self.walk.steps}
        for required_op in (
            "audit_materials", "hero_jump", "hero_shoulder_swap", "interact_door", "assert_state",
            "force_weather", "return_home", "open_pause_menu", "open_settings_modal", "open_pass_time",
            "close_pass_time", "assert_session_state", "assert_hero",
        ):
            self.assertIn(required_op, ops)
        keys = [step for step in self.walk.steps if step["op"] == "inject_key" and step["forward"]]
        self.assertTrue({"alt"} & keys[0].keys() and any(key.get("flag") for key in keys))
        self.assertLess(sum(step.get("frames", 0) for step in self.walk.steps), 2400)
        self.assertTrue(all("y" in step for step in self.walk.steps if step["op"] == "inject_look"))

    def test_a_good_walk_has_no_findings(self) -> None:
        start = (HERO["startFeetCm"][0], HERO["startFeetCm"][1])
        measured, findings = vp.judge_walk(self.records(), start_feet_cm=start)
        self.assertEqual(findings, [])
        self.assertGreater(measured["distanceCm"], 12000)
        self.assertFalse(measured["fell"])

    def test_a_hero_against_a_wall_is_stuck(self) -> None:
        _, findings = vp.judge_walk(self.records(xCm=-17700.0, yCm=-3400.0))
        self.assertIn("PT-STUCK", {f["check"] for f in findings})
        self.assertTrue(all(f["severity"] == "HIGH" and f["evidence"] for f in findings if f["check"] == "PT-STUCK"))

    def test_a_fall_is_told_once(self) -> None:
        start = (HERO["startFeetCm"][0], HERO["startFeetCm"][1])
        rows = self.records()
        for row in rows[4:]:
            if (row.get("checks") or {}).get("live", True):
                row["meta"]["actorPose"]["rescues"] = 1
        measured, findings = vp.judge_walk(rows, start_feet_cm=start)
        self.assertEqual([f["check"] for f in findings], ["PT-FALL"])
        self.assertTrue(measured["fell"])

    def test_each_walk_invariant_fails_in_isolation_with_expected_check_and_message(self) -> None:
        start = (HERO["startFeetCm"][0], HERO["startFeetCm"][1])
        self.assertTrue({"PT-FALL", "PT-ASSET"} <= {f["check"] for f in vp.judge_walk(self.records(grounded=False, hasBody=False))[1]})
        rows_cam = self.records()
        rows_cam[2]["meta"]["nearPlaneHitDistanceCm"] = 0
        self.assertEqual([f["check"] for f in vp.judge_walk(rows_cam, start_feet_cm=start)[1]], ["PT-CAMERA"])
        self.assertIn("PT-WALK", {f["check"] for f in vp.judge_walk(self.records(kind="ghostCamera"), start_feet_cm=start)[1]})

        def mutate_and_judge(mutator: Any) -> list[dict[str, Any]]:
            rows = self.records()
            by_name = {r["name"]: r for r in rows}
            mutator(by_name)
            _, found = vp.judge_walk(rows, start_feet_cm=start)
            return found

        cases: list[tuple[str, Any, str, str]] = [
            ("wrong title session", lambda m: m["01-title"]["meta"].__setitem__("sessionState", "LiveCity"), "PT-UI", "sessionState 'TitleScreen'"),
            ("missing sessionState", lambda m: m["01-title"]["meta"].pop("sessionState"), "PT-UI", "sessionState 'TitleScreen'"),
            ("wrong hudHidden", lambda m: m["02-start"]["meta"].__setitem__("hudHidden", True), "PT-UI", "hudHidden=False"),
            ("missing hudHidden", lambda m: m["02-start"]["meta"].pop("hudHidden"), "PT-UI", "hudHidden=False"),
            ("nonzero missingMaterialCount", lambda m: m["02-start"]["meta"].__setitem__("missingMaterialCount", 3), "PT-MATERIAL", "missingMaterialCount=3"),
            ("unaudited missingMaterialCount -1", lambda m: m["02-start"]["meta"].__setitem__("missingMaterialCount", -1), "PT-MATERIAL", "missingMaterialCount=-1"),
            ("missing missingMaterialCount", lambda m: m["02-start"]["meta"].pop("missingMaterialCount"), "PT-MATERIAL", "missingMaterialCount=None"),
            ("frozen frameId", lambda m: m["03-walk"]["meta"].__setitem__("frameId", m["02-start"]["meta"]["frameId"]), "PT-FROZEN", "frameId did not advance"),
            ("missing frameId", lambda m: m["03-walk"]["meta"].pop("frameId"), "PT-META", "Missing or non-integer frameId"),
            ("malformed actorPose emits PT-META", lambda m: m["03-walk"]["meta"]["actorPose"].__setitem__("xCm", None), "PT-META", "Malformed or incomplete actorPose"),
            ("jump stayed grounded", lambda m: m["04-jump"]["meta"]["actorPose"].__setitem__("grounded", True), "PT-JUMP", "did not lift Hua Yan airborne"),
            ("failed to land", lambda m: m["05-land"]["meta"]["actorPose"].__setitem__("grounded", False), "PT-JUMP", "did not land cleanly"),
            ("walk toggle lost", lambda m: m["05-land"]["meta"]["actorPose"].__setitem__("walkToggled", False), "PT-WALK", "Walk toggle state mismatch"),
            ("walk toggle missing", lambda m: m["05-land"]["meta"]["actorPose"].pop("walkToggled"), "PT-WALK", "Walk toggle state mismatch"),
            ("sprint too slow", lambda m: m["09-sprint"]["meta"]["actorPose"].__setitem__("speedCmPerSec", 100.0), "PT-WALK", "moved too slowly"),
            ("fov drifted", lambda m: m["09-sprint"]["meta"]["cameraPose"].__setitem__("fovDeg", 85.0), "PT-CAMERA", "Camera FOV missing or drifted"),
            ("fov missing", lambda m: m["09-sprint"]["meta"]["cameraPose"].pop("fovDeg"), "PT-CAMERA", "Camera FOV missing or drifted"),
            ("right shoulder wrong side", lambda m: m["09-sprint"]["meta"]["actorPose"].__setitem__("shoulderSideOffsetCm", -75.0), "PT-CAMERA", "Expected right-shoulder offset"),
            ("left shoulder swap failed", lambda m: m["10-shoulder"]["meta"]["actorPose"].__setitem__("shoulderSideOffsetCm", 75.0), "PT-CAMERA", "Shoulder swap (Q)"),
            ("shoulder offset missing", lambda m: m["10-shoulder"]["meta"]["actorPose"].pop("shoulderSideOffsetCm"), "PT-CAMERA", "Missing or non-finite shoulderSideOffsetCm"),
            ("180 pivot did not trigger", lambda m: m["11-pivot"]["meta"]["actorPose"].update({"phase": "Move", "yawDeg": 5.0}), "PT-WALK", "180-degree sprint reversal"),
            ("180 pivot missing yaw", lambda m: m["11-pivot"]["meta"]["actorPose"].pop("yawDeg"), "PT-WALK", "Missing hero yaw or movement phase"),
            ("failed to stop", lambda m: m["12-stand"]["meta"]["actorPose"].__setitem__("speedCmPerSec", 200.0), "PT-WALK", "failed to stop"),
            ("weather stayed Clear", lambda m: m["15-rain-outside"]["meta"]["weather"].__setitem__("state", "Clear"), "PT-LIGHTING", "Live weather state"),
            ("weather missing", lambda m: m["15-rain-outside"]["meta"].pop("weather"), "PT-LIGHTING", "Live weather state"),
            ("interior not sheltered", lambda m: m["16-interior"]["meta"].__setitem__("sheltered", False), "PT-SHELTER", "Expected sheltered=True"),
            ("interior shelter missing", lambda m: m["16-interior"]["meta"].pop("sheltered"), "PT-SHELTER", "Expected sheltered=True"),
            ("door not open", lambda m: m["16-interior"]["meta"].__setitem__("openDoors", []), "PT-DOOR", "not confirmed fully open"),
            ("room camera did not pull in", lambda m: m["16-interior"]["meta"].__setitem__("shoulderDistanceCm", 420.0), "PT-CAMERA", "Room camera did not pull in"),
            ("room camera distance missing", lambda m: m["16-interior"]["meta"].pop("shoulderDistanceCm"), "PT-CAMERA", "Room camera did not pull in"),
            ("bridge climb too small", lambda m: m["19-bridge-crown"]["meta"]["actorPose"].__setitem__("zCm", 450.0), "PT-STAIRS", "gained only"),
            ("bridge descent too small", lambda m: m["20-stairs-down"]["meta"]["actorPose"].__setitem__("zCm", 790.0), "PT-STAIRS", "descended only"),
            ("never reported onStairs", lambda m: (m["18-stairs-up"]["meta"]["actorPose"].__setitem__("onStairs", False), m["20-stairs-down"]["meta"]["actorPose"].__setitem__("onStairs", False)), "PT-STAIRS", "never reported onStairs=true"),
            ("return_home wrong place", lambda m: m["21-home"]["meta"]["actorPose"].__setitem__("xCm", -5000.0), "PT-HOME", "return_home left Hua Yan"),
            ("did not resume after modals", lambda m: (m["25-resumed"]["meta"]["actorPose"].__setitem__("xCm", HERO["startFeetCm"][0]), m["25-resumed"]["meta"]["actorPose"].__setitem__("yCm", HERO["startFeetCm"][1])), "PT-RESUME", "after closing Pause/Settings/PassTime"),
        ]
        for label, mutator, expected_check, expected_msg in cases:
            with self.subTest(case=label):
                found = mutate_and_judge(mutator)
                matching = [f for f in found if f["check"] == expected_check and expected_msg in f["message"]]
                self.assertTrue(matching, f"Expected ({expected_check}, {expected_msg!r}) in {found}")

        # Cumulative stuckEvents must report once per increment, not flood every subsequent shot.
        stuck_rows = self.records()
        for row in stuck_rows[10:]:
            if (row.get("checks") or {}).get("live", True):
                row["meta"]["actorPose"]["stuckEvents"] = 2
        _, stuck_findings = vp.judge_walk(stuck_rows, start_feet_cm=start)
        self.assertEqual([f["check"] for f in stuck_findings], ["PT-STUCK"])
        self.assertIn("2 new stuck event(s)", stuck_findings[0]["message"])

        # Missing both 21-home and start_feet_cm must fail closed on 25-resumed (PT-RESUME).
        rows_no_anchor = [r for r in self.records() if r["name"] != "21-home"]
        _, no_anchor_findings = vp.judge_walk(rows_no_anchor, start_feet_cm=None)
        self.assertTrue(any(f["check"] == "PT-RESUME" for f in no_anchor_findings))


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
        global_visual = vp.scope_mod.analyze_diff_scope(["Content/Data/Crossings/Atmosphere.json"])
        low_parity = vp.scope_mod.analyze_diff_scope(["Source/MurimGame/Private/Core/MurimUserSettings.cpp"])
        st = vp.playtest_cfg(cfg)
        self.assertEqual(vp._playtest_timeout(cfg, st, False, light), 10.0)
        self.assertEqual(vp._playtest_timeout(cfg, st, True, light), 8.0)
        self.assertEqual(vp._playtest_timeout(cfg, st, False, heavy), 20.0)
        self.assertEqual(vp._playtest_timeout(cfg, st, True, heavy), 16.0)
        self.assertEqual(vp._playtest_timeout(cfg, st, False, global_visual), 20.0)
        self.assertEqual(vp._playtest_timeout(cfg, st, False, low_parity), 20.0)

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
    def _valid_still_meta(self, preset: str = "epic", run_id: str | None = None, cond: str = "noon", **overrides: Any) -> dict[str, Any]:
        label, w, h = vp.PRESETS[preset]
        occlusion = dict(zip(vp.visual_checks.OCCLUSION_KEYS, vp.visual_checks.OCCLUSION_EXPECTED[label]))
        game: dict[str, Any] = {
            "captureMethod": "offscreenViewport", "observedBackbufferWidth": w, "observedBackbufferHeight": h,
            "effectivePreset": label, "scalabilityLevel": 3 if preset == "epic" else 0,
            "renderScalePct": 100, "activeUpscalerRenderer": "TSR", "occlusion": occlusion,
            "lensBlocked": False, "ev100": 9.5 if cond != "night" else 3.2,
            "sunSimDeg": 55.0 if cond == "noon" else (-22.0 if cond == "night" else 15.0),
            "lampWeight": 1.0 if cond == "night" else 0.0,
            "wetness": 0.85 if cond == "rain" else 0.0,
            "weather": {"state": "Rain" if cond == "rain" else "Clear"},
        }
        if run_id:
            game["runId"] = run_id
        game.update(overrides)
        return {"game": game}

    def test_empty_sidecar_is_never_bypassed_and_unexplained_capture_exit_fails_closed(self) -> None:
        _, findings = self.take("", ["crossings/epic/tower__noon.png", "crossings/epic/shrine__noon.png"], meta={})
        self.assertEqual([f["check"] for f in findings], ["PT-META", "PT-META"])

        def fail_exit_launch(game: vp.Game, name: str, command: list[str], log_name: str, **_kw: Any) -> tuple[str, list[dict[str, Any]]]:
            game.last_exit_code = 2
            for path in ("crossings/epic/tower__noon.png", "crossings/epic/shrine__noon.png"):
                self.write(self.checkout / vp.SHOTS / path, "png")
                self.write((self.checkout / vp.SHOTS / path).with_suffix(".json"), json.dumps(self._valid_still_meta()))
            return DONE, []

        with mock.patch.object(vp, "launch", fail_exit_launch), mock.patch.object(vp, "picture_findings", return_value=[]):
            _, exit_findings = vp.take_stills(self.game, ["tower", "shrine"], ["noon"])
        self.assertEqual([f["check"] for f in exit_findings], ["PT-CAPTURE"])
        self.assertIn("exited with code 2", exit_findings[0]["message"])

    def take(self, output: str, pictures: list[str], *, meta: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        def launch(game: vp.Game, name: str, command: list[str], log_name: str, **_kw: Any) -> tuple[str, list[dict[str, Any]]]:
            self.write(game.out / "logs" / f"{name}.log", output)
            for path in pictures:
                self.write(self.checkout / vp.SHOTS / path, "png")
                payload = self._valid_still_meta() if meta is None else meta
                self.write((self.checkout / vp.SHOTS / path).with_suffix(".json" if "/" in path else ".meta.json"), json.dumps(payload))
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

    def test_unpromoted_raw_fallback_without_refused_message_is_never_silent_pass(self) -> None:
        captures, findings = self.take("", ["XC-epic-tower__noon.png", "crossings/epic/shrine__noon.png"])
        self.assertEqual(len(captures), 2)
        self.assertEqual([f["check"] for f in findings], ["PT-CAPTURE"])
        self.assertIn("did not validate or promote", findings[0]["message"])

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
        shots = [
            {"file": str(self.tmp / "good.png"), "view": "v", "condition": "noon", "preset": "epic"},
            {"file": str(self.tmp / "good.png"), "view": "v", "condition": "rain", "preset": "epic"},
            {"file": str(self.tmp / "good.png"), "view": "v", "condition": "noon", "preset": "low"},
        ]
        sheets = vp.contact_sheets(shots, self.tmp / "sheets")
        self.assertEqual(len(sheets), 3)
        self.assertTrue(any(s.endswith("sheet-low-noon.jpg") for s in sheets))

    def test_extra_lighting_and_low_parity_planners(self) -> None:
        cfg = vp.playtest_cfg(settings(
            self.checkout,
            lightingViews=["tower", "shrine", "missing-view"],
            lightingConditions=["dawn", "night"],
            rotatingConditions=["snow", "mist"],
            lowParityViews=["tower", "missing-view"],
            lowParityConditions=["noon", "rain"],
        ))
        scope = {"extraLightingConditions": ["dawn", "night"], "needsLowPreset": True}
        plan0 = vp.pick_extra_lighting_plan(cfg, ViewTests.known, day=0, quick=False, scope=scope)
        plan1 = vp.pick_extra_lighting_plan(cfg, ViewTests.known, day=1, quick=False, scope=scope)
        self.assertEqual(plan0, [{"views": ["tower", "shrine"], "conditions": ["dawn", "night", "snow"]}])
        self.assertEqual(plan1, [{"views": ["tower", "shrine"], "conditions": ["dawn", "night", "mist"]}])
        self.assertEqual(vp.pick_extra_lighting_plan(cfg, ViewTests.known, day=0, quick=True, scope=scope), [])
        self.assertEqual(vp.pick_low_parity_plan(cfg, ViewTests.known, quick=False, scope=scope), (["tower"], ["noon", "rain"]))
        self.assertEqual(vp.pick_low_parity_plan(cfg, ViewTests.known, quick=True, scope=scope), ([], []))

    def test_play_walk_and_stills_runs_single_batch_launch_with_extra_plan_and_run_id(self) -> None:
        self.write(self.checkout / "Content/Data/HeroMovement.json", json.dumps(HERO))
        self.write(self.checkout / "Content/Data/HeroCamera.json", json.dumps(CAMERA))
        self.write(self.checkout / vp.ENGINE / "capture.py", "--prepend-script --extra-plan --run-id\n")
        launched: list[tuple[str, list[str], str]] = []
        walk = vp.walk_steps(HERO, CAMERA, "epic")
        walk_rows = {r["name"]: r["meta"] for r in _good_walk_records(walk)}

        def fake_launch(game: vp.Game, name: str, command: list[str], log_name: str, **_kw: Any) -> tuple[str, list[dict[str, Any]]]:
            launched.append((name, command, log_name))
            run_id = command[command.index("--run-id") + 1]
            self.write(game.out / "logs" / f"{name}.log", "XC-epic-shrine__noon.png: clear lens not confirmed\n")
            for shot in walk.shots:
                self.write(self.checkout / vp.SHOTS / f"XC-walk-{shot['name']}.png", "png")
                meta = {**self._valid_still_meta("epic", run_id)["game"], **walk_rows[shot["name"]]}
                self.write(self.checkout / vp.SHOTS / f"XC-walk-{shot['name']}.meta.json", json.dumps(meta))
            for rel in ("crossings/epic/tower__noon.png", "crossings/epic/tower__night.png"):
                self.write(self.checkout / vp.SHOTS / rel, "png")
                self.write((self.checkout / vp.SHOTS / rel).with_suffix(".json"), json.dumps(self._valid_still_meta("epic", run_id)))
            self.write(self.checkout / vp.SHOTS / "XC-epic-shrine__noon.png", "png")
            self.write(self.checkout / vp.SHOTS / "XC-epic-shrine__noon.meta.json", json.dumps(self._valid_still_meta("epic", run_id)["game"]))
            return DONE + DONE + DONE, []

        extra = [{"views": ["tower"], "conditions": ["night"]}]
        with mock.patch.object(vp, "launch", fake_launch), mock.patch.object(vp, "picture_findings", return_value=[]):
            captures, findings, measured = vp.play_walk_and_stills(self.game, ["tower", "shrine"], ["noon"], extra_plan=extra)
        self.assertEqual(len(launched), 1)
        self.assertEqual((launched[0][0], launched[0][2]), ("walk-and-stills", "capture-epic.log"))
        self.assertIn("--prepend-script", launched[0][1])
        self.assertIn("--extra-plan", launched[0][1])
        self.assertIn("--run-id", launched[0][1])
        self.assertEqual(len(captures), len(walk.shots) + 3)
        self.assertGreater(measured["distanceCm"], 12000)
        self.assertTrue(any("clear lens not confirmed" in f["message"] for f in findings))

    def test_batch_script_count_check_flags_short_batch_and_low_parity_runs_in_visual_steps(self) -> None:
        self.write(
            self.checkout / "Saved/Crossings/scripts/batch.json",
            json.dumps({"schemaVersion": 1, "scripts": ["a.json", "b.json", "c.json"]}),
        )
        short = vp._batch_script_count_findings(self.checkout, DONE + DONE)
        self.assertEqual([f["check"] for f in short], ["PT-BATCH"])
        self.assertEqual(vp._batch_script_count_findings(self.checkout, DONE * 3 + "Playtest batch finished: PASS (3/3)\n"), [])
        mismatch = vp._batch_script_count_findings(self.checkout, DONE * 3 + "Playtest batch finished: FAIL (2/3)\n")
        self.assertEqual([f["check"] for f in mismatch], ["PT-BATCH"])

        cfg = vp.playtest_cfg(settings(
            self.checkout,
            lowParityViews=["tower"],
            lowParityConditions=["noon"],
        ))
        res: dict[str, Any] = {"captures": [], "findings": [], "walk": {}}
        seen_stills: list[tuple[list[str], list[str], str]] = []

        def fake_stills(_game: Any, views: list[str], conds: list[str], folder: str = "stills") -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
            seen_stills.append((views, conds, folder))
            return [{"file": "x.png", "view": views[0], "condition": conds[0], "preset": "low" if folder == "stills-low" else "epic"}], []

        with (
            mock.patch.object(vp, "list_views", return_value=ViewTests.known),
            mock.patch.object(vp, "inspect_map", return_value=[]),
            mock.patch.object(vp, "take_stills", side_effect=fake_stills),
        ):
            vp._run_visual_steps(
                self.game, cfg, [], False,
                {"needsWalk": False, "needsInspect": False, "needsStills": True,
                 "stillsConditions": ["noon"], "extraLightingConditions": [], "needsLowPreset": True},
                res,
            )
        self.assertEqual(len(seen_stills), 2)
        self.assertEqual(seen_stills[1], (["tower"], ["noon"], "stills-low"))

    @unittest.skipUnless(HAS_PILLOW, "needs Pillow")
    def test_run_visual_steps_runs_cross_frame_findings_end_to_end_and_on_partial_timeout(self) -> None:
        from PIL import Image

        cfg = vp.playtest_cfg(settings(
            self.checkout,
            tourViews=["tower"],
            rotatingViews=0,
            lowParityViews=["tower"],
            lowParityConditions=["noon"],
        ))
        self.write(self.checkout / vp.ENGINE / "capture.py", "--extra-plan --run-id\n")

        def make_gradient(path: Path, shift: int) -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            img = Image.linear_gradient("L").convert("RGB").resize((64, 36))
            px = img.load()
            for y in range(36):
                for x in range(64):
                    r, g, b = px[x, y]
                    px[x, y] = (max(0, min(255, r + shift)), max(0, min(255, g + shift)), max(0, min(255, b + shift)))
            img.save(path)

        # End-to-end: Epic noon + Low noon with EV divergence > 1.5 EV produces PT-PRESET via cross_frame_findings.
        def fake_launch_parity(game: vp.Game, name: str, command: list[str], _log: str, **_kw: Any) -> tuple[str, list[dict[str, Any]]]:
            preset = command[command.index("--preset") + 1]
            rid = command[command.index("--run-id") + 1]
            rel = Path(f"crossings/{preset}/tower__noon.png")
            make_gradient(self.checkout / vp.SHOTS / rel, 0 if preset == "epic" else 5)
            ev = 0.0 if preset == "epic" else -2.5
            self.write((self.checkout / vp.SHOTS / rel).with_suffix(".json"), json.dumps(self._valid_still_meta(preset, rid, "noon", ev100=ev)))
            return DONE, []

        res_parity: dict[str, Any] = {"captures": [], "findings": [], "walk": {}}
        with (
            mock.patch.object(vp, "list_views", return_value=ViewTests.known),
            mock.patch.object(vp, "inspect_map", return_value=[]),
            mock.patch.object(vp, "launch", side_effect=fake_launch_parity),
        ):
            vp._run_visual_steps(
                self.game, cfg, [], False,
                {"needsWalk": False, "needsInspect": False, "needsStills": True,
                 "stillsConditions": ["noon"], "extraLightingConditions": [], "needsLowPreset": True},
                res_parity,
            )
        self.assertTrue(any(f["check"] == "PT-PRESET" and "EV100 diverged" in f["message"] for f in res_parity["findings"]), res_parity["findings"])

        # Partial timeout during Low pass must STILL run cross_frame_findings on already-collected Epic captures (finally block)!
        def fake_launch_partial(game: vp.Game, name: str, command: list[str], _log: str, **_kw: Any) -> tuple[str, list[dict[str, Any]]]:
            preset = command[command.index("--preset") + 1]
            if preset == "low":
                raise vp.TimeUp("low timed out")
            rid = command[command.index("--run-id") + 1]
            for cond in ("noon", "night"):
                rel = Path(f"crossings/epic/tower__{cond}.png")
                make_gradient(self.checkout / vp.SHOTS / rel, 0)  # identical bytes -> PT-FROZEN + PT-LIGHTING!
                self.write((self.checkout / vp.SHOTS / rel).with_suffix(".json"), json.dumps(self._valid_still_meta("epic", rid, cond)))
            return DONE, []

        res_partial: dict[str, Any] = {"captures": [], "findings": [], "walk": {}}
        with (
            mock.patch.object(vp, "list_views", return_value=ViewTests.known),
            mock.patch.object(vp, "inspect_map", return_value=[]),
            mock.patch.object(vp, "launch", side_effect=fake_launch_partial),
            self.assertRaises(vp.TimeUp),
        ):
            vp._run_visual_steps(
                self.game, cfg, [], False,
                {"needsWalk": False, "needsInspect": False, "needsStills": True,
                 "stillsConditions": ["noon", "night"], "extraLightingConditions": [], "needsLowPreset": True},
                res_partial,
            )
        partial_checks = {f["check"] for f in res_partial["findings"]}
        self.assertIn("PT-FROZEN", partial_checks)
        self.assertIn("PT-LIGHTING", partial_checks)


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

        def fake_launch(_game: Any, _name: str, command: list[str], _log: str, **_kw: Any) -> tuple[str, list[dict[str, Any]]]:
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
