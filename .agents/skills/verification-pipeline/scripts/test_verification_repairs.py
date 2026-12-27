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
from flow_fixture import TUPLE_ASSERT, git, write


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

    def move_main_elsewhere(self, files: dict[str, str | bytes]) -> None:
        """Main moves from another checkout, so the nightly worktree and its open edits stay as they are."""
        other = self.root / "other"
        git(self.root, "clone", "-q", "-c", "core.autocrlf=false", str(self.origin), str(other))
        for key, value in (("user.name", "Other"), ("user.email", "o@example.com")):
            git(other, "config", key, value)
        for rel, content in files.items():
            write(other, rel, content)
        git(other, "commit", "-qam", "main moved")
        git(other, "push", "-q", "origin", "HEAD:main")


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

    def test_a_new_blocking_gate_finding_goes_back(self) -> None:
        self.begin_fix()
        write(self.work, "tools/extra.py", TUPLE_ASSERT)
        result = self.verified()
        self.assertEqual((result["status"], result["workers"][0]["files"]), ("repair", ["tools/extra.py"]))

    def test_workers_cannot_loosen_the_rules(self) -> None:
        self.begin_fix()
        write(self.work, "quality-gates/run_gates.py", "print('fine')\n")
        write(self.work, "docs/decisions.md", "Anything goes.\n")
        ready = self.verified()
        self.assertEqual(ready["undoneEdits"], ["docs/decisions.md", "quality-gates/run_gates.py"])


if __name__ == "__main__":
    unittest.main()
