"""Comprehensive regression tests for release_pipeline_release.py."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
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
        shutil.copytree(self._tpl_bare, bare)
        subprocess.run(["git", "-C", str(self.repo), "remote", "add", "origin", str(bare)], check=True)
        run_cli(["bump-version", "--repo", str(self.repo), "--version", "0.2.17"])
        subprocess.run(["git", "-C", str(self.repo), "add", "VERSION", "Config/DefaultGame.ini"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "v0.2.17"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "-u", "origin", "main"], check=True, capture_output=True)
        commit_sha = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()

        fake_uat = self.root / "RunUAT.bat"
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        out_dir = self.root / "out"

        def fake_build(uat_path, project_file, stage_dir, platform, client_config, ddc_dir, on_retry=None):
            self.assertTrue(callable(on_retry))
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
        retries_cb = {"count": 0}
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
                    on_retry=lambda: retries_cb.__setitem__("count", retries_cb["count"] + 1),
                )

        self.assertGreaterEqual(duration, 0.0)
        self.assertEqual(attempts["count"], 3)
        self.assertEqual(retries_cb["count"], 2)
        self.assertEqual(sleeps, [5.0, 10.0])

        # 2. Real compile/cook error must fail immediately with 0 retries
        compile_attempts = {"count": 0}
        compile_retries = {"count": 0}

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
                        on_retry=lambda: compile_retries.__setitem__("count", compile_retries["count"] + 1),
                    )

        self.assertEqual(compile_attempts["count"], 1)
        self.assertEqual(compile_retries["count"], 0)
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
                    mod.run_ue_build_cook_run(
                        fake_uat,
                        project,
                        stage_dir,
                        "Win64",
                        "Shipping",
                        None,
                        max_retries=2,
                        retry_delay_sec=1.0,
                    )
        self.assertEqual(persist_attempts["count"], 3)

    def test_build_and_release_omits_title_and_fetches_via_gh_pr_view(self) -> None:
        bare = self.root / "origin_notitle.git"
        shutil.copytree(self._tpl_bare, bare)
        subprocess.run(["git", "-C", str(self.repo), "remote", "add", "origin", str(bare)], check=True)
        run_cli(["bump-version", "--repo", str(self.repo), "--version", "0.2.17"])
        subprocess.run(["git", "-C", str(self.repo), "add", "VERSION", "Config/DefaultGame.ini"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "v0.2.17"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "-u", "origin", "main"], check=True, capture_output=True)
        commit_sha = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()

        fake_uat = self.root / "RunUAT.bat"
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        out_dir = self.root / "out_notitle"

        def fake_build(uat_path, project_file, stage_dir, platform, client_config, ddc_dir, on_retry=None):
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
                                "77",
                                "--commit",
                                commit_sha,
                                "--version",
                                "0.2.17",
                                "--output-dir",
                                str(out_dir),
                            ]
                        )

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
                mod.run_ue_build_cook_run(
                    fake_uat,
                    project,
                    stage_dir,
                    "Win64",
                    "Shipping",
                    None,
                    max_retries=2,
                    retry_delay_sec=1.0,
                )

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

    def test_build_and_release_aborts_before_publish_when_lease_heartbeat_rejected(self) -> None:
        bare = self.root / "origin_expired_lease.git"
        shutil.copytree(self._tpl_bare, bare)
        subprocess.run(["git", "-C", str(self.repo), "remote", "add", "origin", str(bare)], check=True)
        run_cli(["bump-version", "--repo", str(self.repo), "--version", "0.2.18"])
        subprocess.run(["git", "-C", str(self.repo), "add", "VERSION", "Config/DefaultGame.ini"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "-m", "v0.2.18"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(self.repo), "push", "-u", "origin", "main"], check=True, capture_output=True)
        commit_sha = subprocess.check_output(["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True).strip()

        state_path = self.root / "lease-state.json"
        cfg = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        cfg.setdefault("audit", {}).setdefault("poller", {})["stateFile"] = str(state_path)
        cfg["audit"]["poller"]["maxConcurrentAudits"] = 1
        self.cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")

        buf_res = io.StringIO()
        with contextlib.redirect_stdout(buf_res):
            rc_res = mod.state_mod.main(
                ["reserve", "--config", str(self.cfg_path), "--state", str(state_path), "--pr", "78", "--sha", commit_sha]
            )
        self.assertEqual(rc_res, 0)
        res_data = json.loads(buf_res.getvalue())
        self.assertTrue(res_data["reserved"])
        lease_token = res_data["leaseToken"]

        fake_uat = self.root / "RunUAT.bat"
        fake_uat.write_text("@echo off\n", encoding="utf-8")
        out_dir = self.root / "out-expired-lease"
        real_create_zip = mod.create_release_zip

        def fake_build(uat: Path, project: Path, stage_dir: Path, platform: str, client_cfg: str, ddc: Path | None, on_retry: object = None) -> float:
            win = stage_dir / "Windows"
            win.mkdir(parents=True, exist_ok=True)
            (win / "TheWindsOfMurim.exe").write_bytes(b"MZ-release")
            return 0.05

        def expire_during_zip(*args: object, **kwargs: object) -> None:
            real_create_zip(*args, **kwargs)
            st = json.loads(state_path.read_text(encoding="utf-8"))
            st["prs"]["78"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
            state_path.write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8", newline="\n")

        def _build_release_argv(pr: int, ver: str, tok: str, dest: Path) -> list[str]:
            return [
                "build-and-release",
                "--config",
                str(self.cfg_path),
                "--state",
                str(state_path),
                "--repo",
                str(self.repo),
                "--base",
                "main",
                "--pr",
                str(pr),
                "--commit",
                commit_sha,
                "--version",
                ver,
                "--title",
                "Test PR",
                "--lease-token",
                tok,
                "--output-dir",
                str(dest),
            ]

        with mock.patch.dict("os.environ", {"UE_UAT": str(fake_uat)}):
            with mock.patch.object(mod, "run_ue_build_cook_run", side_effect=fake_build):
                with mock.patch.object(mod, "create_release_zip", side_effect=expire_during_zip):
                    with mock.patch.object(mod, "publish_github_release") as mock_publish:
                        with self.assertRaisesRegex(RuntimeError, "Lease ownership lost"):
                            mod.main(_build_release_argv(78, "0.2.18", lease_token, out_dir))
                        mock_publish.assert_not_called()

        # Expired lease was evicted during the rejected heartbeat
        st_after = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertNotIn("active_lease", st_after["prs"]["78"])

        # Direct unit checks for malformed JSON and nonzero exit from state helper
        with mock.patch.object(mod.state_mod, "main", side_effect=lambda _argv: (print("not-json"), 0)[1]):
            with self.assertRaisesRegex(RuntimeError, "malformed JSON"):
                mod.refresh_lease_heartbeat(self.cfg_path, str(state_path), 78, lease_token)

        with mock.patch.object(mod.state_mod, "main", return_value=2):
            with self.assertRaisesRegex(RuntimeError, "exit code 2"):
                mod.refresh_lease_heartbeat(self.cfg_path, str(state_path), 78, lease_token)

        # Post-publish heartbeat failure MUST NOT misreport an already-published release as failed
        buf_res2 = io.StringIO()
        with contextlib.redirect_stdout(buf_res2):
            self.assertEqual(
                mod.state_mod.main(
                    ["reserve", "--config", str(self.cfg_path), "--state", str(state_path), "--pr", "79", "--sha", commit_sha]
                ),
                0,
            )
        tok79 = json.loads(buf_res2.getvalue())["leaseToken"]

        def publish_then_expire(*args: object, **kwargs: object) -> str:
            st_exp = json.loads(state_path.read_text(encoding="utf-8"))
            st_exp["prs"]["79"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
            state_path.write_text(json.dumps(st_exp, indent=2) + "\n", encoding="utf-8", newline="\n")
            return "https://github.com/zunsxl/the-winds-of-murim/releases/tag/v0.2.18"

        out_dir_post = self.root / "out-post-publish-warn"
        with mock.patch.dict("os.environ", {"UE_UAT": str(fake_uat)}):
            with mock.patch.object(mod, "run_ue_build_cook_run", side_effect=fake_build):
                with mock.patch.object(mod, "publish_github_release", side_effect=publish_then_expire):
                    res_ok = run_cli(_build_release_argv(79, "0.2.18", tok79, out_dir_post))
        self.assertEqual(res_ok["releaseUrl"], "https://github.com/zunsxl/the-winds-of-murim/releases/tag/v0.2.18")
        self.assertIn("Lease ownership lost", res_ok.get("leaseWarning", ""))

        # Post-publish I/O & lock failures (TimeoutError, PermissionError) must ALSO preserve live releaseUrl
        for idx, (exc_cls, exc_msg) in enumerate(
            ((TimeoutError, "state lock timed out"), (PermissionError, "state file locked")),
            start=80,
        ):
            buf_r = io.StringIO()
            with contextlib.redirect_stdout(buf_r):
                self.assertEqual(
                    mod.state_mod.main(
                        ["reserve", "--config", str(self.cfg_path), "--state", str(state_path), "--pr", str(idx), "--sha", commit_sha]
                    ),
                    0,
                )
            tok_i = json.loads(buf_r.getvalue())["leaseToken"]
            pub_state = {"done": False}
            real_hb = mod.refresh_lease_heartbeat

            def _hb_fail_post(*a: object, _cls: type[BaseException] = exc_cls, _msg: str = exc_msg, **kw: object) -> None:
                if pub_state["done"]:
                    raise _cls(_msg)
                real_hb(*a, **kw)  # type: ignore[arg-type]

            tag_ver = "0.2.18"
            out_dir_io = self.root / f"out-post-io-{idx}"

            def _publish_mark(*_a: object, **_kw: object) -> str:
                pub_state["done"] = True
                return f"https://github.com/zunsxl/the-winds-of-murim/releases/tag/v{tag_ver}"

            with mock.patch.dict("os.environ", {"UE_UAT": str(fake_uat)}):
                with mock.patch.object(mod, "run_ue_build_cook_run", side_effect=fake_build):
                    with mock.patch.object(mod, "refresh_lease_heartbeat", side_effect=_hb_fail_post):
                        with mock.patch.object(mod, "publish_github_release", side_effect=_publish_mark):
                            res_io = run_cli(_build_release_argv(idx, tag_ver, tok_i, out_dir_io))
            self.assertEqual(res_io["releaseUrl"], f"https://github.com/zunsxl/the-winds-of-murim/releases/tag/v{tag_ver}")
            self.assertIn(exc_msg, res_io.get("leaseWarning", ""))
            mod.state_mod.main(
                ["clear-active", "--config", str(self.cfg_path), "--state", str(state_path), "--pr", str(idx), "--lease-token", tok_i]
            )


if __name__ == "__main__":
    unittest.main()
