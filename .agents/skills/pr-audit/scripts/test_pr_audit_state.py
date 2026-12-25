"""Comprehensive regression tests for pr_audit_state.py."""

from __future__ import annotations

import contextlib
import io
import json
import os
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

import pr_audit_state as mod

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


class TestPrAuditState(unittest.TestCase):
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
        self.assertEqual(r1["clientRequestId"], f"pr-audit-40-{SHA_A[:8]}-a1")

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
            run_cli(["mark", "--config", str(self.config_path), "--pr", "60", "--sha", SHA_A, "--status", "completed"])
        self.assertEqual(calls["count"], 3)

        # Real concurrent processes updating different PRs must serialize via lockfile without lost updates
        script = str(SCRIPTS_DIR / "pr_audit_state.py")
        p1 = subprocess.Popen(
            [
                sys.executable,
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
        repo = self.root / "gitrepo"
        (repo / ".agents").mkdir(parents=True)
        (repo / "quality-gates").mkdir(parents=True)
        (repo / ".agents" / "orchestrator.json").write_text('{"schemaVersion":1}\n', encoding="utf-8", newline="\n")
        (repo / "quality-gates" / "run_gates.py").write_text("# gates\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)

        dest = self.root / "exported"
        out = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out["cacheHit"])
        self.assertTrue(Path(out["config"]).is_file())
        self.assertTrue(Path(out["gatesScript"]).is_file())
        self.assertTrue(out["releaseScript"].endswith("pr_audit_release.py"))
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
        repo = self.root / "gitrepo_cache"
        (repo / ".agents").mkdir(parents=True)
        (repo / "quality-gates").mkdir(parents=True)
        (repo / ".agents" / "orchestrator.json").write_text('{"schemaVersion":1}\n', encoding="utf-8", newline="\n")
        (repo / "quality-gates" / "run_gates.py").write_text("# gates\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)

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
        self.assertEqual((dest / "quality-gates" / "run_gates.py").read_text(encoding="utf-8"), "# gates\n")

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
        subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)], check=True, capture_output=True)
        subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
        subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", str(bare)], check=True)

        (repo / "Source").mkdir(parents=True)
        (repo / "Source" / "Core.cpp").write_text("int x = 1;\n", encoding="utf-8", newline="\n")
        (repo / "docs").mkdir(parents=True)
        (repo / "docs" / "guide.md").write_text("# Guide\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "base"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "push", "-u", "origin", "main"], check=True, capture_output=True)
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
        subprocess.run(["git", "-C", str(repo), "checkout", "main"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "checkout", "-b", "feat/conflict"], check=True, capture_output=True)
        (repo / "Source" / "Core.cpp").write_text("int x = 42;\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "commit", "-am", "feat edit"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "push", "-u", "origin", "feat/conflict"], check=True, capture_output=True)
        conflict_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        subprocess.run(["git", "-C", str(repo), "checkout", "main"], check=True, capture_output=True)
        (repo / "Source" / "Core.cpp").write_text("int x = 100;\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "commit", "-am", "main edit"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "push", "origin", "main"], check=True, capture_output=True)

        subprocess.run(["git", "-C", str(repo), "checkout", "feat/conflict"], check=True, capture_output=True)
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
        subprocess.run(["git", "init", "-b", "main", str(local_only)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(local_only), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(local_only), "config", "user.name", "Tester"], check=True)
        (local_only / "README.md").write_text("# Init\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(local_only), "add", "."], check=True)
        subprocess.run(["git", "-C", str(local_only), "commit", "-m", "init"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(local_only), "checkout", "-b", "feat/local"], check=True, capture_output=True)
        (local_only / "README.md").write_text("# Local\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(local_only), "commit", "-am", "local edit"], check=True, capture_output=True)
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
        subprocess.run(["git", "-C", str(repo), "checkout", "-b", "feat/clean"], check=True, capture_output=True)
        (repo / "docs" / "clean.md").write_text("# Clean\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "clean change"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "push", "-u", "origin", "feat/clean"], check=True, capture_output=True)
        clean_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        # Create conflicting feature branch off original main
        subprocess.run(["git", "-C", str(repo), "checkout", "main"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "checkout", "-b", "feat/conflict"], check=True, capture_output=True)
        (repo / "Source" / "Core.cpp").write_text("int x = 42;\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "commit", "-am", "conflict edit"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "push", "-u", "origin", "feat/conflict"], check=True, capture_output=True)
        conflict_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        # Advance main on same line of Source/Core.cpp to create a real merge conflict
        subprocess.run(["git", "-C", str(repo), "checkout", "main"], check=True, capture_output=True)
        (repo / "Source" / "Core.cpp").write_text("int x = 99;\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "commit", "-am", "main edit"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "push", "origin", "main"], check=True, capture_output=True)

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
        repo = self.root / "gitrepo_forged"
        (repo / ".agents").mkdir(parents=True)
        (repo / "quality-gates").mkdir(parents=True)
        (repo / ".agents" / "orchestrator.json").write_text('{"schemaVersion":1}\n', encoding="utf-8", newline="\n")
        (repo / "quality-gates" / "run_gates.py").write_text("# clean gates\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)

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
        scripts_dst = repo / ".agents" / "skills" / "pr-audit" / "scripts"
        scripts_dst.mkdir(parents=True)
        (repo / ".agents" / "orchestrator.json").write_text('{"schemaVersion":1}\n', encoding="utf-8", newline="\n")
        for script_name in ("pr_audit_state.py", "pr_audit_release.py"):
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

        subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)

        dest = self.root / "trusted_no_pyc"
        out1 = run_cli(["export-trusted", "--repo", str(repo), "--ref", "HEAD", "--dest", str(dest)])
        self.assertFalse(out1["cacheHit"])
        trusted_root = Path(out1["trustedRoot"])

        # Run exported scripts WITHOUT -B and with PYTHONDONTWRITEBYTECODE stripped
        clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}

        proc_rel = subprocess.run(
            [sys.executable, out1["releaseScript"], "--help"],
            env=clean_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc_rel.returncode, 0, msg=proc_rel.stderr or proc_rel.stdout)

        proc_gates = subprocess.run(
            [sys.executable, out1["gatesScript"], "--list"],
            env=clean_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc_gates.returncode, 0, msg=proc_gates.stderr or proc_gates.stdout)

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
        repo = self.root / "gitrepo_locked"
        (repo / ".agents").mkdir(parents=True)
        (repo / "quality-gates").mkdir(parents=True)
        (repo / ".agents" / "orchestrator.json").write_text('{"schemaVersion":1}\n', encoding="utf-8", newline="\n")
        (repo / "quality-gates" / "run_gates.py").write_text("# clean gates\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "init", str(repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)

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
        subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
        (repo / "Source").mkdir(parents=True)
        (repo / "docs").mkdir(parents=True)
        (repo / "Source" / "Core.cpp").write_text("int core() { return 42; }\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)
        base_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

        subprocess.run(["git", "-C", str(repo), "checkout", "-b", "feat/rename"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "mv", "Source/Core.cpp", "docs/Core.md"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "rename"], check=True, capture_output=True)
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


if __name__ == "__main__":
    unittest.main()
