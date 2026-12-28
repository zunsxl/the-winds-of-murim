#!/usr/bin/env python3
"""Focused fast, zero-LFS coverage tests for:
- tools/terrain_spline.py
- tools/terrain/generate_home_valley.py
- tools/terrain/generate_shuangjin_terrain.py
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
TERRAIN_DIR = Path(__file__).resolve().parent
TOOLS_DIR = REPO_ROOT / "tools"
for _p in (TOOLS_DIR, TERRAIN_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import generate_home_valley as ghv  # noqa: E402
import generate_shuangjin_terrain as gst  # noqa: E402
import terrain_spline as ts  # noqa: E402


def _fast_png_save(orig_save):
    def _wrapped(self, fp, format=None, **params):
        params.setdefault("compress_level", 0)
        return orig_save(self, fp, format=format, **params)

    return _wrapped


def _synthetic_hv_configs(tdp: Path) -> tuple[Path, Path, dict]:
    vars_cfg = json.loads((REPO_ROOT / "ArtSource/Terrain/HomeValley.vars.json").read_text(encoding="utf-8"))
    vars_cfg["streamWaypointsMeters"] = [
        [28.0, 14.0, 13.0, 3.2],
        [18.0, -8.0, 9.5, 4.0],
        [6.0, 14.0, 6.2, 4.8],
        [-4.0, -8.0, 4.2, 5.6],
        [-15.0, 0.0, 4.0, 7.2],
        [-27.0, 11.0, 3.1, 6.0],
        [-40.0, -5.0, 2.0, 6.5],
    ]
    vars_cfg["springheadGrottoMeters"] = {
        "centerX": 28.0,
        "centerY": 14.0,
        "waterSurfaceZ": 13.0,
        "upstreamSemiAxisM": 5.0,
        "lateralExtraM": 2.0,
        "outerPocketRadiusM": 7.0,
        "zeroMaskCutoffXM": 40.0,
    }
    vars_cfg["naturalPoolMeters"] = {
        "centerX": -15.0,
        "centerY": 0.0,
        "waterSurfaceZ": 4.0,
        "bedDepth": 2.75,
        "radiusX": 11.0,
        "radiusY": 10.0,
        "rotationDeg": -22.0,
        "meanRadiusM": 38.0,
        "confluenceSminRadiusM": 7.0,
        "levelRadiusMax": 1.25,
    }
    vars_cfg["erosion"].update(
        {
            "multiGridLevels": [12, 16, 20, 2521],
            "lagrangianDropletsByLevel": [20, 20, 20, 20],
            "totalLagrangianDroplets": 80,
            "dropletBatchSize": 20,
            "dropletMaxStepsByLevel": [12, 12, 12, 12],
            "streamPowerStepsByLevel": [1, 1, 1, 1],
            "thermalIterationsByLevel": [2, 2, 2, 2],
        }
    )
    vars_cfg.pop("clearingPads", None)
    bounds_cfg = json.loads((REPO_ROOT / "Content/Data/ValleyBounds.json").read_text(encoding="utf-8"))
    bounds_cfg["landscapeHalfExtentCm"] = 4800.0
    vp = tdp / "HomeValley.vars.json"
    bp = tdp / "ValleyBounds.json"
    vp.write_text(json.dumps(vars_cfg), encoding="utf-8")
    bp.write_text(json.dumps(bounds_cfg), encoding="utf-8")
    return vp, bp, vars_cfg


def _build_mini_shuangjin_city(real_city: dict) -> dict:
    lot_ids = {
        "BLD_D2_102", "BLD_D3_059", "BLD_D3_060", "BLD_D4_065",
        "BLD_D5_032", "BLD_D5_057", "BLD_D5_093", "BLD_D2_082",
        "BLD_D2_085", "BLD_D6_034", "BLD_D6_037", "OA_D1_01",
    }
    link_ids = {
        "HUB_D1_01", "HUB_D5_02", "LNK_D5_MidTerraceHutong", "LNK_D5_NorthCrestCross",
        "LNK_D5_OverheadToHome", "LNK_D2_WarehouseFreightLane", "LNK_D1_KeelLane",
        "LNK_D1_CentralFreightAlley",
    }
    links = [r for r in real_city["Links"] if r["kind"] == "canal" or r["id"] in link_ids]
    for pred in (
        lambda r: r["kind"] == "bridge",
        lambda r: r["kind"] == "landing",
        lambda r: r["kind"] == "air",
        lambda r: r["kind"] == "gallery" and r["design"].startswith("SM_Port_"),
        lambda r: r["kind"] == "stair" and r["design"] == "None",
    ):
        for r in real_city["Links"]:
            if pred(r) and r not in links:
                links.append(r)
                break
    conn_ids = {
        "CONN_D5_082", "CONN_D5_118", "CONN_D5_084",
        "CONN_D3_109", "CONN_D3_110", "CONN_D2_061", "CONN_D5_071",
    }
    conns = [r for r in real_city["Connectives"] if r["id"] in conn_ids]
    for r in real_city["Connectives"]:
        if r["treePitBoundsCm"] and r not in conns:
            conns.append(r)
            break
    cover = [r for r in real_city["Cover"] if r["id"] == "COV_CONN_D2_022"][:1] + real_city["Cover"][:1]
    in_view_berths = [r for r in real_city["Berths"] if -11500 < r["centerCm"][1] < 15500][:1]
    return {
        **real_city,
        "Lots": [r for r in real_city["Lots"] if r["id"] in lot_ids],
        "Links": links,
        "Connectives": conns,
        "Stalls": [r for r in real_city["Stalls"] if r["id"] in ("STL_D5_002", "STL_D5_015", "STL_D2_085", "STL_D1_001")],
        "Scenes": [r for r in real_city["Scenes"] if r["id"] in ("SCN_D5_05", "SCN_D5_25", "SCN_D2_033", "SCN_D1_01")],
        "Cover": cover,
        "Berths": in_view_berths or real_city["Berths"][:1],
    }


class TestTerrainSplineEdgeCoverage(unittest.TestCase):
    def test_smoothstep_pchip_and_sinuosity_edges(self) -> None:
        self.assertEqual(ts.smoothstep(2.0, 2.0, 1.9), 0.0)
        self.assertEqual(ts.smoothstep(2.0, 2.0, 2.0), 1.0)
        self.assertGreater(ts.springhead_pocket_norm_radius(580.0, 475.0), 0.0)
        self.assertNotEqual(ts.shoreline_width_modulation(10.0, seed=123), ts.shoreline_width_modulation(10.0))

        with self.assertRaises(ValueError):
            ts.pchip_monotone_z([0.0, 1.0], [1.0], [0.5])
        self.assertEqual(ts.pchip_monotone_z([], [], [0.0]), [])
        self.assertEqual(ts.pchip_monotone_z([0.0], [4.5], [1.0, 2.0]), [4.5, 4.5])
        with self.assertRaises(ValueError):
            ts.pchip_monotone_z([0.0, 0.0], [1.0, 2.0], [0.0])
        self.assertAlmostEqual(ts.pchip_monotone_z([0.0, 10.0], [10.0, 0.0], [5.0])[0], 5.0)

        # Endpoint slopes: zero m0, sign reversal, and 3*|m0| clamp
        self.assertEqual(ts.pchip_monotone_z([0.0, 1.0, 2.0], [5.0, 5.0, 1.0], [0.5])[0], 5.0)
        sign_rev = ts.pchip_monotone_z([0.0, 1.0, 2.0], [0.0, 1.0, 10.0], [0.25])[0]
        self.assertGreaterEqual(sign_rev, 0.0)
        clamped = ts.pchip_monotone_z([0.0, 1.0, 2.0], [0.0, 1.0, -20.0], [0.25])[0]
        self.assertGreater(clamped, 0.0)

        self.assertEqual(ts.compute_sinuosity_index([(0.0, 0.0)]), 1.0)
        self.assertEqual(ts.compute_sinuosity_index([(0.0, 0.0), (5.0, 0.0), (0.0, 0.0)]), 1.0)

    def test_catmull_rom_channel_curvature_and_smin_edges(self) -> None:
        self.assertEqual(ts.catmull_rom_samples([]), [])
        self.assertEqual(ts.catmull_rom_samples([(1, 2, 3, 4)]), [(1.0, 2.0, 3.0, 4.0)])

        far_pts = [(500.0, -500.0, 20.0, 4.0), (400.0, -500.0, 10.0, 5.0)]
        raw_z = ts.catmull_rom_samples(far_pts, samples_per_seg=4, monotone_z=False)
        self.assertEqual(len(raw_z), 5)
        no_pool = ts.catmull_rom_samples(far_pts, samples_per_seg=4, monotone_z=True)
        self.assertAlmostEqual(no_pool[0][2], 20.0)

        # Ascending spline crossing Natural Pool exercises non-descending pool leveling return
        asc_pool = [(-340.0, 210.0, 4.0, 12.0), (-200.0, 210.0, 15.0, 10.0)]
        leveled = ts.catmull_rom_samples(asc_pool, samples_per_seg=4, monotone_z=True)
        self.assertAlmostEqual(leveled[0][2], 4.0)

        self.assertEqual(ts.evaluate_perturbed_channel([]), [])
        degen = ts.evaluate_perturbed_channel([(0.0, 0.0, 5.0, 2.0), (0.0, 0.0, 5.0, 2.0)], samples_per_seg=2)
        self.assertEqual((degen[0]["tx"], degen[0]["ty"]), (-1.0, 0.0))

        for bad_thresh in (0.0, -0.1, float("nan")):
            with self.assertRaises(ValueError):
                ts.classify_bank_curvature_frames([], kappa_cut_thresh=bad_thresh)

        self.assertEqual(ts.poly_smin(2.0, 5.0, k_smin=0.0), 2.0)
        self.assertEqual(ts.poly_smin(7.0, 5.0, k_smin=0.0), 5.0)
        self.assertEqual(ts.poly_smin_with_blend(2.0, 5.0, k_smin=0.0), (2.0, 0.0))
        self.assertEqual(ts.poly_smin_with_blend(7.0, 5.0, k_smin=0.0), (5.0, 1.0))


class TestHomeValleyCoverage(unittest.TestCase):
    def test_primitives_dinf_droplets_and_fft(self) -> None:
        c = np.linspace(-30.0, 30.0, 32, dtype=np.float32)
        wy, wx = np.meshgrid(c, c, indexing="ij")
        no_warp = ghv.simplex_ridged_multifractal_2d(wx, wy, [(20.0, 1.0)], seed=7, warp_amp_m=0.0)
        self.assertEqual(no_warp.shape, (32, 32))
        same = ghv._upsample_grid(no_warp, 32)
        np.testing.assert_array_equal(same, no_warp)
        unchanged = ghv.apply_nonperiodic_karst_bedding(no_warp, np.ones_like(no_warp), no_warp, 0.0)
        self.assertIs(unchanged, no_warp)

        # D-inf without conditioning + early-exit conditioning + evaporation-dead droplets
        ramp = (wy + wx).astype(np.float32) * 0.6 + 20.0
        area, slope, dx, dy, path = ghv.compute_dinf_flow(ramp, cell_size_m=2.0, sink_mask=None, condition_iters=0)
        self.assertGreater(float(area.max()), 4.0)
        self.assertEqual(dx.shape, ramp.shape)
        self.assertEqual(dy.shape, ramp.shape)
        self.assertGreater(float(path.max()), 0.0)
        cond = ghv.condition_depressions_for_routing(ramp, np.zeros(ramp.shape, dtype=bool), max_iters=25)
        self.assertEqual(cond.shape, ramp.shape)

        # Flat interior stalls droplets; steep slope + high evaporation hits evap_dead branch
        flat = np.full((16, 16), 20.0, dtype=np.float32)
        ghv.apply_lagrangian_droplet_erosion(
            flat, np.zeros_like(flat), 2.0, 10, 4, 10, {"dropletEvaporation": 0.5}, np.random.default_rng(1)
        )
        ghv.apply_lagrangian_droplet_erosion(
            ramp, np.zeros_like(ramp), 2.0, 30, 8, 15, {"dropletEvaporation": 0.8}, np.random.default_rng(2)
        )

        # pad_metrics empty pad error
        pads = ghv.clearing_pads()
        with self.assertRaisesRegex(ValueError, "Empty protected pad"):
            list(ghv.pad_metrics(pads, np.array([1015]), np.array([1010]), np.array([9.2]), np.array([1.0]), np.array([30.0])))

        # compute_steep_slope_fft_ratio: tile_count == 0 and tile_count > 0
        flat_128 = np.zeros((128, 128), dtype=np.float32)
        ratio0, wl0, _ = ghv.compute_steep_slope_fft_ratio(flat_128, flat_128, 1.0)
        self.assertEqual((ratio0, wl0), (1.0, 10.0))

        yy, xx = np.mgrid[0:128, 0:128].astype(np.float32)
        steep_h = xx * 0.85 + 0.35 * np.sin(xx * 0.6) + 0.2 * np.cos(yy * 0.4)
        steep_s = np.full((128, 128), 40.0, dtype=np.float32)
        ratio1, wl1, spec1 = ghv.compute_steep_slope_fft_ratio(steep_h, steep_s, 1.0)
        self.assertGreater(ratio1, 0.0)
        self.assertTrue(6.0 <= wl1 <= 14.0)
        self.assertEqual(len(spec1[0]), len(spec1[1]))

    def test_generate_home_valley_end_to_end_downscaled(self) -> None:
        real_linspace = np.linspace
        real_upsample = ghv._upsample_grid
        real_frombuffer = ghv.Image.frombuffer
        real_flowmap = ghv.generate_stream_flowmap

        def _small_linspace(start, stop, num=50, *args, **kwargs):
            return real_linspace(start, stop, 97 if num == 2521 else num, *args, **kwargs)

        def _small_upsample(arr, target_res, order=3):
            return real_upsample(arr, 97 if target_res == 2521 else target_res, order=order)

        def _small_frombuffer(mode, size, data, *args, **kwargs):
            if size == (2521, 2521) and len(data) == 97 * 97 * 2:
                size = (97, 97)
            return real_frombuffer(mode, size, data, *args, **kwargs)

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            vp, bp, _ = _synthetic_hv_configs(tdp)
            out_dir = tdp / "out"
            prev_path = tdp / "prev" / "preview.png"
            with (
                warnings.catch_warnings(),
                mock.patch.object(ghv.np, "linspace", side_effect=_small_linspace),
                mock.patch.object(ghv, "_upsample_grid", side_effect=_small_upsample),
                mock.patch.object(ghv.Image, "frombuffer", side_effect=_small_frombuffer),
                mock.patch.object(ghv, "generate_stream_flowmap", side_effect=lambda *a, **kw: real_flowmap(*a, **{**kw, "size": 48})),
                mock.patch.object(ghv, "render_phase_e") as pe_mock,
                mock.patch.object(ghv, "render_diagnostic_preview") as dp_mock,
                mock.patch.object(Image.Image, "save", _fast_png_save(Image.Image.save)),
            ):
                warnings.simplefilter("ignore", RuntimeWarning)
                stats = ghv.generate_home_valley(vp, bp, out_dir, preview_out=prev_path)
            self.assertEqual(stats["pchip_uphill_segments"], 0)
            self.assertEqual(stats["terrain_water_intersections"], 0)
            self.assertGreaterEqual(stats["natural_pool_center_depth_cm"], 240.0)
            pe_mock.assert_called_once()
            dp_mock.assert_called_once()
            for fname in ghv.TERRAIN_REQUIRED_FILES:
                self.assertTrue((out_dir / fname).is_file(), fname)
            self.assertTrue((out_dir / "T_Water_FlowMap.png").is_file())

    def test_preview_renderers_gaea_and_cli(self) -> None:
        shape_e = (1450, 1416)
        h_e = np.full(shape_e, 10.0, dtype=np.float32)
        slp_e = np.full(shape_e, 2.0, dtype=np.float32)
        dw_e = np.full(shape_e, 30.0, dtype=np.float32)
        dw_e[1350:1390, 1170:1210] = -1.0
        turf_e = np.zeros(shape_e, dtype=np.float32)
        pads = ghv.clearing_pads()
        pad_pts = ((1015, 1010, 9.2), (1445, 995, 8.4), (925, 1410, 51.5), (905, 1410, 79.5))
        for r, c, elev in pad_pts:
            turf_e[r, c] = 1.0
            h_e[r, c] = elev
        masks_u8 = np.zeros((5, *shape_e), dtype=np.uint8)
        masks_u8[2] = 64
        masks_u8[4, 1340:1400, 1160:1220] = 200
        above = np.full(shape_e, 0.5, dtype=np.float32)
        above[1350:1370, 1170:1190] = -0.5
        frames = [
            {"x": -100.0, "y": 100.0, "rx": 0.0, "ry": 1.0, "w_left": 5.0, "w_right": 5.0, "cut_side": 1},
            {"x": -90.0, "y": 100.0, "rx": 0.0, "ry": 1.0, "w_left": 5.0, "w_right": 5.0, "cut_side": -1},
            {"x": -80.0, "y": 100.0, "rx": 0.0, "ry": 1.0, "w_left": 5.0, "w_right": 5.0, "cut_side": 0},
        ]
        shape_d = (1672, 1122)
        h_d = np.full(shape_d, 10.0, dtype=np.float32)
        slp_d = np.full(shape_d, 2.0, dtype=np.float32)
        dw_d = np.full(shape_d, 30.0, dtype=np.float32)
        dw_d[1350:1450, 800:900] = -1.0
        turf_d = np.zeros(shape_d, dtype=np.float32)
        turf_d[1300:1340, 750:790] = 1.0
        stats = {
            "sinuosity_index_full": 1.25, "sinuosity_index_upper_to_pool": 1.22,
            "natural_pool_center_depth_cm": 250.0, "terrain_water_intersections": 0,
            "stream_center_depth_fullspan_min_cm": 190.0, "stream_center_depth_fullspan_max_cm": 225.0,
            "inner_point_bar_depth_p10_p90_m": [0.2, 0.5], "dendritic_ravine_max_length_m": 310.0,
            "talus_coverage_pct": 12.0, "clearing_turf_coverage_pct": 14.0,
            "clearing_mean_slope_deg": 2.1, "clearing_p95_slope_deg": 4.2,
            "clearing_min_d_water_m": 18.5, "gully_relief_std_m": 0.5, "gully_relief_p95_m": 1.4,
            "steep_slope_fft_6_14m_ratio": 1.3, "upstream_streambed_mask_max_gt602m": 0,
            "pchip_uphill_segments": 0, "village_clearing_mean_m": 9.2,
            "east_poolside_meadow_mean_m": 8.4, "lower_bench_mean_m": 51.5,
            "upper_bench_mean_m": 79.5, "height_min_m": -2.0, "height_max_m": 220.0,
        }
        orig_resize = Image.Image.resize

        def _fast_resize(self, size, resample=None, *args, **kwargs):
            return orig_resize(self, size, resample=Image.Resampling.NEAREST)

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            p_e = tdp / "phaseE.png"
            p_diag = tdp / "diag.png"
            w_norm = np.full((5, *shape_d), 0.2, dtype=np.float32)
            with (
                mock.patch.object(Image.Image, "save", _fast_png_save(Image.Image.save)),
                mock.patch.object(Image.Image, "resize", _fast_resize),
            ):
                ghv.render_phase_e(p_e, h_e, slp_e, dw_e, masks_u8, turf_e, pads, frames, above)
                ghv.render_diagnostic_preview(
                    p_diag, h_d, slp_d, h_d, h_d, h_d + 1.0, dw_d, np.full(shape_d, 5.0, dtype=np.float32),
                    np.full(shape_d, 2.0, dtype=np.float32), dw_d, dw_d, dw_d, {}, (np.array([8.0]), np.array([1.0])),
                    stats, w_norm=w_norm, clearing_turf_mask=turf_d, flow_mask=turf_d, cavity_mask=turf_d, talus_mask=turf_d,
                )
            self.assertTrue(p_e.is_file() and p_diag.is_file())

            # maybe_run_gaea_swarm branches
            gaea_exe = tdp / "Gaea.Swarm.exe"
            gaea_exe.write_text("stub", encoding="utf-8")
            with mock.patch.dict("os.environ", {"GAEA_SWARM": ""}, clear=False), \
                    mock.patch.object(ghv, "load_env_local", return_value={}):
                self.assertFalse(ghv.maybe_run_gaea_swarm(tdp, tdp / "a.terrain", tdp / "v.json", tdp / "out", 2521))

            with (
                mock.patch.dict("os.environ", {"GAEA_SWARM": str(gaea_exe)}, clear=False),
                mock.patch.object(ghv.shutil, "which", return_value="/usr/bin/wslpath"),
                mock.patch.object(ghv.subprocess, "check_output", side_effect=lambda cmd, **kw: cmd[-1]),
                mock.patch.object(ghv.subprocess, "run", side_effect=OSError("fail")),
            ):
                self.assertFalse(ghv.maybe_run_gaea_swarm(tdp, tdp / "a.terrain", tdp / "v.json", tdp / "out", 2521))

            g_out = tdp / "gaea_out"
            g_out.mkdir()
            for fname in ghv.TERRAIN_REQUIRED_FILES:
                (g_out / fname).write_bytes(b"ok")
            with (
                mock.patch.dict("os.environ", {"GAEA_SWARM": str(gaea_exe)}, clear=False),
                mock.patch.object(ghv.shutil, "which", return_value=None),
                mock.patch.object(ghv.subprocess, "run", return_value=mock.Mock(returncode=0)),
            ):
                self.assertTrue(ghv.maybe_run_gaea_swarm(tdp, tdp / "a.terrain", tdp / "v.json", g_out, 2521))

            # main() CLI branches
            vp, bp, _ = _synthetic_hv_configs(tdp)
            tp = tdp / "HomeValley.terrain"
            tp.write_text("{}", encoding="utf-8")
            with mock.patch.object(sys, "argv", ["gen", "--config", str(tdp / "missing.json")]), \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ghv.main(), 1)
            with mock.patch.object(sys, "argv", ["gen", "--config", str(vp), "--bounds", str(tdp / "missing.json")]), \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ghv.main(), 1)
            with (
                mock.patch.object(sys, "argv", ["gen", "--config", str(vp), "--bounds", str(bp), "--terrain", str(tp), "--output", str(g_out), "--use-gaea", "--no-preview"]),
                mock.patch.object(ghv, "maybe_run_gaea_swarm", return_value=True),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(ghv.main(), 0)
            with (
                mock.patch.object(sys, "argv", ["gen", "--config", str(vp), "--bounds", str(bp), "--terrain", str(tp), "--output", str(g_out), "--use-gaea", "--preview-out", str(tdp / "p.png")]),
                mock.patch.object(ghv, "maybe_run_gaea_swarm", return_value=False),
                mock.patch.object(ghv, "generate_home_valley", return_value={"ok": True}) as gen_mock,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(ghv.main(), 0)
            gen_mock.assert_called_once()


class TestShuangjinTerrainCoverage(unittest.TestCase):
    @staticmethod
    def _synthetic_terrain_doc(cfg: dict) -> dict:
        return {
            "Assets": {
                "$values": [
                    {
                        "Automation": {
                            "Variables": {
                                "Seed": cfg["seed"],
                                "Resolution": cfg["landscapeResolution"],
                                "HeadlandM": 19.0,
                                "FoothillRiseM": 38.0,
                                "QuayDepthM": 2.4,
                                "ChannelDepthM": 4.2,
                                "CanalDepthM": 1.6,
                            }
                        }
                    }
                ]
            }
        }

    @classmethod
    def setUpClass(cls) -> None:
        cfg_copy = json.loads(gst.CONFIG.read_text(encoding="utf-8"))
        terrain_doc = cls._synthetic_terrain_doc(cfg_copy)
        real_read_json = gst.read_json

        def _zero_lfs_read_json(path: Path):
            if path.name == "Shuangjin.terrain":
                return terrain_doc
            return real_read_json(path)

        with mock.patch.object(gst, "read_json", side_effect=_zero_lfs_read_json):
            cls.cfg, cls.controls, cls.districts, cls.real_city = gst.load_inputs()
        cls.mini_city = _build_mini_shuangjin_city(cls.real_city)
        cls.catalog = gst.sj.load_catalog()

    def test_load_inputs_validation_and_zero_lfs_baseline_map(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "Content/Data").mkdir(parents=True)
            art = root / "ArtSource/Terrain"
            art.mkdir(parents=True)
            cfg_copy = json.loads(gst.CONFIG.read_text(encoding="utf-8"))
            terrain_doc = self._synthetic_terrain_doc(cfg_copy)
            bounds_doc = gst.read_json(REPO_ROOT / "Content/Data/ShuangjinBounds.json")
            dist_doc = gst.read_json(REPO_ROOT / "Content/Data/ShuangjinDistricts.json")

            def _write_all(c=cfg_copy, b=bounds_doc, d=dist_doc):
                (art / "Shuangjin.vars.json").write_text(json.dumps(c), encoding="utf-8")
                (art / "Shuangjin.terrain").write_text(json.dumps(terrain_doc), encoding="utf-8")
                (root / "Content/Data/ShuangjinBounds.json").write_text(json.dumps(b), encoding="utf-8")
                (root / "Content/Data/ShuangjinDistricts.json").write_text(json.dumps(d), encoding="utf-8")

            with mock.patch.object(gst.sj, "load_layout", return_value=self.real_city):
                _write_all(b={**bounds_doc, "landscapeResolution": 513})
                with self.assertRaisesRegex(ValueError, "differs from ShuangjinBounds"):
                    gst.load_inputs(art / "Shuangjin.vars.json", root=root)

                _write_all(c={**cfg_copy, "schemaVersion": 2})
                with self.assertRaisesRegex(ValueError, "violate the ART-010"):
                    gst.load_inputs(art / "Shuangjin.vars.json", root=root)

                _write_all(c={**cfg_copy, "roofFootprints": []})
                with self.assertRaisesRegex(ValueError, "Stale city geography"):
                    gst.load_inputs(art / "Shuangjin.vars.json", root=root)

            # baseline_map: zero-LFS temp PNG + error branches
            media = root / "lfs_media"
            png_buf = io.BytesIO()
            Image.fromarray(np.full((4, 4), 77, dtype=np.uint8)).save(png_buf, format="PNG")
            raw_bytes = png_buf.getvalue()
            digest = hashlib.sha256(raw_bytes).hexdigest()
            obj_path = media / digest[:2] / digest[2:4] / digest
            obj_path.parent.mkdir(parents=True)
            obj_path.write_bytes(raw_bytes)

            def _fake_git(cmd, **kw):
                if cmd[1] == "show":
                    return f"version https://git-lfs.github.com/spec/v1\noid sha256:{digest}\nsize {len(raw_bytes)}\n"
                return f"LocalMediaDir={media}\n"

            with mock.patch.object(gst.subprocess, "check_output", side_effect=_fake_git):
                arr = gst.baseline_map("Mask_Cavity", root=root)
            self.assertEqual(arr.shape, (4, 4))
            self.assertEqual(int(arr[0, 0]), 77)

            with mock.patch.object(gst.subprocess, "check_output", return_value="v1\noid sha256:bad\n"):
                with self.assertRaisesRegex(ValueError, "invalid baseline object"):
                    gst.baseline_map("Mask_Cavity", root=root)

            obj_path.unlink()
            with mock.patch.object(gst.subprocess, "check_output", side_effect=_fake_git):
                with self.assertRaisesRegex(ValueError, "Missing or corrupt"):
                    gst.baseline_map("Mask_Cavity", root=root)

    def test_shelter_districts_local_relief_and_paving_errors(self) -> None:
        with mock.patch.object(gst, "SHELTER_SIZE", 64):
            tex = gst.shelter_texture(self.cfg, self.mini_city["Cover"])
            self.assertEqual(tex.shape, (64, 64, 4))
            with self.assertRaisesRegex(ValueError, "Invalid cover"):
                gst.shelter_texture(self.cfg, [{"id": "BAD", "boxCm": [-99999, 0, 0, 100, 100, 200]}])

        ax = np.linspace(-504.0, 504.0, 65, dtype=np.float32)
        xx, yy = np.meshgrid(ax, ax)
        masks = list(gst.district_masks(xx, yy, self.districts))
        self.assertEqual(len(masks), 6)
        self.assertTrue((sum(m.astype(np.uint16) for m in masks) == 255).all())
        with self.assertRaisesRegex(ValueError, "tile the playable rectangle"):
            list(gst.district_masks(xx, yy, [d for d in self.districts if d["index"] != 1]))

        # outside() all 3 size branches
        self.assertEqual(gst.outside("H16", 1009).shape, (1009, 1009))
        self.assertEqual(gst.outside("Mask_InteriorDry", 64).shape, (64, 64))
        self.assertEqual(gst.outside("WaterFlowMap", 64).shape, (64, 64))

        # _apply_local_relief full validation matrix
        base = np.ones((4, 4), dtype=np.float32)
        ones = np.ones((4, 4), dtype=np.float32)
        mask = np.ones((4, 4), dtype=bool)
        self.assertIs(gst._apply_local_relief(base), base)
        for args in (
            (base, ones, None, mask),
            (base, ones, ones, None),
            (np.ones((4, 4), dtype=np.int32), ones, ones, mask),
            (base, np.ones((4, 4), dtype=bool), ones, mask),
            (base, ones, ones, ones),
            (base, np.ones((3, 3), dtype=np.float32), ones, mask),
            (base, np.full((4, 4), np.nan, dtype=np.float32), ones, mask),
            (base, ones, np.full((4, 4), 1.5, dtype=np.float32), mask),
            (np.full((4, 4), np.float32(3e38)), np.full((4, 4), np.float32(3e38)), ones, mask),
        ):
            with self.assertRaises(ValueError):
                gst._apply_local_relief(*args)
        out = gst._apply_local_relief(base, ones * 2.0, ones * 0.5, mask)
        np.testing.assert_allclose(out, 2.0)

        # MOON_BEDS valid + conflict and CANAL_BED_CM conflict on tiny 1m local grid
        lx, ly = np.meshgrid(np.arange(192, 206, dtype=np.float32), np.arange(-185, -165, dtype=np.float32))
        moon_conn = {"id": "CONN_D5_011", "centerCm": [19500, -17500, 2000], "treePitBoundsCm": None}
        city_moon = {"Links": [], "Lots": [], "Stalls": [], "Scenes": [], "Connectives": [moon_conn]}
        gst.paving_fields(lx, ly, city_moon)
        conflict_link = {"id": "L", "kind": "hub", "centerCm": [20000, -17500, 2000], "halfCm": [500, 500]}
        with self.assertRaisesRegex(ValueError, "planting bed intersects"):
            gst.paving_fields(lx, ly, {**city_moon, "Links": [conflict_link]})

        cx, cy = np.meshgrid(np.arange(-5, 6, dtype=np.float32), np.arange(55, 67, dtype=np.float32))
        canal_hub = {"id": "H", "kind": "hub", "centerCm": [0, 6100, 350], "halfCm": [300, 300]}
        with self.assertRaisesRegex(ValueError, "Canal tree pit conflicts"):
            gst.paving_fields(cx, cy, {"Links": [canal_hub], "Lots": [], "Stalls": [], "Scenes": [], "Connectives": []})

    def test_stage1_stage3_stage4_and_error_guards_downscaled(self) -> None:
        # Stage 1 real order=3 at n=65 (11 ms)
        small_cfg = {**self.cfg, "landscapeResolution": 65}
        x0, y0, noise0, z0, bed0, wet0, vx0, vy0, orig0 = gst._build_natural_base(small_cfg, self.controls)
        self.assertEqual(z0.shape, (65, 65))
        self.assertEqual(gst.flow_texture(vx0, vy0).shape, (1024, 1024, 3))

        # Stage 3 + Stage 4 on 127x127 (step 8m across [-504, 504])
        ax = np.arange(-504, 505, 8, dtype=np.float32)
        xx, yy = np.meshgrid(ax, ax)
        shape = xx.shape
        z = np.full(shape, 5.0, dtype=np.float64)
        bed = np.full(shape, -2.5, dtype=np.float64)
        wet = (xx < -160).astype(np.float64)
        vx = np.zeros(shape, dtype=np.float64)
        vy = np.full(shape, 0.3, dtype=np.float64)
        orig = gst.mix(z, bed, wet)
        fake_noise = lambda _scale: np.zeros(shape, dtype=np.float32)

        with (
            mock.patch.object(gst, "_build_natural_base", return_value=(xx, yy, fake_noise, z, bed, wet, vx, vy, orig)),
            mock.patch.object(gst, "_apply_v0214_stage3_patches"),
            mock.patch.object(gst, "baseline_map", return_value=np.zeros(shape, dtype=np.uint8)),
            mock.patch.object(gst, "SHELTER_SIZE", 64),
            mock.patch.object(gst, "contact_texture", return_value=np.zeros((64, 64, 4), dtype=np.uint8)),
        ):
            maps = gst.generate(self.cfg, self.controls, self.districts, self.mini_city)
        self.assertEqual(len(maps), 14)

        # Direct coverage of _apply_v0214_stage3_patches, _dress_d3_banks, _dress_d6_crest, shoreline_seed_mask
        x1, y1 = np.meshgrid(np.arange(-504, 505, dtype=np.float32), np.arange(-504, 505, dtype=np.float32))
        z1 = np.full((1009, 1009), 8.0, dtype=np.float64)
        grade1 = np.full((1009, 1009), np.inf, dtype=np.float64)
        grade1[700:710, 520:540] = 23.0
        fixed1 = np.zeros((1009, 1009), dtype=bool)
        gst._apply_v0214_stage3_patches(z1, x1, y1, grade1, fixed1)
        gst._dress_d3_banks(z1, x1, y1, fixed1)
        gst._dress_d3_banks(np.zeros((4, 4)), np.zeros((4, 4)), np.zeros((4, 4)), np.zeros((4, 4), bool))
        gst._dress_d6_crest(z1, x1, y1, [], fixed1)

        mask_seed = gst.shoreline_seed_mask(self.mini_city, np.full((127, 127), 33000, dtype=np.uint16))
        self.assertEqual(mask_seed.shape, (127, 127))

        # Guard ValueErrors: cartway out-of-bounds, east-rim / court overlap, and uint16 overflow
        bad_cart = {**self.mini_city, "Lots": [{"id": "BLD_D2_102", "kind": "Standing", "design": "X", "centerCm": [1000, -14500, 400], "yawDeg": 0, "footprintCm": [[-400, -400], [400, -400], [400, 400], [-400, 400]]}]}
        with mock.patch.object(gst, "_integrate_v0213", return_value=(z.copy(), vx, vy, wet, wet, np.zeros(shape, bool), np.zeros(shape, bool))), \
                mock.patch.object(gst, "_apply_v0214_stage3_patches"):
            with self.assertRaisesRegex(ValueError, "footing beyond the cartway"):
                gst._integrate_city_terrain(z, original=orig, x=xx, y=yy, cfg=self.cfg, city=bad_cart, bed=bed, wet=wet, vx=vx, vy=vy)

        bad_rim = {**self.mini_city, "Lots": [{"id": "BLD_D3_059", "kind": "Standing", "design": "X", "centerCm": [0, 0, 700], "yawDeg": 0, "footprintCm": [[-400, -400], [400, -400], [400, 400], [-400, 400]]}]}
        with mock.patch.object(gst, "_integrate_v0213", return_value=(z.copy(), vx, vy, wet, wet, np.zeros(shape, bool), np.zeros(shape, bool))), \
                mock.patch.object(gst, "_apply_v0214_stage3_patches"):
            with self.assertRaisesRegex(ValueError, "east rim foundation"):
                gst._integrate_city_terrain(z, original=orig, x=xx, y=yy, cfg=self.cfg, city=bad_rim, bed=bed, wet=wet, vx=vx, vy=vy)

        bad_court = {**self.mini_city, "Lots": [{"id": "BLD_D4_065", "kind": "Standing", "design": "X", "centerCm": [0, 0, 700], "yawDeg": 0, "footprintCm": [[-400, -400], [400, -400], [400, 400], [-400, 400]]}]}
        with mock.patch.object(gst, "_integrate_v0213", return_value=(z.copy(), vx, vy, wet, wet, np.zeros(shape, bool), np.zeros(shape, bool))), \
                mock.patch.object(gst, "_apply_v0214_stage3_patches"):
            with self.assertRaisesRegex(ValueError, "makers' court overlaps"):
                gst._integrate_city_terrain(z, original=orig, x=xx, y=yy, cfg=self.cfg, city=bad_court, bed=bed, wet=wet, vx=vx, vy=vy)

        with self.assertRaisesRegex(ValueError, "uint16 elevation range"):
            gst._derive_terrain_outputs(
                x=xx, y=yy, z=np.full(shape, 1000.0), vx=vx, vy=vy, influence=wet, harbor=wet,
                paving=np.zeros(shape, bool), banks=np.zeros(shape, bool),
                cfg=self.cfg, districts=self.districts, city=self.mini_city, noise=fake_noise,
            )

    def test_contact_texture_preview_and_cli(self) -> None:
        h_simple = np.full((1009, 1009), 33200, dtype=np.uint16)
        h_simple[500:506, 500:506] = 32400
        real_mc = gst.map_coordinates
        with (
            mock.patch.object(gst.sj, "build_catalog", return_value=self.catalog),
            mock.patch.object(gst, "map_coordinates", side_effect=lambda inp, coords, order=1, **kw: real_mc(inp, coords, order=0, **kw)),
        ):
            contact = gst.contact_texture(h_simple, self.mini_city, np.zeros((1009, 1009), dtype=np.float32))
        self.assertEqual(contact.shape, (2048, 2048, 4))

        h_prev = np.full((800, 800), 33200, dtype=np.uint16)
        h_prev[480:490, 480:490] = 32400
        h_prev[460:472, 460:472] = 35000
        maps = {f"Mask_{name}": np.zeros((800, 800), dtype=np.uint8) for name in gst.LAYERS}
        maps["Mask_WharfTimber"][:] = 255
        maps.update(
            H16=h_prev,
            WaterFlowMap=np.full((64, 64, 3), 128, dtype=np.uint8),
            Mask_PavingExclude=np.zeros((800, 800), dtype=np.uint8),
            Mask_InteriorDry=np.zeros((64, 64, 4), dtype=np.uint8),
            ContactMap=np.zeros((64, 64, 4), dtype=np.uint8),
        )
        orig_resize = Image.Image.resize

        def _fast_resize(self, size, resample=None, *args, **kwargs):
            return orig_resize(self, size, resample=Image.Resampling.NEAREST)

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            prev_path = tdp / "ART-020-shuangjin-landmass.png"
            with (
                mock.patch.object(Image.Image, "save", _fast_png_save(Image.Image.save)),
                mock.patch.object(Image.Image, "resize", _fast_resize),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                gst.preview(maps, self.mini_city, prev_path)
            self.assertTrue(prev_path.is_file())
            self.assertTrue(prev_path.with_name("ART-020-paving-cladding.png").is_file())
            self.assertTrue(prev_path.with_name("ART-021-contacts.png").is_file())

            # CLI main() branches
            tiny_maps = {"H16": np.zeros((16, 16), dtype=np.uint16), "ContactMap": np.zeros((8, 8, 4), dtype=np.uint8)}
            fake_inputs = (self.cfg, self.controls, self.districts, self.mini_city)
            out_dir = tdp / "out_dir"
            fake_preview = tdp / "prev.png"

            with (
                mock.patch.object(gst, "OUTPUT", out_dir),
                mock.patch.object(gst, "PREVIEW", fake_preview),
                mock.patch.object(gst, "load_inputs", return_value=fake_inputs),
                mock.patch.object(sys, "argv", ["gen", "--output", str(out_dir), "--seed", "999"]),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                with self.assertRaises(SystemExit):
                    gst.main()

            with (
                mock.patch.object(gst, "OUTPUT", out_dir),
                mock.patch.object(gst, "PREVIEW", fake_preview),
                mock.patch.object(gst, "load_inputs", return_value=fake_inputs),
                mock.patch.object(gst, "generate", return_value=tiny_maps),
                mock.patch.object(Path, "is_symlink", return_value=True),
                mock.patch.object(sys, "argv", ["gen", "--output", str(out_dir)]),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                with self.assertRaises(SystemExit):
                    gst.main()

            with (
                mock.patch.object(gst, "OUTPUT", out_dir),
                mock.patch.object(gst, "PREVIEW", fake_preview),
                mock.patch.object(gst, "load_inputs", return_value=fake_inputs),
                mock.patch.object(gst, "generate", return_value=tiny_maps),
                mock.patch.object(gst, "baseline_map", return_value=np.ones((16, 16), dtype=np.uint16)),
                mock.patch.object(sys, "argv", ["gen", "--output", str(out_dir)]),
            ):
                with self.assertRaisesRegex(ValueError, "protected perimeter changed"):
                    gst.main()

            with (
                mock.patch.object(gst, "OUTPUT", out_dir),
                mock.patch.object(gst, "PREVIEW", fake_preview),
                mock.patch.object(gst, "ROOT", tdp),
                mock.patch.object(gst, "load_inputs", return_value=fake_inputs),
                mock.patch.object(gst, "generate", return_value=tiny_maps),
                mock.patch.object(gst, "baseline_map", return_value=np.zeros((16, 16), dtype=np.uint16)),
                mock.patch.object(gst, "preview") as prev_mock,
                mock.patch.object(Image.Image, "save", _fast_png_save(Image.Image.save)),
                mock.patch.object(sys, "argv", ["gen", "--output", str(out_dir)]),
                contextlib.redirect_stdout(io.StringIO()) as out,
            ):
                gst.main()
            self.assertTrue((out_dir / "T_Shuangjin_H16.png").is_file())
            prev_mock.assert_called_once()
            self.assertIn("Baked 2 Shuangjin maps", out.getvalue())


if __name__ == "__main__":
    unittest.main()
