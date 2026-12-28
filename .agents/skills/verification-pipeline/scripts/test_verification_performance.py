"""Performance, caching, diff-scoping, short-circuit, and fast-fail verification tests."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from night_fixture import FIXED_CODE, REPO_ROOT, NightCase  # noqa: E402

import flow_fixture as fixture  # noqa: E402
import release_pipeline_flow as flow  # noqa: E402
import release_pipeline_state as state_mod  # noqa: E402
import verification_pipeline as night  # noqa: E402
import verification_playtest as playtest_mod  # noqa: E402
from flow_fixture import TUPLE_ASSERT, write  # noqa: E402


class PipelinePerformanceTest(NightCase):
    def test_warm_gate_cache_hits_on_reverify_and_keeps_all_required_gates(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        first = state_mod.load_json(self.run_dir / "gates.json")
        self.assertEqual(first["status"], "done")
        self.assertEqual(first["cacheHits"], 0)
        # Re-running gates against the exact same revision hits warm disk cache on all 8 static/data gates.
        pipe = night.Verification(self.config_path)
        run = night.load_run(self.run_dir)
        second = night.run_gates(pipe, self.work, run)
        self.assertEqual(second["status"], "done")
        self.assertEqual(second["cacheHits"], len(pipe.cfg["gates"]))
        self.assertEqual(
            {g["gate"] for g in second["gates"]},
            {g["gate"] for g in first["gates"]},
            "zero skipped required gates on warm cache hit",
        )

    def test_scoped_reverification_runs_all_static_gates_and_scopes_cpp_filter(self) -> None:
        self.move_main({"tools/broken.py": TUPLE_ASSERT, "Source/MurimCore/Private/MurimCityV3Validator.cpp": "int tick = 1;\n"})
        self.begin()
        self.quiet_audit()
        self.command("collect")
        # Fix the Python issue cleanly and make a Core C++ edit.
        write(self.work, "tools/broken.py", FIXED_CODE)
        write(self.work, "Source/MurimCore/Private/MurimCityV3Validator.cpp", "int tick = 2;\n")
        ready = self.verified()
        self.assertEqual(ready["status"], "ready", ready)
        check = state_mod.load_json(self.run_dir / "check.json")
        self.assertEqual(len(check["gates"]["gates"]), len(self.pipe.cfg["gates"]) + 1)
        # Re-verification playtest receives a strictly fix-scoped filter (not full walk+stills or Hero suites).
        self.assertEqual(len(self.played_scopes), 2)
        reverify_scope = self.played_scopes[1]
        assert reverify_scope is not None
        self.assertTrue(reverify_scope["needsBuild"])
        self.assertTrue(reverify_scope["needsCppTests"])
        tokens = set(reverify_scope["cppTestFilter"].split("+"))
        self.assertIn("MurimCore.City", tokens)
        self.assertIn("MurimGame.Runtime", tokens)
        self.assertNotIn("Murim.Runtime.Hero", tokens)
        self.assertFalse(reverify_scope["needsWalk"])
        self.assertFalse(reverify_scope["needsStills"])

    def test_unseen_before_is_false_after_skipped_playtest_so_worker_game_breakage_is_caught(self) -> None:
        self.move_main({"tools/broken.py": TUPLE_ASSERT})
        self.begin()
        self.assertEqual(self.played, [])
        self.review()
        self.command("collect")
        write(self.work, "tools/broken.py", FIXED_CODE)
        write(self.work, "Source/MurimGame/Private/NewBug.cpp", "int broken = 1;\n")
        crash = {"status": "broken", "findings": [flow.make_finding(
            "playtest", "PT-BUILD", "CRITICAL", "Source/MurimGame/Private/NewBug.cpp:1",
            "The game does not compile.", "Fix the compile error.",
        )]}
        self.games = [crash]
        result = self.verified()
        self.assertEqual(result["status"], "repair", "skipped-before playtest must never hide breakage introduced by a worker")

    def test_already_confirmed_council_findings_skip_voting_round_entirely(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        claim = {
            "severity": "HIGH", "location": "tools/fine.py:2", "message": "Negative inputs bypass validation.",
            "scenario": "Pass minus ten into the helper and the invalid value propagates to callers.",
            "proof": "tools/fine.py:2 returns the input directly with no negative guard.",
            "fix": "Validate that input is non-negative before returning.",
        }
        self.review({"codex": [claim], "claude": [claim], "antigravity": []})
        ballot = self.command("ballot")
        self.assertEqual(ballot["delegates"], [], "2-of-3 agreement at review time needs zero voting delegates")
        self.assertEqual(len(ballot["alreadyConfirmed"]), 1)
        plan = self.command("collect")
        self.assertEqual((plan["status"], plan["findings"]), ("fix", 1))

    def test_configured_stage_timeouts_and_hang_thresholds_are_consistent(self) -> None:
        cfg = json.loads((REPO_ROOT / ".agents/orchestrator.json").read_text(encoding="utf-8"))
        night_cfg = cfg["verificationPipeline"]
        timeouts = night_cfg["timeouts"]
        playtest_cfg = night_cfg["artAudit"]["playtest"]

        # Scoped budgets stay tight while full-suite fallbacks fit measured host C++ timings (8.05m Murim suite).
        self.assertEqual(playtest_cfg["timeoutMinutes"], 20)
        self.assertLessEqual(timeouts["gatesMinutes"], 6)
        self.assertLessEqual(timeouts["playtestMinutes"], 10)
        self.assertLessEqual(timeouts["fullPlaytestMinutes"], 20)
        self.assertGreaterEqual(timeouts["fullPlaytestMinutes"], 15)
        self.assertLessEqual(timeouts["reverifyMinutes"], 8)
        self.assertLessEqual(timeouts["fullReverifyMinutes"], 16)
        self.assertGreaterEqual(timeouts["fullReverifyMinutes"], 12)
        self.assertLessEqual(timeouts["councilReviewMinutes"], 6)
        self.assertLessEqual(timeouts["councilVoteMinutes"], 4)
        self.assertLessEqual(timeouts["artAuditMinutes"], 5)
        self.assertLessEqual(timeouts["fixWorkerMinutes"], 10)
        self.assertLessEqual(timeouts["repairWorkerMinutes"], 6)
        self.assertLessEqual(timeouts["workerPauseSeconds"], 30)
        self.assertLessEqual(timeouts["waitSliceSeconds"], 60)

        # Hang detection must always be strictly below every shipped playtest budget so PT-HANG can fire.
        for key in ("playtestMinutes", "fullPlaytestMinutes", "reverifyMinutes", "fullReverifyMinutes"):
            budget = timeouts[key]
            stalled = playtest_mod.effective_stalled_minutes(playtest_mod.Clock(budget))
            self.assertLess(stalled, budget, f"hang threshold {stalled}m must fit inside {key}={budget}m")


if __name__ == "__main__":
    unittest.main()
