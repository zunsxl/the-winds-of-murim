"""Fixtures for the release pipeline flow tests: real git, the real gate runner, a stand-in GitHub."""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from typing import Any
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parents[3]
for entry in (SCRIPTS_DIR, REPO_ROOT / "tests"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import release_pipeline_flow as flow
import release_pipeline_state as state_mod
from pipeline_git_fixture import use_native_git_on_windows

BRANCH = "feat/change"
TRAILER = state_mod.DEFAULT_COMMIT_TRAILER
GOOD_CODE = "def total(items: list[int]) -> int:\n    return sum(items)\n"
GOOD_TEST = (
    "import unittest\n\nfrom calc import total\n\n\nclass TotalTest(unittest.TestCase):\n"
    "    def test_total(self) -> None:\n        self.assertEqual(total([1, 2]), 3)\n"
)
TUPLE_ASSERT = "def check(value: int) -> int:\n    assert (value, 'never fails')\n    return value\n"


def git(repo: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", check=False)
    if proc.returncode:
        raise AssertionError(f"git {args} failed: {proc.stderr or proc.stdout}")
    return proc.stdout.strip()


def write(repo: Path, rel: str, content: str | bytes) -> None:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))


def finding(path: str, check: str = "PY-3", severity: str = "HIGH", message: str = "Broken.") -> dict[str, Any]:
    return flow.make_finding("Python Quality", check, severity, f"{path}:3" if path else "", message, "Fix it.")


def write_release_config(cfg_path: Path, lock_file: Path, **release_overrides: Any) -> Path:
    """The configuration that the release tests read, with any of its release settings replaced."""
    release_cfg: dict[str, Any] = {
        "enabled": True,
        "buildAndReleaseOnGameChanges": True,
        "buildPathPrefixes": ["Source/", "Content/", "Config/", "Build/"],
        "buildExactPaths": ["VERSION", "TheWindsOfMurim.uproject"],
        "platform": "Win64",
        "clientConfig": "Shipping",
        "artifactPrefix": "TheWindsOfMurim",
        "tagPrefix": "v",
        "draft": False,
        "prerelease": False,
        "autoBumpPatch": True,
        "useWinMirror": False,
        "buildLockFile": str(lock_file),
    }
    release_cfg.update(release_overrides)
    cfg_path.write_text(
        json.dumps(
            {
                "project": {"repository": "zunsxl/the-winds-of-murim", "defaultBase": "main"},
                "releasePipeline": {"release": release_cfg},
            }
        ),
        encoding="utf-8",
        newline="\n",
    )
    return cfg_path


class FakeGitHub:
    """Answers the handful of `gh` calls the flow makes, and records what it was asked to do."""

    def __init__(self, origin: Path) -> None:
        self.origin = origin
        self.prs: dict[int, dict[str, Any]] = {}
        self.artifacts: list[dict[str, Any]] = []
        self.bundles: dict[int, bytes] = {}
        self.comments: list[tuple[int, str]] = []
        self.statuses: list[dict[str, str]] = []
        self.dispatched: list[str] = []
        self.pull_responses: dict[int, list[dict[str, Any]]] = {}

    def open_pr(self, number: int, branch: str, **overrides: Any) -> dict[str, Any]:
        self.prs[number] = {
            "number": number, "url": f"https://github.com/zunsxl/the-winds-of-murim/pull/{number}", "headRefName": branch,
            "baseRefName": "main", "isDraft": False, "author": {"login": "zunsxl"}, "isCrossRepository": False,
            "mergeable": "MERGEABLE",
            "createdAt": f"2026-12-26T{number % 24:02d}:00:00Z", "updatedAt": "2026-12-26T00:00:00Z", "state": "OPEN", **overrides,
        }
        return self.prs[number]

    def head(self, pr: dict[str, Any]) -> str:
        return git(self.origin, "rev-parse", f"refs/heads/{pr['headRefName']}")

    def add_report(self, number: int, findings: list[dict[str, Any]], *, fork: bool = False, **overrides: Any) -> None:
        sha = self.head(self.prs[number])
        report = {
            "schemaVersion": 1, "pr": number, "headSha": sha, "baseSha": git(self.origin, "rev-parse", "main"),
            "result": "findings" if findings else "clean", "artOwed": [], "parked": 0, "conflicts": [], "findings": findings, "gates": [], **overrides,
        }
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as bundle:
            bundle.writestr(flow.REPORT_FILE, json.dumps(report))
        artifact_id = len(self.artifacts) + 1
        self.bundles[artifact_id] = buffer.getvalue()
        self.artifacts.append({
            "id": artifact_id, "name": flow.REPORT_PREFIX + sha, "expired": False,
            "created_at": f"2026-12-26T12:00:{artifact_id:02d}Z",
            "workflow_run": {"repository_id": 1, "head_repository_id": 2 if fork else 1},
        })

    def merge(self, number: int) -> None:
        self.prs[number]["state"] = "MERGED"

    def _pull_payload(self, number: int) -> dict[str, Any]:
        queued = self.pull_responses.get(number)
        if queued:
            return queued.pop(0)
        pr = self.prs[number]
        repo = "zunsxl/the-winds-of-murim"
        mergeable = {"MERGEABLE": True, "CONFLICTING": False}.get(pr.get("mergeable"))
        state = "dirty" if mergeable is False else ("clean" if mergeable is True else "unknown")
        return {
            "number": number, "state": pr["state"].lower(), "draft": pr["isDraft"],
            "mergeable": mergeable, "mergeable_state": state,
            "user": {"login": pr["author"]["login"]},
            "base": {"ref": pr["baseRefName"], "repo": {"full_name": repo}},
            "head": {
                "ref": pr["headRefName"], "sha": self.head(pr),
                "repo": {"full_name": "other/fork" if pr["isCrossRepository"] else repo},
            },
        }

    def _repo_api(self, args: tuple[str, ...], path: str) -> str:
        if "/statuses" in path:
            sha = re.search(r"[0-9a-f]{40}", path).group(0)
            if "POST" not in args:
                return json.dumps([s for s in reversed(self.statuses) if s["sha"] == sha])
            self.statuses.append({"sha": sha, **dict(a.split("=", 1) for a in args if re.match(r"(state|context|description)=", a))})
            return "{}"
        if path.endswith("/comments"):
            self.comments.append((int(path.split("/")[-2]), args[-1].removeprefix("body=")))
            return "{}"
        if "/git/ref/heads/main" in path:
            return git(self.origin, "rev-parse", "main") + "\n"
        if "/commits/" in path:
            return git(self.origin, "log", "-1", "--format=%B", path.rsplit("/", 1)[1])
        pull_match = re.search(r"/pulls/(\d+)$", path)
        if pull_match:
            return json.dumps(self._pull_payload(int(pull_match.group(1))))
        name = re.search(r"artifacts\?name=([^&]+)", path)
        if name:
            return json.dumps({"artifacts": [a for a in self.artifacts if a["name"] == name.group(1)]})
        raise AssertionError(f"Unexpected gh call: {args}")

    def __call__(self, *args: str) -> str:
        if args[:2] == ("pr", "list"):
            return json.dumps([{**p, "headRefOid": self.head(p)} for p in self.prs.values() if p["state"] == "OPEN"])
        if args[:2] == ("pr", "view"):
            pr = self.prs[int(args[2])]
            oid = {"oid": "f" * 40} if pr["state"] == "MERGED" else None
            return json.dumps({**pr, "headRefOid": self.head(pr), "mergeCommit": oid})
        if args[:2] == ("workflow", "run"):
            self.dispatched.append(next((a for a in args if a.startswith("pr=")), "queue"))
            return ""
        if args == ("api", "user"):
            return json.dumps({"id": 7, "login": "zunsxl"})
        return self._repo_api(args, next(a for a in args if a.startswith("repos/")))

    def run_cmd(self, cmd: list[str], binary: bool = False, timeout: int = 30) -> bytes:
        match = re.search(r"artifacts/(\d+)/zip", cmd[2])
        assert binary and match, cmd
        return self.bundles[int(match.group(1))]


class FlowCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        use_native_git_on_windows(cls)
        cls._shared = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._shared.cleanup)
        shared = Path(cls._shared.name)
        cls.trusted = shared / "trusted"
        shutil.copytree(REPO_ROOT / "quality-gates", cls.trusted / "quality-gates", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        write(cls.trusted, "docs/decisions.md", "# Decisions\n")
        write(cls.trusted, state_mod.TRUSTED_MANIFEST_NAME, json.dumps({"trustedSha": "a" * 40}))
        config = json.loads((REPO_ROOT / ".agents/orchestrator.json").read_text(encoding="utf-8"))
        config["releasePipeline"]["gates"] = ["repo-hygiene", "security-privacy", "python-quality"]
        cls.config = config

        cls.template = shared / "template"
        cls.template.mkdir()
        git(cls.template, "init", "-q", "-b", "main")
        for key, value in (("user.name", "Tester"), ("user.email", "t@example.com"), ("core.autocrlf", "false"), ("gc.auto", "0")):
            git(cls.template, "config", key, value)
        write(cls.template, "tools/calc.py", GOOD_CODE)
        write(cls.template, "tools/test_calc.py", GOOD_TEST)
        write(cls.template, "docs/tech-debt.md", "# Debt\n\n## Unresolved Blockers\n\n## Advisory & Tech Debt\n")
        git(cls.template, "add", ".")
        git(cls.template, "commit", "-qm", "base")
        cls.origin_template = shared / "origin.git"
        git(shared, "clone", "-q", "--bare", str(cls.template), str(cls.origin_template))
        # A relative remote keeps pointing at the right origin after both are copied for a test.
        git(cls.template, "remote", "add", "origin", "../origin.git")
        git(cls.template, "fetch", "-q", "origin")

    def setUp(self) -> None:
        # GitHub's runner names a commit author in the environment. Tests decide for themselves who commits.
        clean = mock.patch.dict("os.environ")
        clean.start()
        self.addCleanup(clean.stop)
        for key in [key for key in os.environ if key.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_", "GITHUB_"))]:
            del os.environ[key]
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.origin, self.work = self.root / "origin.git", self.root / "work"
        shutil.copytree(self.origin_template, self.origin)
        shutil.copytree(self.template, self.work)
        config = json.loads(json.dumps(self.config))
        config["releasePipeline"]["dispatch"]["stateFile"] = str(self.root / "state.json")
        self.config_path = self.root / "orchestrator.json"
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        self.pipe = flow.Pipeline(self.config_path)
        self.github = FakeGitHub(self.origin)
        for target, name, value in (
            (flow, "gate_python", lambda: sys.executable), (flow, "TRUSTED_ROOT", self.trusted), (flow, "gh", self.github), (state_mod, "run_cmd", self.github.run_cmd),
        ):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    # Helpers -----------------------------------------------------------------

    def run_flow(self, *args: str, code: int = 0) -> Any:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()) as err:
            actual = flow.main(["--config", str(self.config_path), *args])
        self.assertEqual(actual, code, out.getvalue() + err.getvalue())
        return json.loads(out.getvalue()) if out.getvalue().startswith("{") else out.getvalue()

    def on_device(self, name: str) -> None:
        """Continue as another of the owner's devices: same GitHub, its own state and files."""
        config = json.loads(self.config_path.read_text(encoding="utf-8"))
        config["releasePipeline"]["dispatch"]["stateFile"] = str(self.root / name / "state.json")
        self.config_path = self.root / f"{name}.json"
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        self.pipe = flow.Pipeline(self.config_path)

    def push_change(self, files: dict[str, str | bytes], *, branch: str = BRANCH, message: str = "change", base: str = "origin/main") -> str:
        git(self.work, "checkout", "-q", "-B", branch, base)
        for rel, content in files.items():
            write(self.work, rel, content)
        git(self.work, "add", ".")
        git(self.work, "commit", "-qm", message)
        git(self.work, "push", "-q", "-f", "origin", branch)
        return git(self.work, "rev-parse", "HEAD")

    def move_main(self, files: dict[str, str | bytes]) -> str:
        current = git(self.work, "rev-parse", "--abbrev-ref", "HEAD")
        sha = self.push_change(files, branch="main", message="main moved")
        git(self.work, "checkout", "-q", current)
        return sha

    def gate(self, sha: str, *extra: str, code: int = 0) -> dict[str, Any]:
        checkout, out = self.root / "runner", self.root / "report.json"
        if not checkout.exists():
            git(self.root, "clone", "-q", "-c", "core.autocrlf=false", str(self.origin), str(checkout))
            for key in ("user.name", "user.email"):
                git(checkout, "config", key, "runner")
        git(checkout, "fetch", "-q", "origin")
        self.run_flow("gate", "--repo", str(checkout), "--pr", "5", "--head-sha", sha, "--out", str(out), *extra, code=code)
        return json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}

    def start_remediation(self, findings: list[dict[str, Any]], number: int = 5) -> tuple[str, str, dict[str, Any]]:
        """Open the PR in `work`, dispatch it and prepare the worker briefs, as the thread would."""
        self.github.open_pr(number, BRANCH)
        self.github.add_report(number, findings)
        step = self.run_flow("next")
        self.assertEqual(step["action"], "remediate", step)
        lease = ("--pr", str(number), "--lease-token", step["leaseToken"])
        self.run_flow("attach", *lease, "--thread-id", "thread-1", "--device", "DESKTOP")
        plan = self.run_flow("prepare", *lease, "--head-sha", step["headSha"], "--repo", str(self.work))
        return step["headSha"], step["leaseToken"], plan

    def verify(self, sha: str, token: str, *extra: str) -> dict[str, Any]:
        return self.run_flow("verify", "--pr", "5", "--lease-token", token, "--head-sha", sha, "--repo", str(self.work), *extra)

    def finish(self, sha: str, token: str, outcome: str, reason: str = "", number: int = 5) -> dict[str, Any]:
        return self.run_flow(
            "finish", "--pr", str(number), "--lease-token", token, "--head-sha", sha, "--outcome", outcome, "--reason", reason
        )
