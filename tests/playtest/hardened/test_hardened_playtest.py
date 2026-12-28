"""Unit tests for the hardened packaged playtest & deterministic capture sweep pipeline."""

from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, Optional, Sequence, Tuple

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
    WEATHER_NAME_BY_CODE,
    build_ue_launch_command,
    discover_packaged_exe,
    evaluate_capture_sweep_artifacts,
    evaluate_critical_path_run_artifacts,
    load_baseline_manifest,
    load_baseline_manifest_provenance,
    main as pipeline_main,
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
    SWEEP_CONDITIONS,
    TICKS_PER_HOUR,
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


def _corrupt_png_idat_crc(path: Path) -> None:
    """Flip one byte inside the PNG IDAT chunk payload so Pillow raises SyntaxError on CRC check."""
    data = bytearray(path.read_bytes())
    offset = 8
    while offset + 8 <= len(data):
        length, chunk_type = struct.unpack(">I4s", data[offset : offset + 8])
        if chunk_type == b"IDAT" and length > 0:
            data[offset + 8 + length // 2] ^= 0xFF
            path.write_bytes(bytes(data))
            return
        offset += 12 + length
    raise AssertionError("PNG missing IDAT chunk")


def _make_clean_log() -> str:
    return "\n".join([
        "[2026.12.27-12.00.00:000][  0]LogInit: Display: Running engine for game: TheWindsOfMurim",
        f"[2026.12.27-12.00.02:100][ 12]LogWorld: {GAME_MAP_MARKER}.L_ShuangjinCrossings",
        f"[2026.12.27-12.00.28:500][920]LogMurimGame: Display: {SCRIPT_PASS_MARKER}",
    ]) + "\n"


def _make_good_material_audit(check_id: str, run_id: str = "RUN_TEST_01") -> Dict[str, object]:
    return {
        "schemaVersion": 1,
        "runId": run_id,
        "checkId": check_id,
        "auditedComponentCount": 3677,
        "auditedSlotCount": 12270,
        "missingMaterialCount": 0,
        "missingMaterials": [],
    }


def _make_good_telemetry(
    check_id: str,
    window_name: str,
    *,
    duration_sec: float = 25.0,
    resolution: Tuple[int, int] = (256, 192),
) -> Dict[str, object]:
    win = {
        "name": window_name,
        "viewportWidth": resolution[0],
        "viewportHeight": resolution[1],
        "backbufferWidth": resolution[0],
        "backbufferHeight": resolution[1],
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
        "viewportWidth": resolution[0],
        "viewportHeight": resolution[1],
        "backbufferWidth": resolution[0],
        "backbufferHeight": resolution[1],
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


def _make_good_meta(
    wp: CaptureWaypoint,
    size: Tuple[int, int],
    *,
    preset: str = "High",
    run_id: str = "HP-SWEEP_testrun1",
) -> Dict[str, object]:
    hour, season, day, weather_code = SWEEP_CONDITIONS[wp.condition]
    x, y, z, yaw, pitch = wp.pose
    return {
        "schemaVersion": 1,
        "runId": run_id,
        "packaged": True,
        "checkId": "HP-SWEEP",
        "filename": wp.filename,
        "expectedWidth": size[0],
        "expectedHeight": size[1],
        "observedViewportWidth": size[0],
        "observedViewportHeight": size[1],
        "observedBackbufferWidth": size[0],
        "observedBackbufferHeight": size[1],
        "graphicsQualityPreset": preset,
        "effectivePreset": preset,
        "cameraPose": {
            "eyeXCm": x,
            "eyeYCm": y,
            "eyeZCm": z,
            "eyeYawDeg": yaw,
            "eyePitchDeg": pitch,
        },
        "clock": {
            "year": 1,
            "season": season,
            "day": day,
            "tickInDay": round(hour * TICKS_PER_HOUR),
            "paused": True,
        },
        "weather": {
            "state": WEATHER_NAME_BY_CODE[weather_code],
        },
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

        jitter = np.clip(base.astype(np.int16) + 2, 0, 255).astype(np.uint8)
        mild = compare_rgb_arrays(base, jitter)
        self.assertTrue(mild["passed"])
        self.assertGreaterEqual(mild["ssim"], 0.995)
        self.assertEqual(mild["changedPixelPct"], 0.0)

        tiny_patch = base.copy()
        tiny_patch[10:20, 10:20] = 255 - tiny_patch[10:20, 10:20]
        local = compare_rgb_arrays(base, tiny_patch)
        self.assertTrue(local["passed"])
        self.assertLess(local["changedPixelPct"], 1.0)

        broken = 255 - base
        bad = compare_rgb_arrays(base, broken)
        self.assertFalse(bad["passed"])
        self.assertLess(bad["ssim"], 0.5)
        self.assertGreater(bad["changedPixelPct"], 80.0)

        self.assertAlmostEqual(compute_ssim_2d(base[:, :, 0], base[:, :, 0]), 1.0, places=6)

    def test_frame_integrity_detects_blank_corrupted_magenta_blocks_and_sidecar_defects(self) -> None:
        wp = DEFAULT_SWEEP_WAYPOINTS[0]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = _save_png(root / "good.png", _make_scene_rgb(256, 192))
            ok_res = check_frame_integrity(good, expected_size=(256, 192), meta=_make_good_meta(wp, (256, 192)))
            self.assertTrue(ok_res["passed"])
            self.assertFalse(ok_res["blank"])
            self.assertFalse(ok_res["corrupted"])
            self.assertFalse(ok_res["missingMaterial"])

            # Resolution mismatch (0px tolerance).
            mismatch = check_frame_integrity(good, expected_size=(257, 192))
            self.assertFalse(mismatch["passed"])
            self.assertTrue(mismatch["corrupted"])

            # All-black, all-white, flat grey.
            for name, arr in (
                ("black.png", np.zeros((192, 256, 3), dtype=np.uint8)),
                ("white.png", np.full((192, 256, 3), 255, dtype=np.uint8)),
                ("flat.png", np.full((192, 256, 3), 120, dtype=np.uint8)),
            ):
                p = _save_png(root / name, arr)
                res = check_frame_integrity(p, expected_size=(256, 192))
                self.assertFalse(res["passed"])
                self.assertTrue(res["blank"])

            # Corrupted truncated PNG.
            corrupt = root / "corrupt.png"
            corrupt.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRtruncated")
            corrupt_res = check_frame_integrity(corrupt, expected_size=(256, 192))
            self.assertFalse(corrupt_res["passed"])
            self.assertTrue(corrupt_res["corrupted"])

            # Localized 140x140 magenta block on a 1080p frame (0.945% pixels) MUST fail integrity!
            hd_arr = _make_scene_rgb(1920, 1080, seed=13)
            hd_arr[100:240, 200:340] = [255, 0, 255]
            hd_mag = _save_png(root / "hd_mag_140.png", hd_arr)
            hd_res = check_frame_integrity(hd_mag, expected_size=(1920, 1080))
            self.assertFalse(hd_res["passed"])
            self.assertTrue(hd_res["corrupted"])
            self.assertTrue(hd_res["magentaBlockDetected"])

            # Even a tiny 40x40 magenta block (0.077% of 1080p) is caught by the contiguous block detector.
            hd_small = _make_scene_rgb(1920, 1080, seed=14)
            hd_small[50:90, 50:90] = [255, 0, 255]
            hd_small_png = _save_png(root / "hd_mag_40.png", hd_small)
            hd_small_res = check_frame_integrity(hd_small_png, expected_size=(1920, 1080))
            self.assertFalse(hd_small_res["passed"])
            self.assertTrue(hd_small_res["corrupted"])
            self.assertTrue(hd_small_res["magentaBlockDetected"])

            # Sidecar missingMaterialCount > 0, == -1 (unaudited), and absent ({}) all fail closed!
            bad_pos = _make_good_meta(wp, (256, 192))
            bad_pos["missingMaterialCount"] = 2
            bad_pos["missingMaterials"] = ["WallActor.StaticMeshComponent0[0]=WorldGridMaterial"]
            res_pos = check_frame_integrity(good, expected_size=(256, 192), meta=bad_pos, require_sidecar=True)
            self.assertFalse(res_pos["passed"])
            self.assertTrue(res_pos["missingMaterial"])

            bad_neg = _make_good_meta(wp, (256, 192))
            bad_neg["missingMaterialCount"] = -1
            res_neg = check_frame_integrity(good, expected_size=(256, 192), meta=bad_neg, require_sidecar=True)
            self.assertFalse(res_neg["passed"])
            self.assertTrue(res_neg["missingMaterial"])

            res_empty = check_frame_integrity(good, expected_size=(256, 192), meta={}, require_sidecar=True)
            self.assertFalse(res_empty["passed"])
            self.assertTrue(res_empty["missingMaterial"])

    def test_worldgrid_detector_catches_checkerboard_and_ignores_real_stone_and_timber(self) -> None:
        arr = _make_scene_rgb(256, 192, seed=21)
        yy, xx = np.mgrid[0:128, 0:128]
        checker = ((xx // 16 + yy // 16) % 2 == 0)
        patch = np.where(checker[:, :, None], 162, 114).astype(np.uint8)
        arr[0:128, 0:128] = np.repeat(patch, 3, axis=2)
        det = detect_worldgrid_checkerboard(arr)
        self.assertTrue(det["detected"])
        self.assertGreaterEqual(det["flaggedTiles"], 2)

        rng = np.random.default_rng(99)
        stone = np.clip(rng.normal(138.0, 22.0, (192, 256)), 96, 184).astype(np.uint8)
        stone_rgb = np.stack([stone, stone, stone], axis=2)
        self.assertFalse(detect_worldgrid_checkerboard(stone_rgb)["detected"])

        slats = np.where((np.arange(192)[:, None] // 12) % 2 == 0, 155, 118).astype(np.uint8)
        slats_rgb = np.broadcast_to(slats[:, :, None], (192, 256, 3)).copy()
        self.assertFalse(detect_worldgrid_checkerboard(slats_rgb)["detected"])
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

            self.assertTrue(
                generate_visual_diff(None, b, root / "diff_missing.png", waypoint_name="shrine").is_file()
            )
            self.assertTrue(
                generate_visual_diff(a, c, root / "diff_mismatch.png", waypoint_name="tower").is_file()
            )


class TestLogAuditorAndPii(unittest.TestCase):
    def test_clean_log_passes_and_all_ue_fatal_and_error_categories_fail(self) -> None:
        clean = audit_log_text(_make_clean_log(), exit_code=0)
        self.assertTrue(clean["passed"])
        self.assertEqual(clean["crashCount"], 0)
        self.assertEqual(clean["ensureCount"], 0)
        self.assertEqual(clean["fatalLogCount"], 0)
        self.assertEqual(clean["missingMaterialCount"], 0)

        bad_log = "\n".join([
            f"LogWorld: {GAME_MAP_MARKER}.L_ShuangjinCrossings",
            "LogOutputDevice: Error: Ensure condition failed: Ptr != nullptr",
            "LogMurimGame: Error: Hero controller missing",
            "LogD3D12RHI: Error: Device lost during present",
            "LogMurimGame: Warning: Playtest assertion failed: assert_hero (stuck)",
            "LogMaterial: Warning: DefaultMaterial will be used for rendering",
            "LogMurimGame: Warning: Playtest hero stuck detected",
            f"LogMurimGame: Display: {SCRIPT_FAIL_MARKER}",
        ])
        audited = audit_log_text(bad_log, exit_code=0)
        self.assertFalse(audited["passed"])
        self.assertEqual(audited["crashCount"], 0)
        self.assertEqual(audited["ensureCount"], 1)
        self.assertEqual(audited["fatalLogCount"], 3)
        self.assertEqual(audited["missingMaterialCount"], 1)
        self.assertEqual(audited["stuckWarningCount"], 1)
        self.assertTrue(audited["scriptFinishedFail"])

        # UE category Fatal severity MUST fail even with clean script pass markers (Round 1 Codex regression).
        renderer_fatal = "LogRenderer: Fatal: Unable to submit frame\n" + _make_clean_log()
        rf_audited = audit_log_text(renderer_fatal, exit_code=0)
        self.assertFalse(rf_audited["passed"])
        self.assertEqual(rf_audited["crashCount"], 1)

        crashed = audit_log_text("LogWindows: Error: Fatal error: Access violation", exit_code=3)
        self.assertFalse(crashed["passed"])
        self.assertEqual(crashed["crashCount"], 2)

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

    def test_pii_sanitization_redacts_case_insensitive_windows_and_unix_paths(self) -> None:
        samples = [
            r"Failed loading C:\Users\example\project\file.json",
            r"Failed loading c:\users\Alice\project\file.json",
            r"Failed loading D:/USERS/Bob/dev/log.txt",
            r"Failed loading /Users/alice/dev/log.txt",
        ]
        for sample in samples:
            self.assertTrue(find_pii_leaks(sample), f"failed to detect PII in {sample}")
            sanitized = sanitize_text(sample)
            self.assertEqual(find_pii_leaks(sanitized), [])
            self.assertIn("<redacted>", sanitized)

        tree = {"nested": [{"msg": s} for s in samples]}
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
        self.assertIn("inject_key", soak_ops[:reset_idx])
        self.assertIn("force_weather", soak_ops[:reset_idx])

        sweep = build_capture_sweep_script()
        sweep_raw = serialize_script_compact(sweep)
        self.assertLess(len(sweep_raw.encode("utf-8")), MAX_SCRIPT_BYTES)
        self.assertTrue(sweep["deterministic"])
        self.assertEqual(len(DEFAULT_SWEEP_WAYPOINTS), 15)
        districts = {wp.district for wp in DEFAULT_SWEEP_WAYPOINTS}
        for d in ("D1", "D2", "D3", "D4", "D5", "D6"):
            self.assertIn(d, districts)


class TestHardenedPipeline(unittest.TestCase):
    def _make_fake_exe(self, root: Path, content: bytes = b"MZ-DEV-BUILD") -> Path:
        exe = root / "pkg" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(content)
        return exe

    def _make_mock_runner(
        self,
        waypoints: Sequence[CaptureWaypoint],
        size: Tuple[int, int],
        *,
        preset: str = "High",
        fail_run_index: int = 0,
        bad_sweep_frame: bool = False,
        corrupt_idat_frame: bool = False,
        high_mem_growth: bool = False,
        hitch_spike: bool = False,
        stuck_hero: bool = False,
        slow_frame_ms: float = 0.0,
        soak_measured_sec: Optional[float] = None,
    ):
        call_counter = {"crit": 0}

        def _runner(cmd: Sequence[str], cwd: Path, log_path: Path, timeout_sec: float) -> ProcessResult:
            _ = timeout_sec
            script_arg = next(a.split("=", 1)[1] for a in cmd if a.startswith("-PlaytestScript="))
            run_id = next(a.split("=", 1)[1] for a in cmd if a.startswith("-PlaytestRunId="))
            script_doc = json.loads((cwd / script_arg).read_text(encoding="utf-8"))
            check_id = str(script_doc["id"])
            cap_dir = cwd / "Saved" / "PlaytestCaptures"
            cap_dir.mkdir(parents=True, exist_ok=True)
            log_path.parent.mkdir(parents=True, exist_ok=True)

            if check_id.startswith("HP-CRIT-"):
                call_counter["crit"] += 1
                idx = call_counter["crit"]
                tel = _make_good_telemetry(check_id, "critical_path", duration_sec=25.0, resolution=size)
                if idx == fail_run_index:
                    if high_mem_growth:
                        tel["memoryNetGrowthPct"] = 7.4
                        tel["windows"][0]["memoryNetGrowthPct"] = 7.4
                        tel["windows"][0]["memoryEndMiB"] = 2577.6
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
                    json.dumps(_make_good_material_audit(check_id, run_id)), encoding="utf-8"
                )
                log_path.write_text(_make_clean_log(), encoding="utf-8")
                return ProcessResult(0, 1.0, False, log_path, tuple(cmd))

            if check_id == "HP-SWEEP":
                for i, wp in enumerate(waypoints):
                    rgb = _make_scene_rgb(size[0], size[1], seed=100 + i)
                    if bad_sweep_frame and i == 0:
                        rgb = 255 - rgb
                    png_path = _save_png(cap_dir / wp.filename, rgb)
                    if corrupt_idat_frame and i == 0:
                        _corrupt_png_idat_crc(png_path)
                    png_path.with_suffix(".meta.json").write_text(
                        json.dumps(_make_good_meta(wp, size, preset=preset, run_id=run_id)), encoding="utf-8"
                    )
                (cap_dir / "HP-SWEEP-materials.json").write_text(
                    json.dumps(_make_good_material_audit("HP-SWEEP", run_id)), encoding="utf-8"
                )
                (cap_dir / "HP-SWEEP-telemetry.json").write_text(
                    json.dumps(_make_good_telemetry("HP-SWEEP", "sweep", duration_sec=12.0, resolution=size)),
                    encoding="utf-8",
                )
                log_path.write_text(_make_clean_log(), encoding="utf-8")
                return ProcessResult(0, 1.5, False, log_path, tuple(cmd))

            # Soak
            dur = float(soak_measured_sec) if soak_measured_sec is not None else 301.5
            tel = _make_good_telemetry("HP-SOAK", "soak_5min", duration_sec=dur, resolution=size)
            (cap_dir / "HP-SOAK-telemetry.json").write_text(json.dumps(tel), encoding="utf-8")
            (cap_dir / "HP-SOAK-materials.json").write_text(
                json.dumps(_make_good_material_audit("HP-SOAK", run_id)), encoding="utf-8"
            )
            log_path.write_text(_make_clean_log(), encoding="utf-8")
            return ProcessResult(0, 2.0, False, log_path, tuple(cmd))

        return _runner

    def test_exe_resolution_receipt_matching_and_launch_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ship = root / "TheWindsOfMurim-Win64-Shipping.exe"
            ship.write_bytes(b"MZ")
            self.assertIsNone(resolve_packaged_dev_exe(ship))

            dev = self._make_fake_exe(root)
            self.assertEqual(resolve_packaged_dev_exe(dev), dev)

            # Receipt-matching prefers the archive whose gameModuleSha256 matches package.json over a newer archive.
            env_root = root / "build_drive"
            (root / ".env.local").write_text(f'TWOM_UE_DDC_DIR="{(env_root / "DDC").as_posix()}"\n', encoding="utf-8")
            old_exe = env_root / "archive-good" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            new_exe = env_root / "archive-newer-foreign" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            old_exe.parent.mkdir(parents=True)
            new_exe.parent.mkdir(parents=True)
            old_exe.write_bytes(b"GOOD-MATCHED-EXE")
            new_exe.write_bytes(b"FOREIGN-NEWER-EXE")
            receipt_dir = root / "Saved" / "Crossings"
            receipt_dir.mkdir(parents=True)
            (receipt_dir / "package.json").write_text(
                json.dumps({"gameModuleSha256": compute_sha256(old_exe)}), encoding="utf-8"
            )
            self.assertEqual(discover_packaged_exe(None, repo_root=root), old_exe)

            cmd_rt = build_ue_launch_command(dev, "Saved/PlaytestHardened/s.json", "r1", deterministic=False)
            for flag in ("-RenderOffscreen", "-MurimNoCursorWarp", "-unattended", "-nosound", "-nosplash", "-stdout"):
                self.assertIn(flag, cmd_rt)
            self.assertNotIn("-usefixedtimestep", cmd_rt)

            cmd_det = build_ue_launch_command(dev, "Saved/PlaytestHardened/s.json", "r2", deterministic=True)
            self.assertIn("-usefixedtimestep", cmd_det)
            self.assertIn("-Deterministic", cmd_det)

    def test_full_certified_pipeline_with_revalidated_soak_and_honest_manifest_provenance(self) -> None:
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:3]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._make_fake_exe(root)
            out_dir = root / "out"
            baselines_dir = root / "baselines"

            # 1. Seed self-seeded regression baselines via --mode sweep --update-baselines.
            code_seed, rep_seed = run_pipeline(
                mode="sweep",
                exe_path=exe,
                out_dir=out_dir / "seed",
                baselines_dir=baselines_dir,
                report_path=out_dir / "seed_report.json",
                resolution=size,
                update_baselines=True,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code_seed, 0, rep_seed["failures"])
            self.assertIsNone(rep_seed["criteria"]["stability"])
            self.assertIsNone(rep_seed["criteria"]["soak"])
            self.assertIsNone(rep_seed["budgetPassed"])
            man_ok, entries, _ = load_baseline_manifest(baselines_dir)
            self.assertTrue(man_ok)
            self.assertEqual(len(entries), 3)
            manifest_raw = json.loads((baselines_dir / "MANIFEST.json").read_text(encoding="utf-8"))
            self.assertNotIn("approvedCommitSha", manifest_raw)
            self.assertEqual(manifest_raw["baselineStatus"], "self-seeded-regression-reference")
            self.assertIsNone(manifest_raw["approvalRecord"])
            self.assertEqual(manifest_raw["executableSha256"], compute_sha256(exe))
            prov = load_baseline_manifest_provenance(baselines_dir)
            self.assertEqual(prov["baselineStatus"], "self-seeded-regression-reference")

            # 2. Produce standalone 300s soak report -> unexecuted criteria MUST be null, budgetPassed MUST be null.
            soak_report = out_dir / "soak_report.json"
            code_soak, rep_soak = run_pipeline(
                mode="soak",
                exe_path=exe,
                out_dir=out_dir / "soak_run",
                baselines_dir=baselines_dir,
                report_path=soak_report,
                resolution=size,
                soak_seconds=300,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code_soak, 0, rep_soak["failures"])
            self.assertEqual(rep_soak["status"], "PASS")
            self.assertIsNone(rep_soak["criteria"]["captureSweep"])
            self.assertIsNone(rep_soak["criteria"]["speedBudget"])
            self.assertIsNone(rep_soak["budgetPassed"])

            # 3. Full 3/3 pipeline + capture sweep + provenance-matched soak -> PASS!
            report_path = out_dir / "report.json"
            code, rep = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=out_dir / "final",
                baselines_dir=baselines_dir,
                report_path=report_path,
                runs=3,
                resolution=size,
                soak_report_path=soak_report,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code, 0, rep["failures"])
            self.assertEqual(rep["status"], "PASS")
            self.assertTrue(rep["passed"])
            self.assertTrue(rep["hostInputIsolated"])
            self.assertEqual(rep["hostInputIsolation"]["mode"], "offscreen_hidden_configured")
            self.assertTrue(all(v is True for v in rep["criteria"].values()))
            self.assertEqual(find_pii_leaks(report_path.read_text(encoding="utf-8")), [])

            # 4. Offline verify-only with matching soak report -> PASS and hostInputIsolated is None (not hardcoded true!).
            code_v, rep_v = run_pipeline(
                mode="verify-only",
                exe_path=None,
                out_dir=out_dir / "final",
                baselines_dir=baselines_dir,
                report_path=out_dir / "verify_report.json",
                runs=3,
                resolution=size,
                soak_report_path=soak_report,
                waypoints=waypoints,
                repo_root=root,
            )
            self.assertEqual(code_v, 0, rep_v["failures"])
            self.assertIsNone(rep_v["hostInputIsolated"])
            self.assertEqual(rep_v["hostInputIsolation"]["mode"], "offline_verify_only")

    def test_false_pass_regressions_all_blocked(self) -> None:
        """Regression suite for all Round 1 Council B1 / Codex Critical false-PASS vectors."""
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._make_fake_exe(root)
            baselines_dir = root / "baselines"
            for i, wp in enumerate(waypoints):
                _save_png(root / "seed" / wp.filename, _make_scene_rgb(size[0], size[1], seed=100 + i))
            write_baseline_manifest(
                baselines_dir, root / "seed", waypoints, commit_sha="a" * 40, preset="High", resolution=size
            )

            # Case 1: Default --mode pipeline with NO soak -> MUST be INCOMPLETE, criteria.soak=None, exit 1.
            code1, rep1 = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=root / "c1",
                baselines_dir=baselines_dir,
                report_path=root / "c1" / "report.json",
                runs=3,
                resolution=size,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code1, 1)
            self.assertEqual(rep1["status"], "INCOMPLETE")
            self.assertFalse(rep1["passed"])
            self.assertIsNone(rep1["criteria"]["soak"])

            # Case 2: --soak-report pointing to a capture-sweep report -> FAIL!
            sweep_rep = root / "sweep_only.json"
            run_pipeline(
                mode="sweep",
                exe_path=exe,
                out_dir=root / "c2_sweep",
                baselines_dir=baselines_dir,
                report_path=sweep_rep,
                resolution=size,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            code2, rep2 = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=root / "c2",
                baselines_dir=baselines_dir,
                report_path=root / "c2" / "report.json",
                runs=3,
                resolution=size,
                soak_report_path=sweep_rep,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code2, 1)
            self.assertEqual(rep2["status"], "FAIL")
            self.assertFalse(rep2["criteria"]["soak"])

            # Case 3: --soak-report containing only {"passed": true} -> FAIL!
            stub_soak = root / "stub_soak.json"
            stub_soak.write_text(json.dumps({"passed": True}), encoding="utf-8")
            code3, rep3 = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=root / "c3",
                baselines_dir=baselines_dir,
                report_path=root / "c3" / "report.json",
                runs=3,
                resolution=size,
                soak_report_path=stub_soak,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code3, 1)
            self.assertEqual(rep3["status"], "FAIL")
            self.assertFalse(rep3["criteria"]["soak"])

            # Case 4: Real soak report edited to 5s / 99ms / 80% memory growth while keeping passed=true -> FAIL!
            good_soak_path = root / "good_soak.json"
            run_pipeline(
                mode="soak",
                exe_path=exe,
                out_dir=root / "c4_soak",
                baselines_dir=baselines_dir,
                report_path=good_soak_path,
                resolution=size,
                soak_seconds=300,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            tampered_doc = json.loads(good_soak_path.read_text(encoding="utf-8"))
            tampered_doc["soak"]["performance"]["wallDurationSec"] = 5.0
            tampered_doc["soak"]["performance"]["meanWallFrameMs"] = 99.0
            tampered_doc["soak"]["performance"]["memoryNetGrowthPct"] = 80.0
            tampered_doc["soak"]["performance"]["memoryEndMiB"] = 4320.0
            tampered_path = root / "tampered_soak.json"
            tampered_path.write_text(json.dumps(tampered_doc), encoding="utf-8")
            code4, rep4 = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=root / "c4",
                baselines_dir=baselines_dir,
                report_path=root / "c4" / "report.json",
                runs=3,
                resolution=size,
                soak_report_path=tampered_path,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code4, 1)
            self.assertEqual(rep4["status"], "FAIL")
            self.assertFalse(rep4["criteria"]["soak"])

            # Case 5: Shortened soak (--mode soak --soak-seconds 10 with 9s telemetry) -> FAIL against 300s target!
            code5, rep5 = run_pipeline(
                mode="soak",
                exe_path=exe,
                out_dir=root / "c5_soak",
                baselines_dir=baselines_dir,
                report_path=root / "c5_soak_report.json",
                resolution=size,
                soak_seconds=10,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size, soak_measured_sec=9.0),
                repo_root=root,
            )
            self.assertEqual(code5, 1)
            self.assertEqual(rep5["status"], "FAIL")
            self.assertEqual(rep5["thresholds"]["minSoakDurationSec"], 300.0)

            # Case 6: Provenance mismatch (different executable SHA-256) rejects external soak report!
            other_exe = self._make_fake_exe(root / "other", content=b"DIFFERENT-BINARY")
            code6, rep6 = run_pipeline(
                mode="pipeline",
                exe_path=other_exe,
                out_dir=root / "c6",
                baselines_dir=baselines_dir,
                report_path=root / "c6" / "report.json",
                runs=3,
                resolution=size,
                soak_report_path=good_soak_path,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code6, 1)
            self.assertEqual(rep6["status"], "FAIL")
            self.assertTrue(any("executableSha256" in f for f in rep6["failures"]))

            # Case 7: --runs 1 does NOT lower requiredConsecutiveRuns below 3 -> INCOMPLETE!
            code7, rep7 = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=root / "c7",
                baselines_dir=baselines_dir,
                report_path=root / "c7" / "report.json",
                runs=1,
                resolution=size,
                soak_report_path=good_soak_path,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code7, 1)
            self.assertEqual(rep7["status"], "INCOMPLETE")
            self.assertFalse(rep7["criteria"]["stability"])
            self.assertEqual(rep7["thresholds"]["requiredConsecutiveRuns"], 3)

    def test_idat_crc_corrupted_png_emits_fail_report_and_diff_artifact_without_crashing(self) -> None:
        """Regression for Round 1 Codex High: IDAT CRC SyntaxError must NOT abort reporting."""
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._make_fake_exe(root)
            baselines_dir = root / "baselines"
            for i, wp in enumerate(waypoints):
                _save_png(root / "seed" / wp.filename, _make_scene_rgb(size[0], size[1], seed=100 + i))
            write_baseline_manifest(
                baselines_dir, root / "seed", waypoints, commit_sha="c" * 40, preset="High", resolution=size
            )

            report_path = root / "crc_out" / "report.json"
            code, rep = run_pipeline(
                mode="sweep",
                exe_path=exe,
                out_dir=root / "crc_out",
                baselines_dir=baselines_dir,
                report_path=report_path,
                resolution=size,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size, corrupt_idat_frame=True),
                repo_root=root,
            )
            self.assertEqual(code, 1)
            self.assertEqual(rep["status"], "FAIL")
            self.assertTrue(report_path.is_file())
            self.assertEqual(rep["captureSweep"]["corruptedFrames"], 1)
            self.assertEqual(len(rep["diffArtifacts"]), 1)
            diff_file = root / rep["diffArtifacts"][0]
            self.assertTrue(diff_file.is_file())
            with Image.open(diff_file) as img:
                self.assertEqual(img.format, "PNG")

    def test_capture_and_material_audits_fail_closed_on_missing_or_spoofed_evidence(self) -> None:
        """Regression for Round 1 Claude B2 & Codex High capture/sidecar/material fail-open defects."""
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baselines_dir = root / "baselines"
            sweep_dir = root / "sweep"
            log_path = root / "logs" / "sweep.log"
            log_path.parent.mkdir(parents=True)

            def _reset_valid_sweep() -> None:
                log_path.write_text(_make_clean_log(), encoding="utf-8")
                for i, wp in enumerate(waypoints):
                    rgb = _make_scene_rgb(size[0], size[1], seed=200 + i)
                    _save_png(root / "seed" / wp.filename, rgb)
                    _save_png(sweep_dir / wp.filename, rgb)
                    (sweep_dir / wp.filename).with_suffix(".meta.json").write_text(
                        json.dumps(_make_good_meta(wp, size, run_id="RUN_VALID")), encoding="utf-8"
                    )
                write_baseline_manifest(
                    baselines_dir, root / "seed", waypoints, commit_sha="d" * 40, preset="High", resolution=size
                )
                (sweep_dir / "HP-SWEEP-materials.json").write_text(
                    json.dumps(_make_good_material_audit("HP-SWEEP", "RUN_VALID")), encoding="utf-8"
                )
                (sweep_dir / "HP-SWEEP-telemetry.json").write_text(
                    json.dumps(_make_good_telemetry("HP-SWEEP", "sweep", duration_sec=10.0, resolution=size)),
                    encoding="utf-8",
                )

            _reset_valid_sweep()
            ok = evaluate_capture_sweep_artifacts(
                sweep_dir, log_path, baselines_dir, root / "d0", waypoints=waypoints, resolution=size, repo_root=root
            )
            self.assertTrue(ok["passed"], ok["reasons"])

            # 1. Delete HP-SWEEP-materials.json and HP-SWEEP-telemetry.json + empty sidecars -> FAIL!
            (sweep_dir / "HP-SWEEP-materials.json").unlink()
            (sweep_dir / "HP-SWEEP-telemetry.json").unlink()
            for wp in waypoints:
                (sweep_dir / wp.filename).with_suffix(".meta.json").write_text("{}", encoding="utf-8")
            bad_missing = evaluate_capture_sweep_artifacts(
                sweep_dir, log_path, baselines_dir, root / "d1", waypoints=waypoints, resolution=size, repo_root=root
            )
            self.assertFalse(bad_missing["passed"])
            self.assertEqual(bad_missing["missingMaterialFrames"], 2)

            # 2. Wrong camera pose -> FAIL!
            _reset_valid_sweep()
            m0 = _make_good_meta(waypoints[0], size, run_id="RUN_VALID")
            m0["cameraPose"]["eyeXCm"] += 250.0
            (sweep_dir / waypoints[0].filename).with_suffix(".meta.json").write_text(json.dumps(m0), encoding="utf-8")
            bad_pose = evaluate_capture_sweep_artifacts(
                sweep_dir, log_path, baselines_dir, root / "d2", waypoints=waypoints, resolution=size, repo_root=root
            )
            self.assertFalse(bad_pose["passed"])
            self.assertTrue(any("cameraPose" in r for r in bad_pose["waypoints"][0]["reasons"]))

            # 3. packaged=false -> FAIL!
            _reset_valid_sweep()
            m0 = _make_good_meta(waypoints[0], size, run_id="RUN_VALID")
            m0["packaged"] = False
            (sweep_dir / waypoints[0].filename).with_suffix(".meta.json").write_text(json.dumps(m0), encoding="utf-8")
            bad_pkg = evaluate_capture_sweep_artifacts(
                sweep_dir, log_path, baselines_dir, root / "d3", waypoints=waypoints, resolution=size, repo_root=root
            )
            self.assertFalse(bad_pkg["passed"])

            # 4. Zero audited slots in HP-SWEEP-materials.json -> FAIL!
            _reset_valid_sweep()
            mat0 = _make_good_material_audit("HP-SWEEP", "RUN_VALID")
            mat0["auditedSlotCount"] = 0
            (sweep_dir / "HP-SWEEP-materials.json").write_text(json.dumps(mat0), encoding="utf-8")
            bad_slots = evaluate_capture_sweep_artifacts(
                sweep_dir, log_path, baselines_dir, root / "d4", waypoints=waypoints, resolution=size, repo_root=root
            )
            self.assertFalse(bad_slots["passed"])

            # 5. Mismatched runId across sidecars -> FAIL!
            _reset_valid_sweep()
            m1 = _make_good_meta(waypoints[1], size, run_id="RUN_OTHER")
            (sweep_dir / waypoints[1].filename).with_suffix(".meta.json").write_text(json.dumps(m1), encoding="utf-8")
            bad_runid = evaluate_capture_sweep_artifacts(
                sweep_dir, log_path, baselines_dir, root / "d5", waypoints=waypoints, resolution=size, repo_root=root
            )
            self.assertFalse(bad_runid["passed"])

    def test_perf_evaluator_rejects_wrong_window_zero_frames_legacy_fallback_and_wrong_resolution(self) -> None:
        """Regression for Round 1 Codex High performance evaluator fail-open bugs."""
        size = (1920, 1080)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = root / "crit_01"
            run_dir.mkdir()
            log_path = root / "crit_01.log"
            log_path.write_text(_make_clean_log(), encoding="utf-8")
            (run_dir / "HP-CRIT-01-materials.json").write_text(
                json.dumps(_make_good_material_audit("HP-CRIT-01")), encoding="utf-8"
            )

            # 1. Wrong named window with 0 frames and 0 duration -> MUST FAIL!
            tel_wrong_win = _make_good_telemetry("HP-CRIT-01", "wrong_window", duration_sec=0.0, resolution=size)
            (run_dir / "HP-CRIT-01-telemetry.json").write_text(json.dumps(tel_wrong_win), encoding="utf-8")
            r1 = evaluate_critical_path_run_artifacts(1, run_dir, log_path, resolution=size, repo_root=root)
            self.assertFalse(r1["passed"])
            self.assertTrue(any("critical_path" in reason for reason in r1["performance"]["reasons"]))

            # 2. Named window present, but 0 frames and 0 duration -> MUST FAIL!
            tel_zero = _make_good_telemetry("HP-CRIT-01", "critical_path", duration_sec=0.0, resolution=size)
            (run_dir / "HP-CRIT-01-telemetry.json").write_text(json.dumps(tel_zero), encoding="utf-8")
            r2 = evaluate_critical_path_run_artifacts(1, run_dir, log_path, resolution=size, repo_root=root)
            self.assertFalse(r2["passed"])

            # 3. Legacy meanFrameMs only (missing meanWallFrameMs) -> MUST FAIL!
            tel_legacy = _make_good_telemetry("HP-CRIT-01", "critical_path", duration_sec=25.0, resolution=size)
            del tel_legacy["windows"][0]["meanWallFrameMs"]
            tel_legacy["windows"][0]["meanFrameMs"] = 8.0
            (run_dir / "HP-CRIT-01-telemetry.json").write_text(json.dumps(tel_legacy), encoding="utf-8")
            r3 = evaluate_critical_path_run_artifacts(1, run_dir, log_path, resolution=size, repo_root=root)
            self.assertFalse(r3["passed"])

            # 4. Wrong actual resolution (1280x720 vs expected 1920x1080) -> MUST FAIL!
            tel_720p = _make_good_telemetry("HP-CRIT-01", "critical_path", duration_sec=25.0, resolution=(1280, 720))
            (run_dir / "HP-CRIT-01-telemetry.json").write_text(json.dumps(tel_720p), encoding="utf-8")
            r4 = evaluate_critical_path_run_artifacts(1, run_dir, log_path, resolution=size, repo_root=root)
            self.assertFalse(r4["passed"])

            # 5. Unaudited missingMaterialCount=-1 in telemetry -> MUST FAIL!
            tel_un = _make_good_telemetry("HP-CRIT-01", "critical_path", duration_sec=25.0, resolution=size)
            tel_un["missingMaterialCount"] = -1
            (run_dir / "HP-CRIT-01-telemetry.json").write_text(json.dumps(tel_un), encoding="utf-8")
            r5 = evaluate_critical_path_run_artifacts(1, run_dir, log_path, resolution=size, repo_root=root)
            self.assertFalse(r5["passed"])

    def test_mocked_pipeline_fails_on_perf_hitch_memory_stuck_and_visual_diff(self) -> None:
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._make_fake_exe(root)
            out_dir = root / "out"
            baselines_dir = root / "baselines"

            for i, wp in enumerate(waypoints):
                _save_png(out_dir / "seed" / wp.filename, _make_scene_rgb(size[0], size[1], seed=100 + i))
            write_baseline_manifest(
                baselines_dir, out_dir / "seed", waypoints, commit_sha="a" * 40, preset="High", resolution=size
            )
            soak_report = out_dir / "soak_report.json"
            run_pipeline(
                mode="soak",
                exe_path=exe,
                out_dir=out_dir / "soak_run",
                baselines_dir=baselines_dir,
                report_path=soak_report,
                resolution=size,
                soak_seconds=300,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )

            # Visual diff regression emits visual diff PNG artifact.
            code_vis, rep_vis = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=out_dir / "vis",
                baselines_dir=baselines_dir,
                report_path=out_dir / "vis" / "report.json",
                runs=3,
                resolution=size,
                soak_report_path=soak_report,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size, bad_sweep_frame=True),
                repo_root=root,
            )
            self.assertEqual(code_vis, 1)
            self.assertFalse(rep_vis["criteria"]["captureSweep"])
            self.assertEqual(len(rep_vis["diffArtifacts"]), 1)
            self.assertTrue((root / rep_vis["diffArtifacts"][0]).is_file())

            # > 16.6ms frame time + > 3 hitches/min + >= 5% memory growth + stuck player on run 2.
            code_perf, rep_perf = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=out_dir / "perf",
                baselines_dir=baselines_dir,
                report_path=out_dir / "perf" / "report.json",
                runs=3,
                resolution=size,
                soak_report_path=soak_report,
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

            # Tampered baseline SHA-256 caught by MANIFEST verification.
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

    def test_budget_enforcement_empty_verify_and_run_playtests_hook(self) -> None:
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._make_fake_exe(root)
            soak_report = root / "soak_out" / "soak_report.json"
            code_soak, _ = run_pipeline(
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
            self.assertEqual(code_soak, 0)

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

            # CLI main() rejects --runs 1 from passing full 3/3 stability.
            self.assertEqual(
                pipeline_main([
                    "--mode", "verify-only",
                    "--out-dir", str(root / "empty_dir"),
                    "--baselines-dir", str(root / "baselines"),
                    "--report", str(root / "cli_empty.json"),
                ]),
                1,
            )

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
            corrupt_arr = _make_scene_rgb(256, 192, seed=4)
            corrupt_arr[100:, :, :] = 0
            corrupt_png = _save_png(root / "band.png", corrupt_arr)
            res_bad = check_frame_integrity(corrupt_png, expected_size=(256, 192))
            self.assertFalse(res_bad["passed"])
            self.assertTrue(res_bad["corrupted"])

            sky = _make_scene_rgb(256, 192, seed=8)
            for y in range(96):
                sky[y, :, 0] = 24 + y // 3
                sky[y, :, 1] = 28 + y // 3
                sky[y, :, 2] = 44 + y // 2
            sky_png = _save_png(root / "sky.png", sky)
            res_ok = check_frame_integrity(sky_png, expected_size=(256, 192))
            self.assertTrue(res_ok["passed"])

    def test_wait_for_gpu_idle_clears_and_times_out_cleanly(self) -> None:
        ok0, elapsed0 = wait_for_gpu_idle(5.0, poll_sec=0.02, lister=lambda: [])
        self.assertTrue(ok0)
        self.assertLess(elapsed0, 0.5)

        calls = {"n": 0}

        def _clear_on_second():
            calls["n"] += 1
            return [(1234, "thewindsofmurim.exe")] if calls["n"] == 1 else []

        ok1, _ = wait_for_gpu_idle(2.0, poll_sec=0.02, lister=_clear_on_second)
        self.assertTrue(ok1)
        self.assertEqual(calls["n"], 2)

        ok2, elapsed2 = wait_for_gpu_idle(0.08, poll_sec=0.02, lister=lambda: [(9999, "unrealeditor-cmd.exe")])
        self.assertFalse(ok2)
        self.assertGreaterEqual(elapsed2, 0.05)


if __name__ == "__main__":
    unittest.main()
