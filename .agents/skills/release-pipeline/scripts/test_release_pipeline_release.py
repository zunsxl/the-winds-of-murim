"""Comprehensive regression tests for release_pipeline_release.py."""

from __future__ import annotations

import concurrent.futures
import contextlib
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parents[3]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(REPO_ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tests"))

import release_pipeline_release as mod
from pipeline_git_fixture import use_native_git_on_windows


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


def _configure_fast_git_repo(repo: Path) -> None:
    cfg_path = repo / ".git" / "config"
    existing = cfg_path.read_text(encoding="utf-8") if cfg_path.is_file() else ""
    cfg_path.write_text(
        existing
        + "\n[user]\n\tname = Tester\n\temail = test@example.com\n"
        + "[core]\n\tautocrlf = false\n"
        + "[gc]\n\tauto = 0\n"
        + "[commit]\n\tgpgsign = false\n",
        encoding="utf-8",
        newline="\n",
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

    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True, capture_output=True)
    _configure_fast_git_repo(repo)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True, capture_output=True)


class TestPrAuditRelease(unittest.TestCase):
    _tpl_tmp: tempfile.TemporaryDirectory[str]
    _tpl_repo: Path
    _tpl_bare: Path

    @classmethod
    def setUpClass(cls) -> None:
        use_native_git_on_windows(cls)
        cls._tpl_tmp = tempfile.TemporaryDirectory()
        tpl_root = Path(cls._tpl_tmp.name)
        cls._tpl_repo = tpl_root / "repo"
        _init_git_repo(cls._tpl_repo, "0.2.16")
        cls._tpl_bare = tpl_root / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(cls._tpl_bare)], check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tpl_tmp.cleanup()

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.repo = self.root / "repo"
        shutil.copytree(self._tpl_repo, self.repo)
        self.cfg_path = self.root / "orchestrator.json"
        self._write_config()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_config(self, **release_overrides: object) -> None:
        release_cfg = {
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
            "buildLockFile": str(self.root / "build.lock"),
        }
        release_cfg.update(release_overrides)
        self.cfg_path.write_text(
            json.dumps(
                {
                    "project": {"repository": "zunsxl/the-winds-of-murim", "defaultBase": "main"},
                    "releasePipeline": {"release": release_cfg},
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

    def _setup_origin_release_commit(self, bare_name: str, version: str = "0.2.17") -> str:
        bare = self.root / bare_name
        shutil.copytree(self._tpl_bare, bare)
        subprocess.run(["git", "-C", str(self.repo), "remote", "add", "origin", str(bare)], check=True)
        run_cli(["bump-version", "--repo", str(self.repo), "--version", version])
        subprocess.run(["git", "-C", str(self.repo), "add", "VERSION", "Config/DefaultGame.ini"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", f"v{version}"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "-u", "origin", "main"], check=True, capture_output=True)
        return subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()

    def _run_build_and_release_cli(
        self,
        commit_sha: str,
        pr: str,
        version: str,
        out_dir: Path,
        extra_args: list[str] | None = None,
    ) -> dict:
        argv = [
            "build-and-release",
            "--config",
            str(self.cfg_path),
            "--repo",
            str(self.repo),
            "--base",
            "main",
            "--pr",
            pr,
            "--commit",
            commit_sha,
            "--version",
            version,
            "--output-dir",
            str(out_dir),
        ]
        if extra_args:
            argv.extend(extra_args)
        return run_cli(argv)

    def _invoke_shipping_uat(self, fake_uat: Path, stage_dir: Path, retry_delay_sec: float = 1.0) -> float:
        project = self.repo / "TheWindsOfMurim.uproject"
        return mod.run_ue_build_cook_run(
            fake_uat,
            project,
            stage_dir,
            "Win64",
            "Shipping",
            None,
            max_retries=2,
            retry_delay_sec=retry_delay_sec,
        )

    def test_plan_skips_build_for_docs_only_pr_and_triggers_for_game_changes(self) -> None:
        subprocess.run(["git", "-C", str(self.repo), "tag", "v0.2.16"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "checkout", "-b", "feat/docs"], check=True, capture_output=True)
        (self.repo / "docs" / "notes.md").write_text("# Updated\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "docs/notes.md"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "docs"], check=True, capture_output=True)

        plan_docs = self._run_plan()
        self.assertFalse(plan_docs["shouldBuildRelease"])
        self.assertEqual(plan_docs["reason"], "no_game_or_build_files_changed")

        # Now change a Source/ file: should trigger Win64 build + auto-bump 0.2.16 -> 0.2.17
        (self.repo / "Source" / "Game.cpp").write_text("// changed\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "Source/Game.cpp"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "code"], check=True, capture_output=True)

        plan_code = self._run_plan()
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
        commit_sha = self._setup_origin_release_commit("origin.git", "0.2.17")

        fake_uat = self.root / "RunUAT.bat"
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        out_dir = self.root / "out"

        def fake_build(uat_path, project_file, stage_dir, platform, client_config, ddc_dir, **kwargs):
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
                    with mock.patch.object(mod, "compute_sha256", side_effect=AssertionError("unexpected disk re-read")):
                        res = self._run_build_and_release_cli(
                            commit_sha,
                            "58",
                            "0.2.17",
                            out_dir,
                            ["--title", "v0.2.17 - Repair Lantern Street galleries"],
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

    def test_collect_existing_versions_runs_in_parallel_and_merges_all_sources(self) -> None:
        barrier = threading.Barrier(3, timeout=5.0)

        def fake_run_cmd(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            barrier.wait()
            if "tag" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout="v0.2.16\nnot-semver\n", stderr="")
            if "ls-remote" in cmd:
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    stdout=(
                        "1111111111111111111111111111111111111111\trefs/tags/v0.2.17\n"
                        "2222222222222222222222222222222222222222\trefs/tags/v0.2.17^{}\n"
                    ),
                    stderr="",
                )
            if "release" in cmd:
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    stdout=json.dumps([{"tagName": "v0.2.18"}, {"tagName": "v0.2.16"}]),
                    stderr="",
                )
            raise AssertionError(f"Unexpected command: {cmd}")

        with mock.patch.object(mod, "run_cmd", side_effect=fake_run_cmd):
            versions = mod.collect_existing_versions(self.repo, "zunsxl/the-winds-of-murim", "v", include_remote=True)

        self.assertEqual(versions, {(0, 2, 16), (0, 2, 17), (0, 2, 18)})

        # Error from any concurrent source must propagate cleanly
        def failing_run_cmd(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            if "release" in cmd:
                raise RuntimeError("gh release list failed")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with mock.patch.object(mod, "run_cmd", side_effect=failing_run_cmd):
            with self.assertRaisesRegex(RuntimeError, "gh release list failed"):
                mod.collect_existing_versions(self.repo, "zunsxl/the-winds-of-murim", "v", include_remote=True)

    def test_smart_zip_packaging_stores_incompressible_and_deflates_compressible(self) -> None:
        stage_dir = self.root / "stage-smart-zip"
        win_dir = stage_dir / "Windows"
        paks_dir = win_dir / "TheWindsOfMurim" / "Content" / "Paks"
        paks_dir.mkdir(parents=True)
        (win_dir / "Engine").mkdir(parents=True)

        (win_dir / "TheWindsOfMurim.exe").write_bytes(b"MZ" + b"\x00" * 4096)
        (paks_dir / "pakchunk0-Windows.ucas").write_bytes(b"UCAS-DATA" * 256)
        (paks_dir / "pakchunk0-Windows.pak").write_bytes(b"PAK-DATA" * 256)
        (paks_dir / "pakchunk0-Windows.utoc").write_bytes(b"UTOC-DATA" * 64)
        (win_dir / "Engine" / "splash.PNG").write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 512)
        (win_dir / "Engine" / "manifest.json").write_text('{"ok": true}\n', encoding="utf-8", newline="\n")

        mod.stage_release_notices(self.repo, win_dir)
        folder_prefix = "TheWindsOfMurim-v0.2.17-win64"
        zip_path = self.root / f"{folder_prefix}.zip"
        mod.create_release_zip(win_dir, zip_path, folder_prefix)

        errors = mod.verify_packaged_zip(zip_path, folder_prefix, "TheWindsOfMurim", "Shipping")
        self.assertEqual(errors, [])

        with zipfile.ZipFile(zip_path, "r") as zf:
            infos = {info.filename: info.compress_type for info in zf.infolist()}

        self.assertEqual(infos[f"{folder_prefix}/TheWindsOfMurim/Content/Paks/pakchunk0-Windows.ucas"], zipfile.ZIP_STORED)
        self.assertEqual(infos[f"{folder_prefix}/TheWindsOfMurim/Content/Paks/pakchunk0-Windows.pak"], zipfile.ZIP_STORED)
        self.assertEqual(infos[f"{folder_prefix}/TheWindsOfMurim/Content/Paks/pakchunk0-Windows.utoc"], zipfile.ZIP_STORED)
        self.assertEqual(infos[f"{folder_prefix}/Engine/splash.PNG"], zipfile.ZIP_STORED)
        self.assertEqual(infos[f"{folder_prefix}/TheWindsOfMurim.exe"], zipfile.ZIP_DEFLATED)
        self.assertEqual(infos[f"{folder_prefix}/NOTICES.txt"], zipfile.ZIP_DEFLATED)
        self.assertEqual(infos[f"{folder_prefix}/Engine/manifest.json"], zipfile.ZIP_DEFLATED)

    def test_run_ue_build_cook_run_retries_transient_ubt_lock_and_fails_fast_on_real_error(self) -> None:
        fake_uat = self.root / "RunUAT.bat"
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        project = self.repo / "TheWindsOfMurim.uproject"
        stage_dir = self.root / "stage-retry"

        # 1. Transient UBT lock twice, then succeeds on 3rd attempt
        attempts = {"count": 0}
        sleeps: list[float] = []

        def flaky_ubt(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            attempts["count"] += 1
            if attempts["count"] == 1:
                raise RuntimeError("cmd.exe failed (6): A conflicting instance of UnrealBuildTool is already running.")
            if attempts["count"] == 2:
                raise RuntimeError("cmd.exe failed (6): UnrealBuildTool mutex file is being used by another process.")
            return subprocess.CompletedProcess(cmd, 0, stdout="BUILD SUCCESSFUL", stderr="")

        with mock.patch.object(mod, "run_cmd", side_effect=flaky_ubt):
            with mock.patch.object(mod.time, "sleep", side_effect=lambda sec: sleeps.append(sec)):
                duration = mod.run_ue_build_cook_run(
                    fake_uat,
                    project,
                    stage_dir,
                    "Win64",
                    "Shipping",
                    None,
                    max_retries=2,
                    retry_delay_sec=5.0,
                )

        self.assertGreaterEqual(duration, 0.0)
        self.assertEqual(attempts["count"], 3)
        self.assertEqual(sleeps, [5.0, 10.0])

        # 2. Real compile/cook error must fail immediately with 0 retries
        compile_attempts = {"count": 0}

        def compile_fail(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            compile_attempts["count"] += 1
            raise RuntimeError("cmd.exe failed (6): Source/Game.cpp(42): error C2065: 'Foo': undeclared identifier")

        with mock.patch.object(mod, "run_cmd", side_effect=compile_fail):
            with mock.patch.object(mod.time, "sleep") as sleep_mock:
                with self.assertRaisesRegex(RuntimeError, "error C2065"):
                    mod.run_ue_build_cook_run(
                        fake_uat,
                        project,
                        stage_dir,
                        "Win64",
                        "Shipping",
                        None,
                        max_retries=2,
                        retry_delay_sec=5.0,
                    )

        self.assertEqual(compile_attempts["count"], 1)
        sleep_mock.assert_not_called()

        # 3. Generic "being used by another process" without UBT/mutex context must NOT retry
        self.assertFalse(mod.is_transient_ubt_lock_error("Cook error: temp asset being used by another process"))
        self.assertTrue(mod.is_transient_ubt_lock_error("Unable to obtain lock for build"))

        # 4. Persistent UBT lock stops after max_retries and re-raises
        persist_attempts = {"count": 0}

        def always_locked(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            persist_attempts["count"] += 1
            raise RuntimeError("cmd.exe failed (6): Conflicting instance detected")

        with mock.patch.object(mod, "run_cmd", side_effect=always_locked):
            with mock.patch.object(mod.time, "sleep"):
                with self.assertRaisesRegex(RuntimeError, "Conflicting instance"):
                    self._invoke_shipping_uat(fake_uat, stage_dir, retry_delay_sec=1.0)
        self.assertEqual(persist_attempts["count"], 3)

    def test_build_and_release_omits_title_and_fetches_via_gh_pr_view(self) -> None:
        commit_sha = self._setup_origin_release_commit("origin_notitle.git", "0.2.17")

        fake_uat = self.root / "RunUAT.bat"
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        out_dir = self.root / "out_notitle"

        def fake_build(uat_path, project_file, stage_dir, platform, client_config, ddc_dir, **kwargs):
            win = stage_dir / "Windows"
            (win / "Engine").mkdir(parents=True)
            (win / "TheWindsOfMurim.exe").write_bytes(b"MZ-shipping")
            return 0.5

        published_titles: list[str] = []

        def fake_publish(repository, tag_name, sha, title, notes, zpath, spath, draft, prerelease):
            published_titles.append(title)
            return f"https://github.com/{repository}/releases/tag/{tag_name}"

        real_run_cmd = mod.run_cmd
        gh_view_cmds: list[list[str]] = []

        def spy_run_cmd(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            if cmd[:3] == ["gh", "pr", "view"]:
                gh_view_cmds.append(list(cmd))
                return subprocess.CompletedProcess(cmd, 0, stdout='v0.2.17 - Safe $(calc) "PR" title\n', stderr="")
            return real_run_cmd(cmd, **kwargs)

        with mock.patch.dict("os.environ", {"UE_UAT": str(fake_uat)}):
            with mock.patch.object(mod, "run_ue_build_cook_run", side_effect=fake_build):
                with mock.patch.object(mod, "publish_github_release", side_effect=fake_publish):
                    with mock.patch.object(mod, "run_cmd", side_effect=spy_run_cmd):
                        res = self._run_build_and_release_cli(commit_sha, "77", "0.2.17", out_dir)

        self.assertEqual(res["tagName"], "v0.2.17")
        self.assertEqual(len(gh_view_cmds), 1)
        self.assertEqual(
            gh_view_cmds[0],
            ["gh", "pr", "view", "77", "--repo", "zunsxl/the-winds-of-murim", "--json", "title", "--jq", ".title"],
        )
        self.assertEqual(published_titles, ['v0.2.17 - Safe $(calc) "PR" title'])

        # Fallback when gh pr view fails
        with mock.patch.object(mod, "run_cmd", side_effect=RuntimeError("gh failed")):
            raw = mod.resolve_pr_title("zunsxl/the-winds-of-murim", 77, "")
        self.assertEqual(raw, "")
        self.assertEqual(mod.build_release_title("v0.2.17", raw, 77), "v0.2.17 - PR #77")

    def test_ubt_lock_regex_word_boundaries_and_buried_error_in_long_output(self) -> None:
        # False-positive substrings must NOT trigger UBT lock retry
        self.assertFalse(mod.is_transient_ubt_lock_error("Cook error: clock file is being used by another process"))
        self.assertFalse(mod.is_transient_ubt_lock_error("Cook error: block mesh is being used by another process"))
        self.assertFalse(mod.is_transient_ubt_lock_error("Cook error: subtle bug, asset being used by another process"))

        # True word-boundary UBT/mutex/lock context matches
        self.assertTrue(mod.is_transient_ubt_lock_error("UBT file is being used by another process"))
        self.assertTrue(mod.is_transient_ubt_lock_error("Parallel Executor resource is being used by another process"))

        # UBT mutex error buried >2000 chars before the end of RunUAT output must still retry
        fake_uat = self.root / "RunUAT.bat"
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        project = self.repo / "TheWindsOfMurim.uproject"
        stage_dir = self.root / "stage-buried"

        long_footer = ("RunUAT diagnostic stack trace line 0123456789abcdef\n") * 80
        self.assertGreater(len(long_footer), 3000)
        buried_stdout = "UnrealBuildTool mutex file is being used by another process.\n" + long_footer

        calls = {"count": 0}

        def fake_subprocess_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            calls["count"] += 1
            if calls["count"] == 1:
                return subprocess.CompletedProcess(cmd, 6, stdout=buried_stdout, stderr="RunUAT exiting with ExitCode=6")
            return subprocess.CompletedProcess(cmd, 0, stdout="BUILD SUCCESSFUL", stderr="")

        with mock.patch.object(subprocess, "run", side_effect=fake_subprocess_run):
            with mock.patch.object(mod.time, "sleep"):
                self._invoke_shipping_uat(fake_uat, stage_dir, retry_delay_sec=1.0)

        self.assertEqual(calls["count"], 2)

    def test_create_release_zip_verifies_before_atomic_replace_and_cleans_tmp(self) -> None:
        stage_dir = self.root / "stage-preverify"
        win_dir = stage_dir / "Windows"
        (win_dir / "Engine").mkdir(parents=True)
        (win_dir / "TheWindsOfMurim.exe").write_bytes(b"MZ-test")
        (win_dir / "Engine" / "leak.pdb").write_bytes(b"PDB-SYMBOLS")
        mod.stage_release_notices(self.repo, win_dir)

        folder_prefix = "TheWindsOfMurim-v0.2.17-win64"
        out_dir = self.root / "preverify_out"
        zip_path = out_dir / f"{folder_prefix}.zip"

        # Case 1: Target zip does not exist; failed verification must not create it or leave temp files
        with self.assertRaisesRegex(RuntimeError, r"\.pdb"):
            mod.create_release_zip(
                win_dir,
                zip_path,
                folder_prefix,
                verify_fn=lambda cand: mod.verify_packaged_zip(cand, folder_prefix, "TheWindsOfMurim", "Shipping"),
            )
        self.assertFalse(zip_path.exists())
        self.assertEqual(list(out_dir.glob("*.tmp")), [])

        # Case 2: Target zip already exists; failed verification must not overwrite it
        zip_path.write_bytes(b"existing-good-zip")
        with self.assertRaisesRegex(RuntimeError, r"\.pdb"):
            mod.create_release_zip(
                win_dir,
                zip_path,
                folder_prefix,
                verify_fn=lambda cand: mod.verify_packaged_zip(cand, folder_prefix, "TheWindsOfMurim", "Shipping"),
            )
        self.assertEqual(zip_path.read_bytes(), b"existing-good-zip")
        self.assertEqual(list(out_dir.glob("*.tmp")), [])

    def test_prepare_merge_checkout_validates_sha_before_git_commands(self) -> None:
        with mock.patch.object(mod, "run_cmd") as mock_run:
            with self.assertRaisesRegex(ValueError, "Invalid commit SHA"):
                mod.prepare_merge_checkout(self.repo, "main", "--bad-sha", "0.2.16")
        mock_run.assert_not_called()

    def test_release_pipeline_release_sets_dont_write_bytecode_before_local_imports(self) -> None:
        iso_dir = self.root / "iso_scripts"
        iso_dir.mkdir(parents=True)
        for name in ("release_pipeline_release.py", "release_pipeline_state.py"):
            shutil.copy2(SCRIPTS_DIR / name, iso_dir / name)

        clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
        proc = subprocess.run(
            [sys.executable, str(iso_dir / "release_pipeline_release.py"), "--help"],
            env=clean_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)
        pyc_artifacts = [
            p
            for p in iso_dir.rglob("*")
            if p.name == "__pycache__" or p.suffix.lower() in (".pyc", ".pyo")
        ]
        self.assertEqual(pyc_artifacts, [], f"Unexpected bytecode artifacts: {pyc_artifacts}")

    def test_get_changed_files_preserves_old_path_on_rename_for_release_planning(self) -> None:
        (self.repo / "Source" / "MurimCore").mkdir(parents=True, exist_ok=True)
        (self.repo / "docs").mkdir(parents=True, exist_ok=True)
        (self.repo / "Source" / "MurimCore" / "MovedRule.cpp").write_text("int moved_rule() { return 1; }\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "Source/MurimCore/MovedRule.cpp"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "add cpp file"], check=True, capture_output=True)
        base_sha = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()

        subprocess.run(["git", "-C", str(self.repo), "checkout", "-b", "feat/rename-out-of-source"], check=True, capture_output=True)
        subprocess.run(
            ["git", "-C", str(self.repo), "mv", "Source/MurimCore/MovedRule.cpp", "docs/MovedRule.cpp"],
            check=True,
            capture_output=True,
        )
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "move cpp file out of Source"], check=True, capture_output=True)
        head_sha = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()

        changed = mod.get_changed_files(self.repo, base_sha, head_sha)
        self.assertIn("Source/MurimCore/MovedRule.cpp", changed)
        self.assertIn("docs/MovedRule.cpp", changed)

    def test_streaming_zip_sha256_matches_disk_and_stores_shader_caches(self) -> None:
        win_dir = self.root / "stage-streaming" / "Windows"
        paks_dir = win_dir / "TheWindsOfMurim" / "Content" / "Paks"
        paks_dir.mkdir(parents=True)
        (win_dir / "Engine").mkdir(parents=True)

        (win_dir / "TheWindsOfMurim.exe").write_bytes(b"MZ" + (b"ABCD1234" * 65536))
        (paks_dir / "pakchunk0-Windows.ucas").write_bytes(b"UCAS" * 65536)
        (paks_dir / "TheWindsOfMurim_PCD3D_SM6.upipelinecache").write_bytes(b"PSO-CACHE" * 2048)
        (paks_dir / "ShaderArchive-Global.ushaderbytecode").write_bytes(b"SHADER-BC" * 2048)
        (win_dir / "Engine" / "config.json").write_text('{"streaming": true}\n', encoding="utf-8", newline="\n")
        mod.stage_release_notices(self.repo, win_dir)

        prefix = "TheWindsOfMurim-v0.3.0-win64"
        zip_path = self.root / f"{prefix}.zip"
        streamed_sha = mod.create_release_zip(
            win_dir,
            zip_path,
            prefix,
            verify_fn=lambda cand: mod.verify_packaged_zip(cand, prefix, "TheWindsOfMurim", "Shipping"),
        )
        disk_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
        self.assertEqual(streamed_sha, disk_sha)
        self.assertEqual(streamed_sha, mod.compute_sha256(zip_path))

        with zipfile.ZipFile(zip_path, "r") as zf:
            self.assertIsNone(zf.testzip())
            types_by_name = {info.filename: info.compress_type for info in zf.infolist()}
        self.assertEqual(
            types_by_name[f"{prefix}/TheWindsOfMurim/Content/Paks/TheWindsOfMurim_PCD3D_SM6.upipelinecache"],
            zipfile.ZIP_STORED,
        )
        self.assertEqual(
            types_by_name[f"{prefix}/TheWindsOfMurim/Content/Paks/ShaderArchive-Global.ushaderbytecode"],
            zipfile.ZIP_STORED,
        )
        self.assertEqual(types_by_name[f"{prefix}/TheWindsOfMurim.exe"], zipfile.ZIP_DEFLATED)

    def test_sync_windows_mirror_exclusions_and_dynamic_external_actors(self) -> None:
        ini_path = self.repo / "Config" / "DefaultGame.ini"
        ini_path.write_text(
            ini_path.read_text(encoding="utf-8")
            + "\n[/Script/UnrealEd.ProjectPackagingSettings]\n"
            + "bCookAll=False\n"
            + '+MapsToCook=(FilePath="/Game/Maps/L_ShuangjinCrossings")\n'
            + '+MapsToCook=(FilePath="/Game/Maps/L_ShuangjinCrossings_Detail")\n',
            encoding="utf-8",
            newline="\n",
        )
        (self.repo / "Content" / "__ExternalActors__" / "Maps" / "L_HomeValley").mkdir(parents=True)
        (self.repo / "Content" / "__ExternalActors__" / "Maps" / "L_HomeValley" / "unused.uasset").write_bytes(b"u")
        mirror_dir = self.root / "mirror"
        captured_cmds: list[list[str]] = []

        def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            captured_cmds.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with mock.patch.object(shutil, "which", return_value="robocopy.exe"):
            with mock.patch.object(mod, "run_cmd", side_effect=fake_run):
                mod.sync_windows_mirror(self.repo, mirror_dir, None)

        cmd1 = captured_cmds[-1]
        self.assertIn("/XJ", cmd1)
        self.assertIn("/MT:32", cmd1)
        self.assertNotIn("/MT:16", cmd1)
        self.assertNotIn("/FFT", cmd1)
        xd1 = cmd1[cmd1.index("/XD") + 1 : cmd1.index("/XF")]
        for excluded in ("ArtSource", "Staging", "docs", "tests", "output", "tools", "quality-gates", ".agents", ".claude", ".github"):
            self.assertIn(str(self.repo / excluded), xd1)
        self.assertIn("__ExternalActors__", xd1)
        self.assertIn("__ExternalObjects__", xd1)

        # Adding an __ExternalActors__ folder for a cooked map must keep external actors/objects
        (self.repo / "Content" / "__ExternalActors__" / "Maps" / "L_ShuangjinCrossings").mkdir(parents=True)
        with mock.patch.object(shutil, "which", return_value="robocopy.exe"):
            with mock.patch.object(mod, "run_cmd", side_effect=fake_run):
                mod.sync_windows_mirror(self.repo, mirror_dir, None)
        cmd2 = captured_cmds[-1]
        xd2 = cmd2[cmd2.index("/XD") + 1 : cmd2.index("/XF")]
        self.assertNotIn("__ExternalActors__", xd2)
        self.assertNotIn("__ExternalObjects__", xd2)

        # On Windows with real robocopy, verify root tests/ is excluded while Source/*/Private/Tests is preserved
        if os.name == "nt" and (shutil.which("robocopy.exe") or shutil.which("robocopy")):
            shutil.rmtree(self.repo / "Content" / "__ExternalActors__" / "Maps" / "L_ShuangjinCrossings")
            (self.repo / "tests" / "playtest").mkdir(parents=True)
            (self.repo / "tests" / "playtest" / "skip.png").write_bytes(b"png")
            (self.repo / "Source" / "MurimCore" / "Private" / "Tests").mkdir(parents=True)
            (self.repo / "Source" / "MurimCore" / "Private" / "Tests" / "Keep.cpp").write_text("// keep\n", encoding="utf-8")
            real_mirror = self.root / "real_mirror"
            mod.sync_windows_mirror(self.repo, real_mirror, None)
            self.assertFalse((real_mirror / "tests").exists())
            self.assertFalse((real_mirror / "Content" / "__ExternalActors__").exists())
            self.assertTrue((real_mirror / "Source" / "MurimCore" / "Private" / "Tests" / "Keep.cpp").is_file())

    def test_prepare_merge_checkout_scoped_lfs_check_skips_or_pulls_build_paths(self) -> None:
        commit_sha = self._setup_origin_release_commit("origin_lfs.git", "0.2.17")
        real_run_cmd = mod.run_cmd
        real_sub_run = subprocess.run

        def fake_lfs_version(cmd: list[str], *args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
            if len(cmd) >= 4 and cmd[3] == "lfs" and cmd[4] == "version":
                return subprocess.CompletedProcess(cmd, 0, stdout="git-lfs/3.8.1\n", stderr="")
            return real_sub_run(cmd, *args, **kwargs)  # type: ignore[arg-type]

        for ls_output, expect_pull in (
            ("3c42036501 * Content/A.uasset\n1ec1890591 * Build/B.spc\n", False),
            ("3c42036501 * Content/A.uasset\n1ec1890591 - Content/Pointer.uasset\n", True),
        ):
            lfs_cmds: list[list[str]] = []

            def spy_run_cmd(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
                if "lfs" in cmd:
                    lfs_cmds.append(list(cmd))
                    if "ls-files" in cmd:
                        return subprocess.CompletedProcess(cmd, 0, stdout=ls_output, stderr="")
                    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
                return real_run_cmd(cmd, **kwargs)

            with mock.patch.object(subprocess, "run", side_effect=fake_lfs_version):
                with mock.patch.object(mod, "run_cmd", side_effect=spy_run_cmd):
                    mod.prepare_merge_checkout(self.repo, "main", commit_sha, "0.2.17")

            self.assertEqual(
                lfs_cmds[0],
                ["git", "-C", str(self.repo), "lfs", "ls-files", "-I", mod.LFS_BUILD_INCLUDE],
            )
            if expect_pull:
                self.assertEqual(
                    lfs_cmds[1],
                    ["git", "-C", str(self.repo), "lfs", "pull", "-I", mod.LFS_BUILD_INCLUDE],
                )
            else:
                self.assertEqual(len(lfs_cmds), 1)

    def test_run_ue_build_cook_run_fast_flags_iterate_mp_and_reference_container(self) -> None:
        fake_uat = self.root / "RunUAT.bat"
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        project = self.repo / "TheWindsOfMurim.uproject"
        stage_dir = self.root / "stage-flags"
        ref_pak = self.root / "global.utoc"
        ref_pak.write_bytes(b"utoc")
        captured: list[list[str]] = []

        def capture_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            captured.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, stdout="OK", stderr="")

        with mock.patch.object(mod, "run_cmd", side_effect=capture_run):
            # 1. Clean Shipping cook (no prior ue.projectstore): explicit MP cook + Shipping UBT + fast Cook/Pak flags
            mod.run_ue_build_cook_run(fake_uat, project, stage_dir, "Win64", "Shipping", None, cook_process_count=3)
            cmd_clean = captured[-1]
            for expected_flag in (
                "-nocompile",
                "-nocompileuat",
                "-ddc=InstalledZenOnly",
                "-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=0",
                "-ini:Engine:[DevOptions.Shaders]:PercentageUnusedShaderCompilingThreads=0",
                "-build",
                "-cook",
                "-nodebuginfo",
            ):
                self.assertIn(expected_flag, cmd_clean)
            ubt_opt_clean = next(a for a in cmd_clean if a.startswith("-ubtargs="))
            for tok in ("-AllCores", "-EnableUHTInputCache", "-NoDebugInfo", "-NoLinkerDebugInfo"):
                self.assertIn(tok, ubt_opt_clean)
            clean_cook_opt = next(a for a in cmd_clean if a.startswith("-AdditionalCookerOptions="))
            self.assertIn("-CookProcessCount=3", clean_cook_opt)
            for fast_flag in mod.COOK_FAST_FLAGS:
                self.assertIn(fast_flag, clean_cook_opt)
            self.assertNotIn("-iterate", cmd_clean)

            # 2. Development build omits Shipping debug-strip flags
            mod.run_ue_build_cook_run(fake_uat, project, stage_dir, "Win64", "Development", None, cook_process_count=1)
            cmd_dev = captured[-1]
            ubt_opt_dev = next(a for a in cmd_dev if a.startswith("-ubtargs="))
            self.assertIn("-AllCores", ubt_opt_dev)
            self.assertIn("-EnableUHTInputCache", ubt_opt_dev)
            self.assertNotIn("-NoDebugInfo", ubt_opt_dev)
            self.assertNotIn("-nodebuginfo", cmd_dev)
            dev_cook_opt = next(a for a in cmd_dev if a.startswith("-AdditionalCookerOptions="))
            self.assertNotIn("-CookProcessCount=", dev_cook_opt)

            # 3. Prior Zen oplog -> -iterate (no MP worker spawn) + reference container
            oplog = self.repo / mod.COOK_STORE_REL
            oplog.parent.mkdir(parents=True, exist_ok=True)
            oplog.write_text("{}\n", encoding="utf-8")
            mod.run_ue_build_cook_run(
                fake_uat,
                project,
                stage_dir,
                "Win64",
                "Shipping",
                None,
                no_compile_editor=True,
                reference_container=ref_pak,
            )
            cmd_iter = captured[-1]
            self.assertIn("-nocompileeditor", cmd_iter)
            self.assertIn("-iterate", cmd_iter)
            self.assertIn(f"-ReferenceContainerGlobalFileName={ref_pak}", cmd_iter)
            iter_cook_opt = next(a for a in cmd_iter if a.startswith("-AdditionalCookerOptions="))
            self.assertNotIn("-CookProcessCount=", iter_cook_opt)

            # 4. clean_cook overrides prior oplog and reference container
            mod.run_ue_build_cook_run(
                fake_uat,
                project,
                stage_dir,
                "Win64",
                "Shipping",
                None,
                clean_cook=True,
                cook_process_count=4,
                reference_container=ref_pak,
            )
            cmd_force_clean = captured[-1]
            self.assertNotIn("-iterate", cmd_force_clean)
            force_cook_opt = next(a for a in cmd_force_clean if a.startswith("-AdditionalCookerOptions="))
            self.assertIn("-CookProcessCount=4", force_cook_opt)
            self.assertNotIn(f"-ReferenceContainerGlobalFileName={ref_pak}", cmd_force_clean)

            # 5. skip_build + no_compile_editor + skip_cook
            mod.run_ue_build_cook_run(
                fake_uat,
                project,
                stage_dir,
                "Win64",
                "Shipping",
                None,
                skip_build=True,
                no_compile_editor=True,
                skip_cook=True,
            )
            cmd_skip = captured[-1]
            self.assertIn("-skipbuild", cmd_skip)
            self.assertIn("-nocompileeditor", cmd_skip)
            self.assertIn("-skipcook", cmd_skip)
            self.assertNotIn("-build", cmd_skip)
            self.assertNotIn("-cook", cmd_skip)

    def test_build_and_cook_receipt_skip_transitions_and_force_flags(self) -> None:
        (self.repo / ".gitignore").write_text("Binaries/\nSaved/\n", encoding="utf-8", newline="\n")
        (self.repo / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8", newline="\n")
        (self.repo / "Content" / "Maps").mkdir(parents=True)
        (self.repo / "Content" / "Maps" / "L_ShuangjinCrossings.umap").write_bytes(b"MAP-V1")
        (self.repo / "Content" / "Data").mkdir(parents=True)
        (self.repo / "Content" / "Data" / "items.json").write_text('{"v": 1}\n', encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "add project and content"], check=True, capture_output=True)
        commit1 = self._setup_origin_release_commit("origin_receipt.git", "0.2.17")

        ue_build_dir = self.root / "UE_5.8" / "Engine" / "Build"
        fake_uat = ue_build_dir / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True)
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        (ue_build_dir / "Build.version").write_text('{"MajorVersion": 5, "MinorVersion": 8}\n', encoding="utf-8")

        build_calls: list[dict[str, object]] = []

        def fake_build(uat_path, project_file, stage_dir, platform, client_config, ddc_dir, **kwargs):
            build_calls.append(dict(kwargs))
            root = project_file.parent
            bin_dir = root / "Binaries" / "Win64"
            bin_dir.mkdir(parents=True, exist_ok=True)
            (bin_dir / "UnrealEditor-MurimCore.dll").write_bytes(b"CORE-DLL")
            (bin_dir / "UnrealEditor-MurimGame.dll").write_bytes(b"GAME-DLL")
            (bin_dir / "UnrealEditor.modules").write_text(
                json.dumps(
                    {
                        "Modules": {
                            "MurimCore": "UnrealEditor-MurimCore.dll",
                            "MurimGame": "UnrealEditor-MurimGame.dll",
                        }
                    }
                ),
                encoding="utf-8",
            )
            (bin_dir / "TheWindsOfMurim-Win64-Shipping.exe").write_bytes(b"SHIP-EXE")
            oplog = root / mod.COOK_STORE_REL
            oplog.parent.mkdir(parents=True, exist_ok=True)
            oplog.write_text("{}\n", encoding="utf-8")
            win = stage_dir / "Windows"
            (win / "Engine").mkdir(parents=True)
            (win / "TheWindsOfMurim.exe").write_bytes(b"MZ-shipping")
            return 1.0

        def run_release(sha: str, out_name: str, extra: list[str] | None = None) -> None:
            args = ["--skip-release", *(extra or [])]
            with mock.patch.dict("os.environ", {"UE_UAT": str(fake_uat)}):
                with mock.patch.object(mod, "run_ue_build_cook_run", side_effect=fake_build):
                    self._run_build_and_release_cli(sha, "90", "0.2.17", self.root / out_name, args)

        # 1. Cold run: full build + cook, writes receipt
        run_release(commit1, "out1")
        self.assertEqual(build_calls[-1], {})
        self.assertTrue((self.repo / mod.RELEASE_RECEIPT_REL).is_file())

        # 2. NonUFS Content/Data/ change only: skips BOTH build and cook
        subprocess.run(["git", "-C", str(self.repo), "checkout", "main"], check=True, capture_output=True)
        (self.repo / "Content" / "Data" / "items.json").write_text('{"v": 2}\n', encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "Content/Data/items.json"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "nonufs data"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "origin", "main"], check=True, capture_output=True)
        commit2 = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()
        run_release(commit2, "out2")
        self.assertEqual(build_calls[-1], {"skip_build": True, "no_compile_editor": True, "skip_cook": True})

        # 3. Cooked map change (Source unchanged): skips build, re-cooks
        subprocess.run(["git", "-C", str(self.repo), "checkout", "main"], check=True, capture_output=True)
        (self.repo / "Content" / "Maps" / "L_ShuangjinCrossings.umap").write_bytes(b"MAP-V2")
        subprocess.run(["git", "-C", str(self.repo), "add", "Content/Maps/L_ShuangjinCrossings.umap"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "map edit"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "origin", "main"], check=True, capture_output=True)
        commit3 = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()
        run_release(commit3, "out3")
        self.assertEqual(build_calls[-1], {"skip_build": True, "no_compile_editor": True})

        # 4. Target binary missing while editor DLLs match: -nocompileeditor without -skipbuild
        (self.repo / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.exe").unlink()
        run_release(commit3, "out4")
        self.assertEqual(build_calls[-1], {"no_compile_editor": True, "skip_cook": True})

        # 5. --force-build --clean-cook bypasses all cached skips
        run_release(commit3, "out5", ["--force-build", "--clean-cook"])
        self.assertEqual(build_calls[-1], {"clean_cook": True})

        # 6. Dirty repo must yield empty cook digest, and incomplete UnrealEditor.modules yields empty digest
        (self.repo / "Source" / "Dirty.cpp").write_text("// dirty\n", encoding="utf-8")
        self.assertEqual(mod._compute_cook_inputs_digest(self.repo, commit3), "")
        (self.repo / "Binaries" / "Win64" / "UnrealEditor.modules").write_text(
            json.dumps({"Modules": {"MurimCore": "UnrealEditor-MurimCore.dll"}}), encoding="utf-8"
        )
        self.assertEqual(mod._compute_editor_modules_digest(self.repo), "")

    def _write_fake_built_binaries(self, root: Path) -> None:
        bin_dir = root / "Binaries" / "Win64"
        bin_dir.mkdir(parents=True, exist_ok=True)
        (bin_dir / "UnrealEditor-MurimCore.dll").write_bytes(b"CORE")
        (bin_dir / "UnrealEditor-MurimGame.dll").write_bytes(b"GAME")
        (bin_dir / "UnrealEditor.modules").write_text(
            json.dumps({"Modules": {"MurimCore": "UnrealEditor-MurimCore.dll", "MurimGame": "UnrealEditor-MurimGame.dll"}}),
            encoding="utf-8",
        )
        (bin_dir / "TheWindsOfMurim-Win64-Shipping.exe").write_bytes(b"SHIP-EXE")

    def test_fast_nonufs_stage_refresh_updates_data_manifest_and_invalidates_on_tamper(self) -> None:
        (self.repo / ".gitignore").write_text("Binaries/\nSaved/\n", encoding="utf-8", newline="\n")
        (self.repo / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8", newline="\n")
        (self.repo / "Content" / "Maps").mkdir(parents=True)
        (self.repo / "Content" / "Maps" / "L_ShuangjinCrossings.umap").write_bytes(b"MAP-V1")
        (self.repo / "Content" / "Data").mkdir(parents=True)
        (self.repo / "Content" / "Data" / "a.json").write_text('{"v": 1}\n', encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "stage cache base"], check=True, capture_output=True)
        commit1 = self._setup_origin_release_commit("origin_stage_cache.git", "0.2.17")

        ue_build_dir = self.root / "UE_5.8" / "Engine" / "Build"
        fake_uat = ue_build_dir / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True)
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        (ue_build_dir / "Build.version").write_text('{"MajorVersion": 5, "MinorVersion": 8}\n', encoding="utf-8")

        uat_invocations: list[dict[str, object]] = []

        def fake_build(uat_path, project_file, stage_dir, platform, client_config, ddc_dir, **kwargs):
            uat_invocations.append(dict(kwargs))
            root = project_file.parent
            self._write_fake_built_binaries(root)
            oplog = root / mod.COOK_STORE_REL
            oplog.parent.mkdir(parents=True, exist_ok=True)
            oplog.write_text("{}\n", encoding="utf-8")
            win = stage_dir / "Windows"
            (win / "Engine").mkdir(parents=True)
            (win / "TheWindsOfMurim.exe").write_bytes(b"MZ-boot")
            win_bin = win / "TheWindsOfMurim" / "Binaries" / "Win64"
            win_bin.mkdir(parents=True)
            (win_bin / "TheWindsOfMurim-Win64-Shipping.exe").write_bytes(b"MZ-SHIP-BIN")
            paks = win / "TheWindsOfMurim" / "Content" / "Paks"
            paks.mkdir(parents=True)
            (paks / "global.utoc").write_bytes(b"UTOC")
            (paks / "TheWindsOfMurim-Windows.ucas").write_bytes(b"UCAS" * 16)
            (paks / "TheWindsOfMurim-Windows.pak").write_bytes(b"PAK")
            data_dst = win / "TheWindsOfMurim" / "Content" / "Data"
            shutil.copytree(root / "Content" / "Data", data_dst)
            notices_dst = win / "TheWindsOfMurim" / "Build" / "Notices"
            shutil.copytree(root / "Build" / "Notices", notices_dst)
            (win / "Manifest_NonUFSFiles_Win64.txt").write_text(
                "TheWindsOfMurim/Binaries/Win64/TheWindsOfMurim-Win64-Shipping.exe\t2026-01-01T00:00:00.000Z\n"
                "TheWindsOfMurim/Build/Notices/NOTICES.txt\t2026-01-01T00:00:00.000Z\n"
                "TheWindsOfMurim/Content/Data/a.json\t2026-01-01T00:00:00.000Z\n",
                encoding="utf-8",
                newline="\n",
            )
            return 1.0

        def run_release(sha: str, out_name: str, extra: list[str] | None = None) -> Path:
            out_dir = self.root / out_name
            args = ["--skip-release", *(extra or [])]
            with mock.patch.dict("os.environ", {"UE_UAT": str(fake_uat)}):
                with mock.patch.object(mod, "run_ue_build_cook_run", side_effect=fake_build):
                    self._run_build_and_release_cli(sha, "91", "0.2.17", out_dir, args)
            return out_dir

        # 1. Cold build populates stage cache
        run_release(commit1, "sc_out1")
        self.assertEqual(len(uat_invocations), 1)
        self.assertTrue((self.repo / mod.STAGE_CACHE_REL / "TheWindsOfMurim" / "Content" / "Paks" / "global.utoc").is_file())

        # 2. NonUFS Content/Data/ change (edit + add + delete) bypasses UAT via fast stage refresh and updates manifest
        subprocess.run(["git", "-C", str(self.repo), "checkout", "main"], check=True, capture_output=True)
        (self.repo / "Content" / "Data" / "a.json").unlink()
        (self.repo / "Content" / "Data" / "b.json").write_text('{"v": 2}\n', encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "-A", "Content/Data"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "swap data json"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "origin", "main"], check=True, capture_output=True)
        commit2 = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()
        out2 = run_release(commit2, "sc_out2")
        self.assertEqual(len(uat_invocations), 1)  # UAT skipped completely
        zip2 = out2 / "TheWindsOfMurim-v0.2.17-win64.zip"
        with zipfile.ZipFile(zip2, "r") as zf:
            self.assertIsNone(zf.testzip())
            names = set(zf.namelist())
            self.assertIn("TheWindsOfMurim-v0.2.17-win64/TheWindsOfMurim/Content/Data/b.json", names)
            self.assertNotIn("TheWindsOfMurim-v0.2.17-win64/TheWindsOfMurim/Content/Data/a.json", names)
            manifest_txt = zf.read("TheWindsOfMurim-v0.2.17-win64/Manifest_NonUFSFiles_Win64.txt").decode("utf-8")
            self.assertIn("TheWindsOfMurim/Content/Data/b.json\t", manifest_txt)
            self.assertNotIn("TheWindsOfMurim/Content/Data/a.json", manifest_txt)

        # 3. Tampering with cached .ucas (same size + preserved mtime_ns) invalidates stage cache AND suppresses reference_container
        cached_ucas = self.repo / mod.STAGE_CACHE_REL / "TheWindsOfMurim" / "Content" / "Paks" / "TheWindsOfMurim-Windows.ucas"
        orig_st = cached_ucas.stat()
        orig_bytes = cached_ucas.read_bytes()
        tampered = bytearray(orig_bytes)
        tampered[10] ^= 0xFF
        cached_ucas.write_bytes(bytes(tampered))
        os.utime(cached_ucas, ns=(orig_st.st_atime_ns, orig_st.st_mtime_ns))
        run_release(commit2, "sc_out3")
        self.assertEqual(len(uat_invocations), 2)
        self.assertNotIn("reference_container", uat_invocations[-1])

        # 4. Tampering with nested Shipping .exe (same size + preserved mtime_ns) also invalidates cache & suppresses reference_container
        cached_exe = self.repo / mod.STAGE_CACHE_REL / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.exe"
        exe_st = cached_exe.stat()
        exe_bytes = bytearray(cached_exe.read_bytes())
        exe_bytes[0] ^= 0xFF
        cached_exe.write_bytes(bytes(exe_bytes))
        os.utime(cached_exe, ns=(exe_st.st_atime_ns, exe_st.st_mtime_ns))
        run_release(commit2, "sc_out4")
        self.assertEqual(len(uat_invocations), 3)
        self.assertNotIn("reference_container", uat_invocations[-1])

    def test_game_open_order_invalidates_stage_and_notices_refresh_both_locations(self) -> None:
        (self.repo / ".gitignore").write_text("Binaries/\nSaved/\n", encoding="utf-8", newline="\n")
        (self.repo / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8", newline="\n")
        (self.repo / "Content" / "Maps").mkdir(parents=True)
        (self.repo / "Content" / "Maps" / "L_ShuangjinCrossings.umap").write_bytes(b"MAP-V1")
        order_file = self.repo / "Build" / "Windows" / "FileOpenOrder" / "GameOpenOrder.log"
        order_file.parent.mkdir(parents=True)
        order_file.write_text('"../../../TheWindsOfMurim/Content/A.uasset" 1\n', encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "order and notices base"], check=True, capture_output=True)
        commit1 = self._setup_origin_release_commit("origin_order.git", "0.2.17")

        ue_build_dir = self.root / "UE_5.8" / "Engine" / "Build"
        fake_uat = ue_build_dir / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True)
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        (ue_build_dir / "Build.version").write_text('{"MajorVersion": 5, "MinorVersion": 8}\n', encoding="utf-8")

        uat_calls: list[dict[str, object]] = []

        def fake_build(uat_path, project_file, stage_dir, platform, client_config, ddc_dir, **kwargs):
            uat_calls.append(dict(kwargs))
            root = project_file.parent
            self._write_fake_built_binaries(root)
            oplog = root / mod.COOK_STORE_REL
            oplog.parent.mkdir(parents=True, exist_ok=True)
            if not kwargs.get("skip_cook"):
                oplog.write_text("{}\n", encoding="utf-8")
            win = stage_dir / "Windows"
            (win / "Engine").mkdir(parents=True)
            (win / "TheWindsOfMurim.exe").write_bytes(b"MZ-boot")
            paks = win / "TheWindsOfMurim" / "Content" / "Paks"
            paks.mkdir(parents=True)
            (paks / "global.utoc").write_bytes(b"UTOC")
            (paks / "TheWindsOfMurim-Windows.ucas").write_bytes((root / "Build/Windows/FileOpenOrder/GameOpenOrder.log").read_bytes())
            shutil.copytree(root / "Build" / "Notices", win / "TheWindsOfMurim" / "Build" / "Notices")
            (win / "Manifest_NonUFSFiles_Win64.txt").write_text(
                "TheWindsOfMurim/Build/Notices/NOTICES.txt\t2026-01-01T00:00:00.000Z\n",
                encoding="utf-8",
                newline="\n",
            )
            return 0.5

        def run_release(sha: str, out_name: str) -> Path:
            out_dir = self.root / out_name
            with mock.patch.dict("os.environ", {"UE_UAT": str(fake_uat)}):
                with mock.patch.object(mod, "run_ue_build_cook_run", side_effect=fake_build):
                    self._run_build_and_release_cli(sha, "92", "0.2.17", out_dir, ["--skip-release"])
            return out_dir

        run_release(commit1, "ord_out1")
        self.assertEqual(len(uat_calls), 1)

        # 1. Notice-only edit refreshes BOTH root NOTICES.txt and TheWindsOfMurim/Build/Notices/* without invoking UAT
        subprocess.run(["git", "-C", str(self.repo), "checkout", "main"], check=True, capture_output=True)
        notices_path = self.repo / "Build" / "Notices" / "NOTICES.txt"
        notices_path.write_text(
            notices_path.read_text(encoding="utf-8") + "\nUpdated Third-Party Notices v2\n",
            encoding="utf-8",
            newline="\n",
        )
        (self.repo / "Build" / "Notices" / "ThirdPartyNotices" / "NewFont-OFL.txt").write_text(
            "SIL Open Font License 1.1\n", encoding="utf-8", newline="\n"
        )
        subprocess.run(["git", "-C", str(self.repo), "add", "Build/Notices"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "update notices"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "origin", "main"], check=True, capture_output=True)
        commit2 = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()
        out2 = run_release(commit2, "ord_out2")
        self.assertEqual(len(uat_calls), 1)
        with zipfile.ZipFile(out2 / "TheWindsOfMurim-v0.2.17-win64.zip", "r") as zf:
            self.assertIn("Updated Third-Party Notices v2", zf.read("TheWindsOfMurim-v0.2.17-win64/NOTICES.txt").decode("utf-8"))
            self.assertIn(
                "Updated Third-Party Notices v2",
                zf.read("TheWindsOfMurim-v0.2.17-win64/TheWindsOfMurim/Build/Notices/NOTICES.txt").decode("utf-8"),
            )
            self.assertIn(
                "TheWindsOfMurim-v0.2.17-win64/TheWindsOfMurim/Build/Notices/ThirdPartyNotices/NewFont-OFL.txt",
                set(zf.namelist()),
            )
            manifest_txt = zf.read("TheWindsOfMurim-v0.2.17-win64/Manifest_NonUFSFiles_Win64.txt").decode("utf-8")
            self.assertIn("TheWindsOfMurim/Build/Notices/ThirdPartyNotices/NewFont-OFL.txt\t", manifest_txt)

        # 2. GameOpenOrder.log-only edit invalidates stage cache and re-stages via UAT (-skipbuild -skipcook)
        subprocess.run(["git", "-C", str(self.repo), "checkout", "main"], check=True, capture_output=True)
        order_file.write_text('"../../../TheWindsOfMurim/Content/B.uasset" 1\n', encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "Build/Windows/FileOpenOrder/GameOpenOrder.log"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "update open order"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "origin", "main"], check=True, capture_output=True)
        commit3 = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()
        out3 = run_release(commit3, "ord_out3")
        self.assertEqual(len(uat_calls), 2)
        self.assertTrue(uat_calls[-1].get("skip_build"))
        self.assertTrue(uat_calls[-1].get("skip_cook"))
        self.assertIn("reference_container", uat_calls[-1])
        with zipfile.ZipFile(out3 / "TheWindsOfMurim-v0.2.17-win64.zip", "r") as zf:
            ucas_bytes = zf.read("TheWindsOfMurim-v0.2.17-win64/TheWindsOfMurim/Content/Paks/TheWindsOfMurim-Windows.ucas")
            self.assertIn(b"B.uasset", ucas_bytes)

    def test_failed_cook_and_mismatched_editor_invalidate_skip_cook_and_ref_config_guard(self) -> None:
        (self.repo / ".gitignore").write_text("Binaries/\nSaved/\n", encoding="utf-8", newline="\n")
        (self.repo / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8", newline="\n")
        (self.repo / "Content" / "Maps").mkdir(parents=True)
        (self.repo / "Content" / "Maps" / "L_ShuangjinCrossings.umap").write_bytes(b"MAP-B")
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "commit B"], check=True, capture_output=True)
        commit_b = self._setup_origin_release_commit("origin_fail.git", "0.2.17")

        subprocess.run(["git", "-C", str(self.repo), "checkout", "main"], check=True, capture_output=True)
        (self.repo / "Content" / "Maps" / "L_ShuangjinCrossings.umap").write_bytes(b"MAP-C")
        subprocess.run(["git", "-C", str(self.repo), "add", "Content/Maps/L_ShuangjinCrossings.umap"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "commit C"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "origin", "main"], check=True, capture_output=True)
        commit_c = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()

        ue_build_dir = self.root / "UE_5.8" / "Engine" / "Build"
        fake_uat = ue_build_dir / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True)
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        (ue_build_dir / "Build.version").write_text('{"MajorVersion": 5, "MinorVersion": 8}\n', encoding="utf-8")

        calls: list[dict[str, object]] = []
        fail_next = {"flag": False}

        def fake_build(uat_path, project_file, stage_dir, platform, client_config, ddc_dir, **kwargs):
            calls.append(dict(kwargs))
            root = project_file.parent
            oplog = root / mod.COOK_STORE_REL
            oplog.parent.mkdir(parents=True, exist_ok=True)
            oplog.write_text(f'{{"cook": {len(calls)}}}\n', encoding="utf-8")
            if fail_next["flag"]:
                fail_next["flag"] = False
                raise RuntimeError("Simulated staging failure after mutating Saved/Cooked")
            self._write_fake_built_binaries(root)
            win = stage_dir / "Windows"
            (win / "Engine").mkdir(parents=True)
            (win / "TheWindsOfMurim.exe").write_bytes(b"MZ-boot")
            paks = win / "TheWindsOfMurim" / "Content" / "Paks"
            paks.mkdir(parents=True)
            (paks / "global.utoc").write_bytes(b"UTOC")
            (paks / "TheWindsOfMurim-Windows.ucas").write_bytes(b"UCAS")
            return 0.5

        def run_release(sha: str, out_name: str) -> None:
            with mock.patch.dict("os.environ", {"UE_UAT": str(fake_uat)}):
                with mock.patch.object(mod, "run_ue_build_cook_run", side_effect=fake_build):
                    self._run_build_and_release_cli(sha, "93", "0.2.17", self.root / out_name, ["--skip-release"])

        # 1. Build B succeeds
        run_release(commit_b, "fail_b1")
        self.assertTrue((self.repo / mod.RELEASE_RECEIPT_REL).is_file())
        self.assertTrue((self.repo / mod.COOK_STAMP_REL).is_file())

        # 2. Build C cooks into Saved/Cooked and fails -> receipt & cook stamp MUST be cleared
        fail_next["flag"] = True
        with self.assertRaisesRegex(RuntimeError, "Simulated staging failure"):
            run_release(commit_c, "fail_c")
        self.assertFalse((self.repo / mod.RELEASE_RECEIPT_REL).exists())
        self.assertFalse((self.repo / mod.COOK_STAMP_REL).exists())

        # 3. Rebuilding B MUST NOT skip cook (no stale receipt, no stale cook stamp)
        run_release(commit_b, "fail_b2")
        self.assertFalse(calls[-1].get("skip_cook", False))

        # 4. Out-of-band editor DLL change disables both noCompileEditor AND skipCook
        (self.repo / "Binaries" / "Win64" / "UnrealEditor-MurimGame.dll").write_bytes(b"OUT-OF-BAND-DLL")
        plan = mod._plan_incremental_build(
            self.repo, self.repo, fake_uat, commit_b, "TheWindsOfMurim", "Win64", "Shipping",
            force_build=False, clean_cook=False,
        )
        self.assertFalse(plan["noCompileEditor"])
        self.assertFalse(plan["skipBuild"])
        self.assertFalse(plan["skipCook"])

        # 5. Reference container is rejected if clientConfig in receipt does not match (e.g. Development -> Shipping)
        receipt = mod._load_build_receipt(self.repo)
        receipt["clientConfig"] = "Development"
        self.assertIsNone(
            mod._verified_stage_cache_for_reuse(
                self.repo,
                receipt,
                {"platform": "Win64", "clientConfig": "Shipping", "artifactPrefix": "TheWindsOfMurim"},
                plan,
            )
        )

    def test_streaming_zip_write_failure_cancels_reader_without_deadlock(self) -> None:
        win_dir = self.root / "stage-enospc" / "Windows"
        paks = win_dir / "TheWindsOfMurim" / "Content" / "Paks"
        paks.mkdir(parents=True)
        (win_dir / "Engine").mkdir(parents=True)
        (win_dir / "TheWindsOfMurim.exe").write_bytes(b"MZ-boot")
        (paks / "big.ucas").write_bytes(b"Z" * (64 * 1024))
        mod.stage_release_notices(self.repo, win_dir)

        writes = {"count": 0}
        real_write_chunk = mod._StreamingSha256Writer.write_chunk_parallel

        def failing_write_chunk(self_w, chunk, prev_crc, pool):
            writes["count"] += 1
            if writes["count"] >= 2:
                raise OSError(28, "No space left on device")
            return real_write_chunk(self_w, chunk, prev_crc, pool)

        zip_path = self.root / "enospc_out" / "TheWindsOfMurim-v0.3.0-win64.zip"
        t0 = time.monotonic()
        with mock.patch.object(mod, "ZIP_COPY_CHUNK_SIZE", 4096):
            with mock.patch.object(mod._StreamingSha256Writer, "write_chunk_parallel", failing_write_chunk):
                with self.assertRaisesRegex(OSError, "No space left on device"):
                    mod.create_release_zip(win_dir, zip_path, "TheWindsOfMurim-v0.3.0-win64")
        self.assertLess(time.monotonic() - t0, 3.0)
        self.assertFalse(zip_path.exists())
        self.assertEqual(list(zip_path.parent.glob("*.tmp")), [])

    def test_streaming_zip64_stored_entry_local_header_descriptor_and_eocd(self) -> None:
        win_dir = self.root / "stage-z64" / "Windows"
        paks = win_dir / "TheWindsOfMurim" / "Content" / "Paks"
        paks.mkdir(parents=True)
        (win_dir / "Engine").mkdir(parents=True)
        ucas_payload = b"ABCD1234" * 32  # 256 bytes > patched ZIP64_LIMIT=64
        txt_payload = b"hello world " * 20
        (paks / "pakchunk0-Windows.ucas").write_bytes(ucas_payload)
        (win_dir / "Engine" / "notes.txt").write_bytes(txt_payload)
        zip_path = self.root / "z64.zip"

        with mock.patch.object(mod, "ZIP64_LIMIT", 64):
            streamed_sha = mod.create_release_zip(win_dir, zip_path, "Pkg")

        raw = zip_path.read_bytes()
        self.assertEqual(streamed_sha, hashlib.sha256(raw).hexdigest())

        # Verify local file header of the first (stored .ucas) entry conforms to PKWARE APPNOTE §4.3.9.2 & §4.5.3
        sig, ver, flag, method, _dt, _dd, crc, comp_sz, uncomp_sz, name_len, extra_len = struct.unpack_from(
            "<4sHHHHHIIIHH", raw, 0
        )
        self.assertEqual(sig, b"PK\x03\x04")
        self.assertEqual(ver, 45)
        self.assertTrue(flag & 0x0008)
        self.assertEqual(method, zipfile.ZIP_STORED)
        self.assertEqual(crc, 0)
        self.assertEqual(comp_sz, 0xFFFFFFFF)
        self.assertEqual(uncomp_sz, 0xFFFFFFFF)
        self.assertEqual(extra_len, 20)
        extra_off = 30 + name_len
        self.assertEqual(raw[extra_off : extra_off + 20], struct.pack("<HHQQ", 1, 16, 0, 0))
        desc_off = extra_off + 20 + len(ucas_payload)
        dd_sig, dd_crc, dd_comp, dd_uncomp = struct.unpack_from("<4sIQQ", raw, desc_off)
        self.assertEqual(dd_sig, b"PK\x07\x08")
        self.assertEqual(dd_crc, zlib.crc32(ucas_payload) & 0xFFFFFFFF)
        self.assertEqual(dd_comp, len(ucas_payload))
        self.assertEqual(dd_uncomp, len(ucas_payload))
        self.assertIn(b"PK\x06\x06", raw)
        self.assertIn(b"PK\x06\x07", raw)

        # Verify Python stdlib zipfile reads and validates the ZIP64 archive cleanly
        with zipfile.ZipFile(zip_path, "r") as zf:
            self.assertIsNone(zf.testzip())
            self.assertEqual(zf.read("Pkg/TheWindsOfMurim/Content/Paks/pakchunk0-Windows.ucas"), ucas_payload)
            self.assertEqual(zf.read("Pkg/Engine/notes.txt"), txt_payload)

    def test_shipping_debug_info_env_override_honored_and_invalidates_source_digest(self) -> None:
        (self.repo / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8", newline="\n")
        fake_uat = self.root / "RunUAT.bat"
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        with mock.patch.dict(os.environ, {"TWOM_SHIPPING_DEBUG_INFO": "", "TWOM_EDITOR_DEBUG_INFO": ""}):
            d_default = mod._compute_source_build_digest(self.repo, fake_uat)
            args_default = mod._build_uat_args(
                self.repo / "TheWindsOfMurim.uproject", self.root / "st", "Win64", "Shipping",
                skip_build=False, no_compile_editor=False, skip_cook=False, iterate_cook=False,
                clean_cook=True, cook_process_count=1, reference_container=None,
            )
        with mock.patch.dict(os.environ, {"TWOM_SHIPPING_DEBUG_INFO": "1", "TWOM_EDITOR_DEBUG_INFO": ""}):
            d_ship_dbg = mod._compute_source_build_digest(self.repo, fake_uat)
            args_ship_dbg = mod._build_uat_args(
                self.repo / "TheWindsOfMurim.uproject", self.root / "st", "Win64", "Shipping",
                skip_build=False, no_compile_editor=False, skip_cook=False, iterate_cook=False,
                clean_cook=True, cook_process_count=1, reference_container=None,
            )
        with mock.patch.dict(os.environ, {"TWOM_SHIPPING_DEBUG_INFO": "", "TWOM_EDITOR_DEBUG_INFO": "1"}):
            d_ed_dbg = mod._compute_source_build_digest(self.repo, fake_uat)
        self.assertNotEqual(d_default, d_ship_dbg)
        self.assertNotEqual(d_default, d_ed_dbg)
        # UAT -nodebuginfo is a staging filter and must ALWAYS remain active on Shipping so local PDBs never enter the ZIP.
        self.assertIn("-nodebuginfo", args_default)
        self.assertIn("-nodebuginfo", args_ship_dbg)
        ubt_default = next(a for a in args_default if a.startswith("-ubtargs="))
        ubt_ship_dbg = next(a for a in args_ship_dbg if a.startswith("-ubtargs="))
        self.assertIn("-NoDebugInfo", ubt_default)
        self.assertNotIn("-NoDebugInfo", ubt_ship_dbg)
        self.assertNotIn("-NoLinkerDebugInfo", ubt_ship_dbg)

        # Version bumps in DefaultGame.ini must not invalidate compressionConfigDigest (reference container reuse).
        ini_path = self.repo / "Config" / "DefaultGame.ini"
        orig_ini = ini_path.read_text(encoding="utf-8")
        c_v1 = mod._compute_compression_config_digest(self.repo)
        ini_path.write_text(orig_ini.replace("ProjectVersion=0.2.17", "ProjectVersion=0.2.18"), encoding="utf-8", newline="\n")
        c_v2 = mod._compute_compression_config_digest(self.repo)
        self.assertEqual(c_v1, c_v2)

    def test_chunked_sha256_accumulator_matches_parallel_file_digest_across_boundaries(self) -> None:
        with mock.patch.object(mod, "CHUNK_DIGEST_SIZE", 64):
            for size in (0, 17, 64, 65, 128, 200):
                p = self.root / f"blob_{size}.bin"
                data = bytes((i * 31) % 256 for i in range(size))
                p.write_bytes(data)
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                    parallel_digest = mod._compute_parallel_file_digest(p, pool)
                acc = mod._ChunkedSha256Accumulator(chunk_size=64)
                for off in range(0, size, 13):
                    acc.update(data[off : off + 13])
                self.assertEqual(acc.hexdigest(), parallel_digest, msg=f"size={size}")

    def test_uba_cache_and_warm_zen_ddc_uat_args(self) -> None:
        fake_uat = self.root / "UE" / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True)
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        ddc_dir = self.root / "ddc_warm"
        (ddc_dir / "Zen" / "cache" / "ns_ue.ddc" / "texture").mkdir(parents=True)
        project = self.repo / "TheWindsOfMurim.uproject"
        captured: list[list[str]] = []

        def capture_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            captured.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, stdout="OK", stderr="")

        with mock.patch.object(mod, "ensure_uba_cache_service", return_value="127.0.0.1:1347"):
            with mock.patch.object(mod, "run_cmd", side_effect=capture_run):
                mod.run_ue_build_cook_run(fake_uat, project, self.root / "st_uba", "Win64", "Shipping", ddc_dir)
        cmd = captured[-1]
        self.assertIn("-ini:Engine:[Uba.CacheProvider]:Url=127.0.0.1:1347", cmd)
        self.assertIn("-ini:Engine:[Uba.CacheProvider]:Write=True", cmd)
        ubt_opt_uba = next(a for a in cmd if a.startswith("-ubtargs="))
        for tok in (
            "-AllCores",
            "-EnableUHTInputCache",
            "-NoDebugInfo",
            "-NoLinkerDebugInfo",
            "-UBACache=127.0.0.1:1347",
            "-UBAWriteCache",
        ):
            self.assertIn(tok, ubt_opt_uba)
        # Warm Zen DDC skips -CookProcessCount while supplying -AssetRegistryCacheRootFolder
        opts = next(a for a in cmd if a.startswith("-AdditionalCookerOptions="))
        self.assertIn("-AssetRegistryCacheRootFolder=", opts)
        self.assertNotIn("-CookProcessCount=", opts)

    @unittest.skipUnless(os.name == "nt", "Windows .bat quoting regression check runs on Windows")
    def test_run_ue_build_cook_run_windows_bat_with_spaces_in_path_and_args(self) -> None:
        # Regression test: cmd.exe /c strips outer quotes when both the .bat path and an argument
        # contain spaces (e.g., "Epic Games/UE_5.8/.../RunUAT.bat" + "-ubtargs=-AllCores ...").
        fake_uat = self.root / "Epic Games" / "UE_5.8" / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True)
        out_args = self.root / "uat args captured.txt"
        out_ddc = self.root / "uat ddc captured.txt"
        fake_uat.write_text(
            "@echo off\r\n"
            'echo %*>"%TWOM_TEST_ARGS_OUT%"\r\n'
            'echo %UE-LocalDataCachePath%>"%TWOM_TEST_DDC_OUT%"\r\n'
            "exit /b 0\r\n",
            encoding="utf-8",
        )
        project = self.repo / "TheWindsOfMurim.uproject"
        project.write_text('{"FileVersion": 3}\n', encoding="utf-8", newline="\n")
        stage_dir = self.root / "stage with spaces"
        ddc_dir = self.root / "ddc with spaces"

        env_patch = {
            "TWOM_TEST_ARGS_OUT": str(out_args),
            "TWOM_TEST_DDC_OUT": str(out_ddc),
            "ue-localdatacachepath": str(self.root / "stale-ddc"),
        }
        with mock.patch.dict(os.environ, env_patch, clear=False):
            with mock.patch.object(mod, "ensure_uba_cache_service", return_value=""):
                duration = mod.run_ue_build_cook_run(
                    fake_uat,
                    project,
                    stage_dir,
                    "Win64",
                    "Shipping",
                    ddc_dir,
                    max_retries=0,
                    cook_process_count=1,
                )

        self.assertGreaterEqual(duration, 0.0)
        captured_args = out_args.read_text(encoding="utf-8").strip()
        self.assertIn("BuildCookRun", captured_args)
        self.assertIn("-ubtargs=-AllCores -EnableUHTInputCache", captured_args)
        self.assertIn("-NoDebugInfo -NoLinkerDebugInfo", captured_args)
        self.assertIn(f"-stagingdirectory={stage_dir}", captured_args)
        captured_ddc = out_ddc.read_text(encoding="utf-8").strip()
        self.assertEqual(captured_ddc, str(ddc_dir).replace("/", "\\"))

    def test_warm_mirror_sync_preserves_mtimes_bumps_changed_handles_dirty_and_deletes(self) -> None:
        (self.repo / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8", newline="\n")
        (self.repo / "Content" / "Maps").mkdir(parents=True, exist_ok=True)
        (self.repo / "Content" / "Maps" / "MapA.umap").write_bytes(b"MAP-BYTES-A")
        (self.repo / "Source" / "MurimGame" / "Private" / "Tests").mkdir(parents=True, exist_ok=True)
        (self.repo / "Source" / "MurimGame" / "Private" / "Tests" / "T1.cpp").write_text("// t1\n", encoding="utf-8", newline="\n")
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-q", "-m", "mirror seed"], check=True, capture_output=True)

        mirror_dir = self.root / "warm_mirror"
        (mirror_dir / "Binaries" / "Win64").mkdir(parents=True, exist_ok=True)
        (mirror_dir / "Binaries" / "Win64" / "Keep.exe").write_bytes(b"KEEP")
        # Seed warm mirror by copying .uproject + content first, then run warm sync
        (mirror_dir / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8", newline="\n")
        stats1: dict[str, int] = {}
        mod.sync_windows_mirror(self.repo, mirror_dir, None, stats_out=stats1)
        self.assertEqual(stats1["mode"], 1)
        self.assertTrue((mirror_dir / mod.MIRROR_SYNC_MANIFEST_REL).is_file())
        self.assertTrue((mirror_dir / "Binaries" / "Win64" / "Keep.exe").is_file())
        self.assertTrue((mirror_dir / "Source" / "MurimGame" / "Private" / "Tests" / "T1.cpp").is_file())

        # Record mirror mtimes, then create a second worktree (fresh checkout mtimes!) with 1 dirty file edit
        uproj_mt = (mirror_dir / "TheWindsOfMurim.uproject").stat().st_mtime_ns
        map_mt = (mirror_dir / "Content" / "Maps" / "MapA.umap").stat().st_mtime_ns
        src_mt = (mirror_dir / "Source" / "Game.cpp").stat().st_mtime_ns

        wt2 = self.root / "wt2"
        subprocess.run(["git", "-C", str(self.repo), "worktree", "add", "-q", "-b", "wt2-br", str(wt2)], check=True)
        try:
            # Touch ALL files in wt2 with newer mtimes, but change bytes of ONLY Source/Game.cpp (with OLDER mtime!)
            future_ns = time.time_ns() + 60_000_000_000
            for p in wt2.rglob("*"):
                if p.is_file() and ".git" not in p.parts:
                    os.utime(p, ns=(future_ns, future_ns))
            game_cpp = wt2 / "Source" / "Game.cpp"
            game_cpp.write_text("// changed in wt2\n", encoding="utf-8", newline="\n")
            past_ns = src_mt - 10_000_000_000
            os.utime(game_cpp, ns=(past_ns, past_ns))

            stats2: dict[str, int] = {}
            mod.sync_windows_mirror(wt2, mirror_dir, None, stats_out=stats2)
            self.assertEqual(stats2["copiedFiles"], 1)
            self.assertEqual((mirror_dir / "TheWindsOfMurim.uproject").stat().st_mtime_ns, uproj_mt)
            self.assertEqual((mirror_dir / "Content" / "Maps" / "MapA.umap").stat().st_mtime_ns, map_mt)
            # Changed file MUST have mtime strictly newer than prior mirror mtime despite older source mtime!
            self.assertGreater((mirror_dir / "Source" / "Game.cpp").stat().st_mtime_ns, src_mt)
            self.assertEqual((mirror_dir / "Source" / "Game.cpp").read_text(encoding="utf-8"), "// changed in wt2\n")

            # Re-syncing identical dirty wt2 copies 0 files and preserves dirty file mtime
            dirty_mt = (mirror_dir / "Source" / "Game.cpp").stat().st_mtime_ns
            stats3: dict[str, int] = {}
            mod.sync_windows_mirror(wt2, mirror_dir, None, stats_out=stats3)
            self.assertEqual(stats3["copiedFiles"], 0)
            self.assertEqual((mirror_dir / "Source" / "Game.cpp").stat().st_mtime_ns, dirty_mt)

            # Deleting a file removes it from mirror while keeping protected Binaries/ intact
            (wt2 / "Content" / "Maps" / "MapA.umap").unlink()
            stats4: dict[str, int] = {}
            mod.sync_windows_mirror(wt2, mirror_dir, None, stats_out=stats4)
            self.assertEqual(stats4["deletedFiles"], 1)
            self.assertFalse((mirror_dir / "Content" / "Maps" / "MapA.umap").exists())
            self.assertTrue((mirror_dir / "Binaries" / "Win64" / "Keep.exe").is_file())
        finally:
            subprocess.run(["git", "-C", str(self.repo), "worktree", "remove", "--force", str(wt2)], check=False)

    def test_uba_split_brain_zen_prestart_and_cook_skip_classifier(self) -> None:
        # 1. UBA split-brain: mismatched UbaCacheService on 1347 picks deterministic alt port in 1348..1399
        ddc_a = self.root / "ddc_a"
        ddc_b = self.root / "ddc_b"
        other_cmd = f'"UbaCacheService.exe" -dir="{ddc_a / "UbaCache"}" -port=127.0.0.1:1347 -capacity=20'
        desired_key = mod._normalize_win_path_key(str((ddc_b / "UbaCache").resolve()))
        with (
            mock.patch.object(mod, "_list_windows_processes", return_value=[(100, "UbaCacheService.exe", other_cmd)]),
            mock.patch.object(mod, "_is_tcp_listening", side_effect=lambda _h, p, **_kw: p == 1347),
        ):
            port, running = mod._choose_uba_cache_port(desired_key, 1347, "127.0.0.1")
        self.assertFalse(running)
        self.assertGreaterEqual(port, mod.UBA_CACHE_ALT_PORT_START)
        self.assertLess(port, mod.UBA_CACHE_ALT_PORT_START + mod.UBA_CACHE_ALT_PORT_COUNT)

        # Matching running instance on alt port is reused immediately
        match_cmd = f'"UbaCacheService.exe" -dir="{ddc_b / "UbaCache"}" -port=127.0.0.1:{port}'
        with (
            mock.patch.object(mod, "_list_windows_processes", return_value=[(101, "UbaCacheService.exe", match_cmd)]),
            mock.patch.object(mod, "_is_tcp_listening", return_value=True),
        ):
            port2, running2 = mod._choose_uba_cache_port(desired_key, 1347, "127.0.0.1")
        self.assertTrue(running2)
        self.assertEqual(port2, port)

        # 2. ZenServer pre-start reuses matching DataRoot (stripping \\?\ prefix) and passes UAT flags
        ue_root = self.root / "UE_5.8"
        fake_uat = ue_root / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True, exist_ok=True)
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        zen_bin = ue_root / "Engine" / "Binaries" / "Win64"
        zen_bin.mkdir(parents=True, exist_ok=True)
        (zen_bin / "zen.exe").write_bytes(b"MZ")
        (zen_bin / "zenserver.exe").write_bytes(b"MZ")
        zen_data = (ddc_b / "Zen").resolve()
        with (
            mock.patch.object(mod.os, "name", "nt"),
            mock.patch.object(
                mod,
                "_zen_health_info",
                return_value={"DataRoot": f"\\\\?\\{zen_data}", "Pid": 555, "Port": 8558},
            ),
            mock.patch.object(mod, "_zen_is_ready", return_value=True),
        ):
            ep = mod.ensure_zen_server_running(fake_uat, ddc_b)
        self.assertEqual(ep, "127.0.0.1:8558")

        # UAT args include -SkipCookingEditorContent, P3-C1..C5 Cook/Pak flags, Zen AutoLaunch=false, CookProcessCount=1 default
        (ddc_b / "Zen" / "cache" / "ns_ue.ddc" / "x").mkdir(parents=True, exist_ok=True)
        uat_args = mod._build_uat_args(
            self.repo / "TheWindsOfMurim.uproject",
            self.root / "st_zen",
            "Win64",
            "Shipping",
            ddc_dir=ddc_b,
            zen_endpoint="127.0.0.1:8561",
            skip_build=True,
            no_compile_editor=True,
            skip_cook=False,
            iterate_cook=False,
            clean_cook=True,
            cook_process_count=None,
            reference_container=None,
            renderer_config_changed=True,
        )
        self.assertIn("-SkipCookingEditorContent", uat_args)
        pak_opt = next(a for a in uat_args if a.startswith("-AdditionalPakOptions="))
        self.assertIn("-ddc=(ZenLocal)", pak_opt)
        self.assertIn("-notraceserver", pak_opt)
        self.assertIn("-traceautostart=0", pak_opt)
        self.assertIn("-notracethreading", pak_opt)
        self.assertIn("-NoZenAutoLaunch=127.0.0.1:8561", pak_opt)
        self.assertIn("-ini:Engine:[Zen]:AutoLaunch=false", pak_opt)
        self.assertIn("-NoZenAutoLaunch=127.0.0.1:8561", uat_args)
        self.assertIn("-ini:Engine:[Zen]:AutoLaunch=false", uat_args)
        self.assertIn("-ini:Engine:[Zen.ConnectExisting]:HostName=127.0.0.1", uat_args)
        self.assertIn("-ini:Engine:[Zen.ConnectExisting]:Port=8561", uat_args)
        cook_opt = next(a for a in uat_args if a.startswith("-AdditionalCookerOptions="))
        self.assertNotIn("-CookProcessCount=", cook_opt)
        for fast_flag in mod.COOK_FAST_FLAGS:
            self.assertIn(fast_flag, cook_opt)

        # Direct UBT command uses -AllCores by default and -MaxParallelActions=<N> when capped
        ubt_full = mod.build_direct_ubt_cmd(
            ue_root / "dotnet.exe",
            ue_root / "UnrealBuildTool.dll",
            self.repo / "TheWindsOfMurim.uproject",
            "TheWindsOfMurim",
            "Win64",
            "Shipping",
        )
        self.assertIn("-AllCores", ubt_full)
        self.assertIn("-WaitMutex", ubt_full)
        self.assertFalse(any(a.startswith("-MaxParallelActions=") for a in ubt_full))
        ubt_capped = mod.build_direct_ubt_cmd(
            ue_root / "dotnet.exe",
            ue_root / "UnrealBuildTool.dll",
            self.repo / "TheWindsOfMurim.uproject",
            "TheWindsOfMurim",
            "Win64",
            "Shipping",
            max_parallel_actions=12,
        )
        self.assertIn("-MaxParallelActions=12", ubt_capped)
        self.assertIn("-WaitMutex", ubt_capped)
        self.assertNotIn("-AllCores", ubt_capped)

        # Direct Cook command includes P3-C1..C5 flags & Zen AutoLaunch=false, never auto-enables MPCook
        direct_cook = mod.build_direct_cook_cmd(
            zen_bin / "UnrealEditor-Cmd.exe",
            self.repo / "TheWindsOfMurim.uproject",
            "Win64",
            ddc_dir=ddc_b,
            zen_endpoint="127.0.0.1:8558",
            clean_cook=True,
            renderer_config_changed=True,
        )
        for fast_flag in mod.COOK_FAST_FLAGS:
            self.assertIn(fast_flag, direct_cook)
        self.assertIn("-ini:Engine:[Zen]:AutoLaunch=false", direct_cook)
        self.assertFalse(any(a.startswith("-CookProcessCount=") for a in direct_cook))

        # 3. Fail-closed C++ cook-skip classifier checks (including MurimGameTests module & strict negative cases)
        pure_ui = self.repo / "Source" / "MurimGame" / "Private" / "UI" / "Pure.cpp"
        pure_ui.parent.mkdir(parents=True, exist_ok=True)
        pure_ui.write_text("int Calc() { return 42; }\n", encoding="utf-8", newline="\n")
        self.assertTrue(mod.is_cook_safe_source_file(self.repo, "Source/MurimGame/Private/UI/Pure.cpp"))
        self.assertTrue(mod.is_cook_safe_source_file(self.repo, "Source/MurimCore/Private/Rule.cpp"))
        self.assertFalse(mod.is_cook_safe_source_file(self.repo, "Source/MurimCore/Public/Rule.h"))
        self.assertFalse(mod.is_cook_safe_source_file(self.repo, "Source/MurimEditor/Private/Import.cpp"))
        self.assertTrue(mod.is_cook_safe_source_file(self.repo, "Source/MurimGame/Private/Tests/A.cpp"))
        self.assertTrue(mod.is_cook_safe_source_file(self.repo, "Source/MurimGameTests/MurimGameTests.Build.cs"))
        self.assertTrue(mod.is_cook_safe_source_file(self.repo, "Source/MurimGameTests/Private/Tests/B.cpp"))
        self.assertFalse(mod._source_file_included_for_scope("Source/MurimGameTests/Private/Tests/B.cpp", "shipping"))
        self.assertFalse(mod._source_file_included_for_scope("Source/MurimGameTests/Private/Tests/B.cpp", "editor_cook"))
        # Production filenames ending in Test/Tests/Spec are NEVER misclassified as tests
        for prod_name in (
            "Source/MurimGame/Private/Combat/MurimHitTest.cpp",
            "Source/MurimGame/Private/World/MurimCitySpec.cpp",
            "Source/MurimGame/Private/UI/Contest.cpp",
        ):
            self.assertFalse(mod.is_test_source_rel_path(prod_name))
            self.assertTrue(mod._source_file_included_for_scope(prod_name, "shipping"))
            self.assertTrue(mod._source_file_included_for_scope(prod_name, "editor_cook"))
        self.assertFalse(mod.is_cook_safe_source_file(self.repo, "Source/MurimGame/Public/UI/Pure.h"))
        self.assertFalse(mod.is_cook_safe_source_file(self.repo, "Source/MurimCore/MurimCore.Build.cs"))
        self.assertFalse(mod.is_cook_safe_source_file(self.repo, "Source/MurimGame/Private/World/MurimDoorActor.cpp"))
        pure_ui.write_text("#if WITH_EDITOR\nint x=1;\n#endif\n", encoding="utf-8", newline="\n")
        self.assertFalse(mod.is_cook_safe_source_file(self.repo, "Source/MurimGame/Private/UI/Pure.cpp"))
        # UObject/AActor CDO constructors fail closed (cannot skip cook)
        ctor_cpp = self.repo / "Source" / "MurimGame" / "Private" / "Hero" / "MurimHeroMovementComponent.cpp"
        ctor_cpp.parent.mkdir(parents=True, exist_ok=True)
        ctor_cpp.write_text("UMurimHeroMovementComponent::UMurimHeroMovementComponent() { MaxWalkSpeed = 420.f; }\n", encoding="utf-8")
        self.assertFalse(mod.is_cook_safe_source_file(self.repo, "Source/MurimGame/Private/Hero/MurimHeroMovementComponent.cpp"))

        # 4. Direct Parallel Stage template capture/load, INI denylist sanitization, fail-closed checks, and UnrealPak L4/L1 cmds
        (self.repo / "Config" / "DefaultGame.ini").write_text(
            "[/Script/EngineSettings.GeneralProjectSettings]\n"
            "ProjectVersion=0.3.0\n"
            "[/Script/UnrealEd.ProjectPackagingSettings]\n"
            "bUseIoStore=True\n"
            "bCompressed=True\n"
            "bShareMaterialShaderCode=True\n"
            "PackageCompressionFormat=Oodle\n"
            "PackageCompressionMethod=Selkie\n"
            "PackageAdditionalCompressionOptions=-compressionblocksize=256KB\n"
            "bPackageCompressionEnableDDC=True\n"
            "PackageCompressionMinSizeToConsiderDDC=16384\n",
            encoding="utf-8",
            newline="\n",
        )
        cooked_root = self.repo / "Saved" / "Cooked" / "Windows"
        cooked_proj_content = cooked_root / "TheWindsOfMurim" / "Content"
        cooked_proj_content.mkdir(parents=True, exist_ok=True)
        (cooked_proj_content / "ShaderArchive-Global-PCD3D_SM6-PCD3D_SM6.ushaderbytecode").write_bytes(b"SH")
        (cooked_proj_content / "ShaderTypeInfo-Global-PCD3D_SM6-PCD3D_SM6.stinfo").write_bytes(b"ST")
        (cooked_root / "TheWindsOfMurim" / "AssetRegistry.bin").write_bytes(b"AR")
        (self.repo / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8", newline="\n")
        (self.repo / "Intermediate" / "Staging" / "Win64").mkdir(parents=True, exist_ok=True)
        (self.repo / "Intermediate" / "Staging" / "TheWindsOfMurim.exe").write_bytes(b"BOOT")
        (self.repo / "Intermediate" / "Staging" / "Win64" / "TheWindsOfMurim.upluginmanifest").write_text("{}", encoding="utf-8")
        (self.repo / "Binaries" / "Win64").mkdir(parents=True, exist_ok=True)
        (self.repo / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.target").write_text('{"TargetName":"TheWindsOfMurim"}\n', encoding="utf-8")
        (self.repo / "Config" / "DefaultEditor.ini").write_text("[Editor]\nFoo=1\n", encoding="utf-8")
        eng_file = ue_root / "Engine" / "Content" / "Slate" / "a.png"
        eng_file.parent.mkdir(parents=True, exist_ok=True)
        eng_file.write_bytes(b"PNG")
        dll_file = ue_root / "Engine" / "Binaries" / "ThirdParty" / "dbghelp.dll"
        dll_file.parent.mkdir(parents=True, exist_ok=True)
        dll_file.write_bytes(b"DLL")
        resp_dir = ue_root / "Engine" / "Programs" / "AutomationTool" / "Saved" / "ResponseFiles"
        resp_dir.mkdir(parents=True, exist_ok=True)
        (resp_dir / "PakList_TheWindsOfMurim-Windows.txt").write_text(
            f'"{eng_file}" "../../../Engine/Content/Slate/a.png" -compress\r\n'
            f'"{cooked_root / "TheWindsOfMurim" / "AssetRegistry.bin"}" "../../../TheWindsOfMurim/AssetRegistry.bin" -compress\r\n'
            f'"{self.repo / "TheWindsOfMurim.uproject"}" "../../../TheWindsOfMurim/TheWindsOfMurim.uproject" -compress\r\n'
            f'"{self.repo / "Intermediate/Staging/Win64/TheWindsOfMurim.upluginmanifest"}" "../../../TheWindsOfMurim/Plugins/TheWindsOfMurim.upluginmanifest" -compress\r\n'
            f'"{cooked_proj_content / "ShaderTypeInfo-Global-PCD3D_SM6-PCD3D_SM6.stinfo"}" "../../../TheWindsOfMurim/Content/ShaderTypeInfo-Global-PCD3D_SM6-PCD3D_SM6.stinfo" -compress\r\n'
            f'"{self.repo / "Config/DefaultGame.ini"}" "../../../TheWindsOfMurim/Config/DefaultGame.ini" -compress\r\n',
            encoding="utf-8-sig",
            newline="",
        )
        fake_log_dir = self.root / "uat_logs"
        fake_log_dir.mkdir(parents=True, exist_ok=True)
        (fake_log_dir / "FinalCopyWin64_NonUFSFiles.txt").write_text(
            f'"{dll_file}" "Engine/Binaries/ThirdParty/dbghelp.dll"\r\n'
            f'"{self.repo / "Binaries/Win64/TheWindsOfMurim-Win64-Shipping.exe"}" "TheWindsOfMurim/Binaries/Win64/TheWindsOfMurim-Win64-Shipping.exe"\r\n',
            encoding="utf-8",
            newline="",
        )
        with mock.patch.object(mod, "_uat_log_dir_for_ue", return_value=fake_log_dir):
            self.assertTrue(mod.capture_direct_stage_template(self.repo, fake_uat, "Shipping", "TheWindsOfMurim"))
        tpl = mod.load_direct_stage_template(self.repo, fake_uat, "Shipping", "TheWindsOfMurim")
        self.assertIsNotNone(tpl)
        # Fail closed when clientConfig changes to Development, cooked loose file added, or bootstrapper changes
        self.assertIsNone(mod.load_direct_stage_template(self.repo, fake_uat, "Development", "TheWindsOfMurim"))
        extra_font = cooked_root / "Engine" / "Content" / "NewFont.ufont"
        extra_font.parent.mkdir(parents=True, exist_ok=True)
        extra_font.write_bytes(b"FONT")
        self.assertIsNone(mod.load_direct_stage_template(self.repo, fake_uat, "Shipping", "TheWindsOfMurim"))
        extra_font.unlink()
        self.assertIsNotNone(mod.load_direct_stage_template(self.repo, fake_uat, "Shipping", "TheWindsOfMurim"))
        (self.repo / "Intermediate" / "Staging" / "TheWindsOfMurim.exe").write_bytes(b"BOOT-NEW")
        self.assertIsNone(mod.load_direct_stage_template(self.repo, fake_uat, "Shipping", "TheWindsOfMurim"))
        (self.repo / "Intermediate" / "Staging" / "TheWindsOfMurim.exe").write_bytes(b"BOOT")
        # Shipping INI sanitization strips denied keys and entire denied sections
        sanitized = mod._sanitize_ini_lines_for_shipping(
            "; comment\n[HordeStorageServers]\nUrl=http://internal\n[/Script/Game]\nKeep=1\nEncryptionKey=secret\n+KeyStorePassword=pw\n",
            mod.DEFAULT_INI_KEY_DENYLIST,
            mod.DEFAULT_INI_SECTION_DENYLIST,
        )
        self.assertEqual(sanitized, ["[/Script/Game]", "Keep=1"])
        pak_ship, io_ship = mod.build_direct_unrealpak_cmds(
            zen_bin / "UnrealPak.exe",
            self.repo / "TheWindsOfMurim.uproject",
            self.root / "st_w",
            "TheWindsOfMurim",
            "Shipping",
            pak_commands=self.root / "PakCommands.txt",
            iostore_commands=self.root / "IoStoreCommands.txt",
            pak_log=self.root / "pak.log",
            iostore_log=self.root / "io.log",
            zen_endpoint="127.0.0.1:8558",
        )
        self.assertIn("-compresslevel=4", pak_ship)
        self.assertIn("-compresslevel=4", io_ship)
        self.assertIn("-ddc=(ZenLocal)", io_ship)
        self.assertIn("-ini:Engine:[Zen]:AutoLaunch=false", io_ship)
        self.assertIn(f"-abslog={self.root / 'pak.log'}", pak_ship)
        self.assertIn(f"-abslog={self.root / 'io.log'}", io_ship)
        pak_dev, io_dev = mod.build_direct_unrealpak_cmds(
            zen_bin / "UnrealPak.exe",
            self.repo / "TheWindsOfMurim.uproject",
            self.root / "st_w",
            "TheWindsOfMurim",
            "Development",
            pak_commands=self.root / "PakCommands.txt",
            iostore_commands=self.root / "IoStoreCommands.txt",
            pak_log=self.root / "pak.log",
            iostore_log=self.root / "io.log",
        )
        self.assertIn("-compresslevel=1", pak_dev)
        self.assertIn("-compresslevel=1", io_dev)

        # 5. Zen oplog with loose Engine entry["files"] not under Saved/Cooked succeeds; DefaultEditor.ini excluded
        fake_oplog = [
            {
                "files": [
                    {"clientpath": "/{engine}/Content/Slate/Automation/Warning.png"},
                ],
                "packagestoreentry": {"exportbundlesize": 10},
                "packagedata": [{"filename": "TheWindsOfMurim/Content/Maps/L_ShuangjinCrossings.umap"}],
                "bulkdata": [{"filename": "TheWindsOfMurim/Content/Maps/L_ShuangjinCrossings.ubulk"}],
            }
        ]
        with mock.patch.object(mod, "_fetch_zen_oplog_entries", return_value=fake_oplog):
            zen_res = mod.query_zen_oplog_iostore_entries(self.repo, "TheWindsOfMurim")
        self.assertIsNotNone(zen_res)
        assert zen_res is not None
        io_lines, io_rels = zen_res
        self.assertEqual(len(io_lines), 3)
        self.assertIn("TheWindsOfMurim/Content/Maps/L_ShuangjinCrossings.umap", io_rels)
        self.assertIn("TheWindsOfMurim/Content/Maps/L_ShuangjinCrossings.ubulk", io_rels)
        self.assertIn("TheWindsOfMurim/Content/ShaderArchive-Global-PCD3D_SM6-PCD3D_SM6.ushaderbytecode", io_rels)
        proj_res = mod.build_direct_stage_project_pak_lines(self.repo, "TheWindsOfMurim", self.root / "san_cfg")
        self.assertIsNotNone(proj_res)
        assert proj_res is not None
        self.assertFalse(any("DefaultEditor.ini" in r for r in proj_res[1]))
        self.assertTrue(any("DefaultGame.ini" in r for r in proj_res[1]))

        # 6. -UBADisableWaitOnMem gated by GlobalMemoryStatusEx (>= 16 GiB free RAM) and TWOM_KEEP_UBA_MEM_WATCHDOG=1
        def _fake_mem_status(avail_gb: float):
            def _fn(ptr: object) -> int:
                st = mod.ctypes.cast(ptr, mod.ctypes.POINTER(mod._WinMemoryStatusEx)).contents
                st.ullTotalPhys = int(64 * (1024**3))
                st.ullAvailPhys = int(avail_gb * (1024**3))
                return 1
            return _fn

        fake_windll = mock.Mock(kernel32=mock.Mock(GlobalMemoryStatusEx=_fake_mem_status(32.0)))
        with (
            mock.patch.object(mod.os, "name", "nt"),
            mock.patch.dict(os.environ, {}, clear=False),
            mock.patch.object(mod.ctypes, "windll", fake_windll, create=True),
        ):
            os.environ.pop("TWOM_KEEP_UBA_MEM_WATCHDOG", None)
            self.assertTrue(mod._has_ample_physical_memory(16.0))
            self.assertIn(
                "-UBADisableWaitOnMem",
                mod.build_direct_ubt_cmd(
                    ue_root / "dotnet.exe", ue_root / "UnrealBuildTool.dll", self.repo / "TheWindsOfMurim.uproject", "TheWindsOfMurim", "Win64", "Shipping"
                ),
            )
        with (
            mock.patch.object(mod.os, "name", "nt"),
            mock.patch.dict(os.environ, {"TWOM_KEEP_UBA_MEM_WATCHDOG": "1"}),
            mock.patch.object(mod.ctypes, "windll", fake_windll, create=True),
        ):
            self.assertFalse(mod._has_ample_physical_memory(16.0))
        low_windll = mock.Mock(kernel32=mock.Mock(GlobalMemoryStatusEx=_fake_mem_status(8.0)))
        with (
            mock.patch.object(mod.os, "name", "nt"),
            mock.patch.object(mod.ctypes, "windll", low_windll, create=True),
        ):
            self.assertFalse(mod._has_ample_physical_memory(16.0))
            self.assertNotIn(
                "-UBADisableWaitOnMem",
                mod.build_direct_ubt_cmd(
                    ue_root / "dotnet.exe", ue_root / "UnrealBuildTool.dll", self.repo / "TheWindsOfMurim.uproject", "TheWindsOfMurim", "Win64", "Shipping"
                ),
            )

    def test_council_r1_case_renames_junctions_cross_tool_receipt_and_service_isolation(self) -> None:
        """Verify Council R1 fixes: NTFS case-only renames, junction skip, error propagation, cross-tool receipt, service isolation."""
        # 1. File and directory case-only renames + dir-to-file swap on Windows NTFS never delete the newly synced file
        repo_r = self.root / "case_repo"
        mir_r = self.root / "case_mir"
        (repo_r / "Source" / "Foo").mkdir(parents=True, exist_ok=True)
        (repo_r / "Source" / "hero.cpp").write_text("int h = 1;\n", encoding="utf-8")
        (repo_r / "Source" / "Foo" / "a.txt").write_text("alpha\n", encoding="utf-8")
        (repo_r / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8")
        mir_r.mkdir(parents=True, exist_ok=True)
        (mir_r / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8")
        mod._sync_mirror_incremental(repo_r, mir_r, exclude_external=True, git_state=(None, None))
        self.assertTrue((mir_r / "Source" / "hero.cpp").is_file())
        self.assertTrue((mir_r / "Source" / "Foo" / "a.txt").is_file())
        # Case-only rename file hero.cpp -> Hero.cpp and directory Foo -> FOO
        (repo_r / "Source" / "hero.cpp").rename(repo_r / "Source" / "hero_tmp.cpp")
        (repo_r / "Source" / "hero_tmp.cpp").rename(repo_r / "Source" / "Hero.cpp")
        (repo_r / "Source" / "Foo").rename(repo_r / "Source" / "Foo_tmp")
        (repo_r / "Source" / "Foo_tmp").rename(repo_r / "Source" / "FOO")
        stats: dict[str, int] = {}
        mod._sync_mirror_incremental(repo_r, mir_r, exclude_external=True, git_state=(None, None), stats_out=stats)
        self.assertTrue((mir_r / "Source" / "Hero.cpp").is_file())
        self.assertTrue((mir_r / "Source" / "FOO" / "a.txt").is_file())
        self.assertEqual((mir_r / "Source" / "Hero.cpp").read_text(encoding="utf-8"), "int h = 1;\n")
        self.assertEqual((mir_r / "Source" / "FOO" / "a.txt").read_text(encoding="utf-8"), "alpha\n")

        # 2. Junction / reparse point inside mirror is skipped by _scan_mirror_scope (never deletes outside target!)
        outside_dir = self.root / "outside_target"
        outside_dir.mkdir(parents=True, exist_ok=True)
        outside_file = outside_dir / "keep_safe.txt"
        outside_file.write_text("DO_NOT_DELETE", encoding="utf-8")
        if os.name == "nt":
            junc = mir_r / "Source" / "JuncLink"
            mk = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(junc), str(outside_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            if mk.returncode == 0:
                try:
                    scanned = mod._scan_mirror_scope(mir_r, exclude_external=True)
                    self.assertFalse(any("JuncLink" in k for k in scanned))
                    mod._sync_mirror_incremental(repo_r, mir_r, exclude_external=True, git_state=(None, None))
                    self.assertTrue(outside_file.is_file())
                finally:
                    subprocess.run(["cmd", "/c", "rmdir", str(junc)], capture_output=True, check=False)

        # 3. Unverified listener on UBA base port 1347 is NOT attached to; allocates isolated alt port
        with (
            mock.patch.object(mod, "_list_windows_processes", return_value=[]),
            mock.patch.object(mod, "_is_tcp_listening", side_effect=lambda _h, p, **_kw: p == 1347),
        ):
            port, running = mod._choose_uba_cache_port("e:/ddc/ubacache", 1347, "127.0.0.1")
        self.assertFalse(running)
        self.assertNotEqual(port, 1347)
        self.assertGreaterEqual(port, mod.UBA_CACHE_ALT_PORT_START)

        # 4. ZenServer mismatched DataRoot NEVER kills unrelated ZenServer (dead _stop_zen_server_pid removed)
        self.assertFalse(hasattr(mod, "_stop_zen_server_pid"))
        ue_root = self.root / "UE_ISO"
        fake_uat = ue_root / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True, exist_ok=True)
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        zen_bin = ue_root / "Engine" / "Binaries" / "Win64"
        zen_bin.mkdir(parents=True, exist_ok=True)
        (zen_bin / "zen.exe").write_bytes(b"MZ")
        (zen_bin / "zenserver.exe").write_bytes(b"MZ")
        ddc_iso = self.root / "ddc_iso"
        expected_root = str((ddc_iso / "Zen").resolve())
        spawned_ports: list[int] = []

        def _fake_zen_popen(cmd: list[str], **_kw: object) -> mock.Mock:
            idx = cmd.index("--port")
            spawned_ports.append(int(cmd[idx + 1]))
            return mock.Mock()

        def _fake_zen_info(port: int) -> dict[str, object] | None:
            if port == 8558:
                return {"DataRoot": "C:/OtherDdc/Zen", "Pid": 9999, "Port": 8558}
            if port in spawned_ports:
                return {"DataRoot": expected_root, "Pid": 1234, "Port": port}
            return None

        with (
            mock.patch.object(mod.os, "name", "nt"),
            mock.patch.object(mod.subprocess, "run", side_effect=AssertionError("Must never invoke zen.exe down")),
            mock.patch.object(mod, "_is_tcp_listening", side_effect=lambda _h, p, **_kw: p == 8558),
            mock.patch.object(mod, "_zen_health_info", side_effect=_fake_zen_info),
            mock.patch.object(mod, "_zen_is_ready", side_effect=lambda p: p in spawned_ports or p == 8558),
            mock.patch.object(mod.subprocess, "Popen", side_effect=_fake_zen_popen),
        ):
            ep = mod.ensure_zen_server_running(fake_uat, ddc_iso, wait_timeout_sec=1.0)
        self.assertEqual(len(spawned_ports), 1)
        self.assertGreaterEqual(spawned_ports[0], mod.ZEN_ALT_PORT_START)
        self.assertEqual(ep, f"127.0.0.1:{spawned_ports[0]}")

        # 5. Cross-tool receipt mismatch: windows_build updates sourceDigest while preserving older editorSourceDigest -> release planner sets noCompileEditor=False
        rc_proj = self.root / "cross_receipt_proj"
        (rc_proj / "Source" / "MurimGame" / "Private").mkdir(parents=True, exist_ok=True)
        (rc_proj / "Source" / "MurimGame" / "Private" / "A.cpp").write_text("int a=2;\n", encoding="utf-8")
        (rc_proj / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8")
        (rc_proj / "Config").mkdir(parents=True, exist_ok=True)
        (rc_proj / "Config" / "DefaultGame.ini").write_text("[/Script/EngineSettings.GeneralProjectSettings]\nProjectVersion=0.3.0\n", encoding="utf-8")
        (rc_proj / "Binaries" / "Win64").mkdir(parents=True, exist_ok=True)
        (rc_proj / "Binaries" / "Win64" / "UnrealEditor-MurimCore.dll").write_bytes(b"C")
        (rc_proj / "Binaries" / "Win64" / "UnrealEditor-MurimGame.dll").write_bytes(b"G")
        (rc_proj / "Binaries" / "Win64" / "UnrealEditor.modules").write_text(
            json.dumps({"BuildId": "1", "Modules": {"MurimCore": "UnrealEditor-MurimCore.dll", "MurimGame": "UnrealEditor-MurimGame.dll"}}),
            encoding="utf-8",
        )
        (rc_proj / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.exe").write_bytes(b"S")
        cur_src = mod._compute_source_build_digest(rc_proj, fake_uat)
        cur_ship = mod._compute_source_build_digest(rc_proj, fake_uat, scope="shipping")
        cur_ed_dll = mod._compute_editor_modules_digest(rc_proj)
        cur_bin = mod._compute_target_binary_digest(rc_proj, "TheWindsOfMurim", "Shipping")
        stale_receipt = {
            "platform": "Win64",
            "clientConfig": "Shipping",
            "artifactPrefix": "TheWindsOfMurim",
            "sourceDigest": cur_src,
            "shippingSourceDigest": cur_ship,
            "editorSourceDigest": "stale-editor-source-digest",
            "editorModulesDigest": cur_ed_dll,
            "targetBinaryDigest": cur_bin,
        }
        mod.state_mod.atomic_write_text(rc_proj / mod.RELEASE_RECEIPT_REL, json.dumps(stale_receipt) + "\n")
        with mock.patch.object(mod, "_compute_cook_and_stage_digests", return_value=("ck", "st")):
            cross_plan = mod._plan_incremental_build(
                rc_proj, rc_proj, fake_uat, "a" * 40, "TheWindsOfMurim", "Win64", "Shipping", force_build=False, clean_cook=True
            )
        self.assertFalse(cross_plan["noCompileEditor"])
        self.assertFalse(cross_plan["skipBuild"])

    def test_council_r2_uat_kwargs_editor_target_scope_and_packaging_ini_parity(self) -> None:
        """Verify R2 H1 (UAT -skipbuild gate), H2 (inherited Editor target in editor_cook), H3 (optional INI & BaseGame)."""
        # H1: _build_incremental_uat_kwargs omits skip_build when noCompileEditor=False
        ed_needed_plan = {
            "skipBuild": True,
            "noCompileEditor": False,
            "skipCook": False,
            "rendererConfigChanged": False,
        }
        rel_cfg = {"artifactPrefix": "TheWindsOfMurim"}
        kw_need_ed = mod._build_incremental_uat_kwargs(self.repo, rel_cfg, ed_needed_plan, None, clean_cook=False)
        self.assertNotIn("skip_build", kw_need_ed)
        self.assertNotIn("no_compile_editor", kw_need_ed)
        both_warm_plan = {**ed_needed_plan, "noCompileEditor": True}
        kw_both_warm = mod._build_incremental_uat_kwargs(self.repo, rel_cfg, both_warm_plan, None, clean_cook=False)
        self.assertTrue(kw_both_warm.get("skip_build"))
        self.assertTrue(kw_both_warm.get("no_compile_editor"))

        # H2: Source/TheWindsOfMurimEditor.Target.cs is included in editor_cook scope (CookEditor inherits it)
        self.assertTrue(mod._source_file_included_for_scope("Source/TheWindsOfMurimEditor.Target.cs", "editor_cook"))
        self.assertTrue(mod._source_file_included_for_scope("Source/TheWindsOfMurimCookEditor.Target.cs", "editor_cook"))
        self.assertFalse(mod._source_file_included_for_scope("Source/TheWindsOfMurimEditor.Target.cs", "shipping"))
        ue_root = self.root / "UE_R2"
        fake_uat = ue_root / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True, exist_ok=True)
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        (self.repo / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8")
        ed_tgt = self.repo / "Source" / "TheWindsOfMurimEditor.Target.cs"
        ed_tgt.write_text("// base editor target v1\n", encoding="utf-8")
        ed_d1 = mod._compute_source_build_digest(self.repo, fake_uat, scope="editor_cook")
        sh_d1 = mod._compute_source_build_digest(self.repo, fake_uat, scope="shipping")
        ed_tgt.write_text("// base editor target v2\n", encoding="utf-8")
        ed_d2 = mod._compute_source_build_digest(self.repo, fake_uat, scope="editor_cook")
        sh_d2 = mod._compute_source_build_digest(self.repo, fake_uat, scope="shipping")
        self.assertNotEqual(ed_d1, ed_d2)
        self.assertEqual(sh_d1, sh_d2)

        # H3: verify_shipping_packaging_ini_parity rejects unsupported optional overrides, StagingDirectory, & BaseGame overrides
        base_pkg = [
            "[/Script/UnrealEd.ProjectPackagingSettings]",
            *(f"{k}={v}" for k, v in mod._DIRECT_STAGE_REQUIRED_GAME_INI.items()),
        ]
        game_ini = self.repo / "Config" / "DefaultGame.ini"
        game_ini.write_text("\n".join(base_pkg) + "\n", encoding="utf-8")
        self.assertTrue(mod.verify_shipping_packaging_ini_parity(self.repo, fake_uat))
        for bad_line in (
            "PackageCompressionLevel_TestShipping=7",
            "PackageCompressionMinBytesSaved=4096",
            "PackageCompressionMinPercentSaved=1",
            "ForDistribution=True",
            "bUsePakFile=False",
            "bGenerateChunks=True",
            'StagingDirectory=(Path="D:/CustomStage")',
        ):
            game_ini.write_text("\n".join([*base_pkg, bad_line]) + "\n", encoding="utf-8")
            self.assertFalse(mod.verify_shipping_packaging_ini_parity(self.repo, fake_uat), msg=bad_line)
        # Inherited BaseGame.ini override fails closed when project DefaultGame.ini does not reset it
        game_ini.write_text("\n".join(base_pkg) + "\n", encoding="utf-8")
        eng_base_ini = ue_root / "Engine" / "Config" / "BaseGame.ini"
        eng_base_ini.parent.mkdir(parents=True, exist_ok=True)
        eng_base_ini.write_text(
            "[/Script/UnrealEd.ProjectPackagingSettings]\nPackageCompressionLevel_TestShipping=7\n",
            encoding="utf-8",
        )
        self.assertFalse(mod.verify_shipping_packaging_ini_parity(self.repo, fake_uat))
        eng_base_ini.write_text(
            "[/Script/UnrealEd.ProjectPackagingSettings]\n"
            "PackageCompressionLevel_TestShipping=4\n"
            "PackageCompressionMinBytesSaved=1024\n"
            "PackageCompressionMinPercentSaved=5\n"
            'StagingDirectory=(Path="")\n',
            encoding="utf-8",
        )
        self.assertTrue(mod.verify_shipping_packaging_ini_parity(self.repo, fake_uat))

    def test_council_r2_provenance_zen_malformed_nested_dll_uba_pid_and_mirror_dangling(self) -> None:
        """Verify R2 H4 (mandatory provenance/INI), M2 (nested DLL alias), M4 (Zen malformed), M5 (UBA PID), L1/G2 (mirror)."""
        ue_root = self.root / "UE_R2B"
        fake_uat = ue_root / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        fake_uat.parent.mkdir(parents=True, exist_ok=True)
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        proj = self.root / "r2_proj"
        (proj / "Config").mkdir(parents=True, exist_ok=True)
        (proj / "Config" / "DefaultGame.ini").write_text(
            "[/Script/UnrealEd.ProjectPackagingSettings]\n"
            + "\n".join(f"{k}={v}" for k, v in mod._DIRECT_STAGE_REQUIRED_GAME_INI.items())
            + "\n",
            encoding="utf-8",
        )
        (proj / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8")
        (proj / "Intermediate" / "Staging" / "Win64").mkdir(parents=True, exist_ok=True)
        (proj / "Intermediate" / "Staging" / "TheWindsOfMurim.exe").write_bytes(b"BOOT")
        (proj / "Intermediate" / "Staging" / "Win64" / "TheWindsOfMurim.upluginmanifest").write_text("{}", encoding="utf-8")
        # H4a: Missing UBT target receipt fails closed (key == "", capture == False)
        self.assertEqual(mod.direct_stage_template_key(proj, fake_uat, "Shipping", "TheWindsOfMurim"), "")
        self.assertFalse(mod.capture_direct_stage_template(proj, fake_uat, "Shipping", "TheWindsOfMurim"))
        # H4b: Missing UAT-sanitized INI in PakList fails _verify_captured_project_pak_parity
        (proj / "Binaries" / "Win64").mkdir(parents=True, exist_ok=True)
        (proj / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.target").write_text("{}\n", encoding="utf-8")
        cooked_proj = proj / "Saved" / "Cooked" / "Windows" / "TheWindsOfMurim"
        (cooked_proj / "Content").mkdir(parents=True, exist_ok=True)
        (cooked_proj / "AssetRegistry.bin").write_bytes(b"AR")
        self.assertNotEqual(mod.direct_stage_template_key(proj, fake_uat, "Shipping", "TheWindsOfMurim"), "")
        missing_ini_lines = [
            f'"{cooked_proj / "AssetRegistry.bin"}" "../../../TheWindsOfMurim/AssetRegistry.bin" -compress',
            f'"{proj / "TheWindsOfMurim.uproject"}" "../../../TheWindsOfMurim/TheWindsOfMurim.uproject" -compress',
            f'"{proj / "Intermediate/Staging/Win64/TheWindsOfMurim.upluginmanifest"}" "../../../TheWindsOfMurim/Plugins/TheWindsOfMurim.upluginmanifest" -compress',
            f'"{self.root / "nonexistent" / "DefaultGame.ini"}" "../../../TheWindsOfMurim/Config/DefaultGame.ini" -compress',
        ]
        self.assertFalse(mod._verify_captured_project_pak_parity(proj, fake_uat, "TheWindsOfMurim", missing_ini_lines))

        # M2: _is_mutable_binary_alias detects nested D3D12/x64/D3D12Core.dll hardlink
        nested_src = proj / "Binaries" / "Win64" / "D3D12" / "x64" / "D3D12Core.dll"
        nested_src.parent.mkdir(parents=True, exist_ok=True)
        nested_src.write_bytes(b"D3D12")
        nested_staged = self.root / "nested_stage" / "TheWindsOfMurim" / "Binaries" / "Win64" / "D3D12" / "x64" / "D3D12Core.dll"
        nested_staged.parent.mkdir(parents=True, exist_ok=True)
        os.link(nested_src, nested_staged)
        rel_nested = "TheWindsOfMurim/Binaries/Win64/D3D12/x64/D3D12Core.dll"
        self.assertTrue(mod._is_mutable_binary_alias(proj, "TheWindsOfMurim", rel_nested, nested_staged))
        nested_staged.unlink()
        shutil.copy2(nested_src, nested_staged)
        self.assertFalse(mod._is_mutable_binary_alias(proj, "TheWindsOfMurim", rel_nested, nested_staged))

        # M4: _collect_zen_package_entries fails closed on malformed / null items
        cooked_root = proj / "Saved" / "Cooked" / "Windows"
        for bad_entries in (
            ["not-a-dict"],
            [{"packagestoreentry": {}, "packagedata": [None]}],
            [{"packagestoreentry": {}, "packagedata": [{"filename": ""}]}],
            [{"packagestoreentry": {}, "packagedata": "not-a-list"}],
            [{"packagestoreentry": {}, "packagedata": [{"filename": "TheWindsOfMurim/A.uasset"}, {"other": 1}]}],
        ):
            self.assertIsNone(mod._collect_zen_package_entries(cooked_root, bad_entries))  # type: ignore[arg-type]

        # M5: ensure_uba_cache_service verifies spawned proc.pid + dir + port (rejects exited or unverified listener)
        uba_exe = ue_root / "Engine" / "Binaries" / "Win64" / "UnrealBuildAccelerator" / "x64" / "UbaCacheService.exe"
        uba_exe.parent.mkdir(parents=True, exist_ok=True)
        uba_exe.write_bytes(b"MZ")
        ddc_uba = self.root / "ddc_uba_r2"
        cache_dir = (ddc_uba / "UbaCache").resolve()
        exited_proc = mock.Mock(pid=4242, poll=mock.Mock(return_value=1))
        with (
            mock.patch.object(mod.os, "name", "nt"),
            mock.patch.object(mod, "_choose_uba_cache_port", return_value=(1355, False)),
            mock.patch.object(mod.subprocess, "Popen", return_value=exited_proc),
            mock.patch.object(mod, "_is_tcp_listening", return_value=True),
        ):
            self.assertEqual(mod.ensure_uba_cache_service(fake_uat, ddc_uba), "")
        good_proc = mock.Mock(pid=7777, poll=mock.Mock(return_value=None))
        good_cmd = f'"{uba_exe}" -dir="{cache_dir}" -port=127.0.0.1:1355 -capacity=20'
        with (
            mock.patch.object(mod.os, "name", "nt"),
            mock.patch.object(mod, "_choose_uba_cache_port", return_value=(1355, False)),
            mock.patch.object(mod.subprocess, "Popen", return_value=good_proc),
            mock.patch.object(mod, "_is_tcp_listening", return_value=True),
            mock.patch.object(mod, "_list_windows_processes", return_value=[(7777, "UbaCacheService.exe", good_cmd)]),
        ):
            self.assertEqual(mod.ensure_uba_cache_service(fake_uat, ddc_uba), "127.0.0.1:1355")

        # L1/G2: _assert_inside_mirror catches dangling link via lexists & sync_windows_mirror handles mirror under parent junction
        mir_res = (self.root / "mir_dangling").resolve()
        mir_res.mkdir(parents=True, exist_ok=True)
        dangling = mir_res / "Source" / "dangling.cpp"
        with (
            mock.patch.object(mod.os.path, "lexists", side_effect=lambda p: Path(p) == dangling),
            mock.patch.object(Path, "is_symlink", side_effect=lambda self_p: self_p == dangling, autospec=True),
        ):
            with self.assertRaisesRegex(OSError, "reparse point"):
                mod._assert_inside_mirror(mir_res, dangling)
        if os.name == "nt":
            real_parent = self.root / "real_junc_parent"
            real_parent.mkdir(parents=True, exist_ok=True)
            junc_parent = self.root / "junc_parent_alias"
            mk = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc_parent), str(real_parent)], capture_output=True, check=False)
            if mk.returncode == 0:
                try:
                    mir_via_junc = junc_parent / "mir"
                    mir_via_junc.mkdir(parents=True, exist_ok=True)
                    (mir_via_junc / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8")
                    (self.repo / "TheWindsOfMurim.uproject").write_text('{"FileVersion": 3}\n', encoding="utf-8")
                    mod.sync_windows_mirror(self.repo, mir_via_junc, None)
                    self.assertTrue((real_parent / "mir" / "Source" / "Game.cpp").is_file())
                finally:
                    subprocess.run(["cmd", "/c", "rmdir", str(junc_parent)], capture_output=True, check=False)


if __name__ == "__main__":
    unittest.main()
