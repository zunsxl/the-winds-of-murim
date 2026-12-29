"""Focused coverage tests for verification_scope, verification_council, verification_playtest, and verification_pipeline."""

from __future__ import annotations

import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
RELEASE_SCRIPTS = SCRIPTS_DIR.parents[1] / "release-pipeline" / "scripts"
REPO_ROOT = SCRIPTS_DIR.parents[3]
for _entry in (SCRIPTS_DIR, RELEASE_SCRIPTS):
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

import release_pipeline_flow as flow  # noqa: E402
import release_pipeline_state as state_mod  # noqa: E402
import verification_council as council  # noqa: E402
import verification_pipeline as night  # noqa: E402
import verification_playtest as vp  # noqa: E402
import verification_scope as scope_mod  # noqa: E402

SHA_A = "a" * 40
SHA_B = "b" * 40
HAS_PILLOW = importlib.util.find_spec("PIL") is not None


def _base_config(root: Path) -> dict[str, Any]:
    cfg = json.loads((REPO_ROOT / ".agents" / "orchestrator.json").read_text(encoding="utf-8"))
    cfg["verificationPipeline"]["dispatch"]["stateFile"] = str(root / "night-state.json")
    cfg["verificationPipeline"].setdefault("cache", {})["gateCacheDir"] = str(root / "gate-cache")
    cfg["verificationPipeline"]["artAudit"]["playtest"]["checkout"] = str(root / "game-checkout")
    return cfg


def _make_pipe(root: Path, *, base: str = "main", remove_cache_dir: bool = False) -> night.Verification:
    cfg = _base_config(root)
    if remove_cache_dir:
        cfg["verificationPipeline"]["cache"].pop("gateCacheDir", None)
    cfg_path = root / "orchestrator.json"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    return night.Verification(cfg_path, base=base)


def _seed_run(pipe: night.Verification, root: Path, *, extra: dict[str, Any] | None = None) -> tuple[Path, dict[str, Any]]:
    run_dir = root / "run-01"
    run_dir.mkdir(parents=True, exist_ok=True)
    repo = root / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    token = "tok1234567890abc"
    now = state_mod.utc_now()
    state_mod.save_state(
        pipe.state_path,
        {
            "schemaVersion": night.STATE_SCHEMA,
            "lease": {
                "token": token,
                "runId": "2026-12-28-tok1",
                "runDir": str(run_dir),
                "base": pipe.base,
                "headSha": SHA_B,
                "threadId": "thr-1",
                "provider": pipe.cfg["coordinator"]["providerInstanceId"],
                "startedAt": state_mod.iso_after(now),
                "expiresAt": state_mod.iso_after(now, minutes=60),
            },
            "last": {},
            "exhausted": {},
            "history": [],
        },
    )
    run: dict[str, Any] = {
        "schemaVersion": night.STATE_SCHEMA,
        "runId": "2026-12-28-tok1",
        "runDir": str(run_dir),
        "token": token,
        "base": pipe.base,
        "baseSha": SHA_A,
        "headSha": SHA_B,
        "trustedSha": SHA_B,
        "startedAt": state_mod.iso_after(now),
        "repo": str(repo),
        "branch": "verification/2026-12-28-tok1",
        "notes": ["Quality gates: 0 finding(s)"],
        "incomplete": [],
        "partial": False,
    }
    if extra:
        run.update(extra)
    night.save_run(run)
    return run_dir, run


def _gate_entry(name: str, decision: str = "PASS", findings: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "gate": name,
        "decision": decision,
        "counts": {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0},
        "blocked_reasons": [],
        "findings": list(findings or []),
    }


class _ReconfigurableBuffer(io.StringIO):
    def reconfigure(self, **_kwargs: Any) -> None:
        return None


def _call_night_cli(argv: list[str]) -> tuple[int, str, str]:
    out, err = _ReconfigurableBuffer(), _ReconfigurableBuffer()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = night.main(argv)
    return rc, out.getvalue(), err.getvalue()


class TestVerificationScopeCoverage(unittest.TestCase):
    def test_scope_edge_branches_and_fallbacks(self) -> None:
        self.assertEqual(scope_mod.normalize_path("././Source\\MurimCore\\Foo.cpp"), "Source/MurimCore/Foo.cpp")
        self.assertFalse(scope_mod._is_shared_core_change("Source/MurimGame/Private/Foo.cpp"))
        self.assertIsNone(scope_mod._cpp_filters_for_path("Source/OtherModule/Foo.cpp"))
        self.assertTrue(scope_mod.is_heavy_cpp_scope(None))
        self.assertTrue(scope_mod.is_heavy_cpp_scope({"needsCppTests": True, "cppTestFilter": ""}))

        world_unknown = scope_mod.analyze_diff_scope(["Source/MurimGame/Private/World/MurimUnmappedWorld.cpp"])
        self.assertEqual(world_unknown["cppTestFilter"], "Murim")

        # stage_timeout_minutes grants fullPlaytestMinutes for global visual and Low-parity scopes.
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            pipe = _make_pipe(root)
            run_dir = root / "timeout-run"
            run_dir.mkdir()
            for changed_files, expected_min in (
                (["Content/Data/Crossings/Atmosphere.json"], 20),
                (["Source/MurimGame/Private/Core/MurimUserSettings.cpp"], 20),
                (["Source/MurimGame/Private/UI/MurimHudBarWidget.cpp"], 10),
            ):
                flow.write_json(run_dir / "context.json", {"scope": scope_mod.analyze_diff_scope(changed_files)})
                self.assertEqual(night.stage_timeout_minutes(pipe, "playtest", run_dir), expected_min)

        hero_extra = scope_mod.analyze_diff_scope(["Content/Data/HeroExtra.json"])
        self.assertEqual(hero_extra["cppTestFilter"], "+".join(scope_mod.HERO_ALL_SUITES))

        npc_char = scope_mod.analyze_diff_scope(["Content/Characters/Shuangjin/SK_Guard.uasset"])
        self.assertEqual(npc_char["cppTestFilter"], "MurimGame.Integration+Murim.Boot+Murim.Crossings")

        sj_tex = scope_mod.analyze_diff_scope(["Content/Shuangjin/Textures/T_Wall.uasset"])
        self.assertEqual(sj_tex["cppTestFilter"], "MurimGame.Crossings+MurimGame.Integration+Murim.Boot+Murim.Crossings")

        no_conds = scope_mod.analyze_diff_scope(
            ["Content/Maps/L_ShuangjinCrossings.umap"], configured_conditions=()
        )
        self.assertEqual(no_conds["stillsConditions"], [])


class TestVerificationCouncilCoverage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.cfg = _base_config(self.tmp)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_stage_timeout_load_range_and_lfs_error(self) -> None:
        self.assertIsNone(council.stage_timeout_minutes({"verificationPipeline": {"timeouts": "bad"}}, "k"))
        self.assertIsNone(council.stage_timeout_minutes({"verificationPipeline": {"timeouts": {"k": True}}}, "k"))
        self.assertIsNone(council.stage_timeout_minutes({"verificationPipeline": {"timeouts": {"k": 0}}}, "k"))
        self.assertEqual(council.stage_timeout_minutes({"verificationPipeline": {"timeouts": {"k": 5}}}, "k"), 5)

        with self.assertRaisesRegex(ValueError, "not been briefed"):
            council.load_range(self.tmp / "unbriefed")

        failed = subprocess.CompletedProcess(["git"], 2, stdout="", stderr="fatal: attr failure")
        with mock.patch.object(council.subprocess, "run", return_value=failed):
            with self.assertRaisesRegex(RuntimeError, "git check-attr failed"):
                council.lfs_paths(self.tmp, ["a.py"])

    def test_diff_block_parsing_batching_and_truncation(self) -> None:
        sample = (
            "diff --git a/old.py b/new.py\nrename from old.py\nrename to new.py\n"
            "diff --git a/del.py b/del.py\n--- a/del.py\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n"
            "diff --git a/mode.py b/mode.py\nold mode 100644\nnew mode 100755\n"
            "diff --git broken header\n@@ -1 +1 @@\n"
        )
        blocks = council.parse_diff_blocks(sample)
        self.assertEqual(sorted(blocks), ["del.py", "mode.py", "new.py"])

        many = [council.Change(f"tools/mod_{i:02d}.py", 5, 1, "", False) for i in range(council.DIFF_BATCH_FILES + 3)]
        batches = council._batched_changes(many)
        self.assertEqual(len(batches), 2)

        def fake_git(_repo: Path, *_args: str, **_kw: Any) -> subprocess.CompletedProcess[str]:
            # mod_00 omitted from blocks (hits `if not patch`), mod_01 oversized while used=0 (hits `continue`),
            # mod_02 fits and pushes used past budget-512, mod_03 triggers batch exhaustion.
            out = (
                "diff --git a/tools/mod_01.py b/tools/mod_01.py\n--- a/tools/mod_01.py\n+++ b/tools/mod_01.py\n"
                "@@ -1 +1 @@\n+" + ("a" * 1100) + "\n"
                "diff --git a/tools/mod_02.py b/tools/mod_02.py\n--- a/tools/mod_02.py\n+++ b/tools/mod_02.py\n"
                "@@ -1 +1 @@\n+" + ("b" * 550) + "\n"
                "diff --git a/tools/mod_03.py b/tools/mod_03.py\n--- a/tools/mod_03.py\n+++ b/tools/mod_03.py\n"
                "@@ -1 +1 @@\n+" + ("c" * 500)
            )
            return subprocess.CompletedProcess(["git"], 0, stdout=out, stderr="")

        with mock.patch.object(council.flow, "git", side_effect=fake_git):
            patches, included, omitted = council._collect_diff_patches(self.tmp, SHA_A, SHA_B, many, patch_budget=1000)
        self.assertEqual(included, ["tools/mod_02.py"])
        self.assertEqual(len(patches), 1)
        self.assertEqual(len(omitted), len(many) - 2)

        self.assertEqual(council._omitted_note(SHA_A, SHA_B, [], 1000, 300), "")
        note = council._omitted_note(SHA_A, SHA_B, many, 1000, 180)
        self.assertIn("... and ", note)

        empty_dest = self.tmp / "empty.patch"
        info = council.write_diff_bundle(self.tmp, SHA_A, SHA_B, [council.Change("a.json", 5, 0, "", False)], empty_dest)
        self.assertIn("No non-binary, non-data code files changed", empty_dest.read_text(encoding="utf-8"))
        self.assertFalse(info["truncated"])

    def test_submission_validation_ballot_snippet_and_seat_state_errors(self) -> None:
        big = self.tmp / "big.json"
        big.write_bytes(b" " * (council.MAX_FILE_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "larger than"):
            council.read_submission(big)

        problems: list[str] = []
        self.assertEqual(council.check_header({"headSha": SHA_A, "findings": "bad"}, SHA_A, "findings", problems), [])
        self.assertTrue(any("must be a list" in p for p in problems))

        files = mock.Mock()
        files.path_problem.return_value = ""
        files.line_problem.return_value = ""
        p2: list[str] = []
        council.check_location({"location": None}, files, "F1", p2)
        council.check_paths({"paths": "not-a-list"}, files, "F1", p2)
        council.check_paths({"paths": [f"f{i}.py" for i in range(council.MAX_PATHS + 1)]}, files, "F1", p2)
        self.assertEqual(len(p2), 3)

        self.assertEqual(council.split_location(""), ("", None))
        f_line = {"location": "a.py:5", "message": "alpha beta", "scenario": "gamma delta", "proof": "eps", "fix": "zeta"}
        f_whole = {**f_line, "location": "a.py"}
        self.assertFalse(council.same_defect(f_line, f_whole))

        btext = council.ballot_text({
            "id": "VC-1", "location": "a.py:1", "paths": ["a.py", "b.py"],
            "message": "m", "severity": "HIGH", "scenario": "s", "proof": "p", "fix": "f",
        })
        self.assertIn("Other files in the fix: `b.py`", btext)

        def fake_show(_repo: Path, _cmd: str, spec: str, **_kw: Any) -> subprocess.CompletedProcess[str]:
            if spec.endswith("empty.py"):
                return subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")
            return subprocess.CompletedProcess(["git"], 0, stdout="line1\nline2\n", stderr="")

        with mock.patch.object(council.flow, "git", side_effect=fake_show):
            empty_snip = council._ballot_snippet(self.tmp, SHA_A, SHA_B, {"id": "VC-1", "location": "empty.py"}, {}, 5)
            whole_snip = council._ballot_snippet(self.tmp, SHA_A, SHA_B, {"id": "VC-2", "location": "full.py"}, {}, 5)
        self.assertIn("File is empty", empty_snip)
        self.assertIn("lines 1-2 of 2", whole_snip)

        vp_probs: list[str] = []
        council.check_vote({"id": "VC-1", "vote": "confirm", "reason": "x" * 25, "fix": "short"}, "V1", vp_probs)
        self.assertTrue(any("`fix`" in p for p in vp_probs))

        with self.assertRaisesRegex(ValueError, "Unknown council stage"):
            council.record_seat_states(self.cfg, self.tmp, "bogus", ["codex"], "failed")
        with self.assertRaisesRegex(ValueError, "Unknown seat status"):
            council.record_seat_states(self.cfg, self.tmp, "votes", ["codex"], "bogus")


class TestVerificationPlaytestCoverage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.checkout = self.tmp / "game"
        self.checkout.mkdir(parents=True)
        self.out = self.tmp / "out"
        self.game = vp.Game(self.checkout, self.out, "epic", vp.Clock(1))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _cfg(self, **overrides: Any) -> dict[str, Any]:
        return {
            "artAudit": {
                "auditor": {
                    "providerInstanceId": "codex",
                    "model": "m",
                    "options": {},
                    "rolePrompt": "roles/missing.md",
                },
                "playtest": {
                    "checkout": str(self.checkout),
                    "preset": "epic",
                    "conditions": ["noon", "rain"],
                    "tourViews": ["tower"],
                    "rotatingViews": 1,
                    "maxViews": 4,
                    "timeoutMinutes": 1,
                    "minFreeGb": 0,
                    **overrides,
                },
            }
        }

    def test_clock_kill_tree_env_and_run_logged_interrupt(self) -> None:
        with self.assertRaises(vp.TimeUp):
            vp.Clock(0).left()

        fake_proc = mock.Mock(pid=9999)
        fake_proc.wait.return_value = 0
        with (
            mock.patch.object(vp.os, "name", "posix"),
            mock.patch.object(vp.os, "killpg", side_effect=ProcessLookupError, create=True) as killpg_mock,
        ):
            vp.kill_tree(fake_proc)
            self.assertEqual(vp._windows_background_kwargs(), {})
        killpg_mock.assert_called_once_with(9999, 9)

        env = vp._ddc_env(self.checkout, extra_env={"CUSTOM_FLAG": "1"})
        self.assertEqual(env["CUSTOM_FLAG"], "1")

        interrupted_proc = mock.Mock(pid=1234)
        interrupted_proc.wait.side_effect = KeyboardInterrupt()
        with (
            mock.patch.object(vp.subprocess, "Popen", return_value=interrupted_proc),
            mock.patch.object(vp, "kill_tree") as kill_mock,
            self.assertRaises(KeyboardInterrupt),
        ):
            vp.run_logged(["echo"], self.tmp, self.tmp / "interrupt.log", vp.Clock(1))
        kill_mock.assert_called_once_with(interrupted_proc)

    def test_checkout_lock_retry_and_require_host_checks(self) -> None:
        attempts = {"n": 0}

        def lock_once_fail(_fd: int) -> None:
            attempts["n"] += 1
            if attempts["n"] == 1:
                raise OSError("busy")

        with (
            mock.patch.object(vp.state_mod, "_lock_fd", side_effect=lock_once_fail),
            mock.patch.object(vp.state_mod, "_unlock_fd"),
            mock.patch.object(vp.time, "sleep") as sleep_mock,
        ):
            with vp.checkout_lock(self.checkout, vp.Clock(1)):
                pass
        sleep_mock.assert_called_once_with(2)

        ue = self.tmp / "ue"
        ue.mkdir()
        env_file = self.tmp / ".env.local"
        env_file.write_text(f"UE_ROOT={ue}\nUE_EDITOR_CMD={ue}\n", encoding="utf-8")
        with (
            mock.patch.object(vp, "main_worktree", return_value=self.tmp),
            mock.patch.dict(sys.modules, {"PIL": None}),
            self.assertRaisesRegex(vp.HostProblem, "Pillow"),
        ):
            vp.require_host(self.tmp, self.checkout, 1)

        low_disk = mock.Mock(free=100)
        ok_disk = mock.Mock(free=50 * 10**9)
        with mock.patch.object(vp, "main_worktree", return_value=self.tmp):
            with mock.patch.object(vp.shutil, "disk_usage", return_value=low_disk), self.assertRaisesRegex(vp.HostProblem, "GB are free"):
                vp.require_host(self.tmp, self.checkout, 10)
            with mock.patch.object(vp.shutil, "disk_usage", return_value=ok_disk):
                self.assertEqual(vp.require_host(self.tmp, self.checkout, 10), env_file)

    def test_prepare_checkout_errors_and_game_helpers(self) -> None:
        (self.checkout / ".git").write_text("gitdir: x\n", encoding="utf-8")
        env_file = self.tmp / "src.env"
        env_file.write_text("UE_ROOT=x\n", encoding="utf-8")

        with (
            mock.patch.object(vp, "git_dir", side_effect=[self.tmp / "g1", self.tmp / "g2"]),
            self.assertRaisesRegex(vp.HostProblem, "another repository"),
        ):
            vp.prepare_checkout(self.tmp, self.checkout, SHA_A, env_file, vp.Clock(1))

        with (
            mock.patch.object(vp, "git_dir", return_value=self.tmp / "same"),
            mock.patch.object(vp.flow, "git", side_effect=subprocess.TimeoutExpired(["git"], 1)),
            self.assertRaises(vp.TimeUp),
        ):
            vp.prepare_checkout(self.tmp, self.checkout, SHA_A, env_file, vp.Clock(1))

        def fake_git_lfs(_cwd: Path, *args: str, **_kw: Any) -> subprocess.CompletedProcess[str]:
            if args[:2] == ("lfs", "ls-files"):
                return subprocess.CompletedProcess(["git"], 0, stdout="deadbeef - Content/Hero/Body.uasset\n", stderr="")
            if args[:1] == ("rev-parse",):
                return subprocess.CompletedProcess(["git"], 0, stdout=str(self.tmp / "gitdir") + "\n", stderr="")
            return subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")

        (self.tmp / "gitdir").mkdir()
        with (
            mock.patch.object(vp, "git_dir", return_value=self.tmp / "same"),
            mock.patch.object(vp, "_checkout_clean_at", return_value=True),
            mock.patch.object(vp.flow, "git", side_effect=fake_git_lfs),
            self.assertRaisesRegex(vp.HostProblem, "Git LFS pointers"),
        ):
            vp.prepare_checkout(self.tmp, self.checkout, SHA_A, env_file, vp.Clock(1))

        with mock.patch.object(vp, "run_logged", return_value=(0, "ok")):
            self.assertEqual(self.game.run("echo", ["cmd"]), (0, "ok"))
        self.assertEqual(self.game.keep_log("missing.log"), "")
        (self.checkout / "Saved/Logs").mkdir(parents=True)
        (self.checkout / "Saved/Logs/game.log").write_text("alive\n", encoding="utf-8")
        self.assertLess(self.game.minutes_silent(), 1.0)

    def test_launch_inspect_list_views_picture_and_walk_edge_cases(self) -> None:
        with self.assertRaisesRegex(vp.HostProblem, "Unreal did not start"):
            vp.judge_launch(self.game, "walk", "no boot line", 1)

        with mock.patch.object(self.game, "run", return_value=(0, "")):
            self.assertEqual(vp.inspect_map(self.game), [])
        with mock.patch.object(self.game, "run", side_effect=[(1, ""), (0, "")]):
            self.assertEqual(vp.inspect_map(self.game), [])
        with (
            mock.patch.object(self.game, "run", side_effect=[(1, ""), (1, "")]),
            mock.patch.object(self.game, "keep_log", return_value="LogInit\nOutOfMemoryException\n"),
            self.assertRaises(vp.HostProblem),
        ):
            vp.inspect_map(self.game)
        with (
            mock.patch.object(self.game, "run", side_effect=[(1, ""), (1, "")]),
            mock.patch.object(self.game, "keep_log", return_value="empty"),
            self.assertRaisesRegex(vp.HostProblem, "did not start for the map inspection"),
        ):
            vp.inspect_map(self.game)
        with (
            mock.patch.object(self.game, "run", side_effect=[(1, ""), (1, "")]),
            mock.patch.object(self.game, "keep_log", return_value="LogInit\nLogPython: Error: bad mesh\n"),
        ):
            findings = vp.inspect_map(self.game)
            self.assertEqual([f["check"] for f in findings], ["PT-MAP"])

        with mock.patch.object(self.game, "run", return_value=(0, '{"walk": ["tower"], "studies": []}')):
            self.assertEqual(vp.list_views(self.game), {"walk": ["tower"], "studies": []})
        with mock.patch.object(self.game, "run", return_value=(1, "syntax error")), self.assertRaises(vp.BrokenCommit):
            vp.list_views(self.game)

        if HAS_PILLOW:
            corrupt = self.tmp / "corrupt.png"
            corrupt.write_bytes(b"not-a-png")
            self.assertEqual(vp.picture_findings(corrupt, "bad")[0]["check"], "PT-PICTURE")

        with self.assertRaises(vp.BrokenCommit):
            vp._prepare_walk(self.game)

        data_dir = self.checkout / "Content/Data"
        data_dir.mkdir(parents=True)
        hero = {"startFeetCm": [-17700.0, -3400.0, 200.0], "startYawDeg": -26.0,
                "walkSpeedCmPerSec": 140.0, "jogSpeedCmPerSec": 380.0, "sprintSpeedCmPerSec": 590.0}
        (data_dir / "HeroMovement.json").write_text(json.dumps(hero), encoding="utf-8")
        (data_dir / "HeroCamera.json").write_text(json.dumps({"mouseDegPerCount": 0.14}), encoding="utf-8")
        stale = self.checkout / vp.SHOTS / "XC-walk-old.png"
        stale.parent.mkdir(parents=True)
        stale.write_text("old", encoding="utf-8")
        walk, _ = vp._prepare_walk(self.game)
        self.assertFalse(stale.exists())
        _, walk_findings, _ = vp._collect_walk(self.game, walk)
        self.assertTrue(any(f["check"] == "PT-PICTURE" for f in walk_findings))

    def test_cfg_visual_steps_play_look_and_audit_guards(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown preset"):
            vp.playtest_cfg(self._cfg(preset="ultra"))
        with self.assertRaisesRegex(ValueError, "Unsuitable label"):
            vp.result_path(self.tmp, "../bad")

        env_file = self.tmp / "host.env"
        env_file.write_text("UE_ROOT=x\n", encoding="utf-8")
        ddc_cfg = {**self._cfg(), "cache": {"ddcDir": str(self.tmp / "ddc")}}
        vp._wire_ddc_env(ddc_cfg, self.checkout, env_file, self.game)
        self.assertIn("UE-LocalDataCachePath", self.game.extra_env)

        # Combined walk+stills falls back to play_walk when inspect_map refuses, and empty conditions fall back.
        cap_py = self.checkout / vp.ENGINE / "capture.py"
        cap_py.parent.mkdir(parents=True)
        cap_py.write_text('parser.add_argument("--prepend-script")\n', encoding="utf-8")
        res_buf: dict[str, Any] = {"captures": [], "findings": [], "walk": {}}
        with (
            mock.patch.object(vp, "list_views", return_value={"walk": ["tower"], "studies": []}),
            mock.patch.object(vp, "inspect_map", return_value=[vp.finding("PT-MAP", "HIGH", "m", "bad", "fix")]),
            mock.patch.object(vp, "play_walk", return_value=([], [], {"steps": []})),
            mock.patch.object(vp, "_can_combine_walk_stills", return_value=True),
        ):
            vp._run_visual_steps(
                self.game, vp.playtest_cfg(self._cfg()), [], False,
                {"needsWalk": True, "needsInspect": True, "needsStills": True, "stillsConditions": []},
                res_buf,
            )
        self.assertEqual([f["check"] for f in res_buf["findings"]], ["PT-MAP"])

        # play_commit dcc queue check + play invalid sha + play rmtree existing out dir.
        dcc_py = self.checkout / "tools/shuangjin/common/dcc.py"
        dcc_py.parent.mkdir(parents=True)
        dcc_py.write_text("# dcc\n", encoding="utf-8")
        run_dir = self.tmp / "run"
        (run_dir / "playtest" / "before").mkdir(parents=True)
        (run_dir / "playtest" / "before" / "stale.txt").write_text("x", encoding="utf-8")
        with (
            mock.patch.object(vp, "require_host", return_value=env_file),
            mock.patch.object(vp, "prepare_checkout"),
            mock.patch.object(vp, "build"),
            mock.patch.object(vp, "_run_visual_steps"),
            mock.patch.object(vp, "engine_tests", return_value=[]),
            mock.patch.object(vp.Game, "run", return_value=(0, "")) as game_run,
        ):
            played = vp.play(ddc_cfg, self.tmp, SHA_A, run_dir, "before", [], quick=False)
        self.assertEqual(played["status"], "played")
        self.assertTrue(any(call.args[0] == "queue" for call in game_run.call_args_list))

        bad_sha = vp.play(ddc_cfg, self.tmp, "not-a-sha", run_dir, "bad", [], quick=False)
        self.assertEqual(bad_sha["status"], "unavailable")
        self.assertIn("full commit hash", bad_sha["reason"])

        # latest_result + look happy path, unknown view, refused map, and cmd_look CLI exit codes.
        self.assertEqual(vp.latest_result(run_dir)["sha"], SHA_A)
        with (
            mock.patch.object(vp, "require_host", return_value=env_file),
            mock.patch.object(vp, "prepare_checkout"),
            mock.patch.object(vp, "build"),
            mock.patch.object(vp, "list_views", return_value={"walk": ["tower"], "studies": []}),
            mock.patch.object(vp, "inspect_map", return_value=[]),
            mock.patch.object(vp, "take_stills", return_value=([{"file": "shot.png"}], [])),
        ):
            self.assertEqual(vp.look(ddc_cfg, run_dir, ["tower"], ["noon"], self.tmp), [{"file": "shot.png"}])

        with (
            mock.patch.object(vp, "require_host", return_value=env_file),
            mock.patch.object(vp, "prepare_checkout"),
            mock.patch.object(vp, "build"),
            mock.patch.object(vp, "list_views", return_value={"walk": ["tower"], "studies": []}),
            self.assertRaisesRegex(ValueError, "Unknown view"),
        ):
            vp.look(ddc_cfg, run_dir, ["nope"], ["noon"], self.tmp)

        with (
            mock.patch.object(vp, "require_host", return_value=env_file),
            mock.patch.object(vp, "prepare_checkout"),
            mock.patch.object(vp, "build"),
            mock.patch.object(vp, "list_views", return_value={"walk": ["tower"], "studies": []}),
            mock.patch.object(vp, "inspect_map", return_value=[vp.finding("PT-MAP", "HIGH", "m", "map bad", "fix")]),
            self.assertRaisesRegex(vp.HostProblem, "map bad"),
        ):
            vp.look(ddc_cfg, run_dir, ["tower"], ["noon"], self.tmp)

        cfg_file = self.tmp / "play_cfg.json"
        cfg_file.write_text(json.dumps(ddc_cfg), encoding="utf-8")
        out_buf = io.StringIO()
        with mock.patch.object(vp, "look", return_value=[{"file": "a.png"}]), contextlib.redirect_stdout(out_buf):
            self.assertEqual(vp.main(["--config", str(cfg_file), "look", "--run-dir", str(run_dir), "--views", "tower"]), 0)
        self.assertIn("a.png", out_buf.getvalue())
        with mock.patch.object(vp, "look", return_value=[]):
            self.assertEqual(vp.main(["--config", str(cfg_file), "look", "--run-dir", str(run_dir), "--views", "tower"]), 1)

        with self.assertRaisesRegex(ValueError, "role prompt"):
            vp.write_auditor_brief(
                self._cfg(), run_dir,
                {"trustedRoot": str(self.tmp), "changedFiles": [], "baseSha": SHA_A, "headSha": SHA_B,
                 "commits": [], "repo": str(self.tmp), "script": "s.py", "config": "c.json"},
            )
        probs: list[str] = []
        vp.check_audit_finding({"owner": "yes", "check": "abc", "severity": "LOW", "message": "x" * 25, "fix": "y" * 15, "evidence": []}, "f[0]", None, probs)
        self.assertTrue(any("`owner`" in p for p in probs))
        probs2: list[str] = []
        self.assertEqual(vp.unseen_pictures(run_dir, "not-a-list", probs2), [])
        self.assertTrue(probs2)


class TestVerificationPipelineCoverage(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.pipe = _make_pipe(self.tmp)
        self.run_dir, self.run = _seed_run(self.pipe, self.tmp)
        self.repo = Path(self.run["repo"])

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_init_cache_dir_state_and_start_edge_branches(self) -> None:
        with self.assertRaisesRegex(flow.PipelineStop, "Unsafe base branch"):
            _make_pipe(self.tmp, base="../bad")

        with mock.patch.dict(os.environ, {"MURIM_GATE_CACHE_DIR": str(self.tmp / "env-cache")}):
            self.assertEqual(self.pipe.gate_cache_dir(), self.tmp / "env-cache")

        pipe_default = _make_pipe(self.tmp, remove_cache_dir=True)
        with mock.patch.dict(os.environ, {"MURIM_GATE_CACHE_DIR": ""}):
            self.assertEqual(pipe_default.gate_cache_dir(), flow.default_gate_cache_dir(pipe_default))

        state_mod.save_state(self.pipe.state_path, {"schemaVersion": 999, "lease": {"x": 1}})
        self.assertEqual(night.load_state(self.pipe)["schemaVersion"], night.STATE_SCHEMA)
        self.assertIsNone(night.load_state(self.pipe)["lease"])

        now = state_mod.utc_now()
        exhausted_state = {
            "schemaVersion": night.STATE_SCHEMA,
            "lease": None,
            "last": {},
            "exhausted": {
                self.pipe.cfg["coordinator"]["providerInstanceId"]: state_mod.iso_after(now, minutes=30),
                self.pipe.cfg["coordinator"]["fallback"]["providerInstanceId"]: state_mod.iso_after(now, minutes=30),
            },
            "history": [],
        }
        self.assertIsNone(night.free_coordinator(self.pipe, exhausted_state, now))

        # drop_dead_lease settles an expired lease automatically.
        expired_state = {
            "schemaVersion": night.STATE_SCHEMA,
            "lease": {
                "token": "old", "runId": "r1", "runDir": str(self.run_dir), "base": "main",
                "headSha": SHA_A, "provider": "claudeAgent",
                "expiresAt": "2020-01-01T00:00:00Z",
            },
            "last": {},
            "exhausted": {},
            "history": [],
        }
        args = mock.Mock(replace="", outcome="failed", reason="")
        night.drop_dead_lease(self.pipe, expired_state, args, now)
        self.assertIsNone(expired_state["lease"])
        self.assertEqual(expired_state["history"][0]["outcome"], "failed")

        # drop_dead_pull_request: merged PR returns False; stale non-draft PR gets closed.
        hist_state = {"history": [{"base": "main", "outcome": "failed", "pr": 55, "at": "2020-01-01T00:00:00Z"}]}
        with mock.patch.object(flow, "gh_json", return_value={"state": "MERGED", "isDraft": False}):
            self.assertFalse(night.drop_dead_pull_request(self.pipe, hist_state, now))
        with (
            mock.patch.object(flow, "gh_json", return_value={"state": "OPEN", "isDraft": False}),
            mock.patch.object(flow, "gh") as gh_mock,
        ):
            self.assertFalse(night.drop_dead_pull_request(self.pipe, hist_state, now))
        gh_mock.assert_called_once()

        # cmd_start returns idle when both coordinator and fallback are exhausted.
        state_mod.save_state(self.pipe.state_path, exhausted_state)
        with (
            mock.patch.object(flow, "require_snapshot"),
            mock.patch.object(night, "fetch_base", return_value=SHA_B),
            mock.patch.object(night, "range_start", return_value=SHA_A),
            mock.patch.object(night, "commits_in", return_value=[{"sha": SHA_B, "subject": "x", "message": "normal"}]),
        ):
            rc, out, _ = _call_night_cli(["--config", str(self.pipe.config_path), "start", "--repo", str(self.repo)])
        self.assertEqual(rc, 0)
        self.assertIn("no usage left", json.loads(out)["reason"])

        # cmd_attach rejects mismatched token.
        rc_att, _, err_att = _call_night_cli(
            ["--config", str(self.pipe.config_path), "attach", "--token", "wrong", "--thread-id", "t1"]
        )
        self.assertEqual(rc_att, 2)
        self.assertIn("no longer holds the lease", err_att)

    def test_coverage_summary_and_nightly_run_gates(self) -> None:
        cov_dir = self.run_dir / "coverage"
        self.assertIsNone(night._load_coverage_summary(cov_dir))
        cov_dir.mkdir(parents=True)
        (cov_dir / "coverage-summary.json").write_text("{bad json", encoding="utf-8")
        self.assertIsNone(night._load_coverage_summary(cov_dir))
        (cov_dir / "coverage-summary.json").write_text("[1, 2]", encoding="utf-8")
        self.assertIsNone(night._load_coverage_summary(cov_dir))
        summary = {"available": True, "total": {"percent": 98.5}}
        (cov_dir / "coverage-summary.json").write_text(json.dumps(summary), encoding="utf-8")
        self.assertEqual(night._load_coverage_summary(cov_dir), summary)

        seen_calls: list[tuple[list[str], tuple[str, ...]]] = []

        def fake_runner(_repo: Path, gates: list[str], *args: str, **_kw: Any) -> dict[str, Any]:
            seen_calls.append((list(gates), args))
            if gates == ["test-impact"]:
                # Verify stale coverage-summary.json was cleared before running test-impact.
                self.assertFalse((cov_dir / "coverage-summary.json").exists())
                (cov_dir / "coverage-summary.json").write_text(json.dumps(summary), encoding="utf-8")
                ti_entry = _gate_entry("Test Impact")
                ti_entry["checks"] = [{"check_id": "TI-3", "status": "PASS"}]
                return {"gates": [ti_entry]}
            return {"gates": [_gate_entry(g) for g in gates]}

        trusted_dir = self.tmp / "trusted"
        trusted_dir.mkdir()
        (trusted_dir / ".coveragerc").write_text("[run]\n", encoding="utf-8")
        with (
            mock.patch.object(flow, "TRUSTED_ROOT", trusted_dir),
            mock.patch.object(flow, "run_gate_runner", side_effect=fake_runner),
            mock.patch.object(night, "merged_base", return_value=SHA_A),
            mock.patch.object(flow, "without_parked", side_effect=lambda _p, _r, _b, f: (f, [])),
        ):
            res = night.run_gates(self.pipe, self.repo, self.run, timeout_sec=60)
        self.assertEqual(res["coverage"], summary)
        ti_args = seen_calls[1][1]
        self.assertIn("--tier", ti_args)
        self.assertIn("nightly", ti_args)
        self.assertIn("--coverage", ti_args)
        self.assertIn("--coverage-config", ti_args)

        # Remaining budget < 15s returns synthetic blocked Test Impact and never attaches stale coverage.
        (cov_dir / "coverage-summary.json").write_text(json.dumps({"stale": True}), encoding="utf-8")
        with (
            mock.patch.object(flow, "run_gate_runner", side_effect=fake_runner),
            mock.patch.object(night, "merged_base", return_value=SHA_A),
            mock.patch.object(flow, "without_parked", side_effect=lambda _p, _r, _b, f: (f, [])),
        ):
            short_res = night.run_gates(self.pipe, self.repo, self.run, timeout_sec=10)
        self.assertEqual(short_res["gates"][-1]["decision"], "BLOCKED")
        self.assertNotIn("coverage", short_res)
        self.assertFalse(night._ti3_passed({"checks": "bad"}))
        with mock.patch.object(Path, "unlink", side_effect=OSError("locked")):
            night._clear_stale_coverage_summary(cov_dir)

    def test_merge_reports_prior_status_and_scoped_reverify_branches(self) -> None:
        f1 = {"check_id": "TI-1", "location": "t.py", "message": "fail", "severity": "HIGH"}
        f_waived = {"check_id": "TI-2", "location": "w.py", "message": "w", "severity": "HIGH", "waived": True}
        merged_fail = night._merge_test_impact_reports([
            {"decision": "FAIL", "findings": [f1, f1, f_waived], "blocked_reasons": []},
            {"decision": "BLOCKED", "findings": [], "blocked_reasons": ["r1"]},
        ])
        self.assertEqual((merged_fail["decision"], merged_fail["counts"]["HIGH"], len(merged_fail["findings"])), ("FAIL", 1, 2))
        merged_blk = night._merge_test_impact_reports([{"decision": "BLOCKED", "findings": [], "blocked_reasons": ["r1"]}])
        self.assertEqual(merged_blk["decision"], "BLOCKED")

        # _prior_gates_test_status edge cases.
        self.assertEqual(night._prior_gates_test_status(self.run_dir), (False, []))
        flow.write_json(self.run_dir / "gates.json", {"status": "error"})
        self.assertEqual(night._prior_gates_test_status(self.run_dir), (False, []))
        flow.write_json(self.run_dir / "gates.json", {"status": "done", "gates": [{"gate": "Test Impact", "decision": "BLOCKED"}]})
        self.assertEqual(night._prior_gates_test_status(self.run_dir), (False, []))
        flow.write_json(
            self.run_dir / "gates.json",
            {
                "status": "done",
                "gates": [{"gate": "Test Impact", "decision": "FAIL"}],
                "findings": [{"gate": "Test Impact", "location": "tools/test_a.py"}],
            },
        )
        self.assertEqual(night._prior_gates_test_status(self.run_dir), (True, ["tools/test_a.py"]))

        # When prior_ok is False, run_scoped_reverify_gates delegates to run_gates.
        with (
            mock.patch.object(night, "_prior_gates_test_status", return_value=(False, [])),
            mock.patch.object(night, "run_gates", return_value={"status": "done", "delegated": True}),
        ):
            self.assertTrue(night.run_scoped_reverify_gates(self.pipe, self.repo, self.run, SHA_B)["delegated"])

        # Same sha and no failed suites -> cached PASS Test Impact.
        static_ok = {"gates": [_gate_entry("Python Quality")]}
        with (
            mock.patch.object(night, "_prior_gates_test_status", return_value=(True, [])),
            mock.patch.object(flow, "run_gate_runner", return_value=static_ok),
            mock.patch.object(night, "merged_base", return_value=SHA_A),
            mock.patch.object(flow, "without_parked", side_effect=lambda _p, _r, _b, f: (f, [])),
        ):
            cached = night.run_scoped_reverify_gates(self.pipe, self.repo, self.run, SHA_B)
        self.assertEqual(cached["gates"][-1]["decision"], "PASS")
        self.assertTrue(cached["gates"][-1]["cacheHit"])

        # Rerun previously failed suite on diff: covers both diff timeout and rerun success/timeout/low-budget.
        suite_file = self.repo / "tools" / "test_a.py"
        suite_file.parent.mkdir(parents=True, exist_ok=True)
        suite_file.write_text("# test\n", encoding="utf-8")

        def timeout_diff_and_rerun(_repo: Path, gates: list[str], *args: str, **_kw: Any) -> dict[str, Any]:
            if gates != ["test-impact"]:
                return static_ok
            raise subprocess.TimeoutExpired(["test-impact"], 5)

        with (
            mock.patch.object(night, "_prior_gates_test_status", return_value=(True, ["tools/test_a.py"])),
            mock.patch.object(flow, "run_gate_runner", side_effect=timeout_diff_and_rerun),
            mock.patch.object(night, "merged_base", return_value=SHA_A),
            mock.patch.object(flow, "without_parked", side_effect=lambda _p, _r, _b, f: (f, [])),
        ):
            timed = night.run_scoped_reverify_gates(self.pipe, self.repo, self.run, "c" * 40)
        self.assertEqual(timed["gates"][-1]["decision"], "BLOCKED")

        # Remaining budget < 15 on diff and remaining_failed.
        usual = dict(self.pipe.timeouts)
        self.pipe.timeouts.update(reverifyMinutes=0, fullReverifyMinutes=0)
        with (
            mock.patch.object(night, "_prior_gates_test_status", return_value=(True, ["tools/test_a.py"])),
            mock.patch.object(flow, "run_gate_runner", return_value=static_ok),
            mock.patch.object(night, "merged_base", return_value=SHA_A),
            mock.patch.object(flow, "without_parked", side_effect=lambda _p, _r, _b, f: (f, [])),
        ):
            low_b = night.run_scoped_reverify_gates(self.pipe, self.repo, self.run, "c" * 40)
        self.assertEqual(low_b["gates"][-1]["decision"], "BLOCKED")
        self.pipe.timeouts.update(usual)

        # Rerun previously failed suite passes when sha == headSha.
        def pass_rerun(_repo: Path, gates: list[str], *args: str, **_kw: Any) -> dict[str, Any]:
            if gates != ["test-impact"]:
                return static_ok
            return {"gates": [_gate_entry("Test Impact")]}

        with (
            mock.patch.object(night, "_prior_gates_test_status", return_value=(True, ["tools/test_a.py"])),
            mock.patch.object(flow, "run_gate_runner", side_effect=pass_rerun),
            mock.patch.object(night, "merged_base", return_value=SHA_A),
            mock.patch.object(flow, "without_parked", side_effect=lambda _p, _r, _b, f: (f, [])),
        ):
            rerun_ok = night.run_scoped_reverify_gates(self.pipe, self.repo, self.run, SHA_B)
        self.assertEqual(rerun_ok["gates"][-1]["decision"], "PASS")

    def test_stage_prepare_wait_submit_skip_and_pause_branches(self) -> None:
        night.record_timing(self.run, "gates", 1.234)
        self.assertEqual(self.run["timings"]["gates"], 1.23)

        # start_stage spawns detached process.
        (self.run_dir / "gates.json").write_text("{}", encoding="utf-8")
        with mock.patch.object(flow, "spawn_detached") as spawn_mock:
            night.start_stage(self.pipe, self.run, "gates")
        self.assertFalse((self.run_dir / "gates.json").exists())
        spawn_mock.assert_called_once()

        # run_game loads context.json and forwards known_finding_ids.
        flow.write_json(self.run_dir / "context.json", {"changedFiles": ["a.py"], "scope": {"needsPlaytest": True}})
        captured_kwargs: dict[str, Any] = {}

        def fake_play(_cfg: Any, _repo: Path, _sha: str, _rd: Path, _lbl: str, _ch: list[str], *, quick: bool, scope: Any = None, known_finding_ids: Any = None) -> dict[str, Any]:
            captured_kwargs.update(quick=quick, scope=scope, known=known_finding_ids)
            return {"status": "played"}

        with mock.patch.object(night.playtest, "play", fake_play):
            night.run_game(self.pipe, self.repo, self.run, SHA_B, "before", quick=False, known_finding_ids={"id-1"})
        self.assertEqual(captured_kwargs["known"], {"id-1"})

        # cmd_stage: lock busy -> already running; job raises -> writes stage_failure.
        with (
            mock.patch.object(flow, "require_snapshot"),
            mock.patch.object(state_mod, "_lock_fd", side_effect=OSError("locked")),
        ):
            rc, out, _ = _call_night_cli(["--config", str(self.pipe.config_path), "stage", "--run-dir", str(self.run_dir), "--stage", "gates"])
        self.assertEqual((rc, json.loads(out)["status"]), (0, "already running"))

        with (
            mock.patch.object(flow, "require_snapshot"),
            mock.patch.object(night, "run_gates", side_effect=RuntimeError("boom")),
        ):
            rc2, _, _ = _call_night_cli(["--config", str(self.pipe.config_path), "stage", "--run-dir", str(self.run_dir), "--stage", "gates"])
        self.assertEqual(rc2, 0)
        self.assertEqual(state_mod.load_json(self.run_dir / "gates.json")["status"], "error")

        # is_running lock held -> True; _run_scope & stage_timeout_minutes branches.
        (self.run_dir / "gates.lock").write_bytes(b"0")
        with mock.patch.object(state_mod, "_lock_fd", side_effect=OSError("busy")):
            self.assertTrue(night.is_running(self.run_dir, "gates"))
        self.assertIsNone(night._run_scope(None))
        self.assertIsNone(night._run_scope(self.tmp / "empty-run-dir"))
        self.run["session"] = {"fixScope": {"needsCppTests": False}}
        night.save_run(self.run)
        self.assertEqual(night._run_scope(self.run_dir, for_check=True), {"needsCppTests": False})
        self.assertEqual(night.stage_timeout_minutes(self.pipe, "check", self.run_dir), self.pipe.timeouts["reverifyMinutes"])
        self.assertEqual(night.stage_timeout_minutes(self.pipe, "unknown", self.run_dir), 0)
        # The audit waits for the game, so the gates may take as long. Without a game they keep their own limit.
        whole = {"needsPlaytest": True, "needsCppTests": True, "cppTestFilter": "Murim"}
        for scope, limit in ((whole, "fullPlaytestMinutes"), ({"needsPlaytest": False}, "gatesMinutes"), (None, "gatesMinutes")):
            with mock.patch.object(night, "_run_scope", return_value=scope):
                self.assertEqual(night.stage_timeout_minutes(self.pipe, "gates", self.run_dir), self.pipe.timeouts[limit])

        # cmd_prepare errors: session present, dirty worktree, wrong branch.
        with mock.patch.object(flow, "require_snapshot"):
            rc_s, _, err_s = _call_night_cli(["--config", str(self.pipe.config_path), "prepare", "--run-dir", str(self.run_dir), "--repo", str(self.repo)])
            self.assertEqual(rc_s, 2)
            self.assertIn("past its audit", err_s)

        self.run.pop("session")
        night.save_run(self.run)
        with (
            mock.patch.object(flow, "require_snapshot"),
            mock.patch.object(flow, "git", return_value=subprocess.CompletedProcess(["git"], 0, stdout=" M a.py\n", stderr="")),
        ):
            rc_d, _, err_d = _call_night_cli(["--config", str(self.pipe.config_path), "prepare", "--run-dir", str(self.run_dir), "--repo", str(self.repo)])
            self.assertEqual(rc_d, 2)
            self.assertIn("clean checkout", err_d)

        with (
            mock.patch.object(flow, "require_snapshot"),
            mock.patch.object(flow, "git", side_effect=[
                subprocess.CompletedProcess(["git"], 0, stdout="", stderr=""),
                subprocess.CompletedProcess(["git"], 0, stdout="main\n", stderr=""),
            ]),
            mock.patch.object(flow, "rev_parse", return_value=SHA_B),
            mock.patch.object(night, "is_ancestor", return_value=True),
        ):
            rc_b, _, err_b = _call_night_cli(["--config", str(self.pipe.config_path), "prepare", "--run-dir", str(self.run_dir), "--repo", str(self.repo)])
            self.assertEqual(rc_b, 2)
            self.assertIn("verification/", err_b)

    def test_wait_polling_art_elapsed_submit_and_skip_seat_branches(self) -> None:
        # _art_audit_elapsed_minutes: skipped without finishedAt, played without finishedAt (mtime fallback).
        night.mark_started(self.run_dir, "art-audit")
        flow.write_json(self.run_dir / "playtest-before.json", {"status": "skipped"})
        self.assertGreaterEqual(night._art_audit_elapsed_minutes(self.run_dir), 0.0)
        flow.write_json(self.run_dir / "playtest-before.json", {"status": "played"})
        self.assertGreaterEqual(night._art_audit_elapsed_minutes(self.run_dir), 0.0)
        self.assertEqual(night._record_timed_out_voters(self.pipe, self.run_dir), [])

        # _reap_dead_stage writes a failure result when a started stage died; _timed_out_audit_stages handles votes timeout.
        dead_dir = self.tmp / "dead-stage-run"
        dead_dir.mkdir()
        night.mark_started(dead_dir, "playtest")
        with mock.patch.object(night, "is_running", return_value=False):
            self.assertTrue(night._reap_dead_stage(dead_dir, "playtest"))
        self.assertEqual(state_mod.load_json(night.result_file(dead_dir, "playtest"))["status"], "unavailable")
        flow.write_json(dead_dir / "votes.started.json", {"at": "2020-01-01T00:00:00Z"})
        with mock.patch.object(night, "_record_timed_out_voters") as rec_to:
            self.assertEqual(night._timed_out_audit_stages(self.pipe, dead_dir, {"votes": False}), ["votes"])
        rec_to.assert_called_once()

        # _audit_should_wake_early writes short-circuit flag once.
        snap = {"councilReadyForBallot": False, "votesShortCircuited": True, "timedOutStages": []}
        self.assertTrue(night._audit_should_wake_early(self.run_dir, snap))
        self.assertFalse(night._audit_should_wake_early(self.run_dir, snap))

        # wait_for_votes / wait_for_reports / wait_for_audit / cmd_wait polling once on sleep.
        dec_seq = [
            {"decided": False, "shortCircuited": False, "neededSeats": ["claude"], "cancelSeats": [], "confirmedCount": 0, "rejectedCount": 0},
            {"decided": True, "shortCircuited": True, "neededSeats": [], "cancelSeats": ["antigravity"], "confirmedCount": 1, "rejectedCount": 0},
        ]
        with (
            mock.patch.object(night.council, "vote_decision_state", side_effect=dec_seq),
            mock.patch.object(night, "expected_reports", return_value={"claude": self.run_dir / "missing.json"}),
            mock.patch.object(night.time, "sleep") as sleep_v,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(night.wait_for_votes(self.pipe, self.run_dir, night.time.monotonic() + 60), 0)
        sleep_v.assert_called_once()

        rep_file = self.run_dir / "art-audit.json"
        with (
            mock.patch.object(night.time, "sleep", side_effect=lambda _s: rep_file.write_text("{}", encoding="utf-8")),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(night.wait_for_reports(self.pipe, self.run_dir, "art-audit", night.time.monotonic() + 60), 0)

        snaps = [
            {"stage": "audit", "status": "working", "councilReadyForBallot": False, "votesShortCircuited": False, "timedOutStages": []},
            {"stage": "audit", "status": "done", "councilReadyForBallot": False, "votesShortCircuited": False, "timedOutStages": []},
        ]
        with (
            mock.patch.object(night, "_audit_snapshot", side_effect=snaps),
            mock.patch.object(night.time, "sleep") as sleep_a,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(night.wait_for_audit(self.pipe, self.run_dir, night.time.monotonic() + 60), 0)
        sleep_a.assert_called_once()

        # cmd_wait errors (audit not started, gates not started) + delegate mode + polling sleep + cmd_pause default.
        with mock.patch.object(flow, "require_snapshot"):
            rc1, _, err1 = _call_night_cli(["--config", str(self.pipe.config_path), "wait", "--run-dir", str(self.run_dir), "--stage", "audit"])
            self.assertEqual(rc1, 2)
            self.assertIn("audit was never started", err1)

            rc2, _, err2 = _call_night_cli(["--config", str(self.pipe.config_path), "wait", "--run-dir", str(self.run_dir), "--stage", "gates", "--delegate"])
            self.assertEqual(rc2, 2)
            self.assertIn("never started", err2)

            night.mark_started(self.run_dir, "gates")
            target = night.result_file(self.run_dir, "gates")
            with (
                mock.patch.object(night, "is_running", return_value=True),
                mock.patch.object(night.time, "sleep", side_effect=lambda _s: flow.write_json(target, {"status": "done", "findings": []})),
            ):
                rc3, out3, _ = _call_night_cli(["--config", str(self.pipe.config_path), "wait", "--run-dir", str(self.run_dir), "--stage", "gates", "--seconds", "5"])
            self.assertEqual((rc3, json.loads(out3)["status"]), (0, "done"))

            with mock.patch.object(night.time, "sleep") as sleep_p:
                rc_p, out_p, _ = _call_night_cli(["--config", str(self.pipe.config_path), "pause", "--run-dir", str(self.run_dir)])
            self.assertEqual((rc_p, json.loads(out_p)["paused"]), (0, self.pipe.timeouts["workerPauseSeconds"]))
            sleep_p.assert_called_once()

        # cmd_submit art-audit accepted + cmd_submit votes error + cmd_skip_seat error + cmd_submit/collect/verify guards.
        draft = self.tmp / "art.json"
        draft.write_text("{}", encoding="utf-8")
        with (
            mock.patch.object(flow, "require_snapshot"),
            mock.patch.object(night.playtest, "submit_audit", return_value=self.run_dir / "art-audit.json"),
        ):
            rc_sa, out_sa, _ = _call_night_cli(["--config", str(self.pipe.config_path), "submit", "--run-dir", str(self.run_dir), "--stage", "art-audit", "--file", str(draft)])
        self.assertEqual((rc_sa, json.loads(out_sa)["accepted"]), (0, True))

        with mock.patch.object(flow, "require_snapshot"):
            rc_sv, _, _ = _call_night_cli(["--config", str(self.pipe.config_path), "submit", "--run-dir", str(self.run_dir), "--stage", "votes", "--seat", "codex", "--file", str(draft)])
            self.assertEqual(rc_sv, 2)
            rc_sk, _, _ = _call_night_cli(["--config", str(self.pipe.config_path), "skip-seat", "--run-dir", str(self.run_dir), "--stage", "council", "--seat", "bad-seat", "--reason", "failed"])
            self.assertEqual(rc_sk, 2)
            rc_vr, _, err_vr = _call_night_cli(["--config", str(self.pipe.config_path), "verify", "--run-dir", str(self.run_dir)])
            self.assertEqual(rc_vr, 2)
            self.assertIn("collect first", err_vr)

            self.run["session"] = {"findings": [], "open": {}}
            night.save_run(self.run)
            rc_sub_late, _, _ = _call_night_cli(["--config", str(self.pipe.config_path), "submit", "--run-dir", str(self.run_dir), "--stage", "council", "--seat", "codex", "--file", str(draft)])
            self.assertEqual(rc_sub_late, 2)
            rc_col_late, _, _ = _call_night_cli(["--config", str(self.pipe.config_path), "collect", "--run-dir", str(self.run_dir)])
            self.assertEqual(rc_col_late, 2)

    def test_verify_fast_fail_judge_publish_and_finish_edge_branches(self) -> None:
        self.run["session"] = {
            "findings": [], "owner": [], "conflicts": {}, "resolved": [], "undone": [],
            "rescues": 0, "repairs": 0, "checks": night.MAX_CHASES, "fastFailCount": 0,
            "playAgain": False, "open": {}, "unseenBefore": True, "checked": SHA_B,
        }
        flow.write_json(self.run_dir / "gates.json", {"status": "done", "findings": []})
        flow.write_json(self.run_dir / "playtest-before.json", {"status": "unavailable", "findings": []})

        # commit_fixes unsafe finding path.
        unsafe_f = [flow.make_finding("Security", "SP-1", "CRITICAL", "a.py:1", "secret", "remove")]
        with (
            mock.patch.object(flow, "staged_by_workers", return_value=[]),
            mock.patch.object(flow, "worker_edits", return_value=["a.py"]),
            mock.patch.object(flow, "out_of_bounds", return_value=False),
            mock.patch.object(flow, "unresolved_conflicts", return_value=[]),
            mock.patch.object(flow, "new_security_findings", return_value=unsafe_f),
        ):
            res_unsafe, touched = night.commit_fixes(self.pipe, self.repo, self.run)
        self.assertEqual((res_unsafe["status"], touched), ("unsafe", []))

        # fast_fail_edits: no existing files, static timeout, test-impact timeout, test-impact HIGH finding.
        self.assertIsNone(night.fast_fail_edits(self.pipe, self.repo, self.run, ["missing.py"]))
        f_path = self.repo / "tools" / "edit.py"
        f_path.parent.mkdir(parents=True, exist_ok=True)
        f_path.write_text("x = 1\n", encoding="utf-8")
        with (
            mock.patch.object(night, "_known_finding_ids", return_value=set()),
            mock.patch.object(flow, "run_gate_runner", side_effect=subprocess.TimeoutExpired(["g"], 1)),
        ):
            self.assertIsNone(night.fast_fail_edits(self.pipe, self.repo, self.run, ["tools/edit.py"]))

        empty_gate = {"gates": [_gate_entry("Python Quality")]}
        ti_fail = {"gates": [_gate_entry("Test Impact", "FAIL", [
            {"check_id": "TI-1", "severity": "HIGH", "location": "tools/edit.py", "message": "failed", "remediation": "fix", "waived": False}
        ])]}
        with (
            mock.patch.object(night, "_known_finding_ids", return_value=set()),
            mock.patch.object(flow, "run_gate_runner", side_effect=[empty_gate, subprocess.TimeoutExpired(["ti"], 1)]),
        ):
            self.assertIsNone(night.fast_fail_edits(self.pipe, self.repo, self.run, ["tools/edit.py"]))

        with (
            mock.patch.object(night, "_known_finding_ids", return_value=set()),
            mock.patch.object(flow, "run_gate_runner", side_effect=[empty_gate, ti_fail]),
            mock.patch.object(night, "brief_workers", return_value=[{"files": ["tools/edit.py"], "findings": 1}]),
        ):
            ff = night.fast_fail_edits(self.pipe, self.repo, self.run, ["tools/edit.py"])
        self.assertTrue(ff is not None and ff["status"] == "repair" and ff["fastFailed"])

        # merges_cleanly & judge_check error retry -> hold + broken unseenBefore hold.
        with (
            mock.patch.object(night, "fetch_base", return_value=SHA_B),
            mock.patch.object(flow, "git", return_value=subprocess.CompletedProcess(["git"], 0, stdout="", stderr="")),
        ):
            self.assertTrue(night.merges_cleanly(self.pipe, self.repo))

        with mock.patch.object(night, "begin_check", return_value={"status": "checking"}) as bc_mock:
            self.assertEqual(night.judge_check(self.pipe, self.run, {"status": "error", "reason": "crashed"})["status"], "checking")
        bc_mock.assert_called_once()
        with mock.patch.object(night, "hold", return_value={"status": "held", "reason": "second check"}):
            self.assertEqual(night.judge_check(self.pipe, self.run, {"status": "error", "reason": "crashed"})["status"], "held")

        with (
            mock.patch.object(night, "new_problems", return_value=[]),
            mock.patch.object(night, "hold", return_value={"status": "held", "reason": "unseen"}),
        ):
            broken_unseen = {"status": "done", "gates": {"findings": []}, "game": {"status": "broken", "reason": "bad"}}
            self.assertEqual(night.judge_check(self.pipe, self.run, broken_unseen)["status"], "held")

        # push mismatch, open_pull_request bad URL, pull_request_body >30 leftovers, true_outcome, remove_old_runs, finish race.
        with (
            mock.patch.object(flow, "rev_parse", return_value=SHA_A),
            mock.patch.object(flow, "git"),
            mock.patch.object(flow, "fetch_remote_head", return_value=SHA_B),
            self.assertRaisesRegex(RuntimeError, "does not hold"),
        ):
            night.push(self.pipe, self.repo, self.run)

        with (
            mock.patch.object(flow, "rev_parse", side_effect=[SHA_A, SHA_B]),
            mock.patch.object(night, "push", return_value=SHA_A),
            mock.patch.object(flow, "gh", side_effect=["", "not-a-pr-url"]),
            self.assertRaisesRegex(RuntimeError, "did not return a pull request"),
        ):
            night.open_pull_request(self.pipe, self.repo, self.run)

        many_left = [{"severity": "LOW", "check": f"C-{i}", "location": f"f{i}.py"} for i in range(32)]
        self.assertIn("and 2 more", night.pull_request_body(self.run, many_left))

        self.assertEqual(night.true_outcome(self.pipe, self.run, "merged"), ("failed", None))

        old_dir = self.pipe.runs_dir / "old-run"
        old_dir.mkdir(parents=True)
        old_ts = dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc).timestamp()
        os.utime(old_dir, (old_ts, old_ts))
        night.remove_old_runs(self.pipe)
        self.assertFalse(old_dir.exists())

        # stage_results pending error + cmd_finish lost lease on second check.
        (self.run_dir / "gates.json").unlink()
        with self.assertRaisesRegex(flow.PipelineStop, "Still working"):
            night.stage_results(self.pipe, self.run_dir)

        night.save_run(self.run)
        with (
            mock.patch.object(flow, "require_snapshot"),
            mock.patch.object(night, "require_lease"),
            mock.patch.object(night, "true_outcome", return_value=("clean", None)),
        ):
            state_mod.save_state(self.pipe.state_path, {"schemaVersion": night.STATE_SCHEMA, "lease": None, "last": {}, "exhausted": {}, "history": []})
            rc_f, _, err_f = _call_night_cli(["--config", str(self.pipe.config_path), "finish", "--run-dir", str(self.run_dir), "--outcome", "clean"])
        self.assertEqual(rc_f, 2)
        self.assertIn("replaced or finished already", err_f)


if __name__ == "__main__":
    unittest.main()
