"""What the nightly pipeline does when main conflicts with its fixes, or when a fix breaks something."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from night_fixture import FIXED_CODE, GAME_FINDING, NightCase  # first: it finds the release scripts

import release_pipeline_flow as flow
import release_pipeline_state as state_mod
from flow_fixture import GOOD_CODE, TUPLE_ASSERT, git, write


class ConflictTest(NightCase):
    def start_fix(self) -> None:
        self.move_main({"tools/broken.py": TUPLE_ASSERT})
        self.begin()
        self.quiet_audit()
        self.command("collect")
        write(self.work, "tools/broken.py", FIXED_CODE)

    def test_a_remediation_worker_resolves_a_conflict_with_main(self) -> None:
        self.start_fix()
        self.move_main_elsewhere({"tools/broken.py": TUPLE_ASSERT.replace("never fails", "changed on main")})
        clash = self.command("verify")
        self.assertEqual((clash["status"], clash["conflicts"]), ("conflict", ["tools/broken.py"]))
        self.assertEqual(clash["workers"][0]["target"]["model"], "claude-opus-5-6")
        self.assertEqual(clash["workers"][0]["fallback"]["model"], "gpt-6.3-astra")
        write(self.work, "tools/broken.py", FIXED_CODE.replace("negative", "changed on main"))
        ready = self.verified()
        self.assertEqual((ready["status"], ready["conflictsResolved"]), ("ready", ["tools/broken.py"]))
        self.merge_pr(ready)
        self.assertEqual(self.command("finish", "--outcome", "merged")["outcome"], "merged")

    def test_a_conflict_worker_cannot_stage_a_change_of_the_rules(self) -> None:
        self.start_fix()
        self.move_main_elsewhere({"tools/broken.py": TUPLE_ASSERT.replace("never fails", "changed on main")})
        self.assertEqual(self.command("verify")["status"], "conflict")
        write(self.work, "tools/broken.py", FIXED_CODE)
        write(self.work, "quality-gates/run_gates.py", "print('fine')\n")
        write(self.work, "Source/MurimGame/Lamp.txt", "bright\n")
        git(self.work, "add", ".")
        ready = self.verified()
        self.assertEqual((ready["status"], ready["undoneEdits"]), ("ready", ["quality-gates/run_gates.py"]))
        self.assertEqual(git(self.work, "ls-tree", "--name-only", "HEAD", "quality-gates/"), "")
        self.assertEqual(len(self.played), 1, "initial non-game playtest skipped; staged game edit played on re-verify")
        self.assertTrue(self.played[0][0].startswith("after-") and self.played[0][1])

    def test_a_conflict_after_the_pr_opened_is_rescued_as_a_draft(self) -> None:
        self.start_fix()
        ready = self.verified()
        self.move_main_elsewhere({"tools/broken.py": TUPLE_ASSERT.replace("never fails", "changed on main")})
        self.assertEqual(self.command("verify")["status"], "conflict")
        self.assertTrue(self.github.prs[ready["pr"]]["isDraft"], "the release pipeline must not touch it meanwhile")
        write(self.work, "tools/broken.py", FIXED_CODE)
        again = self.verified()
        self.assertEqual((again["status"], again["pr"]), ("ready", ready["pr"]))
        self.assertEqual(len(self.github.prs), 1)
        self.merge_pr(again)

    def test_a_conflict_nobody_resolves_holds_the_pr_as_a_draft(self) -> None:
        self.start_fix()
        self.move_main_elsewhere({"tools/broken.py": TUPLE_ASSERT.replace("never fails", "changed on main")})
        statuses = [self.command("verify")["status"] for _ in range(4)]
        self.assertEqual(statuses, ["conflict", "conflict", "conflict", "held"])
        done = self.command("finish", "--outcome", "held", "--reason", "It still conflicts.")
        self.assertEqual(done["outcome"], "held")
        self.assertTrue(self.github.prs[done["pr"]]["isDraft"])
        self.assertIn("not merged", self.github.comments[0][1])


class RepairTest(NightCase):
    def begin_fix(self, *games: dict[str, Any]) -> None:
        self.games = list(games)
        self.move_main({"Source/MurimGame/Lamp.txt": "dark\n", "tools/broken.py": TUPLE_ASSERT})
        self.begin()
        self.quiet_audit()
        self.command("collect")
        write(self.work, "tools/broken.py", FIXED_CODE)
        write(self.work, "Source/MurimGame/Lamp.txt", "bright\n")

    def test_a_fix_that_breaks_the_game_goes_back_and_is_held_in_the_end(self) -> None:
        crash = {"status": "broken", "findings": [flow.make_finding(
            "Live Playtest", "PLAY-1", "CRITICAL", "Source/MurimGame/Lamp.txt:1", "The game no longer compiles.", "Fix the error.")]}
        self.begin_fix({}, crash, crash, crash)
        first = self.verified()
        self.assertEqual((first["status"], first["workers"][0]["files"]), ("repair", ["Source/MurimGame/Lamp.txt"]))
        write(self.work, "Source/MurimGame/Lamp.txt", "brighter\n")
        self.assertEqual(self.verified()["status"], "repair")
        write(self.work, "Source/MurimGame/Lamp.txt", "brightest\n")
        held = self.verified()
        self.assertEqual(held["status"], "held")
        self.assertIn("PLAY-1", held["reason"])
        self.assertTrue(self.github.prs[held["pr"]]["isDraft"])

    def test_a_repaired_game_merges(self) -> None:
        self.begin_fix({}, {"status": "broken", "findings": [GAME_FINDING]}, {})
        self.assertEqual(self.verified()["status"], "repair")
        write(self.work, "Source/MurimGame/Lamp.txt", "brighter\n")
        self.assertEqual(self.verified()["status"], "ready")

    def test_a_game_that_cannot_be_played_again_is_not_merged(self) -> None:
        self.begin_fix({}, {"status": "unavailable", "reason": "Unreal is gone."})
        held = self.verified()
        self.assertEqual(held["status"], "held")
        self.assertIn("Unreal is gone.", held["reason"])

    def test_a_game_that_was_broken_before_does_not_hold_the_fixes(self) -> None:
        crash = {"status": "broken", "findings": [GAME_FINDING]}
        self.begin_fix(crash, crash)
        self.assertEqual(self.verified()["status"], "ready")

    def test_a_game_that_runs_but_shows_a_new_fault_goes_back(self) -> None:
        old = flow.make_finding("Live Playtest", "PT-LOG", "HIGH", "", "An old warning of the engine.", "Look into it.")
        self.begin_fix({"findings": [old]}, {"findings": [old, GAME_FINDING]}, {"findings": [old]})
        result = self.verified()
        self.assertEqual((result["status"], result["workers"][0]["findings"]), ("repair", 1))
        write(self.work, "Source/MurimGame/Lamp.txt", "brighter\n")
        ready = self.verified()
        self.assertEqual(ready["status"], "ready")
        self.assertEqual(ready["left"], ["PT-LOG "], "a fault that was there before is logged, not forgotten")

    def test_a_held_pr_loses_its_pass_with_the_release_pipeline(self) -> None:
        self.begin_fix({}, {"status": "unavailable", "reason": "Unreal is gone."})
        self.assertTrue(self.pipe.is_pipeline_commit("x\n\nRelease-Pipeline: release-pipeline\nVerification-Pipeline: nightly"))
        self.assertEqual(self.verified()["status"], "held")
        self.assertFalse(self.pipe.is_pipeline_commit(git(self.work, "log", "-1", "--format=%B")))

    def test_a_gate_that_cannot_run_stops_the_merge(self) -> None:
        self.begin_fix()
        blocked = flow.make_finding("Data Integrity", "BLOCKED", "BLOCKED", "", "A required file is missing.", "Restore it.")
        for name in ("gates", "check"):
            if name == "check":
                self.assertEqual(self.command("verify")["status"], "checking")
            path = self.run_dir / f"{name}.json"
            data = state_mod.load_json(path)
            (data["gates"] if name == "check" else data)["findings"].append(blocked)
            flow.write_json(path, data)
        held = self.command("verify")
        self.assertEqual(held["status"], "held")
        self.assertIn("could not run", held["reason"])

    def test_a_check_of_an_older_commit_approves_nothing(self) -> None:
        self.begin_fix()
        self.assertEqual(self.command("verify")["status"], "checking")
        path = self.run_dir / "check.json"
        check = state_mod.load_json(path)
        path.unlink()
        self.assertEqual(self.command("verify")["status"], "checking", "the check is still running")
        flow.write_json(path, {**check, "sha": "a" * 40})
        self.assertEqual(self.command("verify")["status"], "checking", "it belongs to another commit")
        self.assertEqual(self.command("verify")["status"], "ready")

    def test_a_new_blocking_gate_finding_goes_back(self) -> None:
        self.begin_fix()
        write(self.work, "tools/extra.py", TUPLE_ASSERT)
        result = self.command("verify")
        self.assertEqual((result["status"], result["workers"][0]["files"]), ("repair", ["tools/extra.py"]))
        self.assertTrue(result.get("fastFailed"), "broken edit should fast-fail before full re-verification")
        self.assertEqual(len(self.played), 1, "fast-fail skipped launching the full re-verify playtest")
        write(self.work, "tools/extra.py", FIXED_CODE)
        ready = self.verified()
        self.assertEqual(ready["status"], "ready")
        self.assertEqual(len(self.played), 2, "full re-verification still ran after the fast-fail was repaired")

    def test_a_finding_that_main_logged_meanwhile_does_not_hold_the_fixes(self) -> None:
        late = flow.make_finding("Python Quality", "PY-3", "HIGH", "tools/late.py:2", "Broken.", "Fix it.")
        for logged, status in ((True, "ready"), (False, "repair")):
            with self.subTest(logged=logged):
                self.setUp()
                self.begin_fix()
                self.assertEqual(self.command("verify")["status"], "checking")
                debt = "# Debt\n\n## Unresolved Blockers\n\n"
                debt += f"- [ ] Late <!-- td:pr-9:late covers:{flow.finding_id(late)} -->\n" if logged else ""
                self.move_main_elsewhere({"tools/calc.py": GOOD_CODE + "\n", "docs/tech-debt.md": debt})
                self.assertEqual(self.command("verify")["status"], "checking", "main moved, so the check starts over")
                path = self.run_dir / "check.json"
                check = state_mod.load_json(path)
                check["gates"]["findings"].append(late)
                flow.write_json(path, check)
                self.assertEqual(self.command("verify")["status"], status)

    def test_workers_cannot_loosen_the_rules(self) -> None:
        self.begin_fix()
        write(self.work, "quality-gates/run_gates.py", "print('fine')\n")
        write(self.work, "docs/decisions.md", "Anything goes.\n")
        ready = self.verified()
        self.assertEqual(ready["undoneEdits"], ["docs/decisions.md", "quality-gates/run_gates.py"])

    def test_unseen_before_never_merges_broken_compile_or_skipped_game_check(self) -> None:
        compile_err = {"status": "broken", "findings": [flow.make_finding(
            "playtest", "PT-BUILD", "CRITICAL", "Source/MurimGame/Lamp.txt:1",
            "The game does not compile.", "Fix the compile error.",
        )]}
        self.begin_fix({"status": "unavailable", "reason": "Host busy"}, compile_err)
        self.assertEqual(self.verified()["status"], "repair", "unseenBefore must never discard a broken compile")

        self.setUp()
        self.begin_fix({}, {"status": "skipped", "reason": "Wrongly skipped"})
        held = self.verified()
        self.assertEqual(held["status"], "held", "game-touching fix must hold if re-verify playtest is skipped")

    def test_visual_steps_skipped_without_new_problem_holds_merge(self) -> None:
        old_cpp = flow.make_finding("playtest", "PT-TEST", "HIGH", "Source/MurimGame/Lamp.txt:1", "Old test fails.", "Fix it.")
        self.begin_fix(
            {"status": "played", "findings": [old_cpp]},
            {"status": "played", "findings": [old_cpp], "visualStepsSkipped": True},
        )
        held = self.verified()
        self.assertEqual(held["status"], "held")
        self.assertIn("visual checks", held["reason"])


if __name__ == "__main__":
    unittest.main()
