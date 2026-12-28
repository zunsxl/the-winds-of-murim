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
    summarize_log_audits,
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
from tests.playtest.hardened.provenance import compute_source_digest  # noqa: E402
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


def _make_good_material_audit(check_id: str, run_id: Optional[str] = None) -> Dict[str, object]:
    return {
        "schemaVersion": 1,
        "runId": run_id or f"{check_id}_test0001",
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
    mean_frame_ms: float = 12.5,
) -> Dict[str, object]:
    frames = max(0, int(round((duration_sec * 1000.0) / mean_frame_ms))) if duration_sec > 0.0 else 0
    actual_mean = round((duration_sec * 1000.0) / frames, 3) if frames > 0 else 0.0
    win = {
        "name": window_name,
        "viewportWidth": resolution[0],
        "viewportHeight": resolution[1],
        "backbufferWidth": resolution[0],
        "backbufferHeight": resolution[1],
        "wallFrameCount": frames,
        "wallDurationSec": duration_sec,
        "meanWallFrameMs": actual_mean,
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

            mismatch = check_frame_integrity(good, expected_size=(257, 192))
            self.assertFalse(mismatch["passed"])
            self.assertTrue(mismatch["corrupted"])

            for name, arr in (
                ("black.png", np.zeros((192, 256, 3), dtype=np.uint8)),
                ("white.png", np.full((192, 256, 3), 255, dtype=np.uint8)),
                ("flat.png", np.full((192, 256, 3), 120, dtype=np.uint8)),
            ):
                p = _save_png(root / name, arr)
                res = check_frame_integrity(p, expected_size=(256, 192))
                self.assertFalse(res["passed"])
                self.assertTrue(res["blank"])

            corrupt = root / "corrupt.png"
            corrupt.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDRtruncated")
            corrupt_res = check_frame_integrity(corrupt, expected_size=(256, 192))
            self.assertFalse(corrupt_res["passed"])
            self.assertTrue(corrupt_res["corrupted"])

            # 140x140 magenta block (0.945% of 1080p) and 40x40 block (0.077%) both fail integrity.
            hd_arr = _make_scene_rgb(1920, 1080, seed=13)
            hd_arr[100:240, 200:340] = [255, 0, 255]
            hd_res = check_frame_integrity(_save_png(root / "hd_mag_140.png", hd_arr), expected_size=(1920, 1080))
            self.assertFalse(hd_res["passed"])
            self.assertTrue(hd_res["corrupted"])
            self.assertTrue(hd_res["magentaBlockDetected"])

            hd_small = _make_scene_rgb(1920, 1080, seed=14)
            hd_small[50:90, 50:90] = [255, 0, 255]
            hd_small_res = check_frame_integrity(_save_png(root / "hd_mag_40.png", hd_small), expected_size=(1920, 1080))
            self.assertFalse(hd_small_res["passed"])
            self.assertTrue(hd_small_res["corrupted"])
            self.assertTrue(hd_small_res["magentaBlockDetected"])

            for bad_meta in (
                {**_make_good_meta(wp, (256, 192)), "missingMaterialCount": 2},
                {**_make_good_meta(wp, (256, 192)), "missingMaterialCount": -1},
                {},
            ):
                res = check_frame_integrity(good, expected_size=(256, 192), meta=bad_meta, require_sidecar=True)
                self.assertFalse(res["passed"])
                self.assertTrue(res["missingMaterial"])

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
        self.assertFalse(detect_worldgrid_checkerboard(np.stack([stone, stone, stone], axis=2))["detected"])
        slats = np.where((np.arange(192)[:, None] // 12) % 2 == 0, 155, 118).astype(np.uint8)
        self.assertFalse(detect_worldgrid_checkerboard(np.broadcast_to(slats[:, :, None], (192, 256, 3)).copy())["detected"])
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

            self.assertTrue(generate_visual_diff(None, b, root / "diff_missing.png", waypoint_name="shrine").is_file())
            self.assertTrue(generate_visual_diff(a, c, root / "diff_mismatch.png", waypoint_name="tower").is_file())


class TestLogAuditorAndPii(unittest.TestCase):
    def test_clean_log_passes_and_all_ue_fatal_error_and_ensure_categories_fail(self) -> None:
        clean = audit_log_text(_make_clean_log(), exit_code=0)
        self.assertTrue(clean["passed"])
        self.assertEqual(clean["crashCount"], 0)
        self.assertEqual(clean["ensureCount"], 0)
        self.assertEqual(clean["fatalLogCount"], 0)
        self.assertEqual(clean["missingMaterialCount"], 0)

        bad_log = "\n".join([
            f"LogWorld: {GAME_MAP_MARKER}.L_ShuangjinCrossings",
            "LogOutputDevice: Error: Ensure condition failed: Ptr != nullptr",
            "=== Handled ensure: ===",
            "LogMurimGame: Error: Hero controller missing",
            "LogD3D12RHI: Error: Device lost during present",
            "MapCheck: Error: Broken actor reference",
            "LogMurimGame: Warning: Playtest assertion failed: assert_hero (stuck)",
            "LogMaterial: Warning: DefaultMaterial will be used for rendering",
            "LogMurimGame: Warning: Playtest hero stuck detected",
            f"LogMurimGame: Display: {SCRIPT_FAIL_MARKER}",
        ])
        audited = audit_log_text(bad_log, exit_code=0)
        self.assertFalse(audited["passed"])
        self.assertEqual(audited["crashCount"], 0)
        self.assertEqual(audited["ensureCount"], 2)
        self.assertEqual(audited["fatalLogCount"], 4)
        self.assertEqual(audited["missingMaterialCount"], 1)
        self.assertEqual(audited["stuckWarningCount"], 1)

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
        self.assertFalse(audit_log_text(real_wg_log, exit_code=0)["passed"])

        # Null/malformed counters in summarize_log_audits MUST NOT raise TypeError.
        summary = summarize_log_audits([("HP-SOAK", {"passed": False, "crashCount": None, "ensureCount": "bad"})])
        self.assertEqual(summary["invalidAuditCount"], 1)
        self.assertEqual(summary["totalCrashes"], 0)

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
        cleaned = sanitize_report_tree({"nested": [{"msg": s} for s in samples]})
        self.assertEqual(find_pii_leaks(json.dumps(cleaned)), [])


class TestScenarios(unittest.TestCase):
    def test_all_scripts_fit_under_64kib_and_contain_required_opcodes(self) -> None:
        crit = build_critical_path_script(run_index=1)
        self.assertLess(len(serialize_script_compact(crit).encode("utf-8")), MAX_SCRIPT_BYTES)
        self.assertEqual(crit["schemaVersion"], 1)
        self.assertFalse(crit["deterministic"])
        self.assertFalse(crit["enforceEpicPreset"])
        crit_ops = [str(s["op"]) for s in crit["steps"]]
        for req_op in (
            "start_session", "set_play_mode", "reset_soak_baseline", "perf_window_begin", "assert_hero",
            "hero_jump", "hero_shoulder_swap", "interact_door", "toggle_hud", "open_pass_time",
            "close_pass_time", "open_pause_menu", "open_settings_modal", "close_settings_modal",
            "close_pause_menu", "audit_materials", "perf_window_end", "sample_telemetry",
            "return_to_title", "assert_session_state", "quit_app",
        ):
            self.assertIn(req_op, crit_ops)
        self.assertTrue(any(s.get("output") == HERO_DOOR_ID for s in crit["steps"] if s.get("target") == "door_fully_open"))

        soak = build_soak_script(duration_sec=300)
        self.assertLess(len(serialize_script_compact(soak).encode("utf-8")), MAX_SCRIPT_BYTES)
        soak_ops = [str(s["op"]) for s in soak["steps"]]
        reset_idx = soak_ops.index("reset_soak_baseline")
        self.assertIn("inject_key", soak_ops[:reset_idx])
        self.assertIn("force_weather", soak_ops[:reset_idx])

        sweep = build_capture_sweep_script()
        self.assertLess(len(serialize_script_compact(sweep).encode("utf-8")), MAX_SCRIPT_BYTES)
        self.assertEqual(len(DEFAULT_SWEEP_WAYPOINTS), 15)
        self.assertEqual(WEATHER_NAME_BY_CODE[1], "OvercastMist")


class TestHardenedPipeline(unittest.TestCase):
    def _make_fake_repo_with_exe(
        self,
        root: Path,
        *,
        exe_bytes: bytes = b"MZ-DEV-BUILD",
        write_receipt: bool = True,
    ) -> Path:
        """Create a mock checkout with Source/, packaged Dev exe, and matching package.json receipt."""
        src_file = root / "Source" / "MurimGame" / "Stub.cpp"
        src_file.parent.mkdir(parents=True, exist_ok=True)
        src_file.write_text("// stub\n", encoding="utf-8")

        exe = root / "pkg" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(exe_bytes)

        if write_receipt:
            receipt_dir = root / "Saved" / "Crossings"
            receipt_dir.mkdir(parents=True, exist_ok=True)
            (receipt_dir / "package.json").write_text(
                json.dumps({
                    "gameModuleSha256": compute_sha256(exe),
                    "sourceSha256": compute_source_digest(root),
                    "packaged": True,
                }),
                encoding="utf-8",
            )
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
        soak_elapsed_sec: float = 310.0,
        wrong_soak_mat_check_id: Optional[str] = None,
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
                mean_ms = slow_frame_ms if (idx == fail_run_index and slow_frame_ms > 0.0) else 12.5
                tel = _make_good_telemetry(check_id, "critical_path", duration_sec=25.0, resolution=size, mean_frame_ms=mean_ms)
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
                (cap_dir / f"{check_id}-telemetry.json").write_text(json.dumps(tel), encoding="utf-8")
                (cap_dir / f"{check_id}-materials.json").write_text(
                    json.dumps(_make_good_material_audit(check_id, run_id)), encoding="utf-8"
                )
                log_path.write_text(_make_clean_log(), encoding="utf-8")
                return ProcessResult(0, 26.0, False, log_path, tuple(cmd))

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
                return ProcessResult(0, 15.0, False, log_path, tuple(cmd))

            # Soak
            dur = float(soak_measured_sec) if soak_measured_sec is not None else 301.5
            tel = _make_good_telemetry("HP-SOAK", "soak_5min", duration_sec=dur, resolution=size)
            (cap_dir / "HP-SOAK-telemetry.json").write_text(json.dumps(tel), encoding="utf-8")
            mat = _make_good_material_audit(wrong_soak_mat_check_id or "HP-SOAK", run_id)
            (cap_dir / "HP-SOAK-materials.json").write_text(json.dumps(mat), encoding="utf-8")
            log_path.write_text(_make_clean_log(), encoding="utf-8")
            return ProcessResult(0, soak_elapsed_sec, False, log_path, tuple(cmd))

        return _runner

    def test_exe_resolution_receipt_matching_and_launch_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ship = root / "TheWindsOfMurim-Win64-Shipping.exe"
            ship.write_bytes(b"MZ")
            self.assertIsNone(resolve_packaged_dev_exe(ship))

            dev = self._make_fake_repo_with_exe(root)
            self.assertEqual(resolve_packaged_dev_exe(dev), dev)

            env_root = root / "build_drive"
            (root / ".env.local").write_text(f'TWOM_UE_DDC_DIR="{(env_root / "DDC").as_posix()}"\n', encoding="utf-8")
            old_exe = env_root / "archive-good" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            new_exe = env_root / "archive-newer-foreign" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            old_exe.parent.mkdir(parents=True)
            new_exe.parent.mkdir(parents=True)
            old_exe.write_bytes(b"GOOD-MATCHED-EXE")
            new_exe.write_bytes(b"FOREIGN-NEWER-EXE")
            (root / "Saved" / "Crossings" / "package.json").write_text(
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
            exe = self._make_fake_repo_with_exe(root)
            out_dir = root / "out"
            baselines_dir = root / "baselines"

            # 1. Seed self-seeded regression baselines via standalone --mode sweep --update-baselines.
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
            self.assertEqual(rep_seed["scope"], "baseline_seed_only")
            self.assertTrue(rep_seed["baselineSeeded"])
            self.assertIsNone(rep_seed["criteria"]["captureSweep"])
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
            self.assertEqual(load_baseline_manifest_provenance(baselines_dir)["baselineStatus"], "self-seeded-regression-reference")

            # 2. Standalone 300s soak report -> unexecuted criteria null, budgetPassed null.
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
            self.assertTrue(all(v is True for v in rep["criteria"].values()))
            self.assertEqual(find_pii_leaks(report_path.read_text(encoding="utf-8")), [])

            # 4. Offline verify-only -> PASS, hostInputIsolated=None.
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

    def test_round2_council_blockers_all_blocked(self) -> None:
        """Regression suite for every Round 2 Claude & Codex blocker (B1, B2, B3, null crashCount, budget cap)."""
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._make_fake_repo_with_exe(root)
            baselines_dir = root / "baselines"
            for i, wp in enumerate(waypoints):
                _save_png(root / "seed" / wp.filename, _make_scene_rgb(size[0], size[1], seed=100 + i))
            write_baseline_manifest(
                baselines_dir, root / "seed", waypoints, commit_sha="a" * 40, preset="High", resolution=size
            )
            good_soak_path = root / "good_soak.json"
            self.assertEqual(
                run_pipeline(
                    mode="soak",
                    exe_path=exe,
                    out_dir=root / "soak_good",
                    baselines_dir=baselines_dir,
                    report_path=good_soak_path,
                    resolution=size,
                    soak_seconds=300,
                    waypoints=waypoints,
                    runner=self._make_mock_runner(waypoints, size),
                    repo_root=root,
                )[0],
                0,
            )

            # R2-Claude-B1: missing, empty {}, and corrupt package.json receipt MUST FAIL live runs!
            receipt_path = root / "Saved" / "Crossings" / "package.json"
            orig_receipt = receipt_path.read_text(encoding="utf-8")
            for mode_case, payload in (("missing", None), ("empty", "{}"), ("corrupt", "{bad json")):
                if payload is None:
                    receipt_path.unlink(missing_ok=True)
                else:
                    receipt_path.write_text(payload, encoding="utf-8")
                code_r, rep_r = run_pipeline(
                    mode="pipeline",
                    exe_path=exe,
                    out_dir=root / f"rcpt_{mode_case}",
                    baselines_dir=baselines_dir,
                    report_path=root / f"rcpt_{mode_case}.json",
                    runs=3,
                    resolution=size,
                    soak_report_path=good_soak_path,
                    waypoints=waypoints,
                    runner=self._make_mock_runner(waypoints, size),
                    repo_root=root,
                )
                self.assertEqual(code_r, 1, f"receipt case {mode_case} unexpectedly passed")
                self.assertEqual(rep_r["status"], "FAIL")
            receipt_path.write_text(orig_receipt, encoding="utf-8")

            # R2-Claude-B2: a FAIL soak report (wrong materialAudit.checkId) MUST NOT certify PASS!
            bad_mat_soak_path = root / "bad_mat_soak.json"
            code_bad_soak, rep_bad_soak = run_pipeline(
                mode="soak",
                exe_path=exe,
                out_dir=root / "soak_bad_mat",
                baselines_dir=baselines_dir,
                report_path=bad_mat_soak_path,
                resolution=size,
                soak_seconds=300,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size, wrong_soak_mat_check_id="HP-WRONG"),
                repo_root=root,
            )
            self.assertEqual(code_bad_soak, 1)
            self.assertEqual(rep_bad_soak["status"], "FAIL")
            code_b2, rep_b2 = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=root / "b2_out",
                baselines_dir=baselines_dir,
                report_path=root / "b2_report.json",
                runs=3,
                resolution=size,
                soak_report_path=bad_mat_soak_path,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code_b2, 1)
            self.assertEqual(rep_b2["status"], "FAIL")
            self.assertFalse(rep_b2["criteria"]["soak"])

            # R2-Codex-Critical: swapped critical_path window / wrong runId / contradictory frame count (2827 or 15000 over 300s) / low elapsedSec!
            base_doc = json.loads(good_soak_path.read_text(encoding="utf-8"))
            for label, mutator in (
                ("wrong_window", lambda d: d["soak"]["performance"].__setitem__("windowName", "critical_path")),
                ("wrong_runid", lambda d: d["soak"]["materialAudit"].__setitem__("runId", "HP-CRIT-02_abcd1234")),
                ("frames_2827", lambda d: d["soak"]["performance"].__setitem__("wallFrameCount", 2827)),
                ("frames_15000", lambda d: d["soak"]["performance"].__setitem__("wallFrameCount", 15000)),
                ("short_elapsed", lambda d: d["soak"].__setitem__("elapsedSec", 25.0)),
                ("null_crash_count", lambda d: d["soak"]["logAudit"].__setitem__("crashCount", None)),
            ):
                mutated = json.loads(json.dumps(base_doc))
                mutator(mutated)
                m_path = root / f"soak_{label}.json"
                m_path.write_text(json.dumps(mutated), encoding="utf-8")
                out_rep = root / f"rep_{label}.json"
                code_m, rep_m = run_pipeline(
                    mode="pipeline",
                    exe_path=exe,
                    out_dir=root / f"out_{label}",
                    baselines_dir=baselines_dir,
                    report_path=out_rep,
                    runs=3,
                    resolution=size,
                    soak_report_path=m_path,
                    waypoints=waypoints,
                    runner=self._make_mock_runner(waypoints, size),
                    repo_root=root,
                )
                self.assertEqual(code_m, 1, f"mutation {label} unexpectedly passed")
                self.assertEqual(rep_m["status"], "FAIL")
                self.assertTrue(out_rep.is_file(), f"mutation {label} failed to emit JSON report")

            # R2-Claude-B3 & Codex-High: --mode pipeline --update-baselines MUST fail and MUST NOT overwrite baselines!
            orig_base_sha = compute_sha256(baselines_dir / waypoints[0].filename)
            code_b3, rep_b3 = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=root / "b3_out",
                baselines_dir=baselines_dir,
                report_path=root / "b3_report.json",
                runs=3,
                resolution=size,
                soak_report_path=good_soak_path,
                update_baselines=True,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size, bad_sweep_frame=True),
                repo_root=root,
            )
            self.assertEqual(code_b3, 1)
            self.assertEqual(rep_b3["status"], "FAIL")
            self.assertEqual(compute_sha256(baselines_dir / waypoints[0].filename), orig_base_sha)
            self.assertEqual(pipeline_main(["--mode", "pipeline", "--update-baselines"]), 2)

            # R2-Claude non-blocking: --budget-sec > 300 rejected in both CLI and run_pipeline!
            self.assertEqual(pipeline_main(["--mode", "pipeline", "--budget-sec", "1000000000"]), 2)
            code_big_budget, rep_big_budget = run_pipeline(
                mode="pipeline",
                exe_path=exe,
                out_dir=root / "big_budget",
                baselines_dir=baselines_dir,
                report_path=root / "big_budget.json",
                runs=3,
                resolution=size,
                soak_report_path=good_soak_path,
                thresholds=HardenedThresholds(budget_sec=1e9),
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=root,
            )
            self.assertEqual(code_big_budget, 1)
            self.assertFalse(rep_big_budget["criteria"]["speedBudget"])

    def test_false_pass_regressions_all_blocked(self) -> None:
        """Regression suite for all Round 1 Council B1 / Codex Critical false-PASS vectors."""
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._make_fake_repo_with_exe(root)
            baselines_dir = root / "baselines"
            for i, wp in enumerate(waypoints):
                _save_png(root / "seed" / wp.filename, _make_scene_rgb(size[0], size[1], seed=100 + i))
            write_baseline_manifest(
                baselines_dir, root / "seed", waypoints, commit_sha="a" * 40, preset="High", resolution=size
            )

            # Case 1: Default --mode pipeline with NO soak -> INCOMPLETE, criteria.soak=None, exit 1.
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
            self.assertIsNone(rep1["criteria"]["soak"])

            # Case 2: --soak-report pointing to capture-sweep report -> FAIL!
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

            # Case 4: Real soak report edited to 5s / 99ms / 80% memory growth -> FAIL!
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

            # Case 5: Shortened soak (--soak-seconds 10 with 9s telemetry) -> FAIL against 300s!
            code5, rep5 = run_pipeline(
                mode="soak",
                exe_path=exe,
                out_dir=root / "c5_soak",
                baselines_dir=baselines_dir,
                report_path=root / "c5_soak_report.json",
                resolution=size,
                soak_seconds=10,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size, soak_measured_sec=9.0, soak_elapsed_sec=12.0),
                repo_root=root,
            )
            self.assertEqual(code5, 1)
            self.assertEqual(rep5["thresholds"]["minSoakDurationSec"], 300.0)

            # Case 6: Provenance mismatch (different executable SHA-256) rejects external soak report!
            other_root = root / "other_repo"
            other_exe = self._make_fake_repo_with_exe(other_root, exe_bytes=b"DIFFERENT-BINARY")
            code6, rep6 = run_pipeline(
                mode="pipeline",
                exe_path=other_exe,
                out_dir=other_root / "c6",
                baselines_dir=baselines_dir,
                report_path=other_root / "c6" / "report.json",
                runs=3,
                resolution=size,
                soak_report_path=good_soak_path,
                waypoints=waypoints,
                runner=self._make_mock_runner(waypoints, size),
                repo_root=other_root,
            )
            self.assertEqual(code6, 1)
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

    def test_idat_crc_corrupted_png_emits_fail_report_and_diff_artifact_without_crashing(self) -> None:
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._make_fake_repo_with_exe(root)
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
            with Image.open(root / rep["diffArtifacts"][0]) as img:
                self.assertEqual(img.format, "PNG")

    def test_capture_and_material_audits_fail_closed_on_missing_or_spoofed_evidence(self) -> None:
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
                        json.dumps(_make_good_meta(wp, size, run_id="HP-SWEEP_valid")), encoding="utf-8"
                    )
                write_baseline_manifest(
                    baselines_dir, root / "seed", waypoints, commit_sha="d" * 40, preset="High", resolution=size
                )
                (sweep_dir / "HP-SWEEP-materials.json").write_text(
                    json.dumps(_make_good_material_audit("HP-SWEEP", "HP-SWEEP_valid")), encoding="utf-8"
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

            (sweep_dir / "HP-SWEEP-materials.json").unlink()
            (sweep_dir / "HP-SWEEP-telemetry.json").unlink()
            for wp in waypoints:
                (sweep_dir / wp.filename).with_suffix(".meta.json").write_text("{}", encoding="utf-8")
            bad_missing = evaluate_capture_sweep_artifacts(
                sweep_dir, log_path, baselines_dir, root / "d1", waypoints=waypoints, resolution=size, repo_root=root
            )
            self.assertFalse(bad_missing["passed"])
            self.assertEqual(bad_missing["missingMaterialFrames"], 2)

            _reset_valid_sweep()
            m0 = _make_good_meta(waypoints[0], size, run_id="HP-SWEEP_valid")
            m0["cameraPose"]["eyeXCm"] += 250.0
            (sweep_dir / waypoints[0].filename).with_suffix(".meta.json").write_text(json.dumps(m0), encoding="utf-8")
            self.assertFalse(
                evaluate_capture_sweep_artifacts(
                    sweep_dir, log_path, baselines_dir, root / "d2", waypoints=waypoints, resolution=size, repo_root=root
                )["passed"]
            )

            _reset_valid_sweep()
            m0 = _make_good_meta(waypoints[0], size, run_id="HP-SWEEP_valid")
            m0["packaged"] = False
            (sweep_dir / waypoints[0].filename).with_suffix(".meta.json").write_text(json.dumps(m0), encoding="utf-8")
            self.assertFalse(
                evaluate_capture_sweep_artifacts(
                    sweep_dir, log_path, baselines_dir, root / "d3", waypoints=waypoints, resolution=size, repo_root=root
                )["passed"]
            )

            _reset_valid_sweep()
            mat0 = _make_good_material_audit("HP-SWEEP", "HP-SWEEP_valid")
            mat0["auditedSlotCount"] = 0
            (sweep_dir / "HP-SWEEP-materials.json").write_text(json.dumps(mat0), encoding="utf-8")
            self.assertFalse(
                evaluate_capture_sweep_artifacts(
                    sweep_dir, log_path, baselines_dir, root / "d4", waypoints=waypoints, resolution=size, repo_root=root
                )["passed"]
            )

            _reset_valid_sweep()
            m1 = _make_good_meta(waypoints[1], size, run_id="HP-SWEEP_other")
            (sweep_dir / waypoints[1].filename).with_suffix(".meta.json").write_text(json.dumps(m1), encoding="utf-8")
            self.assertFalse(
                evaluate_capture_sweep_artifacts(
                    sweep_dir, log_path, baselines_dir, root / "d5", waypoints=waypoints, resolution=size, repo_root=root
                )["passed"]
            )

    def test_perf_evaluator_rejects_wrong_window_zero_frames_legacy_fallback_and_wrong_resolution(self) -> None:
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

            # Missing telemetry -> both perf and memory fail!
            rep_no_tel = evaluate_critical_path_run_artifacts(1, run_dir, log_path, resolution=size, repo_root=root)
            self.assertFalse(rep_no_tel["passed"])

            for tel in (
                _make_good_telemetry("HP-CRIT-01", "wrong_window", duration_sec=0.0, resolution=size),
                _make_good_telemetry("HP-CRIT-01", "critical_path", duration_sec=0.0, resolution=size),
                _make_good_telemetry("HP-CRIT-01", "critical_path", duration_sec=25.0, resolution=(1280, 720)),
            ):
                (run_dir / "HP-CRIT-01-telemetry.json").write_text(json.dumps(tel), encoding="utf-8")
                self.assertFalse(
                    evaluate_critical_path_run_artifacts(1, run_dir, log_path, resolution=size, repo_root=root)["passed"]
                )

            tel_legacy = _make_good_telemetry("HP-CRIT-01", "critical_path", duration_sec=25.0, resolution=size)
            del tel_legacy["windows"][0]["meanWallFrameMs"]
            tel_legacy["windows"][0]["meanFrameMs"] = 8.0
            (run_dir / "HP-CRIT-01-telemetry.json").write_text(json.dumps(tel_legacy), encoding="utf-8")
            self.assertFalse(evaluate_critical_path_run_artifacts(1, run_dir, log_path, resolution=size, repo_root=root)["passed"])

            tel_un = _make_good_telemetry("HP-CRIT-01", "critical_path", duration_sec=25.0, resolution=size)
            tel_un["missingMaterialCount"] = -1
            (run_dir / "HP-CRIT-01-telemetry.json").write_text(json.dumps(tel_un), encoding="utf-8")
            self.assertFalse(evaluate_critical_path_run_artifacts(1, run_dir, log_path, resolution=size, repo_root=root)["passed"])

            # Window viewportWidth=0 must NOT fall back to top-level 1920!
            tel_zero_vp = _make_good_telemetry("HP-CRIT-01", "critical_path", duration_sec=25.0, resolution=size)
            tel_zero_vp["windows"][0]["viewportWidth"] = 0
            (run_dir / "HP-CRIT-01-telemetry.json").write_text(json.dumps(tel_zero_vp), encoding="utf-8")
            self.assertFalse(evaluate_critical_path_run_artifacts(1, run_dir, log_path, resolution=size, repo_root=root)["passed"])

    def test_mocked_pipeline_fails_on_perf_hitch_memory_stuck_and_visual_diff(self) -> None:
        size = (256, 192)
        waypoints = DEFAULT_SWEEP_WAYPOINTS[:2]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = self._make_fake_repo_with_exe(root)
            out_dir = root / "out"
            baselines_dir = root / "baselines"

            for i, wp in enumerate(waypoints):
                _save_png(out_dir / "seed" / wp.filename, _make_scene_rgb(size[0], size[1], seed=100 + i))
            write_baseline_manifest(
                baselines_dir, out_dir / "seed", waypoints, commit_sha="a" * 40, preset="High", resolution=size
            )
            soak_report = out_dir / "soak_report.json"
            self.assertEqual(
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
                )[0],
                0,
            )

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

            tampered_png = baselines_dir / waypoints[0].filename
            _save_png(tampered_png, _make_scene_rgb(size[0], size[1], seed=999))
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
            exe = self._make_fake_repo_with_exe(root)
            soak_report = root / "soak_out" / "soak_report.json"
            self.assertEqual(
                run_pipeline(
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
                )[0],
                0,
            )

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
            res_bad = check_frame_integrity(_save_png(root / "band.png", corrupt_arr), expected_size=(256, 192))
            self.assertFalse(res_bad["passed"])
            self.assertTrue(res_bad["corrupted"])

            sky = _make_scene_rgb(256, 192, seed=8)
            for y in range(96):
                sky[y, :, 0] = 24 + y // 3
                sky[y, :, 1] = 28 + y // 3
                sky[y, :, 2] = 44 + y // 2
            self.assertTrue(check_frame_integrity(_save_png(root / "sky.png", sky), expected_size=(256, 192))["passed"])

    def test_wait_for_gpu_idle_clears_and_times_out_cleanly(self) -> None:
        self.assertTrue(wait_for_gpu_idle(5.0, poll_sec=0.02, lister=lambda: [])[0])
        calls = {"n": 0}

        def _clear_on_second():
            calls["n"] += 1
            return [(1234, "thewindsofmurim.exe")] if calls["n"] == 1 else []

        self.assertTrue(wait_for_gpu_idle(2.0, poll_sec=0.02, lister=_clear_on_second)[0])
        self.assertEqual(calls["n"], 2)
        self.assertFalse(wait_for_gpu_idle(0.08, poll_sec=0.02, lister=lambda: [(9999, "unrealeditor-cmd.exe")])[0])


if __name__ == "__main__":
    unittest.main()
