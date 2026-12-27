"""End-to-end tests for the remediation thread: prepare, the workers' edits, verify and finish."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import release_pipeline_flow as flow
import release_pipeline_state as state_mod
from flow_fixture import BRANCH, GOOD_CODE, TRAILER, TUPLE_ASSERT, FlowCase, finding, git, write


class RemediationTest(FlowCase):
    def test_one_pass_fixes_logs_the_rest_pushes_and_merges(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT, "tools/other.py": TUPLE_ASSERT})
        main_sha = self.move_main({"docs/note.md": "note\n"})
        sha, token, plan = self.start_remediation([
            finding("tools/check.py"), finding("tools/other.py"), finding("tools/other.py", "PY-1"),
        ])
        self.assertEqual(plan["status"], "ready")
        self.assertEqual([w["target"]["model"] for w in plan["workers"]], ["claude-opus-5-6"] * 2)
        worker = next(w for w in plan["workers"] if w["files"] == ["tools/check.py"])
        brief = Path(re.search(r"Read (.+?) in full", worker["task"]).group(1)).read_text(encoding="utf-8")
        for text in ("implementer.md", "docs/decisions.md#repository-review", "tools/check.py", "Do not commit"):
            self.assertIn(text, brief)
        self.assertIn("- `tools/other.py`", brief.split("## Off limits")[1].split("## Findings")[0])

        write(self.work, "tools/check.py", "def check(value: int) -> int:\n    return value\n")
        result = self.verify(sha, token, "--note", "tools/other.py=The caller relies on it = always true.")
        self.assertEqual((result["status"], result["findingsBefore"], result["findingsLeft"]), ("ready", 3, 2), result)
        head = result["expectedHeadSha"]
        self.assertEqual(self.github.head(self.github.prs[5]), head)
        self.assertEqual(git(self.origin, "merge-base", head, "main"), main_sha, "the pushed head contains the latest main")
        debt = git(self.origin, "show", f"{head}:docs/tech-debt.md")
        self.assertIn("PY-3", debt)
        self.assertIn("The caller relies on it = always true.", debt)
        self.assertIn(TRAILER, git(self.origin, "log", "-1", "--format=%B", head))
        self.assertEqual(self.verify(sha, token), result, "a second call reports the same pass, it does not start another")

        self.github.merge(5)
        self.assertEqual(self.finish(sha, token, "merged")["outcome"], "merged")
        body = self.github.comments[0][1]
        self.assertIn("before the fixes: 3. After: 2.", body)
        self.assertIn("tools/other.py", body)

    def test_a_finished_thread_wakes_the_queue_only_when_a_pr_waits(self) -> None:
        for waiting, dispatched in ((False, []), (True, ["queue"])):
            with self.subTest(waiting=waiting):
                self.setUp()
                self.push_change({"tools/check.py": TUPLE_ASSERT})
                sha, token, _ = self.start_remediation([finding("tools/check.py")])
                self.verify(sha, token)
                if waiting:
                    self.push_change({"tools/calc.py": GOOD_CODE + "\n"}, branch="feat/next")
                    self.push_change({"tools/calc.py": GOOD_CODE + "\n\n"}, branch="feat/merging")
                    self.github.open_pr(6, "feat/next")
                    self.github.open_pr(7, "feat/merging")
                    self.github.add_report(7, [])
                    merging = self.run_flow("next")
                self.github.merge(5)
                self.finish(sha, token, "merged")
                self.assertEqual(self.github.dispatched, dispatched)
                if waiting:
                    lease = state_mod.load_state(self.pipe.state_path)["prs"]["7"]["lease"]
                    self.assertEqual(lease["token"], merging["leaseToken"], "what the dispatcher is doing now is left alone")

    def test_workers_cannot_change_the_rules_that_judge_them(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT, "quality-gates/limits.py": "LIMIT = 1\n", "docs/decisions.md": "# Decisions\n"})
        sha, token, _ = self.start_remediation([finding("tools/check.py")])
        write(self.work, "tools/check.py", "VALUE = 1\n")
        write(self.work, "quality-gates/limits.py", "LIMIT = 99\n")
        write(self.work, "quality-gates/extra.py", "EXTRA = 1\n")
        write(self.work, "docs/decisions.md", "WAIVED: PY-F-001\n")
        result = self.verify(sha, token)
        self.assertEqual(result["undoneEdits"], ["docs/decisions.md", "quality-gates/extra.py", "quality-gates/limits.py"])
        self.assertEqual(git(self.origin, "show", f"{result['expectedHeadSha']}:quality-gates/limits.py"), "LIMIT = 1")
        self.assertFalse((self.work / "quality-gates/extra.py").exists())

    def test_a_pr_about_the_gates_can_have_its_gates_fixed(self) -> None:
        self.push_change({"quality-gates/check.py": TUPLE_ASSERT})
        sha, token, _ = self.start_remediation([finding("quality-gates/check.py")])
        write(self.work, "quality-gates/check.py", "VALUE = 1\n")
        self.assertEqual(self.verify(sha, token)["findingsLeft"], 0)

    def test_new_files_in_the_locally_ignored_agents_folder_are_committed(self) -> None:
        self.push_change({".agents/tool.py": TUPLE_ASSERT})
        write(self.work, ".git/info/exclude", ".agents\n__pycache__/\n")
        sha, token, _ = self.start_remediation([finding(".agents/tool.py")])
        write(self.work, ".agents/tool.py", "from helper import VALUE\n\nprint(VALUE)\n")
        write(self.work, ".agents/helper.py", "VALUE = 1\n")
        write(self.work, ".agents/__pycache__/helper.pyc", b"cache")
        head = self.verify(sha, token)["expectedHeadSha"]
        self.assertEqual(
            git(self.origin, "ls-tree", "-r", "--name-only", head, ".agents").splitlines(), [".agents/helper.py", ".agents/tool.py"]
        )

    def test_a_fix_that_adds_a_security_problem_is_never_pushed(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT})
        sha, token, _ = self.start_remediation([finding("tools/check.py")])
        write(self.work, "tools/check.py", "import os\n\n\ndef run(name: str) -> None:\n    os.system(name)\n")
        result = self.verify(sha, token)
        self.assertEqual(result["status"], "unsafe", result)
        self.assertEqual(self.github.head(self.github.prs[5]), sha)
        write(self.work, "tools/check.py", "VALUE = 1\n")
        self.assertEqual(self.verify(sha, token)["status"], "ready")

    def test_someone_elses_push_stops_the_run_untouched(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT})
        sha, token, _ = self.start_remediation([finding("tools/check.py")])
        other = self.root / "other"
        git(self.root, "clone", "-q", "-b", BRANCH, str(self.origin), str(other))
        write(other, "tools/new.py", "NEW = 1\n")
        git(other, "add", ".")
        git(other, "-c", "user.name=o", "-c", "user.email=o@example.com", "commit", "-qm", "author keeps working")
        git(other, "push", "-q", "origin", BRANCH)
        theirs = git(other, "rev-parse", "HEAD")
        self.assertEqual(self.verify(sha, token)["status"], "moved")
        self.assertEqual(self.github.head(self.github.prs[5]), theirs)
        self.assertEqual(self.finish(sha, token, "moved")["outcome"], "moved")

    def test_conflicts_are_resolved_in_the_same_pass(self) -> None:
        self.push_change({"tools/calc.py": GOOD_CODE + "\nPR = 1\n"})
        self.move_main({"tools/calc.py": GOOD_CODE + "\nMAIN = 1\n", "docs/note.md": "note\n"})
        sha, token, plan = self.start_remediation(flow.conflict_findings(["tools/calc.py"]))
        self.assertEqual(plan["conflicts"], ["tools/calc.py"])
        write(self.work, "tools/calc.py", GOOD_CODE + "\nPR = 1\nMAIN = 1\n")
        result = self.verify(sha, token)
        self.assertEqual((result["status"], result["findingsLeft"]), ("ready", 0), result)
        head = result["expectedHeadSha"]
        self.assertEqual(git(self.origin, "show", f"{head}:docs/note.md"), "note")
        self.assertIn("PR = 1\nMAIN = 1", git(self.origin, "show", f"{head}:tools/calc.py"))
        self.assertEqual(git(self.origin, "merge-base", head, "main"), git(self.origin, "rev-parse", "main"))

    def test_an_unresolved_conflict_holds_the_pr(self) -> None:
        for name, ours, theirs in (("tools/calc.py", "PR = 1\n", "MAIN = 1\n"), ("art/a.png", b"\x89PNG\0pr", b"\x89PNG\0main")):
            with self.subTest(name=name):
                self.setUp()
                self.push_change({name: ours})
                self.move_main({name: theirs})
                sha, token, _ = self.start_remediation(flow.conflict_findings([name]))
                result = self.verify(sha, token)
                self.assertEqual(result["status"], "held")
                self.assertIn(name, result["reason"])
                self.assertEqual(self.github.head(self.github.prs[5]), sha, "nothing is pushed")
                self.finish(sha, token, "held", result["reason"])
                self.assertIn("not merged", self.github.comments[0][1])
                self.assertEqual(self.run_flow("next")["waiting"], [{"pr": 5, "reason": "held"}])

    def test_a_gate_that_cannot_run_holds_the_pr(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT})
        sha, token, _ = self.start_remediation([finding("tools/check.py")])
        blocked = flow.make_finding("Config Integrity", "BLOCKED", "BLOCKED", "", "Missing VERSION.", "Restore it.")
        with mock.patch.object(flow, "rerun_gates", return_value=[blocked]):
            result = self.verify(sha, token)
        self.assertEqual(result["status"], "held")
        self.assertIn("Missing VERSION", result["reason"])

    def hand_over(self) -> tuple[str, str]:
        """Dispatch on this device, then continue on the laptop as its new thread would."""
        self.push_change({"tools/check.py": TUPLE_ASSERT})
        self.github.open_pr(5, BRANCH)
        self.github.add_report(5, [finding("tools/check.py")])
        step = self.run_flow("next")
        self.run_flow("attach", "--pr", "5", "--lease-token", step["leaseToken"], "--thread-id", "t", "--device", "LAPTOP", "--environment-id", "e")
        self.home = self.config_path
        self.on_device("laptop")
        return step["headSha"], step["leaseToken"]

    def back_home(self) -> None:
        self.config_path = self.home

    def test_another_device_does_the_whole_pass_and_the_dispatcher_hears_of_it(self) -> None:
        sha, token = self.hand_over()
        git(self.work, "config", "--unset", "user.name")
        lease = ("--pr", "5", "--lease-token", token, "--head-sha", sha)
        with mock.patch.dict("os.environ", {"GIT_CONFIG_GLOBAL": str(self.root / "none"), "GIT_CONFIG_NOSYSTEM": "1"}):
            self.assertEqual(self.run_flow("prepare", *lease, "--repo", str(self.work))["status"], "ready")
            write(self.work, "tools/check.py", "VALUE = 1\n")
            result = self.verify(sha, token)
        self.assertEqual(result["status"], "ready", result)
        self.assertEqual(git(self.origin, "log", "-1", "--format=%an <%ae>", result["expectedHeadSha"]), "zunsxl <7+zunsxl@users.noreply.github.com>")
        self.finish(sha, token, "held", "GitHub refused the merge.")
        self.assertEqual(self.github.dispatched, ["queue"], "another device cannot see the queue, so it always wakes the dispatcher")
        self.back_home()
        self.assertEqual(self.run_flow("threads"), {"threads": []})
        self.assertEqual(self.github.statuses[-1]["state"], "failure")
        self.assertEqual(len(self.github.comments), 1)

    def test_a_push_during_work_elsewhere_frees_the_pr_for_its_new_gates(self) -> None:
        sha, token = self.hand_over()
        self.run_flow("prepare", "--pr", "5", "--lease-token", token, "--head-sha", sha, "--repo", str(self.work))
        self.finish(sha, token, "moved")
        self.back_home()
        git(self.work, "reset", "-q", "--hard")
        self.push_change({"tools/calc.py": GOOD_CODE + "\n"})
        self.github.add_report(5, [])
        self.assertEqual(self.run_flow("next")["action"], "merge")

    def test_a_thread_given_up_for_dead_cannot_push_from_another_device(self) -> None:
        sha, token = self.hand_over()
        lease = ("--pr", "5", "--lease-token", token, "--head-sha", sha, "--repo", str(self.work))
        self.run_flow("prepare", *lease)
        laptop = self.config_path
        self.back_home()
        self.finish(sha, token, "failed", "The thread stopped answering.")
        write(self.work, "tools/check.py", "VALUE = 1\n")
        self.config_path = laptop
        self.run_flow("verify", *lease, code=2)
        self.run_flow("prepare", *lease, code=2)
        self.assertEqual(self.github.head(self.github.prs[5]), sha)

    def test_a_replacement_thread_can_start_after_a_crash_and_the_old_one_is_locked_out(self) -> None:
        self.push_change({"tools/check.py": TUPLE_ASSERT})
        sha, token, _ = self.start_remediation([finding("tools/check.py")])
        later = state_mod.utc_now() + flow.dt.timedelta(minutes=flow.REMEDIATION_LEASE_MINUTES + 1)
        with mock.patch.object(state_mod, "utc_now", return_value=later):
            step = self.run_flow("next")
            self.assertEqual((step["action"], step["headSha"]), ("remediate", sha))
            self.run_flow("verify", "--pr", "5", "--lease-token", token, "--head-sha", sha, "--repo", str(self.work), code=2)
            plan = self.run_flow(
                "prepare", "--pr", "5", "--lease-token", step["leaseToken"], "--head-sha", sha, "--repo", str(self.work)
            )
        self.assertEqual(plan["status"], "ready")


if __name__ == "__main__":
    unittest.main()
