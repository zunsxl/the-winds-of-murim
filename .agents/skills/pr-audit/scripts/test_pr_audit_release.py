"""Comprehensive regression tests for pr_audit_release.py."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import pr_audit_release as mod


def run_cli(argv: list[str]) -> dict:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = mod.main(argv)
    if rc != 0:
        raise AssertionError(f"CLI exited with {rc}")
    return json.loads(buf.getvalue())


def _canonical_ofl(header: str) -> str:
    return (
        f"{header}\n\n"
        "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007\n"
        "PREAMBLE\nPERMISSION & CONDITIONS\n"
        "Neither the Font Software nor any of its individual components\n"
        "TERMINATION\n"
        'THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.\n'
    )


def _init_git_repo(repo: Path, version: str = "0.2.16") -> None:
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "VERSION").write_text(f"{version}\n", encoding="utf-8", newline="\n")
    (repo / "Config").mkdir(exist_ok=True)
    (repo / "Config" / "DefaultGame.ini").write_text(
        "[/Script/EngineSettings.GeneralProjectSettings]\n"
        "ProjectName=The Winds of Murim\n"
        f"ProjectVersion={version}\n"
        "CompanyName=The Winds of Murim\n",
        encoding="utf-8",
        newline="\n",
    )
    notices_dir = repo / "Build" / "Notices" / "ThirdPartyNotices"
    notices_dir.mkdir(parents=True, exist_ok=True)
    body = _canonical_ofl("Source Sans 3 Copyright (c) 2023 Adobe")
    display = _canonical_ofl("Kaisei Tokumin Medium Copyright 2020 The Kaisei Project Authors")
    (repo / "Build" / "Notices" / "NOTICES.txt").write_text(
        f"FreeType\n{body}\n{display}\n", encoding="utf-8", newline="\n"
    )
    (notices_dir / "MurimBody-OFL-1.1.txt").write_text(body, encoding="utf-8", newline="\n")
    (notices_dir / "MurimDisplay-OFL-1.1.txt").write_text(display, encoding="utf-8", newline="\n")
    (repo / "docs").mkdir(exist_ok=True)
    (repo / "docs" / "notes.md").write_text("# Notes\n", encoding="utf-8", newline="\n")
    (repo / "Source").mkdir(exist_ok=True)
    (repo / "Source" / "Game.cpp").write_text("// init\n", encoding="utf-8", newline="\n")

    subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Tester"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "init"], check=True, capture_output=True)


class TestPrAuditRelease(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.repo = self.root / "repo"
        _init_git_repo(self.repo, "0.2.16")
        self.cfg_path = self.root / "orchestrator.json"
        self._write_config()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_config(self, **release_overrides: object) -> None:
        release_cfg = {
            "enabled": True,
            "mergeOnPass": True,
            "mergeMethod": "merge",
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
            "buildLockFile": str(self.root / "build.lock"),
        }
        release_cfg.update(release_overrides)
        self.cfg_path.write_text(
            json.dumps(
                {
                    "project": {"repository": "zunsxl/the-winds-of-murim", "defaultBase": "main"},
                    "audit": {"release": release_cfg, "poller": {"stateFile": str(self.root / "state.json")}},
                }
            ),
            encoding="utf-8",
            newline="\n",
        )

    def _run_plan(self, base: str = "main", head: str = "HEAD") -> dict:
        return run_cli(
            [
                "plan",
                "--config",
                str(self.cfg_path),
                "--repo",
                str(self.repo),
                "--base",
                base,
                "--head",
                head,
                "--skip-remote-check",
            ]
        )

    def test_plan_skips_build_for_docs_only_pr_and_triggers_for_game_changes(self) -> None:
        subprocess.run(["git", "-C", str(self.repo), "tag", "v0.2.16"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "checkout", "-b", "feat/docs"], check=True, capture_output=True)
        (self.repo / "docs" / "notes.md").write_text("# Updated\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "docs/notes.md"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "docs"], check=True, capture_output=True)

        plan_docs = self._run_plan()
        self.assertTrue(plan_docs["shouldMerge"])
        self.assertEqual(plan_docs["mergeMethod"], "merge")
        self.assertFalse(plan_docs["shouldBuildRelease"])
        self.assertEqual(plan_docs["reason"], "no_game_or_build_files_changed")

        # Now change a Source/ file: should trigger Win64 build + auto-bump 0.2.16 -> 0.2.17
        (self.repo / "Source" / "Game.cpp").write_text("// changed\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "Source/Game.cpp"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "code"], check=True, capture_output=True)

        plan_code = self._run_plan()
        self.assertTrue(plan_code["shouldMerge"])
        self.assertTrue(plan_code["shouldBuildRelease"])
        self.assertEqual(plan_code["targetVersion"], "0.2.17")
        self.assertEqual(plan_code["tagName"], "v0.2.17")
        self.assertTrue(plan_code["needsVersionBump"])
        self.assertEqual(plan_code["matchedPaths"], ["Source/Game.cpp"])

        # If v0.2.17 already exists as a tag too, skips cleanly to 0.2.18
        subprocess.run(["git", "-C", str(self.repo), "tag", "v0.2.17"], check=True)
        plan_skip = self._run_plan()
        self.assertEqual(plan_skip["targetVersion"], "0.2.18")

    def test_plan_keeps_untagged_pr_version_and_syncs_ini_drift(self) -> None:
        subprocess.run(["git", "-C", str(self.repo), "tag", "v0.2.16"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "checkout", "-b", "feat/v0217"], check=True, capture_output=True)
        (self.repo / "VERSION").write_text("0.2.17\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "VERSION"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "bump VERSION only"], check=True, capture_output=True)

        plan = self._run_plan()
        self.assertTrue(plan["shouldBuildRelease"])
        self.assertEqual(plan["targetVersion"], "0.2.17")
        self.assertTrue(plan["needsVersionBump"])

        bump = run_cli(["bump-version", "--repo", str(self.repo), "--version", "0.2.17"])
        self.assertEqual(bump["modifiedFiles"], ["Config/DefaultGame.ini"])
        self.assertEqual(mod.read_default_game_ini_version(self.repo), "0.2.17")
        self.assertNotIn(b"\r\n", (self.repo / "Config" / "DefaultGame.ini").read_bytes())

        # Re-running bump-version is idempotent
        bump2 = run_cli(["bump-version", "--repo", str(self.repo), "--version", "0.2.17"])
        self.assertEqual(bump2["modifiedFiles"], [])

    def test_stage_zip_notice_verification_and_pdb_rejection(self) -> None:
        stage_dir = self.root / "stage-v0.2.17-ship"
        win_dir = stage_dir / "Windows"
        (win_dir / "Engine").mkdir(parents=True)
        (win_dir / "TheWindsOfMurim.exe").write_bytes(b"MZ-test")
        (win_dir / "Engine" / "data.bin").write_bytes(b"1234")

        mod.stage_release_notices(self.repo, win_dir)
        zip_path = self.root / "TheWindsOfMurim-v0.2.17-win64.zip"
        mod.create_release_zip(win_dir, zip_path, "TheWindsOfMurim-v0.2.17-win64")
        errors = mod.verify_packaged_zip(zip_path, "TheWindsOfMurim-v0.2.17-win64", "TheWindsOfMurim", "Shipping")
        self.assertEqual(errors, [])

        # Inject a .pdb file: Shipping verifier must reject it
        (win_dir / "Engine" / "leak.pdb").write_bytes(b"PDB")
        bad_zip = self.root / "bad.zip"
        mod.create_release_zip(win_dir, bad_zip, "TheWindsOfMurim-v0.2.17-win64")
        bad_errors = mod.verify_packaged_zip(bad_zip, "TheWindsOfMurim-v0.2.17-win64", "TheWindsOfMurim", "Shipping")
        self.assertTrue(any(".pdb" in e for e in bad_errors))

    def test_build_and_release_end_to_end_mocked_uat_and_gh(self) -> None:
        # Prepare a bare origin remote so fetch/merge-base/checkout run against real git
        bare = self.root / "origin.git"
        subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "remote", "add", "origin", str(bare)], check=True)
        run_cli(["bump-version", "--repo", str(self.repo), "--version", "0.2.17"])
        subprocess.run(["git", "-C", str(self.repo), "add", "VERSION", "Config/DefaultGame.ini"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "v0.2.17"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "-u", "origin", "main"], check=True, capture_output=True)
        commit_sha = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()

        fake_uat = self.root / "RunUAT.bat"
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        out_dir = self.root / "out"

        def fake_build(uat_path, project_file, stage_dir, platform, client_config, ddc_dir):
            win = stage_dir / "Windows"
            (win / "Engine").mkdir(parents=True)
            (win / "TheWindsOfMurim.exe").write_bytes(b"MZ-shipping")
            return 1.25

        gh_calls: list[list[str]] = []

        def fake_publish(repository, tag_name, sha, title, notes, zpath, spath, draft, prerelease):
            gh_calls.append([repository, tag_name, sha, title, zpath.name, spath.name, str(draft), str(prerelease)])
            self.assertIn("SHA-256", notes)
            self.assertTrue(zpath.is_file())
            self.assertTrue(spath.is_file())
            return f"https://github.com/{repository}/releases/tag/{tag_name}"

        with mock.patch.dict("os.environ", {"UE_UAT": str(fake_uat)}):
            with mock.patch.object(mod, "run_ue_build_cook_run", side_effect=fake_build):
                with mock.patch.object(mod, "publish_github_release", side_effect=fake_publish):
                    res = run_cli(
                        [
                            "build-and-release",
                            "--config",
                            str(self.cfg_path),
                            "--repo",
                            str(self.repo),
                            "--base",
                            "main",
                            "--pr",
                            "58",
                            "--commit",
                            commit_sha,
                            "--version",
                            "0.2.17",
                            "--title",
                            "v0.2.17 - Repair Lantern Street galleries",
                            "--output-dir",
                            str(out_dir),
                        ]
                    )

        self.assertEqual(res["tagName"], "v0.2.17")
        self.assertEqual(res["mergeCommitSha"], commit_sha)
        self.assertTrue(res["noticeCheckPassed"])
        self.assertEqual(res["releaseUrl"], "https://github.com/zunsxl/the-winds-of-murim/releases/tag/v0.2.17")

        zip_path = Path(res["zipPath"])
        sha_path = Path(res["sha256Path"])
        expected_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
        self.assertEqual(res["sha256"], expected_sha)
        self.assertEqual(sha_path.read_text(encoding="utf-8"), f"{expected_sha}  TheWindsOfMurim-v0.2.17-win64.zip\n")
        self.assertEqual(gh_calls[0][3], "v0.2.17 - Repair Lantern Street galleries")

        with zipfile.ZipFile(zip_path, "r") as zf:
            self.assertIn("TheWindsOfMurim-v0.2.17-win64/TheWindsOfMurim.exe", zf.namelist())
            self.assertIn("TheWindsOfMurim-v0.2.17-win64/NOTICES.txt", zf.namelist())

    def test_release_title_sanitization_and_disabled_stage(self) -> None:
        leaked = "C:\\" + "Users\\alice\\secret"
        clean = mod.build_release_title("v0.2.17", f"v0.2.17 - Fix\n{leaked}", 58)
        self.assertNotIn("alice", clean)
        self.assertIn("<local-user-path>", clean)
        self.assertTrue(clean.startswith("v0.2.17 - Fix "))

        self._write_config(enabled=False)
        plan = self._run_plan()
        self.assertFalse(plan["shouldMerge"])
        self.assertFalse(plan["shouldBuildRelease"])
        self.assertEqual(plan["reason"], "release_stage_disabled")

    def test_load_machine_env_falls_back_to_main_worktree_and_refuses_existing_release(self) -> None:
        (self.repo / ".env.local").write_text('UE_ROOT="D:/FakeUE"\n# comment\nTWOM_UE_DDC_DIR="D:/FakeDDC"\n', encoding="utf-8")
        wt_path = self.root / "wt-audit"
        subprocess.run(
            ["git", "-C", str(self.repo), "worktree", "add", "-b", "audit/test", str(wt_path)],
            check=True,
            capture_output=True,
        )
        try:
            stripped_env = {k: v for k, v in mod.os.environ.items() if not k.startswith(("UE_", "TWOM_"))}
            with mock.patch.dict("os.environ", stripped_env, clear=True):
                env_map = mod.load_machine_env(wt_path)
            self.assertEqual(env_map.get("UE_ROOT"), "D:/FakeUE")
            self.assertEqual(env_map.get("TWOM_UE_DDC_DIR"), "D:/FakeDDC")
        finally:
            subprocess.run(["git", "-C", str(self.repo), "worktree", "remove", "--force", str(wt_path)], check=False)

        with mock.patch.object(
            subprocess,
            "run",
            return_value=subprocess.CompletedProcess(["gh"], 0, stdout="existing", stderr=""),
        ):
            with self.assertRaises(RuntimeError):
                mod.publish_github_release(
                    "zunsxl/the-winds-of-murim",
                    "v0.2.16",
                    "1" * 40,
                    "v0.2.16 - Existing",
                    "notes",
                    self.root / "a.zip",
                    self.root / "a.zip.sha256",
                    False,
                    False,
                )


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "state.json"
        cfg = Path(tmp.name) / "config.json"
        cfg.write_text(json.dumps({"project": {"repository": "org/game"},
                                   "audit": {"release": {"enabled": True}}}))
        self.head = "a" * 40
        self.merge = "b" * 40
        self.common = ["--config", str(cfg), "--state", str(self.path), "--pr", "60", "--lease-token", "lease"]
        mod.state_mod.save_state(self.path, {"prs": {"60": {"active_lease": {"token": "lease", "sha": self.head}}}})
        self.pr = {"merged": True, "base": {"ref": "main"}, "head": {"sha": self.head},
                   "merge_commit_sha": self.merge, "title": "city update"}
        self.diff = "Content/sign.uasset\0"
        self.asset = "TheWindsOfMurim-v0.2.19-win64.zip"
        self.assets = [{"name": self.asset + suffix, "state": "uploaded", "size": 100,
                        "digest": "sha256:" + "1" * 64, "id": 42} for suffix in ("", ".sha256")]
        self.published = False
        self.builds = []
        for name, func in [("run_cmd", self.command), ("cmd_build_and_release", self.build)]:
            patch = mock.patch.object(mod, name, side_effect=func)
            patch.start()
            self.addCleanup(patch.stop)

    def build(self, args):
        self.builds.append((args.commit, args.version, args.skip_release))
        self.published = True

    def command(self, cmd, **kwargs):
        if cmd[0] == "git":
            out = {"diff": self.diff, "show": "0.2.19", "fetch": "", "merge-base": ""}[cmd[3]]
        elif "/pulls/" in cmd[2]:
            out = json.dumps(self.pr)
        elif "/commits/" in cmd[2]:
            out = json.dumps({"sha": self.merge})
        elif "/assets/" in cmd[2]:
            out = "1" * 64 + "  " + self.asset
        elif "/releases/tags/" in cmd[2]:
            if not self.published:
                return subprocess.CompletedProcess(cmd, 1, "", "HTTP 404")
            out = json.dumps({"assets": self.assets, "draft": False, "prerelease": False,
                              "html_url": "https://example.org/release", "tag_name": "v0.2.19"})
        else:
            self.fail(cmd)
        return subprocess.CompletedProcess(cmd, 0, out, "")

    def finish(self, head=None):
        with contextlib.redirect_stdout(io.StringIO()):
            mod.main(["finish-delivery", *self.common, "--expected-head", head or self.head])

    def mark(self, status="completed", sha=None):
        with contextlib.redirect_stdout(io.StringIO()):
            mod.state_mod.main(["mark", *self.common, "--status", status, "--sha", sha or self.head])

    def test_conflict_commit_and_release_resume(self):
        fixed = "c" * 40
        self.mark("audit-commit", fixed)
        self.pr["head"]["sha"] = fixed
        with self.assertRaises(RuntimeError):
            self.finish()
        self.finish(fixed)
        self.finish(fixed)
        self.assertEqual(self.builds, [(self.merge, "0.2.19", False)])
        self.mark()
        record = mod.state_mod.load_state(self.path)["prs"]["60"]
        self.assertNotIn("active_lease", record)
        self.assertEqual(record["seen_shas"][self.head]["delivery"]["sha256"], "1" * 64)

    def test_cannot_complete_after_merge_alone(self):
        with self.assertRaisesRegex(RuntimeError, "finish-delivery"):
            self.mark()
        self.assertIn("active_lease", mod.state_mod.load_state(self.path)["prs"]["60"])

    def test_conflicting_or_changed_pr_never_builds(self):
        self.pr["merged"] = False
        with self.assertRaises(RuntimeError):
            self.finish()
        self.pr["merged"] = True
        self.pr["head"]["sha"] = "d" * 40
        with self.assertRaises(RuntimeError):
            self.finish()
        self.assertFalse(self.builds)

    def test_docs_only(self):
        self.diff = "docs/readme.md\0"
        self.finish()
        self.mark()
        self.assertFalse(self.builds)

    def test_incomplete_release_cannot_pass_or_be_overwritten(self):
        self.published = True
        self.assets.pop()
        with self.assertRaisesRegex(RuntimeError, "Missing"):
            self.finish()
        with self.assertRaises(RuntimeError):
            self.mark()
        self.assertFalse(self.builds)

    def test_checksum_mismatch(self):
        self.published = True
        self.assets[0]["digest"] = "sha256:" + "2" * 64
        with self.assertRaisesRegex(RuntimeError, "checksum"):
            self.finish()
        self.assertFalse(self.builds)


if __name__ == "__main__":
    unittest.main()
