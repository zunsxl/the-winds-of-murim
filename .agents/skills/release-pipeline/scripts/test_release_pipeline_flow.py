"""End-to-end tests for the gates on GitHub, the wake-up webhook, the dispatcher and the runbooks."""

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
from flow_fixture import BRANCH, GOOD_CODE, GOOD_TEST, REPO_ROOT, TRAILER, TUPLE_ASSERT, FlowCase, finding, git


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

    def test_a_conflict_is_a_finding(self) -> None:
        sha = self.push_change({"tools/calc.py": "PR = 1\n"})
        self.move_main({"tools/calc.py": "MAIN = 1\n"})
        report = self.gate(sha, code=1)
        self.assertEqual(report["conflicts"], ["tools/calc.py"])
        self.assertEqual([f["check"] for f in report["findings"]].count("CONFLICT"), 1)
        self.assertFalse([f for f in report["findings"] if "has merge conflicts" in f["message"]])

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
        self.assertEqual(output.read_text(encoding="utf-8"), "notify=false\nnotify=true\n")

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

    def test_a_broken_runner_is_reported_as_an_error_not_as_clean(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        with mock.patch.object(flow, "run_gate_runner", side_effect=RuntimeError("runner died")):
            self.assertEqual(self.gate(sha, code=1)["result"], "error")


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

    def test_a_refused_or_unconfigured_webhook_fails_loudly(self) -> None:
        url, seen = self.serve([401])
        self.notify(url, code=2)
        self.assertEqual(len(seen), 1)
        self.notify("", code=2)


class SweepTest(FlowCase):
    def test_it_starts_skipped_gates_and_wakes_t3_for_stranded_prs_only(self) -> None:
        self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.push_change({"tools/calc.py": GOOD_CODE + "\n\n"}, branch="feat/other")
        self.github.open_pr(5, BRANCH)
        self.github.open_pr(6, BRANCH, isDraft=True)
        self.github.open_pr(7, "feat/other")
        self.github.add_report(7, [])
        noon = state_mod.parse_iso_utc("2026-12-26T12:00:00Z")
        for minutes, woken in ((5, []), (40, [7]), (200, [])):
            with self.subTest(minutes=minutes), mock.patch.object(flow, "wake_dispatcher") as wake:
                now = noon + flow.dt.timedelta(minutes=minutes)
                with mock.patch.object(state_mod, "utc_now", return_value=now):
                    result = self.run_flow("sweep")
                self.assertEqual(result, {"gatesStarted": [5], "dispatcherWokenFor": woken})
                self.assertEqual(wake.called, bool(woken))
        self.assertEqual(self.github.dispatched, ["pr=5"] * 3)


class NextTest(FlowCase):
    def test_a_clean_pr_is_merged_by_the_dispatcher_without_a_thread_or_comment(self) -> None:
        sha = self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [])
        step = self.run_flow("next")
        self.assertEqual((step["action"], step["expectedHeadSha"], step["method"]), ("merge", sha, "merge"))
        self.assertNotIn("launch", step)
        self.assertEqual(self.run_flow("next")["action"], "idle", "the lease stops a second merge")
        self.github.merge(5)
        self.assertEqual(self.finish(sha, step["leaseToken"], "merged")["outcome"], "merged")
        self.assertEqual((self.github.comments, self.github.dispatched), ([], []))
        self.assertEqual(self.run_flow("next"), {"action": "idle", "waiting": []})

    def test_findings_open_one_thread_and_never_hold_up_a_clean_pr(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT})
        self.push_change({"tools/calc.py": GOOD_CODE + "\n"}, branch="feat/clean")
        self.github.open_pr(5, BRANCH)
        self.github.open_pr(6, "feat/clean")
        self.github.add_report(5, [finding("tools/check.py"), finding("tools/check.py", "PY-5", "MEDIUM")])
        self.github.add_report(6, [])
        self.assertEqual((self.run_flow("next")["pr"]), 6)
        step = self.run_flow("next")
        launch = step["launch"]
        self.assertEqual((step["action"], step["pr"], launch["title"]), ("remediate", 5, "Fix PR #5: 2 gate findings"))
        self.assertEqual(launch["workspaceStrategy"]["baseRef"], f"origin/{BRANCH}")
        self.assertEqual(launch["modelSelection"]["instanceId"], self.pipe.cfg["coordinator"]["providerInstanceId"])
        for detail in (step["headSha"], step["leaseToken"], str(self.trusted), "SKILL.md"):
            self.assertIn(detail, launch["message"])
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

    def test_a_spent_pass_merges_with_logged_leftovers_but_not_over_a_conflict(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT}, message=f"fix\n\n{TRAILER}")
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [finding("tools/check.py")])
        self.assertEqual(self.run_flow("next")["action"], "merge")

        self.push_change({"tools/check.py": TUPLE_ASSERT}, branch="feat/stuck", message=f"fix\n\n{TRAILER}")
        self.github.open_pr(6, "feat/stuck")
        self.github.add_report(6, flow.conflict_findings(["tools/check.py"]))
        for _ in range(2):
            self.assertEqual(self.run_flow("next")["action"], "idle")
        self.assertEqual([number for number, _ in self.github.comments], [6])
        self.assertIn("still conflicts with main in tools/check.py", self.github.comments[0][1])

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

    def test_the_t3_side_only_runs_from_a_trusted_snapshot(self) -> None:
        with mock.patch.object(flow, "TRUSTED_ROOT", self.root):
            self.run_flow("next", code=2)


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
        return self.run_flow("next", "--repo", str(self.work))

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
        self.github.add_report(5, [], artOwed=["tools/unused.png"])
        self.assertEqual(self.next()["action"], "merge")
        self.assertEqual(pulled, ["tools/unused.png", "tools/tile.png"])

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

    def test_every_documented_command_parses(self) -> None:
        commands = re.findall(r"python -B \$flowScript ([^\r\n`]+)", self.skill + self.dispatch)
        self.assertEqual({c.split()[0] for c in commands}, {"next", "attach", "prepare", "verify", "finish"})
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
        self.assertIn(f"name: {flow.REPORT_PREFIX}${{{{ steps.pr.outputs.sha }}}}", gates)
        config = json.loads((REPO_ROOT / ".agents/orchestrator.json").read_text(encoding="utf-8"))
        self.assertEqual(config["releasePipeline"]["trigger"]["workflow"], f".github/workflows/{flow.WORKFLOW_FILE}")

    def test_the_runbooks_keep_the_owners_rules(self) -> None:
        self.assertIn("docs/decisions.md#repository-review", self.skill)
        self.assertIn("one pass", self.skill)
        self.assertIn("docs/tech-debt.md", self.skill)
        self.assertIn("pull_request_merge", self.skill)
        self.assertIn("pull_request_merge", self.dispatch)
        self.assertIn("t3_thread_launch", self.dispatch)
        for retired in ("council seat", "escalation worker", "Step 1E"):
            self.assertNotIn(retired, self.skill + self.dispatch)


if __name__ == "__main__":
    unittest.main()
