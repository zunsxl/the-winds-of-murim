"""Exercise the Issues Pipeline Actions step offline, including its exact signed bytes."""

import contextlib
import hashlib
import hmac
import http.client
import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ROOT / ".github/workflows/issues-pipeline-trigger.yml"
if str(ROOT / "quality-gates") not in sys.path:
    sys.path.insert(0, str(ROOT / "quality-gates"))
from gates.common import extract_workflow_python_heredocs  # noqa: E402


class TestIssuesTrigger(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text(encoding="utf-8")
        blocks, errors = extract_workflow_python_heredocs(self.workflow, require_heredoc=True)
        self.assertEqual(errors, [])
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.script = root / "trigger.py"
        self.script.write_text(blocks[0][1], encoding="utf-8")
        self.summary = root / "summary.md"
        self.env = {
            "GITHUB_STEP_SUMMARY": str(self.summary),
            "REPO_FULL": "zunsxl/the-winds-of-murim",
            "ISSUE_NUMBER": "101",
            "ISSUE_ACTION": "opened",
            "DELIVERY_ID": "9472-1",
            "T3_WEBHOOK_URL": "https://t3.invalid/hook/opaque-path?key=opaque-query",
            "T3_WEBHOOK_SECRET": "dummy-key",
        }

    def dispatch(self, *responses, **overrides):
        output = io.StringIO()
        with (
            mock.patch.dict(os.environ, {**self.env, **overrides}, clear=True),
            mock.patch.object(http.client, "HTTPSConnection") as connect,
            mock.patch("time.sleep") as sleep,
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(output),
            self.assertRaises(SystemExit) as result,
        ):
            connect.return_value.getresponse.side_effect = [
                mock.Mock(status=r) if isinstance(r, int) else r for r in responses
            ]
            runpy.run_path(str(self.script), run_name="__main__")
        for log in (output.getvalue(), self.summary.read_text(encoding="utf-8")):
            for private in ("opaque-path", "opaque-query", self.env["T3_WEBHOOK_SECRET"], "sha256="):
                self.assertNotIn(private, log)
        return result.exception.code, connect, sleep

    def test_owner_opened_only_no_token_checkout_or_issue_text(self):
        self.assertIn("on:\n  issues:\n    types: [opened]\n", self.workflow)
        self.assertIn("permissions: {}", self.workflow)
        self.assertIn("github.repository == 'zunsxl/the-winds-of-murim' &&", self.workflow)
        self.assertIn("github.event.issue.user.type == 'User' &&", self.workflow)
        self.assertIn("github.event.issue.user.login == 'zunsxl'", self.workflow)
        for binding in (
            "T3_WEBHOOK_URL: ${{ secrets.T3_ISSUES_PIPELINE_WEBHOOK_URL }}",
            "T3_WEBHOOK_SECRET: ${{ secrets.T3_ISSUES_PIPELINE_WEBHOOK_SECRET }}",
            "REPO_FULL: ${{ github.repository }}",
            "ISSUE_NUMBER: ${{ github.event.issue.number }}",
            "ISSUE_ACTION: ${{ github.event.action }}",
            "DELIVERY_ID: ${{ github.run_id }}-${{ github.run_attempt }}",
        ):
            self.assertIn(binding, self.workflow)
        for forbidden in ("uses:", "GITHUB_TOKEN", "T3_RELEASE_", "T3_PR_AUDIT_", "issue.title", "issue.body", "issue_comment"):
            self.assertNotIn(forbidden, self.workflow)
        self.assertNotIn("${{", self.workflow.split("run: |", 1)[1])

    def test_signs_only_wakeup_metadata_and_reuses_delivery_across_retries(self):
        code, connect, sleep = self.dispatch(503, 429, 202)
        self.assertEqual(code, 0)
        self.assertEqual(sleep.call_args_list, [mock.call(2), mock.call(4)])
        self.assertEqual(connect.call_args_list, [mock.call("t3.invalid", None, timeout=20)] * 3)
        calls = connect.return_value.request.call_args_list
        self.assertEqual(len(calls), 3)
        self.assertEqual(calls, [calls[0]] * 3)
        method, path, body, headers = calls[0].args
        self.assertEqual((method, path), ("POST", "/hook/opaque-path?key=opaque-query"))
        self.assertEqual(headers["Content-Type"], "application/json")
        signature = hmac.new(self.env["T3_WEBHOOK_SECRET"].encode(), body, hashlib.sha256)
        self.assertEqual(headers["X-T3-Signature"], "sha256=" + signature.hexdigest())
        self.assertEqual(json.loads(body), {
            "repository": "zunsxl/the-winds-of-murim", "issueNumber": 101, "action": "opened", "deliveryId": "9472-1",
        })
        self.assertIn("#101 (HTTP 202)", self.summary.read_text(encoding="utf-8"))

    def test_rejects_bad_metadata_or_configuration_without_contacting_endpoint(self):
        for key, value in [
            ("ISSUE_NUMBER", "0"), ("ISSUE_NUMBER", "1\nrun"), ("REPO_FULL", "other/repo"),
            ("ISSUE_ACTION", "edited"), ("DELIVERY_ID", ""), ("T3_WEBHOOK_SECRET", " "),
            ("T3_WEBHOOK_URL", ""), ("T3_WEBHOOK_URL", "http://t3.invalid/opaque-path"),
            ("T3_WEBHOOK_URL", "https://t3.invalid:opaque-path"),
        ]:
            with self.subTest(key=key, value=value):
                code, connect, _ = self.dispatch(**{key: value})
                self.assertEqual(code, 1)
                connect.assert_not_called()

    def test_redirect_and_authentication_failure_stop_immediately(self):
        for status in (302, 307, 401, 403):
            with self.subTest(status=status):
                code, connect, sleep = self.dispatch(status)
                self.assertEqual(code, 1)
                connect.return_value.request.assert_called_once()
                sleep.assert_not_called()

    def test_network_errors_are_redacted_and_bounded(self):
        code, connect, sleep = self.dispatch(*[TimeoutError(self.env["T3_WEBHOOK_URL"])] * 3)
        self.assertEqual(code, 1)
        self.assertEqual(connect.return_value.request.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        self.assertIn("dispatch failed", self.summary.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
