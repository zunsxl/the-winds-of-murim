"""Comprehensive regression tests for release_pipeline_state.py."""

from __future__ import annotations

import contextlib
import datetime as dt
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

import release_pipeline_state as mod

SHA_A = "1" * 40
SHA_B = "2" * 40
SHA_C = "3" * 40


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


class TestReleasePipelineState(unittest.TestCase):
    _cls_tmp: tempfile.TemporaryDirectory[str]
    _empty_git_dir: Path
    _trusted_repo: Path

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

    @classmethod
    def tearDownClass(cls) -> None:
        cls._cls_tmp.cleanup()

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.state_path = self.root / "state.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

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
                "source": "correctness",
            },
            {
                "section": "advisory",
                "path": "tools/city/helper.py:12",
                "rule": "DRY",
                "title": "Extract shared helper",
                "details": "Readable cleanup.",
                "source": "code-quality",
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

    def test_only_the_owners_own_ready_branches_are_eligible(self) -> None:
        config = {
            "project": {"defaultBase": "main"},
            "releasePipeline": {"dispatch": {"targetBase": "main", "allowedAuthors": ["zunsxl"]}},
        }
        cases = {
            None: make_pr(10),
            "draft": make_pr(11, isDraft=True),
            "fork": make_pr(12, isCrossRepository=True),
            "fork_metadata_missing": {k: v for k, v in make_pr(13).items() if k != "isCrossRepository"},
            "author_not_allowed": make_pr(14, author={"login": "stranger"}),
            "base_mismatch": make_pr(15, baseRefName="develop"),
            "protected_head_branch": make_pr(19, headRefName="main"),
            "invalid_sha": make_pr(20, "shortsha"),
        }
        for expected, pr in cases.items():
            with self.subTest(expected=expected):
                self.assertEqual(mod.check_pr_eligibility(pr, config), expected)
        for ref in ("feat/x;calc", "feat/$(whoami)", "-bad-flag", "a..b"):
            with self.subTest(ref=ref):
                self.assertEqual(mod.check_pr_eligibility(make_pr(16, headRefName=ref), config), "unsafe_head_ref")
        config["releasePipeline"]["dispatch"]["allowedAuthors"] = []
        self.assertEqual(mod.check_pr_eligibility(make_pr(10), config), "author_allowlist_empty")

    def test_trailer_counts_only_in_the_last_paragraph(self) -> None:
        trailer = mod.DEFAULT_COMMIT_TRAILER
        self.assertTrue(mod.has_exact_trailer(f"fix: x\n\nBody\n\n{trailer}\n", trailer))
        self.assertFalse(mod.has_exact_trailer(f"docs: explain {trailer}\n\nA real change.", trailer))
        self.assertFalse(mod.has_exact_trailer(f"fix: x\n\n{trailer} later", trailer))

    def test_leases_expire_for_others_but_not_for_their_owner(self) -> None:
        now = mod.utc_now()
        state = mod.load_state(self.state_path)
        lease = mod.take_lease(state, 7, SHA_A, "remediate", now, 15)
        rec = mod.pr_record(state, 7)
        self.assertEqual(mod.live_leases(state, now, "remediate"), [7])
        self.assertEqual(mod.live_leases(state, now, "merge"), [])
        self.assertIn("in_progress", mod.skip_reason(rec, SHA_A, now, 3))
        self.assertIsNone(mod.owned_lease(state, 7, "someone-else"))

        later = now + dt.timedelta(minutes=16)
        self.assertIsNone(mod.skip_reason(rec, SHA_A, later, 3))
        self.assertIs(mod.owned_lease(state, 7, lease["token"]), lease)
        replacement = mod.take_lease(state, 7, SHA_A, "remediate", later, 15)
        self.assertIsNone(mod.owned_lease(state, 7, lease["token"]))
        self.assertIsNotNone(mod.owned_lease(state, 7, replacement["token"]))
        self.assertEqual(rec["shas"][SHA_A]["attempts"], 2)

    def test_outcomes_decide_whether_a_head_is_picked_up_again(self) -> None:
        now = mod.utc_now()
        state = mod.load_state(self.state_path)
        for status in ("merged", "held"):
            mod.record_outcome(state, 8, SHA_A, status, now)
            self.assertEqual(mod.skip_reason(mod.pr_record(state, 8), SHA_A, now, 3), status)
        self.assertIsNone(mod.skip_reason(mod.pr_record(state, 8), SHA_B, now, 3), "a new push starts fresh")

        mod.take_lease(state, 9, SHA_A, "merge", now, 15)
        mod.pr_record(state, 9).pop("lease")
        mod.record_outcome(state, 9, SHA_A, "failed", now, retryAfter=mod.iso_after(now, seconds=120))
        rec, later = mod.pr_record(state, 9), now + dt.timedelta(seconds=121)
        self.assertIn("cooling_down", mod.skip_reason(rec, SHA_A, now, 3))
        self.assertIsNone(mod.skip_reason(rec, SHA_A, later, 3))
        self.assertEqual(mod.skip_reason(rec, SHA_A, later, 1), "attempts_exhausted")

    def test_state_from_the_retired_pipeline_is_ignored(self) -> None:
        self.state_path.write_text('{"schemaVersion": 2, "prs": {"78": {"active_lease": {}}}}', encoding="utf-8")
        self.assertEqual(mod.load_state(self.state_path), {"schemaVersion": 3, "prs": {}})

    def test_state_survives_windows_file_locks_and_parallel_writers(self) -> None:
        real_replace, calls = os.replace, []

        def flaky_replace(src: Path, dst: Path) -> None:
            calls.append(dst)
            if len(calls) <= 2:
                raise PermissionError("simulated WinError 5")
            real_replace(src, dst)

        with mock.patch.object(mod.os, "replace", side_effect=flaky_replace), mock.patch.object(mod.time, "sleep"):
            mod.save_state(self.state_path, {"schemaVersion": 3, "prs": {}})
        self.assertEqual(len(calls), 3)

        def write(number: int) -> None:
            with mod.state_lock(self.state_path):
                state = mod.load_state(self.state_path)
                mod.record_outcome(state, number, SHA_A, "merged", mod.utc_now())
                mod.save_state(self.state_path, state)

        threads = [threading.Thread(target=write, args=(n,)) for n in range(1, 9)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        self.assertEqual(len(mod.load_state(self.state_path)["prs"]), 8)

    def test_only_open_entries_keep_a_finding_parked(self) -> None:
        item = {"section": "advisory", "path": "a.py", "rule": "PY-5", "title": "Long function", "covers": ["aa11", "bb22"]}
        mod.append_tech_debt(self.root, "debt.md", 80, SHA_A, [item])
        text = (self.root / "debt.md").read_text(encoding="utf-8")
        self.assertEqual(mod.parked_findings(text), {"aa11", "bb22"})
        self.assertEqual(mod.parked_findings(text.replace("- [ ]", "- [x]")), set())


if __name__ == "__main__":
    unittest.main()
