"""Whole nights of the verification pipeline, from the first commit to the merged pull request."""

from __future__ import annotations

import datetime as dt
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from night_fixture import FIXED_CODE, GAME_FINDING, REPO_ROOT, NightCase  # first: it finds the release scripts

import flow_fixture as fixture
import release_pipeline_flow as flow
import release_pipeline_state as state_mod
import verification_pipeline as night
from flow_fixture import TUPLE_ASSERT, git, write


CLAIM = {
    "severity": "HIGH", "location": "tools/fine.py:2", "message": "The total ignores negative prices entirely.",
    "scenario": "A refund of minus five in the list is summed as if it were a purchase.",
    "proof": "tools/fine.py line 2 sums the list without looking at the sign.", "fix": "Reject negative prices before summing.",
}


class FullNightTest(NightCase):
    def test_a_defect_goes_from_commit_to_merged_labelled_pr(self) -> None:
        self.move_main({"tools/broken.py": TUPLE_ASSERT, "Content/Data/Lamps.json": '{"schemaVersion": 1}\n'})
        self.begin()
        # All three stages are under way after one command: two in the background, the council and the auditor as delegates.
        self.assertEqual(self.started["inBackground"], ["gates", "playtest"])
        self.assertEqual(len(self.started["delegates"]), 4)
        self.assertEqual(
            {d["target"]["model"] for d in self.started["delegates"][:3]}, {"gpt-6.3-astra", "gemini-4-neon", "claude-opus-5-6"})
        self.assertEqual(self.command("wait", "--stage", "gates")["status"], "done")
        self.assertEqual(self.command("wait", "--stage", "playtest")["status"], "played")
        self.review()
        self.audit([GAME_FINDING])
        self.assertEqual(self.command("ballot")["delegates"], [])

        plan = self.command("collect")
        self.assertEqual(plan["status"], "fix")
        self.assertEqual({w["target"]["model"] for w in plan["workers"]}, {"claude-opus-5-6"})
        self.assertEqual({w["target"]["options"]["effort"] for w in plan["workers"]}, {"high"})
        self.assertEqual({w["fallback"]["model"] for w in plan["workers"]}, {"gpt-6.3-astra"})
        self.assertLessEqual(len(plan["workers"]), 3)
        owned = [path for worker in plan["workers"] for path in worker["files"]]
        self.assertEqual(len(owned), len(set(owned)), "two workers own one file")

        write(self.work, "tools/broken.py", FIXED_CODE)
        write(self.work, "Content/Data/Lamps.json", '{"schemaVersion": 1, "colour": "amber"}\n')
        ready = self.verified()
        self.assertEqual(ready["status"], "ready", ready)
        self.assertEqual(self.played[0], ("before", False))
        self.assertTrue(self.played[1][0].startswith("after-") and self.played[1][1], "the fixed game was not played again")
        pr = self.github.prs[ready["pr"]]
        self.assertEqual(pr["labels"], ["[VERIFICATION]"])
        self.assertTrue(pr["title"].startswith("[VERIFICATION] "))
        self.assertEqual(self.github.labels, ["[VERIFICATION]"])
        self.assertNotIn(str(self.root), pr["body"])
        # The gates on GitHub leave the pipeline's own commits alone, and so does the next night.
        message = git(self.work, "log", "-1", "--format=%B")
        self.assertTrue(self.pipe.is_pipeline_commit(message))
        self.merge_pr(ready)
        done = self.command("finish", "--outcome", "merged")
        self.assertEqual((done["outcome"], done["incomplete"]), ("merged", []))
        self.assertIsNone(self.state()["lease"])
        self.assertEqual(self.state()["last"]["main"]["outcome"], "merged")

    def test_a_quiet_day_opens_no_pull_request(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.quiet_audit()
        self.assertEqual(self.command("collect")["status"], "clean")
        self.assertEqual(self.command("finish", "--outcome", "clean")["outcome"], "clean")
        self.assertEqual(self.github.prs, {})
        self.assertEqual(self.night("start", "--repo", str(self.work))["action"], "idle")

    def test_what_stays_open_is_logged_and_still_merges(self) -> None:
        self.move_main({"tools/broken.py": TUPLE_ASSERT})
        self.begin()
        self.review()
        taste = {**GAME_FINDING, "message": "The square feels empty at noon.", "owner": True}
        self.audit([GAME_FINDING, taste])
        self.command("collect")
        write(self.work, "tools/broken.py", FIXED_CODE)
        self.command("verify", "--open", "VC-unknown=It vanished.", code=2)
        ready = self.verified("--open", f"{flow.finding_id(GAME_FINDING)}=The lamp colour needs a new material.")
        self.assertEqual(ready["status"], "ready")
        debt = git(self.work, "show", "HEAD:docs/tech-debt.md")
        self.assertIn("The lamp colour needs a new material.", debt)
        self.assertIn("The square feels empty at noon.", debt)
        self.assertIn(f"PR #{ready['pr']}", debt)
        self.assertNotIn("broken.py", debt)

    def test_findings_for_the_owner_alone_still_reach_tech_debt(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE, "Content/Data/Lamps.json": '{"schemaVersion": 1}\n'})
        self.begin()
        self.review()
        self.audit([{**GAME_FINDING, "owner": True}])
        plan = self.command("collect")
        self.assertEqual((plan["status"], plan["workers"], plan["forTheOwner"]), ("log", [], 1))
        ready = self.verified()
        self.assertEqual(ready["status"], "ready", ready)
        self.assertIn("ART-1", git(self.work, "show", "HEAD:docs/tech-debt.md"))
        self.assertEqual(len(self.played), 1, "nothing in the game changed, so it is not played again")

    def test_council_findings_need_two_seats(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.review({"codex": [CLAIM]})
        self.audit()
        ballot = self.command("ballot")
        self.assertEqual(len(ballot["delegates"]), 2)
        head = state_mod.load_json(self.run_dir / "context.json")["headSha"]
        listed = state_mod.load_json(self.run_dir / "council" / "ballots.json")["findings"][0]["id"]
        for seat, vote in (("antigravity", "reject"), ("claude", "confirm")):
            reason = "I read the function and followed its only caller to check this claim."
            self.submit("votes", {"headSha": head, "votes": [{"id": listed, "vote": vote, "reason": reason}]}, seat)
        plan = self.command("collect")
        self.assertEqual((plan["status"], plan["findings"]), ("fix", 1))
        brief = (self.run_dir / "worker-1.md").read_text(encoding="utf-8")
        self.assertIn("ignores negative prices", brief)


class StageTest(NightCase):
    def test_a_dead_stage_is_reported_and_the_night_counts_as_incomplete(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE, "Content/Data/Lamps.json": '{"schemaVersion": 1}\n'})
        self.games = [{"status": "unavailable", "reason": "No graphics card."}]
        self.begin()
        self.quiet_audit()
        plan = self.command("collect")
        self.assertEqual((plan["status"], plan["incomplete"]), ("clean", ["live playtest"]))
        self.assertIn("did not run", " ".join(plan["notes"]))
        self.command("finish", "--outcome", "clean")
        self.assertEqual(self.state()["last"], {}, "the next run must cover these commits again")
        self.assertEqual(self.night("start", "--repo", str(self.work))["action"], "launch")

    def test_wait_notices_a_process_that_died(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        (self.run_dir / "gates.json").unlink()
        self.assertEqual(self.command("wait", "--stage", "gates", "--seconds", "0", code=night.STILL_WORKING)["status"], "working")
        flow.write_json(self.run_dir / "gates.started.json", {"at": "2026-01-01T00:00:00Z"})
        self.assertEqual(self.command("wait", "--stage", "gates", "--seconds", "0")["status"], "error")
        self.quiet_audit()
        self.assertEqual(self.command("collect")["status"], "retry")
        self.assertEqual(self.command("collect")["status"], "clean")

    def test_nothing_is_collected_before_the_council_voted(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.review({"codex": [CLAIM]})
        self.audit()
        self.night("collect", "--run-dir", str(self.run_dir), code=2)

    def test_only_an_empty_council_is_incomplete(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.audit()
        self.assertEqual(self.command("collect")["incomplete"], ["council review"])

    def test_a_merge_that_github_refused_becomes_a_draft(self) -> None:
        self.move_main({"tools/broken.py": TUPLE_ASSERT})
        self.begin()
        self.quiet_audit()
        self.command("collect")
        write(self.work, "tools/broken.py", FIXED_CODE)
        ready = self.verified()
        self.assertEqual(self.command("finish", "--outcome", "merged")["outcome"], "failed")
        self.assertTrue(self.github.prs[ready["pr"]]["isDraft"])
        self.assertEqual(self.state()["last"], {})

    def test_a_replaced_run_leaves_its_finished_pr_alone(self) -> None:
        self.move_main({"tools/broken.py": TUPLE_ASSERT})
        first = self.begin()
        self.quiet_audit()
        self.command("collect")
        write(self.work, "tools/broken.py", FIXED_CODE)
        ready = self.verified()
        before = (self.run_dir / "run.json").read_bytes()
        idle = self.night("start", "--repo", str(self.work), "--replace", first["token"])
        self.assertIn("release pipeline merges it", idle["reason"])
        self.command("finish", "--outcome", "failed", code=2)
        self.assertFalse(self.github.prs[ready["pr"]]["isDraft"], "the release pipeline is merging it")
        self.assertEqual((self.run_dir / "run.json").read_bytes(), before)

    def test_a_delegate_that_never_starts_cannot_stall_the_night(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE, "Content/Data/Lamps.json": '{"schemaVersion": 1}\n'})
        self.begin()
        self.review(seats=("antigravity", "claude"))
        waiting = self.command("wait", "--stage", "reviews", "--seconds", "0", code=night.STILL_WORKING)
        self.assertEqual(waiting["missing"], ["codex", "art auditor"])
        self.audit()
        self.assertEqual(self.command("ballot")["missingSeats"], ["codex"])
        self.assertEqual(self.command("wait", "--stage", "votes", "--seconds", "0")["status"], "done")
        plan = self.command("collect")
        self.assertEqual((plan["status"], plan["incomplete"]), ("clean", []))
        self.assertIn("Skipped without input: codex", " ".join(plan["notes"]))

    def test_non_game_diff_skips_playtest_and_art_audit_cleanly(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.assertEqual(self.started["inBackground"], ["gates"])
        self.assertEqual(self.started["skipped"], ["playtest", "art-audit"])
        self.assertEqual(len(self.started["delegates"]), 3)
        self.assertEqual(self.played, [])
        self.assertEqual(self.command("wait", "--stage", "playtest")["status"], "skipped")
        self.review()
        self.assertEqual(self.command("ballot")["delegates"], [])
        plan = self.command("collect")
        self.assertEqual((plan["status"], plan["incomplete"]), ("clean", []))
        self.assertIn("Live playtest: skipped", " ".join(plan["notes"]))
        done = self.command("finish", "--outcome", "clean")
        self.assertEqual((done["outcome"], done["incomplete"]), ("clean", []))
        self.assertEqual(done["timings"]["playtestStatus"], "skipped")

    def test_council_vote_short_circuits_immediately_on_two_of_three_agreement(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.review({"codex": [CLAIM]})
        ballot = self.command("ballot")
        self.assertEqual(len(ballot["delegates"]), 2)
        head = state_mod.load_json(self.run_dir / "context.json")["headSha"]
        listed = state_mod.load_json(self.run_dir / "council" / "ballots.json")["findings"][0]["id"]
        reason = "I read tools/fine.py:2 and confirmed negative values are summed unchecked."
        self.submit("votes", {"headSha": head, "votes": [{"id": listed, "vote": "confirm", "reason": reason}]}, "claude")
        waited = self.command("wait", "--stage", "votes", "--seconds", "0")
        self.assertEqual(waited["status"], "done")
        self.assertTrue(waited["shortCircuited"])
        self.assertEqual(waited["cancelSeats"], ["antigravity"])
        plan = self.command("collect")
        self.assertEqual((plan["status"], plan["findings"]), ("fix", 1))

    def test_council_vote_waits_for_third_seat_when_split(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.review({"codex": [CLAIM]})
        self.command("ballot")
        head = state_mod.load_json(self.run_dir / "context.json")["headSha"]
        listed = state_mod.load_json(self.run_dir / "council" / "ballots.json")["findings"][0]["id"]
        reason = "I read tools/fine.py:2 and could not reproduce the claimed refund path."
        self.submit("votes", {"headSha": head, "votes": [{"id": listed, "vote": "reject", "reason": reason}]}, "claude")
        waiting = self.command("wait", "--stage", "votes", "--seconds", "0", code=night.STILL_WORKING)
        self.assertEqual(waiting["missing"], ["antigravity"])
        self.assertEqual(waiting["cancelSeats"], [])
        confirm = "I read tools/fine.py:2 and confirmed negative prices pass straight through."
        self.submit("votes", {"headSha": head, "votes": [{"id": listed, "vote": "confirm", "reason": confirm}]}, "antigravity")
        done = self.command("wait", "--stage", "votes", "--seconds", "0")
        self.assertEqual((done["status"], done["shortCircuited"], done["confirmedCount"]), ("done", False, 1))

    def test_wait_audit_signals_ballot_while_playtest_is_still_running(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE, "Content/Data/Lamps.json": '{"schemaVersion": 1}\n'})
        self.begin()
        (self.run_dir / "playtest-before.json").unlink()
        self.review({"codex": [CLAIM]})
        snap = self.command("wait", "--stage", "audit", "--seconds", "0", code=night.STILL_WORKING)
        self.assertTrue(snap["councilReadyForBallot"])
        self.assertEqual(snap["status"], "working")
        self.assertEqual(snap["playtest"], "working")
        self.assertEqual(snap["gates"], "done")

    def test_wait_audit_requires_ballot_before_done_even_on_non_game_diff(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.review()
        snap = self.command("wait", "--stage", "audit", "--seconds", "0", code=night.STILL_WORKING)
        self.assertTrue(snap["councilReadyForBallot"])
        self.assertEqual(snap["status"], "working")
        self.command("ballot")
        done = self.command("wait", "--stage", "audit", "--seconds", "0")
        self.assertEqual(done["status"], "done")
        self.assertTrue(done["votesDone"])

    def test_strict_per_stage_timeout_flags_overdue_council(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        flow.write_json(self.run_dir / "council.started.json", {"at": "2026-01-01T00:00:00Z"})
        waiting = self.command("wait", "--stage", "council", "--seconds", "0", code=night.STILL_WORKING)
        self.assertTrue(waiting["timedOut"])
        self.assertEqual(waiting["timeoutMinutes"], 6)

    def test_consecutive_overdue_audit_polls_do_not_crash(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        flow.write_json(self.run_dir / "council.started.json", {"at": "2026-01-01T00:00:00Z"})
        first = self.command("wait", "--stage", "audit", "--seconds", "0", code=night.STILL_WORKING)
        second = self.command("wait", "--stage", "audit", "--seconds", "0", code=night.STILL_WORKING)
        self.assertIn("council", first["timedOutStages"])
        self.assertIn("council", second["timedOutStages"])
        stored = state_mod.load_json(self.run_dir / "timeout-notified.json")
        self.assertIn("council", stored["stages"])

    def test_art_audit_clock_waits_for_playtest_completion(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE, "Content/Data/Lamps.json": '{"schemaVersion": 1}\n'})
        self.begin()
        (self.run_dir / "playtest-before.json").unlink()
        flow.write_json(self.run_dir / "art-audit.started.json", {"at": "2026-01-01T00:00:00Z"})
        during_play = self.command("wait", "--stage", "audit", "--seconds", "0", code=night.STILL_WORKING)
        self.assertNotIn("art-audit", during_play["timedOutStages"])
        during_art_wait = self.command("wait", "--stage", "art-audit", "--seconds", "0", code=night.STILL_WORKING)
        self.assertFalse(during_art_wait["timedOut"])
        flow.write_json(self.run_dir / "playtest-before.json", {
            "status": "played", "findings": [], "captures": [], "finishedAt": "2026-01-01T00:00:00Z",
        })
        after_play = self.command("wait", "--stage", "audit", "--seconds", "0", code=night.STILL_WORKING)
        self.assertIn("art-audit", after_play["timedOutStages"])

    def test_skipped_council_seat_completes_audit_and_restarted_prepare_clears_votes(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.submit("council", {
            "headSha": state_mod.load_json(self.run_dir / "context.json")["headSha"],
            "coverage": "Read all changed lines in tools/fine.py.", "findings": [],
        }, "codex")
        self.submit("council", {
            "headSha": state_mod.load_json(self.run_dir / "context.json")["headSha"],
            "coverage": "Read all changed lines in tools/fine.py.", "findings": [],
        }, "claude")
        # Antigravity is abandoned via skip-seat; councilReadyForBallot fires immediately before ballot is opened.
        self.command("skip-seat", "--stage", "council", "--seat", "antigravity", "--reason", "exhausted")
        pre_ballot = self.command("wait", "--stage", "audit", "--seconds", "0", code=night.STILL_WORKING)
        self.assertTrue(pre_ballot["councilReadyForBallot"])
        self.assertEqual(pre_ballot["councilMissing"], [])
        self.command("ballot")
        done = self.command("wait", "--stage", "audit", "--seconds", "0")
        self.assertEqual(done["status"], "done")
        self.assertEqual(done["councilMissing"], [])
        # Restarting prepare clears stale votes.started.json and timeout-notified.json.
        flow.write_json(self.run_dir / "timeout-notified.json", {"stages": ["council"]})
        self.command("prepare", "--repo", str(self.work))
        self.assertFalse((self.run_dir / "votes.started.json").exists())
        self.assertFalse((self.run_dir / "timeout-notified.json").exists())

    def test_collect_rejects_unresolved_ballot_and_failed_voters_keep_quorum(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.review({"codex": [CLAIM]})
        self.command("ballot")
        # Collecting before voters finish or are recorded via skip-seat must be refused.
        self.command("collect", code=2)
        # Startup-cancelled voters recorded as 'failed' resolve the ballot without dropping quorum below 2.
        self.command("skip-seat", "--stage", "votes", "--seat", "claude", "--reason", "failed")
        self.command("skip-seat", "--stage", "votes", "--seat", "antigravity", "--reason", "failed")
        plan = self.command("collect")
        self.assertEqual(plan["status"], "clean")

    def test_collect_after_vote_deadline_preserves_explicit_exhaustion(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.review({"codex": [CLAIM]})
        self.command("ballot")
        self.command("skip-seat", "--stage", "votes", "--seat", "claude", "--reason", "exhausted")
        self.command("skip-seat", "--stage", "votes", "--seat", "antigravity", "--reason", "exhausted")
        # Simulate collecting after the 4-minute vote budget elapsed (e.g. while art-audit ran).
        flow.write_json(self.run_dir / "votes.started.json", {"at": "2026-01-01T00:00:00Z"})
        plan = self.command("collect")
        self.assertEqual((plan["status"], plan["findings"]), ("fix", 1), "explicit exhaustion must not be overwritten by timed_out")
        states = state_mod.load_json(self.run_dir / "council" / "seat-states.json")["votes"]
        self.assertEqual(states, {"claude": "exhausted", "antigravity": "exhausted"})

    def test_partial_playtest_marks_night_incomplete_and_preserves_watermark(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE, "Content/Data/Lamps.json": '{"schemaVersion": 1}\n'})
        self.games = [{"status": "played", "partial": True, "reason": "Part of the playtest is missing. Time up."}]
        self.begin()
        self.quiet_audit()
        plan = self.command("collect")
        self.assertEqual((plan["status"], plan["incomplete"]), ("clean", ["live playtest"]))
        self.command("finish", "--outcome", "clean")
        self.assertEqual(self.state()["last"], {}, "partial playtest must not advance the coverage watermark")

    def test_rename_out_of_source_still_triggers_playtest_and_cpp_tests(self) -> None:
        base_with_source = self.move_main({"Source/MurimCore/Private/MurimClockModel.cpp": "// clock v1\n" * 20})
        git(self.work, "mv", "Source/MurimCore/Private/MurimClockModel.cpp", "docs/archived_clock.txt")
        git(self.work, "commit", "-q", "-m", "move clock out of Source")
        git(self.work, "push", "-q", "origin", "HEAD:main")
        self.begin("--since", base_with_source)
        self.assertTrue(self.started["scope"]["needsPlaytest"])
        self.assertTrue(self.started["scope"]["needsBuild"])
        self.assertTrue(self.started["scope"]["needsCppTests"])

    def test_timed_out_voters_in_pipeline_preserve_quorum(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.review({"codex": [CLAIM]})
        self.command("ballot")
        flow.write_json(self.run_dir / "votes.started.json", {"at": "2026-01-01T00:00:00Z"})
        waiting = self.command("wait", "--stage", "votes", "--seconds", "0", code=night.STILL_WORKING)
        self.assertTrue(waiting["timedOut"])
        plan = self.command("collect")
        self.assertEqual(plan["status"], "clean", "timed-out voters must never confirm a 1-seat claim")

    def test_gates_timeout_preserves_static_gate_findings(self) -> None:
        self.move_main({"tools/broken.py": TUPLE_ASSERT})
        self.begin()
        pipe = night.Verification(self.config_path)
        run = night.load_run(self.run_dir)
        real_runner = flow.run_gate_runner

        def timeout_only_ti(repo: Any, gates: Any, *scope: Any, **kwargs: Any) -> dict[str, Any]:
            if list(gates) == ["test-impact"]:
                raise night.subprocess.TimeoutExpired(cmd=["test-impact"], timeout=10)
            return real_runner(repo, gates, *scope, **kwargs)

        with mock.patch.object(flow, "run_gate_runner", side_effect=timeout_only_ti):
            res = night.run_gates(pipe, self.work, run, timeout_sec=60)
        self.assertEqual(res["status"], "done")
        self.assertTrue(any(f["check"] == "PY-3" for f in res["findings"]), "static gate findings survived test-impact timeout")
        self.assertTrue(any(f["severity"] == "BLOCKED" and f["gate"] == "Test Impact" for f in res["findings"]))

    def test_a_silent_run_shows_how_long_it_has_been_quiet(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        self.assertEqual(self.night("start", "--repo", str(self.work))["quietMinutes"], 0)
        state = self.state()
        state["lease"]["expiresAt"] = state_mod.iso_after(state_mod.utc_now(), minutes=300)
        (self.root / "night.json").write_text(json.dumps(state), encoding="utf-8")
        self.assertEqual(self.night("start", "--repo", str(self.work))["quietMinutes"], 180)
        self.command("pause", "--seconds", "0")
        self.assertEqual(self.night("start", "--repo", str(self.work))["quietMinutes"], 0)

    def test_a_reviewer_cannot_leave_edits_behind(self) -> None:
        self.move_main({"tools/broken.py": TUPLE_ASSERT})
        self.begin()
        self.quiet_audit()
        write(self.work, "tools/stray.py", fixture.GOOD_CODE)
        write(self.work, "tools/calc.py", "")
        self.command("collect")
        self.assertEqual(git(self.work, "status", "--porcelain"), "")

    def test_a_bad_report_is_refused_with_the_reason(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        self.begin()
        file = self.root / "bad.json"
        file.write_text('{"findings": "none"}', encoding="utf-8")
        for stage, seat in (("council", "codex"), ("art-audit", "")):
            self.command("submit", "--stage", stage, "--seat", seat, "--file", str(file), code=2)


class StartTest(NightCase):
    def test_nothing_new_means_no_thread(self) -> None:
        idle = self.night("start", "--repo", str(self.work))
        self.assertEqual((idle["action"], self.state()["lease"]), ("idle", None))

    def test_the_pipelines_own_fixes_are_not_audited_alone(self) -> None:
        self.push_change({"tools/fine.py": fixture.GOOD_CODE}, branch="main",
                         message="fix\n\nRelease-Pipeline: release-pipeline\nVerification-Pipeline: nightly")
        self.assertEqual(self.night("start", "--repo", str(self.work))["action"], "idle")

    def test_one_run_at_a_time_and_a_dead_one_is_replaced(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        first = self.begin()
        busy = self.night("start", "--repo", str(self.work))
        self.assertEqual((busy["action"], busy["threadId"], busy["token"]), ("busy", "thread-1", first["token"]))
        again = self.night("start", "--repo", str(self.work), "--replace", first["token"], "--reason", "It was interrupted.")
        self.assertEqual(again["action"], "launch")
        self.assertIn("replaced", str(self.fails("collect")))
        idle = self.night("start", "--repo", str(self.work), "--replace", again["token"])
        self.assertIn("attempts", idle["reason"])

    def test_an_exhausted_coordinator_hands_over_to_its_fallback(self) -> None:
        self.move_main({"tools/fine.py": fixture.GOOD_CODE})
        first = self.begin()
        self.assertEqual(first["launch"]["modelSelection"]["model"], "claude-opus-5-6")
        second = self.night("start", "--repo", str(self.work), "--replace", first["token"], "--outcome", "exhausted")
        self.assertEqual(second["launch"]["modelSelection"]["model"], "gpt-6.3-astra")

    def test_a_dead_runs_draft_is_closed(self) -> None:
        self.move_main({"tools/broken.py": TUPLE_ASSERT})
        first = self.begin()
        self.quiet_audit()
        self.command("collect")
        write(self.work, "tools/broken.py", FIXED_CODE)
        ready = self.verified()
        self.github.prs[ready["pr"]]["isDraft"] = True
        git(self.work, "checkout", "-q", "main")
        self.night("start", "--repo", str(self.work), "--replace", first["token"])
        self.assertEqual(self.github.prs[ready["pr"]]["state"], "CLOSED")

    def test_an_audit_in_the_afternoon_does_not_cancel_the_next_midnight(self) -> None:
        pipe = night.Verification(self.config_path)
        midnight = dt.datetime(2026, 12, 28).astimezone()
        afternoon = state_mod.iso_after(midnight, hours=-7)
        self.assertFalse(night.is_since_midnight(pipe, afternoon, midnight + dt.timedelta(seconds=5)))
        self.assertTrue(night.is_since_midnight(pipe, afternoon, midnight - dt.timedelta(minutes=1)))
        ended = state_mod.iso_after(midnight, hours=2)
        self.assertTrue(night.is_since_midnight(pipe, ended, midnight + dt.timedelta(hours=4)), "the recheck has nothing to do")

    def test_a_missed_night_is_caught_up(self) -> None:
        repo, now = self.work, state_mod.utc_now()
        old = git(repo, "rev-parse", "origin/main")
        for days, name in ((2, "a"), (1.5, "b"), (0.1, "c")):
            stamp = (now - dt.timedelta(days=days)).isoformat()
            with mock.patch.dict("os.environ", {"GIT_COMMITTER_DATE": stamp}):
                self.move_main({f"tools/{name}.py": fixture.GOOD_CODE})
        head = git(repo, "rev-parse", "origin/main")
        self.assertEqual(night.range_start(repo, head, now, 24, {}), git(repo, "rev-parse", f"{head}~1"))
        verified = {"headSha": head, "at": state_mod.iso_after(now)}
        self.assertEqual(night.range_start(repo, head, now, 24, verified), head, "nothing is audited twice")
        last = {"headSha": old, "at": state_mod.iso_after(now, days=-3)}
        self.assertEqual(night.range_start(repo, head, now, 24, last), old)
        self.assertEqual(night.range_start(repo, head, now, 24, {**last, "at": "2026-01-01T00:00:00Z"}), git(repo, "rev-parse", f"{head}~1"))

    def test_a_run_by_hand_can_name_its_first_commit(self) -> None:
        start = git(self.work, "rev-parse", "origin/main")
        self.move_main({"tools/a.py": fixture.GOOD_CODE})
        self.night("start", "--repo", str(self.work), "--since", "f" * 40, code=2)
        self.begin("--since", start)
        self.assertEqual(state_mod.load_json(self.run_dir / "context.json")["baseSha"], start)

    def test_a_drill_audits_and_merges_into_its_own_branch(self) -> None:
        self.push_change({"tools/broken.py": TUPLE_ASSERT}, branch="verification-drill/one")
        action = self.begin("--base", "verification-drill/one")
        self.assertEqual(action["launch"]["workspaceStrategy"]["baseRef"], "origin/verification-drill/one")
        self.quiet_audit()
        self.command("collect")
        write(self.work, "tools/broken.py", FIXED_CODE)
        ready = self.verified()
        self.assertEqual(self.github.prs[ready["pr"]]["baseRefName"], "verification-drill/one")

    def fails(self, name: str) -> str:
        with self.assertRaises(flow.PipelineStop) as caught:
            args = night.build_parser().parse_args(["--config", str(self.config_path), name, "--run-dir", str(self.run_dir)])
            args.func(args)
        return str(caught.exception)


class RunbookTest(unittest.TestCase):
    def test_the_two_skill_copies_match(self) -> None:
        copies = [REPO_ROOT / root / "skills/verification-pipeline/SKILL.md" for root in (".agents", ".claude")]
        self.assertEqual(*(path.read_bytes().replace(b"\r\n", b"\n") for path in copies))

    def test_every_status_the_script_prints_is_explained(self) -> None:
        text = (REPO_ROOT / ".agents/skills/verification-pipeline/SKILL.md").read_text(encoding="utf-8")
        for status in ("fix", "log", "clean", "retry", "checking", "conflict", "repair", "unsafe", "ready", "held"):
            self.assertIn(f"| `{status}` |", text)

    def test_the_schedule_is_midnight_eastern(self) -> None:
        config = json.loads((REPO_ROOT / ".agents/orchestrator.json").read_text(encoding="utf-8"))
        schedule = config["verificationPipeline"]["schedule"]
        self.assertEqual((schedule["timeOfDay"], schedule["timeZone"], schedule["windowHours"]), ("00:00", "America/New_York", 24))


if __name__ == "__main__":
    unittest.main()
