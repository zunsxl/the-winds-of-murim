#!/usr/bin/env python3
"""Unit tests for Phase 2 build/tooling acceleration helpers.

Covers:
- tools/sync_win_mirror.sh (push preserving warm caches, scoped pull, path traversal rejection)
- tools/dcc/build_all_meshes.py (job list, --only filter, SHA-256 fingerprint, parallel workers & --incremental)
- tools/ue_import/run_ue_steps.py (step alias resolution, --diff-base env scoping, in-Unreal chaining)
- tests/playtest/run_playtests.py (safe batch partitioning of PT-01..PT-22 & auto single-script fallback)
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, rel_path: str):
    full_path = REPO_ROOT / rel_path
    parent = str(full_path.parent)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    spec = importlib.util.spec_from_file_location(name, full_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


build_all_meshes = _load_module("phase2_build_all_meshes", "tools/dcc/build_all_meshes.py")
run_ue_steps = _load_module("phase2_run_ue_steps", "tools/ue_import/run_ue_steps.py")
run_playtests = _load_module("phase2_run_playtests", "tests/playtest/run_playtests.py")


class TestSyncWinMirror(unittest.TestCase):
    def test_push_preserves_warm_caches_and_pull_is_scoped(self) -> None:
        sync_sh = REPO_ROOT / "tools" / "sync_win_mirror.sh"
        bash_bin = run_ue_steps._resolve_bash_bin()
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            wt = base / "wt"
            mirror = base / "mirror"
            (wt / "Source").mkdir(parents=True)
            (wt / "Source" / "hello.cpp").write_text("// v1\n", encoding="utf-8")
            (mirror / "Intermediate").mkdir(parents=True)
            (mirror / "Intermediate" / "warm.obj").write_text("cached-obj", encoding="utf-8")
            (mirror / "DerivedDataCache").mkdir(parents=True)
            (mirror / "DerivedDataCache" / "warm.ddc").write_text("cached-ddc", encoding="utf-8")

            push = subprocess.run(
                [bash_bin, str(sync_sh), "push", "--worktree", str(wt), "--mirror", str(mirror)],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(push.returncode, 0, push.stderr)
            self.assertTrue((mirror / "Source" / "hello.cpp").is_file())
            self.assertTrue((mirror / "Intermediate" / "warm.obj").is_file())
            self.assertTrue((mirror / "DerivedDataCache" / "warm.ddc").is_file())

            # Simulate UE5 writing owned output and unowned file in mirror
            (mirror / "Content" / "Core").mkdir(parents=True)
            (mirror / "Content" / "Core" / "M_Test.uasset").write_text("owned", encoding="utf-8")
            (mirror / "Content" / "Other").mkdir(parents=True)
            (mirror / "Content" / "Other" / "Unowned.uasset").write_text("unowned", encoding="utf-8")

            pull = subprocess.run(
                [bash_bin, str(sync_sh), "pull", "--worktree", str(wt), "--mirror", str(mirror), "--paths", "Content/Core"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(pull.returncode, 0, pull.stderr)
            self.assertTrue((wt / "Content" / "Core" / "M_Test.uasset").is_file())
            self.assertFalse((wt / "Content" / "Other" / "Unowned.uasset").exists())

            # Path traversal rejected
            bad = subprocess.run(
                [bash_bin, str(sync_sh), "pull", "--worktree", str(wt), "--mirror", str(mirror), "--paths", "../escape"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 2)

            status = subprocess.run(
                [bash_bin, str(sync_sh), "status", "--worktree", str(wt), "--mirror", str(mirror)],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(status.returncode, 0)
            self.assertIn("warm_intermediate=1", status.stdout)
            self.assertIn("warm_ddc=1", status.stdout)


class TestBuildAllMeshesParallel(unittest.TestCase):
    def test_job_list_filter_and_fingerprint(self) -> None:
        jobs = build_all_meshes.build_job_list(REPO_ROOT, 20260101, False)
        self.assertEqual(len(jobs), 10)
        filtered = build_all_meshes.filter_jobs(jobs, "build_water_meshes,build_rocks")
        self.assertEqual([j.script_path.stem for j in filtered], ["build_water_meshes", "build_rocks"])
        with self.assertRaises(ValueError):
            build_all_meshes.filter_jobs(jobs, "does_not_exist")

        fp1 = build_all_meshes.compute_job_fingerprint(REPO_ROOT, filtered[0])
        fp2 = build_all_meshes.compute_job_fingerprint(REPO_ROOT, filtered[0])
        self.assertEqual(fp1, fp2)
        alt_jobs = build_all_meshes.filter_jobs(build_all_meshes.build_job_list(REPO_ROOT, 20260102, False), "build_water_meshes")
        self.assertNotEqual(fp1, build_all_meshes.compute_job_fingerprint(REPO_ROOT, alt_jobs[0]))


class TestRunUeSteps(unittest.TestCase):
    def test_resolve_aliases_and_diff_scoped_env(self) -> None:
        scripts = run_ue_steps.resolve_step_scripts(REPO_ROOT, "import,materials,assemble")
        self.assertEqual(
            [p.name for p in scripts],
            ["import_all_assets.py", "build_materials_vfx.py", "assemble_home_valley.py"],
        )
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "T"], check=True)
            (repo / "README.md").write_text("init\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "base"], check=True, stdout=subprocess.DEVNULL)
            base_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()

            (repo / "Staging" / "Meshes" / "Rocks").mkdir(parents=True)
            (repo / "Staging" / "Meshes" / "Rocks" / "SM_Rock_01.fbx").write_bytes(b"fbx")
            (repo / "Staging" / "Textures" / "Ground").mkdir(parents=True)
            (repo / "Staging" / "Textures" / "Ground" / "T_Ground_D.png").write_bytes(b"png")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "staged"], check=True, stdout=subprocess.DEVNULL)

            env_map = run_ue_steps.compute_diff_scoped_import_env(repo, base_sha)
            self.assertEqual(env_map.get("MURIM_ONLY_MESHES"), "SM_Rock_01")
            self.assertEqual(env_map.get("MURIM_ONLY_TEXTURES"), "T_Ground_D")

    def test_in_unreal_chaining_stops_on_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "step1.py").write_text("def main():\n    return 0\n", encoding="utf-8")
            (repo / "step2.py").write_text("def main():\n    return 3\n", encoding="utf-8")
            (repo / "step3.py").write_text("def main():\n    raise AssertionError('must not run')\n", encoding="utf-8")

            fake_unreal = types.ModuleType("unreal")
            logs: list[str] = []
            fake_unreal.log = logs.append  # type: ignore[attr-defined]
            fake_unreal.log_error = logs.append  # type: ignore[attr-defined]
            with mock.patch.dict(sys.modules, {"unreal": fake_unreal}):
                rc = run_ue_steps._run_inside_unreal(repo, "step1.py,step2.py,step3.py")
            self.assertEqual(rc, 3)


class TestPlaytestBatchPartitioning(unittest.TestCase):
    def test_partition_real_pt_scripts_reduces_launches(self) -> None:
        scripts = run_playtests.discover_scripts(REPO_ROOT / "tests" / "playtest" / "scripts", None)
        parsed = []
        for sp in scripts:
            valid, data, msg = run_playtests.validate_script_schema(sp)
            self.assertTrue(valid, f"{sp.name}: {msg}")
            parsed.append((sp, data))
        isolated, cap_batch, other_batch = run_playtests.partition_scripts_for_batching(parsed)
        iso_ids = {str(d.get("id")) for _, d in isolated}
        cap_ids = {str(d.get("id")) for _, d in cap_batch}
        other_ids = {str(d.get("id")) for _, d in other_batch}
        self.assertTrue({"PT-01", "PT-02", "PT-03", "PT-11", "PT-12", "PT-13", "PT-18"}.issubset(iso_ids))
        self.assertNotIn("PT-15", iso_ids)
        # §2.5: fixed-60 Hz continuous clip scripts must run isolated rather than inside 30 Hz still-capture batches.
        self.assertTrue(run_playtests.FIXED_60HZ_CLIP_SCRIPT_IDS.issubset(iso_ids))
        self.assertTrue({"PT-05", "PT-08", "PT-17", "PT-19", "PT-22", "PT-23", "PT-24", "PT-27", "PT-28"}.issubset(cap_ids))
        self.assertTrue({"PT-04", "PT-14", "PT-20", "PT-29"}.issubset(other_ids))
        self.assertEqual(len(isolated) + len(cap_batch) + len(other_batch), len(parsed))
        # Non-60Hz isolated scripts remain tightly bounded (<= 8) and batching collapses >= 18 scripts into 2 runs,
        # cutting total process launches by at least 50% compared to 1-per-script execution.
        non_60hz_isolated = iso_ids - run_playtests.FIXED_60HZ_CLIP_SCRIPT_IDS
        self.assertLessEqual(len(non_60hz_isolated), 8)
        self.assertGreaterEqual(len(cap_batch) + len(other_batch), 18)
        total_launches = len(isolated) + (1 if cap_batch else 0) + (1 if other_batch else 0)
        self.assertLessEqual(total_launches, len(parsed) // 2)

    def test_batch_fallback_on_nonzero_process_exit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            caps = root / "caps"
            caps.mkdir()
            s1 = root / "PT-03.json"
            s2 = root / "PT-08.json"
            d1 = {"id": "PT-03", "kind": "Capture", "resolution": [1920, 1080], "steps": [], "evidence": []}
            d2 = {"id": "PT-08", "kind": "Capture", "resolution": [1920, 1080], "steps": [], "evidence": []}
            s1.write_text(json.dumps(d1), encoding="utf-8")
            s2.write_text(json.dumps(d2), encoding="utf-8")
            with (
                mock.patch.object(run_playtests, "_run_ue_process_with_heartbeat", return_value=1) as batch_mock,
                mock.patch.object(run_playtests, "run_single_playtest", return_value=(True, "FALLBACK_PASS")) as fallback_mock,
            ):
                res = run_playtests.run_playtest_batch(
                    root / "FakeGame.exe",
                    [(s1, d1), (s2, d2)],
                    "test_cap",
                    True,
                    caps,
                    root / "baselines",
                    candidate_mode=True,
                )
            batch_mock.assert_called_once()
            self.assertCountEqual([call.args[1] for call in fallback_mock.call_args_list], [s1, s2])
            self.assertEqual(res["PT-03"], (True, "FALLBACK_PASS"))
            self.assertEqual(res["PT-08"], (True, "FALLBACK_PASS"))


if __name__ == "__main__":
    unittest.main()
