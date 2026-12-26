"""Comprehensive regression tests for release_pipeline_state.py."""

from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parents[3]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import release_pipeline_state as mod

SHA_A = "1" * 40
SHA_B = "2" * 40
SHA_C = "3" * 40
SHA_D = "4" * 40


def run_cli(argv: list[str], stdin_text: str | None = None) -> dict:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        if stdin_text is not None:
            with mock.patch.object(sys, "stdin", io.StringIO(stdin_text)):
                rc = mod.main(argv)
        else:
            rc = mod.main(argv)
    if rc != 0:
        raise AssertionError(f"CLI exited with {rc}")
    return json.loads(buf.getvalue())


def make_pr(number: int, sha: str = SHA_A, **overrides: object) -> dict:
    pr: dict = {
        "number": number,
        "title": f"PR {number}",
        "url": f"https://github.com/zunsxl/the-winds-of-murim/pull/{number}",
        "headRefName": f"feat/pr-{number}",
        "headRefOid": sha,
        "baseRefName": "main",
        "isDraft": False,
        "isCrossRepository": False,
        "author": {"login": "zunsxl"},
        "commitMessage": "feat: valid change",
    }
    pr.update(overrides)
    return pr


def _configure_fast_git(repo: Path) -> None:
    cfg_path = repo / ".git" / "config"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8")
        + "\n[user]\n\tname = Tester\n\temail = test@example.com\n"
        + "[core]\n\tautocrlf = false\n[gc]\n\tauto = 0\n[commit]\n\tgpgsign = false\n",
        encoding="utf-8",
        newline="\n",
    )


class TestPrAuditState(unittest.TestCase):
    _cls_tmp: tempfile.TemporaryDirectory[str]
    _empty_git_dir: Path
    _trusted_repo: Path
    _preflight_bare_tpl: Path
    _preflight_work_tpl: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._cls_tmp = tempfile.TemporaryDirectory()
        tpl_root = Path(cls._cls_tmp.name)

        empty = tpl_root / "empty"
        empty.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(empty)], check=True, capture_output=True)
        _configure_fast_git(empty)
        cls._empty_git_dir = empty / ".git"

        # Shared read-only minimal repo for export-trusted tests (mutated only via temp dest dirs)
        trusted = tpl_root / "trusted_repo"
        trusted.mkdir()
        shutil.copytree(cls._empty_git_dir, trusted / ".git")
        (trusted / ".agents").mkdir(parents=True)
        (trusted / "quality-gates").mkdir(parents=True)
        (trusted / ".agents" / "orchestrator.json").write_text('{"schemaVersion":1}\n', encoding="utf-8", newline="\n")
        (trusted / "quality-gates" / "run_gates.py").write_text("# clean gates\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(trusted), "add", "."], check=True)
        subprocess.run(["git", "-C", str(trusted), "commit", "-q", "-m", "init"], check=True, capture_output=True)
        cls._trusted_repo = trusted

        # Shared preflight base origin + worktree templates (copied cleanly per test)
        bare = tpl_root / "preflight_origin.git"
        work = tpl_root / "preflight_work"
        work.mkdir()
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
        shutil.copytree(cls._empty_git_dir, work / ".git")
        subprocess.run(["git", "-C", str(work), "remote", "add", "origin", str(bare)], check=True)
        (work / "Source").mkdir(parents=True)
        (work / "Source" / "Core.cpp").write_text("int x = 1;\n", encoding="utf-8", newline="\n")
        (work / "docs").mkdir(parents=True)
        (work / "docs" / "guide.md").write_text("# Guide\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(work), "add", "."], check=True)
        subprocess.run(["git", "-C", str(work), "commit", "-q", "-m", "base"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(work), "push", "-q", "-u", "origin", "main"], check=True, capture_output=True)
        cls._preflight_bare_tpl = bare
        cls._preflight_work_tpl = work

    @classmethod
    def tearDownClass(cls) -> None:
        cls._cls_tmp.cleanup()

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.state_path = self.root / "state.json"
        self.config_path = self.root / "orchestrator.json"
        self._write_config()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_config(self, **poller_overrides: object) -> None:
        poller = {
            "targetBase": "main",
            "skipDrafts": True,
            "skipForks": True,
            "allowedAuthors": ["zunsxl"],
            "maxDispatchAttempts": 2,
            "stateFile": str(self.state_path),
        }
        poller.update(poller_overrides)
        self.config_path.write_text(
            json.dumps(
                {
                    "project": {"repository": "zunsxl/the-winds-of-murim", "defaultBase": "main"},
                    "audit": {"commitTrailer": "Audit-Pipeline: pr-audit", "poller": poller},
                }
            ),
            encoding="utf-8",
            newline="\n",
        )

    def _write_prs(self, prs: list[dict]) -> Path:
        path = self.root / "prs.json"
        path.write_text(json.dumps(prs), encoding="utf-8", newline="\n")
        return path

    def test_fail_closed_eligibility_and_hostile_refs(self) -> None:
        prs = [
            make_pr(10, SHA_A),
            make_pr(11, SHA_A, isDraft=True),
            make_pr(12, SHA_A, isCrossRepository=True),
            {k: v for k, v in make_pr(13, SHA_A).items() if k != "isCrossRepository"},
            make_pr(14, SHA_A, author={"login": "stranger"}),
            make_pr(15, SHA_A, baseRefName="develop"),
            make_pr(16, SHA_A, headRefName="feat/x;calc"),
            make_pr(17, SHA_A, headRefName="feat/$(whoami)"),
            make_pr(18, SHA_A, headRefName="-bad-flag"),
            make_pr(19, SHA_A, headRefName="main"),
            make_pr(20, "shortsha"),
        ]
        out = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(self._write_prs(prs))])
        self.assertEqual([item["number"] for item in out["dispatch"]], [10])
        reasons = {s["number"]: s["reason"] for s in out["skipped"]}
        self.assertEqual(
            reasons,
            {
                11: "draft",
                12: "fork",
                13: "fork_metadata_missing",
                14: "author_not_allowed",
                15: "base_mismatch",
                16: "unsafe_head_ref",
                17: "unsafe_head_ref",
                18: "unsafe_head_ref",
                19: "protected_head_branch",
                20: "invalid_sha",
            },
        )

        # Empty allowedAuthors must fail closed
        self._write_config(allowedAuthors=[])
        out_empty = run_cli(
            ["filter-prs", "--config", str(self.config_path), "--prs-json", str(self._write_prs([make_pr(10, SHA_A)]))]
        )
        self.assertEqual(out_empty["dispatch"], [])
        self.assertEqual(out_empty["skipped"][0]["reason"], "author_allowlist_empty")

    def test_exact_git_trailer_vs_prose_and_no_trailer_check_flag(self) -> None:
        prs = [
            make_pr(
                30,
                SHA_A,
                commitMessage="docs: explain Audit-Pipeline: pr-audit in body\n\nStill a real user commit.",
            ),
            make_pr(
                31,
                SHA_B,
                commitMessage="fix(pr-audit): round 1\n\nAudit-Pipeline: pr-audit\n",
            ),
        ]
        prs_path = self._write_prs(prs)
        out = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual([item["number"] for item in out["dispatch"]], [30])
        self.assertEqual(out["skipped"], [{"number": 31, "sha": SHA_B, "reason": "audit_commit"}])

        # --no-trailer-check must consistently skip trailer inspection
        out_skip = run_cli(
            [
                "filter-prs",
                "--config",
                str(self.config_path),
                "--state",
                str(self.root / "fresh.json"),
                "--prs-json",
                str(prs_path),
                "--no-trailer-check",
            ]
        )
        self.assertEqual([item["number"] for item in out_skip["dispatch"]], [30, 31])

    def test_lease_reserve_stale_recovery_owner_isolation_and_attempt_cap(self) -> None:
        r1 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "40", "--sha", SHA_A])
        self.assertTrue(r1["reserved"])
        self.assertEqual(r1["attempt"], 1)
        self.assertEqual(r1["clientRequestId"], f"release-pipeline-40-{SHA_A[:8]}-a1")

        # Duplicate reserve while lease is fresh must be denied
        r_dup = run_cli(["reserve", "--config", str(self.config_path), "--pr", "40", "--sha", SHA_A])
        self.assertFalse(r_dup["reserved"])
        self.assertEqual(r_dup["reason"], "audit_in_progress")

        att = run_cli(
            [
                "attach-thread",
                "--config",
                str(self.config_path),
                "--pr",
                "40",
                "--lease-token",
                r1["leaseToken"],
                "--thread-id",
                "thread-1",
            ]
        )
        self.assertTrue(att["attached"])

        # Expire lease with a naive old timestamp (must NOT crash or deadlock)
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        state["prs"]["40"]["active_lease"]["updated_at"] = "2000-01-01T00:00:00"
        self.state_path.write_text(json.dumps(state), encoding="utf-8", newline="\n")

        # Stale dispatched SHA MUST be eligible for retry (not masked by already_seen)
        prs_path = self._write_prs([make_pr(40, SHA_A)])
        out_retry = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual(len(out_retry["dispatch"]), 1)
        self.assertEqual(out_retry["dispatch"][0]["nextAttempt"], 2)

        # Second reserve acquires new lease token & attempt 2
        r2 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "40", "--sha", SHA_A])
        self.assertTrue(r2["reserved"])
        self.assertEqual(r2["attempt"], 2)
        self.assertNotEqual(r2["leaseToken"], r1["leaseToken"])

        # Expired owner (r1) CANNOT clear or attach to r2's active lease
        bad_attach = run_cli(
            [
                "attach-thread",
                "--config",
                str(self.config_path),
                "--pr",
                "40",
                "--lease-token",
                r1["leaseToken"],
                "--thread-id",
                "stale-thread",
            ]
        )
        self.assertFalse(bad_attach["attached"])

        bad_mark = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "40",
                "--sha",
                SHA_A,
                "--status",
                "failed",
                "--lease-token",
                r1["leaseToken"],
            ]
        )
        self.assertFalse(bad_mark["leaseReleased"])

        # Owner (r2) marking failed releases lease; since maxDispatchAttempts=2, next poll marks abandoned
        ok_fail = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "40",
                "--sha",
                SHA_A,
                "--status",
                "failed",
                "--lease-token",
                r2["leaseToken"],
            ]
        )
        self.assertTrue(ok_fail["leaseReleased"])

        out_cap = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual(out_cap["dispatch"], [])
        self.assertEqual(out_cap["skipped"][0]["reason"], "max_attempts_exceeded")

    def test_utf8_gh_output_and_per_pr_commit_fetch_error_isolation(self) -> None:
        raw_prs = [
            {k: v for k, v in make_pr(50, SHA_A, title="Fix “Shuangjin” 双津 🎉").items() if k != "commitMessage"},
            {k: v for k, v in make_pr(51, SHA_B, title="Healthy PR").items() if k != "commitMessage"},
        ]

        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess:
            self.assertEqual(kwargs.get("encoding"), "utf-8")
            self.assertEqual(kwargs.get("timeout"), mod.SUBPROCESS_TIMEOUT_SEC)
            if "list" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(raw_prs), stderr="")
            if SHA_A in " ".join(cmd):
                return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="502 Bad Gateway")
            return subprocess.CompletedProcess(cmd, 0, stdout="feat: clean commit", stderr="")

        with mock.patch.object(subprocess, "run", side_effect=fake_run):
            out = run_cli(["filter-prs", "--config", str(self.config_path)])

        self.assertEqual([item["number"] for item in out["dispatch"]], [51])
        self.assertEqual(out["skipped"][0]["number"], 50)
        self.assertEqual(out["skipped"][0]["reason"], "commit_fetch_error")

    def test_replace_retry_on_windows_permission_error_and_concurrent_marks(self) -> None:
        real_replace = mod.os.replace
        calls = {"count": 0}

        def flaky_replace(src: Path, dst: Path) -> None:
            calls["count"] += 1
            if calls["count"] <= 2:
                raise PermissionError("simulated WinError 5")
            real_replace(src, dst)

        with mock.patch.object(mod.os, "replace", side_effect=flaky_replace):
            with mock.patch.object(mod.time, "sleep"):
                run_cli(["mark", "--config", str(self.config_path), "--pr", "60", "--sha", SHA_A, "--status", "completed"])
        self.assertEqual(calls["count"], 3)

        # Real concurrent processes updating different PRs must serialize via lockfile without lost updates
        script = str(SCRIPTS_DIR / "release_pipeline_state.py")
        p1 = subprocess.Popen(
            [
                sys.executable,
                "-B",
                script,
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "61",
                "--sha",
                SHA_A,
                "--status",
                "completed",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        p2 = subprocess.Popen(
            [
                sys.executable,
                "-B",
                script,
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "62",
                "--sha",
                SHA_B,
                "--status",
                "completed",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        out1, err1 = p1.communicate(timeout=15)
        out2, err2 = p2.communicate(timeout=15)
        self.assertEqual(p1.returncode, 0, msg=err1 or out1)
        self.assertEqual(p2.returncode, 0, msg=err2 or out2)

        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertIn("61", state["prs"])
        self.assertIn("62", state["prs"])

    def test_seed_open_skips_drafts_and_forks(self) -> None:
        prs = [
            make_pr(70, SHA_A, isDraft=False),
            make_pr(71, SHA_B, isDraft=True),
            make_pr(72, SHA_C, isCrossRepository=True),
        ]
        out = run_cli(["seed-open", "--config", str(self.config_path), "--prs-json", str(self._write_prs(prs))])
        self.assertEqual([s["number"] for s in out["seeded"]], [70])
        self.assertEqual({s["number"]: s["reason"] for s in out["skipped"]}, {71: "draft", 72: "fork"})

    def test_tech_debt_long_path_hash_dedupe_lf_redaction_and_containment(self) -> None:
        debt_file = self.root / "docs" / "tech-debt.md"
        debt_file.parent.mkdir(parents=True)
        debt_file.write_text(
            "# Tech Debt & Audit Backlog\n\n"
            "## Unresolved Blockers\n\n"
            "<!-- comment -->\n\n"
            "## Advisory & Tech Debt\n\n"
            "<!-- comment -->\n",
            encoding="utf-8",
            newline="\n",
        )
        long_path = "Source/MurimGame/Private/Characters/Movement/MurimPlayerCharacterMovementComponent.cpp"
        leaked_path = "C:\\" + "Users\\alice\\secret\\file.cpp"
        items = [
            {
                "section": "blockers",
                "path": f"{long_path}:88",
                "rule": "CQ-2",
                "title": "Allocation inside Tick",
                "details": f"Line1\nLine2 near {leaked_path}",
                "source": "code-quality",
            },
            {
                "section": "blockers",
                "path": f"{long_path}:412",
                "rule": "RC-6",
                "title": "Missing delegate unbind",
                "details": "Unbind in EndPlay.",
                "source": "council",
            },
            {
                "section": "advisory",
                "path": "tools/city/helper.py:12",
                "rule": "DRY",
                "title": "Extract shared helper",
                "details": "Readable cleanup.",
                "source": "council",
            },
        ]

        res1 = run_cli(
            [
                "append-tech-debt",
                "--repo",
                str(self.root),
                "--file",
                "docs/tech-debt.md",
                "--pr",
                "80",
                "--sha",
                SHA_A,
                "--items-json",
                "-",
            ],
            stdin_text=json.dumps(items),
        )
        self.assertEqual(res1["added"], 3)
        self.assertEqual(res1["skipped_duplicates"], 0)

        # Shifted line number on same finding must deduplicate
        shifted = [dict(items[0], path=f"{long_path}:95")]
        res2 = run_cli(
            [
                "append-tech-debt",
                "--repo",
                str(self.root),
                "--file",
                "docs/tech-debt.md",
                "--pr",
                "80",
                "--sha",
                SHA_B,
                "--items-json",
                "-",
            ],
            stdin_text=json.dumps(shifted),
        )
        self.assertEqual(res2["added"], 0)
        self.assertEqual(res2["skipped_duplicates"], 1)

        raw_bytes = debt_file.read_bytes()
        self.assertNotIn(b"\r\n", raw_bytes)
        text = raw_bytes.decode("utf-8")
        self.assertNotIn("alice", text)
        self.assertIn("<local-user-path>", text)
        self.assertIn("Allocation inside Tick", text)
        self.assertIn("Missing delegate unbind", text)
        self.assertIn("\n\n## Advisory & Tech Debt", text)

        # Path traversal must fail closed
        with self.assertRaises(ValueError):
            run_cli(
                [
                    "append-tech-debt",
                    "--repo",
                    str(self.root),
                    "--file",
                    "../outside.md",
                    "--pr",
                    "80",
                    "--sha",
                    SHA_A,
                    "--items-json",
                    "-",
                ],
                stdin_text="[]",
            )

    def test_export_trusted_archives_immutable_snapshot(self) -> None:
        repo = self._trusted_repo
        dest = self.root / "exported"
        out = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out["cacheHit"])
        self.assertTrue(Path(out["config"]).is_file())
        self.assertTrue(Path(out["gatesScript"]).is_file())
        self.assertTrue(out["releaseScript"].endswith("release_pipeline_release.py"))
        manifest_path = dest / ".trusted-manifest.json"
        self.assertTrue(manifest_path.is_file())
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["schemaVersion"], 1)
        self.assertEqual(manifest["trustedSha"], out["trustedSha"])
        self.assertIn(".agents/orchestrator.json", manifest["files"])
        self.assertIn("quality-gates/run_gates.py", manifest["files"])

        with self.assertRaises(ValueError):
            run_cli(["export-trusted", "--repo", str(repo), "--ref", "main;calc", "--dest", str(dest)])

    def test_filter_prs_skips_redundant_gh_api_calls_and_fetches_new_prs_in_parallel(self) -> None:
        sha_e = "5" * 40
        # Seed state: PR 100 terminal, PR 101 active fresh lease, PR 102 over maxDispatchAttempts (2)
        run_cli(["mark", "--config", str(self.config_path), "--pr", "100", "--sha", SHA_A, "--status", "completed"])
        run_cli(["reserve", "--config", str(self.config_path), "--pr", "101", "--sha", SHA_B])
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        state["prs"]["102"] = {"seen_shas": {}, "attempts": {SHA_C: 2}}
        self.state_path.write_text(json.dumps(state), encoding="utf-8", newline="\n")

        prs = [
            {k: v for k, v in make_pr(100, SHA_A).items() if k != "commitMessage"},
            {k: v for k, v in make_pr(101, SHA_B).items() if k != "commitMessage"},
            {k: v for k, v in make_pr(102, SHA_C).items() if k != "commitMessage"},
            {k: v for k, v in make_pr(103, SHA_D).items() if k != "commitMessage"},
            {k: v for k, v in make_pr(104, sha_e).items() if k != "commitMessage"},
        ]
        prs_path = self._write_prs(prs)

        fetched_shas: list[str] = []
        fetch_lock = threading.Lock()
        barrier = threading.Barrier(2, timeout=5.0)

        def fake_fetch(repo: str, sha: str) -> str:
            with fetch_lock:
                fetched_shas.append(sha)
            # Both new PR fetches must execute concurrently to cross the barrier
            barrier.wait()
            if sha == sha_e:
                return "fix(pr-audit): auto\n\nAudit-Pipeline: pr-audit\n"
            return "feat: user commit"

        with mock.patch.object(mod, "fetch_commit_message", side_effect=fake_fetch):
            out = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])

        # Only SHA_D and sha_e should have triggered gh api calls
        self.assertEqual(sorted(fetched_shas), sorted([SHA_D, sha_e]))
        self.assertEqual([item["number"] for item in out["dispatch"]], [103])
        reasons = {s["number"]: s["reason"] for s in out["skipped"]}
        self.assertEqual(
            reasons,
            {
                100: "already_seen",
                101: "audit_in_progress",
                102: "max_attempts_exceeded",
                104: "audit_commit",
            },
        )

    def test_export_trusted_cache_hit_invalidation_and_force_rebuild(self) -> None:
        repo = self._trusted_repo
        dest = self.root / "cached_export"
        out1 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out1["cacheHit"])

        # Repeated export for same SHA must be a cache hit without invoking git archive
        real_run_cmd = mod.run_cmd
        archive_calls = {"count": 0}

        def spy_run_cmd(cmd: list[str], binary: bool = False, timeout: int = mod.SUBPROCESS_TIMEOUT_SEC) -> object:
            if "archive" in cmd:
                archive_calls["count"] += 1
            return real_run_cmd(cmd, binary=binary, timeout=timeout)

        with mock.patch.object(mod, "run_cmd", side_effect=spy_run_cmd):
            out2 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertTrue(out2["cacheHit"])
        self.assertEqual(archive_calls["count"], 0)
        self.assertEqual(out2["trustedSha"], out1["trustedSha"])

        # Tampering with a file must invalidate cache and restore clean snapshot
        (dest / "quality-gates" / "run_gates.py").write_text("# tampered\n", encoding="utf-8", newline="\n")
        out3 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out3["cacheHit"])
        self.assertEqual((dest / "quality-gates" / "run_gates.py").read_text(encoding="utf-8"), "# clean gates\n")

        # Deleting a file must invalidate cache
        (dest / ".agents" / "orchestrator.json").unlink()
        out4 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out4["cacheHit"])
        self.assertTrue((dest / ".agents" / "orchestrator.json").is_file())

        # Adding an extra unexpected file must invalidate cache and clean it up
        extra_file = dest / ".agents" / "injected.py"
        extra_file.write_text("print('evil')\n", encoding="utf-8", newline="\n")
        out5 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out5["cacheHit"])
        self.assertFalse(extra_file.exists())

        # --force must rebuild even when cache is clean and valid
        with mock.patch.object(mod, "run_cmd", side_effect=spy_run_cmd):
            out6 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest), "--force"])
        self.assertFalse(out6["cacheHit"])
        self.assertEqual(archive_calls["count"], 1)

    def _init_preflight_repo_with_origin(self) -> tuple[Path, Path]:
        bare = self.root / "origin.git"
        repo = self.root / "work"
        shutil.copytree(self._preflight_bare_tpl, bare)
        shutil.copytree(self._preflight_work_tpl, repo)
        cfg_path = repo / ".git" / "config"
        cfg_text = cfg_path.read_text(encoding="utf-8")
        new_url = str(bare).replace("\\", "/")
        cfg_text, count = re.subn(r"(?m)^(\s*url\s*=\s*).*$", lambda m: m.group(1) + new_url, cfg_text)
        assert count == 1, f"Expected 1 remote url line in {cfg_path}, got {count}"
        cfg_path.write_text(cfg_text, encoding="utf-8", newline="\n")
        return repo, bare

    def test_preflight_clean_stale_dirty_and_merge_conflict(self) -> None:
        repo, _bare = self._init_preflight_repo_with_origin()

        # Create clean feature branch with multiple file categories
        subprocess.run(["git", "-C", str(repo), "checkout", "-b", "feat/clean"], check=True, capture_output=True)
        (repo / "Source" / "Combat.cpp").write_text("int y = 2;\n", encoding="utf-8", newline="\n")
        (repo / "tools").mkdir(parents=True)
        (repo / "tools" / "check.py").write_text("print('ok')\n", encoding="utf-8", newline="\n")
        (repo / "Content" / "Data").mkdir(parents=True)
        (repo / "Content" / "Data" / "items.json").write_text("{}\n", encoding="utf-8", newline="\n")
        (repo / "ArtSource").mkdir(parents=True)
        (repo / "ArtSource" / "sword.png").write_bytes(b"\x89PNG")
        (repo / "Config").mkdir(parents=True)
        (repo / "Config" / "DefaultGame.ini").write_text("[Sec]\nA=1\n", encoding="utf-8", newline="\n")
        (repo / "docs" / "guide.md").write_text("# Updated Guide\n", encoding="utf-8", newline="\n")
        (repo / ".github" / "workflows").mkdir(parents=True)
        (repo / ".github" / "workflows" / "ci.yml").write_text("name: ci\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "feat clean"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "push", "-u", "origin", "feat/clean"], check=True, capture_output=True)
        feat_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        # 1. Clean mergeable branch
        out_ok = run_cli(
            [
                "preflight",
                "--repo",
                str(repo),
                "--base",
                "main",
                "--head-branch",
                "feat/clean",
                "--expected-sha",
                feat_sha,
            ]
        )
        self.assertEqual(out_ok["status"], "ok")
        self.assertEqual(out_ok["remoteHead"], feat_sha)
        self.assertTrue(out_ok["localMatchesExpected"])
        self.assertTrue(out_ok["workingTreeClean"])
        self.assertTrue(out_ok["mergeable"])
        self.assertEqual(out_ok["conflictingFiles"], [])
        self.assertEqual(out_ok["changedFileCount"], 7)
        self.assertEqual(
            out_ok["categories"],
            {"cpp": 1, "python": 1, "data": 1, "art": 1, "config": 1, "docs": 1, "ci": 1},
        )

        # 2. Dirty working tree
        (repo / "Source" / "Combat.cpp").write_text("int y = 999;\n", encoding="utf-8", newline="\n")
        out_dirty = run_cli(
            [
                "preflight",
                "--repo",
                str(repo),
                "--base",
                "main",
                "--head-branch",
                "feat/clean",
                "--expected-sha",
                feat_sha,
                "--skip-fetch",
            ]
        )
        self.assertEqual(out_dirty["status"], "dirty_worktree")
        self.assertFalse(out_dirty["workingTreeClean"])
        self.assertTrue(out_dirty["localMatchesExpected"])
        self.assertTrue(out_dirty["mergeable"])
        # Clean up dirty file
        subprocess.run(["git", "-C", str(repo), "checkout", "--", "Source/Combat.cpp"], check=True)

        # 3. Stale remote head (expected SHA differs from origin/feat/clean)
        out_stale = run_cli(
            [
                "preflight",
                "--repo",
                str(repo),
                "--base",
                "main",
                "--head-branch",
                "feat/clean",
                "--expected-sha",
                SHA_A,
                "--skip-fetch",
            ]
        )
        self.assertEqual(out_stale["status"], "stale_head")
        self.assertEqual(out_stale["remoteHead"], feat_sha)

        # 4. Real merge conflict between main and feat/conflict on Source/Core.cpp
        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "feat/conflict", "main"], check=True, capture_output=True)
        (repo / "Source" / "Core.cpp").write_text("int x = 42;\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-am", "feat edit"], check=True, capture_output=True)
        conflict_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "main"], check=True, capture_output=True)
        (repo / "Source" / "Core.cpp").write_text("int x = 100;\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-am", "main edit"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "push", "-q", "origin", "main", "feat/conflict"], check=True, capture_output=True)

        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "feat/conflict"], check=True, capture_output=True)
        out_conflict = run_cli(
            [
                "preflight",
                "--repo",
                str(repo),
                "--base",
                "main",
                "--head-branch",
                "feat/conflict",
                "--expected-sha",
                conflict_sha,
            ]
        )
        self.assertEqual(out_conflict["status"], "merge_conflict")
        self.assertFalse(out_conflict["mergeable"])
        self.assertEqual(out_conflict["conflictingFiles"], ["Source/Core.cpp"])
        self.assertEqual(out_conflict["changedFiles"], ["Source/Core.cpp"])
        self.assertEqual(out_conflict["changedFileCount"], 1)

        # 5. Unsafe ref and invalid SHA must fail closed
        with self.assertRaises(ValueError):
            run_cli(
                [
                    "preflight",
                    "--repo",
                    str(repo),
                    "--base",
                    "main;calc",
                    "--head-branch",
                    "feat/conflict",
                    "--expected-sha",
                    conflict_sha,
                    "--skip-fetch",
                ]
            )
        with self.assertRaises(ValueError):
            run_cli(
                [
                    "preflight",
                    "--repo",
                    str(repo),
                    "--base",
                    "main",
                    "--head-branch",
                    "feat/conflict",
                    "--expected-sha",
                    "not-a-sha",
                    "--skip-fetch",
                ]
            )

        # 6. Local repo without origin remote: fails closed without --head-ref, succeeds with explicit overrides
        local_only = self.root / "local_only"
        local_only.mkdir()
        shutil.copytree(self._empty_git_dir, local_only / ".git")
        (local_only / "README.md").write_text("# Init\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(local_only), "add", "."], check=True)
        subprocess.run(["git", "-C", str(local_only), "commit", "-q", "-m", "init"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(local_only), "checkout", "-q", "-b", "feat/local"], check=True, capture_output=True)
        (local_only / "README.md").write_text("# Local\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(local_only), "commit", "-q", "-am", "local edit"], check=True, capture_output=True)
        local_sha = subprocess.check_output(["git", "-C", str(local_only), "rev-parse", "HEAD"], text=True).strip()

        with self.assertRaises(RuntimeError):
            run_cli(
                [
                    "preflight",
                    "--repo",
                    str(local_only),
                    "--base",
                    "main",
                    "--head-branch",
                    "feat/local",
                    "--expected-sha",
                    local_sha,
                    "--skip-fetch",
                ]
            )

        out_override = run_cli(
            [
                "preflight",
                "--repo",
                str(local_only),
                "--base",
                "main",
                "--head-branch",
                "feat/local",
                "--base-ref",
                "main",
                "--head-ref",
                "feat/local",
                "--expected-sha",
                local_sha,
                "--skip-fetch",
            ]
        )
        self.assertEqual(out_override["status"], "ok")
        self.assertTrue(out_override["mergeable"])
        self.assertEqual(out_override["changedFiles"], ["README.md"])
        self.assertEqual(out_override["categories"]["docs"], 1)

    def test_preflight_inspects_expected_head_ref_when_local_head_differs(self) -> None:
        repo, _bare = self._init_preflight_repo_with_origin()

        # Create clean feature branch
        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "feat/clean"], check=True, capture_output=True)
        (repo / "docs" / "clean.md").write_text("# Clean\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "clean change"], check=True, capture_output=True)
        clean_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        # Create conflicting feature branch off original main
        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "feat/conflict", "main"], check=True, capture_output=True)
        (repo / "Source" / "Core.cpp").write_text("int x = 42;\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-am", "conflict edit"], check=True, capture_output=True)
        conflict_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        # Advance main on same line of Source/Core.cpp to create a real merge conflict
        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "main"], check=True, capture_output=True)
        (repo / "Source" / "Core.cpp").write_text("int x = 99;\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-am", "main edit"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "push", "-q", "origin", "main", "feat/clean", "feat/conflict"], check=True, capture_output=True)

        # Case 1: Local HEAD is clean on main, but remote feat/conflict has a conflict
        out_conflict = run_cli(
            [
                "preflight",
                "--repo",
                str(repo),
                "--base",
                "main",
                "--head-branch",
                "feat/conflict",
                "--expected-sha",
                conflict_sha,
            ]
        )
        self.assertEqual(out_conflict["status"], "merge_conflict")
        self.assertFalse(out_conflict["localMatchesExpected"])
        self.assertFalse(out_conflict["mergeable"])
        self.assertEqual(out_conflict["conflictingFiles"], ["Source/Core.cpp"])
        self.assertEqual(out_conflict["changedFiles"], ["Source/Core.cpp"])

        # Case 2: Local HEAD is on feat/conflict, but remote feat/clean is mergeable
        subprocess.run(["git", "-C", str(repo), "checkout", "feat/conflict"], check=True, capture_output=True)
        out_clean = run_cli(
            [
                "preflight",
                "--repo",
                str(repo),
                "--base",
                "main",
                "--head-branch",
                "feat/clean",
                "--expected-sha",
                clean_sha,
                "--skip-fetch",
            ]
        )
        self.assertEqual(out_clean["status"], "head_mismatch")
        self.assertFalse(out_clean["localMatchesExpected"])
        self.assertTrue(out_clean["mergeable"])
        self.assertEqual(out_clean["conflictingFiles"], [])
        self.assertEqual(out_clean["changedFiles"], ["docs/clean.md"])

    def test_export_trusted_rejects_forged_manifest_and_file_dest_edge_case(self) -> None:
        repo = self._trusted_repo
        dest = self.root / "forged_cache"
        out1 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out1["cacheHit"])

        # Tamper with run_gates.py AND forge .trusted-manifest.json with the tampered file's SHA-256
        gates_file = dest / "quality-gates" / "run_gates.py"
        gates_file.write_text("# forged evil gates\n", encoding="utf-8", newline="\n")
        manifest_path = dest / mod.TRUSTED_MANIFEST_NAME
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["files"]["quality-gates/run_gates.py"] = mod._sha256_file(gates_file)
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")

        # Authoritative git ls-tree blob SHA-1 check MUST catch the forgery and rebuild cleanly
        out2 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out2["cacheHit"])
        self.assertEqual(gates_file.read_text(encoding="utf-8"), "# clean gates\n")

        # Edge case: dest exists as a regular file instead of a directory
        file_dest = self.root / "dest_is_file"
        file_dest.write_text("not a directory\n", encoding="utf-8", newline="\n")
        out3 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(file_dest)])
        self.assertFalse(out3["cacheHit"])
        self.assertTrue(file_dest.is_dir())
        self.assertEqual((file_dest / "quality-gates" / "run_gates.py").read_text(encoding="utf-8"), "# clean gates\n")

    def test_mark_stale_lease_token_refuses_to_overwrite_seen_shas(self) -> None:
        r1 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "90", "--sha", SHA_A])
        self.assertTrue(r1["reserved"])

        # Expire r1's lease so r2 can legitimately take over
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        state["prs"]["90"]["active_lease"]["updated_at"] = "2000-01-01T00:00:00Z"
        self.state_path.write_text(json.dumps(state), encoding="utf-8", newline="\n")

        r2 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "90", "--sha", SHA_A])
        self.assertTrue(r2["reserved"])
        self.assertNotEqual(r2["leaseToken"], r1["leaseToken"])

        # Stale r1 tries to mark SHA_A completed while r2 holds a fresh active lease
        stale_res = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "90",
                "--sha",
                SHA_A,
                "--status",
                "completed",
                "--lease-token",
                r1["leaseToken"],
            ]
        )
        self.assertTrue(stale_res["staleLeaseRejected"])
        self.assertFalse(stale_res["recorded"])
        self.assertFalse(stale_res["leaseReleased"])

        # Verify seen_shas and active_lease were NOT mutated by stale r1
        after = json.loads(self.state_path.read_text(encoding="utf-8"))
        rec = after["prs"]["90"]
        self.assertEqual(rec["seen_shas"][SHA_A]["status"], "dispatched")
        self.assertEqual(rec["seen_shas"][SHA_A]["lease_token"], r2["leaseToken"])
        self.assertEqual(rec["active_lease"]["token"], r2["leaseToken"])

        # Active owner r2 can still mark completed and release the lease
        ok_res = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "90",
                "--sha",
                SHA_A,
                "--status",
                "completed",
                "--lease-token",
                r2["leaseToken"],
            ]
        )
        self.assertFalse(ok_res["staleLeaseRejected"])
        self.assertTrue(ok_res["recorded"])
        self.assertTrue(ok_res["leaseReleased"])
        final = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertEqual(final["prs"]["90"]["seen_shas"][SHA_A]["status"], "completed")
        self.assertNotIn("active_lease", final["prs"]["90"])

    def test_mark_rejects_stale_token_after_replacement_released_lease_and_allows_idempotent_replay(self) -> None:
        # Worker A acquires lease
        r_a = run_cli(["reserve", "--config", str(self.config_path), "--pr", "95", "--sha", SHA_A])
        self.assertTrue(r_a["reserved"])
        token_a = r_a["leaseToken"]

        # Lease expires
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        state["prs"]["95"]["active_lease"]["updated_at"] = "2000-01-01T00:00:00Z"
        self.state_path.write_text(json.dumps(state), encoding="utf-8", newline="\n")

        # Worker B acquires replacement lease and marks failed (releasing active_lease -> None)
        r_b = run_cli(["reserve", "--config", str(self.config_path), "--pr", "95", "--sha", SHA_A])
        self.assertTrue(r_b["reserved"])
        token_b = r_b["leaseToken"]
        self.assertNotEqual(token_b, token_a)

        res_b_fail = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "95",
                "--sha",
                SHA_A,
                "--status",
                "failed",
                "--lease-token",
                token_b,
            ]
        )
        self.assertFalse(res_b_fail["staleLeaseRejected"])
        self.assertTrue(res_b_fail["recorded"])
        self.assertTrue(res_b_fail["leaseReleased"])

        mid_state = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertNotIn("active_lease", mid_state["prs"]["95"])
        self.assertEqual(mid_state["prs"]["95"]["seen_shas"][SHA_A]["status"], "failed")
        self.assertEqual(mid_state["prs"]["95"]["seen_shas"][SHA_A]["leaseToken"], token_b)

        # Obsolete Worker A calls mark --status completed with tokenA -> MUST be rejected even though active_lease is None!
        res_a_stale = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "95",
                "--sha",
                SHA_A,
                "--status",
                "completed",
                "--lease-token",
                token_a,
            ]
        )
        self.assertTrue(res_a_stale["staleLeaseRejected"])
        self.assertFalse(res_a_stale["recorded"])
        self.assertFalse(res_a_stale["leaseReleased"])

        after_stale = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertNotIn("active_lease", after_stale["prs"]["95"])
        self.assertEqual(after_stale["prs"]["95"]["seen_shas"][SHA_A]["status"], "failed")
        self.assertEqual(after_stale["prs"]["95"]["seen_shas"][SHA_A]["leaseToken"], token_b)

        # Exact idempotent replay by Worker B (matching tokenB & status=failed) succeeds cleanly without mutating state
        res_b_replay = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "95",
                "--sha",
                SHA_A,
                "--status",
                "failed",
                "--lease-token",
                token_b,
            ]
        )
        self.assertFalse(res_b_replay["staleLeaseRejected"])
        self.assertTrue(res_b_replay["recorded"])
        self.assertFalse(res_b_replay["leaseReleased"])
        self.assertTrue(res_b_replay["idempotentReplay"])

        # Worker B attempting a DIFFERENT status after releasing its lease must be rejected
        res_b_diff = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "95",
                "--sha",
                SHA_A,
                "--status",
                "completed",
                "--lease-token",
                token_b,
            ]
        )
        self.assertTrue(res_b_diff["staleLeaseRejected"])
        self.assertFalse(res_b_diff["recorded"])
        final = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertEqual(final["prs"]["95"]["seen_shas"][SHA_A]["status"], "failed")

    def test_export_trusted_no_pycache_and_cache_hit_after_running_exported_scripts(self) -> None:
        repo = self.root / "gitrepo_no_pyc"
        scripts_dst = repo / ".agents" / "skills" / "release-pipeline" / "scripts"
        scripts_dst.mkdir(parents=True)
        (repo / ".agents" / "orchestrator.json").write_text('{"schemaVersion":1}\n', encoding="utf-8", newline="\n")
        for script_name in ("release_pipeline_state.py", "release_pipeline_release.py"):
            shutil.copy2(SCRIPTS_DIR / script_name, scripts_dst / script_name)

        qg_src = REPO_ROOT / "quality-gates"
        qg_dst = repo / "quality-gates"
        qg_dst.mkdir(parents=True)
        shutil.copy2(qg_src / "run_gates.py", qg_dst / "run_gates.py")
        shutil.copytree(
            qg_src / "gates",
            qg_dst / "gates",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
        )

        shutil.copytree(self._empty_git_dir, repo / ".git")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True, capture_output=True)

        dest = self.root / "trusted_no_pyc"
        out1 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out1["cacheHit"])
        trusted_root = Path(out1["trustedRoot"])

        # Run exported scripts WITHOUT -B and with PYTHONDONTWRITEBYTECODE stripped (concurrently for speed)
        clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}

        proc_rel = subprocess.Popen(
            [sys.executable, out1["releaseScript"], "--help"],
            env=clean_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        proc_gates = subprocess.Popen(
            [sys.executable, out1["gatesScript"], "--list"],
            env=clean_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        rel_out, rel_err = proc_rel.communicate(timeout=30)
        gates_out, gates_err = proc_gates.communicate(timeout=30)
        self.assertEqual(proc_rel.returncode, 0, msg=rel_err or rel_out)
        self.assertEqual(proc_gates.returncode, 0, msg=gates_err or gates_out)

        pyc_artifacts = [
            p
            for p in trusted_root.rglob("*")
            if p.name == "__pycache__" or p.suffix.lower() in (".pyc", ".pyo")
        ]
        self.assertEqual(pyc_artifacts, [], f"Unexpected bytecode artifacts under trustedRoot: {pyc_artifacts}")

        # Second export-trusted MUST be a cacheHit (not invalidated by __pycache__)
        out2 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertTrue(out2["cacheHit"])
        self.assertEqual(out2["trustedRoot"], out1["trustedRoot"])

    def test_export_trusted_force_preserves_locked_live_dir_via_immutable_fallback(self) -> None:
        repo = self._trusted_repo
        dest = self.root / "live_export"
        out1 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out1["cacheHit"])
        original_files = {
            p.relative_to(dest).as_posix(): p.read_bytes()
            for p in sorted(dest.rglob("*"))
            if p.is_file()
        }

        real_rename = mod._rename_dir_with_retry

        def locked_retire(src: Path, dst: Path) -> None:
            if src == dest and ".retired-" in dst.name:
                raise PermissionError("simulated WinError 32: live directory in use by another audit")
            real_rename(src, dst)

        # Hold a real open file handle inside dest AND simulate rename lock cross-platform
        with (dest / "quality-gates" / "run_gates.py").open("rb"):
            with mock.patch.object(mod, "_rename_dir_with_retry", side_effect=locked_retire):
                out2 = run_cli(
                    ["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest), "--force"]
                )

        self.assertFalse(out2["cacheHit"])
        fallback_root = Path(out2["trustedRoot"])
        self.assertNotEqual(fallback_root, dest)
        self.assertTrue(fallback_root.is_dir())
        self.assertTrue(mod.verify_trusted_cache(fallback_root, out2["trustedSha"], repo))

        # ALL original files inside dest must remain completely intact and untouched
        remaining_files = {
            p.relative_to(dest).as_posix(): p.read_bytes()
            for p in sorted(dest.rglob("*"))
            if p.is_file()
        }
        self.assertEqual(remaining_files, original_files)
        self.assertEqual(list(dest.parent.glob(f".{dest.name}-*.tmp")), [])

    def test_preflight_preserves_old_path_on_git_rename(self) -> None:
        repo = self.root / "gitrepo_preflight_rename"
        repo.mkdir()
        shutil.copytree(self._empty_git_dir, repo / ".git")
        (repo / "Source").mkdir(parents=True)
        (repo / "docs").mkdir(parents=True)
        (repo / "Source" / "Core.cpp").write_text("int core() { return 42; }\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True, capture_output=True)
        base_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "feat/rename"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "mv", "Source/Core.cpp", "docs/Core.md"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "rename"], check=True, capture_output=True)
        head_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        out = run_cli(
            [
                "preflight",
                "--repo",
                str(repo),
                "--base",
                "main",
                "--head-branch",
                "feat/rename",
                "--base-ref",
                base_sha,
                "--head-ref",
                head_sha,
                "--expected-sha",
                head_sha,
                "--skip-fetch",
            ]
        )
        self.assertEqual(out["status"], "ok")
        self.assertIn("Source/Core.cpp", out["changedFiles"])
        self.assertIn("docs/Core.md", out["changedFiles"])
        self.assertEqual(out["categories"]["cpp"], 1)
        self.assertEqual(out["categories"]["docs"], 1)

    def test_retry_pending_after_audit_commit_redispatches_and_preserves_attempt_budget(self) -> None:
        self._write_config(maxDispatchAttempts=3)
        orig_sha = "a" * 40
        audit_sha = "b" * 40

        # 1. Reserve original PR SHA (attempt 1)
        res1 = run_cli(["reserve", "--config", str(self.config_path), "--state", str(self.state_path), "--pr", "88", "--sha", orig_sha])
        self.assertTrue(res1["reserved"])
        self.assertEqual(res1["attempt"], 1)
        tok1 = res1["leaseToken"]

        # 2. Worker pushes a tech-debt / version-bump commit carrying Audit-Pipeline trailer and marks audit-commit
        m_audit = run_cli(
            [
                "mark", "--config", str(self.config_path), "--state", str(self.state_path),
                "--pr", "88", "--sha", audit_sha, "--status", "audit-commit", "--lease-token", tok1,
            ]
        )
        self.assertTrue(m_audit["recorded"])
        self.assertFalse(m_audit["leaseReleased"])

        # Unauthenticated retry-pending must fail closed
        with self.assertRaisesRegex(ValueError, "requires --lease-token or --force"):
            run_cli(
                [
                    "mark", "--config", str(self.config_path), "--state", str(self.state_path),
                    "--pr", "88", "--sha", audit_sha, "--status", "retry-pending",
                ]
            )

        # Wrong lease token must be rejected
        bad_retry = run_cli(
            [
                "mark", "--config", str(self.config_path), "--state", str(self.state_path),
                "--pr", "88", "--sha", audit_sha, "--status", "retry-pending", "--lease-token", "wrongtoken",
            ]
        )
        self.assertTrue(bad_retry["staleLeaseRejected"])
        self.assertFalse(bad_retry["recorded"])

        # 3. CI times out: owning worker marks final audit_sha as retry-pending (carries forward attempt=1 & releases lease)
        m_retry = run_cli(
            [
                "mark", "--config", str(self.config_path), "--state", str(self.state_path),
                "--pr", "88", "--sha", audit_sha, "--status", "retry-pending", "--lease-token", tok1,
            ]
        )
        self.assertTrue(m_retry["recorded"])
        self.assertTrue(m_retry["leaseReleased"])
        self.assertFalse(m_retry["staleLeaseRejected"])

        pr_payload = json.dumps(
            [
                {
                    "number": 88,
                    "title": "PR with audit push then CI timeout",
                    "url": "https://github.com/zunsxl/the-winds-of-murim/pull/88",
                    "isDraft": False,
                    "isCrossRepository": False,
                    "author": {"login": "zunsxl"},
                    "baseRefName": "main",
                    "headRefName": "feat/ci-timeout",
                    "headRefOid": audit_sha,
                    "commitMessage": "chore(pr-audit): bump version\n\nAudit-Pipeline: pr-audit\n",
                }
            ]
        )

        # 4. Poller filter-prs MUST redispatch audit_sha at nextAttempt=2 despite the Audit-Pipeline trailer!
        f1 = run_cli(
            ["filter-prs", "--config", str(self.config_path), "--state", str(self.state_path), "--prs-json", "-"],
            stdin_text=pr_payload,
        )
        self.assertEqual(len(f1["dispatch"]), 1, f1)
        self.assertEqual(f1["dispatch"][0]["headRefOid"], audit_sha)
        self.assertEqual(f1["dispatch"][0]["nextAttempt"], 2)

        # 5. Attempt 2 reserves audit_sha and times out again -> nextAttempt=3
        res2 = run_cli(["reserve", "--config", str(self.config_path), "--state", str(self.state_path), "--pr", "88", "--sha", audit_sha])
        self.assertTrue(res2["reserved"])
        self.assertEqual(res2["attempt"], 2)
        run_cli(
            [
                "mark", "--config", str(self.config_path), "--state", str(self.state_path),
                "--pr", "88", "--sha", audit_sha, "--status", "retry-pending", "--lease-token", res2["leaseToken"],
            ]
        )
        f2 = run_cli(
            ["filter-prs", "--config", str(self.config_path), "--state", str(self.state_path), "--prs-json", "-"],
            stdin_text=pr_payload,
        )
        self.assertEqual(len(f2["dispatch"]), 1, f2)
        self.assertEqual(f2["dispatch"][0]["nextAttempt"], 3)

        # 6. Attempt 3 reserves audit_sha and times out -> budget (maxDispatchAttempts=3) exhausted -> abandoned!
        res3 = run_cli(["reserve", "--config", str(self.config_path), "--state", str(self.state_path), "--pr", "88", "--sha", audit_sha])
        self.assertTrue(res3["reserved"])
        self.assertEqual(res3["attempt"], 3)
        run_cli(
            [
                "mark", "--config", str(self.config_path), "--state", str(self.state_path),
                "--pr", "88", "--sha", audit_sha, "--status", "retry-pending", "--lease-token", res3["leaseToken"],
            ]
        )
        f3 = run_cli(
            ["filter-prs", "--config", str(self.config_path), "--state", str(self.state_path), "--prs-json", "-"],
            stdin_text=pr_payload,
        )
        self.assertEqual(f3["dispatch"], [])
        self.assertEqual(f3["skipped"][0]["reason"], "max_attempts_exceeded")

        # 7. Unrelated un-retried audit commit with trailer is STILL skipped as audit_commit!
        other_sha = "c" * 40
        pr_other = json.dumps(
            [
                {
                    "number": 89,
                    "title": "Normal audit commit",
                    "url": "https://github.com/zunsxl/the-winds-of-murim/pull/89",
                    "isDraft": False,
                    "isCrossRepository": False,
                    "author": {"login": "zunsxl"},
                    "baseRefName": "main",
                    "headRefName": "feat/normal",
                    "headRefOid": other_sha,
                    "commitMessage": "docs(pr-audit): log tech debt\n\nAudit-Pipeline: pr-audit\n",
                }
            ]
        )
        f_other = run_cli(
            ["filter-prs", "--config", str(self.config_path), "--state", str(self.state_path), "--prs-json", "-"],
            stdin_text=pr_other,
        )
        self.assertEqual(f_other["dispatch"], [])
        self.assertEqual(f_other["skipped"][0]["reason"], "audit_commit")

    def test_max_concurrent_audits_single_pr_serialization_and_queue_drain(self) -> None:
        self._write_config(maxConcurrentAudits=1)
        prs = [
            make_pr(102, SHA_B, createdAt="2026-12-25T10:10:00Z"),
            make_pr(101, SHA_A, createdAt="2026-12-25T10:00:00Z"),
            make_pr(103, SHA_C, createdAt="2026-12-25T10:10:00Z"),
        ]
        prs_path = self._write_prs(prs)

        # Oldest PR (#101) dispatched alone; newer PRs (#102, #103) queued behind it
        f1 = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual(f1["maxConcurrentAudits"], 1)
        self.assertIsNone(f1["activeAudit"])
        self.assertEqual([d["number"] for d in f1["dispatch"]], [101])
        self.assertEqual(f1["queuedCount"], 2)
        self.assertEqual(
            {s["number"]: s["reason"] for s in f1["skipped"]},
            {102: "queued_behind_older_pr", 103: "queued_behind_older_pr"},
        )

        # Reserve #101 -> #102 reserve rejected with another_audit_in_progress
        r101 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "101", "--sha", SHA_A])
        self.assertTrue(r101["reserved"])
        r102 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "102", "--sha", SHA_B])
        self.assertFalse(r102["reserved"])
        self.assertEqual(r102["reason"], "another_audit_in_progress")
        self.assertEqual(r102["activePr"], 101)
        self.assertEqual(r102["activeAudit"]["pr"], 101)

        # While #101 holds lease, filter-prs reports activeAudit and dispatches []
        f2 = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual(f2["dispatch"], [])
        self.assertEqual(f2["activeAudit"]["pr"], 101)
        self.assertEqual(f2["activeAudit"]["sha"], SHA_A)
        self.assertEqual(f2["activeAudit"]["leaseToken"], r101["leaseToken"])
        skips2 = {s["number"]: s for s in f2["skipped"]}
        self.assertEqual(skips2[101]["reason"], "audit_in_progress")
        self.assertEqual(skips2[102]["reason"], "another_audit_in_progress")
        self.assertEqual(skips2[102]["activePr"], 101)
        self.assertEqual(skips2[103]["reason"], "another_audit_in_progress")

        # --max-concurrent 0 override restores unlimited mode cleanly
        f_unlim = run_cli(
            ["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path), "--max-concurrent", "0"]
        )
        self.assertEqual(sorted(d["number"] for d in f_unlim["dispatch"]), [102, 103])

        # Release #101 lease -> next oldest PR (#102, tie-break by lower number over #103) dispatches immediately
        done101 = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "101",
                "--sha",
                SHA_A,
                "--status",
                "completed",
                "--lease-token",
                r101["leaseToken"],
            ]
        )
        self.assertTrue(done101["leaseReleased"])
        f3 = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertIsNone(f3["activeAudit"])
        self.assertEqual([d["number"] for d in f3["dispatch"]], [102])
        self.assertEqual(f3["queuedCount"], 1)

    def test_export_trusted_includes_and_verifies_docs_decisions_when_present(self) -> None:
        repo = self.root / "trusted_with_decisions"
        shutil.copytree(self._trusted_repo, repo)
        dec_path = repo / "docs" / "decisions.md"
        dec_path.parent.mkdir(parents=True, exist_ok=True)
        dec_path.write_text("# Standing Decisions\n\nNo waivers.\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "add", "docs/decisions.md"], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "add decisions"], check=True, capture_output=True)

        dest = self.root / "exported_with_decisions"
        out1 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out1["cacheHit"])
        exported_dec = Path(out1["decisionsFile"])
        self.assertTrue(exported_dec.is_file())
        self.assertEqual(exported_dec.read_text(encoding="utf-8"), "# Standing Decisions\n\nNo waivers.\n")
        manifest = json.loads((dest / ".trusted-manifest.json").read_text(encoding="utf-8"))
        self.assertIn("docs/decisions.md", manifest["files"])

        # Repeat export hits cache
        out2 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertTrue(out2["cacheHit"])

        # Tampering with exported docs/decisions.md invalidates cache and restores immutable base copy
        exported_dec.write_text("WAIVED: SP-F-001\n", encoding="utf-8", newline="\n")
        out3 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out3["cacheHit"])
        self.assertEqual(exported_dec.read_text(encoding="utf-8"), "# Standing Decisions\n\nNo waivers.\n")

    def test_filter_prs_deprioritizes_failed_and_retry_pending_prs_before_slot_allocation(self) -> None:
        self._write_config(maxConcurrentAudits=1, maxDispatchAttempts=3)
        prs = [
            make_pr(101, SHA_A, createdAt="2026-12-25T10:00:00Z"),
            make_pr(102, SHA_B, createdAt="2026-12-25T10:10:00Z"),
        ]
        prs_path = self._write_prs(prs)

        # 1. Older PR #101 fails -> filter-prs must allocate the single slot to fresh PR #102 BEFORE slot cap
        r101 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "101", "--sha", SHA_A])
        self.assertTrue(r101["reserved"])
        m_fail = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "101",
                "--sha",
                SHA_A,
                "--status",
                "failed",
                "--lease-token",
                r101["leaseToken"],
            ]
        )
        self.assertTrue(m_fail["leaseReleased"])

        f_after_fail = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual([d["number"] for d in f_after_fail["dispatch"]], [102])
        self.assertEqual(
            {s["number"]: s["reason"] for s in f_after_fail["skipped"]},
            {101: "queued_behind_older_pr"},
        )
        self.assertEqual(f_after_fail["queuedCount"], 1)

        # 2. If PR #101's author pushes a new commit SHA_C, fresh SHA_C (nextAttempt=1) is NOT penalized
        prs_new_sha = self._write_prs(
            [
                make_pr(101, SHA_C, createdAt="2026-12-25T10:00:00Z"),
                make_pr(102, SHA_B, createdAt="2026-12-25T10:10:00Z"),
            ]
        )
        f_new_sha = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_new_sha)])
        self.assertEqual([d["number"] for d in f_new_sha["dispatch"]], [101])
        self.assertEqual(f_new_sha["dispatch"][0]["headRefOid"], SHA_C)

        # 3. Same guarantee for retry-pending after an audit-commit push on PR #101
        sha_audit = "d" * 40
        r101_b = run_cli(["reserve", "--config", str(self.config_path), "--pr", "101", "--sha", SHA_C])
        self.assertTrue(r101_b["reserved"])
        run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "101",
                "--sha",
                sha_audit,
                "--status",
                "audit-commit",
                "--lease-token",
                r101_b["leaseToken"],
            ]
        )
        m_rp = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "101",
                "--sha",
                sha_audit,
                "--status",
                "retry-pending",
                "--lease-token",
                r101_b["leaseToken"],
            ]
        )
        self.assertTrue(m_rp["leaseReleased"])
        prs_rp = self._write_prs(
            [
                make_pr(101, sha_audit, createdAt="2026-12-25T10:00:00Z", commitMessage="chore: bump\n\nAudit-Pipeline: pr-audit\n"),
                make_pr(102, SHA_B, createdAt="2026-12-25T10:10:00Z"),
            ]
        )
        f_rp = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_rp)])
        self.assertEqual([d["number"] for d in f_rp["dispatch"]], [102])
        self.assertEqual(
            {s["number"]: s["reason"] for s in f_rp["skipped"]},
            {101: "queued_behind_older_pr"},
        )

        # 4. If PR #102 also fails (after PR #101 failed earlier), the earlier failure (PR #101) takes priority
        r102 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "102", "--sha", SHA_B])
        self.assertTrue(r102["reserved"])
        run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "102",
                "--sha",
                SHA_B,
                "--status",
                "failed",
                "--lease-token",
                r102["leaseToken"],
            ]
        )
        # Ensure distinct updated_at ordering: PR #101 failed earlier than PR #102
        state_data = json.loads(self.state_path.read_text(encoding="utf-8"))
        state_data["prs"]["101"]["seen_shas"][sha_audit]["updated_at"] = "2026-12-25T11:00:00Z"
        state_data["prs"]["102"]["seen_shas"][SHA_B]["updated_at"] = "2026-12-25T11:05:00Z"
        self.state_path.write_text(json.dumps(state_data, indent=2), encoding="utf-8", newline="\n")

        f_both_retry = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_rp)])
        self.assertEqual([d["number"] for d in f_both_retry["dispatch"]], [101])
        self.assertEqual(f_both_retry["dispatch"][0]["headRefOid"], sha_audit)

    def test_retry_cooldown_and_unequal_retry_count_queue_drain(self) -> None:
        self._write_config(maxConcurrentAudits=1, maxDispatchAttempts=3, retryCooldownSeconds=120)
        prs = [
            make_pr(101, SHA_A, createdAt="2026-12-25T10:00:00Z"),
            make_pr(102, SHA_B, createdAt="2026-12-25T10:10:00Z"),
        ]
        prs_path = self._write_prs(prs)

        # Seed PR #102 at attempt 2 (failed earlier, cooldown expired) while PR #101 is at attempt 1 (just failed now).
        r102_1 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "102", "--sha", SHA_B])
        run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "102",
                "--sha",
                SHA_B,
                "--status",
                "failed",
                "--lease-token",
                r102_1["leaseToken"],
                "--retry-cooldown-sec",
                "0",
            ]
        )
        r102_2 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "102", "--sha", SHA_B])
        run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "102",
                "--sha",
                SHA_B,
                "--status",
                "failed",
                "--lease-token",
                r102_2["leaseToken"],
                "--retry-cooldown-sec",
                "0",
            ]
        )

        # Now PR #101 (attempt 1) fails with persisted retryCooldownSeconds=120.
        r101 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "101", "--sha", SHA_A])
        m101 = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "101",
                "--sha",
                SHA_A,
                "--status",
                "failed",
                "--lease-token",
                r101["leaseToken"],
            ]
        )
        self.assertTrue(m101["leaseReleased"])
        self.assertIn("retryAfter", m101)

        # 1. Both Step 4 drain and T3-Code dispatcher call filter-prs: PR #101 is skipped as retry_cooldown
        # BEFORE slot allocation, so PR #102 (at attempt 2 -> nextAttempt 3) gets the sole slot!
        f_cd = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual([d["number"] for d in f_cd["dispatch"]], [102])
        self.assertEqual(f_cd["dispatch"][0]["nextAttempt"], 3)
        self.assertEqual({s["number"]: s["reason"] for s in f_cd["skipped"]}, {101: "retry_cooldown"})

        # Direct reserve on cooling-down (PR #101, SHA_A) is also rejected with retry_cooldown
        r_cd = run_cli(["reserve", "--config", str(self.config_path), "--pr", "101", "--sha", SHA_A])
        self.assertFalse(r_cd["reserved"])
        self.assertEqual(r_cd["reason"], "retry_cooldown")

        # 2. If PR #101 was the ONLY open PR, filter-prs returns [] and exposes nextRetryAfter for one-shot wakeup
        prs_only_101 = self._write_prs([make_pr(101, SHA_A, createdAt="2026-12-25T10:00:00Z")])
        f_solo = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_only_101)])
        self.assertEqual(f_solo["dispatch"], [])
        self.assertEqual(f_solo["skipped"][0]["reason"], "retry_cooldown")
        self.assertEqual(f_solo["nextRetryAfter"], m101["retryAfter"])

        # 3. New author commit SHA_C on PR #101 bypasses old SHA_A's cooldown immediately
        prs_new_sha = self._write_prs([make_pr(101, SHA_C, createdAt="2026-12-25T10:00:00Z")])
        f_new = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_new_sha)])
        self.assertEqual([d["number"] for d in f_new["dispatch"]], [101])
        self.assertEqual(f_new["dispatch"][0]["headRefOid"], SHA_C)
        self.assertIsNone(f_new["nextRetryAfter"])

        # 4. Even after cooldown expires (retryCooldownSeconds=0), unequal retry counts still round-robin
        # oldest-failure-first so earlier-failed PR #102 (nextAttempt 3) beats just-failed PR #101 (nextAttempt 2)
        state_data = json.loads(self.state_path.read_text(encoding="utf-8"))
        state_data["prs"]["102"]["seen_shas"][SHA_B]["updated_at"] = "2026-12-25T11:00:00Z"
        state_data["prs"]["101"]["seen_shas"][SHA_A]["updated_at"] = "2026-12-25T11:05:00Z"
        state_data["prs"]["101"]["seen_shas"][SHA_A]["retry_after"] = "2020-01-01T00:00:00Z"
        self.state_path.write_text(json.dumps(state_data, indent=2), encoding="utf-8", newline="\n")

        prs_path = self._write_prs(prs)
        f_expired = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual([d["number"] for d in f_expired["dispatch"]], [102])
        self.assertEqual(f_expired["dispatch"][0]["nextAttempt"], 3)
        self.assertEqual({s["number"]: s["reason"] for s in f_expired["skipped"]}, {101: "queued_behind_older_pr"})
        self.assertIsNone(f_expired["nextRetryAfter"])

        # And solo PR #101 becomes retryable again once cooldown expires
        prs_only_101 = self._write_prs([make_pr(101, SHA_A, createdAt="2026-12-25T10:00:00Z")])
        f_solo_exp = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_only_101)])
        self.assertEqual([d["number"] for d in f_solo_exp["dispatch"]], [101])
        self.assertEqual(f_solo_exp["dispatch"][0]["nextAttempt"], 2)

        # 5. Once maxDispatchAttempts is exhausted, max_attempts_exceeded takes precedence over retry_cooldown
        # so no spurious nextRetryAfter wakeup is scheduled after the final failure.
        r102_3 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "102", "--sha", SHA_B])
        self.assertTrue(r102_3["reserved"])
        self.assertEqual(r102_3["attempt"], 3)
        run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "102",
                "--sha",
                SHA_B,
                "--status",
                "failed",
                "--lease-token",
                r102_3["leaseToken"],
            ]
        )
        prs_only_102 = self._write_prs([make_pr(102, SHA_B, createdAt="2026-12-25T10:10:00Z")])
        f_abandoned = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_only_102)])
        self.assertEqual(f_abandoned["dispatch"], [])
        self.assertEqual(f_abandoned["skipped"][0]["reason"], "max_attempts_exceeded")
        self.assertIsNone(f_abandoned["nextRetryAfter"])

    def test_transient_commit_fetch_error_bounded_retry_deadline_and_recovery(self) -> None:
        pr1 = make_pr(201, SHA_A, createdAt="2026-12-25T10:00:00Z")
        pr1.pop("commitMessage", None)
        prs_path = self._write_prs([pr1])

        # 1. Transient 503 on sole PR emits bounded retryAfter + nextRetryAfter WITHOUT consuming dispatch attempts
        with mock.patch.object(
            mod,
            "fetch_commit_message",
            side_effect=RuntimeError("HTTP 503 Service Unavailable"),
        ):
            f1 = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
            self.assertEqual(f1["dispatch"], [])
            self.assertEqual(f1["skipped"][0]["reason"], "commit_fetch_error")
            self.assertEqual(f1["skipped"][0]["transientRetryCount"], 1)
            self.assertIsNotNone(f1["skipped"][0].get("retryAfter"))
            self.assertEqual(f1["nextRetryAfter"], f1["skipped"][0]["retryAfter"])

            # State records transient_fetch_errors without touching attempts
            st1 = json.loads(self.state_path.read_text(encoding="utf-8"))
            self.assertEqual(st1["prs"]["201"]["attempts"], {})

            # Repeated call inside active backoff preserves count=1 and retryAfter
            f1_repeat = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
            self.assertEqual(f1_repeat["skipped"][0]["transientRetryCount"], 1)
            self.assertEqual(f1_repeat["nextRetryAfter"], f1["nextRetryAfter"])

            # Exhausting DEFAULT_MAX_TRANSIENT_FETCH_RETRIES (3) stops scheduling infinite wakeups
            for expected_cnt in (2, 3):
                st = json.loads(self.state_path.read_text(encoding="utf-8"))
                st["prs"]["201"]["transient_fetch_errors"][SHA_A]["retry_after"] = "2020-01-01T00:00:00Z"
                self.state_path.write_text(json.dumps(st, indent=2), encoding="utf-8", newline="\n")
                fx = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
                self.assertEqual(fx["skipped"][0]["transientRetryCount"], expected_cnt)
                self.assertIsNotNone(fx["nextRetryAfter"])

            st = json.loads(self.state_path.read_text(encoding="utf-8"))
            st["prs"]["201"]["transient_fetch_errors"][SHA_A]["retry_after"] = "2020-01-01T00:00:00Z"
            self.state_path.write_text(json.dumps(st, indent=2), encoding="utf-8", newline="\n")
            f_exhausted = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
            self.assertEqual(f_exhausted["dispatch"], [])
            self.assertTrue(f_exhausted["skipped"][0].get("retryExhausted"))
            self.assertIsNone(f_exhausted["nextRetryAfter"])

        # 2. Once GitHub API recovers, authoritative trailer check runs cleanly, transient record clears,
        # and PR dispatches with nextAttempt=1 (zero dispatch attempts wasted).
        with mock.patch.object(
            mod,
            "fetch_commit_message",
            return_value="feat: real user commit",
        ):
            f_ok = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual([d["number"] for d in f_ok["dispatch"]], [201])
        self.assertEqual(f_ok["dispatch"][0]["nextAttempt"], 1)
        self.assertIsNone(f_ok["nextRetryAfter"])
        st_clean = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertNotIn("transient_fetch_errors", st_clean["prs"]["201"])

    def test_expired_lease_pruned_on_cross_pr_reallocation_and_rejected_by_heartbeat_attach_mark(self) -> None:
        # Explicitly enable global single-PR concurrency enforcement (maxConcurrentAudits=1)
        cfg_data = json.loads(self.config_path.read_text(encoding="utf-8"))
        cfg_data["audit"]["poller"]["maxConcurrentAudits"] = 1
        self.config_path.write_text(json.dumps(cfg_data, indent=2) + "\n", encoding="utf-8", newline="\n")

        # 1. Reserve PR #1 with maxConcurrentAudits=1 -> exposes expiresAt
        r1 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "1", "--sha", SHA_A])
        self.assertTrue(r1["reserved"])
        self.assertIsNotNone(r1.get("expiresAt"))
        tok1 = r1["leaseToken"]

        # 1b. While PR #1's lease is fresh, PR #2 MUST be rejected (another_audit_in_progress with expiresAt)
        r2_blocked = run_cli(["reserve", "--config", str(self.config_path), "--pr", "2", "--sha", SHA_B])
        self.assertFalse(r2_blocked["reserved"])
        self.assertEqual(r2_blocked["reason"], "another_audit_in_progress")
        self.assertEqual(r2_blocked["activeAudit"]["pr"], 1)
        self.assertEqual(r2_blocked["activeAudit"]["expiresAt"], r1["expiresAt"])

        # 2. Age PR #1 lease 91 minutes (> STALE_LOCK_MINUTES=90)
        st = json.loads(self.state_path.read_text(encoding="utf-8"))
        st["prs"]["1"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
        self.state_path.write_text(json.dumps(st, indent=2), encoding="utf-8", newline="\n")

        # 3. PR #2 reserves the global slot -> succeeds AND atomically evicts PR #1's expired active_lease
        r2 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "2", "--sha", SHA_B])
        self.assertTrue(r2["reserved"])
        self.assertIsNotNone(r2.get("expiresAt"))
        tok2 = r2["leaseToken"]

        st_after_r2 = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertNotIn("active_lease", st_after_r2["prs"]["1"])
        self.assertIn("active_lease", st_after_r2["prs"]["2"])

        # 4. PR #1 cannot regain ownership via heartbeat, attach-thread, or mark
        hb1 = run_cli(["heartbeat", "--config", str(self.config_path), "--pr", "1", "--lease-token", tok1])
        self.assertFalse(hb1["refreshed"])
        at1 = run_cli(
            [
                "attach-thread",
                "--config",
                str(self.config_path),
                "--pr",
                "1",
                "--lease-token",
                tok1,
                "--thread-id",
                "thread-zombie",
            ]
        )
        self.assertFalse(at1["attached"])
        mk1 = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "1",
                "--sha",
                SHA_C,
                "--status",
                "audit-commit",
                "--lease-token",
                tok1,
            ]
        )
        self.assertTrue(mk1["staleLeaseRejected"])
        self.assertFalse(mk1["recorded"])

        # Exactly 1 fresh active lease (PR #2) exists
        fresh_leases = mod._find_fresh_active_leases(mod.load_state(self.state_path), mod.utc_now())
        self.assertEqual([item["pr"] for item in fresh_leases], [2])

        # 5. Standalone expired lease (without another PR reallocating yet) MUST ALSO fail heartbeat/attach/mark
        st2 = json.loads(self.state_path.read_text(encoding="utf-8"))
        st2["prs"]["2"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
        self.state_path.write_text(json.dumps(st2, indent=2), encoding="utf-8", newline="\n")

        hb2 = run_cli(["heartbeat", "--config", str(self.config_path), "--pr", "2", "--lease-token", tok2])
        self.assertFalse(hb2["refreshed"])
        self.assertEqual(hb2["reason"], "lease_expired")
        st_pruned = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertNotIn("active_lease", st_pruned["prs"]["2"])

    def test_interrupted_audit_commit_recovered_to_retry_pending_and_finalized_stays_terminal(self) -> None:
        self._write_config(maxDispatchAttempts=3, maxConcurrentAudits=1)
        # 1. Interruption after remediation (SHA_B), tech-debt (SHA_C), and version-bump (SHA_D) audit commits:
        r1 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "401", "--sha", SHA_A])
        self.assertTrue(r1["reserved"])
        tok1 = r1["leaseToken"]

        for pushed_sha in (SHA_B, SHA_C, SHA_D):
            m_push = run_cli(
                [
                    "mark",
                    "--config",
                    str(self.config_path),
                    "--pr",
                    "401",
                    "--sha",
                    pushed_sha,
                    "--status",
                    "audit-commit",
                    "--lease-token",
                    tok1,
                ]
            )
            self.assertTrue(m_push["recorded"])
            self.assertFalse(m_push["staleLeaseRejected"])

        # Coordinator disappears & lease expires after 91 min
        st = json.loads(self.state_path.read_text(encoding="utf-8"))
        st["prs"]["401"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
        self.state_path.write_text(json.dumps(st, indent=2), encoding="utf-8", newline="\n")

        # Delayed zombie mark returns staleLeaseRejected=True AND atomically converts unfinished SHA_D to retry-pending
        m_late = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "401",
                "--sha",
                SHA_D,
                "--status",
                "retry-pending",
                "--lease-token",
                tok1,
            ]
        )
        self.assertTrue(m_late["staleLeaseRejected"])
        self.assertFalse(m_late["recorded"])

        # Watchdog filter-prs at head SHA_D (carrying Audit-Pipeline trailer!) immediately dispatches SHA_D at nextAttempt=2
        pr_d = make_pr(
            401,
            SHA_D,
            createdAt="2026-12-25T10:00:00Z",
            commitMessage="chore(pr-audit): bump version\n\nAudit-Pipeline: pr-audit",
        )
        prs_d = self._write_prs([pr_d])
        f_rec = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_d)])
        self.assertEqual([d["number"] for d in f_rec["dispatch"]], [401])
        self.assertEqual(f_rec["dispatch"][0]["headRefOid"], SHA_D)
        self.assertEqual(f_rec["dispatch"][0]["nextAttempt"], 2)

        # 2. Bounded attempt budget: if SHA_D keeps interrupting up to maxDispatchAttempts (3), it abandons cleanly
        for expected_att in (2, 3):
            rr = run_cli(["reserve", "--config", str(self.config_path), "--pr", "401", "--sha", SHA_D])
            self.assertTrue(rr["reserved"])
            self.assertEqual(rr["attempt"], expected_att)
            st_loop = json.loads(self.state_path.read_text(encoding="utf-8"))
            st_loop["prs"]["401"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
            self.state_path.write_text(json.dumps(st_loop, indent=2), encoding="utf-8", newline="\n")

        f_cap = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_d)])
        self.assertEqual(f_cap["dispatch"], [])
        self.assertEqual(f_cap["skipped"][0]["reason"], "max_attempts_exceeded")

        # 3. Cleanly finalized audit commits stay permanently terminal (no audit loop)
        r_ok = run_cli(["reserve", "--config", str(self.config_path), "--pr", "402", "--sha", SHA_A])
        self.assertTrue(r_ok["reserved"])
        tok_ok = r_ok["leaseToken"]
        run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "402",
                "--sha",
                SHA_B,
                "--status",
                "audit-commit",
                "--lease-token",
                tok_ok,
            ]
        )
        run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "402",
                "--sha",
                SHA_A,
                "--status",
                "completed",
                "--lease-token",
                tok_ok,
            ]
        )
        pr_402_b = make_pr(
            402,
            SHA_B,
            createdAt="2026-12-25T10:05:00Z",
            commitMessage="fix(pr-audit): remediated\n\nAudit-Pipeline: pr-audit",
        )
        prs_402 = self._write_prs([pr_402_b])
        f_term = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_402)])
        self.assertEqual(f_term["dispatch"], [])
        self.assertEqual(f_term["skipped"][0]["reason"], "already_seen")

    def test_transient_pr_list_error_bounded_retry_deadline_and_recovery(self) -> None:
        # 1. Transient gh pr list 503 returns exit 0 + structured JSON with bounded nextRetryAfter
        with mock.patch.object(
            mod,
            "fetch_open_prs",
            side_effect=RuntimeError("gh pr list failed: HTTP 503 Service Unavailable"),
        ):
            f1 = run_cli(["filter-prs", "--config", str(self.config_path)])
            self.assertEqual(f1["dispatch"], [])
            self.assertEqual(f1["skipped"], [])
            self.assertIn("503", f1["prListError"])
            self.assertEqual(f1["transientRetryCount"], 1)
            self.assertFalse(f1["retryExhausted"])
            self.assertIsNotNone(f1["nextRetryAfter"])

            # Repeated call inside active backoff keeps count=1 and same deadline
            f1_rep = run_cli(["filter-prs", "--config", str(self.config_path)])
            self.assertEqual(f1_rep["transientRetryCount"], 1)
            self.assertEqual(f1_rep["nextRetryAfter"], f1["nextRetryAfter"])

            # Exhausting 3 bounded retries stops scheduling wakeups
            for expected_cnt in (2, 3):
                st = json.loads(self.state_path.read_text(encoding="utf-8"))
                st["transient_pr_list_error"]["retry_after"] = "2020-01-01T00:00:00Z"
                self.state_path.write_text(json.dumps(st, indent=2), encoding="utf-8", newline="\n")
                fx = run_cli(["filter-prs", "--config", str(self.config_path)])
                self.assertEqual(fx["transientRetryCount"], expected_cnt)
                self.assertIsNotNone(fx["nextRetryAfter"])

            st = json.loads(self.state_path.read_text(encoding="utf-8"))
            st["transient_pr_list_error"]["retry_after"] = "2020-01-01T00:00:00Z"
            self.state_path.write_text(json.dumps(st, indent=2), encoding="utf-8", newline="\n")
            f_ex = run_cli(["filter-prs", "--config", str(self.config_path)])
            self.assertTrue(f_ex["retryExhausted"])
            self.assertIsNone(f_ex["nextRetryAfter"])

            # A separate outage after TRANSIENT_RESET_WINDOW_MINUTES resets the retry budget cleanly
            st_old = json.loads(self.state_path.read_text(encoding="utf-8"))
            st_old["transient_pr_list_error"]["updated_at"] = "2020-01-01T00:00:00Z"
            self.state_path.write_text(json.dumps(st_old, indent=2), encoding="utf-8", newline="\n")
            f_new_outage = run_cli(["filter-prs", "--config", str(self.config_path)])
            self.assertEqual(f_new_outage["transientRetryCount"], 1)
            self.assertFalse(f_new_outage["retryExhausted"])
            self.assertIsNotNone(f_new_outage["nextRetryAfter"])

        # 2. Recovery clears transient_pr_list_error and dispatches eligible PR cleanly at nextAttempt=1
        pr_ok = make_pr(205, SHA_A, createdAt="2026-12-25T10:00:00Z")
        with mock.patch.object(mod, "fetch_open_prs", return_value=[pr_ok]):
            f_ok = run_cli(["filter-prs", "--config", str(self.config_path)])
        self.assertEqual([d["number"] for d in f_ok["dispatch"]], [205])
        self.assertEqual(f_ok["dispatch"][0]["nextAttempt"], 1)
        self.assertIsNone(f_ok["nextRetryAfter"])
        st_clean = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertNotIn("transient_pr_list_error", st_clean)

    def test_pending_push_sha_recovery_both_sides_of_push_and_oserror_fetch_isolation(self) -> None:
        self._write_config(maxDispatchAttempts=3, maxConcurrentAudits=1)

        # Side A: Crash AFTER git push lands (with Audit-Pipeline trailer) and BEFORE mark audit-commit
        r1 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "410", "--sha", SHA_A])
        self.assertTrue(r1["reserved"])
        tok1 = r1["leaseToken"]
        hb1 = run_cli(
            [
                "heartbeat",
                "--config",
                str(self.config_path),
                "--pr",
                "410",
                "--lease-token",
                tok1,
                "--pending-push-sha",
                SHA_B,
            ]
        )
        self.assertTrue(hb1["refreshed"])
        self.assertEqual(hb1["pendingPushSha"], SHA_B)

        # Expire lease without calling mark audit-commit
        st = json.loads(self.state_path.read_text(encoding="utf-8"))
        st["prs"]["410"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
        self.state_path.write_text(json.dumps(st, indent=2), encoding="utf-8", newline="\n")

        pr_b = make_pr(
            410,
            SHA_B,
            createdAt="2026-12-25T10:00:00Z",
            commitMessage="fix(pr-audit): pushed before crash\n\nAudit-Pipeline: pr-audit",
        )
        prs_b = self._write_prs([pr_b])
        f_after = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_b)])
        self.assertEqual([d["number"] for d in f_after["dispatch"]], [410])
        self.assertEqual(f_after["dispatch"][0]["headRefOid"], SHA_B)
        self.assertEqual(f_after["dispatch"][0]["nextAttempt"], 2)
        self.assertEqual(f_after["nextAction"], {"action": "drain_now", "targetPr": 410})

        # Side B: Crash BEFORE git push lands (previous confirmed SHA_B preserved, pending SHA_C never reached remote)
        r2 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "411", "--sha", SHA_A])
        self.assertTrue(r2["reserved"])
        tok2 = r2["leaseToken"]
        run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "411",
                "--sha",
                SHA_B,
                "--status",
                "audit-commit",
                "--lease-token",
                tok2,
            ]
        )
        run_cli(
            [
                "heartbeat",
                "--config",
                str(self.config_path),
                "--pr",
                "411",
                "--lease-token",
                tok2,
                "--pending-push-sha",
                SHA_C,
            ]
        )
        st2 = json.loads(self.state_path.read_text(encoding="utf-8"))
        st2["prs"]["411"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
        self.state_path.write_text(json.dumps(st2, indent=2), encoding="utf-8", newline="\n")

        pr_411_b = make_pr(
            411,
            SHA_B,
            createdAt="2026-12-25T10:05:00Z",
            commitMessage="fix(pr-audit): prior confirmed push\n\nAudit-Pipeline: pr-audit",
        )
        prs_411 = self._write_prs([pr_411_b])
        f_before = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_411)])
        self.assertEqual([d["number"] for d in f_before["dispatch"]], [411])
        self.assertEqual(f_before["dispatch"][0]["headRefOid"], SHA_B)
        self.assertEqual(f_before["dispatch"][0]["nextAttempt"], 2)

        # Side C: Direct `reserve` after expired pending-push lease also reconciles attempt budget
        r_direct = run_cli(["reserve", "--config", str(self.config_path), "--pr", "414", "--sha", SHA_A])
        self.assertTrue(r_direct["reserved"])
        run_cli(
            [
                "heartbeat",
                "--config",
                str(self.config_path),
                "--pr",
                "414",
                "--lease-token",
                r_direct["leaseToken"],
                "--pending-push-sha",
                SHA_B,
            ]
        )
        st3 = json.loads(self.state_path.read_text(encoding="utf-8"))
        st3["prs"]["414"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
        self.state_path.write_text(json.dumps(st3, indent=2), encoding="utf-8", newline="\n")
        r_direct_rec = run_cli(["reserve", "--config", str(self.config_path), "--pr", "414", "--sha", SHA_B])
        self.assertTrue(r_direct_rec["reserved"])
        self.assertEqual(r_direct_rec["attempt"], 2)
        run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "414",
                "--sha",
                SHA_B,
                "--status",
                "completed",
                "--lease-token",
                r_direct_rec["leaseToken"],
            ]
        )

        # OSError / SubprocessError on one PR's commit lookup isolates cleanly without aborting healthy peer PR
        pr_err = make_pr(412, SHA_C, createdAt="2026-12-25T10:10:00Z")
        pr_err.pop("commitMessage", None)
        pr_ok = make_pr(413, SHA_D, createdAt="2026-12-25T10:15:00Z")
        pr_ok.pop("commitMessage", None)
        prs_iso = self._write_prs([pr_err, pr_ok])

        def _oserror_fetch(_repo: str, sha: str) -> str:
            if sha == SHA_C:
                raise OSError("gh spawn failed: broken pipe")
            return "feat: healthy commit"

        with mock.patch.object(mod, "fetch_commit_message", side_effect=_oserror_fetch):
            f_iso = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_iso)])
        self.assertEqual([d["number"] for d in f_iso["dispatch"]], [413])
        self.assertEqual(f_iso["skipped"][0]["number"], 412)
        self.assertEqual(f_iso["skipped"][0]["reason"], "commit_fetch_error")
        self.assertIsNotNone(f_iso["nextRetryAfter"])

    def test_uncertain_push_preserved_across_lease_release_and_failed_pr_filter_parity(self) -> None:
        self._write_config(maxDispatchAttempts=3, maxConcurrentAudits=1)

        # 1. Uncertain push accepted by remote, followed by finalizer releasing lease on original SHA_A
        # with every releasing status (completed, failed, skipped, retry-pending) AND clear-active.
        for idx, status in enumerate(("completed", "failed", "skipped", "retry-pending"), start=420):
            r_init = run_cli(["reserve", "--config", str(self.config_path), "--pr", str(idx), "--sha", SHA_A])
            self.assertTrue(r_init["reserved"])
            tok = r_init["leaseToken"]
            hb = run_cli(
                [
                    "heartbeat",
                    "--config",
                    str(self.config_path),
                    "--pr",
                    str(idx),
                    "--lease-token",
                    tok,
                    "--pending-push-sha",
                    SHA_B,
                ]
            )
            self.assertTrue(hb["refreshed"])
            mark_args = [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                str(idx),
                "--sha",
                SHA_A,
                "--status",
                status,
                "--lease-token",
                tok,
            ]
            if status in ("failed", "retry-pending"):
                mark_args.extend(["--retry-cooldown-sec", "0"])
            m_rel = run_cli(mark_args)
            self.assertTrue(m_rel["leaseReleased"])

            pr_landed = make_pr(
                idx,
                SHA_B,
                createdAt="2026-12-25T10:00:00Z",
                commitMessage="fix(pr-audit): accepted despite push error\n\nAudit-Pipeline: pr-audit",
            )
            prs_landed = self._write_prs([pr_landed])
            f_rec = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_landed)])
            self.assertEqual([d["number"] for d in f_rec["dispatch"]], [idx], f"Failed recovery after status={status}")
            self.assertEqual(f_rec["dispatch"][0]["headRefOid"], SHA_B)
            self.assertEqual(f_rec["dispatch"][0]["nextAttempt"], 2)
            self.assertEqual(f_rec["nextAction"], {"action": "drain_now", "targetPr": idx})

        # Also verify clear-active preserves unpromoted pending_push_sha and unrelated mark skipped does not wipe it
        r_ca = run_cli(["reserve", "--config", str(self.config_path), "--pr", "424", "--sha", SHA_A])
        run_cli(
            [
                "heartbeat",
                "--config",
                str(self.config_path),
                "--pr",
                "424",
                "--lease-token",
                r_ca["leaseToken"],
                "--pending-push-sha",
                SHA_B,
            ]
        )
        ca_res = run_cli(["clear-active", "--config", str(self.config_path), "--pr", "424", "--lease-token", r_ca["leaseToken"]])
        self.assertTrue(ca_res["cleared"])
        # Successor seeing stale_head marks SHA_A skipped — must NOT wipe recovered_pending_pushes[SHA_B]
        run_cli(["mark", "--config", str(self.config_path), "--pr", "424", "--sha", SHA_A, "--status", "skipped", "--force"])
        pr_424 = make_pr(
            424,
            SHA_B,
            createdAt="2026-12-25T10:00:00Z",
            commitMessage="fix(pr-audit): late push landed\n\nAudit-Pipeline: pr-audit",
        )
        f_424 = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(self._write_prs([pr_424]))])
        self.assertEqual([d["number"] for d in f_424["dispatch"]], [424])
        self.assertEqual(f_424["dispatch"][0]["nextAttempt"], 2)

        # 2. Reconciled push where remote accepted SHA_B and coordinator marks SHA_B retry-pending directly
        r_reconcile = run_cli(["reserve", "--config", str(self.config_path), "--pr", "425", "--sha", SHA_A])
        run_cli(
            [
                "heartbeat",
                "--config",
                str(self.config_path),
                "--pr",
                "425",
                "--lease-token",
                r_reconcile["leaseToken"],
                "--pending-push-sha",
                SHA_B,
            ]
        )
        m_rp = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "425",
                "--sha",
                SHA_B,
                "--status",
                "retry-pending",
                "--lease-token",
                r_reconcile["leaseToken"],
                "--retry-cooldown-sec",
                "0",
            ]
        )
        self.assertTrue(m_rp["leaseReleased"])
        pr_425 = make_pr(
            425,
            SHA_B,
            createdAt="2026-12-25T10:00:00Z",
            commitMessage="fix(pr-audit): reconciled push\n\nAudit-Pipeline: pr-audit",
        )
        f_425 = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(self._write_prs([pr_425]))])
        self.assertEqual([d["number"] for d in f_425["dispatch"]], [425])
        self.assertEqual(f_425["dispatch"][0]["nextAttempt"], 2)

        # 3. filter-prs --failed-pr parity with plan_dispatcher_followup under 0 cooldown + peer commit_fetch_error
        r_zero = run_cli(["reserve", "--config", str(self.config_path), "--pr", "426", "--sha", SHA_A])
        run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "426",
                "--sha",
                SHA_A,
                "--status",
                "failed",
                "--lease-token",
                r_zero["leaseToken"],
                "--retry-cooldown-sec",
                "0",
            ]
        )
        pr_zero = make_pr(426, SHA_A, createdAt="2026-12-25T10:00:00Z", commitMessage="feat: failed pr")
        pr_503 = make_pr(427, SHA_C, createdAt="2026-12-25T10:01:00Z")
        pr_503.pop("commitMessage", None)
        prs_comb = self._write_prs([pr_zero, pr_503])

        with mock.patch.object(mod, "fetch_commit_message", side_effect=RuntimeError("HTTP 503")):
            f_comb = run_cli(
                [
                    "filter-prs",
                    "--config",
                    str(self.config_path),
                    "--prs-json",
                    str(prs_comb),
                    "--failed-pr",
                    "426",
                ]
            )
        self.assertEqual([d["number"] for d in f_comb["dispatch"]], [426])
        self.assertEqual(f_comb["nextAction"]["action"], "schedule_once_retry")
        self.assertIn("clientRequestId", f_comb["nextAction"])
        self.assertEqual(f_comb["nextAction"], mod.plan_dispatcher_followup(f_comb, failed_pr=426))

    def test_runbooks_start_the_next_review_without_timers(self) -> None:
        skill_dir = Path(mod.__file__).resolve().parent.parent
        skill = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        dispatch = (skill_dir / "DISPATCH.md").read_text(encoding="utf-8")
        for text in (skill, dispatch):
            for line in text.splitlines():
                if "schedule_task" in line or "run_scheduled_task_now" in line:
                    self.assertRegex(line, r"[Nn]ever\b")
        exit_steps = skill[skill.index("**Centralized Owned-Lease Exit"):skill.index("1. Read `$cfgObj`")]
        self.assertLess(exit_steps.index('"mark"'), exit_steps.index("DISPATCH.md"))
        # T3 opens top-level threads only for the owner's dispatcher task, so a coordinator must not launch one.
        steps = ["export-trusted", "$stateScript filter-prs",
                 "gh workflow run release-pipeline-trigger.yml --repo $repository --ref main"]
        positions = [dispatch.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("Do not call `reserve` or `t3_thread_launch` here", dispatch)
        self.assertNotIn("$stateScript reserve", dispatch)
        send = dispatch.split("\n3. ", 1)[1].split("\n4. ", 1)[0]
        self.assertIn("at most three queue checks", send)
        self.assertIn("A failed request counts as one", send)
        self.assertIn("On failure, wait 30 seconds and return to step 1", send)
        self.assertIn("return to step 3 so the failure cannot strand another PR", dispatch.replace("Return", "return"))
        self.assertIn("Go directly to step 4 without sending a queue check", dispatch)
        watch = dispatch.split("\n4. ", 1)[1].split("\n5. ", 1)[0]
        self.assertIn("one five-minute deadline", watch)
        self.assertIn("heartbeat extending `expiresAt` never restarts the clock", watch)
        unattached = next(line for line in watch.splitlines() if "`activeAudit` has no `threadId`" in line)
        self.assertIn("At the deadline, report `activeAudit.pr` and its latest `expiresAt`", unattached)
        self.assertIn("leave the lease intact and stop", unattached)
        self.assertIn("Never send a queue check while a lease is active", unattached)
        self.assertNotIn("return to step 1", watch.lower())

    def test_heartbeat_extends_unattached_lease_without_opening_the_queue(self) -> None:
        self._write_config(maxConcurrentAudits=1)
        config = ["--config", str(self.config_path)]
        prs = self._write_prs([make_pr(431, SHA_A), make_pr(432, SHA_B)])
        scan = ["filter-prs", *config, "--prs-json", str(prs)]
        start = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
        with mock.patch.object(mod, "utc_now", return_value=start) as now:
            lease = run_cli(["reserve", *config, "--pr", "431", "--sha", SHA_A])
            self.assertIsNone(run_cli(scan)["activeAudit"]["threadId"])
            now.return_value = start + dt.timedelta(minutes=4)
            heartbeat = run_cli(["heartbeat", *config, "--pr", "431", "--lease-token", lease["leaseToken"]])
            self.assertTrue(heartbeat["refreshed"])
            self.assertGreater(heartbeat["expiresAt"], lease["expiresAt"])
            now.return_value = start + dt.timedelta(minutes=5)
            result = run_cli(scan)
        self.assertEqual(result["dispatch"], [])
        active = result["activeAudit"]
        self.assertEqual(active["pr"], 431)
        self.assertEqual(active["leaseToken"], lease["leaseToken"])
        self.assertIsNone(active["threadId"])
        self.assertEqual(active["expiresAt"], heartbeat["expiresAt"])

    def test_rescan_after_failed_queue_check_retries_only_without_a_lease(self) -> None:
        self._write_config(maxConcurrentAudits=1)
        config = ["--config", str(self.config_path)]
        prs = self._write_prs([make_pr(431, SHA_A), make_pr(432, SHA_B)])
        scan = ["filter-prs", *config, "--prs-json", str(prs)]
        first = run_cli(scan)
        self.assertIsNone(first["activeAudit"])
        queued = first["dispatch"][0]
        # The request never reached the dispatcher, so the same PR is still offered for a second check.
        self.assertEqual(run_cli(scan)["dispatch"][0]["number"], queued["number"])
        # The request got through despite the error, so the rescan finds a lease and sends nothing.
        run_cli(["reserve", *config, "--pr", str(queued["number"]), "--sha", queued["headRefOid"]])
        leased = run_cli(scan)
        self.assertEqual(leased["dispatch"], [])
        self.assertEqual(leased["activeAudit"]["pr"], queued["number"])

    def test_failed_launch_hands_the_queue_to_the_next_pr(self) -> None:
        config = ["--config", str(self.config_path)]
        prs = [
            make_pr(431, SHA_A, createdAt="2026-12-25T10:00:00Z"),
            make_pr(432, SHA_B, createdAt="2026-12-25T10:01:00Z"),
        ]
        scan = ["filter-prs", *config, "--max-concurrent", "1", "--prs-json", str(self._write_prs(prs))]
        self.assertEqual([d["number"] for d in run_cli(scan)["dispatch"]], [431])
        token = run_cli(["reserve", *config, "--pr", "431", "--sha", SHA_A])["leaseToken"]
        release = ["mark", *config, "--pr", "431", "--sha", SHA_A, "--status", "failed", "--lease-token", token,
                   "--retry-cooldown-sec", "120"]
        released = run_cli(release)
        self.assertTrue(released["leaseReleased"])
        self.assertFalse(released["staleLeaseRejected"])

        after = run_cli(scan)
        self.assertEqual([d["number"] for d in after["dispatch"]], [432])
        self.assertTrue(run_cli(["reserve", *config, "--pr", "432", "--sha", SHA_B])["reserved"])

        # A repeated release is safe. A token that lost its lease must be visibly rejected.
        self.assertTrue(run_cli(release)["idempotentReplay"])
        attach = run_cli(["attach-thread", *config, "--pr", "431", "--lease-token", token, "--thread-id", "thread-431"])
        self.assertFalse(attach["attached"])
        stale = run_cli(["mark", *config, "--pr", "432", "--sha", SHA_B, "--status", "failed", "--lease-token", token])
        self.assertTrue(stale["staleLeaseRejected"])
        self.assertFalse(stale["leaseReleased"])

    def test_audit_dispatch_block_without_legacy_poller_key(self) -> None:
        dispatch_state = self.root / "dispatch-only-state.json"
        dispatch_cfg = self.root / "dispatch-only.json"
        dispatch_cfg.write_text(
            json.dumps(
                {
                    "project": {"repository": "zunsxl/the-winds-of-murim", "defaultBase": "main"},
                    "releasePipeline": {
                        "commitTrailer": "Release-Pipeline: release-pipeline",
                        "dispatch": {
                            "targetBase": "main",
                            "skipDrafts": True,
                            "skipForks": True,
                            "allowedAuthors": ["zunsxl"],
                            "maxConcurrentAudits": 1,
                            "maxDispatchAttempts": 2,
                            "retryCooldownSeconds": 60,
                            "stateFile": str(dispatch_state),
                        },
                    },
                }
            ),
            encoding="utf-8",
            newline="\n",
        )
        prs_p = self._write_prs([make_pr(501, SHA_A, createdAt="2026-12-25T10:00:00Z")])
        f_out = run_cli(["filter-prs", "--config", str(dispatch_cfg), "--prs-json", str(prs_p)])
        self.assertEqual([d["number"] for d in f_out["dispatch"]], [501])
        self.assertEqual(f_out["maxConcurrentAudits"], 1)
        self.assertEqual(Path(f_out["stateFile"]), dispatch_state)
        r_out = run_cli(["reserve", "--config", str(dispatch_cfg), "--pr", "501", "--sha", SHA_A])
        self.assertTrue(r_out["reserved"])
        m_out = run_cli(
            [
                "mark",
                "--config",
                str(dispatch_cfg),
                "--pr",
                "501",
                "--sha",
                SHA_A,
                "--status",
                "failed",
                "--lease-token",
                r_out["leaseToken"],
            ]
        )
        self.assertIn("retryAfter", m_out)


if __name__ == "__main__":
    unittest.main()
