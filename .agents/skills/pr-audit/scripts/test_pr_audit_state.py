"""Comprehensive regression tests for pr_audit_state.py."""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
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
        self._write_config(maxConcurrentAudits=2)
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

    def test_global_single_pr_serialization_and_oldest_first(self) -> None:
        # Unordered open PRs (GitHub newest-first): #61 newer than #60, #62 same timestamp as #60
        open_prs = [
            make_pr(61, SHA_C, createdAt="2026-12-24T17:43:47Z"),
            make_pr(62, SHA_D, createdAt="2026-12-24T17:34:43Z"),
            make_pr(60, SHA_B, createdAt="2026-12-24T17:34:43Z"),
        ]
        prs_path = self._write_prs(open_prs)

        # With no active audit, only the single oldest open PR (#60, tie-broken by number) is dispatched
        out_idle = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertNotIn("activeAudit", out_idle)
        self.assertEqual([item["number"] for item in out_idle["dispatch"]], [60])
        skipped_idle = {s["number"]: s for s in out_idle["skipped"]}
        self.assertEqual(skipped_idle[62]["reason"], "queued_behind_older_pr")
        self.assertEqual(skipped_idle[62]["queued_behind_pr"], 60)
        self.assertEqual(skipped_idle[61]["reason"], "queued_behind_older_pr")
        self.assertEqual(skipped_idle[61]["queued_behind_pr"], 60)

        # Reserve PR #59 (simulating PR #59 already merged & absent from open PRs, but still building Step 3D)
        r59 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "59", "--sha", SHA_A])
        self.assertTrue(r59["reserved"])

        # filter-prs must return dispatch=[] and report activeAudit for PR #59
        out_busy = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual(out_busy["dispatch"], [])
        self.assertEqual(out_busy["activeAudit"]["pr"], 59)
        self.assertEqual(out_busy["activeAudit"]["sha"], SHA_A)
        skipped_busy = {s["number"]: s for s in out_busy["skipped"]}
        self.assertEqual(skipped_busy[60]["reason"], "another_audit_in_progress")
        self.assertEqual(skipped_busy[60]["active_pr"], 59)
        self.assertEqual(skipped_busy[61]["reason"], "another_audit_in_progress")
        self.assertEqual(skipped_busy[61]["active_pr"], 59)

        # reserve for PR #61 must be atomically rejected while PR #59 holds the global lease
        r61 = run_cli(["reserve", "--config", str(self.config_path), "--pr", "61", "--sha", SHA_C])
        self.assertFalse(r61["reserved"])
        self.assertEqual(r61["reason"], "another_audit_in_progress")
        self.assertEqual(r61["activeAudit"]["pr"], 59)

        # Releasing PR #59's lease unblocks the oldest open PR (#60)
        done59 = run_cli(
            [
                "mark",
                "--config",
                str(self.config_path),
                "--pr",
                "59",
                "--sha",
                SHA_A,
                "--status",
                "completed",
                "--lease-token",
                r59["leaseToken"],
            ]
        )
        self.assertTrue(done59["leaseReleased"])
        out_next = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
        self.assertEqual([item["number"] for item in out_next["dispatch"]], [60])

    def test_build_lock_blocks_filter_and_reserve(self) -> None:
        prs_path = self._write_prs([make_pr(60, SHA_B, createdAt="2026-12-24T17:34:43Z")])
        build_lock = self.root / "release-build.lock"
        cfg = json.loads(self.config_path.read_text(encoding="utf-8"))
        cfg["audit"]["release"] = {"buildLockFile": str(build_lock)}
        self.config_path.write_text(json.dumps(cfg), encoding="utf-8", newline="\n")

        holder_code = (
            "import os, sys\n"
            "from pathlib import Path\n"
            f"sys.path.insert(0, {str(SCRIPTS_DIR)!r})\n"
            "import pr_audit_state as s\n"
            f"p = Path({str(build_lock)!r})\n"
            "h = p.open('a+b')\n"
            "h.seek(0, os.SEEK_END)\n"
            "if h.tell() == 0:\n"
            "    h.write(b'0')\n"
            "    h.flush()\n"
            "s._lock_fd(h.fileno())\n"
            "print('LOCKED', flush=True)\n"
            "sys.stdin.readline()\n"
            "s._unlock_fd(h.fileno())\n"
            "h.close()\n"
        )
        proc = subprocess.Popen(
            [sys.executable, "-c", holder_code],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        try:
            ready = proc.stdout.readline().strip() if proc.stdout else ""
            self.assertEqual(ready, "LOCKED")
            out_locked = run_cli(["filter-prs", "--config", str(self.config_path), "--prs-json", str(prs_path)])
            self.assertEqual(out_locked["dispatch"], [])
            self.assertTrue(out_locked.get("buildLockActive"))
            self.assertEqual(out_locked["skipped"][0]["reason"], "release_build_in_progress")

            r60_locked = run_cli(["reserve", "--config", str(self.config_path), "--pr", "60", "--sha", SHA_B])
            self.assertFalse(r60_locked["reserved"])
            self.assertEqual(r60_locked["reason"], "release_build_in_progress")
        finally:
            if proc.stdin:
                proc.stdin.write("done\n")
                proc.stdin.flush()
            proc.communicate(timeout=10)

        r60_ok = run_cli(["reserve", "--config", str(self.config_path), "--pr", "60", "--sha", SHA_B])
        self.assertTrue(r60_ok["reserved"])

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
        self.assertTrue(Path(out["config"]).is_file())
        self.assertTrue(Path(out["gatesScript"]).is_file())
        self.assertTrue(out["releaseScript"].endswith("pr_audit_release.py"))

        with self.assertRaises(ValueError):
            run_cli(["export-trusted", "--repo", str(repo), "--ref", "main;calc", "--dest", str(dest)])


if __name__ == "__main__":
    unittest.main()
