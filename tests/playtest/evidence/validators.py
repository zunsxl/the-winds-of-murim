"""Deterministic v0.2.2 evidence validators (metadata, coverage, motion, contrast, light-leak, PT-15, PT-30, join).

Implements the normative packaged evidence protocol from docs/specs/v0.2.2-technical-spec.md
§§2.4, 2.5, 3 and Test Plan (T-TOOL-09, PT-15, PT-18, PT-21..PT-30).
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

# DEC-137 v0.2.12 20-script packaged playtest coverage manifest (omits unchanged estuary PT-25 & untouched UI/HV scripts).
DEC137_V0212_SCRIPT_IDS: Tuple[str, ...] = (
    "PT-01",
    "PT-02",
    "PT-03",
    "PT-04",
    "PT-05",
    "PT-07",
    "PT-08",
    "PT-09",
    "PT-11",
    "PT-14",
    "PT-15",
    "PT-17",
    "PT-18",
    "PT-19",
    "PT-20",
    "PT-26",
    "PT-27",
    "PT-28",
    "PT-29",
    "PT-30",
)

PT30_V0212_EXTRA_D2_VIEWS: Tuple[str, ...] = (
    "PT-30-d2-subzone-a-day.png",
    "PT-30-d2-subzone-b-day.png",
    "PT-30-d2-subzone-c-day.png",
    "PT-30-d2-subzone-d-day.png",
    "PT-30-d2-subzone-e-day.png",
    "PT-30-d2-subzone-a-dusk.png",
    "PT-30-d2-subzone-b-night.png",
    "PT-30-d2-subzone-e-night.png",
    "PT-30-d2-protected-bazaar.png",
    "PT-30-d2-protected-indigo.png",
)

# DEC-142 v0.2.13 22-script packaged playtest coverage manifest (adds fast non-video PT-22 & PT-23; omits FFV1 PT-21 & PT-25).
DEC142_V0213_SCRIPT_IDS: Tuple[str, ...] = (
    "PT-01",
    "PT-02",
    "PT-03",
    "PT-04",
    "PT-05",
    "PT-07",
    "PT-08",
    "PT-09",
    "PT-11",
    "PT-14",
    "PT-15",
    "PT-17",
    "PT-18",
    "PT-19",
    "PT-20",
    "PT-22",
    "PT-23",
    "PT-26",
    "PT-27",
    "PT-28",
    "PT-29",
    "PT-30",
)

PT30_V0213_EXTRA_D5_VIEWS: Tuple[str, ...] = (
    "PT-30-d5-subzone-a-day.png",
    "PT-30-d5-subzone-b-day.png",
    "PT-30-d5-subzone-c-day.png",
    "PT-30-d5-subzone-c-moongate2-day.png",
    "PT-30-d5-subzone-d-day.png",
    "PT-30-d5-subzone-a-dusk.png",
    "PT-30-d5-subzone-c-night.png",
    "PT-30-d5-subzone-d-night.png",
    "PT-30-d5-protected-lower-well.png",
    "PT-30-d5-protected-d4-seam.png",
)

# DEC-147 v0.2.14 22-script packaged playtest coverage manifest (omits multi-hour FFV1 PT-21 & PT-25).
DEC147_V0214_SCRIPT_IDS: Tuple[str, ...] = (
    "PT-01",
    "PT-02",
    "PT-03",
    "PT-04",
    "PT-05",
    "PT-07",
    "PT-08",
    "PT-09",
    "PT-11",
    "PT-14",
    "PT-15",
    "PT-17",
    "PT-18",
    "PT-19",
    "PT-20",
    "PT-22",
    "PT-23",
    "PT-26",
    "PT-27",
    "PT-28",
    "PT-29",
    "PT-30",
)

PT30_V0214_EXTRA_VIEWS: Tuple[str, ...] = (
    "PT-30-d2-warehouse-gantry-day.png",
    "PT-30-d1-subzone-a-day.png",
    "PT-30-d1-blackmarket-ext-day.png",
    "PT-30-d3-subzone-a-day.png",
    "PT-30-d3-guildhall-ext-day.png",
    "PT-30-d4-subzone-a-day.png",
    "PT-30-d4-martialhall-ext-day.png",
    "PT-30-d5-well-relocated-day.png",
    "PT-30-d6-subzone-b-day.png",
    "PT-30-d6-subzone-c-day.png",
    "PT-30-d4-subzone-b-dusk.png",
    "PT-30-d1-subzone-c-night.png",
    "PT-30-d3-subzone-b-night.png",
    "PT-30-d6-subzone-c-night.png",
)

# DEC-154 v0.2.16 22-script packaged playtest coverage manifest (omits multi-hour FFV1 PT-21 & PT-25).
DEC154_V0216_SCRIPT_IDS: Tuple[str, ...] = (
    "PT-01",
    "PT-02",
    "PT-03",
    "PT-04",
    "PT-05",
    "PT-07",
    "PT-08",
    "PT-09",
    "PT-11",
    "PT-14",
    "PT-15",
    "PT-17",
    "PT-18",
    "PT-19",
    "PT-20",
    "PT-22",
    "PT-23",
    "PT-26",
    "PT-27",
    "PT-28",
    "PT-29",
    "PT-30",
)

PT30_V0216_EXTRA_VIEWS: Tuple[str, ...] = (
    "PT-30-d3-c01-guildwest-northbound.png",
    "PT-30-d3-c02-guildwest-southbound.png",
    "PT-30-d3-c03-bld040-doorway.png",
    "PT-30-d3-c04-bld039-courier.png",
    "PT-30-d3-c05-customs-transfer.png",
    "PT-30-d3-c06-protected-customs.png",
    "PT-30-d3-c07-probe203-paifang.png",
    "PT-30-d3-c08-silver-exchange.png",
    "PT-30-d3-c09-guildeast-gap.png",
    "PT-30-d3-c10-east-terrace.png",
)

PT29_REQUIRED_PRESETS: Tuple[str, ...] = (
    "Low",
    "Medium",
    "High",
    "Epic",
    "Cinematic",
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
    """Validate M01-M16 localized active/paused/resumed source motion (PT-26 & PT-18)."""
    errors: List[str] = []
    sid = str(source_metrics.get("sourceId", "unknown"))

    def _finite_metric(key: str, default: float) -> Optional[float]:
        raw = source_metrics.get(key, default)
        if isinstance(raw, bool) or not isinstance(raw, (int, float)):
            errors.append(f"SOURCE {sid}: non-numeric {key}={raw!r}")
            return None
        val = float(raw)
        if not math.isfinite(val):
            errors.append(f"SOURCE {sid}: non-finite {key}={raw!r}")
            return None
        return val

    act_disp = _finite_metric("activeDisplacementPx", 0.0)
    act_rmse = _finite_metric("activeRoiRmse", 0.0)
    res_disp = _finite_metric("resumedDisplacementPx", 0.0)
    res_rmse = _finite_metric("resumedRoiRmse", 0.0)
    pau_disp = _finite_metric("pausedDisplacementPx", 999.0)
    pau_rmse = _finite_metric("pausedRoiRmse", 999.0)
    sim_frozen = source_metrics.get("simulationFrozenDuringPause")

    if None in (act_disp, act_rmse, res_disp, res_rmse, pau_disp, pau_rmse):
        if sim_frozen is not True:
            errors.append(f"SOURCE {sid}: simulationFrozenDuringPause is not true")
        return errors

    assert act_disp is not None and act_rmse is not None
    assert res_disp is not None and res_rmse is not None
    assert pau_disp is not None and pau_rmse is not None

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

    audited_window_names = list(dict.fromkeys([*PT15_REQUIRED_WINDOWS, *by_name.keys()]))
    for wname in audited_window_names:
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


def validate_pt29_effective_presets(
    records: Sequence[Dict[str, object]],
    expected_presets: Sequence[str] = PT29_REQUIRED_PRESETS,
) -> List[str]:
    """Validate PT-29 5-preset telemetry ensuring every requestedPreset matches a distinct effectivePreset."""
    errors: List[str] = []
    if not isinstance(records, Sequence) or isinstance(records, (str, bytes)) or len(records) < len(expected_presets):
        return [
            f"PT-29 INCOMPLETE PRESET SWEEP: expected >= {len(expected_presets)} records, "
            f"got {len(records) if isinstance(records, Sequence) and not isinstance(records, (str, bytes)) else 0}"
        ]
    seen_requested: set[str] = set()
    seen_effective: set[str] = set()
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            errors.append(f"PT-29 RECORD #{idx} INVALID: expected object")
            continue
        req = rec.get("requestedPreset") or rec.get("targetPreset")
        eff = rec.get("effectivePreset") or rec.get("graphicsQualityPreset")
        if not isinstance(req, str) or not req.strip() or not isinstance(eff, str) or not eff.strip():
            errors.append(f"PT-29 RECORD #{idx} MISSING PRESET: requested={req!r} effective={eff!r}")
            continue
        req_s = req.strip()
        eff_s = eff.strip()
        if eff_s != req_s:
            errors.append(
                f"PT-29 FALSE PRESET EVIDENCE: requestedPreset={req_s} but effectivePreset={eff_s}"
            )
        seen_requested.add(req_s)
        seen_effective.add(eff_s)

    missing_req = [p for p in expected_presets if p not in seen_requested]
    missing_eff = [p for p in expected_presets if p not in seen_effective]
    if missing_req:
        errors.append(f"PT-29 MISSING REQUESTED PRESETS: {', '.join(missing_req)}")
    if missing_eff:
        errors.append(f"PT-29 MISSING EFFECTIVE PRESETS: {', '.join(missing_eff)}")
    return errors


def _validate_required_scripts_in_coverage(
    required_script_ids: Sequence[str],
    coverage_records: Sequence[Dict[str, object]],
    policy_label: str = "DEC-137",
) -> List[str]:
    """Verify every required playtest script ID (e.g. DEC-137 / DEC-142 manifest) is represented in coverage."""
    covered: set[str] = set()
    for rec in coverage_records:
        if not isinstance(rec, dict):
            continue
        sid = rec.get("scriptId")
        if isinstance(sid, str) and sid.strip():
            covered.add(sid.strip())
        key = str(rec.get("key", "")).strip()
        m = re.match(r"^(PT-\d{2})(?:$|[-:_])", key)
        if m:
            covered.add(m.group(1))
    missing_scripts = [sid for sid in required_script_ids if sid not in covered]
    if missing_scripts:
        return [f"MISSING REQUIRED {policy_label} PLAYTEST SCRIPTS ({len(missing_scripts)}): {', '.join(missing_scripts)}"]
    return []


def join_dual_tier_evidence(
    epic_report: Optional[Dict[str, object]],
    low_report: Optional[Dict[str, object]],
    expected_coverage_keys: Sequence[str],
    coverage_records: Sequence[Dict[str, object]],
    comparator_manifest: Optional[Dict[str, object]] = None,
    comparator_dir: Optional[Path] = None,
    require_comparator_files: bool = False,
    require_comparator: bool = True,
    required_script_ids: Optional[Sequence[str]] = None,
    pt30_captures_dir: Optional[Path] = None,
    pt30_references_dir: Optional[Path] = None,
    require_pt30_extra_views: bool = False,
    require_pt30_images: bool = False,
    expected_pt30_extra_views: Optional[Sequence[str]] = None,
    coverage_policy_label: str = "DEC-137",
) -> Tuple[bool, List[str], Dict[str, object]]:
    """Perform the mandatory offline --join-evidence audit across Epic host, Low host, coverage, and PT-30/comparator."""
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
    if required_script_ids is not None:
        errors.extend(
            _validate_required_scripts_in_coverage(
                required_script_ids, coverage_records, policy_label=coverage_policy_label
            )
        )

    if pt30_captures_dir is not None:
        resolved_extra_views: Optional[Sequence[str]] = None
        if expected_pt30_extra_views is not None:
            resolved_extra_views = expected_pt30_extra_views
        elif require_pt30_extra_views:
            resolved_extra_views = PT30_V0212_EXTRA_D2_VIEWS
        errors.extend(
            validate_pt30_parity_manifest(
                pt30_captures_dir,
                references_dir=pt30_references_dir,
                require_images=require_pt30_images,
                expected_extra_views=resolved_extra_views,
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
    elif require_comparator:
        errors.append("MISSING COMPARATOR MANIFEST IN EVIDENCE JOIN")

    ledger: Dict[str, object] = {
        "schemaVersion": 1,
        "status": "PASS" if not errors else "FAIL",
        "candidateDigests": candidate_digests,
        "expectedCoverageCount": len(expected_coverage_keys),
        "observedCoverageCount": len(coverage_records),
        "comparatorRequired": bool(require_comparator),
        "requiredScriptCount": len(required_script_ids) if required_script_ids is not None else 0,
        "errorCount": len(errors),
        "errors": errors,
    }
    ledger_bytes = json.dumps(ledger, sort_keys=True).encode("utf-8")
    ledger["ledgerSha256"] = hashlib.sha256(ledger_bytes).hexdigest()
    return len(errors) == 0, errors, ledger


def validate_local_workstation_perf_evidence(
    report: Optional[Dict[str, object]],
    *,
    tier: str = "epic",
) -> Tuple[bool, List[str], Dict[str, object]]:
    """Single-host local workstation PT-15 budget & telemetry gate decoupled from two-host release join."""
    tier_norm = str(tier or "epic").strip().lower()
    if tier_norm not in ("epic", "low"):
        return False, [f"Unsupported local perf tier: {tier!r} (expected 'epic' or 'low')."], {
            "schemaVersion": 1,
            "mode": "local_workstation",
            "tier": tier_norm,
            "status": "FAIL",
        }
    if not isinstance(report, dict) or not report:
        return False, [f"MISSING LOCAL WORKSTATION {tier_norm.upper()} PT-15 REPORT"], {
            "schemaVersion": 1,
            "mode": "local_workstation",
            "tier": tier_norm,
            "status": "FAIL",
        }

    errors: List[str] = []
    # Enforce core telemetry validity & locked tier budgets without requiring a second remote legacy GPU host or v0.1.6 comparator.
    for req_int in ("validFrameSampleCount", "validGpuSampleCount"):
        val = report.get(req_int)
        if not isinstance(val, (int, float)) or isinstance(val, bool) or val <= 0:
            errors.append(f"LOCAL PERF ({tier_norm}): invalid {req_int}={val!r}")
    budgets = (
        {"p95FrameMs": 16.6, "meanGpuMs": 15.0, "peakDrawCalls": 1400.0, "assetVramMiB": 3584.0}
        if tier_norm == "epic"
        else {"p95FrameMs": 16.6, "meanGpuMs": 15.0, "peakDrawCalls": 900.0, "assetVramMiB": 1536.0}
    )
    for key, limit in budgets.items():
        val = report.get(key)
        if not _is_finite_number(val):
            errors.append(f"LOCAL PERF ({tier_norm}): missing/non-finite metric {key}")
        elif float(val) > limit:
            errors.append(f"LOCAL PERF ({tier_norm}): {key}={float(val):.2f} exceeds budget {limit:.2f}")

    summary: Dict[str, object] = {
        "schemaVersion": 1,
        "mode": "local_workstation",
        "tier": tier_norm,
        "status": "PASS" if not errors else "FAIL",
        "budgets": budgets,
        "observed": {k: report.get(k) for k in budgets},
        "errorCount": len(errors),
        "errors": errors,
    }
    return len(errors) == 0, errors, summary


DEFAULT_NEAR_PLANE_BLOCK_CM = 35.0


def _load_shuangjin_bounds(data_dir: Path) -> Dict[str, float]:
    bounds_path = data_dir / "ShuangjinBounds.json"
    defaults = {
        "playableMinXCm": -25500.0,
        "playableMaxXCm": 23500.0,
        "playableMinYCm": -28000.0,
        "playableMaxYCm": 28000.0,
        "waterSurfaceZCm": 0.0,
        "minWaterClearanceCm": 95.0,
        "skyCeilingZCm": 16000.0,
    }
    if not bounds_path.is_file():
        return defaults
    try:
        raw = json.loads(bounds_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return defaults
    for key in list(defaults.keys()):
        val = raw.get(key)
        if _is_finite_number(val):
            defaults[key] = float(val)
    return defaults


def _load_calibrated_catalog_ids(data_dir: Path, routes_dir: Path) -> Dict[str, set]:
    catalog: Dict[str, set] = {
        "buildings": set(),
        "doors": set(),
        "scenes": set(),
        "berths": set(),
        "connectives": set(),
        "stalls": set(),
        "links": set(),
        "motion": set(),
        "weather": set(),
    }
    for prefix, bucket in (
        ("SJ_Lots_D*.json", "buildings"),
        ("SJ_Doors_D*.json", "doors"),
        ("SJ_Scenes_D*.json", "scenes"),
        ("SJ_Berths_D*.json", "berths"),
        ("SJ_Connectives_D*.json", "connectives"),
        ("SJ_Stalls_D*.json", "stalls"),
        ("SJ_Links_D*.json", "links"),
    ):
        for path in sorted(data_dir.glob(prefix)):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for row in payload.get("rows", []):
                if not isinstance(row, dict):
                    continue
                raw_id = row.get("id")
                if not isinstance(raw_id, str) or not raw_id.strip():
                    raw_id = row.get("doorId")
                if isinstance(raw_id, str) and raw_id.strip():
                    catalog[bucket].add(raw_id.strip())

    motion_path = routes_dir / "motion_trials.json"
    if motion_path.is_file():
        try:
            mp = json.loads(motion_path.read_text(encoding="utf-8"))
            for item in mp.get("motionSources", []):
                if isinstance(item, str) and item.strip():
                    catalog["motion"].add(item.strip())
            for item in mp.get("weatherResponses", []):
                if isinstance(item, str) and item.strip():
                    catalog["weather"].add(item.strip())
        except (OSError, json.JSONDecodeError):
            pass

    for path in sorted(routes_dir.glob("routes_D*.json")):
        try:
            rp = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for src_key, bucket in (
            ("standingBuildingIds", "buildings"),
            ("doorIds", "doors"),
            ("sceneIds", "scenes"),
            ("berthIds", "berths"),
        ):
            for item in rp.get(src_key, []):
                if isinstance(item, str) and item.strip():
                    catalog[bucket].add(item.strip())
    return catalog


def audit_camera_frame_pixels(
    rgb_01: Sequence[Sequence[Sequence[float]]],
    *,
    label: str = "frame",
    min_luma_std: float = 0.008,
    max_dominant_bin_ratio: float = 0.92,
) -> List[str]:
    """Reject empty/blank or solid-wall blocked lenses from normalized RGB [0, 1] image arrays."""
    errors: List[str] = []
    lumas = _rec709_luma(rgb_01)
    if not lumas:
        return [f"EMPTY LENS ({label}): frame has zero pixels"]
    n = len(lumas)
    mean_luma = sum(lumas) / n
    var = sum((v - mean_luma) ** 2 for v in lumas) / n
    std_luma = math.sqrt(max(0.0, var))
    if std_luma < min_luma_std:
        errors.append(
            f"BLOCKED/EMPTY LENS ({label}): luma std={std_luma:.5f} < {min_luma_std:.5f} (mean={mean_luma:.4f})"
        )
    bins: Dict[int, int] = {}
    for v in lumas:
        b = min(31, max(0, int(v * 31.999)))
        bins[b] = bins.get(b, 0) + 1
    dominant_ratio = max(bins.values()) / n
    if dominant_ratio > max_dominant_bin_ratio:
        errors.append(
            f"BLOCKED LENS ({label}): uniform dominant luma ratio={dominant_ratio:.3f} > {max_dominant_bin_ratio:.3f}"
        )
    return errors


def _validate_camera_pose_bounds(
    key: str,
    pos_cm: object,
    bounds: Dict[str, float],
) -> List[str]:
    errors: List[str] = []
    if not isinstance(pos_cm, (list, tuple)) or len(pos_cm) != 3 or not all(_is_finite_number(c) for c in pos_cm):
        return [f"INVALID CAMERA POSE ({key}): expected finite [x, y, z] cm, got {pos_cm!r}"]
    x, y, z = float(pos_cm[0]), float(pos_cm[1]), float(pos_cm[2])
    if x < bounds["playableMinXCm"] or x > bounds["playableMaxXCm"]:
        errors.append(
            f"CAMERA OUT OF BOUNDS ({key}): x={x:.1f} outside [{bounds['playableMinXCm']:.1f}, {bounds['playableMaxXCm']:.1f}]"
        )
    if y < bounds["playableMinYCm"] or y > bounds["playableMaxYCm"]:
        errors.append(
            f"CAMERA OUT OF BOUNDS ({key}): y={y:.1f} outside [{bounds['playableMinYCm']:.1f}, {bounds['playableMaxYCm']:.1f}]"
        )
    min_z = bounds["waterSurfaceZCm"] + bounds["minWaterClearanceCm"]
    if z < min_z or z > bounds["skyCeilingZCm"]:
        errors.append(
            f"CAMERA Z CLEARANCE/CEILING VIOLATION ({key}): z={z:.1f} outside [{min_z:.1f}, {bounds['skyCeilingZCm']:.1f}]"
        )
    return errors


def _validate_lens_probe_metadata(key: str, meta_path: Path) -> Tuple[List[str], List[str]]:
    """Inspect optional per-capture .meta.json for lens obstruction or empty visible subjects."""
    errors: List[str] = []
    extra_subjects: List[str] = []
    if not meta_path.is_file():
        return errors, extra_subjects
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"UNREADABLE LENS META ({key}): {exc}"], extra_subjects
    if not isinstance(meta, dict):
        return [f"INVALID LENS META ({key}): root is not an object"], extra_subjects
    if meta.get("lensBlocked") is True:
        errors.append(f"BLOCKED LENS ({key}): metadata reports lensBlocked=true")
    near_hit = meta.get("nearPlaneHitDistanceCm")
    if near_hit is not None:
        if not _is_finite_number(near_hit) or float(near_hit) < DEFAULT_NEAR_PLANE_BLOCK_CM:
            errors.append(
                f"BLOCKED LENS ({key}): nearPlaneHitDistanceCm={near_hit} < {DEFAULT_NEAR_PLANE_BLOCK_CM:.1f} cm"
            )
    vis = meta.get("visibleSubjectIds")
    if vis is not None:
        if not isinstance(vis, list) or len(vis) == 0:
            errors.append(f"EMPTY LENS ({key}): visibleSubjectIds is empty")
        else:
            for item in vis:
                if isinstance(item, str) and item.strip():
                    extra_subjects.append(item.strip())
    return errors, extra_subjects


def run_framing_audit(
    *,
    scripts_dir: Path,
    routes_dir: Path,
    data_dir: Path,
    captures_dir: Optional[Path] = None,
    spec_path: Optional[Path] = None,
    script_filter: Optional[str] = None,
) -> Tuple[bool, List[str], Dict[str, object]]:
    """Enumerate all camera keys and route segments, reject empty/blocked lenses, and report calibrated subject IDs."""
    errors: List[str] = []
    bounds = _load_shuangjin_bounds(data_dir)
    catalog = _load_calibrated_catalog_ids(data_dir, routes_dir)
    all_known_subjects = (
        catalog["buildings"]
        | catalog["doors"]
        | catalog["scenes"]
        | catalog["berths"]
        | catalog["connectives"]
        | catalog["stalls"]
        | catalog["links"]
        | catalog["motion"]
        | catalog["weather"]
    )

    camera_keys: List[Dict[str, object]] = []
    route_segments: List[Dict[str, object]] = []
    calibrated_subjects: set = set()
    seen_cam_keys: set = set()

    def register_camera_key(
        key: str,
        source: str,
        pos_cm: object,
        subject_id: Optional[str] = None,
        require_subject: bool = False,
    ) -> None:
        clean_key = key.strip() if isinstance(key, str) else ""
        if not clean_key:
            errors.append(f"EMPTY CAMERA KEY in {source}")
            return
        if clean_key in seen_cam_keys:
            errors.append(f"DUPLICATE CAMERA KEY: {clean_key} (in {source})")
        seen_cam_keys.add(clean_key)
        errors.extend(_validate_camera_pose_bounds(clean_key, pos_cm, bounds))
        clean_sub = subject_id.strip() if isinstance(subject_id, str) else ""
        if require_subject and not clean_sub:
            errors.append(f"EMPTY SUBJECT ID ({clean_key}): viewpoint requires a calibrated subjectId")
        elif clean_sub:
            calibrated_subjects.add(clean_sub)
            if all_known_subjects and clean_sub not in all_known_subjects:
                # Allow documented composite ROI/district/weather subject tokens (e.g. W01_EaveDrip, D4_Night_Street_ROI).
                prefix = clean_sub.split("_", 1)[0]
                if prefix not in catalog["weather"] and prefix not in catalog["motion"] and not clean_sub.startswith(("D1_", "D2_", "D3_", "D4_", "D5_", "D6_")):
                    errors.append(f"UNCALIBRATED SUBJECT ID ({clean_key}): '{clean_sub}' not in Shuangjin catalog")

        if captures_dir is not None:
            meta_errs, extra_subs = _validate_lens_probe_metadata(clean_key, captures_dir / f"{clean_key}.meta.json")
            errors.extend(meta_errs)
            calibrated_subjects.update(extra_subs)

        camera_keys.append(
            {
                "key": clean_key,
                "source": source,
                "posCm": pos_cm,
                "subjectId": clean_sub or None,
            }
        )

    # 1. Enumerate district routes, street viewpoints, and holdout viewpoints from routes_D*.json.
    district_route_files = sorted(routes_dir.glob("routes_D*.json"))
    if not district_route_files:
        errors.append(f"MISSING ROUTE FILES under {routes_dir}")
    for rfile in district_route_files:
        try:
            rdata = json.loads(rfile.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"UNREADABLE ROUTE FILE ({rfile.name}): {exc}")
            continue
        for route in rdata.get("routes", []):
            rid = str(route.get("routeId", "")).strip()
            wps = route.get("waypointsCm", [])
            min_len_m = float(route.get("minLengthM", 0.0) or 0.0)
            if not rid:
                errors.append(f"EMPTY ROUTE ID in {rfile.name}")
                continue
            if not isinstance(wps, list) or len(wps) < 2:
                errors.append(f"DEGENERATE ROUTE ({rid}): requires >= 2 waypoints, got {len(wps) if isinstance(wps, list) else 0}")
                continue
            total_len_cm = 0.0
            for idx, wp in enumerate(wps):
                errors.extend(_validate_camera_pose_bounds(f"{rid}:wp[{idx}]", wp, bounds))
                if idx > 0 and isinstance(wps[idx - 1], (list, tuple)) and isinstance(wp, (list, tuple)) and len(wp) == 3 and len(wps[idx - 1]) == 3:
                    dx = float(wp[0]) - float(wps[idx - 1][0])
                    dy = float(wp[1]) - float(wps[idx - 1][1])
                    dz = float(wp[2]) - float(wps[idx - 1][2])
                    seg_len = math.sqrt(dx * dx + dy * dy + dz * dz)
                    if seg_len <= 1e-3:
                        errors.append(f"ZERO-LENGTH ROUTE SEGMENT ({rid}:seg[{idx - 1}->{idx}])")
                    total_len_cm += seg_len
                    route_segments.append(
                        {
                            "routeId": rid,
                            "segmentIndex": idx - 1,
                            "startCm": wps[idx - 1],
                            "endCm": wp,
                            "lengthCm": round(seg_len, 2),
                        }
                    )
            if total_len_cm < min_len_m * 100.0:
                errors.append(
                    f"SHORT ROUTE ({rid}): total length {total_len_cm / 100.0:.2f}m < minLengthM={min_len_m:.2f}m"
                )

        for vp_list_name in ("streetViewpoints", "holdoutViewpoints"):
            for vp in rdata.get(vp_list_name, []):
                if not isinstance(vp, dict):
                    errors.append(f"INVALID VIEWPOINT in {rfile.name}:{vp_list_name}")
                    continue
                register_camera_key(
                    str(vp.get("key", "")),
                    f"{rfile.name}:{vp_list_name}",
                    vp.get("posCm"),
                    subject_id=str(vp.get("subjectId", "")),
                    require_subject=True,
                )

    # 2. Enumerate water clip camera keys (water_clips.json).
    water_clips_path = routes_dir / "water_clips.json"
    if water_clips_path.is_file():
        try:
            wdata = json.loads(water_clips_path.read_text(encoding="utf-8"))
            for clip in wdata.get("cityClips", []):
                if isinstance(clip, dict):
                    register_camera_key(
                        str(clip.get("clipKey", "")),
                        "water_clips.json:cityClips",
                        clip.get("posCm"),
                        subject_id=None,
                        require_subject=False,
                    )
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"UNREADABLE WATER CLIPS ({water_clips_path.name}): {exc}")

    # 3. Enumerate PT-15 benchmark window camera keys (pt15_windows.json).
    pt15_path = routes_dir / "pt15_windows.json"
    if pt15_path.is_file():
        try:
            p15 = json.loads(pt15_path.read_text(encoding="utf-8"))
            for win in p15.get("windows", []):
                if isinstance(win, dict):
                    register_camera_key(
                        f"PT-15:{win.get('name', '')}",
                        "pt15_windows.json:windows",
                        win.get("posCm"),
                        subject_id=None,
                        require_subject=False,
                    )
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"UNREADABLE PT-15 WINDOWS ({pt15_path.name}): {exc}")

    # 4. Enumerate PT-*.json script capture/clip camera poses and declared subjectIds.
    script_files = sorted(scripts_dir.glob("PT-*.json"))
    if script_filter:
        pat = re.compile(script_filter)
        script_files = [p for p in script_files if pat.search(p.stem)]
    for sp in script_files:
        try:
            sdata = json.loads(sp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"UNREADABLE PLAYTEST SCRIPT ({sp.name}): {exc}")
            continue
        last_pose: Optional[List[object]] = None
        last_pose_subject: Optional[str] = None
        for step in sdata.get("steps", []):
            if not isinstance(step, dict):
                continue
            op = step.get("op")
            if op == "set_camera_pose":
                last_pose = [step.get("x"), step.get("y"), step.get("z")]
                last_pose_subject = step.get("subjectId") if isinstance(step.get("subjectId"), str) else None
            elif op in ("capture_screenshot", "capture_parity_board", "record_clip") and last_pose is not None:
                out_name = str(step.get("output") or step.get("clipStem") or "").strip()
                cam_key = Path(out_name).stem if out_name else f"{sp.stem}:{op}"
                sub = step.get("subjectId") if isinstance(step.get("subjectId"), str) else last_pose_subject
                register_camera_key(
                    cam_key,
                    sp.name,
                    last_pose,
                    subject_id=sub,
                    require_subject=False,
                )
            elif isinstance(step.get("subjectId"), str) and step["subjectId"].strip():
                sub = step["subjectId"].strip()
                calibrated_subjects.add(sub)
                if all_known_subjects and sub not in all_known_subjects:
                    prefix = sub.split("_", 1)[0]
                    if prefix not in catalog["weather"] and prefix not in catalog["motion"] and not sub.startswith(("D1_", "D2_", "D3_", "D4_", "D5_", "D6_")):
                        errors.append(f"UNCALIBRATED SUBJECT ID ({sp.name}): '{sub}' not in Shuangjin catalog")

    if not camera_keys:
        errors.append("EMPTY FRAMING AUDIT: zero camera keys enumerated")
    if not route_segments:
        errors.append("EMPTY FRAMING AUDIT: zero route segments traversed")
    if not calibrated_subjects:
        errors.append("EMPTY FRAMING AUDIT: zero calibrated subject IDs reported")

    sorted_subjects = sorted(calibrated_subjects)
    report: Dict[str, object] = {
        "schemaVersion": 1,
        "status": "PASS" if not errors else "FAIL",
        "spec": str(spec_path.as_posix()) if spec_path else None,
        "cameraKeyCount": len(camera_keys),
        "routeSegmentCount": len(route_segments),
        "calibratedSubjectCount": len(sorted_subjects),
        "calibratedSubjectIds": sorted_subjects,
        "cameraKeys": camera_keys,
        "routeSegments": route_segments,
        "errorCount": len(errors),
        "errors": errors,
    }
    return len(errors) == 0, errors, report


PT30_PARITY_BOARDS: Tuple[Tuple[str, str, str], ...] = (
    ("PT-30-parity-1B-forked-corner.png", "ART-020-B.png", "1B"),
    ("PT-30-parity-2A-freight-edge.png", "ART-021-A.png", "2A"),
    ("PT-30-parity-3A-round-openings.png", "ART-033-A.png", "3A"),
    ("PT-30-parity-4B-canvas-islands.png", "ART-027-B.png", "4B"),
    ("PT-30-parity-5B-side-counter.png", "ART-024-B.png", "5B"),
    ("PT-30-parity-6A-direct-reveal.png", "ART-025-A.png", "6A"),
    ("PT-30-parity-7A-crossing-garlands.png", "ART-008-A.png", "7A"),
    ("PT-30-parity-8A-eave-rain.png", "ART-009-A.png", "8A"),
)


def _validate_pt30_capture_sidecar(
    captures_dir: Path,
    cap_file: str,
    *,
    require_images: bool,
    expected_board_id: Optional[str] = None,
) -> List[str]:
    errors: List[str] = []
    meta_path = captures_dir / Path(cap_file).with_suffix(".meta.json").name
    if not meta_path.is_file():
        return [f"PT-30 MISSING SIDECAR: {meta_path.name}"]
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"PT-30 INVALID SIDECAR ({meta_path.name}): {exc}"]
    if _scan_pii_in_obj(meta):
        errors.append(f"PT-30 PRIVACY LEAK in {meta_path.name}")
    if expected_board_id is not None and meta.get("parityBoard") != expected_board_id:
        errors.append(
            f"PT-30 SIDECAR parityBoard MISMATCH ({meta_path.name}): expected {expected_board_id}, got {meta.get('parityBoard')!r}"
        )
    if not isinstance(meta.get("lensBlocked"), bool):
        errors.append(f"PT-30 MISSING LENS PROBE FIELD (lensBlocked): {meta_path.name}")
    elif meta.get("lensBlocked") is True:
        errors.append(f"PT-30 BLOCKED LENS: {cap_file}")
    near_hit = meta.get("nearPlaneHitDistanceCm")
    if near_hit is not None and (not _is_finite_number(near_hit) or float(near_hit) < DEFAULT_NEAR_PLANE_BLOCK_CM):
        errors.append(
            f"PT-30 BLOCKED LENS ({cap_file}): nearPlaneHitDistanceCm={near_hit} < {DEFAULT_NEAR_PLANE_BLOCK_CM:.1f} cm"
        )
    if meta.get("expectedWidth") != 2560 or meta.get("expectedHeight") != 1440:
        errors.append(
            f"PT-30 INVALID EXPECTED DIMENSIONS ({cap_file}): "
            f"{meta.get('expectedWidth')}x{meta.get('expectedHeight')} != 2560x1440"
        )
    obs_w = meta.get("observedBackbufferWidth")
    obs_h = meta.get("observedBackbufferHeight")
    if obs_w is not None and obs_h is not None and (obs_w != 2560 or obs_h != 1440):
        errors.append(f"PT-30 INVALID BACKBUFFER ({cap_file}): {obs_w}x{obs_h} != 2560x1440")
    if require_images and not (captures_dir / cap_file).is_file():
        errors.append(f"PT-30 MISSING CAPTURE IMAGE: {cap_file}")
    return errors


def validate_pt30_parity_manifest(
    captures_dir: Path,
    references_dir: Optional[Path] = None,
    require_images: bool = True,
    expected_extra_views: Optional[Sequence[str]] = None,
) -> List[str]:
    """Validate all 8 PT-30 Epic 2560x1440 Look-Lock parity captures + optional extra D2 views."""
    errors: List[str] = []
    index_path = captures_dir / "PT-30-parity-index.json"
    if not index_path.is_file():
        return ["PT-30 MISSING PARITY INDEX: PT-30-parity-index.json"]
    try:
        index_data = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"PT-30 INVALID PARITY INDEX: {exc}"]

    if not isinstance(index_data, dict) or index_data.get("checkId") != "PT-30":
        return ["PT-30 INVALID PARITY INDEX: checkId must be PT-30"]
    if _scan_pii_in_obj(index_data):
        errors.append("PT-30 PRIVACY LEAK in PT-30-parity-index.json")

    pairs = index_data.get("pairs")
    if not isinstance(pairs, list) or len(pairs) != len(PT30_PARITY_BOARDS):
        return errors + [
            f"PT-30 PARITY COUNT MISMATCH: expected {len(PT30_PARITY_BOARDS)}, got {len(pairs) if isinstance(pairs, list) else 0}"
        ]

    pairs_by_file: Dict[str, Dict[str, object]] = {}
    for entry in pairs:
        if isinstance(entry, dict) and isinstance(entry.get("captureFile"), str):
            pairs_by_file[entry["captureFile"]] = entry

    for cap_file, ref_file, board_id in PT30_PARITY_BOARDS:
        entry = pairs_by_file.get(cap_file)
        if entry is None:
            errors.append(f"PT-30 MISSING INDEX ENTRY: {cap_file}")
            continue
        if entry.get("boardId") != board_id:
            errors.append(f"PT-30 BOARD ID MISMATCH ({cap_file}): expected {board_id}, got {entry.get('boardId')!r}")
        if entry.get("referenceBoardFile") != ref_file:
            errors.append(f"PT-30 REFERENCE MISMATCH ({cap_file}): expected {ref_file}, got {entry.get('referenceBoardFile')!r}")
        if references_dir is not None and not (references_dir / ref_file).is_file():
            errors.append(f"PT-30 MISSING REFERENCE BOARD ON DISK: {ref_file}")
        errors.extend(
            _validate_pt30_capture_sidecar(
                captures_dir, cap_file, require_images=require_images, expected_board_id=board_id
            )
        )

    if expected_extra_views:
        extra_by_file: Dict[str, Dict[str, object]] = {}
        for extra_key in ("extraViews", "extraV0216Views", "extraV0214Views", "extraD5Views", "extraD2Views"):
            extra_entries = index_data.get(extra_key)
            if isinstance(extra_entries, list):
                for entry in extra_entries:
                    if isinstance(entry, dict) and isinstance(entry.get("captureFile"), str):
                        extra_by_file[entry["captureFile"]] = entry
        for extra_file in expected_extra_views:
            if extra_file not in extra_by_file:
                errors.append(f"PT-30 MISSING EXTRA VIEW INDEX ENTRY: {extra_file}")
            errors.extend(
                _validate_pt30_capture_sidecar(
                    captures_dir, extra_file, require_images=require_images, expected_board_id=None
                )
            )

    return errors

