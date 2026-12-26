"""Offline checks from an issue lease through trusted gates to release eligibility."""

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[4]
for scripts in ("issues-pipeline", "release-pipeline"):
    sys.path.insert(0, str(ROOT / ".agents/skills" / scripts / "scripts"))

import issues_pipeline as issues
import release_pipeline_state as release


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


class TestIssueHandoff(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.trusted = root / "trusted"
        self.trusted.mkdir()
        self.enterContext(mock.patch.object(issues, "ROOT", self.trusted))
        work = root / "candidate"
        work.mkdir()
        self.enterContext(contextlib.chdir(work))
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.enterContext(mock.patch.dict(os.environ, env, clear=True))
        self.config = json.loads((ROOT / ".agents/orchestrator.json").read_text(encoding="utf-8"))
        self.repo = self.config["project"]["repository"]
        policy = self.config["issuesPipeline"]["dispatch"]
        self.issue = {
            "number": 17, "id": 123, "title": "Reproduce a bug", "body": "Untrusted report",
            "state": "open", "created_at": policy["createdSince"], "locked": False,
            "html_url": f"https://github.com/{self.repo}/issues/17",
            "user": {"login": policy["allowedAuthors"][0], "type": "User"},
        }
        self.db = self.enterContext(contextlib.closing(issues.connect(root / "issues.sqlite3")))
        claim = issues.select(self.db, {17: issues.revision(self.issue)}, policy, True, int(time.time()))
        self.token, self.branch = claim["leaseToken"], claim["branch"]
        git("init", "-q", "-b", "main")
        git("config", "user.name", "Fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("remote", "add", "origin", f"https://github.com/{self.repo}.git")
        Path("docs").mkdir()
        Path("docs/decisions.md").write_text("# Rules\n", encoding="utf-8")
        git("add", "--", "docs/decisions.md")
        git("commit", "-qm", "base")
        self.base = git("rev-parse", "HEAD")
        git("switch", "-qc", self.branch)
        (self.trusted / ".trusted-manifest.json").write_text(json.dumps({"trustedSha": self.base}), encoding="utf-8")
        self.marker = root / "impacted-test-ran"
        self.after_gates = mock.Mock()
        self.enterContext(mock.patch.object(issues, "subprocess", run=self.command))

    def command(self, args, **kwargs):
        """Run real local Git and trusted gates. Never start a GitHub process."""
        if args[0] == "gh":
            data = {
                ("api", f"repos/{self.repo}/issues/17"): json.dumps(self.issue),
                ("issue", "view", "17", "--repo", self.repo, "--json", "closedByPullRequestsReferences"):
                    '{"closedByPullRequestsReferences":[]}',
                ("api", "user", "--jq", ".login"): self.config["releasePipeline"]["dispatch"]["allowedAuthors"][0],
            }
            return subprocess.CompletedProcess(args, 0, stdout=data[tuple(args[1:])].encode())
        if args[0] == "git":
            self.assertIn(args[1], {"remote", "branch", "status", "rev-list", "diff", "log"})
            return subprocess.run(args, **kwargs)
        self.assertIn(str(self.trusted / "quality-gates/run_gates.py"), args)
        for flag, value in (("--preset", "unified-pr"), ("--base", self.base), ("--head", git("rev-parse", "HEAD")),
                            ("--decisions", str(self.trusted / "docs/decisions.md"))):
            self.assertEqual(args[args.index(flag) + 1], value)
        self.assertTrue(kwargs["check"])
        result = subprocess.run(args, check=True, capture_output=True)
        self.after_gates()
        return result

    def prepare_fix(self, *, invalid=False):
        shutil.copytree(ROOT / "quality-gates/gates", self.trusted / "quality-gates/gates",
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(ROOT / "quality-gates/run_gates.py", self.trusted / "quality-gates/run_gates.py")
        shutil.copytree("docs", self.trusted / "docs")
        Path("fix.py").write_text("def broken(\n" if invalid else "result = 3\n", encoding="utf-8")
        Path("test_fix.py").write_text(
            "import unittest\nfrom pathlib import Path\n"
            "class TestFix(unittest.TestCase):\n"
            "    def test_result(self):\n"
            "        (Path(__file__).resolve().parents[1] / 'impacted-test-ran').touch()\n"
            "        from fix import result\n"
            "        self.assertEqual(result, 3)\n", encoding="utf-8")
        git("add", "--", "fix.py", "test_fix.py")
        git("commit", "-qm", "fix regression in #17")

    def test_verified_handoff_passes_the_release_dispatch_filter(self):
        self.prepare_fix()
        result = issues.verify(self.db, self.config, 17, self.token)
        self.after_gates.assert_called_once()
        self.assertTrue(self.marker.exists())
        self.assertEqual(result["closingLine"], "Closes #17")
        self.assertEqual(result["head"], self.branch)
        self.assertEqual(result["headSha"], git("rev-parse", "HEAD"))
        pr = {
            "headRefName": result["head"], "headRefOid": result["headSha"], "baseRefName": result["base"],
            "isDraft": result["draft"], "isCrossRepository": False, "author": {"login": result["publisher"]},
        }
        self.assertIsNone(release.check_pr_eligibility(pr, self.config))
        message = git("log", "-1", "--format=%B")
        for trailer in (self.config["releasePipeline"]["commitTrailer"], *release.LEGACY_COMMIT_TRAILERS):
            self.assertFalse(release.has_exact_trailer(message, trailer))

    def test_static_gate_failure_stops_before_impacted_tests(self):
        self.prepare_fix(invalid=True)
        with self.assertRaises(subprocess.CalledProcessError) as error:
            issues.verify(self.db, self.config, 17, self.token)
        self.assertEqual(error.exception.returncode, 1)
        self.assertIn(b"PY-1", error.exception.stdout)
        self.assertFalse(self.marker.exists())

    def test_rechecks_issue_after_gates(self):
        self.prepare_fix()
        self.after_gates.side_effect = lambda: self.issue.update(body="New details")
        with self.assertRaisesRegex(ValueError, "Issue changed"):
            issues.verify(self.db, self.config, 17, self.token)

    def test_rechecks_exact_commit_after_gates(self):
        self.prepare_fix()
        self.after_gates.side_effect = lambda: git("commit", "--amend", "-qm", "changed head")
        with self.assertRaisesRegex(ValueError, "Candidate changed"):
            issues.verify(self.db, self.config, 17, self.token)

    def test_rename_away_from_protected_path_is_still_protected(self):
        git("mv", "docs/decisions.md", "ordinary.md")
        git("commit", "-qm", "move file")
        with self.assertRaisesRegex(ValueError, "protected"):
            issues.checked_head(self.config, self.base, self.branch)

    def test_pipeline_trailers_cannot_suppress_release_review(self):
        Path("fix.py").write_text("result = 3\n", encoding="utf-8")
        git("add", "--", "fix.py")
        git("commit", "-qm", "fix")
        for trailer in ("Release-Pipeline: release-pipeline", "audit-pipeline: pr-audit"):
            with self.subTest(trailer=trailer):
                git("commit", "--amend", "-qm", "fix", "-m", trailer)
                with self.assertRaisesRegex(ValueError, "suppress"):
                    issues.checked_head(self.config, self.base, self.branch)

    def test_refuses_empty_unrelated_dirty_or_wrong_destination(self):
        git("commit", "--allow-empty", "-qm", "empty")
        with self.assertRaisesRegex(ValueError, "Empty"):
            issues.checked_head(self.config, self.base, self.branch)
        with self.assertRaisesRegex(ValueError, "trusted main"):
            issues.checked_head(self.config, "a" * 40, self.branch)
        with self.assertRaisesRegex(ValueError, "branch"):
            issues.checked_head(self.config, self.base, "other")
        Path("stray.txt").touch()
        with self.assertRaisesRegex(ValueError, "dirty"):
            issues.checked_head(self.config, self.base, self.branch)
        git("remote", "set-url", "--push", "origin", "https://github.com/other/repo.git")
        with self.assertRaisesRegex(ValueError, "destination"):
            issues.checked_head(self.config, self.base, self.branch)

    def test_refuses_additional_push_destinations_and_wrong_release_base(self):
        git("remote", "set-url", "--add", "--push", "origin", f"https://github.com/{self.repo}.git")
        git("remote", "set-url", "--add", "--push", "origin", "https://github.com/other/repo.git")
        with self.assertRaisesRegex(ValueError, "destination"):
            issues.checked_head(self.config, self.base, self.branch)
        self.config["releasePipeline"]["dispatch"]["targetBase"] = "other"
        with self.assertRaisesRegex(ValueError, "base"):
            issues.verify(self.db, self.config, 17, self.token)


class TestIssueCheckout(unittest.TestCase):
    def test_autocrlf_host_checks_out_the_committed_bytes(self):
        """Suites pin digests of tracked text. Rewritten line endings would block every valid fix."""
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.enterContext(mock.patch.dict(os.environ, env, clear=True))
        source, issue = str(root / "source"), root / "issue"
        files = {"pinned.json": b'{"a":1}\n', "legacy.txt": b"kept\r\n", "tool.py": b"x = 1\n"}
        git("init", "-q", "-b", "main", source)
        for name, data in files.items():
            (root / "source" / name).write_bytes(data)
        git("-C", source, "add", "--", *files)
        shutil.copyfile(ROOT / ".gitattributes", root / "source/.gitattributes")
        git("-C", source, "add", "--", ".gitattributes")
        git("-C", source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "-qm", "base")
        git("-C", source, "-c", "core.autocrlf=true", "worktree", "add", "-q", "-b", "issue", str(issue))
        self.assertEqual({name: (issue / name).read_bytes() for name in files}, files)
        self.assertEqual(git("-C", str(issue), "-c", "core.autocrlf=true", "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
