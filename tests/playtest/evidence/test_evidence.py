"""T-TOOL-09: Unit tests for v0.2.2 packaged evidence recorder, comparator driver, and validators.

Verifies every required negative control and known-good control:
- missing subject, extra/unreferenced subject, double-counted placement
- duplicate frame index, frame gap, PTS gap
- stale build digest, stale run ID, PII leak
- mislabeled preset, mislabeled weather, illegal season-weather
- whole-frame pan (stationary bank residual > 0.5 px)
- synthetic static water & synchronized grid sliding
- wrong comparator (wrong commit, modified checkout, city exe substitution, still-frame mode)
- glare washout, crushed blacks, low contrast
- solid-wall light leak & missing positive opening control
- mixed build digests in coverage join and PT-15 exclusion (DEC-161)
- real local ffmpeg FFV1/MKV lossless roundtrip encode & decoded frame-hash check
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List

EVIDENCE_PARENT = Path(__file__).resolve().parents[1]
if str(EVIDENCE_PARENT) not in sys.path:
    sys.path.insert(0, str(EVIDENCE_PARENT))

from evidence.comparator import (  # noqa: E402
    EXPECTED_COMPARATOR_CLIP_KEYS,
    HOME_VALLEY_V016_COMMIT,
    build_legacy_v016_script,
    validate_comparator_bundle,
    verify_comparator_checkout,
)
from evidence.recorder import (  # noqa: E402
    encode_png_sequence_to_ffv1_mkv,
    resolve_ffmpeg_bin,
    validate_frame_index_sequence,
)
from evidence.validators import (  # noqa: E402
    join_playtest_evidence,
    validate_contrast_and_glare,
    validate_coverage_ledger,
    validate_record_metadata,
    validate_subtle_source_motion,
    validate_wall_light_leak,
    validate_water_motion_clip,
)

GOOD_EXE_SHA = "a" * 64
GOOD_COOKED_SHA = "b" * 64
GOOD_DATA_SHA = "c" * 64
GOOD_ARTIFACT_SHA = "d" * 64
COMP_EXE_SHA = "e" * 64


def _make_good_digests() -> Dict[str, str]:
    return {
        "gitSha": "d1cc0d9b18fc121280f99effffd159e8f3b7269a",
        "executableSha256": GOOD_EXE_SHA,
        "cookedSha256": GOOD_COOKED_SHA,
        "dataSha256": GOOD_DATA_SHA,
    }


def _make_good_frames(count: int = 12, fps: int = 60) -> List[Dict[str, object]]:
    return [
        {
            "frameIndex": i,
            "ptsSec": round(i / float(fps), 6),
            "pixelSha256": f"{i:064x}",
        }
        for i in range(count)
    ]


def _make_good_meta() -> Dict[str, object]:
    digests = _make_good_digests()
    return {
        "schemaVersion": 1,
        "runId": "run_20261213_001",
        "gitSha": digests["gitSha"],
        "executableSha256": digests["executableSha256"],
        "cookedSha256": digests["cookedSha256"],
        "dataSha256": digests["dataSha256"],
        "scriptRevision": 1,
        "subjectId": "D1_Lot_001",
        "ownerId": "D1_Lot_001",
        "district": "Twin-Ford Wharves & Timber Docks",
        "positionCm": [-17200.0, -1800.0, 390.0],
        "yawDeg": 12.0,
        "pitchDeg": -4.0,
        "fovDeg": 75.0,
        "clock": {"year": 1, "season": 0, "day": 1, "tickInDay": 14400, "phase": "Day"},
        "weather": {"state": "Rain", "rainIntensity": 0.85, "snowIntensity": 0.0, "mistIntensity": 0.1},
        "preset": "Epic",
        "viewport": [2560, 1440],
        "backbuffer": [2560, 1440],
        "sha256": GOOD_ARTIFACT_SHA,
    }


def _make_good_comparator_manifest() -> Dict[str, object]:
    clips = []
    for key in EXPECTED_COMPARATOR_CLIP_KEYS:
        clips.append(
            {
                "clipKey": key,
                "captureMode": "continuous_video",
                "framingPreset": "High",
                "framingResolution": [1920, 1080],
                "durationSec": 12.5,
                "fps": 60,
                "riverRoi": [0.15, 0.45, 0.55, 0.85],
                "poolRoi": [0.58, 0.50, 0.90, 0.85],
                "mkvFile": f"{key}.mkv",
                "mkvSha256": "f" * 64,
                "frames": _make_good_frames(12, 60),
            }
        )
    return {
        "schemaVersion": 1,
        "sourceRelease": "v0.1.6",
        "sourceCommitSha": HOME_VALLEY_V016_COMMIT,
        "sourceExecutableSha256": COMP_EXE_SHA,
        "cleanCheckout": True,
        "lfsComplete": True,
        "clips": clips,
    }


class TestEvidenceValidatorsT09(unittest.TestCase):
    """T-TOOL-09 negative controls and known-good controls."""

    def test_t_tool_09_known_good_controls_pass(self) -> None:
        digests = _make_good_digests()
        meta = _make_good_meta()
        self.assertEqual(
            validate_record_metadata(
                meta,
                expected_run_id="run_20261213_001",
                expected_build_digests=digests,
                expected_preset="Epic",
                expected_weather="Rain",
                expected_resolution=(2560, 1440),
            ),
            [],
        )
        self.assertEqual(validate_frame_index_sequence(_make_good_frames(30, 60), expected_fps=60), [])

        water_ok = {
            "stationaryBankResidualPx": 0.18,
            "waterActiveRoiRmse": 0.024,
            "offOriginGridAutocorrMax": 0.25,
            "offOriginGridAutocorrDurationSec": 0.0,
            "seamHeightDiffCm": 0.8,
            "seamVelocityDiffFrac": 0.04,
            "windows": [
                {"trackedPatches": 5, "directionCosine": 0.91, "downstreamPxPerSec": 12.0, "measuredWorldSpeedCmPerSec": 44.0}
                for _ in range(10)
            ],
        }
        self.assertEqual(validate_water_motion_clip(water_ok, "main_canal"), [])

        subtle_ok = {
            "sourceId": "M01_Banner",
            "activeDisplacementPx": 4.2,
            "activeRoiRmse": 0.015,
            "resumedDisplacementPx": 4.0,
            "resumedRoiRmse": 0.014,
            "pausedDisplacementPx": 0.05,
            "pausedRoiRmse": 0.0004,
            "simulationFrozenDuringPause": True,
        }
        self.assertEqual(validate_subtle_source_motion(subtle_ok), [])

        patch_a = [[[0.18, 0.18, 0.18] for _ in range(16)] for _ in range(16)]
        patch_b = [[[0.45, 0.45, 0.45] for _ in range(16)] for _ in range(16)]
        fg_nav = [[[0.35, 0.35, 0.35] for _ in range(16)] for _ in range(16)]
        self.assertEqual(validate_contrast_and_glare(patch_a, patch_b, fg_nav, "threshold"), [])

        self.assertEqual(
            validate_wall_light_leak(
                [0.10, 0.12, 0.11],
                [0.101, 0.121, 0.112],
                [0.10, 0.10],
                [0.28, 0.32],
                "stone_wall",
            ),
            [],
        )

        comp_manifest = _make_good_comparator_manifest()
        cov_keys = ["D1_Lot_001-day-street", "D2_Lot_001-day-street"]
        cov_recs = [
            {
                "key": k,
                "runId": "run_20261213_001",
                "visibleAnchorFraction": 1.0,
                "placementInstanceId": f"inst_{i}",
                "countedVariantId": f"var_{i}",
                **digests,
            }
            for i, k in enumerate(cov_keys)
        ]
        ok, errs, ledger = join_playtest_evidence(
            cov_keys,
            cov_recs,
            comparator_manifest=comp_manifest,
            require_comparator_files=False,
        )
        self.assertTrue(ok, errs)
        self.assertEqual(ledger["status"], "PASS")
        self.assertEqual(len(str(ledger["ledgerSha256"])), 64)

    def test_t_tool_09_rejects_missing_subject_and_double_count(self) -> None:
        digests = _make_good_digests()
        keys = ["subj_a", "subj_b"]
        recs = [{"key": "subj_a", **digests}]
        errs = validate_coverage_ledger(keys, recs, expected_build_digests=digests)
        self.assertTrue(any("MISSING EXPECTED SUBJECTS" in e for e in errs), errs)

        double_recs = [
            {"key": "subj_a", "placementInstanceId": "inst_1", "countedVariantId": "var_A", **digests},
            {"key": "subj_b", "placementInstanceId": "inst_1", "countedVariantId": "var_B", **digests},
        ]
        errs_dc = validate_coverage_ledger(keys, double_recs, expected_build_digests=digests)
        self.assertTrue(any("DOUBLE-COUNTED PLACEMENT" in e for e in errs_dc), errs_dc)

    def test_t_tool_09_rejects_duplicate_frame_and_pts_gap(self) -> None:
        dup_frames = _make_good_frames(6, 60)
        dup_frames[3]["frameIndex"] = 2
        errs_dup = validate_frame_index_sequence(dup_frames, expected_fps=60)
        self.assertTrue(any("DUPLICATE FRAME INDEX" in e for e in errs_dup), errs_dup)

        gap_frames = _make_good_frames(6, 60)
        gap_frames[4]["ptsSec"] = float(gap_frames[4]["ptsSec"]) + 0.050
        errs_gap = validate_frame_index_sequence(gap_frames, expected_fps=60)
        self.assertTrue(any("PTS GAP" in e for e in errs_gap), errs_gap)

    def test_t_tool_09_rejects_stale_build_and_mislabeled_preset_or_weather(self) -> None:
        digests = _make_good_digests()
        stale_meta = _make_good_meta()
        stale_meta["executableSha256"] = "9" * 64
        errs_stale = validate_record_metadata(stale_meta, expected_build_digests=digests)
        self.assertTrue(any("STALE BUILD DIGEST" in e for e in errs_stale), errs_stale)

        bad_preset = _make_good_meta()
        bad_preset["preset"] = "Low"
        errs_preset = validate_record_metadata(bad_preset, expected_preset="Epic")
        self.assertTrue(any("MISLABELED PRESET" in e for e in errs_preset), errs_preset)

        bad_weather = _make_good_meta()
        bad_weather["weather"] = {"state": "Clear", "rainIntensity": 0.0, "snowIntensity": 0.0}
        errs_weather = validate_record_metadata(bad_weather, expected_weather="Rain")
        self.assertTrue(any("MISLABELED WEATHER" in e for e in errs_weather), errs_weather)

    def test_t_tool_09_rejects_whole_frame_pan_static_water_and_grid_sliding(self) -> None:
        pan_clip = {
            "stationaryBankResidualPx": 2.4,
            "waterActiveRoiRmse": 0.025,
            "windows": [
                {"trackedPatches": 4, "directionCosine": 0.9, "downstreamPxPerSec": 10.0, "measuredWorldSpeedCmPerSec": 45.0}
                for _ in range(5)
            ],
        }
        errs_pan = validate_water_motion_clip(pan_clip, "main_canal")
        self.assertTrue(any("WHOLE-FRAME PAN" in e for e in errs_pan), errs_pan)

        static_clip = {
            "stationaryBankResidualPx": 0.05,
            "waterActiveRoiRmse": 0.001,
            "windows": [
                {"trackedPatches": 4, "directionCosine": 0.9, "downstreamPxPerSec": 0.1, "measuredWorldSpeedCmPerSec": 0.0}
                for _ in range(5)
            ],
        }
        errs_static = validate_water_motion_clip(static_clip, "main_canal")
        self.assertTrue(any("STATIC WATER" in e for e in errs_static), errs_static)

        grid_clip = {
            "stationaryBankResidualPx": 0.1,
            "waterActiveRoiRmse": 0.022,
            "offOriginGridAutocorrMax": 0.82,
            "offOriginGridAutocorrDurationSec": 3.0,
            "windows": [
                {"trackedPatches": 4, "directionCosine": 0.9, "downstreamPxPerSec": 10.0, "measuredWorldSpeedCmPerSec": 45.0}
                for _ in range(5)
            ],
        }
        errs_grid = validate_water_motion_clip(grid_clip, "main_canal")
        self.assertTrue(any("SYNCHRONIZED GRID SLIDING" in e for e in errs_grid), errs_grid)

    def test_t_tool_09_rejects_wrong_comparator_and_legacy_driver_negative_controls(self) -> None:
        bad_commit = _make_good_comparator_manifest()
        bad_commit["sourceCommitSha"] = "0" * 40
        errs = validate_comparator_bundle(Path("."), bad_commit, require_files_on_disk=False)
        self.assertTrue(any("WRONG COMPARATOR COMMIT" in e for e in errs), errs)

        sub_exe = _make_good_comparator_manifest()
        sub_exe["sourceExecutableSha256"] = GOOD_EXE_SHA
        errs_sub = validate_comparator_bundle(
            Path("."), sub_exe, candidate_executable_sha256=GOOD_EXE_SHA, require_files_on_disk=False
        )
        self.assertTrue(any("COMPARATOR EXECUTABLE SUBSTITUTION" in e for e in errs_sub), errs_sub)

        still_sub = _make_good_comparator_manifest()
        still_sub["clips"][0]["captureMode"] = "still_sequence"
        errs_still = validate_comparator_bundle(Path("."), still_sub, require_files_on_disk=False)
        self.assertTrue(any("continuous_video required" in e for e in errs_still), errs_still)

        # Verify legacy v0.1.6 script builder uses 2400-tick clock and rejects short durations
        script = build_legacy_v016_script("HV-water-confluence-night-stationary", "night", moving=False)
        self.assertEqual(script["legacyTicksPerDay"], 2400)
        self.assertEqual(script["sourceCommitSha"], HOME_VALLEY_V016_COMMIT)
        with self.assertRaises(ValueError):
            build_legacy_v016_script("HV-short", "day", moving=False, duration_sec=4.0)

        # Negative control on temporary non-v0.1.6 git checkout
        with tempfile.TemporaryDirectory() as td:
            ok_chk, chk_errs = verify_comparator_checkout(Path(td))
            self.assertFalse(ok_chk)
            self.assertTrue(any("NOT A GIT CHECKOUT" in e for e in chk_errs), chk_errs)

    def test_t_tool_09_rejects_glare_and_light_leak(self) -> None:
        patch_a = [[[0.20, 0.20, 0.20] for _ in range(16)] for _ in range(16)]
        patch_b = [[[0.50, 0.50, 0.50] for _ in range(16)] for _ in range(16)]
        glare_fg = [[[0.995, 0.995, 0.995] for _ in range(16)] for _ in range(16)]
        errs_glare = validate_contrast_and_glare(patch_a, patch_b, glare_fg, "doorway")
        self.assertTrue(any("GLARE WASHOUT" in e for e in errs_glare), errs_glare)

        errs_leak = validate_wall_light_leak(
            [0.10, 0.10, 0.10],
            [0.10, 0.15, 0.10],
            [0.10, 0.10],
            [0.30, 0.30],
            "brick_wall",
        )
        self.assertTrue(any("SOLID-WALL LIGHT LEAK" in e for e in errs_leak), errs_leak)

        errs_no_ctrl = validate_wall_light_leak([0.10, 0.10], [0.10, 0.10], None, None, "brick_wall")
        self.assertTrue(any("MISSING POSITIVE OPENING CONTROL" in e for e in errs_no_ctrl), errs_no_ctrl)

    def test_t_tool_09_rejects_mixed_digests_and_missing_comparator_in_join(self) -> None:
        digests = _make_good_digests()
        cov_keys = ["D1_Lot_001-day-street", "D2_Lot_001-day-street"]
        cov_recs = [
            {"key": cov_keys[0], "runId": "run_1", **digests},
            {"key": cov_keys[1], "runId": "run_1", **dict(digests, cookedSha256="1" * 64)},
        ]
        ok_mm, errs_mm, _ = join_playtest_evidence(
            cov_keys,
            cov_recs,
            comparator_manifest=_make_good_comparator_manifest(),
            require_comparator_files=False,
        )
        self.assertFalse(ok_mm)
        self.assertTrue(any("STALE BUILD DIGEST" in e for e in errs_mm), errs_mm)

        ok_no_comp, errs_no_comp, _ = join_playtest_evidence(
            cov_keys[:1],
            cov_recs[:1],
            comparator_manifest=None,
            require_comparator=True,
        )
        self.assertFalse(ok_no_comp)
        self.assertTrue(any("MISSING COMPARATOR MANIFEST" in e for e in errs_no_comp), errs_no_comp)

    def test_t_tool_09_ffmpeg_ffv1_mkv_roundtrip_if_available(self) -> None:
        ffmpeg_bin = resolve_ffmpeg_bin()
        if ffmpeg_bin is None:
            self.skipTest("ffmpeg/ffmpeg.exe not available on PATH")
        import struct
        import zlib

        def write_rgb_png(path: Path, width: int, height: int, frame_idx: int) -> None:
            rows = bytearray()
            for y in range(height):
                rows.append(0)  # filter type 0
                for x in range(width):
                    r = (frame_idx * 35 + x) % 256
                    g = 250 if (frame_idx * 4 <= x < frame_idx * 4 + 8 and frame_idx * 4 <= y < frame_idx * 4 + 8) else 80
                    b = 160
                    rows.extend((r, g, b))

            def chunk(ctype: bytes, payload: bytes) -> bytes:
                crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
                return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

            ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
            idat = zlib.compress(bytes(rows))
            path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b""))

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            frames_dir = root / "frames"
            frames_dir.mkdir()
            for i in range(6):
                write_rgb_png(frames_dir / f"frame_{i:06d}.png", 64, 64, i)

            out_mkv = root / "clip_test.mkv"
            manifest = encode_png_sequence_to_ffv1_mkv(
                frames_dir, out_mkv, fps=60, ffmpeg_bin=ffmpeg_bin, cleanup_raw_after_verify=False
            )
            self.assertEqual(manifest["frameCount"], 6)
            self.assertTrue(out_mkv.is_file())


    def test_t_tool_09_framing_audit_enumerates_and_rejects_blocked_or_empty_lenses(self) -> None:
        import json
        from evidence.validators import audit_camera_frame_pixels, run_framing_audit

        repo_root = Path(__file__).resolve().parents[3]
        scripts_dir = repo_root / "tests" / "playtest" / "scripts"
        routes_dir = repo_root / "tests" / "playtest" / "routes"
        data_dir = repo_root / "Content" / "Data"
        spec_path = repo_root / "docs" / "specs" / "v0.2.2-technical-spec.md"

        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)
            ok, errs, report = run_framing_audit(
                scripts_dir=scripts_dir,
                routes_dir=routes_dir,
                data_dir=data_dir,
                captures_dir=cap_dir,
                spec_path=spec_path,
            )
            self.assertTrue(ok, f"Expected framing audit PASS on repo routes/scripts, got: {errs}")
            self.assertGreater(report["cameraKeyCount"], 100)
            self.assertGreater(report["routeSegmentCount"], 50)
            self.assertGreater(report["calibratedSubjectCount"], 50)
            self.assertIn("BLD_D1_001", report["calibratedSubjectIds"])

            # Negative control 1: blocked lens metadata is rejected.
            (cap_dir / "PT-21-D1-routeA-01.meta.json").write_text(
                json.dumps({"lensBlocked": True, "nearPlaneHitDistanceCm": 8.0, "visibleSubjectIds": []}),
                encoding="utf-8",
            )
            ok_blk, errs_blk, _ = run_framing_audit(
                scripts_dir=scripts_dir,
                routes_dir=routes_dir,
                data_dir=data_dir,
                captures_dir=cap_dir,
                spec_path=spec_path,
            )
            self.assertFalse(ok_blk)
            self.assertTrue(any("BLOCKED LENS" in e for e in errs_blk), errs_blk)
            self.assertTrue(any("EMPTY LENS" in e for e in errs_blk), errs_blk)

        # Negative control 2: flat/solid blocked pixel frame rejected; textured frame passes.
        flat_frame = [[[0.12, 0.12, 0.12] for _ in range(16)] for _ in range(16)]
        self.assertTrue(any("BLOCKED" in e for e in audit_camera_frame_pixels(flat_frame, label="wall")))
        rich_frame = [
            [[(x / 15.0), (y / 15.0), ((x + y) % 16) / 15.0] for x in range(16)]
            for y in range(16)
        ]
        self.assertEqual(audit_camera_frame_pixels(rich_frame, label="street"), [])

        # CLI --framing-audit smoke check.
        import importlib.util
        runner_path = repo_root / "tests" / "playtest" / "run_playtests.py"
        spec = importlib.util.spec_from_file_location("run_playtests_mod", runner_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as td:
            rc = mod.main([
                "--candidate",
                "--spec", str(spec_path),
                "--framing-audit",
                "--captures-dir", td,
            ])
            self.assertEqual(rc, 0)
            self.assertTrue((Path(td) / "framing-audit-report.json").is_file())

    def test_t_tool_09_60hz_clip_isolation_and_artifact_copy(self) -> None:
        """PT-21/PT-25/PT-26 must run isolated at 60 Hz and copy _frames dirs + clip/trace/coverage outputs."""
        import importlib.util

        repo_root = Path(__file__).resolve().parents[3]
        runner_path = repo_root / "tests" / "playtest" / "run_playtests.py"
        spec = importlib.util.spec_from_file_location("run_playtests_iso_mod", runner_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        parsed = [
            (Path("PT-21.json"), {"id": "PT-21", "kind": "Capture", "resolution": [2560, 1440], "steps": []}),
            (Path("PT-25.json"), {"id": "PT-25", "kind": "Capture", "resolution": [2560, 1440], "steps": []}),
            (Path("PT-26.json"), {"id": "PT-26", "kind": "Capture", "resolution": [1920, 1080], "steps": []}),
            (Path("PT-04.json"), {"id": "PT-04", "kind": "Capture", "resolution": [2560, 1440], "steps": []}),
        ]
        isolated, capture_batch, other_batch = mod.partition_scripts_for_batching(parsed)
        iso_ids = {d["id"] for _, d in isolated}
        cap_ids = {d["id"] for _, d in capture_batch}
        self.assertEqual(iso_ids, {"PT-21", "PT-25", "PT-26"})
        self.assertEqual(cap_ids, {"PT-04"})
        self.assertEqual(other_batch, [])

        pt21_data = {
            "id": "PT-21",
            "evidence": ["PT-21-D1-routeA.clip.json", "PT-21-coverage.json"],
            "steps": [
                {"op": "record_begin", "clipStem": "PT-21-D1-routeA", "fps": 60},
                {"op": "follow_route", "output": "PT-21-D1-routeA-trace.json"},
                {"op": "record_end", "output": "PT-21-D1-routeA.clip.json"},
                {"op": "probe_subject", "output": "PT-21-probe-01.json"},
                {"op": "audit_coverage", "output": "PT-21-coverage.json"},
            ],
        }
        outputs = mod._collect_script_outputs(pt21_data)
        out_dirs = mod._collect_script_output_dirs(pt21_data)
        self.assertIn("PT-21-D1-routeA-trace.json", outputs)
        self.assertIn("PT-21-probe-01.json", outputs)
        self.assertIn("PT-21-D1-routeA.mkv", outputs)
        self.assertEqual(out_dirs, ["PT-21-D1-routeA_frames"])

        with tempfile.TemporaryDirectory() as td:
            pkg_dir = Path(td) / "pkg"
            cap_dir = Path(td) / "cap"
            (pkg_dir / "PT-21-D1-routeA_frames").mkdir(parents=True)
            (pkg_dir / "PT-21-D1-routeA_frames" / "frame_000000.png").write_bytes(b"png")
            (pkg_dir / "PT-21-D1-routeA-trace.json").write_text("{}", encoding="utf-8")
            (pkg_dir / "PT-21-D1-routeA.clip.json").write_text("{}", encoding="utf-8")
            mod._copy_packaged_script_artifacts(pkg_dir, cap_dir, outputs, out_dirs)
            self.assertTrue((cap_dir / "PT-21-D1-routeA_frames" / "frame_000000.png").is_file())
            self.assertTrue((cap_dir / "PT-21-D1-routeA-trace.json").is_file())
            self.assertTrue((cap_dir / "PT-21-D1-routeA.clip.json").is_file())

    def test_t_tool_09_pt13_compose_uses_measured_bounds_and_archives_originals(self) -> None:
        """BF-02: _compose_pt13_sheets reads widgetBounds from sidecars and preserves per-state originals."""
        import importlib.util
        import json
        try:
            from PIL import Image  # type: ignore
        except ImportError:
            self.skipTest("Pillow (PIL) not installed in current Python interpreter")

        run_playtests_path = Path(__file__).resolve().parents[1] / "run_playtests.py"
        spec = importlib.util.spec_from_file_location("run_playtests_pt13", run_playtests_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)
            states = ("idle", "hover", "pressed", "selected", "disabled")
            for idx, st in enumerate(states):
                for kind in ("disp", "cam", "pass"):
                    png_p = cap_dir / f"_PT-13-st-{kind}-{st}.png"
                    im = Image.new("RGB", (1920, 1080), (40 + idx * 30, 60 + idx * 20, 80))
                    im.save(png_p)
                    meta = {
                        "schemaVersion": 1,
                        "observedBackbufferWidth": 1920,
                        "observedBackbufferHeight": 1080,
                        "graphicsQualityPreset": "Epic",
                        "widgetBounds": {
                            "pointer": [920, 120, 1020, 200],
                            "tabButtons": [560, 340, 1360, 400],
                            "dropdownsCheckbox": [560, 420, 1360, 600],
                            "slidersCheckbox": [560, 420, 1360, 600],
                            "passTimePresets": [640, 580, 1280, 740],
                            "actionButtons": [560, 740, 1360, 820],
                            "modalOverview": [530, 210, 1390, 870],
                        },
                    }
                    (cap_dir / f"_PT-13-st-{kind}-{st}.meta.json").write_text(json.dumps(meta), encoding="utf-8")

            mod._compose_pt13_sheets(cap_dir)
            self.assertTrue((cap_dir / "PT-13-states.png").is_file())
            self.assertTrue((cap_dir / "PT-13-states.meta.json").is_file())
            orig_dir = cap_dir / "PT-13-states-originals"
            self.assertTrue(orig_dir.is_dir())
            self.assertEqual(len(list(orig_dir.glob("_PT-13-st-*.png"))), 15)
            composed_meta = json.loads((cap_dir / "PT-13-states.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(composed_meta.get("originalsDir"), "PT-13-states-originals")
            self.assertEqual(len(composed_meta.get("constituents", [])), 15)

    def test_t_tool_09_security_and_validator_regressions(self) -> None:
        """SP-3/SP-5/NaN/doorId regressions in comparator and validators."""
        import json
        from tests.playtest.evidence.validators import _load_calibrated_catalog_ids

        # SP-5: boolean schemaVersion rejected in comparator manifest.
        with tempfile.TemporaryDirectory() as td:
            bundle_dir = Path(td)
            manifest = _make_good_comparator_manifest()
            manifest["schemaVersion"] = True
            errs_bool = validate_comparator_bundle(bundle_dir, manifest, require_files_on_disk=False)
            self.assertTrue(any("schemaVersion" in e for e in errs_bool), errs_bool)

            # SP-3: mkvFile traversal escaping bundle_dir rejected.
            manifest2 = _make_good_comparator_manifest()
            manifest2["clips"][0]["mkvFile"] = "../escaped.mkv"
            errs_trav = validate_comparator_bundle(bundle_dir, manifest2, require_files_on_disk=True)
            self.assertTrue(any("escaping" in e.lower() or "escapes" in e.lower() for e in errs_trav), errs_trav)

        # NaN/inf bypass rejected in validate_subtle_source_motion.
        nan_metrics = {
            "sourceId": "M01",
            "activeDisplacementPx": float("nan"),
            "activeRoiRmse": 0.01,
            "resumedDisplacementPx": 4.0,
            "resumedRoiRmse": 0.01,
            "pausedDisplacementPx": float("nan"),
            "pausedRoiRmse": float("inf"),
            "simulationFrozenDuringPause": True,
        }
        errs_nan = validate_subtle_source_motion(nan_metrics)
        self.assertTrue(any("non-finite" in e for e in errs_nan), errs_nan)

        # doorId fallback loaded from SJ_Doors_D*.json.
        with tempfile.TemporaryDirectory() as td:
            data_dir = Path(td) / "Data"
            routes_dir = Path(td) / "Routes"
            data_dir.mkdir()
            routes_dir.mkdir()
            (data_dir / "SJ_Doors_D1_01.json").write_text(
                json.dumps({"rows": [{"doorId": "BLD_D1_001_Door_01"}, {"id": "BLD_D1_002_Door_01"}]}),
                encoding="utf-8",
            )
            catalog = _load_calibrated_catalog_ids(data_dir, routes_dir)
            self.assertIn("BLD_D1_001_Door_01", catalog["doors"])
            self.assertIn("BLD_D1_002_Door_01", catalog["doors"])

    def test_t_tool_09_pt30_parity_manifest_validation(self) -> None:
        """PT-30 Look-Lock 8-board side-by-side contact index builder and validator."""
        import importlib.util
        import json
        from evidence.validators import PT30_PARITY_BOARDS, validate_pt30_parity_manifest

        repo_root = Path(__file__).resolve().parents[3]
        ref_dir = repo_root / "docs" / "references" / "v0.2.2"
        runner_path = repo_root / "tests" / "playtest" / "run_playtests.py"
        spec = importlib.util.spec_from_file_location("run_playtests_pt30_mod", runner_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)
            for cap_file, ref_file, board_id in PT30_PARITY_BOARDS:
                (cap_dir / cap_file).write_bytes(b"png-stub")
                meta = {
                    "schemaVersion": 1,
                    "checkId": "PT-30",
                    "parityBoard": board_id,
                    "boardFile": ref_file,
                    "expectedWidth": 2560,
                    "expectedHeight": 1440,
                    "observedBackbufferWidth": 2560,
                    "observedBackbufferHeight": 1440,
                    "lensBlocked": False,
                }
                (cap_dir / Path(cap_file).with_suffix(".meta.json").name).write_text(
                    json.dumps(meta),
                    encoding="utf-8",
                )
            mod._build_pt30_parity_index(cap_dir, references_dir=ref_dir)
            self.assertTrue((cap_dir / "PT-30-parity-index.json").is_file())
            self.assertTrue((cap_dir / "PT-30-parity-index.html").is_file())
            self.assertEqual(
                validate_pt30_parity_manifest(cap_dir, references_dir=ref_dir, require_images=True),
                [],
            )
            from evidence.validators import _load_calibrated_catalog_ids
            live_catalog = _load_calibrated_catalog_ids(repo_root / "Content" / "Data", repo_root / "tests" / "playtest" / "routes")
            self.assertIn("M15", live_catalog["motion"])
            self.assertIn("M16", live_catalog["motion"])
            self.assertEqual(len(live_catalog["motion"]), 16)

            # Negative control: mismatched parityBoard, blocked lens, and missing lensBlocked rejected.
            bad_meta_p = cap_dir / Path(PT30_PARITY_BOARDS[0][0]).with_suffix(".meta.json").name
            bad_meta = json.loads(bad_meta_p.read_text(encoding="utf-8"))
            bad_meta["parityBoard"] = "2A"
            bad_meta["lensBlocked"] = True
            bad_meta_p.write_text(json.dumps(bad_meta), encoding="utf-8")
            errs = validate_pt30_parity_manifest(cap_dir, references_dir=ref_dir, require_images=True)
            self.assertTrue(any("parityBoard MISMATCH" in e for e in errs), errs)
            self.assertTrue(any("BLOCKED LENS" in e for e in errs), errs)

            bad_meta.pop("lensBlocked", None)
            bad_meta_p.write_text(json.dumps(bad_meta), encoding="utf-8")
            mod._build_pt30_parity_index(cap_dir, references_dir=ref_dir)
            idx_data = json.loads((cap_dir / "PT-30-parity-index.json").read_text(encoding="utf-8"))
            self.assertIsNone(idx_data["pairs"][0]["lensBlocked"])
            errs_missing = validate_pt30_parity_manifest(cap_dir, references_dir=ref_dir, require_images=True)
            self.assertTrue(any("MISSING LENS PROBE FIELD" in e for e in errs_missing), errs_missing)

    def test_smoke_mode_excludes_pt15_and_heavy_clips_and_fast_video_codec(self) -> None:
        """Verify --smoke selects PT-30 only (excluding PT-15 and 21h 60Hz clip scripts) and fast H.264/HEVC codec wiring."""
        import importlib.util
        from unittest import mock
        from evidence.recorder import encode_png_sequence_to_video

        repo_root = Path(__file__).resolve().parents[3]
        runner_path = repo_root / "tests" / "playtest" / "run_playtests.py"
        spec = importlib.util.spec_from_file_location("run_playtests_smoke_mod", runner_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        # 1. time module imported & DEFAULT_BASELINES_DIR exists
        self.assertTrue(hasattr(mod, "time"))
        self.assertTrue(mod.DEFAULT_BASELINES_DIR.is_dir())

        # 2. --smoke selects PT-30 only (excludes PT-15 per DEC-161 and 21h PT-21/PT-25/PT-26) and validates cleanly
        discovered = mod.discover_scripts(repo_root / "tests" / "playtest" / "scripts", None)
        self.assertNotIn("PT-15", {sp.stem for sp in discovered})
        parsed = []
        for sp in discovered:
            ok_s, data, _ = mod.validate_script_schema(sp)
            self.assertTrue(ok_s)
            parsed.append((sp, data))
        smoke_selected = mod.select_smoke_scripts(parsed)
        smoke_ids = {sp.stem for sp, _ in smoke_selected}
        self.assertEqual(smoke_ids, {"PT-30"})
        for excluded in ("PT-15", "PT-21", "PT-25", "PT-26"):
            self.assertNotIn(excluded, smoke_ids)
        self.assertEqual(mod.main(["--smoke", "--validate-only"]), 0)

        # 3. Unsupported clip codec fails closed; h264 uses libx264 fast preset
        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)
            frames_dir = cap_dir / "clip_frames"
            frames_dir.mkdir()
            (frames_dir / "frame_000000.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
            with self.assertRaises(ValueError):
                encode_png_sequence_to_video(frames_dir, cap_dir / "out.mp4", codec="bogus", ffmpeg_bin=Path("ffmpeg"))
            out_mp4 = cap_dir / "out.mp4"
            def fake_run(cmd, **kwargs):
                out_mp4.write_bytes(b"mp4-stub")
                return mock.Mock(returncode=0, stdout="", stderr="")
            with mock.patch("evidence.recorder.subprocess.run", side_effect=fake_run) as mrun:
                man = encode_png_sequence_to_video(frames_dir, out_mp4, codec="h264", ffmpeg_bin=Path("ffmpeg"))
            self.assertEqual(man["codec"], "h264")
            self.assertIn("libx264", mrun.call_args.args[0])

    def test_t_tool_09_v0212_join_evidence_dec137_and_pt30_extra_d2_views(self) -> None:
        """v0.2.12 --join-evidence validates 19-script DEC-137 coverage (no PT-15) + PT-30 (8 boards + D2 views) without v0.1.6 comparator."""
        import importlib.util
        import json
        from evidence.validators import (
            DEC137_V0212_SCRIPT_IDS,
            PT30_PARITY_BOARDS,
            PT30_V0212_EXTRA_D2_VIEWS,
        )

        self.assertEqual(len(DEC137_V0212_SCRIPT_IDS), 19)
        self.assertNotIn("PT-15", DEC137_V0212_SCRIPT_IDS)

        repo_root = Path(__file__).resolve().parents[3]
        spec_v0212 = repo_root / "docs" / "specs" / "v0.2.12-technical-spec.md"
        ref_dir = repo_root / "docs" / "references" / "v0.2.2"
        runner_path = repo_root / "tests" / "playtest" / "run_playtests.py"
        spec = importlib.util.spec_from_file_location("run_playtests_v0212_mod", runner_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        # 1. All 29 active PT-* scripts pass schema validation and --framing-audit passes on v0.2.12 spec.
        self.assertEqual(mod.main(["--validate-only"]), 0)
        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)
            rc_frame = mod.main([
                "--candidate",
                "--spec", str(spec_v0212),
                "--framing-audit",
                "--captures-dir", str(cap_dir),
            ])
            self.assertEqual(rc_frame, 0)
            frame_rep = json.loads((cap_dir / "framing-audit-report.json").read_text(encoding="utf-8"))
            self.assertIn("CONN_D2_069", frame_rep["calibratedSubjectIds"])
            self.assertIn("BLD_D2_088", frame_rep["calibratedSubjectIds"])

        # 2. v0.2.12 --join-evidence succeeds without comparator_v016/ or PT-15 reports when all 19 DEC-137 scripts and PT-30 (8+10) are present.
        digests = _make_good_digests()

        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)

            cov_keys = [f"{sid}-coverage" for sid in DEC137_V0212_SCRIPT_IDS]
            cov_recs = [
                {
                    "key": f"{sid}-coverage",
                    "scriptId": sid,
                    "runId": "run_20261218_001",
                    "visibleAnchorFraction": 1.0,
                    **digests,
                }
                for sid in DEC137_V0212_SCRIPT_IDS
            ]
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": cov_keys, "records": cov_recs}),
                encoding="utf-8",
            )

            for cap_file, ref_file, board_id in PT30_PARITY_BOARDS:
                (cap_dir / cap_file).write_bytes(b"png-stub")
                meta = {
                    "schemaVersion": 1,
                    "checkId": "PT-30",
                    "parityBoard": board_id,
                    "boardFile": ref_file,
                    "expectedWidth": 2560,
                    "expectedHeight": 1440,
                    "observedBackbufferWidth": 2560,
                    "observedBackbufferHeight": 1440,
                    "lensBlocked": False,
                }
                (cap_dir / Path(cap_file).with_suffix(".meta.json").name).write_text(json.dumps(meta), encoding="utf-8")

            for extra_file in PT30_V0212_EXTRA_D2_VIEWS:
                (cap_dir / extra_file).write_bytes(b"png-stub")
                meta = {
                    "schemaVersion": 1,
                    "checkId": "PT-30",
                    "subjectId": "D2_SubZoneA_Day_ROI",
                    "expectedWidth": 2560,
                    "expectedHeight": 1440,
                    "observedBackbufferWidth": 2560,
                    "observedBackbufferHeight": 1440,
                    "lensBlocked": False,
                }
                (cap_dir / Path(extra_file).with_suffix(".meta.json").name).write_text(json.dumps(meta), encoding="utf-8")

            mod._build_pt30_parity_index(cap_dir, references_dir=ref_dir)
            rc_join = mod.main(["--spec", str(spec_v0212), "--captures-dir", str(cap_dir), "--join-evidence"])
            self.assertEqual(rc_join, 0)
            cov_out = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertEqual(cov_out["status"], "PASS")
            self.assertFalse(cov_out["comparatorRequired"])
            self.assertEqual(cov_out["requiredScriptCount"], 19)

            # Negative control 1: Missing one DEC-137 script fails --join-evidence.
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": cov_keys[:-1], "records": cov_recs[:-1]}),
                encoding="utf-8",
            )
            self.assertEqual(mod.main(["--spec", str(spec_v0212), "--captures-dir", str(cap_dir), "--join-evidence"]), 1)
            cov_miss = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertTrue(any("MISSING REQUIRED DEC-137" in e for e in cov_miss["errors"]), cov_miss["errors"])

            # Restore coverage; Negative control 2: Blocked lens on extra D2 PT-30 view fails --join-evidence.
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": cov_keys, "records": cov_recs}),
                encoding="utf-8",
            )
            extra_meta_p = cap_dir / Path(PT30_V0212_EXTRA_D2_VIEWS[0]).with_suffix(".meta.json").name
            extra_meta = json.loads(extra_meta_p.read_text(encoding="utf-8"))
            extra_meta["lensBlocked"] = True
            extra_meta_p.write_text(json.dumps(extra_meta), encoding="utf-8")
            self.assertEqual(mod.main(["--spec", str(spec_v0212), "--captures-dir", str(cap_dir), "--join-evidence"]), 1)
            cov_blk = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertTrue(any("PT-30 BLOCKED LENS" in e for e in cov_blk["errors"]), cov_blk["errors"])

    def test_t_tool_09_v0213_join_evidence_dec142_and_pt30_extra_d5_views(self) -> None:
        """v0.2.13 --join-evidence validates 21-script DEC-142 coverage (no PT-15) + PT-30 (8 boards + D5 views)."""
        import importlib.util
        import json
        from evidence.validators import (
            DEC142_V0213_SCRIPT_IDS,
            PT30_PARITY_BOARDS,
            PT30_V0213_EXTRA_D5_VIEWS,
        )

        self.assertEqual(len(DEC142_V0213_SCRIPT_IDS), 21)
        self.assertIn("PT-22", DEC142_V0213_SCRIPT_IDS)
        self.assertIn("PT-23", DEC142_V0213_SCRIPT_IDS)
        self.assertNotIn("PT-15", DEC142_V0213_SCRIPT_IDS)
        self.assertNotIn("PT-21", DEC142_V0213_SCRIPT_IDS)
        self.assertNotIn("PT-25", DEC142_V0213_SCRIPT_IDS)
        self.assertEqual(len(PT30_V0213_EXTRA_D5_VIEWS), 10)

        repo_root = Path(__file__).resolve().parents[3]
        spec_v0213 = repo_root / "docs" / "specs" / "v0.2.13-technical-spec.md"
        ref_dir = repo_root / "docs" / "references" / "v0.2.2"
        runner_path = repo_root / "tests" / "playtest" / "run_playtests.py"
        spec = importlib.util.spec_from_file_location("run_playtests_v0213_mod", runner_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        # 1. Verify capture sets register new D5 Low/Rain/Snow captures and --validate-only / --framing-audit pass.
        self.assertIn("PT-03-low-d5-terraces.png", mod.EXPECTED_PNG_DIMENSIONS)
        self.assertIn("PT-03-low-d5-terraces.png", mod.LOW_TIER_CAPTURE_PNGS)
        self.assertIn("PT-09-d5-cross-stairs-rain.png", mod.RAIN_CAPTURE_PNGS)
        self.assertIn("PT-19-d5-cloister-079-rain.png", mod.RAIN_CAPTURE_PNGS)
        self.assertIn("PT-19-d5-cloister-083-rain.png", mod.RAIN_CAPTURE_PNGS)
        self.assertIn("PT-09-d5-overlook-balustrade-snow.png", mod.SNOW_CAPTURE_PNGS)
        self.assertIn("PT-19-d5-cloister-079-snow.png", mod.SNOW_CAPTURE_PNGS)
        self.assertIn("PT-19-d5-cloister-083-snow.png", mod.SNOW_CAPTURE_PNGS)
        self.assertTrue(mod._is_v0213_spec(spec_v0213))
        self.assertFalse(mod._is_v0212_spec(spec_v0213))

        self.assertEqual(mod.main(["--validate-only"]), 0)
        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)
            rc_frame = mod.main([
                "--candidate",
                "--spec", str(spec_v0213),
                "--framing-audit",
                "--captures-dir", str(cap_dir),
            ])
            self.assertEqual(rc_frame, 0)
            frame_rep = json.loads((cap_dir / "framing-audit-report.json").read_text(encoding="utf-8"))
            self.assertIn("CONN_D5_079", frame_rep["calibratedSubjectIds"])
            self.assertIn("CONN_D5_083", frame_rep["calibratedSubjectIds"])
            self.assertIn("CONN_D5_084", frame_rep["calibratedSubjectIds"])
            self.assertIn("BLD_D5_057", frame_rep["calibratedSubjectIds"])

        # 2. v0.2.13 --join-evidence passes without PT-15 reports when all 21 DEC-142 scripts and PT-30 (8+10 D5) are present.
        digests = _make_good_digests()

        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)

            cov_keys = [f"{sid}-coverage" for sid in DEC142_V0213_SCRIPT_IDS]
            cov_recs = [
                {
                    "key": f"{sid}-coverage",
                    "scriptId": sid,
                    "runId": "run_20261219_001",
                    "visibleAnchorFraction": 1.0,
                    **digests,
                }
                for sid in DEC142_V0213_SCRIPT_IDS
            ]
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": cov_keys, "records": cov_recs}),
                encoding="utf-8",
            )

            for cap_file, ref_file, board_id in PT30_PARITY_BOARDS:
                (cap_dir / cap_file).write_bytes(b"png-stub")
                meta = {
                    "schemaVersion": 1,
                    "checkId": "PT-30",
                    "parityBoard": board_id,
                    "boardFile": ref_file,
                    "expectedWidth": 2560,
                    "expectedHeight": 1440,
                    "observedBackbufferWidth": 2560,
                    "observedBackbufferHeight": 1440,
                    "lensBlocked": False,
                }
                (cap_dir / Path(cap_file).with_suffix(".meta.json").name).write_text(json.dumps(meta), encoding="utf-8")

            for extra_file in PT30_V0213_EXTRA_D5_VIEWS:
                (cap_dir / extra_file).write_bytes(b"png-stub")
                meta = {
                    "schemaVersion": 1,
                    "checkId": "PT-30",
                    "subjectId": "D5_SubZoneC_Day_ROI",
                    "expectedWidth": 2560,
                    "expectedHeight": 1440,
                    "observedBackbufferWidth": 2560,
                    "observedBackbufferHeight": 1440,
                    "lensBlocked": False,
                }
                (cap_dir / Path(extra_file).with_suffix(".meta.json").name).write_text(json.dumps(meta), encoding="utf-8")

            mod._build_pt30_parity_index(cap_dir, references_dir=ref_dir)
            idx_data = json.loads((cap_dir / "PT-30-parity-index.json").read_text(encoding="utf-8"))
            self.assertEqual(idx_data["extraViewCount"], 10)
            self.assertEqual(idx_data["extraD5ViewCount"], 10)
            rc_join = mod.main(["--spec", str(spec_v0213), "--captures-dir", str(cap_dir), "--join-evidence"])
            self.assertEqual(rc_join, 0)
            cov_out = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertEqual(cov_out["status"], "PASS")
            self.assertFalse(cov_out["comparatorRequired"])
            self.assertEqual(cov_out["requiredScriptCount"], 21)

            # Negative control 1: Missing PT-23 from DEC-142 coverage fails --join-evidence.
            filtered_keys = [k for k in cov_keys if not k.startswith("PT-23")]
            filtered_recs = [r for r in cov_recs if r["scriptId"] != "PT-23"]
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": filtered_keys, "records": filtered_recs}),
                encoding="utf-8",
            )
            self.assertEqual(mod.main(["--spec", str(spec_v0213), "--captures-dir", str(cap_dir), "--join-evidence"]), 1)
            cov_miss = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertTrue(any("MISSING REQUIRED DEC-142" in e and "PT-23" in e for e in cov_miss["errors"]), cov_miss["errors"])

            # Restore coverage; Negative control 2: Blocked lens on extra D5 PT-30 view fails --join-evidence.
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": cov_keys, "records": cov_recs}),
                encoding="utf-8",
            )
            extra_meta_p = cap_dir / Path(PT30_V0213_EXTRA_D5_VIEWS[0]).with_suffix(".meta.json").name
            extra_meta = json.loads(extra_meta_p.read_text(encoding="utf-8"))
            extra_meta["lensBlocked"] = True
            extra_meta_p.write_text(json.dumps(extra_meta), encoding="utf-8")
            self.assertEqual(mod.main(["--spec", str(spec_v0213), "--captures-dir", str(cap_dir), "--join-evidence"]), 1)
            cov_blk = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertTrue(any("PT-30 BLOCKED LENS" in e for e in cov_blk["errors"]), cov_blk["errors"])

    def test_t_tool_09_v0214_join_evidence_dec147_and_pt30_extra_views(self) -> None:
        """v0.2.14 --join-evidence validates 21-script DEC-147 coverage (no PT-15) + PT-30 (8 boards + 14 v0.2.14 views)."""
        import importlib.util
        import json
        from evidence.validators import (
            DEC147_V0214_SCRIPT_IDS,
            PT30_PARITY_BOARDS,
            PT30_V0214_EXTRA_VIEWS,
        )

        self.assertEqual(len(DEC147_V0214_SCRIPT_IDS), 21)
        self.assertIn("PT-22", DEC147_V0214_SCRIPT_IDS)
        self.assertIn("PT-23", DEC147_V0214_SCRIPT_IDS)
        self.assertNotIn("PT-15", DEC147_V0214_SCRIPT_IDS)
        self.assertNotIn("PT-21", DEC147_V0214_SCRIPT_IDS)
        self.assertNotIn("PT-25", DEC147_V0214_SCRIPT_IDS)
        self.assertEqual(len(PT30_V0214_EXTRA_VIEWS), 14)

        repo_root = Path(__file__).resolve().parents[3]
        spec_v0214 = repo_root / "docs" / "specs" / "v0.2.14-technical-spec.md"
        ref_dir = repo_root / "docs" / "references" / "v0.2.2"
        runner_path = repo_root / "tests" / "playtest" / "run_playtests.py"
        spec = importlib.util.spec_from_file_location("run_playtests_v0214_mod", runner_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        # 1. Verify v0.2.14 Low/Rain/Snow registries & spec predicate preserve backward compatibility.
        for low_png in ("PT-03-low-d3-guild.png", "PT-03-low-d6-shrine.png"):
            self.assertIn(low_png, mod.EXPECTED_PNG_DIMENSIONS)
            self.assertIn(low_png, mod.LOW_TIER_CAPTURE_PNGS)
        self.assertIn("PT-09-d6-seacliff-rain.png", mod.RAIN_CAPTURE_PNGS)
        self.assertIn("PT-09-d2-clad-slope-snow.png", mod.SNOW_CAPTURE_PNGS)
        self.assertTrue(mod._is_v0214_spec(spec_v0214))
        self.assertFalse(mod._is_v0213_spec(spec_v0214))
        self.assertFalse(mod._is_v0212_spec(spec_v0214))

        self.assertEqual(mod.main(["--validate-only"]), 0)
        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)
            rc_frame = mod.main([
                "--candidate",
                "--spec", str(spec_v0214),
                "--framing-audit",
                "--captures-dir", str(cap_dir),
            ])
            self.assertEqual(rc_frame, 0)
            frame_rep = json.loads((cap_dir / "framing-audit-report.json").read_text(encoding="utf-8"))
            for req_sid in (
                "LM_CanalWarehouse",
                "LM_BlackMarketDen",
                "LM_PortGuildhall",
                "LM_MartialHall",
                "CONN_D5_053",
                "CONN_D1_085",
                "CONN_D2_098",
                "CONN_D3_102",
                "CONN_D4_109",
                "CONN_D6_123",
            ):
                self.assertIn(req_sid, frame_rep["calibratedSubjectIds"])

        # 2. v0.2.14 --join-evidence passes without PT-15 reports when all 21 DEC-147 scripts and PT-30 (8+14) are present.
        digests = _make_good_digests()

        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)

            cov_keys = [f"{sid}-coverage" for sid in DEC147_V0214_SCRIPT_IDS]
            cov_recs = [
                {
                    "key": f"{sid}-coverage",
                    "scriptId": sid,
                    "runId": "run_20261220_001",
                    "visibleAnchorFraction": 1.0,
                    **digests,
                }
                for sid in DEC147_V0214_SCRIPT_IDS
            ]
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": cov_keys, "records": cov_recs}),
                encoding="utf-8",
            )

            for cap_file, ref_file, board_id in PT30_PARITY_BOARDS:
                (cap_dir / cap_file).write_bytes(b"png-stub")
                meta = {
                    "schemaVersion": 1,
                    "checkId": "PT-30",
                    "parityBoard": board_id,
                    "boardFile": ref_file,
                    "expectedWidth": 2560,
                    "expectedHeight": 1440,
                    "observedBackbufferWidth": 2560,
                    "observedBackbufferHeight": 1440,
                    "lensBlocked": False,
                }
                (cap_dir / Path(cap_file).with_suffix(".meta.json").name).write_text(json.dumps(meta), encoding="utf-8")

            for extra_file in PT30_V0214_EXTRA_VIEWS:
                (cap_dir / extra_file).write_bytes(b"png-stub")
                meta = {
                    "schemaVersion": 1,
                    "checkId": "PT-30",
                    "subjectId": "LM_CanalWarehouse",
                    "expectedWidth": 2560,
                    "expectedHeight": 1440,
                    "observedBackbufferWidth": 2560,
                    "observedBackbufferHeight": 1440,
                    "lensBlocked": False,
                }
                (cap_dir / Path(extra_file).with_suffix(".meta.json").name).write_text(json.dumps(meta), encoding="utf-8")

            mod._build_pt30_parity_index(cap_dir, references_dir=ref_dir)
            idx_data = json.loads((cap_dir / "PT-30-parity-index.json").read_text(encoding="utf-8"))
            self.assertEqual(idx_data["extraViewCount"], 14)
            self.assertEqual(idx_data["extraV0214ViewCount"], 14)
            rc_join = mod.main(["--spec", str(spec_v0214), "--captures-dir", str(cap_dir), "--join-evidence"])
            self.assertEqual(rc_join, 0)
            cov_out = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertEqual(cov_out["status"], "PASS")
            self.assertFalse(cov_out["comparatorRequired"])
            self.assertEqual(cov_out["requiredScriptCount"], 21)

            # Negative control 1: Missing PT-22 from DEC-147 coverage fails --join-evidence.
            filtered_keys = [k for k in cov_keys if not k.startswith("PT-22")]
            filtered_recs = [r for r in cov_recs if r["scriptId"] != "PT-22"]
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": filtered_keys, "records": filtered_recs}),
                encoding="utf-8",
            )
            self.assertEqual(mod.main(["--spec", str(spec_v0214), "--captures-dir", str(cap_dir), "--join-evidence"]), 1)
            cov_miss = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertTrue(any("MISSING REQUIRED DEC-147" in e and "PT-22" in e for e in cov_miss["errors"]), cov_miss["errors"])

            # Restore coverage; Negative control 2: Blocked lens on extra v0.2.14 PT-30 view fails --join-evidence.
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": cov_keys, "records": cov_recs}),
                encoding="utf-8",
            )
            extra_meta_p = cap_dir / Path(PT30_V0214_EXTRA_VIEWS[0]).with_suffix(".meta.json").name
            extra_meta = json.loads(extra_meta_p.read_text(encoding="utf-8"))
            extra_meta["lensBlocked"] = True
            extra_meta_p.write_text(json.dumps(extra_meta), encoding="utf-8")
            self.assertEqual(mod.main(["--spec", str(spec_v0214), "--captures-dir", str(cap_dir), "--join-evidence"]), 1)
            cov_blk = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertTrue(any("PT-30 BLOCKED LENS" in e for e in cov_blk["errors"]), cov_blk["errors"])

    def test_t_tool_09_v0216_join_evidence_dec154_pt29_and_pt30_d3_views(self) -> None:
        """v0.2.16 --join-evidence validates 21-script DEC-154 coverage (no PT-15) + PT-29 5-preset effectivePreset + PT-30 (8+10 D3 proof cameras)."""
        import importlib.util
        import json
        from evidence.validators import (
            DEC154_V0216_SCRIPT_IDS,
            PT29_REQUIRED_PRESETS,
            PT30_PARITY_BOARDS,
            PT30_V0216_EXTRA_VIEWS,
            validate_pt29_effective_presets,
        )

        self.assertEqual(len(DEC154_V0216_SCRIPT_IDS), 21)
        self.assertIn("PT-22", DEC154_V0216_SCRIPT_IDS)
        self.assertIn("PT-23", DEC154_V0216_SCRIPT_IDS)
        self.assertNotIn("PT-15", DEC154_V0216_SCRIPT_IDS)
        self.assertNotIn("PT-21", DEC154_V0216_SCRIPT_IDS)
        self.assertNotIn("PT-25", DEC154_V0216_SCRIPT_IDS)
        self.assertEqual(len(PT30_V0216_EXTRA_VIEWS), 10)
        self.assertEqual(PT29_REQUIRED_PRESETS, ("Low", "Medium", "High", "Epic", "Cinematic"))

        repo_root = Path(__file__).resolve().parents[3]
        spec_v0216 = repo_root / "docs" / "specs" / "v0.2.16-technical-spec.md"
        ref_dir = repo_root / "docs" / "references" / "v0.2.2"
        runner_path = repo_root / "tests" / "playtest" / "run_playtests.py"
        spec = importlib.util.spec_from_file_location("run_playtests_v0216_mod", runner_path)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        # 1. Verify v0.2.16 Rain/Snow witness registries & spec predicate preserve v0.2.12-v0.2.14 compatibility.
        for rain_png in (
            "PT-09-d3-env-guildwest-arcade-rain.png",
            "PT-09-d3-env-silver-arcade-rain.png",
            "PT-19-d3-arcade-104-rain.png",
            "PT-19-d3-arcade-109-rain.png",
        ):
            self.assertIn(rain_png, mod.RAIN_CAPTURE_PNGS)
        for snow_png in (
            "PT-09-d3-env-eastcliff-snow.png",
            "PT-09-d3-env-westbank-snow.png",
            "PT-19-d3-arcade-104-snow.png",
            "PT-19-d3-arcade-109-snow.png",
        ):
            self.assertIn(snow_png, mod.SNOW_CAPTURE_PNGS)
        self.assertTrue(mod._is_v0216_spec(spec_v0216))
        self.assertFalse(mod._is_v0214_spec(spec_v0216))
        self.assertFalse(mod._is_v0213_spec(spec_v0216))
        self.assertFalse(mod._is_v0212_spec(spec_v0216))

        # 2. Standalone PT-29 5-preset effectivePreset validation (pass + negative controls).
        valid_pt29 = [{"requestedPreset": p, "effectivePreset": p} for p in PT29_REQUIRED_PRESETS]
        self.assertEqual(validate_pt29_effective_presets(valid_pt29), [])
        fake_pt29 = [{"requestedPreset": p, "effectivePreset": "Epic"} for p in PT29_REQUIRED_PRESETS]
        errs_fake = validate_pt29_effective_presets(fake_pt29)
        self.assertTrue(any("FALSE PRESET EVIDENCE" in e for e in errs_fake), errs_fake)
        errs_short = validate_pt29_effective_presets(valid_pt29[:-1])
        self.assertTrue(any("INCOMPLETE PRESET SWEEP" in e for e in errs_short), errs_short)

        # 3. All 29 active PT-* scripts validate cleanly & --framing-audit passes on v0.2.16 spec.
        self.assertEqual(mod.main(["--validate-only"]), 0)
        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)
            rc_frame = mod.main([
                "--candidate",
                "--spec", str(spec_v0216),
                "--framing-audit",
                "--captures-dir", str(cap_dir),
            ])
            self.assertEqual(rc_frame, 0)
            frame_rep = json.loads((cap_dir / "framing-audit-report.json").read_text(encoding="utf-8"))
            for req_sid in (
                "BLD_D3_039",
                "BLD_D3_040",
                "BLD_D3_051",
                "BLD_D3_055",
                "BLD_D3_056",
                "CONN_D3_103",
                "CONN_D3_109",
                "CONN_D3_112",
                "LM_CustomsHouse",
                "LM_PortGuildhall",
            ):
                self.assertIn(req_sid, frame_rep["calibratedSubjectIds"])

        # 4. v0.2.16 --join-evidence passes without PT-15 reports with 21 DEC-154 scripts, 5-preset PT-29, and PT-30 (8+10).
        digests = _make_good_digests()

        with tempfile.TemporaryDirectory() as td:
            cap_dir = Path(td)
            (cap_dir / "PT-29-preset-parity.json").write_text(
                json.dumps({"schemaVersion": 1, "records": valid_pt29}),
                encoding="utf-8",
            )

            cov_keys = [f"{sid}-coverage" for sid in DEC154_V0216_SCRIPT_IDS]
            cov_recs = [
                {
                    "key": f"{sid}-coverage",
                    "scriptId": sid,
                    "runId": "run_20261221_001",
                    "visibleAnchorFraction": 1.0,
                    **digests,
                }
                for sid in DEC154_V0216_SCRIPT_IDS
            ]
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": cov_keys, "records": cov_recs}),
                encoding="utf-8",
            )

            for cap_file, ref_file, board_id in PT30_PARITY_BOARDS:
                (cap_dir / cap_file).write_bytes(b"png-stub")
                meta = {
                    "schemaVersion": 1,
                    "checkId": "PT-30",
                    "parityBoard": board_id,
                    "boardFile": ref_file,
                    "expectedWidth": 2560,
                    "expectedHeight": 1440,
                    "observedBackbufferWidth": 2560,
                    "observedBackbufferHeight": 1440,
                    "lensBlocked": False,
                }
                (cap_dir / Path(cap_file).with_suffix(".meta.json").name).write_text(json.dumps(meta), encoding="utf-8")

            for extra_file in PT30_V0216_EXTRA_VIEWS:
                (cap_dir / extra_file).write_bytes(b"png-stub")
                meta = {
                    "schemaVersion": 1,
                    "checkId": "PT-30",
                    "subjectId": "BLD_D3_055",
                    "expectedWidth": 2560,
                    "expectedHeight": 1440,
                    "observedBackbufferWidth": 2560,
                    "observedBackbufferHeight": 1440,
                    "lensBlocked": False,
                }
                (cap_dir / Path(extra_file).with_suffix(".meta.json").name).write_text(json.dumps(meta), encoding="utf-8")

            mod._build_pt30_parity_index(cap_dir, references_dir=ref_dir)
            idx_data = json.loads((cap_dir / "PT-30-parity-index.json").read_text(encoding="utf-8"))
            self.assertEqual(idx_data["extraViewCount"], 10)
            self.assertEqual(idx_data["extraV0216ViewCount"], 10)
            rc_join = mod.main(["--spec", str(spec_v0216), "--captures-dir", str(cap_dir), "--join-evidence"])
            self.assertEqual(rc_join, 0)
            cov_out = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertEqual(cov_out["status"], "PASS")
            self.assertFalse(cov_out["comparatorRequired"])
            self.assertEqual(cov_out["requiredScriptCount"], 21)

            # Negative control 1: Missing PT-29 from DEC-154 coverage fails --join-evidence.
            filtered_keys = [k for k in cov_keys if not k.startswith("PT-29")]
            filtered_recs = [r for r in cov_recs if r["scriptId"] != "PT-29"]
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": filtered_keys, "records": filtered_recs}),
                encoding="utf-8",
            )
            self.assertEqual(mod.main(["--spec", str(spec_v0216), "--captures-dir", str(cap_dir), "--join-evidence"]), 1)
            cov_miss = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertTrue(any("MISSING REQUIRED DEC-154" in e and "PT-29" in e for e in cov_miss["errors"]), cov_miss["errors"])

            # Restore coverage; Negative control 2: False PT-29 effectivePreset fails --join-evidence.
            (cap_dir / "coverage_records.json").write_text(
                json.dumps({"expectedKeys": cov_keys, "records": cov_recs}),
                encoding="utf-8",
            )
            (cap_dir / "PT-29-preset-parity.json").write_text(
                json.dumps({"schemaVersion": 1, "records": fake_pt29}),
                encoding="utf-8",
            )
            self.assertEqual(mod.main(["--spec", str(spec_v0216), "--captures-dir", str(cap_dir), "--join-evidence"]), 1)
            cov_pt29 = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertTrue(any("FALSE PRESET EVIDENCE" in e for e in cov_pt29["errors"]), cov_pt29["errors"])

            # Restore PT-29; Negative control 3: Blocked lens on extra v0.2.16 PT-30 view fails --join-evidence.
            (cap_dir / "PT-29-preset-parity.json").write_text(
                json.dumps({"schemaVersion": 1, "records": valid_pt29}),
                encoding="utf-8",
            )
            extra_meta_p = cap_dir / Path(PT30_V0216_EXTRA_VIEWS[0]).with_suffix(".meta.json").name
            extra_meta = json.loads(extra_meta_p.read_text(encoding="utf-8"))
            extra_meta["lensBlocked"] = True
            extra_meta_p.write_text(json.dumps(extra_meta), encoding="utf-8")
            self.assertEqual(mod.main(["--spec", str(spec_v0216), "--captures-dir", str(cap_dir), "--join-evidence"]), 1)
            cov_blk = json.loads((cap_dir / "coverage.json").read_text(encoding="utf-8"))
            self.assertTrue(any("PT-30 BLOCKED LENS" in e for e in cov_blk["errors"]), cov_blk["errors"])

    def test_find_packaged_exe_rejects_shipping_only_staged_builds(self) -> None:
        import os
        from unittest import mock
        import run_playtests as mod  # noqa: E402

        with tempfile.TemporaryDirectory() as tmp:
            fake_repo = Path(tmp)
            staged_win = fake_repo / "Saved" / "StagedBuilds" / "Windows"
            bin_dir = staged_win / "TheWindsOfMurim" / "Binaries" / "Win64"
            bin_dir.mkdir(parents=True, exist_ok=True)
            bootstrapper = staged_win / "TheWindsOfMurim.exe"
            shipping_exe = bin_dir / "TheWindsOfMurim-Win64-Shipping.exe"
            dev_exe = bin_dir / "TheWindsOfMurim.exe"
            test_exe = bin_dir / "TheWindsOfMurim-Win64-Test.exe"

            bootstrapper.write_bytes(b"MZ-stub")
            shipping_exe.write_bytes(b"MZ-ship")

            with mock.patch.object(mod, "REPO_ROOT", fake_repo), mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("MURIM_TEST_EXE", None)
                # Shipping-only staged build must be rejected (never auto-launch bootstrapper).
                self.assertIsNone(mod.find_packaged_exe(None))
                self.assertIsNone(mod.find_packaged_exe(str(bootstrapper)))
                self.assertIsNone(mod.find_packaged_exe(str(shipping_exe)))
                with mock.patch.dict(os.environ, {"MURIM_TEST_EXE": str(shipping_exe)}):
                    self.assertIsNone(mod.find_packaged_exe(None))

                # Adding Development binary resolves directly to Binaries/Win64/TheWindsOfMurim.exe.
                dev_exe.write_bytes(b"MZ-dev")
                self.assertEqual(mod.find_packaged_exe(None), dev_exe)
                self.assertEqual(mod.find_packaged_exe(str(bootstrapper)), dev_exe)

                # Adding Test binary takes priority over Development and Shipping.
                test_exe.write_bytes(b"MZ-test")
                self.assertEqual(mod.find_packaged_exe(None), test_exe)
                self.assertEqual(mod.find_packaged_exe(str(bootstrapper)), test_exe)

    def test_run_ue_process_with_heartbeat_emits_progress_and_enforces_timeout(self) -> None:
        import io
        from contextlib import redirect_stdout
        import run_playtests as mod  # noqa: E402

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = mod._run_ue_process_with_heartbeat(
                [sys.executable, "-c", "import time; time.sleep(0.25)"],
                cwd=Path(tempfile.gettempdir()),
                timeout_sec=5.0,
                label="PT-HEARTBEAT",
                heartbeat_sec=0.08,
            )
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("[PLAYTEST-HARNESS] Starting PT-HEARTBEAT", out)
        self.assertIn("[PLAYTEST-HARNESS] Running PT-HEARTBEAT", out)
        self.assertIn("[PLAYTEST-HARNESS] Finished PT-HEARTBEAT (exit=0", out)

        with self.assertRaises(subprocess.TimeoutExpired):
            mod._run_ue_process_with_heartbeat(
                [sys.executable, "-c", "import time; time.sleep(10)"],
                cwd=Path(tempfile.gettempdir()),
                timeout_sec=0.2,
                label="PT-TIMEOUT",
                heartbeat_sec=1.0,
            )


class TestShuangjinShelterPoses(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import json

        data = EVIDENCE_PARENT.parents[1] / "Content" / "Data"
        cls.covers = {
            row["id"]: row["boxCm"]
            for page in data.glob("SJ_Cover_D*.json")
            for row in json.loads(page.read_bytes())["rows"]
        }
        cls.scripts = {
            path.stem: json.loads(path.read_bytes())["steps"]
            for path in (EVIDENCE_PARENT / "scripts").glob("PT-*.json")
            if path.stem != "PT-15"  # DEC-161 excludes the performance script.
        }
        rows = json.loads((data / "SJ_Connectives_D5_01.json").read_bytes())["rows"]
        cls.floor = next(row["centerCm"][2] for row in rows if row["id"] == "CONN_D5_083")

    @staticmethod
    def inside(point, box) -> bool:
        return all(box[i] <= point[axis] <= box[i + 3] for i, axis in enumerate("xyz"))

    def test_shelter_assertions_match_published_cover(self) -> None:
        checks = {}
        arcade_checks = 0
        for script, steps in self.scripts.items():
            pose = None
            for index, step in enumerate(steps):
                if step["op"] == "set_camera_pose":
                    pose = step
                if step["op"] != "assert_state" or step.get("target") != "sheltered":
                    continue
                checks[script] = checks.get(script, 0) + 1
                with self.subTest(script=script, step=index):
                    self.assertIsNotNone(pose)
                    hits = {key for key, box in self.covers.items() if self.inside(pose, box)}
                    self.assertEqual(bool(hits), step["flag"], (pose, hits))
                    if script == "PT-19" and pose.get("subjectId") == "CONN_D5_083":
                        arcade_checks += 1
                        self.assertIn("COV_CONN_D5_083", hits)
                        self.assertAlmostEqual(pose["z"], self.floor + 172, delta=0.5)
        self.assertEqual(arcade_checks, 2)  # Rain and snow.
        self.assertGreaterEqual(checks.get("PT-19", 0), 46)
        self.assertGreaterEqual(checks.get("PT-27", 0), 2)

    def test_crest_arcade_cameras_and_probes(self) -> None:
        import math

        box = self.covers["COV_CONN_D5_083"]
        self.assertEqual(box[2], self.floor)
        for number in (8, 18, 19, 23, 26, 27, 28, 30):
            script = f"PT-{number:02d}"
            subject = "D5_Night_Crest_ROI" if number == 28 else "CONN_D5_083"
            with self.subTest(script=script):
                steps = self.scripts[script]
                poses = [s for s in steps if s["op"] == "set_camera_pose" and s.get("subjectId") == subject]
                probes = [s for s in steps if s["op"] == "probe_subject" and s.get("subjectId") == subject]
                self.assertEqual(len(poses), 2 if number == 19 else 1)
                self.assertEqual(len(probes), 0 if number in (8, 19, 30) else 1)
                for pose in poses:
                    self.assertGreater(pose["z"], self.floor + 100)
                for probe in probes:
                    self.assertTrue(self.inside(probe, box), probe)
                    preceding = steps[:steps.index(probe)]
                    eye = next(s for s in reversed(preceding) if s["op"] == "set_camera_pose")
                    self.assertEqual(eye, poses[0])
                    dx, dy, dz = (probe[k] - eye[k] for k in "xyz")
                    # PT-28 shares the night framing but samples the light 40 cm below the aim point.
                    if number == 28:
                        self.assertEqual(dz, -20)
                        dz += 40
                    self.assertAlmostEqual(eye["yaw"], math.degrees(math.atan2(dy, dx)), delta=0.05)
                    self.assertAlmostEqual(eye["pitch"], math.degrees(math.atan2(dz, math.hypot(dx, dy))), delta=0.05)


class TestPlaytestBackgroundLaunch(unittest.TestCase):
    def test_single_and_batch_default_offscreen_and_allow_visible_opt_out(self) -> None:
        import json
        import os
        import subprocess
        import tempfile
        from unittest import mock

        playtest_dir = str(Path(__file__).resolve().parents[1])
        if playtest_dir not in sys.path:
            sys.path.insert(0, playtest_dir)
        import run_playtests  # noqa: E402

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = root / "TheWindsOfMurim.exe"
            exe.write_bytes(b"exe")
            script = root / "PT-01.json"
            data = {"id": "PT-01", "kind": "Assert", "resolution": [1920, 1080], "evidence": []}
            script.write_text(json.dumps(data), encoding="utf-8")
            caps = root / "caps"
            caps.mkdir()

            seen_cmds: list[list[str]] = []

            def fake_run(cmd, **_kwargs):
                seen_cmds.append(list(cmd))
                return 0

            with (
                mock.patch.object(run_playtests, "REPO_ROOT", root),
                mock.patch.object(run_playtests, "_run_ue_process_with_heartbeat", side_effect=fake_run),
                mock.patch.object(run_playtests, "verify_evidence", return_value=(True, [])),
            ):
                ok, _ = run_playtests.run_single_playtest(exe, script, data, caps, caps)
                self.assertTrue(ok)
                self.assertIn("-RenderOffscreen", seen_cmds[-1])
                self.assertIn("-MurimNoCursorWarp", seen_cmds[-1])
                self.assertIn("-nosplash", seen_cmds[-1])

                ok_vis, _ = run_playtests.run_single_playtest(exe, script, data, caps, caps, offscreen=False)
                self.assertTrue(ok_vis)
                self.assertNotIn("-RenderOffscreen", seen_cmds[-1])
                self.assertNotIn("-MurimNoCursorWarp", seen_cmds[-1])
                self.assertIn("-nosplash", seen_cmds[-1])

                res = run_playtests.run_playtest_batch(exe, [(script, data)], "bg_test", False, caps, caps)
                self.assertTrue(res["PT-01"][0])
                self.assertIn("-RenderOffscreen", seen_cmds[-1])
                self.assertIn("-MurimNoCursorWarp", seen_cmds[-1])
                self.assertIn("-nosplash", seen_cmds[-1])

                res_vis = run_playtests.run_playtest_batch(
                    exe, [(script, data)], "bg_test_vis", False, caps, caps, offscreen=False
                )
                self.assertTrue(res_vis["PT-01"][0])
                self.assertNotIn("-RenderOffscreen", seen_cmds[-1])
                self.assertNotIn("-MurimNoCursorWarp", seen_cmds[-1])
                self.assertIn("-nosplash", seen_cmds[-1])

            with mock.patch.object(run_playtests.subprocess, "Popen") as popen:
                popen.return_value.poll.return_value = 0
                rc = run_playtests._run_ue_process_with_heartbeat(
                    [str(exe)], cwd=root, timeout_sec=10, label="PT-BG"
                )
                self.assertEqual(rc, 0)
                if os.name == "nt":
                    self.assertEqual(
                        popen.call_args.kwargs["creationflags"],
                        subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW,
                    )
                    self.assertEqual(popen.call_args.kwargs["startupinfo"].wShowWindow, 0)
                else:
                    self.assertNotIn("creationflags", popen.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
