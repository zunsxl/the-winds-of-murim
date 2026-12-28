#!/usr/bin/env python3
"""Focused pure-Python coverage tests for tools/dcc host modules:
- tools/dcc/dcc_env.py
- tools/dcc/build_all_meshes.py
- tools/dcc/shuangjin_street_levels.py
"""

from __future__ import annotations

import contextlib
import io
import json
import math
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

DCC_DIR = Path(__file__).resolve().parent
REPO_ROOT = DCC_DIR.parents[1]
if str(DCC_DIR) not in sys.path:
    sys.path.insert(0, str(DCC_DIR))

import build_all_meshes as bam  # noqa: E402
import dcc_env  # noqa: E402
import shuangjin_street_levels as ssl  # noqa: E402


def _make_fake_dcc_repo(root: Path) -> Path:
    """Create a minimal temporary repo layout for build_all_meshes tests."""
    dcc = root / "tools" / "dcc"
    dcc.mkdir(parents=True)
    for name in ("common_fbx.py", "dcc_common.py", "dcc_env.py", "build_aquatic_flora.py", "build_pine_trees.py"):
        (dcc / name).write_text(f"# {name}\n", encoding="utf-8")
    (root / "tools" / "terrain_spline.py").write_text("# spline\n", encoding="utf-8")
    blender_stub = root / "blender.exe"
    blender_stub.write_text("stub", encoding="utf-8")
    return blender_stub


def _fake_transform_cm(offset, center, yaw_deg):
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    ox, oy, oz = offset
    return (center[0] + ox * c - oy * s, center[1] + ox * s + oy * c, center[2] + oz)


class TestDccEnv(unittest.TestCase):
    def test_load_env_local_primary_sibling_and_missing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            repo = base / "worktree"
            repo.mkdir()
            self.assertEqual(dcc_env.load_env_local(repo), {})

            sibling = base / "the-winds-of-murim"
            sibling.mkdir()
            (sibling / ".env.local").write_text(
                "# comment\n\nMALFORMED_LINE\nBLENDER_BIN = \"C:/Blender/blender.exe\"\nSINGLE='ok'\n",
                encoding="utf-8",
            )
            sib_env = dcc_env.load_env_local(repo)
            self.assertEqual(sib_env["BLENDER_BIN"], "C:/Blender/blender.exe")
            self.assertEqual(sib_env["SINGLE"], "ok")

            (repo / ".env.local").write_text("BLENDER_BIN=/usr/bin/blender\n", encoding="utf-8")
            self.assertEqual(dcc_env.load_env_local(repo), {"BLENDER_BIN": "/usr/bin/blender"})

    def test_to_tool_path_native_and_wsl(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "mesh.fbx"
            self.assertEqual(dcc_env.to_tool_path(p, is_windows_exe=False), str(p.resolve()))
            with mock.patch.object(dcc_env.shutil, "which", return_value=None):
                self.assertEqual(dcc_env.to_tool_path(p, is_windows_exe=True), str(p.resolve()))
            with (
                mock.patch.object(dcc_env.shutil, "which", return_value="/usr/bin/wslpath"),
                mock.patch.object(dcc_env.subprocess, "check_output", return_value="C:\\work\\mesh.fbx\n") as co,
            ):
                self.assertEqual(dcc_env.to_tool_path(p, is_windows_exe=True), "C:\\work\\mesh.fbx")
                co.assert_called_once()


class TestBuildAllMeshes(unittest.TestCase):
    def test_fingerprint_cache_and_filter_helpers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            repo = base / "repo"
            _make_fake_dcc_repo(repo)
            raw_dir = repo / "ArtSource" / "Raw3D" / "Rocks"
            raw_dir.mkdir(parents=True)
            (raw_dir / "rock_a.obj").write_text("v 0 0 0\n", encoding="utf-8")
            ext_file = base / "external.dat"
            ext_file.write_bytes(b"ext-bytes")

            script = repo / "tools" / "dcc" / "build_aquatic_flora.py"
            job = bam.DccJob(
                script_path=script,
                extra_args=("--seed", "7"),
                input_paths=(raw_dir, script, ext_file),
                output_dir=repo / "Staging" / "Meshes" / "Aquatic",
                seed=7,
            )
            fp1 = bam.compute_job_fingerprint(repo, job)
            (raw_dir / "rock_a.obj").write_text("v 1 2 3\n", encoding="utf-8")
            fp2 = bam.compute_job_fingerprint(repo, job)
            self.assertNotEqual(fp1, fp2)

            cache_path = repo / "Saved" / "Logs" / "dcc_cache.json"
            self.assertEqual(bam._load_cache(cache_path), {})
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text("{broken", encoding="utf-8")
            self.assertEqual(bam._load_cache(cache_path), {})
            cache_path.write_text("[1, 2]", encoding="utf-8")
            self.assertEqual(bam._load_cache(cache_path), {})

            bam._save_cache(cache_path, {"job_a": {"fingerprint": fp2, "outputs": ["out/a.fbx"]}})
            loaded = bam._load_cache(cache_path)
            self.assertEqual(loaded["job_a"]["fingerprint"], fp2)

            self.assertFalse(bam._cached_outputs_present({"outputs": []}, repo))
            self.assertFalse(bam._cached_outputs_present({"outputs": "not-a-list"}, repo))
            self.assertFalse(bam._cached_outputs_present(loaded["job_a"], repo))
            (repo / "out").mkdir()
            (repo / "out" / "a.fbx").write_bytes(b"fbx")
            self.assertTrue(bam._cached_outputs_present(loaded["job_a"], repo))

            jobs = bam.build_job_list(repo, 20260101, False)
            self.assertEqual(len(bam.filter_jobs(jobs, "")), 10)
            sub = bam.filter_jobs(jobs, "build_aquatic_flora.py, build_pine_trees")
            self.assertEqual([j.script_path.stem for j in sub], ["build_pine_trees", "build_aquatic_flora"])
            with self.assertRaises(ValueError):
                bam.filter_jobs(jobs, "unknown_script")

    def test_run_blender_script_and_default_workers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            job = bam.DccJob(repo / "s.py", ("--seed", "1"), (), repo, 1)
            ok = mock.Mock(returncode=0, stdout="noise\n[ART-001] done\n[ART-002] ok\n", stderr="")
            with mock.patch.object(bam.subprocess, "run", return_value=ok):
                name, lines = bam.run_blender_script("blender", job, False)
            self.assertEqual(name, "s.py")
            self.assertEqual(lines, ["[ART-001] done", "[ART-002] ok"])

            bad = mock.Mock(returncode=1, stdout="out", stderr="err")
            with mock.patch.object(bam.subprocess, "run", return_value=bad):
                with self.assertRaisesRegex(RuntimeError, "Blender script failed"):
                    bam.run_blender_script("blender", job, False)

            clean_path = [p for p in sys.path if Path(p).resolve() != REPO_ROOT.resolve()]
            with mock.patch.object(sys, "path", clean_path):
                workers = bam._default_workers(REPO_ROOT)
            self.assertGreaterEqual(workers, 1)

    def test_main_missing_blender_incremental_and_parallel(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            blender_stub = _make_fake_dcc_repo(repo)
            fake_file = str(repo / "tools" / "dcc" / "build_all_meshes.py")

            with (
                mock.patch.object(bam, "__file__", fake_file),
                mock.patch.dict("os.environ", {"BLENDER_BIN": ""}, clear=False),
                mock.patch.object(bam, "_default_workers", return_value=2),
                contextlib.redirect_stderr(io.StringIO()) as err,
            ):
                self.assertEqual(bam.main(["--only", "build_aquatic_flora"]), 2)
            self.assertIn("BLENDER_BIN not found", err.getvalue())

            def _fake_run(_bin: str, job: bam.DccJob, _is_win: bool):
                out_fbx = job.output_dir / f"{job.script_path.stem}.fbx"
                out_fbx.write_bytes(b"fbx")
                return job.script_path.name, [f"[ART-TEST] {job.script_path.stem}"]

            env = {"BLENDER_BIN": str(blender_stub)}
            with (
                mock.patch.object(bam, "__file__", fake_file),
                mock.patch.dict("os.environ", env, clear=False),
                mock.patch.object(bam, "_default_workers", return_value=2),
                mock.patch.object(bam, "run_blender_script", side_effect=_fake_run) as run_mock,
                contextlib.redirect_stdout(io.StringIO()) as out1,
            ):
                self.assertEqual(bam.main(["--only", "build_aquatic_flora", "--incremental", "--workers", "1"]), 0)
            self.assertEqual(run_mock.call_count, 1)
            self.assertIn("[ART-TEST] build_aquatic_flora", out1.getvalue())
            self.assertIn("ran=1, skipped=0", out1.getvalue())

            with (
                mock.patch.object(bam, "__file__", fake_file),
                mock.patch.dict("os.environ", env, clear=False),
                mock.patch.object(bam, "_default_workers", return_value=2),
                mock.patch.object(bam, "run_blender_script", side_effect=_fake_run) as run_mock2,
                contextlib.redirect_stdout(io.StringIO()) as out2,
            ):
                self.assertEqual(bam.main(["--only", "build_aquatic_flora", "--incremental"]), 0)
            self.assertEqual(run_mock2.call_count, 0)
            self.assertIn("ran=0, skipped=1", out2.getvalue())

            with (
                mock.patch.object(bam, "__file__", fake_file),
                mock.patch.dict("os.environ", env, clear=False),
                mock.patch.object(bam, "_default_workers", return_value=2),
                mock.patch.object(bam, "run_blender_script", side_effect=_fake_run) as run_mock3,
                contextlib.redirect_stdout(io.StringIO()) as out3,
            ):
                self.assertEqual(bam.main(["--only", "build_aquatic_flora,build_pine_trees", "--workers", "2"]), 0)
            self.assertEqual(run_mock3.call_count, 2)
            self.assertIn("ran=2, skipped=0", out3.getvalue())


class TestShuangjinStreetLevels(unittest.TestCase):
    def test_warehouse_approach_and_levels(self) -> None:
        self.assertEqual(ssl.warehouse_approach(2450), 362.0)
        self.assertEqual(ssl.warehouse_approach(2250), 362.0)
        self.assertAlmostEqual(ssl.warehouse_approach(2950), 362.0 + 0.065 * 300.0)

        self.assertEqual(ssl.levels("SCN_D1_03", 2, 100), (192, 192))
        self.assertEqual(ssl.levels("UNKNOWN_KEY", 3, 555), (555, 555, 555))
        self.assertEqual(ssl.levels("STL_D2_042", 2, 100), (283, 269))
        self.assertEqual(ssl.levels("STL_D2_042", 4, 300, allow_wave2_fallback=True), (300, 300, 300, 300))
        self.assertEqual(ssl.levels("STL_D2_042", 2, 100, override=410), (410, 410))
        self.assertEqual(ssl.levels("STL_D2_042", 2, 100, override=(400, 405)), (400, 405))

        with self.assertRaisesRegex(ValueError, "protected route"):
            ssl.levels("STL_D1_001", 1, 100, override=200)
        with self.assertRaisesRegex(ValueError, "resurvey"):
            ssl.levels("STL_D2_042", 5, 100, allow_wave2_fallback=False)
        with self.assertRaisesRegex(ValueError, "resurvey"):
            ssl.levels("STL_D4_011", 5, 100, allow_wave2_fallback=True)

    def test_seat_pitch_ground_children_stock_steam_and_canopy(self) -> None:
        fake_sj = types.ModuleType("shuangjin_common")
        fake_sj.transform_cm = _fake_transform_cm  # type: ignore[attr-defined]
        catalog = {
            "SM_Trade_Freight_02": {"spanCm": [120.0, 80.0, 240.0]},
            "SM_Child_Prop": {"spanCm": [40.0, 40.0, 50.0]},
            "SM_Trade_Goods_20": {"spanCm": [60.0, 50.0, 70.0]},
            "SM_Plain": {"spanCm": [50.0, 50.0, 80.0]},
        }
        row = {
            "hubId": "HUB_D6_01",
            "centerCm": [1000.0, 2000.0, 2200.0],
            "yawDeg": 0.0,
            "workYawDeg": 90.0,
            "workAnchorCm": [1000.0, 2000.0, 2200.0],
            "steamSource": True,
            "items": [
                {"id": "SCN_D6_11_Item_1", "supportId": "Ground", "variant": "SM_Plain", "offsetCm": [10.0, 20.0, 0.0]},
                {"id": "UNSURVEYED_GROUND", "supportId": "Ground", "variant": "SM_Plain", "offsetCm": [0.0, 0.0, 0.0]},
                {"id": "CHILD_ON_PRIMARY", "supportId": "SCN_D6_11_Item_1", "variant": "SM_Child_Prop", "offsetCm": [5.0, 5.0, 0.0]},
                {"id": "ORPHAN_CHILD", "supportId": "MISSING_PARENT", "variant": "SM_Child_Prop", "offsetCm": [1.0, 2.0, 3.0]},
            ],
            "backStock": [
                {"id": "STL_D4_029_Stock_Item_0", "supportId": "Ground", "variant": "SM_Plain", "locationCm": [500.0, 600.0, 0.0]},
            ],
        }
        with mock.patch.dict(sys.modules, {"shuangjin_common": fake_sj}):
            ssl.seat_pitch(row, catalog)

        primary = row["items"][0]
        self.assertEqual(primary["variant"], "SM_Trade_Freight_02")
        self.assertEqual(primary["offsetCm"][0], 22.0)
        self.assertEqual(primary["offsetCm"][1], 14.0)
        self.assertAlmostEqual(primary["offsetCm"][2], 2288.932 - 2200.0)
        self.assertAlmostEqual(row["workAnchorCm"][2], 2288.932)

        child = row["items"][2]
        self.assertEqual(child["offsetCm"][0], 17.0)
        self.assertAlmostEqual(child["offsetCm"][2], primary["offsetCm"][2] + 240.0)
        self.assertEqual(row["items"][3]["offsetCm"], [1.0, 2.0, 3.0])

        stock = row["backStock"][0]
        self.assertEqual(stock["variant"], "SM_Trade_Goods_20")
        self.assertAlmostEqual(stock["locationCm"][2], 764.3934)
        self.assertIn("steamSourceCm", row)
        self.assertIn("resolvedCanopyBoxCm", row)
        self.assertEqual(len(row["resolvedCanopyBoxCm"]), 6)

        small_row = {
            "hubId": "HUB_D1_01",
            "centerCm": [0.0, 0.0, 100.0],
            "yawDeg": 0.0,
            "workYawDeg": 0.0,
            "workAnchorCm": [0.0, 0.0, 100.0],
            "steamSource": False,
            "items": [
                {"id": "STL_D1_020_Item_0", "supportId": "Ground", "variant": "SM_Plain", "offsetCm": [0.0, 0.0, 0.0]},
            ],
        }
        with mock.patch.dict(sys.modules, {"shuangjin_common": fake_sj}):
            ssl.seat_pitch(small_row, catalog)
        self.assertNotIn("steamSourceCm", small_row)
        self.assertNotIn("resolvedCanopyBoxCm", small_row)


if __name__ == "__main__":
    unittest.main()
