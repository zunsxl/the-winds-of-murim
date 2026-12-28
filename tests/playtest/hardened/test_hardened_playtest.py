"""Unit tests for the hardened packaged playtest & deterministic capture sweep pipeline."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, Sequence, Tuple

import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.playtest.hardened.image_metrics import (  # noqa: E402
    check_frame_integrity,
    compare_rgb_arrays,
    compute_sha256,
    compute_ssim_2d,
    detect_worldgrid_checkerboard,
    generate_visual_diff,
)
from tests.playtest.hardened.log_auditor import (  # noqa: E402
    GAME_MAP_MARKER,
    SCRIPT_FAIL_MARKER,
    SCRIPT_PASS_MARKER,
    audit_log_text,
    find_pii_leaks,
    sanitize_report_tree,
    sanitize_text,
)
from tests.playtest.hardened.pipeline import (  # noqa: E402
    HardenedThresholds,
    ProcessResult,
    build_ue_launch_command,
    evaluate_capture_sweep_artifacts,
    load_baseline_manifest,
    resolve_packaged_dev_exe,
    run_pipeline,
    wait_for_gpu_idle,
    write_baseline_manifest,
)
from tests.playtest.hardened.scenarios import (  # noqa: E402
    CaptureWaypoint,
    DEFAULT_SWEEP_WAYPOINTS,
    HERO_DOOR_ID,
    MAX_SCRIPT_BYTES,
    build_capture_sweep_script,
    build_critical_path_script,
    build_soak_script,
    serialize_script_compact,
)


def _make_scene_rgb(width: int = 256, height: int = 192, seed: int = 7) -> np.ndarray:
    """Create a deterministic textured warm architectural test frame (timber/plaster/sky)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float64)
    r = 120.0 + 35.0 * np.sin(xx / 18.0) + 25.0 * np.cos(yy / 22.0) + rng.normal(0.0, 5.0, (height, width))
    g = 104.0 + 30.0 * np.sin(xx / 18.0 + 0.3) + 22.0 * np.cos(yy / 22.0) + rng.normal(0.0, 5.0, (height, width))
    b = 86.0 + 20.0 * np.sin(xx / 24.0) + 32.0 * (1.0 - yy / float(height)) + rng.normal(0.0, 4.0, (height, width))
    rgb = np.stack([r, g, b], axis=2)
    return np.clip(np.round(rgb), 0, 255).astype(np.uint8)


def _save_png(path: Path, rgb: np.ndarray) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb, mode="RGB").save(path, format="PNG")
    return path


def _make_clean_log() -> str:
    return "\n".join([
        "[2026.12.27-12.00.00:000][  0]LogInit: Display: Running engine for game: TheWindsOfMurim",
        f"[2026.12.27-12.00.02:100][ 12]LogWorld: {GAME_MAP_MARKER}.L_ShuangjinCrossings",
        f"[2026.12.27-12.00.28:500][920]LogMurimGame: Display: {SCRIPT_PASS_MARKER}",
    ]) + "\n"


def _make_good_telemetry(check_id: str, window_name: str, *, duration_sec: float = 25.0) -> Dict[str, object]:
    win = {
        "name": window_name,
        "wallFrameCount": int(duration_sec * 80),
        "wallDurationSec": duration_sec,
        "meanWallFrameMs": 11.8,
        "p50WallFrameMs": 11.2,
        "p95WallFrameMs": 14.9,
        "p99WallFrameMs": 16.4,
        "peakWallFrameMs": 22.1,
        "hitchCount33ms": 0,
        "hitchesPerMinute": 0.0,
        "memoryBaselineMiB": 2400.0,
        "memoryEndMiB": 2448.0,
        "memoryPeakMiB": 2510.0,
        "memoryNetGrowthPct": 2.0,
        "vramBaselineMiB": 1100.0,
        "vramEndMiB": 1120.0,
        "vramNetGrowthPct": 1.82,
    }
    return {
        "schemaVersion": 1,
        "checkId": check_id,
        "passed": True,
        "sessionState": "LiveCity",
        "playMode": "Hero",
        "stuckEventCount": 0,
        "missingMaterialCount": 0,
        "missingMaterials": [],
        "assertions": ["assert_hero: PASS (ok)", "audit_materials: PASS (0 missing)"],
        "hero": {
            "active": True,
            "hasBody": True,
            "grounded": True,
            "rescues": 0,
            "xCm": -13200.0,
            "yCm": -1775.0,
            "zCm": 295.0,
            "speedCmPerSec": 0.0,
            "totalTravelCm": 4950.0,
            "stuckEventCount": 0,
        },
        **win,
        "memorySamples": [{"elapsedSec": 0.0, "usedPhysicalMiB": 2400.0}, {"elapsedSec": duration_sec, "usedPhysicalMiB": 2448.0}],
        "windows": [win],
    }


def _make_good_meta(filename: str, size: Tuple[int, int]) -> Dict[str, object]:
    return {
        "schemaVersion": 1,
        "filename": filename,
        "expectedWidth": size[0],
        "expectedHeight": size[1],
        "observedViewportWidth": size[0],
        "observedViewportHeight": size[1],
        "observedBackbufferWidth": size[0],
        "observedBackbufferHeight": size[1],
        "lensBlocked": False,
        "missingMaterialCount": 0,
        "missingMaterials": [],
    }


class TestImageMetrics(unittest.TestCase):
    def test_ssim_identical_small_noise_and_large_regression(self) -> None:
        base = _make_scene_rgb(256, 192, seed=11)
        exact = compare_rgb_arrays(base, base.copy())
        self.assertTrue(exact["passed"])
        self.assertEqual(exact["ssim"], 1.0)
        self.assertEqual(exact["ssimLuma"], 1.0)
        self.assertEqual(exact["changedPixelPct"], 0.0)

        # Tiny 1-2 LSB jitter passes both SSIM >= 0.98 and changedPixelPct < 1%.
        jitter = np.clip(base.astype(np.int16) + 2, 0, 255).astype(np.uint8)
        mild = compare_rgb_arrays(base, jitter)
        self.assertTrue(mild["passed"])
        self.assertGreaterEqual(mild["ssim"], 0.995)
        self.assertEqual(mild["changedPixelPct"], 0.0)

        # Small localized change (< 1% pixels) passes via pixel-delta clause even if sharp locally.
        tiny_patch = base.copy()
        tiny_patch[10:20, 10:20] = 255 - tiny_patch[10:20, 10:20]
        local = compare_rgb_arrays(base, tiny_patch)
        self.assertTrue(local["passed"])
        self.assertLess(local["changedPixelPct"], 1.0)

        # Major inverted/shifted image fails BOTH SSIM and pixel delta %.
        broken = 255 - base
        bad = compare_rgb_arrays(base, broken)
        self.assertFalse(bad["passed"])
        self.assertLess(bad["ssim"], 0.5)
        self.assertGreater(bad["changedPixelPct"], 80.0)

        # Direct 2D SSIM sanity check.
        self.assertAlmostEqual(compute_ssim_2d(base[:, :, 0], base[:, :, 0]), 1.0, places=6)

    def test_frame_integrity_detects_blank_corrupted_magenta_and_resolution_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = _save_png(root / "good.png", _make_scene_rgb(256, 192))
            ok_res = check_frame_integrity(good, expected_size=(256, 192), meta=_make_good_meta("good.png", (256, 192)))
            self.assertTrue(ok_res["passed"])
            self.assertFalse(ok_res["blank"])
            self.assertFalse(ok_res["corrupted"])
            self.assertFalse(ok_res["missingMaterial"])

            # Resolution mismatch (0px tolerance).
            mismatch = check_frame_integrity(good, expected_size=(257, 192))
            self.assertFalse(mismatch["passed"])
            self.assertTrue(mismatch["corrupted"])

            # All-black frame.
            black = _save_png(root / "black.png", np.zeros((192, 256, 3), dtype=np.uint8))
            black_res = check_frame_integrity(black, expected_size=(256, 192))
            self.assertFalse(black_res["passed"])
            self.assertTrue(black_res["blank"])

            # All-white frame.
            white = _save_png(root / "white.png", np.full((192, 256, 3), 255, dtype=np.uint8))
            white_res = check_frame_integrity(white, expected_size=(256, 192))
            self.assertFalse(white_res["passed"])
            self.assertTrue(white_res["blank"])

            # Flat mid-grey uniform frame.
            flat = _save_png(root / "flat.png", np.full((192, 256, 3), 120, dtype=np.uint8))
            flat_res = check_frame_integrity(flat, expected_size=(256, 192))
            self.assertFalse(flat_res["passed"])
            self.assertTrue(flat_res["blank"])

            # Corrupted truncated PNG.
            corrupt = root / "corrupt.png"
            corrupt.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRtruncated")
            corrupt_res = check_frame_integrity(corrupt, expected_size=(256, 192))
            self.assertFalse(corrupt_res["passed"])
            self.assertTrue(corrupt_res["corrupted"])

            # Magenta shader error patch (> 1% pixels).
            mag_arr = _make_scene_rgb(256, 192)
            mag_arr[20:80, 20:100] = [255, 0, 255]
            mag = _save_png(root / "magenta.png", mag_arr)
            mag_res = check_frame_integrity(mag, expected_size=(256, 192))
            self.assertFalse(mag_res["passed"])
            self.assertTrue(mag_res["corrupted"])
            self.assertGreater(mag_res["magentaPct"], 1.0)

            # Sidecar missing material count triggers missingMaterial flag.
            bad_meta = _make_good_meta("good.png", (256, 192))
            bad_meta["missingMaterialCount"] = 2
            bad_meta["missingMaterials"] = ["WallActor.StaticMeshComponent0[0]=WorldGridMaterial"]
            side_res = check_frame_integrity(good, expected_size=(256, 192), meta=bad_meta)
            self.assertFalse(side_res["passed"])
            self.assertTrue(side_res["missingMaterial"])

    def test_worldgrid_detector_catches_checkerboard_and_ignores_real_stone_and_timber(self) -> None:
        # Positive: synthetic UE5 WorldGridMaterial neutral grey checkerboard patch (16px squares).
        arr = _make_scene_rgb(256, 192, seed=21)
        yy, xx = np.mgrid[0:128, 0:128]
        checker = ((xx // 16 + yy // 16) % 2 == 0)
        patch = np.where(checker[:, :, None], 162, 114).astype(np.uint8)
        arr[0:128, 0:128] = np.repeat(patch, 3, axis=2)
        det = detect_worldgrid_checkerboard(arr)
        self.assertTrue(det["detected"])
        self.assertGreaterEqual(det["flaggedTiles"], 2)

        # Negative 1: grayscale stone/plaster Gaussian noise (no checkerboard).
        rng = np.random.default_rng(99)
        stone = np.clip(rng.normal(138.0, 22.0, (192, 256)), 96, 184).astype(np.uint8)
        stone_rgb = np.stack([stone, stone, stone], axis=2)
        self.assertFalse(detect_worldgrid_checkerboard(stone_rgb)["detected"])

        # Negative 2: desaturated horizontal timber slats (1D stripes, not 2D checkerboard).
        slats = np.where((np.arange(192)[:, None] // 12) % 2 == 0, 155, 118).astype(np.uint8)
        slats_rgb = np.broadcast_to(slats[:, :, None], (192, 256, 3)).copy()
        self.assertFalse(detect_worldgrid_checkerboard(slats_rgb)["detected"])

        # Negative 3: warm sunlit timber/stone scene.
        self.assertFalse(detect_worldgrid_checkerboard(_make_scene_rgb(256, 192, seed=5))["detected"])

    def test_visual_diff_generator_handles_normal_missing_and_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = _save_png(root / "base.png", _make_scene_rgb(256, 192, seed=1))
            b = _save_png(root / "cand.png", _make_scene_rgb(256, 192, seed=2))
            c = _save_png(root / "small.png", _make_scene_rgb(128, 96, seed=3))

            out1 = generate_visual_diff(
                a, b, root / "diff_normal.png", waypoint_name="wharf-yard",
                metrics={"ssim": 0.85, "changedPixelPct": 42.1, "meanPixelDeltaPct": 11.4},
                failure_reasons=["SSIM below 0.98"],
            )
            self.assertTrue(out1.is_file())
            with Image.open(out1) as img:
                self.assertEqual(img.format, "PNG")
                self.assertGreater(img.width, 1800)

            out2 = generate_visual_diff(
                None, b, root / "diff_missing_base.png", waypoint_name="shrine", failure_reasons=["missing baseline"]
            )
            self.assertTrue(out2.is_file())

            out3 = generate_visual_diff(
                a, c, root / "diff_mismatch.png", waypoint_name="tower", failure_reasons=["size mismatch"]
            )
            self.assertTrue(out3.is_file())


class TestLogAuditorAndPii(unittest.TestCase):
    def test_clean_log_passes_and_failures_are_categorized(self) -> None:
        clean = audit_log_text(_make_clean_log(), exit_code=0)
        self.assertTrue(clean["passed"])
        self.assertEqual(clean["crashCount"], 0)
        self.assertEqual(clean["ensureCount"], 0)
        self.assertEqual(clean["fatalLogCount"], 0)
        self.assertEqual(clean["missingMaterialCount"], 0)

        # Playtest assertion failed is a fatalLog, NOT a crash Assertion failed.
        bad_log = "\n".join([
            f"LogWorld: {GAME_MAP_MARKER}.L_ShuangjinCrossings",
            "LogOutputDevice: Error: Ensure condition failed: Ptr != nullptr",
            "LogMurimGame: Error: Hero controller missing",
            "LogMurimGame: Warning: Playtest assertion failed: assert_hero (stuck)",
            "LogMaterial: Warning: DefaultMaterial will be used for rendering",
            "LogMurimGame: Warning: Playtest hero stuck detected",
            f"LogMurimGame: Display: {SCRIPT_FAIL_MARKER}",
        ])
        audited = audit_log_text(bad_log, exit_code=0)
        self.assertFalse(audited["passed"])
        self.assertEqual(audited["crashCount"], 0)
        self.assertEqual(audited["ensureCount"], 1)
        self.assertEqual(audited["fatalLogCount"], 2)
        self.assertEqual(audited["missingMaterialCount"], 1)
        self.assertEqual(audited["stuckWarningCount"], 1)
        self.assertTrue(audited["scriptFinishedFail"])

        # Real Fatal error + non-zero exit counts as crashes.
        crashed = audit_log_text("LogWindows: Error: Fatal error: Access violation", exit_code=3)
        self.assertFalse(crashed["passed"])
        self.assertEqual(crashed["crashCount"], 2)

        # Benign UE 5.8 engine-init streaming partial load of WorldGridMaterial must NOT false-positive,
        # while genuine fallback/warning references to WorldGridMaterial must still fail.
        benign_boot_log = (
            "LogStreaming: Display: Partially loaded package /Engine/EngineMaterials/WorldGridMaterial "
            "(state: ProcessDependencies) to avoid deadlock when it was recursively flushed by package "
            "/Engine/EngineMaterials/DefaultTextMaterialOpaque (state: PostLoad)\n"
            + _make_clean_log()
        )
        boot_audited = audit_log_text(benign_boot_log, exit_code=0)
        self.assertTrue(boot_audited["passed"], boot_audited["reasons"])
        self.assertEqual(boot_audited["missingMaterialCount"], 0)

        real_wg_log = "LogMaterial: Warning: Using WorldGridMaterial fallback on SM_Wall\n" + _make_clean_log()
        wg_audited = audit_log_text(real_wg_log, exit_code=0)
        self.assertFalse(wg_audited["passed"])
        self.assertEqual(wg_audited["missingMaterialCount"], 1)

    def test_pii_sanitization_redacts_local_user_paths(self) -> None:
        sample = r"Failed loading C:\Users\example\project\file.json and /Users/alice/dev/log.txt"
        sanitized = sanitize_text(sample)
        self.assertEqual(find_pii_leaks(sanitized), [])
        self.assertIn("<redacted>", sanitized)

        tree = {"nested": [{"msg": sample}]}
        cleaned = sanitize_report_tree(tree)
        self.assertEqual(find_pii_leaks(json.dumps(cleaned)), [])


class TestScenarios(unittest.TestCase):
    def test_all_scripts_fit_under_64kib_and_contain_required_opcodes(self) -> None:
        crit = build_critical_path_script(run_index=1)
        crit_raw = serialize_script_compact(crit)
        self.assertLess(len(crit_raw.encode("utf-8")), MAX_SCRIPT_BYTES)
        self.assertEqual(crit["schemaVersion"], 1)
        self.assertFalse(crit["deterministic"])
        self.assertFalse(crit["enforceEpicPreset"])
        self.assertEqual(crit["steps"][0].get("target"), "High")
        crit_ops = [str(s["op"]) for s in crit["steps"]]
        for req_op in (
            "start_session",
            "set_play_mode",
            "reset_soak_baseline",
            "perf_window_begin",
            "assert_hero",
            "hero_jump",
            "hero_shoulder_swap",
            "interact_door",
            "toggle_hud",
            "open_pass_time",
            "close_pass_time",
            "open_pause_menu",
            "open_settings_modal",
            "close_settings_modal",
            "close_pause_menu",
            "audit_materials",
            "perf_window_end",
            "sample_telemetry",
            "return_to_title",
            "assert_session_state",
            "quit_app",
        ):
            self.assertIn(req_op, crit_ops, f"critical path missing opcode {req_op}")
        self.assertLess(crit_ops.index("perf_window_end"), crit_ops.index("audit_materials"))
        self.assertLess(crit_ops.index("audit_materials"), crit_ops.index("sample_telemetry"))
        door_asserts = [s for s in crit["steps"] if s.get("target") == "door_fully_open"]
        self.assertTrue(any(s.get("output") == HERO_DOOR_ID for s in door_asserts))

        soak = build_soak_script(duration_sec=300)
        soak_raw = serialize_script_compact(soak)
        self.assertLess(len(soak_raw.encode("utf-8")), MAX_SCRIPT_BYTES)
        soak_ops = [str(s["op"]) for s in soak["steps"]]
        self.assertIn("reset_soak_baseline", soak_ops)
        self.assertIn("return_home", soak_ops)
        self.assertIn("audit_materials", soak_ops)
        reset_idx = soak_ops.index("reset_soak_baseline")
        self.assertIn("inject_key", soak_ops[:reset_idx], "soak warmup must prime patrol streaming before baseline")
        self.assertIn("force_weather", soak_ops[:reset_idx], "soak warmup must prime weather pools before baseline")
        self.assertLess(soak_ops.index("perf_window_end"), soak_ops.index("audit_materials"))
        self.assertLess(soak_ops.index("audit_materials"), soak_ops.index("sample_telemetry"))

        sweep = build_capture_sweep_script()
        sweep_raw = serialize_script_compact(sweep)
        self.assertLess(len(sweep_raw.encode("utf-8")), MAX_SCRIPT_BYTES)
        self.assertTrue(sweep["deterministic"])
        self.assertFalse(sweep["enforceEpicPreset"])
        self.assertEqual(len(DEFAULT_SWEEP_WAYPOINTS), 15)
        districts = {wp.district for wp in DEFAULT_SWEEP_WAYPOINTS}
        for d in ("D1", "D2", "D3", "D4", "D5", "D6"):
            self.assertIn(d, districts)


class TestHardenedPipeline(unittest.TestCase):
    def test_exe_resolution_rejects_shipping_and_launch_flags_enforce_no_hijack(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ship = root / "TheWindsOfMurim-Win64-Shipping.exe"
            ship.write_bytes(b"MZ")
            self.assertIsNone(resolve_packaged_dev_exe(ship))

            dev = root / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            dev.parent.mkdir(parents=True)
            dev.write_bytes(b"MZ")
            self.assertEqual(resolve_packaged_dev_exe(dev), dev)

            cmd_rt = build_ue_launch_command(dev, "Saved/PlaytestHardened/s.json", "r1", deterministic=False)
            for flag in ("-RenderOffscreen", "-MurimNoCursorWarp", "-unattended", "-nosound", "-nosplash", "-stdout"):
                self.assertIn(flag, cmd_rt)
            self.assertNotIn("-usefixedtimestep", cmd_rt)

            cmd_det = build_ue_launch_command(dev, "Saved/PlaytestHardened/s.json", "r2", deterministic=True)
            self.assertIn("-usefixedtimestep", cmd_det)
            self.assertIn("-Deterministic", cmd_det)

    def _make_mock_runner(
        self,
        waypoints: Sequence[CaptureWaypoint],
        size: Tuple[int, int],
        *,
        fail_run_index: int = 0,
        bad_sweep_frame: bool = False,
        high_mem_growth: bool = False,
        hitch_spike: bool = False,
        stuck_hero: bool = False,
        slow_frame_ms: float = 0.0,
    ):
        call_counter = {"crit": 0}

        def _runner(cmd: Sequence[str], cwd: Path, log_path: Path, timeout_sec: float) -> ProcessResult:
            _ = timeout_sec
            script_arg = next(a.split("=", 1)[1] for a in cmd if a.startswith("-PlaytestScript="))
            script_doc = json.loads((cwd / script_arg).read_text(encoding="utf-8"))
            check_id = str(script_doc["id"])
            cap_dir = cwd / "Saved" / "PlaytestCaptures"
            cap_dir.mkdir(parents=True, exist_ok=True)
            log_path.parent.mkdir(parents=True, exist_ok=True)

            if check_id.startswith("HP-CRIT-"):
                call_counter["crit"] += 1
                idx = call_counter["crit"]
                tel = _make_good_telemetry(check_id, "critical_path", duration_sec=25.0)
                if idx == fail_run_index:
                    if high_mem_growth:
                        tel["memoryNetGrowthPct"] = 7.4
                        tel["windows"][0]["memoryNetGrowthPct"] = 7.4
                    if hitch_spike:
                        tel["hitchesPerMinute"] = 4.5
                        tel["windows"][0]["hitchesPerMinute"] = 4.5
                    if stuck_hero:
                        tel["stuckEventCount"] = 1
                        tel["hero"]["stuckEventCount"] = 1
                    if slow_frame_ms > 0.0:
                        tel["meanWallFrameMs"] = slow_frame_ms
                        tel["windows"][0]["meanWallFrameMs"] = slow_frame_ms
                (cap_dir / f"{check_id}-telemetry.json").write_text(json.dumps(tel), encoding="utf-8")
                (cap_dir / f"{check_id}-materials.json").write_text(
                    json.dumps({"schemaVersion": 1, "missingMaterialCount": 0, "missingMaterials": []}),
                    encoding="utf-8",
                )
                log_path.write_text(_make_clean_log(), encoding="utf-8")
                return ProcessResult(0, 1.0, False, log_path, tuple(cmd))

            if check_id == "HP-SWEEP":
                for i, wp in enumerate(waypoints):
                    rgb = _make_scene_rgb(size[0], size[1], seed=100 + i)
                    if bad_sweep_frame and i == 0:
                        rgb = 255 - rgb  # stark regression
                    _save_png(cap_dir / wp.filename, rgb)
                    (cap_dir / wp.filename).with_suffix(".meta.json").write_text(
                        json.dumps(_make_good_meta(wp.filename, size)), encoding="utf-8"
                    )
                (cap_dir / "HP-SWEEP-materials.json").write_text(
                    json.dumps({"schemaVersion": 1, "missingMaterialCount": 0, "missingMaterials": []}),
                    encoding="utf-8",
                )
                (cap_dir / "HP-SWEEP-telemetry.json").write_text(
                    json.dumps(_make_good_telemetry("HP-SWEEP", "sweep", duration_sec=12.0)), encoding="utf-8"
                )
                log_path.write_text(_make_clean_log(), encoding="utf-8")
                return ProcessResult(0, 1.5, False, log_path, tuple(cmd))

            # Soak
            tel = _make_good_telemetry("HP-SOAK", "soak_5min", duration_sec=300.0)
            (cap_dir / "HP-SOAK-telemetry.json").write_text(json.dumps(tel), encoding="utf-8")
            (cap_dir / "HP-SOAK-materials.json").write_text(
                json.dumps({"schemaVersion": 1, "missingMaterialCount": 0, "missingMaterials": []}),
                encoding="utf-8",
            )
            log_path.write_text(_make_clean_log(), encoding="utf-8")
            return ProcessResult(0, 2.0, False, log_path, tuple(cmd))

        return _runner

    def test_mocked_3_of_3_pipeline_pass_and_baseline_update(self) -> None:
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:3]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = root / "pkg" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b"MZ")
            out_dir = root / "out"
            baselines_dir = root / "baselines"
            report_path = out_dir / "report.json"

            # First seed approved baselines via --mode sweep --update-baselines.
            code_seed, rep_seed = run_pipeline(
                mode="sweep",
                exe_path=exe,
                out_dir=out_dir,
                baselines_dir=baselines_dir,
                report_path=out_dir / "seed_report.json",
                resolution=size,
                update_baselines=True,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code_seed, 0, rep_seed["failures"])
            man_ok, entries, _ = load_baseline_manifest(baselines_dir)
            self.assertTrue(man_ok)
            self.assertEqual(len(entries), 3)

            # Now run full 3/3 pipeline + capture sweep against locked baselines -> PASS!
            code, rep = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=out_dir,
                baselines_dir=baselines_dir,
                report_path=report_path,
                runs=3,
                resolution=size,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code, 0, rep["failures"])
            self.assertEqual(rep["status"], "PASS")
            self.assertTrue(rep["passed"])
            self.assertTrue(rep["hostInputIsolated"])
            self.assertEqual(len(rep["criticalPathRuns"]), 3)
            self.assertEqual(rep["diffArtifacts"], [])
            self.assertEqual(find_pii_leaks(report_path.read_text(encoding="utf-8")), [])

            # Offline --mode verify-only reproduces PASS without launching UE5.
            code_v, rep_v = run_pipeline(
                mode="verify-only",
                exe_path=None,
                out_dir=out_dir,
                baselines_dir=baselines_dir,
                report_path=out_dir / "verify_report.json",
                runs=3,
                resolution=size,
                waypoints=waypoints,
                repo_root=root,
            )
            self.assertEqual(code_v, 0, rep_v["failures"])

    def test_mocked_pipeline_fails_on_perf_hitch_memory_stuck_and_visual_diff(self) -> None:
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = root / "pkg" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b"MZ")
            out_dir = root / "out"
            baselines_dir = root / "baselines"

            # Seed baselines.
            for i, wp in enumerate(waypoints):
                _save_png(out_dir / "seed" / wp.filename, _make_scene_rgb(size[0], size[1], seed=100 + i))
            write_baseline_manifest(
                baselines_dir, out_dir / "seed", waypoints, commit_sha="a" * 40, preset="High", resolution=size
            )

            # Fail 1: visual diff regression emits visual diff PNG artifact.
            code_vis, rep_vis = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=out_dir / "vis",
                baselines_dir=baselines_dir,
                report_path=out_dir / "vis" / "report.json",
                runs=3,
                resolution=size,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size, bad_sweep_frame=True),
                repo_root=root,
            )
            self.assertEqual(code_vis, 1)
            self.assertFalse(rep_vis["criteria"]["captureSweep"])
            self.assertEqual(len(rep_vis["diffArtifacts"]), 1)
            self.assertTrue((root / rep_vis["diffArtifacts"][0]).is_file())

            # Fail 2: > 16.6ms frame time + > 3 hitches/min + >= 5% memory growth + stuck player on run 2.
            code_perf, rep_perf = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=out_dir / "perf",
                baselines_dir=baselines_dir,
                report_path=out_dir / "perf" / "report.json",
                runs=3,
                resolution=size,
                waypoints=waypoints,
                runner=self._make_mock_runner(
                    waypoints, size, fail_run_index=2, slow_frame_ms=19.4, hitch_spike=True, high_mem_growth=True, stuck_hero=True
                ),
                repo_root=root,
            )
            self.assertEqual(code_perf, 1)
            self.assertFalse(rep_perf["criteria"]["stability"])
            self.assertFalse(rep_perf["criteria"]["performance"])
            self.assertFalse(rep_perf["criteria"]["memory"])

            # Fail 3: tampered baseline SHA-256 caught by MANIFEST verification.
            tampered_png = baselines_dir / waypoints[0].filename
            _save_png(tampered_png, _make_scene_rgb(size[0], size[1], seed=999))
            self.assertNotEqual(compute_sha256(tampered_png), load_baseline_manifest(baselines_dir)[1][waypoints[0].filename]["sha256"])
            sweep_eval = evaluate_capture_sweep_artifacts(
                out_dir / "perf" / "sweep",
                out_dir / "perf" / "logs" / "sweep.log",
                baselines_dir,
                out_dir / "tamper_diffs",
                waypoints=waypoints,
                resolution=size,
                thresholds=HardenedThresholds(),
                repo_root=root,
            )
            self.assertFalse(sweep_eval["passed"])
            self.assertTrue(any("SHA-256" in r for r in sweep_eval["waypoints"][0]["reasons"]))

    def test_soak_mode_budget_enforcement_empty_verify_and_run_playtests_hook(self) -> None:
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = root / "pkg" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b"MZ")

            # Standalone soak mode passes and writes a soak report consumable by --soak-report.
            soak_report = root / "soak_out" / "soak_report.json"
            code_soak, rep_soak = run_pipeline(
                mode="soak",
                exe_path=exe,
                out_dir=root / "soak_out",
                baselines_dir=root / "baselines",
                report_path=soak_report,
                resolution=size,
                soak_seconds=300,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code_soak, 0, rep_soak["failures"])
            self.assertTrue(rep_soak["soak"]["passed"])

            # Empty verify-only fails cleanly instead of returning a false PASS.
            code_empty, rep_empty = run_pipeline(
                mode="verify-only",
                exe_path=None,
                out_dir=root / "empty_dir",
                baselines_dir=root / "baselines",
                report_path=root / "empty_report.json",
                repo_root=root,
            )
            self.assertEqual(code_empty, 1)
            self.assertFalse(rep_empty["passed"])

            # Tight speed budget fails speedBudget criterion.
            for i, wp in enumerate(waypoints):
                _save_png(root / "seed" / wp.filename, _make_scene_rgb(size[0], size[1], seed=100 + i))
            write_baseline_manifest(
                root / "baselines", root / "seed", waypoints, commit_sha="b" * 40, preset="High", resolution=size
            )
            code_budget, rep_budget = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=root / "budget_out",
                baselines_dir=root / "baselines",
                report_path=root / "budget_out" / "report.json",
                runs=3,
                resolution=size,
                soak_report_path=soak_report,
                thresholds=HardenedThresholds(budget_sec=0.0001),
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code_budget, 1)
            self.assertFalse(rep_budget["criteria"]["speedBudget"])
            self.assertTrue(rep_budget["criteria"]["soak"])

            # run_playtests.py --hardened delegation hook works non-breakingly.
            from tests.playtest import run_playtests

            rc = run_playtests.main([
                "--hardened",
                "--mode",
                "verify-only",
                "--out-dir",
                str(root / "empty_dir"),
                "--baselines-dir",
                str(root / "baselines"),
                "--report",
                str(root / "hook_report.json"),
            ])
            self.assertEqual(rc, 1)
            self.assertTrue((root / "hook_report.json").is_file())

    def test_solid_band_corruption_detected_without_false_positive_on_sky_gradient(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Half-black GPU readback corruption band.
            corrupt_arr = _make_scene_rgb(256, 192, seed=4)
            corrupt_arr[100:, :, :] = 0
            corrupt_png = _save_png(root / "band.png", corrupt_arr)
            res_bad = check_frame_integrity(corrupt_png, expected_size=(256, 192))
            self.assertFalse(res_bad["passed"])
            self.assertTrue(res_bad["corrupted"])

            # Smooth dusk sky gradient in upper half is NOT flagged as corruption.
            sky = _make_scene_rgb(256, 192, seed=8)
            for y in range(96):
                sky[y, :, 0] = 24 + y // 3
                sky[y, :, 1] = 28 + y // 3
                sky[y, :, 2] = 44 + y // 2
            sky_png = _save_png(root / "sky.png", sky)
            res_ok = check_frame_integrity(sky_png, expected_size=(256, 192))
            self.assertTrue(res_ok["passed"])

    def test_wait_for_gpu_idle_clears_and_times_out_cleanly(self) -> None:
        # Already idle -> returns immediately.
        ok0, elapsed0 = wait_for_gpu_idle(5.0, poll_sec=0.02, lister=lambda: [])
        self.assertTrue(ok0)
        self.assertLess(elapsed0, 0.5)

        # Clears on second poll.
        calls = {"n": 0}

        def _clear_on_second():
            calls["n"] += 1
            return [(1234, "thewindsofmurim.exe")] if calls["n"] == 1 else []

        ok1, _ = wait_for_gpu_idle(2.0, poll_sec=0.02, lister=_clear_on_second)
        self.assertTrue(ok1)
        self.assertEqual(calls["n"], 2)

        # Times out when contender stays alive.
        ok2, elapsed2 = wait_for_gpu_idle(0.08, poll_sec=0.02, lister=lambda: [(9999, "unrealeditor-cmd.exe")])
        self.assertFalse(ok2)
        self.assertGreaterEqual(elapsed2, 0.05)


if __name__ == "__main__":
    unittest.main()
