"""Additional coverage tests for issues_pipeline.py CLI, guards, and error paths."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import issues_pipeline as pipeline


def _make_config(state_file: str, repo: str = "zunsxl/the-winds-of-murim") -> dict:
    return {
        "project": {"repository": repo, "defaultBase": "main"},
        "issuesPipeline": {
            "dispatch": {
                "allowedAuthors": ["zunsxl"],
                "createdSince": "2026-12-26T02:32:36Z",
                "stateFile": state_file,
                "maxDispatchAttempts": 2,
                "retryCooldownSeconds": 60,
            }
        },
        "releasePipeline": {
            "dispatch": {
                "targetBase": "main",
                "allowedAuthors": ["zunsxl"],
            }
        },
    }


def _make_issue(repo: str = "zunsxl/the-winds-of-murim", number: int = 301, **overrides: object) -> dict:
    base: dict = {
        "number": number,
        "id": 9001,
        "user": {"type": "User", "login": "zunsxl"},
        "html_url": f"https://github.com/{repo}/issues/{number}",
        "created_at": "2026-12-26T02:32:36Z",
        "state": "open",
        "locked": False,
        "title": "Sample bug",
        "body": "Repro details",
    }
    base.update(overrides)
    return base


class TestIssuesPipelineCoverage(unittest.TestCase):
    def setUp(self) -> None:
        # Match the resolved production ROOT; CI temp paths can use 8.3 short names (RUNNER~1).
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.trusted = self.tmp / "trusted"
        (self.trusted / ".agents").mkdir(parents=True)
        self.state_path = self.tmp / "outside" / "issues.sqlite3"
        self.config = _make_config(str(self.state_path))
        self._write_config(self.config)
        self.issue = _make_issue()

    def _write_config(self, cfg: dict) -> None:
        (self.trusted / ".agents" / "orchestrator.json").write_text(
            json.dumps(cfg), encoding="utf-8", newline="\n"
        )

    def _run_main(self, argv: list[str]) -> dict:
        out = io.StringIO()
        with (
            mock.patch.object(pipeline, "ROOT", self.trusted),
            mock.patch.object(sys, "argv", ["issues_pipeline.py", *argv]),
            contextlib.redirect_stdout(out),
        ):
            pipeline.main()
        return json.loads(out.getvalue())

    def test_output_strips_trailing_crlf(self) -> None:
        text = pipeline.output(sys.executable, "-c", "import sys; sys.stdout.write('ok\\r\\n')")
        self.assertEqual(text, "ok")

    def test_wakeup_rejects_empty_prompt_file(self) -> None:
        empty_prompt = self.tmp / "EMPTY_WAKE.md"
        empty_prompt.write_text("   \n\t\n", encoding="utf-8")
        with mock.patch.object(pipeline, "WAKE_PROMPT", empty_prompt):
            with self.assertRaisesRegex(ValueError, "Missing Issues Pipeline wakeup prompt"):
                pipeline.wakeup(100, "retry")

    def test_eligible_and_revision_handle_none_and_non_string_body(self) -> None:
        policy = self.config["issuesPipeline"]["dispatch"]
        repo = self.config["project"]["repository"]
        no_body = _make_issue(body=None)
        self.assertTrue(pipeline.eligible(no_body, repo, policy))
        self.assertEqual(pipeline.revision(no_body), pipeline.revision(_make_issue(body="")))
        self.assertFalse(pipeline.eligible(_make_issue(body=123), repo, policy))

    def test_finish_rejects_invalid_pr_combinations(self) -> None:
        with contextlib.closing(pipeline.connect(self.state_path)) as db:
            policy = self.config["issuesPipeline"]["dispatch"]
            claim = pipeline.select(db, {301: pipeline.revision(self.issue)}, policy, True, 100)
            bad_cases = [
                ("published", None),
                ("published", 0),
                ("published", -5),
                ("blocked", 12),
                ("retry", 12),
            ]
            for status, pr in bad_cases:
                with self.subTest(status=status, pr=pr):
                    with self.assertRaisesRegex(ValueError, "positive PR number"):
                        pipeline.finish(db, policy, 301, claim["leaseToken"], status, pr)

    def test_inspect_rejects_mismatched_number_and_empty_login(self) -> None:
        with contextlib.closing(pipeline.connect(self.state_path)) as db:
            policy = self.config["issuesPipeline"]["dispatch"]
            with mock.patch.object(pipeline.time, "time", return_value=100):
                claim = pipeline.select(db, {301: pipeline.revision(self.issue)}, policy, True, 100)
                wrong_num = _make_issue(number=999)
                with mock.patch.object(pipeline, "output", return_value=json.dumps(wrong_num)):
                    with self.assertRaisesRegex(ValueError, "ineligible"):
                        pipeline.inspect_issue(db, self.config, 301, claim["leaseToken"])

                replies = [
                    json.dumps(self.issue),
                    json.dumps({"closedByPullRequestsReferences": []}),
                    "",
                ]
                with mock.patch.object(pipeline, "output", side_effect=replies):
                    with self.assertRaisesRegex(ValueError, "identity"):
                        pipeline.inspect_issue(db, self.config, 301, claim["leaseToken"])

    def test_verify_rejects_invalid_trusted_sha(self) -> None:
        (self.trusted / ".trusted-manifest.json").write_text(
            json.dumps({"trustedSha": "not-a-sha"}), encoding="utf-8"
        )
        with (
            contextlib.closing(pipeline.connect(self.state_path)) as db,
            mock.patch.object(pipeline, "ROOT", self.trusted),
        ):
            with self.assertRaisesRegex(ValueError, "Invalid trusted revision"):
                pipeline.verify(db, self.config, 301, "tok")

    def test_checked_head_accepts_ssh_remote_and_blocks_exact_protected_file(self) -> None:
        base_sha = "a" * 40
        head_sha = "b" * 40
        repo = self.config["project"]["repository"]
        ssh_outputs = [
            f"git@github.com:{repo}.git",
            "issues-pipeline/issue-301-abc",
            "",
            f"{head_sha} {base_sha}",
            "tools/fix.py",
            "fix: resolve bug",
        ]
        with mock.patch.object(pipeline, "output", side_effect=ssh_outputs):
            self.assertEqual(
                pipeline.checked_head(self.config, base_sha, "issues-pipeline/issue-301-abc"),
                head_sha,
            )

        protected_outputs = [
            f"git@github.com:{repo}",
            "issues-pipeline/issue-301-abc",
            "",
            f"{head_sha} {base_sha}",
            "VERSION",
        ]
        with mock.patch.object(pipeline, "output", side_effect=protected_outputs):
            with self.assertRaisesRegex(ValueError, "protected"):
                pipeline.checked_head(self.config, base_sha, "issues-pipeline/issue-301-abc")

    def test_main_rejects_relative_or_inside_root_state_file(self) -> None:
        for bad_state in ("relative/queue.sqlite3", str(self.trusted / "inside.sqlite3")):
            with self.subTest(state=bad_state):
                self._write_config(_make_config(bad_state))
                with self.assertRaisesRegex(ValueError, "outside the trusted snapshot"):
                    self._run_main(["plan"])

    def test_main_dispatches_all_cli_subcommands(self) -> None:
        digest = pipeline.revision(self.issue)
        with mock.patch.object(pipeline.time, "time", return_value=200):
            with mock.patch.object(pipeline, "open_issues", return_value={301: digest}):
                planned = self._run_main(["plan"])
                self.assertEqual((planned["action"], planned["number"]), ("dispatch", 301))
                claimed = self._run_main(["claim"])
                self.assertEqual((claimed["action"], claimed["number"]), ("claimed", 301))

            token = claimed["leaseToken"]
            inspect_replies = [
                json.dumps(self.issue),
                json.dumps({"closedByPullRequestsReferences": []}),
                "zunsxl",
            ]
            with mock.patch.object(pipeline, "output", side_effect=inspect_replies):
                inspected = self._run_main(["inspect", "--issue", "301", "--lease-token", token])
            self.assertEqual(inspected["number"], 301)
            self.assertEqual(inspected["publisher"], "zunsxl")

            verify_result = {
                "head": claimed["branch"],
                "headSha": "c" * 40,
                "base": "main",
                "draft": False,
                "publisher": "zunsxl",
                "closingLine": "Closes #301",
            }
            with mock.patch.object(pipeline, "verify", return_value=verify_result) as mock_verify:
                verified = self._run_main(["verify", "--issue", "301", "--lease-token", token])
            self.assertEqual(verified, verify_result)
            mock_verify.assert_called_once()

            finished = self._run_main(
                ["finish", "--issue", "301", "--lease-token", token, "--status", "published", "--pr", "44"]
            )
            self.assertEqual((finished["number"], finished["status"], finished["pr"]), (301, "published", 44))

    def test_cli_entrypoint_formats_value_error_cleanly(self) -> None:
        env = {**os.environ, "HOME": str(self.tmp), "USERPROFILE": str(self.tmp)}
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS_DIR / "issues_pipeline.py"), "finish", "--issue", "1",
             "--lease-token", "missing", "--status", "published"],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            timeout=15,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Issues Pipeline stopped:", proc.stderr)


if __name__ == "__main__":
    unittest.main()
