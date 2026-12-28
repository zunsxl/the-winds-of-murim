"""End-to-end tests for the wake-up webhook, the sweep, the dispatcher, the worker split and the runbooks."""

from __future__ import annotations

import hashlib
import hmac
import http.server
import json
import re
import sys
import threading
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import release_pipeline_flow as flow
import release_pipeline_state as state_mod
from flow_fixture import BRANCH, GOOD_CODE, REPO_ROOT, TRAILER, TUPLE_ASSERT, FlowCase, finding


class WebhookTest(FlowCase):
    def serve(self, statuses: list[int]) -> tuple[str, list[tuple[dict[str, str], bytes]]]:
        seen: list[tuple[dict[str, str], bytes]] = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                seen.append((dict(self.headers), self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(statuses[min(len(seen), len(statuses)) - 1])
                self.end_headers()

            def log_message(self, *_args: Any) -> None:
                return

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{server.server_port}/hook", seen

    def notify(self, url: str, code: int = 0) -> None:
        env = {"T3_WEBHOOK_URL": url, "T3_WEBHOOK_SECRET": "s3cret", "GITHUB_RUN_ID": "12", "GITHUB_RUN_ATTEMPT": "2"}
        with mock.patch.dict("os.environ", env), mock.patch.object(flow.time, "sleep"):
            self.run_flow("notify", "--pr", "5", code=code)

    def test_the_wake_up_is_signed_and_retried(self) -> None:
        url, seen = self.serve([500, 202])
        self.notify(url)
        headers, body = seen[-1]
        self.assertEqual(len(seen), 2)
        self.assertEqual(headers["X-T3-Signature"], "sha256=" + hmac.new(b"s3cret", body, hashlib.sha256).hexdigest())
        self.assertEqual(json.loads(body), {
            "action": "synchronize", "deliveryId": "12-2", "prNumber": 5, "repository": "zunsxl/the-winds-of-murim",
        })

    def test_the_wake_up_outlasts_a_t3_restart(self) -> None:
        url, seen = self.serve([503] * 40 + [202])
        self.notify(url)
        self.assertEqual(len({json.loads(body)["deliveryId"] for _, body in seen}), 1, "T3 drops repeats by this ID")
        self.assertEqual(len(seen), 41)
        self.assertLess(sum(flow.PATIENT_PAUSES_SEC) + 21 * len(flow.PATIENT_PAUSES_SEC), 3 * 3600)

    def test_a_refused_or_unconfigured_webhook_fails_loudly(self) -> None:
        url, seen = self.serve([401])
        self.notify(url, code=2)
        self.assertEqual(len(seen), 1)
        self.notify("", code=2)


class ConflictTriggerTest(FlowCase):
    def rest_pr(self, sha: str, **overrides: Any) -> dict[str, Any]:
        repo = "zunsxl/the-winds-of-murim"
        return {
            "number": 5, "state": "open", "draft": False, "mergeable": False, "mergeable_state": "dirty",
            "user": {"login": "zunsxl"},
            "base": {"ref": "main", "repo": {"full_name": repo}},
            "head": {"ref": BRANCH, "sha": sha, "repo": {"full_name": repo}},
            **overrides,
        }

    def test_check_conflict_polls_until_mergeable_is_known(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.github.open_pr(5, BRANCH, mergeable="CONFLICTING")
        self.github.pull_responses[5] = [
            self.rest_pr(sha, mergeable=None, mergeable_state="unknown"),
            self.rest_pr(sha, mergeable=False, mergeable_state="dirty"),
        ]
        output = self.root / "output"
        with mock.patch.dict("os.environ", {"GITHUB_OUTPUT": str(output)}), mock.patch.object(flow.time, "sleep") as sleep:
            result = self.run_flow("check-conflict", "--pr", "5", "--head-sha", sha)
        self.assertEqual(result, {"conflict": True, "pr": 5, "headSha": sha})
        self.assertEqual(output.read_text(encoding="utf-8"), "conflict=true\n")
        self.assertEqual(sleep.call_count, 1)

    def test_check_conflict_ignores_mergeable_draft_fork_moved_and_foreign_prs(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.github.open_pr(5, BRANCH)
        cases = [
            ("mergeable", self.rest_pr(sha, mergeable=True, mergeable_state="clean"), "mergeable"),
            ("draft", self.rest_pr(sha, draft=True), "draft"),
            ("fork", self.rest_pr(sha, head={"ref": BRANCH, "sha": sha, "repo": {"full_name": "someone/fork"}}), "fork"),
            ("author", self.rest_pr(sha, user={"login": "stranger"}), "author_not_allowed"),
            ("closed", self.rest_pr(sha, state="closed"), "closed"),
            ("moved", self.rest_pr("b" * 40), "moved"),
        ]
        for label, payload, expected_reason in cases:
            with self.subTest(label=label):
                output = self.root / f"out-{label}"
                self.github.pull_responses[5] = [payload]
                with mock.patch.dict("os.environ", {"GITHUB_OUTPUT": str(output)}):
                    result = self.run_flow("check-conflict", "--pr", "5", "--head-sha", sha)
                self.assertEqual(result, {"conflict": False, "pr": 5, "reason": expected_reason})
                self.assertEqual(output.read_text(encoding="utf-8"), "conflict=false\n")


class SweepTest(FlowCase):
    def test_it_starts_skipped_gates_and_wakes_t3_for_stranded_prs_only(self) -> None:
        self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.push_change({"tools/calc.py": GOOD_CODE + "\n\n"}, branch="feat/other")
        self.github.open_pr(5, BRANCH)
        self.github.open_pr(6, BRANCH, isDraft=True)
        self.github.open_pr(7, "feat/other")
        self.github.add_report(7, [])
        noon = state_mod.parse_iso_utc("2026-12-26T12:00:00Z")
        for minutes, woken in ((5, []), (40, [7]), (120, []), (190, [7]), (25 * 60, [])):
            with self.subTest(minutes=minutes), mock.patch.object(flow, "wake_dispatcher") as wake:
                now = noon + flow.dt.timedelta(minutes=minutes)
                with mock.patch.object(state_mod, "utc_now", return_value=now):
                    result = self.run_flow("sweep")
                self.assertEqual(result, {"gatesStarted": [5], "dispatcherWokenFor": woken})
                self.assertEqual(wake.called, bool(woken))
        self.assertEqual(self.github.dispatched, ["pr=5"] * 5)

    def test_sweep_wakes_t3_for_conflicting_prs_without_starting_gates(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        held_sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n\n"}, branch="feat/held")
        self.github.open_pr(5, BRANCH, mergeable="CONFLICTING", updatedAt="2026-12-26T11:40:00Z")
        self.github.open_pr(6, "feat/held", mergeable="CONFLICTING", updatedAt="2026-12-26T11:40:00Z")
        self.github.statuses.append({
            "sha": held_sha, "state": "failure", "context": flow.STATUS_CONTEXT, "description": "held: unresolved [deadbeef]",
        })
        self.assertNotEqual(sha, held_sha)
        noon = state_mod.parse_iso_utc("2026-12-26T12:00:00Z")
        with mock.patch.object(flow, "wake_dispatcher") as wake, mock.patch.object(state_mod, "utc_now", return_value=noon):
            result = self.run_flow("sweep")
        self.assertEqual(result, {"gatesStarted": [], "dispatcherWokenFor": [5]})
        wake.assert_called_once()
        self.assertEqual(self.github.dispatched, [])


class NextTest(FlowCase):
    def test_a_clean_pr_is_merged_by_the_dispatcher_without_a_thread_or_comment(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [])
        step = self.run_flow("next")
        self.assertEqual((step["action"], step["expectedHeadSha"], step["method"]), ("merge", sha, "merge"))
        self.assertNotIn("launch", step)
        lost, step = step, self.run_flow("next")
        self.assertEqual((step["action"], step["pr"]), ("merge", 5), "a run that ended early does not strand the PR")
        self.assertNotEqual(step["leaseToken"], lost["leaseToken"])
        self.github.merge(5)
        self.assertEqual(self.finish(sha, step["leaseToken"], "merged")["outcome"], "merged")
        self.assertEqual((self.github.comments, self.github.dispatched), ([], []))
        self.assertEqual(self.run_flow("next"), {"action": "idle", "retryInSeconds": 0, "waiting": []})

    def test_findings_open_one_thread_and_never_hold_up_a_clean_pr(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT})
        self.push_change({"tools/calc.py": GOOD_CODE + "\n"}, branch="feat/clean")
        self.github.open_pr(5, BRANCH)
        self.github.open_pr(6, "feat/clean")
        self.github.add_report(5, [finding("tools/check.py"), finding("tools/check.py", "PY-5", "MEDIUM")])
        self.github.add_report(6, [])
        clean = self.run_flow("next")
        self.assertEqual((clean["action"], clean["pr"]), ("merge", 6))
        self.github.merge(6)
        self.finish(clean["expectedHeadSha"], clean["leaseToken"], "merged", number=6)
        step = self.run_flow("next")
        launch = step["launch"]
        self.assertEqual((step["action"], step["pr"], launch["title"]), ("remediate", 5, "Fix PR #5: 2 gate findings"))
        self.assertEqual(launch["workspaceStrategy"]["baseRef"], f"origin/{BRANCH}")
        self.assertEqual(launch["modelSelection"]["instanceId"], self.pipe.cfg["coordinator"]["providerInstanceId"])
        for detail in (step["headSha"], step["leaseToken"], "a" * 40, "SKILL.md"):
            self.assertIn(detail, launch["message"])
        self.assertNotIn(str(self.trusted), launch["message"], "the thread may run on a device without this folder")
        lost, step = step, self.run_flow("next")
        self.assertEqual((step["action"], step["pr"]), ("remediate", 5), "a launch that never happened is offered again")
        attempts = state_mod.load_state(self.pipe.state_path)["prs"]["5"]["shas"][step["headSha"]]["attempts"]
        self.assertEqual(attempts, 1, "and does not use up an attempt")
        self.run_flow("attach", "--pr", "5", "--lease-token", step["leaseToken"], "--thread-id", "t", "--device", "DESKTOP")
        self.run_flow("attach", "--pr", "5", "--lease-token", lost["leaseToken"], "--thread-id", "t", "--device", "LAPTOP", code=2)
        self.assertEqual((step["needsDesktop"], step["busyDevices"]), (False, {}))
        self.assertEqual(self.run_flow("next")["action"], "idle")

    def test_advisory_findings_alone_are_still_findings(self) -> None:
        self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [finding("tools/calc.py", "PY-5", "LOW")])
        self.assertEqual(self.run_flow("next")["action"], "remediate")

    def test_only_this_repositorys_finished_reports_count(self) -> None:
        self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.github.open_pr(5, BRANCH)
        self.assertIn("not finished", self.run_flow("next")["waiting"][0]["reason"])
        self.github.add_report(5, [], fork=True)
        self.assertIn("not finished", self.run_flow("next")["waiting"][0]["reason"])
        self.github.add_report(5, [], pr=99)
        self.assertIn("does not belong", self.run_flow("next")["waiting"][0]["reason"])
        self.github.add_report(5, [], result="error", error="runner died")
        self.assertIn("runner died", self.run_flow("next")["waiting"][0]["reason"])

    def test_a_clean_report_against_an_old_main_is_refreshed_once(self) -> None:
        self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [])
        self.move_main({"docs/note.md": "note\n"})
        for _ in range(2):
            self.assertEqual(self.run_flow("next")["action"], "idle")
        self.assertEqual(self.github.dispatched, ["pr=5"])
        self.github.add_report(5, [])
        self.assertEqual(self.run_flow("next")["action"], "merge")

    def test_a_spent_pass_merges_with_logged_leftovers_but_a_conflict_is_still_rescued(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT}, message=f"fix\n\n{TRAILER}")
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [finding("tools/check.py")])
        self.assertEqual(self.run_flow("next")["action"], "merge")
        self.github.merge(5)

        self.push_change({"tools/check.py": TUPLE_ASSERT}, branch="feat/stuck", message=f"fix\n\n{TRAILER}")
        self.github.open_pr(6, "feat/stuck")
        self.github.add_report(6, [*flow.conflict_findings(["tools/check.py"]), finding("tools/check.py")])
        step = self.run_flow("next")
        self.assertEqual((step["action"], step["launch"]["title"]), ("remediate", "Fix PR #6: 1 conflicting file"))
        self.assertEqual(self.github.comments, [])

    def test_a_spent_pass_is_held_when_a_gate_cannot_run(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT}, message=f"fix\n\n{TRAILER}")
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [flow.make_finding("Config Integrity", "BLOCKED", "BLOCKED", "", "Missing VERSION.", "Restore it.")])
        for _ in range(2):
            self.assertEqual(self.run_flow("next")["action"], "idle")
        self.assertEqual([number for number, _ in self.github.comments], [5])
        self.assertIn("Missing VERSION", self.github.comments[0][1])

    def test_repeated_merge_failures_end_in_one_comment(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [])
        start = state_mod.utc_now()
        for attempt in range(3):
            with mock.patch.object(state_mod, "utc_now", return_value=start + flow.dt.timedelta(minutes=5 * attempt)):
                step = self.run_flow("next")
                self.assertEqual(step["action"], "merge")
                outcome = self.finish(sha, step["leaseToken"], "merged", "GitHub refused the merge.")["outcome"]
        self.assertEqual(outcome, "held", "GitHub says the PR is open, so a claimed merge is a failure")
        self.assertEqual(len(self.github.comments), 1)

    def test_a_thread_that_died_is_listed_released_and_replaced(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT})
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [finding("tools/check.py")])
        step = self.run_flow("next")
        self.assertEqual(self.run_flow("threads"), {"threads": []}, "nothing to check before the thread is attached")
        self.run_flow(
            "attach", "--pr", "5", "--lease-token", step["leaseToken"], "--thread-id", "thread-1", "--device", "LAPTOP", "--environment-id", "env-2"
        )
        dead = self.run_flow("threads")["threads"][0]
        self.assertEqual((dead["pr"], dead["threadId"], dead["headSha"]), (5, "thread-1", step["headSha"]))
        self.assertEqual((dead["device"], dead["environmentId"]), ("LAPTOP", "env-2"))
        self.finish(dead["headSha"], dead["leaseToken"], "failed", "T3 could not create its worktree.")
        self.assertEqual(self.run_flow("threads"), {"threads": []})
        idle = self.run_flow("next")
        self.assertEqual(idle["action"], "idle")
        self.assertTrue(0 < idle["retryInSeconds"] <= 121, idle)
        later = state_mod.utc_now() + flow.dt.timedelta(seconds=idle["retryInSeconds"] + 1)
        with mock.patch.object(state_mod, "utc_now", return_value=later):
            self.assertEqual(self.run_flow("next")["action"], "remediate")
        self.assertEqual(self.github.comments, [])

    def test_a_coordinator_without_usage_is_replaced_by_its_fallback_and_costs_no_attempt(self) -> None:
        sha = self.push_change({"tools/check.py": TUPLE_ASSERT})
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [finding("tools/check.py")])
        first = self.pipe.cfg["coordinator"]
        start = state_mod.utc_now()
        for slot in (first, first["fallback"]):
            step = self.run_flow("next")
            self.assertEqual(step["launch"]["modelSelection"]["instanceId"], slot["providerInstanceId"])
            self.assertEqual(step["launch"]["modelSelection"]["model"], slot["model"])
            self.assertEqual(self.finish(sha, step["leaseToken"], "exhausted", "Usage limit reached")["outcome"], "exhausted")
        idle = self.run_flow("next")
        self.assertEqual(idle["action"], "idle")
        self.assertIn("no usage left", idle["waiting"][0]["reason"])
        self.assertEqual(self.github.comments, [], "the PR waits, it is not held")
        entry = state_mod.load_state(self.pipe.state_path)["prs"]["5"]["shas"][sha]
        self.assertEqual(entry["attempts"], 0)
        later = start + flow.dt.timedelta(minutes=self.pipe.dispatch["usageCooldownMinutes"] + 1)
        with mock.patch.object(state_mod, "utc_now", return_value=later):
            step = self.run_flow("next")
        self.assertEqual(step["launch"]["modelSelection"]["instanceId"], first["providerInstanceId"])

    def test_an_exhausted_coordinator_never_blocks_a_clean_merge(self) -> None:
        self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [])
        with mock.patch.object(flow, "available_coordinator", return_value=None):
            self.assertEqual(self.run_flow("next")["action"], "merge")

    def test_the_dispatcher_knows_what_each_device_needs_and_is_doing(self) -> None:
        for number, path in ((5, "tools/check.py"), (6, "tools/art/check.py"), (7, "Source/MurimGame/Private/Walk.cpp")):
            self.push_change({"tools/check.py": TUPLE_ASSERT + "\n" * number}, branch=f"feat/{number}")
            self.github.open_pr(number, f"feat/{number}")
            self.github.add_report(number, [finding(path)])
        seen = []
        for device in ("LAPTOP", "DESKTOP", "DESKTOP"):
            step = self.run_flow("next")
            seen.append((step["pr"], step["needsDesktop"], step["busyDevices"]))
            self.run_flow("attach", "--pr", str(step["pr"]), "--lease-token", step["leaseToken"], "--thread-id", "t", "--device", device)
        self.assertEqual(seen, [(5, False, {}), (6, True, {"LAPTOP": 1}), (7, True, {"LAPTOP": 1, "DESKTOP": 1})])
        self.assertIn("fixing gate findings on DESKTOP", self.github.statuses[-1]["description"])
        self.assertEqual({s["state"] for s in self.github.statuses}, {"pending"})

    def test_a_conflicting_pr_dispatches_conflict_resolution_before_gates_run(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\nPR = 1\n"})
        self.move_main({"tools/calc.py": GOOD_CODE + "\nMAIN = 1\n"})
        self.github.open_pr(5, BRANCH, mergeable="CONFLICTING")
        step = self.run_flow("next")
        self.assertEqual(step["action"], "remediate")
        self.assertEqual(step["launch"]["title"], "Resolve conflicts on PR #5: merge conflicts with main")
        self.assertIn("so its quality gates can run", step["launch"]["message"])
        saved = state_mod.load_json(self.pipe.session_dir(5, sha) / "report.json")
        self.assertTrue(saved["conflictOnly"])

        spent_sha = self.push_change({"tools/calc.py": GOOD_CODE + "\nPR = 2\n"}, branch="feat/spent", message=f"fix\n\n{TRAILER}")
        self.github.open_pr(6, "feat/spent", mergeable="CONFLICTING")
        self.run_flow("attach", "--pr", "5", "--lease-token", step["leaseToken"], "--thread-id", "t", "--device", "DESKTOP")
        spent_step = self.run_flow("next")
        self.assertEqual(spent_step["action"], "remediate")
        self.assertEqual(spent_step["launch"]["title"], "Fix PR #6: gate findings")
        saved_spent = state_mod.load_json(self.pipe.session_dir(6, spent_sha) / "report.json")
        self.assertFalse(saved_spent["conflictOnly"])

    def test_the_t3_side_only_runs_from_a_trusted_snapshot(self) -> None:
        with mock.patch.object(flow, "TRUSTED_ROOT", self.root):
            self.run_flow("next", code=2)


class PlanTest(FlowCase):
    def plan(self, findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
        workers = flow.plan_workers(findings, self.pipe)
        files = [path for worker in workers for path in worker["files"]]
        self.assertEqual(len(files), len(set(files)), "two workers may never own the same file")
        self.assertEqual(sum(len(w["findings"]) for w in workers), len(findings))
        return workers

    def test_work_is_split_by_discipline_then_file_between_at_most_three(self) -> None:
        code = [finding(f"Source/MurimGame/Private/System{n}.cpp") for n in range(6)]
        art = [finding("tools/shuangjin/arch/hall.py"), finding("Content/Shuangjin/Meshes/SM_Hall.uasset")]
        roles = sorted(w["role"] for w in self.plan(code + art))
        self.assertEqual(roles, ["implementer", "implementer", "technical-artist"])
        self.assertEqual([w["role"] for w in self.plan(art)], ["technical-artist"] * 2)
        self.assertEqual(len(self.plan(code)), 3)
        self.assertEqual(len(self.plan(code[:1] * 9)), 1, "one file is one worker's job")
        self.assertEqual([w["role"] for w in self.plan([finding("")])], ["implementer"])

    def test_conflicts_and_their_files_go_to_one_escalation_worker_within_the_limit(self) -> None:
        conflicts = flow.conflict_findings(["Source/A.cpp", "Content/B.uasset"])
        others = [finding(f"tools/{n}.py") for n in range(4)] + [finding("tools/art/x.py")]
        workers = self.plan([*conflicts, finding("Source/A.cpp"), *others])
        self.assertEqual([w["role"] for w in workers], ["escalation", "implementer", "technical-artist"])
        self.assertEqual((workers[0]["files"], len(workers[0]["findings"])), (["Content/B.uasset", "Source/A.cpp"], 3))

    def test_a_duplicate_block_keeps_both_files_with_one_worker(self) -> None:
        shared = flow.make_finding("Code Quality", "CQ-7", "MEDIUM", "a.py:1..9", "Appears in: a.py:1..9, b.py:4..12.", "Share it.")
        workers = self.plan([finding("a.py"), finding("b.py"), shared, finding("c.py")])
        self.assertEqual(sorted(w["files"] for w in workers), [["a.py", "b.py"], ["c.py"]])

    def test_each_discipline_gets_the_model_the_owner_chose(self) -> None:
        slots = self.pipe.cfg["remediation"]
        self.assertEqual(self.pipe.cfg["maxParallelWorkers"], 3)
        self.assertEqual(
            (slots["technical-artist"]["providerInstanceId"], slots["technical-artist"]["model"],
             slots["technical-artist"]["options"]["reasoningEffort"]),
            ("codex", "gpt-6.3-astra", "high"),
        )
        self.assertEqual(
            (slots["implementer"]["providerInstanceId"], slots["implementer"]["model"], slots["implementer"]["options"]),
            ("claudeAgent", "claude-opus-5-6", {"effort": "high"}),
        )


class ContractTest(unittest.TestCase):
    """The runbooks and the workflow must describe the pipeline that the script implements."""

    skill = (SCRIPTS_DIR.parent / "SKILL.md").read_text(encoding="utf-8")
    dispatch = (SCRIPTS_DIR.parent / "DISPATCH.md").read_text(encoding="utf-8")
    workflow = (REPO_ROOT / ".github/workflows" / flow.WORKFLOW_FILE).read_text(encoding="utf-8")
    conflict_workflow = (REPO_ROOT / ".github/workflows" / flow.CONFLICT_TRIGGER_WORKFLOW_FILE).read_text(encoding="utf-8")

    def test_every_documented_command_parses(self) -> None:
        commands = re.findall(r"python -B \$flowScript ([^\r\n`]+)", self.skill + self.dispatch)
        self.assertEqual({c.split()[0] for c in commands}, {"next", "attach", "threads", "prepare", "verify", "finish"})
        for command in commands:
            filled = command.replace("@lease", "--pr 5 --lease-token t --head-sha s").replace("<outcome>", "held")
            filled = re.sub(r"'<[^>]*>'", "text", filled).replace("<pr>", "5")
            with self.subTest(command=command):
                flow.build_parser().parse_args(filled.split())

    def test_the_workflow_trusts_main_and_keeps_secrets_from_pr_code(self) -> None:
        gates, wake = self.workflow.split("\n  wake-t3:", 1)
        self.assertNotIn("secrets.", gates)
        self.assertNotIn("path: pr\n", wake)
        checkouts = re.findall(r"uses: actions/checkout@v4\n\s+with:\n\s+ref: (.+)\n\s+path: (.+)", self.workflow)
        self.assertEqual({path for ref, path in checkouts if ref == "main"}, {"trusted"})
        self.assertEqual([path for ref, path in checkouts if ref != "main"], ["pr"])
        self.assertIn("contents: read", gates)
        self.assertNotIn("contents: write", self.workflow)
        self.assertNotIn("pull_request_target:", self.workflow)
        sweep = self.workflow.split("\n  sweep:", 1)[1]
        self.assertIn("github.event_name == 'push'", sweep)
        self.assertNotIn("github.event_name == 'push'", gates + wake.split("\n  sweep:", 1)[0])
        self.assertIn("steps.gate.outputs.result == 'clean' || steps.gate.outputs.result == 'findings'", gates)
        self.assertIn(f"name: {flow.REPORT_PREFIX}${{{{ steps.pr.outputs.sha }}}}", gates)
        config = json.loads((REPO_ROOT / ".agents/orchestrator.json").read_text(encoding="utf-8"))
        self.assertEqual(config["releasePipeline"]["trigger"]["workflow"], f".github/workflows/{flow.WORKFLOW_FILE}")

    def test_the_conflict_trigger_workflow_never_checks_out_pr_code(self) -> None:
        self.assertIn("pull_request_target:", self.conflict_workflow)
        self.assertNotIn("contents: write", self.conflict_workflow)
        self.assertIn("contents: read", self.conflict_workflow)
        self.assertIn("pull-requests: read", self.conflict_workflow)
        checkouts = re.findall(r"uses: actions/checkout@v4\n\s+with:\n\s+ref: (.+)\n\s+path: (.+)", self.conflict_workflow)
        self.assertEqual(checkouts, [("main", "trusted")])
        self.assertNotIn("path: pr\n", self.conflict_workflow)
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", self.conflict_workflow)
        self.assertIn("!github.event.pull_request.draft", self.conflict_workflow)
        self.assertIn("check-conflict --pr", self.conflict_workflow)
        self.assertIn("notify --pr", self.conflict_workflow)

    def test_the_runbooks_keep_the_owners_rules(self) -> None:
        self.assertIn("docs/decisions.md#repository-review", self.skill)
        self.assertIn("one pass", self.skill)
        self.assertIn("docs/tech-debt.md", self.skill)
        self.assertIn("pull_request_merge", self.skill)
        self.assertIn("pull_request_merge", self.dispatch)
        self.assertIn("t3_thread_launch", self.dispatch)
        self.assertIn("escalation worker", self.skill)
        for retired in ("council seat", "Step 1E"):
            self.assertNotIn(retired, self.skill + self.dispatch)


if __name__ == "__main__":
    unittest.main()
