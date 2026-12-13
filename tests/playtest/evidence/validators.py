"""Deterministic v0.2.1 evidence validators (metadata, coverage, motion, contrast, light-leak, PT-15, join).

Implements the normative packaged evidence protocol from docs/specs/v0.2.1-technical-spec.md
§§2.4, 2.5, 3 and Test Plan (T-TOOL-09, PT-15, PT-18, PT-21..PT-29).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .comparator import validate_comparator_bundle

MAX_JSON_BYTES = 65536
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
PII_LEAK_RE = re.compile(
    r"(?:[A-Za-z]:\\{1,2}Users\\{1,2}[^\s\\]+|/(?:Users|home)/[^\s/]+)"
)

# Water order per §2.4: open estuary, sheltered harbor, main canal, narrow residential canal, crossings, steps.
DEFAULT_MOTION_SPEED_TARGETS_CM_S: Dict[str, float] = {
    "open_estuary": 65.0,
    "sheltered_harbor": 28.0,
    "main_canal": 45.0,
    "narrow_residential_canal": 18.0,
    "crossings": 35.0,
    "steps": 12.0,
}

WATER_SPEED_TOLERANCE_FRAC = 0.20
BANK_RESIDUAL_MAX_PX = 0.5
CORE_CHANNEL_MIN_SPEED_PX_S = 2.0
DIRECTION_COSINE_MIN = 0.70
DIRECTION_COSINE_MIN_WINDOW_FRAC = 0.80
GRID_SLIDING_CORR_MAX = 0.60
GRID_SLIDING_MIN_DURATION_SEC = 2.0
SEAM_MAX_HEIGHT_DIFF_CM = 2.0
SEAM_MAX_VELOCITY_DIFF_FRAC = 0.10

PT18_ACTIVE_MIN_RMSE = 0.0080
PT18_WATER_ACTIVE_MIN_RMSE = 0.0100
PT18_PAUSED_MAX_RMSE = 0.0060
PT18_PAUSED_ACTIVE_MAX_RATIO = 0.10
SUBTLE_SOURCE_MIN_DISPLACEMENT_PX = 2.0
SUBTLE_SOURCE_PAUSED_MAX_DISPLACEMENT_PX = 0.2

CONTRAST_MIN_PATCH_DIM = 16
CONTRAST_MIN_LUMA_DIFF = 0.035
CONTRAST_MIN_MICHELSON = 0.10
GLARE_MAX_P95_LUMA = 0.98
GLARE_MAX_NEAR_WHITE_FRAC = 0.01
GLARE_NEAR_WHITE_THRESH = 0.99
CRUSHED_MAX_BLACK_FRAC = 0.02
CRUSHED_BLACK_THRESH = 0.01

LIGHT_LEAK_MAX_DELTA = 2.0 / 255.0
LIGHT_LEAK_POS_CONTROL_MIN_DELTA = 0.05

PT15_REQUIRED_WINDOWS: Tuple[str, ...] = (
    "summer_clear_market_noon",
    "spring_night_lantern_teahouse",
    "winter_snow_wharf",
    "autumn_rain_trade_alley",
    "upper_room_threshold_to_street",
    "moving_harbor_under_bridge_rain",
)

PT15_TIER_LIMITS: Dict[str, Dict[str, float]] = {
    "epic": {
        "width": 2560,
        "height": 1440,
        "p95FrameMs": 16.6,
        "meanGpuMs": 15.1,
        "meanGameThreadMs": 4.0,
        "meanRenderThreadMs": 5.5,
        "peakDrawCalls": 1400,
        "assetVramMiB": 3584.0,
        "nanitePoolMiB": 768.0,
        "nonNaniteMeshMiB": 512.0,
        "rvtPoolMiB": 384.0,
        "instanceDataMiB": 64.0,
        "visibleInstances": 50000,
        "postCullTriangles": 4000000,
        "liveParticles": 18000,
        "minValidFrames": 1200,
        "minDurationSec": 30.0,
    },
    "low": {
        "width": 1920,
        "height": 1080,
        "p95FrameMs": 16.6,
        "meanGpuMs": 15.1,
        "meanGameThreadMs": 4.0,
        "meanRenderThreadMs": 5.5,
        "peakDrawCalls": 900,
        "assetVramMiB": 1536.0,
        "nanitePoolMiB": 256.0,
        "nonNaniteMeshMiB": 256.0,
        "rvtPoolMiB": 128.0,
        "instanceDataMiB": 32.0,
        "visibleInstances": 30000,
        "postCullTriangles": 2000000,
        "liveParticles": 9000,
        "minValidFrames": 1200,
        "minDurationSec": 30.0,
    },
}

_APPROVED_HARDWARE_CLASSES: Dict[str, Tuple[str, ...]] = {
    "epic": ("desktop_flagship_rtx4080_16gb", "desktop_flagship_rtx5080_16gb"),
    "low": ("desktop_midrange_legacy_1080p",),
}

_SEASON_LEGAL_WEATHER: Dict[int, Tuple[str, ...]] = {
    0: ("Clear", "Mist", "Rain"),
    1: ("Clear", "Mist", "Rain"),
    2: ("Clear", "Mist", "Rain"),
    3: ("Clear", "Mist", "Snow"),
}


def _is_finite_number(val: object) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def _scan_pii_in_obj(obj: object) -> Optional[str]:
    text = json.dumps(obj, sort_keys=True)
    m = PII_LEAK_RE.search(text)
    return m.group(0) if m else None


def validate_record_metadata(
    meta: Dict[str, object],
    expected_run_id: Optional[str] = None,
    expected_build_digests: Optional[Dict[str, str]] = None,
    expected_preset: Optional[str] = None,
    expected_weather: Optional[str] = None,
    expected_resolution: Optional[Tuple[int, int]] = None,
) -> List[str]:
    """Validate an individual capture/video .meta.json sidecar against §3 & Test Plan."""
    errors: List[str] = []
    if not isinstance(meta, dict):
        return ["INVALID METADATA: expected JSON object"]

    raw_bytes = len(json.dumps(meta).encode("utf-8"))
    if raw_bytes > MAX_JSON_BYTES:
        errors.append(f"OVERSIZED METADATA: {raw_bytes} > {MAX_JSON_BYTES} bytes")

    if meta.get("schemaVersion") != 1 or isinstance(meta.get("schemaVersion"), bool):
        errors.append(f"INVALID schemaVersion: {meta.get('schemaVersion')!r}")

    pii = _scan_pii_in_obj(meta)
    if pii:
        errors.append(f"PRIVACY LEAK in metadata: matched local user path pattern")

    required_str_fields = (
        "runId",
        "gitSha",
        "executableSha256",
        "cookedSha256",
        "dataSha256",
        "subjectId",
        "district",
        "preset",
        "sha256",
    )
    for field in required_str_fields:
        val = meta.get(field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"MISSING METADATA FIELD: {field}")

    for sha_field in ("executableSha256", "cookedSha256", "dataSha256", "sha256"):
        val = meta.get(sha_field)
        if isinstance(val, str) and not _SHA256_RE.match(val):
            errors.append(f"INVALID SHA256 FORMAT in {sha_field}")

    if expected_run_id and meta.get("runId") != expected_run_id:
        errors.append(f"STALE RUN ID: expected {expected_run_id}, got {meta.get('runId')!r}")

    if expected_build_digests:
        for key in ("gitSha", "executableSha256", "cookedSha256", "dataSha256"):
            exp = expected_build_digests.get(key)
            if exp and meta.get(key) != exp:
                errors.append(f"STALE BUILD DIGEST ({key}): expected {exp[:12]}, got {str(meta.get(key))[:12]}")

    actual_preset = str(meta.get("preset", ""))
    if expected_preset and actual_preset.lower() != expected_preset.lower():
        errors.append(f"MISLABELED PRESET: expected {expected_preset}, actual {actual_preset}")

    weather = meta.get("weather")
    clock = meta.get("clock")
    if not isinstance(weather, dict) or not isinstance(clock, dict):
        errors.append("MISSING CLOCK OR WEATHER SNAPSHOT")
    else:
        w_state = str(weather.get("state", ""))
        if expected_weather and w_state.lower() != expected_weather.lower():
            errors.append(f"MISLABELED WEATHER: expected {expected_weather}, actual {w_state}")
        season = clock.get("season")
        if isinstance(season, int) and not isinstance(season, bool) and season in _SEASON_LEGAL_WEATHER:
            if w_state and w_state not in _SEASON_LEGAL_WEATHER[season]:
                errors.append(f"ILLEGAL SEASON-WEATHER COMBINATION: season={season} weather={w_state}")
        if w_state == "Rain" and float(weather.get("rainIntensity", 0.0)) <= 0.0:
            errors.append("MISLABELED WEATHER: Rain state has zero rainIntensity")
        if w_state == "Snow" and float(weather.get("snowIntensity", 0.0)) <= 0.0:
            errors.append("MISLABELED WEATHER: Snow state has zero snowIntensity")

    if expected_resolution:
        ew, eh = expected_resolution
        vp = meta.get("viewport")
        bb = meta.get("backbuffer")
        if vp != [ew, eh]:
            errors.append(f"VIEWPORT MISMATCH: expected {[ew, eh]}, got {vp!r}")
        if bb != [ew, eh]:
            errors.append(f"BACKBUFFER MISMATCH: expected {[ew, eh]}, got {bb!r}")

    return errors


def validate_coverage_ledger(
    expected_keys: Sequence[str],
    records: Sequence[Dict[str, object]],
    expected_run_id: Optional[str] = None,
    expected_build_digests: Optional[Dict[str, str]] = None,
) -> List[str]:
    """Bidirectional coverage validation: reject missing, extra, duplicate, superseded, obstructed, or double-counted."""
    errors: List[str] = []
    expected_set = set(expected_keys)
    seen_keys: Dict[str, Dict[str, object]] = {}
    placement_variant_credit: Dict[str, set[str]] = {}

    for rec in records:
        key = str(rec.get("key", ""))
        if not key:
            errors.append("COVERAGE RECORD MISSING KEY")
            continue
        if key in seen_keys:
            errors.append(f"DUPLICATE COVERAGE KEY: {key}")
            continue
        seen_keys[key] = rec

        if rec.get("superseded") is True:
            errors.append(f"SUPERSEDED RECORD PRESENT: {key}")
        if rec.get("obstructed") is True:
            errors.append(f"OBSTRUCTED RECORD PRESENT: {key}")

        anchor_vis = rec.get("visibleAnchorFraction")
        if _is_finite_number(anchor_vis) and float(anchor_vis) < 0.75:
            errors.append(f"INSUFFICIENT UNOCCLUDED ANCHORS for {key}: {float(anchor_vis):.2f} < 0.75")

        if expected_run_id and rec.get("runId") != expected_run_id:
            errors.append(f"STALE RUN ID in coverage record {key}")
        if expected_build_digests:
            for dkey in ("executableSha256", "cookedSha256", "dataSha256"):
                exp = expected_build_digests.get(dkey)
                if exp and rec.get(dkey) != exp:
                    errors.append(f"STALE BUILD DIGEST ({dkey}) in coverage record {key}")

        # Prevent distinct camera angles from multiplying one placement into multiple variants
        placement_id = rec.get("placementInstanceId")
        variant_id = rec.get("countedVariantId")
        if isinstance(placement_id, str) and placement_id and isinstance(variant_id, str) and variant_id:
            placement_variant_credit.setdefault(placement_id, set()).add(variant_id)

    for pid, variants in placement_variant_credit.items():
        if len(variants) > 1:
            errors.append(
                f"DOUBLE-COUNTED PLACEMENT {pid}: credited to multiple variants {sorted(variants)}"
            )

    missing = sorted(expected_set - set(seen_keys.keys()))
    extra = sorted(set(seen_keys.keys()) - expected_set)
    if missing:
        errors.append(f"MISSING EXPECTED SUBJECTS ({len(missing)}): {', '.join(missing[:8])}")
    if extra:
        errors.append(f"UNREFERENCED EXTRA RECORDS ({len(extra)}): {', '.join(extra[:8])}")

    return errors


def validate_water_motion_clip(
    clip_metrics: Dict[str, object],
    water_setting: str,
) -> List[str]:
    """Validate continuous water motion clip metrics against §2.4 & Test Plan motion protocol."""
    errors: List[str] = []
    if water_setting not in DEFAULT_MOTION_SPEED_TARGETS_CM_S:
        return [f"UNKNOWN WATER SETTING: {water_setting!r}"]

    target_speed = DEFAULT_MOTION_SPEED_TARGETS_CM_S[water_setting]
    min_speed = target_speed * (1.0 - WATER_SPEED_TOLERANCE_FRAC)
    max_speed = target_speed * (1.0 + WATER_SPEED_TOLERANCE_FRAC)

    # 1. Stationary bank residual rejects whole-frame camera pan masquerading as water flow
    bank_residual = clip_metrics.get("stationaryBankResidualPx")
    if not _is_finite_number(bank_residual):
        errors.append("MISSING stationaryBankResidualPx")
    elif float(bank_residual) > BANK_RESIDUAL_MAX_PX:
        errors.append(
            f"WHOLE-FRAME PAN / REGISTRATION FAILURE: stationaryBankResidualPx="
            f"{float(bank_residual):.3f} > {BANK_RESIDUAL_MAX_PX}"
        )

    # 2. Active RMSE rejects synthetic static water
    active_rmse = clip_metrics.get("waterActiveRoiRmse")
    if not _is_finite_number(active_rmse):
        errors.append("MISSING waterActiveRoiRmse")
    elif float(active_rmse) < PT18_WATER_ACTIVE_MIN_RMSE:
        errors.append(
            f"STATIC WATER FAILURE: waterActiveRoiRmse={float(active_rmse):.5f} < {PT18_WATER_ACTIVE_MIN_RMSE}"
        )

    # 3. 1s window patch tracking
    windows = clip_metrics.get("windows")
    if not isinstance(windows, list) or not windows:
        errors.append("MISSING 1s MOTION TRACK WINDOWS")
    else:
        aligned_count = 0
        speeds_px_s: List[float] = []
        world_speeds: List[float] = []
        for idx, win in enumerate(windows):
            if not isinstance(win, dict):
                errors.append(f"INVALID WINDOW ENTRY at {idx}")
                continue
            patches = win.get("trackedPatches", 0)
            if not isinstance(patches, int) or patches < 3:
                errors.append(f"WINDOW {idx}: trackedPatches={patches} < 3")
            cos_val = win.get("directionCosine")
            px_speed = win.get("downstreamPxPerSec")
            w_speed = win.get("measuredWorldSpeedCmPerSec")
            if _is_finite_number(cos_val) and float(cos_val) >= DIRECTION_COSINE_MIN:
                aligned_count += 1
            if _is_finite_number(px_speed):
                speeds_px_s.append(float(px_speed))
            if _is_finite_number(w_speed):
                world_speeds.append(float(w_speed))

        frac_aligned = aligned_count / float(len(windows))
        if frac_aligned < DIRECTION_COSINE_MIN_WINDOW_FRAC:
            errors.append(
                f"DIRECTION COHERENCE FAILURE: {aligned_count}/{len(windows)} "
                f"({frac_aligned:.2%}) windows >= {DIRECTION_COSINE_MIN} cosine (min 80%)"
            )
        if speeds_px_s:
            sorted_px = sorted(speeds_px_s)
            med_px = sorted_px[len(sorted_px) // 2]
            if med_px < CORE_CHANNEL_MIN_SPEED_PX_S:
                errors.append(
                    f"CORE CHANNEL TRAVEL TOO LOW: median={med_px:.2f} px/s < {CORE_CHANNEL_MIN_SPEED_PX_S}"
                )
        else:
            errors.append("MISSING downstreamPxPerSec SAMPLES")

        if world_speeds:
            sorted_ws = sorted(world_speeds)
            med_ws = sorted_ws[len(sorted_ws) // 2]
            if not (min_speed <= med_ws <= max_speed):
                errors.append(
                    f"WORLD SPEED OUT OF BAND ({water_setting}): median={med_ws:.2f} cm/s "
                    f"not in [{min_speed:.2f}, {max_speed:.2f}]"
                )
        else:
            errors.append("MISSING measuredWorldSpeedCmPerSec SAMPLES")

    # 4. Synchronized grid sliding rejection
    grid_corr = clip_metrics.get("offOriginGridAutocorrMax", 0.0)
    grid_dur = clip_metrics.get("offOriginGridAutocorrDurationSec", 0.0)
    if (
        _is_finite_number(grid_corr)
        and _is_finite_number(grid_dur)
        and float(grid_corr) > GRID_SLIDING_CORR_MAX
        and float(grid_dur) >= GRID_SLIDING_MIN_DURATION_SEC
    ):
        errors.append(
            f"SYNCHRONIZED GRID SLIDING DETECTED: autocorr={float(grid_corr):.3f} > "
            f"{GRID_SLIDING_CORR_MAX} for {float(grid_dur):.2f}s"
        )

    # 5. Optional seam probe checks
    seam_height = clip_metrics.get("seamHeightDiffCm")
    if seam_height is not None and _is_finite_number(seam_height) and float(seam_height) > SEAM_MAX_HEIGHT_DIFF_CM:
        errors.append(f"SEAM HEIGHT DISCONTINUITY: {float(seam_height):.2f} cm > {SEAM_MAX_HEIGHT_DIFF_CM} cm")
    seam_vel = clip_metrics.get("seamVelocityDiffFrac")
    if seam_vel is not None and _is_finite_number(seam_vel) and float(seam_vel) > SEAM_MAX_VELOCITY_DIFF_FRAC:
        errors.append(f"SEAM VELOCITY DISCONTINUITY: {float(seam_vel):.3f} > {SEAM_MAX_VELOCITY_DIFF_FRAC}")

    return errors


def validate_subtle_source_motion(source_metrics: Dict[str, object]) -> List[str]:
    """Validate M01-M14 localized active/paused/resumed source motion (PT-26 & PT-18)."""
    errors: List[str] = []
    sid = str(source_metrics.get("sourceId", "unknown"))

    act_disp = float(source_metrics.get("activeDisplacementPx", 0.0))
    act_rmse = float(source_metrics.get("activeRoiRmse", 0.0))
    res_disp = float(source_metrics.get("resumedDisplacementPx", 0.0))
    res_rmse = float(source_metrics.get("resumedRoiRmse", 0.0))
    pau_disp = float(source_metrics.get("pausedDisplacementPx", 999.0))
    pau_rmse = float(source_metrics.get("pausedRoiRmse", 999.0))
    sim_frozen = source_metrics.get("simulationFrozenDuringPause")

    if act_disp < SUBTLE_SOURCE_MIN_DISPLACEMENT_PX and act_rmse < PT18_ACTIVE_MIN_RMSE:
        errors.append(
            f"SOURCE {sid} ACTIVE MOTION TOO LOW: disp={act_disp:.2f}px rmse={act_rmse:.5f}"
        )
    if res_disp < SUBTLE_SOURCE_MIN_DISPLACEMENT_PX and res_rmse < PT18_ACTIVE_MIN_RMSE:
        errors.append(
            f"SOURCE {sid} RESUMED MOTION TOO LOW: disp={res_disp:.2f}px rmse={res_rmse:.5f}"
        )
    if pau_disp > SUBTLE_SOURCE_PAUSED_MAX_DISPLACEMENT_PX:
        errors.append(
            f"SOURCE {sid} DRIFTED WHILE PAUSED: pausedDisplacementPx={pau_disp:.3f} > "
            f"{SUBTLE_SOURCE_PAUSED_MAX_DISPLACEMENT_PX}"
        )
    if pau_rmse > PT18_PAUSED_MAX_RMSE:
        errors.append(
            f"SOURCE {sid} PAUSED RMSE TOO HIGH: {pau_rmse:.5f} > {PT18_PAUSED_MAX_RMSE}"
        )
    if act_rmse > 0.0 and pau_rmse > act_rmse * PT18_PAUSED_ACTIVE_MAX_RATIO:
        errors.append(
            f"SOURCE {sid} PAUSED/ACTIVE RATIO TOO HIGH: {pau_rmse / act_rmse:.3f} > {PT18_PAUSED_ACTIVE_MAX_RATIO}"
        )
    if sim_frozen is not True:
        errors.append(f"SOURCE {sid}: simulationFrozenDuringPause is not true")

    return errors


def _rec709_luma(rgb_01: Sequence[Sequence[Sequence[float]]]) -> List[float]:
    """Compute Rec.709 normalized luma values from HxWx3 float [0, 1] array or numpy ndarray."""
    try:
        import numpy as np  # type: ignore

        arr = np.asarray(rgb_01, dtype=np.float64)
        if arr.ndim == 3 and arr.shape[2] >= 3:
            luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
            return luma.ravel().tolist()
    except ImportError:
        pass
    out: List[float] = []
    for row in rgb_01:
        for px in row:
            out.append(0.2126 * float(px[0]) + 0.7152 * float(px[1]) + 0.0722 * float(px[2]))
    return out


def validate_contrast_and_glare(
    patch_a_rgb01: Sequence[Sequence[Sequence[float]]],
    patch_b_rgb01: Sequence[Sequence[Sequence[float]]],
    foreground_nav_rgb01: Sequence[Sequence[Sequence[float]]],
    subject_label: str = "subject",
) -> List[str]:
    """Validate EC-12 / PT-28 Rec.709 luma contrast, Michelson contrast, glare washout, and crushed blacks."""
    errors: List[str] = []
    for name, patch in (("patch_a", patch_a_rgb01), ("patch_b", patch_b_rgb01)):
        h = len(patch)
        w = len(patch[0]) if h > 0 else 0
        if h < CONTRAST_MIN_PATCH_DIM or w < CONTRAST_MIN_PATCH_DIM:
            errors.append(
                f"{subject_label} {name}: patch size {w}x{h} < {CONTRAST_MIN_PATCH_DIM}x{CONTRAST_MIN_PATCH_DIM}"
            )
    if errors:
        return errors

    luma_a = _rec709_luma(patch_a_rgb01)
    luma_b = _rec709_luma(patch_b_rgb01)
    mean_a = sum(luma_a) / float(len(luma_a))
    mean_b = sum(luma_b) / float(len(luma_b))

    abs_diff = abs(mean_a - mean_b)
    if abs_diff < CONTRAST_MIN_LUMA_DIFF:
        errors.append(
            f"{subject_label} LOW CONTRAST: |meanA - meanB|={abs_diff:.4f} < {CONTRAST_MIN_LUMA_DIFF}"
        )

    denom = mean_a + mean_b
    michelson = abs_diff / denom if denom > 1e-9 else 0.0
    if michelson < CONTRAST_MIN_MICHELSON:
        errors.append(
            f"{subject_label} LOW MICHELSON CONTRAST: {michelson:.4f} < {CONTRAST_MIN_MICHELSON}"
        )

    fg_luma = sorted(_rec709_luma(foreground_nav_rgb01))
    if not fg_luma:
        return errors + [f"{subject_label}: EMPTY FOREGROUND NAVIGATION MASK"]

    n = len(fg_luma)
    p95_idx = min(n - 1, int(math.ceil(0.95 * n)) - 1)
    p95 = fg_luma[p95_idx]
    near_white_frac = sum(1 for v in fg_luma if v >= GLARE_NEAR_WHITE_THRESH) / float(n)
    crushed_frac = sum(1 for v in fg_luma if v <= CRUSHED_BLACK_THRESH) / float(n)

    if p95 >= GLARE_MAX_P95_LUMA:
        errors.append(f"{subject_label} GLARE WASHOUT: foreground p95={p95:.4f} >= {GLARE_MAX_P95_LUMA}")
    if near_white_frac > GLARE_MAX_NEAR_WHITE_FRAC:
        errors.append(
            f"{subject_label} GLARE NEAR-WHITE CLIPPING: {near_white_frac:.2%} > {GLARE_MAX_NEAR_WHITE_FRAC:.2%}"
        )
    if crushed_frac > CRUSHED_MAX_BLACK_FRAC:
        errors.append(
            f"{subject_label} CRUSHED SHADOWS: {crushed_frac:.2%} > {CRUSHED_MAX_BLACK_FRAC:.2%}"
        )

    return errors


def validate_wall_light_leak(
    solid_wall_light_off_luma: Sequence[float],
    solid_wall_light_on_luma: Sequence[float],
    opening_control_off_luma: Optional[Sequence[float]],
    opening_control_on_luma: Optional[Sequence[float]],
    wall_class: str = "wall",
) -> List[str]:
    """Validate direct-only solid-wall light-leak probe (<= 2/255) and mandatory positive control (>= 0.05)."""
    errors: List[str] = []
    if not solid_wall_light_off_luma or len(solid_wall_light_off_luma) != len(solid_wall_light_on_luma):
        return [f"{wall_class}: INVALID OR EMPTY SOLID WALL PROBE SAMPLES"]

    leaks = 0
    max_delta = 0.0
    for off_v, on_v in zip(solid_wall_light_off_luma, solid_wall_light_on_luma):
        delta = float(on_v) - float(off_v)
        if delta > max_delta:
            max_delta = delta
        if delta > LIGHT_LEAK_MAX_DELTA:
            leaks += 1

    if leaks > 0:
        errors.append(
            f"{wall_class} SOLID-WALL LIGHT LEAK: {leaks} receiver sample(s) exceeded 2/255 "
            f"(maxDelta={max_delta:.5f} > {LIGHT_LEAK_MAX_DELTA:.5f})"
        )

    if (
        not opening_control_off_luma
        or not opening_control_on_luma
        or len(opening_control_off_luma) != len(opening_control_on_luma)
    ):
        errors.append(f"{wall_class}: MISSING POSITIVE OPENING CONTROL")
    else:
        pos_deltas = [float(on_v) - float(off_v) for off_v, on_v in zip(opening_control_off_luma, opening_control_on_luma)]
        peak_pos = max(pos_deltas) if pos_deltas else 0.0
        if peak_pos < LIGHT_LEAK_POS_CONTROL_MIN_DELTA:
            errors.append(
                f"{wall_class}: POSITIVE OPENING CONTROL FAILED (maxDelta={peak_pos:.5f} < {LIGHT_LEAK_POS_CONTROL_MIN_DELTA})"
            )

    return errors


def validate_pt15_tier_report(
    report: Dict[str, object],
    expected_tier: str,
) -> List[str]:
    """Validate a single-host PT-15 performance report against §2.5 dual-tier ceilings and hardware attestation."""
    tier = expected_tier.strip().lower()
    if tier not in PT15_TIER_LIMITS:
        return [f"INVALID PT-15 TIER: {expected_tier!r}"]
    limits = PT15_TIER_LIMITS[tier]
    errors: List[str] = []

    if str(report.get("tier", "")).strip().lower() != tier:
        errors.append(f"TIER MISMATCH: expected {tier}, got {report.get('tier')!r}")

    hw_class = str(report.get("hardwareClass", "")).strip()
    if hw_class not in _APPROVED_HARDWARE_CLASSES[tier]:
        errors.append(
            f"UNAPPROVED HARDWARE CLASS for {tier}: {hw_class!r} "
            f"(allowed: {', '.join(_APPROVED_HARDWARE_CLASSES[tier])})"
        )

    pii = _scan_pii_in_obj(report)
    if pii:
        errors.append("PRIVACY LEAK in PT-15 report")

    windows = report.get("windows")
    if not isinstance(windows, list) or not windows:
        return errors + [f"PT-15 ({tier}): MISSING WINDOWS LIST"]

    by_name: Dict[str, Dict[str, object]] = {}
    for w in windows:
        if isinstance(w, dict) and isinstance(w.get("name"), str):
            by_name[w["name"]] = w

    missing_win = [name for name in PT15_REQUIRED_WINDOWS if name not in by_name]
    if missing_win:
        errors.append(f"PT-15 ({tier}): MISSING REQUIRED WINDOWS: {', '.join(missing_win)}")

    for wname in PT15_REQUIRED_WINDOWS:
        win = by_name.get(wname)
        if not win:
            continue
        prefix = f"PT-15[{tier}:{wname}]"
        if win.get("backbufferWidth") != limits["width"] or win.get("backbufferHeight") != limits["height"]:
            errors.append(
                f"{prefix} INVALID BACKBUFFER: {win.get('backbufferWidth')}x{win.get('backbufferHeight')} "
                f"!= {int(limits['width'])}x{int(limits['height'])}"
            )
        if not _is_finite_number(win.get("screenPercentageActual")) or abs(float(win["screenPercentageActual"]) - 100.0) > 0.5:
            errors.append(f"{prefix} INVALID SCREEN_PERCENTAGE: {win.get('screenPercentageActual')!r}")
        if not _is_finite_number(win.get("validFrameSampleCount")) or float(win["validFrameSampleCount"]) < limits["minValidFrames"]:
            errors.append(
                f"{prefix} INSUFFICIENT VALID FRAMES: {win.get('validFrameSampleCount')!r} < {int(limits['minValidFrames'])}"
            )
        if not _is_finite_number(win.get("durationSec")) or float(win["durationSec"]) < limits["minDurationSec"]:
            errors.append(
                f"{prefix} WINDOW TOO SHORT: {win.get('durationSec')!r}s < {limits['minDurationSec']}s"
            )

        for key in (
            "p95FrameMs",
            "meanGpuMs",
            "meanGameThreadMs",
            "meanRenderThreadMs",
            "peakDrawCalls",
            "assetVramMiB",
        ):
            val = win.get(key)
            if not _is_finite_number(val) or float(val) <= 0.0:
                errors.append(f"{prefix} INVALID ZERO/NONFINITE TELEMETRY: {key}={val!r}")
                continue
            if float(val) > limits[key]:
                errors.append(f"{prefix} BUDGET EXCEEDED: {key}={float(val):.2f} > {limits[key]:.2f}")

        for opt_key in (
            "nanitePoolMiB",
            "nonNaniteMeshMiB",
            "rvtPoolMiB",
            "instanceDataMiB",
            "visibleInstances",
            "postCullTriangles",
            "liveParticles",
        ):
            if opt_key in win:
                val = win[opt_key]
                if not _is_finite_number(val) or float(val) < 0.0:
                    errors.append(f"{prefix} INVALID TELEMETRY: {opt_key}={val!r}")
                elif float(val) > limits[opt_key]:
                    errors.append(f"{prefix} POOL EXCEEDED: {opt_key}={float(val):.2f} > {limits[opt_key]:.2f}")

        if int(win.get("skeletalEvalCount", 0)) != 0 or int(win.get("clothEvalCount", 0)) != 0:
            errors.append(f"{prefix} UNEXPECTED SKELETAL/CLOTH EVAL")

    return errors


def join_dual_tier_evidence(
    epic_report: Optional[Dict[str, object]],
    low_report: Optional[Dict[str, object]],
    expected_coverage_keys: Sequence[str],
    coverage_records: Sequence[Dict[str, object]],
    comparator_manifest: Optional[Dict[str, object]] = None,
    comparator_dir: Optional[Path] = None,
    require_comparator_files: bool = False,
) -> Tuple[bool, List[str], Dict[str, object]]:
    """Perform the mandatory offline --join-evidence audit across Epic host, Low host, coverage, and comparator."""
    errors: List[str] = []
    if not epic_report:
        errors.append("MISSING EPIC TIER HOST EVIDENCE")
    if not low_report:
        errors.append("MISSING LOW TIER HOST EVIDENCE")

    candidate_digests: Dict[str, str] = {}
    if epic_report:
        errors.extend(validate_pt15_tier_report(epic_report, "epic"))
        for k in ("gitSha", "executableSha256", "cookedSha256", "dataSha256"):
            if isinstance(epic_report.get(k), str):
                candidate_digests[k] = str(epic_report[k])
    if low_report:
        errors.extend(validate_pt15_tier_report(low_report, "low"))
        if epic_report:
            for k in ("gitSha", "executableSha256", "cookedSha256", "dataSha256"):
                ev = epic_report.get(k)
                lv = low_report.get(k)
                if not ev or not lv or ev != lv:
                    errors.append(f"CROSS-HOST DIGEST MISMATCH ({k}): epic={str(ev)[:12]} low={str(lv)[:12]}")

    errors.extend(
        validate_coverage_ledger(
            expected_coverage_keys,
            coverage_records,
            expected_build_digests=candidate_digests if candidate_digests else None,
        )
    )

    if comparator_manifest is not None:
        errors.extend(
            validate_comparator_bundle(
                comparator_dir or Path("."),
                comparator_manifest,
                candidate_executable_sha256=candidate_digests.get("executableSha256"),
                require_files_on_disk=require_comparator_files,
            )
        )
    else:
        errors.append("MISSING COMPARATOR MANIFEST IN EVIDENCE JOIN")

    ledger: Dict[str, object] = {
        "schemaVersion": 1,
        "status": "PASS" if not errors else "FAIL",
        "candidateDigests": candidate_digests,
        "expectedCoverageCount": len(expected_coverage_keys),
        "observedCoverageCount": len(coverage_records),
        "errorCount": len(errors),
        "errors": errors,
    }
    ledger_bytes = json.dumps(ledger, sort_keys=True).encode("utf-8")
    ledger["ledgerSha256"] = hashlib.sha256(ledger_bytes).hexdigest()
    return len(errors) == 0, errors, ledger
