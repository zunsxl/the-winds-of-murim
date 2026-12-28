"""Pure NumPy + Pillow image quality, SSIM, frame integrity, and visual diff artifacts."""

from __future__ import annotations

import hashlib
import math
import struct
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_DECODE_ERRORS = (OSError, ValueError, SyntaxError, Image.DecompressionBombError)
SSIM_C1 = (0.01 * 255.0) ** 2
SSIM_C2 = (0.03 * 255.0) ** 2
SSIM_WINDOW_SIZE = 11
SSIM_SIGMA = 1.5

DEFAULT_MIN_SSIM = 0.98
DEFAULT_MAX_CHANGED_PIXEL_PCT = 1.0
CHANGED_PIXEL_CHANNEL_DELTA = 4

# Frame integrity thresholds tuned for 0 false positives on Shuangjin timber/stone/plaster.
MIN_MEAN_LUMA = 2.0
MAX_MEAN_LUMA = 253.0
MIN_STD_LUMA = 1.5
MAX_MAGENTA_PCT = 0.1
MAGENTA_BLOCK_PX = 32
MAGENTA_BLOCK_MIN_FRACTION = 0.75
MIN_SOLID_BAND_FRACTION = 0.35
SIDECAR_POSE_POS_TOL_CM = 5.0
SIDECAR_POSE_ANGLE_TOL_DEG = 0.5
SIDECAR_CLOCK_TICK_TOL = 60
WORLDGRID_TILE_PX = 64
WORLDGRID_MIN_NEUTRAL_FRACTION = 0.72
WORLDGRID_MIN_LUMA_SPREAD = 18.0
WORLDGRID_MIN_STD = 12.0
WORLDGRID_MIN_MODE_COVERAGE = 0.65
WORLDGRID_MAX_VALLEY_FRACTION = 0.22
WORLDGRID_MIN_FFT_PEAK_RATIO = 35.0
WORLDGRID_MIN_TILES = 2


def compute_sha256(path: Path) -> str:
    """Return lowercase hexadecimal SHA-256 digest of a file."""
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def read_png_ihdr_dimensions(png_path: Path) -> Tuple[int, int]:
    """Validate PNG signature + IHDR chunk and return (width, height)."""
    with png_path.open("rb") as fh:
        header = fh.read(33)
    if len(header) < 33 or not header.startswith(PNG_SIGNATURE):
        raise ValueError("invalid PNG signature")
    length, chunk_type = struct.unpack(">I4s", header[8:16])
    if chunk_type != b"IHDR" or length != 13:
        raise ValueError("invalid or missing IHDR chunk")
    width, height = struct.unpack(">II", header[16:24])
    if width <= 0 or height <= 0:
        raise ValueError(f"non-positive PNG dimensions {width}x{height}")
    return int(width), int(height)


def decode_verified_png_rgb(png_path: Path) -> Tuple[np.ndarray, Tuple[int, int]]:
    """Verify PNG container integrity and fully decode to uint8 RGB array (H, W, 3)."""
    if not png_path.is_file() or png_path.stat().st_size <= 0:
        raise ValueError("file missing or empty")
    ihdr_size = read_png_ihdr_dimensions(png_path)
    with Image.open(png_path, formats=["PNG"]) as probe:
        if probe.size != ihdr_size:
            raise ValueError(f"IHDR size {ihdr_size} disagrees with Pillow size {probe.size}")
        probe.verify()
    with Image.open(png_path, formats=["PNG"]) as img:
        img.load()
        rgb = img.convert("RGB")
        arr = np.asarray(rgb, dtype=np.uint8)
    if arr.ndim != 3 or arr.shape[2] != 3:
        raise ValueError(f"unexpected decoded shape {arr.shape}")
    if (arr.shape[1], arr.shape[0]) != ihdr_size:
        raise ValueError(f"decoded dimensions {(arr.shape[1], arr.shape[0])} != IHDR {ihdr_size}")
    return arr, ihdr_size


def rgb_to_rec709_luma(rgb: np.ndarray) -> np.ndarray:
    """Convert uint8/float RGB image (H, W, 3) to Rec.709 luma float64 in [0, 255]."""
    f = rgb.astype(np.float64, copy=False)
    return 0.2126 * f[:, :, 0] + 0.7152 * f[:, :, 1] + 0.0722 * f[:, :, 2]


def _gaussian_kernel_1d(size: int = SSIM_WINDOW_SIZE, sigma: float = SSIM_SIGMA) -> np.ndarray:
    half = size // 2
    coords = np.arange(-half, half + 1, dtype=np.float64)
    weights = np.exp(-(coords * coords) / (2.0 * sigma * sigma))
    return weights / np.sum(weights)


def _convolve_separable_valid(plane: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """Apply symmetric 2D separable Gaussian convolution (valid region) with minimal allocations."""
    src = np.ascontiguousarray(plane, dtype=np.float32)
    klen = int(kernel.shape[0])
    half = klen // 2
    out_w = src.shape[1] - klen + 1
    horiz = src[:, half : half + out_w] * np.float32(kernel[half])
    tmp_h = np.empty_like(horiz)
    for idx in range(half):
        w = np.float32(kernel[idx])
        np.add(src[:, idx : idx + out_w], src[:, klen - 1 - idx : klen - 1 - idx + out_w], out=tmp_h)
        tmp_h *= w
        horiz += tmp_h

    out_h = horiz.shape[0] - klen + 1
    out = horiz[half : half + out_h, :] * np.float32(kernel[half])
    tmp_v = np.empty_like(out)
    for idx in range(half):
        w = np.float32(kernel[idx])
        np.add(horiz[idx : idx + out_h, :], horiz[klen - 1 - idx : klen - 1 - idx + out_h, :], out=tmp_v)
        tmp_v *= w
        out += tmp_v
    return out


def compute_ssim_2d(
    plane_a: np.ndarray,
    plane_b: np.ndarray,
    *,
    window_size: int = SSIM_WINDOW_SIZE,
    sigma: float = SSIM_SIGMA,
) -> float:
    """Compute Wang et al. (2004) Gaussian-windowed SSIM on two 2D arrays in [0, 255]."""
    if plane_a.shape != plane_b.shape:
        raise ValueError(f"SSIM shape mismatch: {plane_a.shape} vs {plane_b.shape}")
    a = np.asarray(plane_a, dtype=np.float32)
    b = np.asarray(plane_b, dtype=np.float32)
    min_dim = min(a.shape[0], a.shape[1])
    if min_dim < 3:
        mu_a = float(np.mean(a, dtype=np.float64))
        mu_b = float(np.mean(b, dtype=np.float64))
        var_a = float(np.var(a, dtype=np.float64))
        var_b = float(np.var(b, dtype=np.float64))
        cov = float(np.mean((a - mu_a) * (b - mu_b), dtype=np.float64))
        num = (2.0 * mu_a * mu_b + SSIM_C1) * (2.0 * cov + SSIM_C2)
        den = (mu_a * mu_a + mu_b * mu_b + SSIM_C1) * (var_a + var_b + SSIM_C2)
        return float(np.clip(num / den, -1.0, 1.0))

    eff_win = min(window_size, min_dim if min_dim % 2 == 1 else min_dim - 1)
    kernel = _gaussian_kernel_1d(eff_win, sigma)
    mu_a = _convolve_separable_valid(a, kernel)
    mu_b = _convolve_separable_valid(b, kernel)
    mu_a2 = mu_a * mu_a
    mu_b2 = mu_b * mu_b
    mu_ab = mu_a * mu_b

    # Shift before squaring to preserve full float32 precision in local variance/covariance.
    shift = np.float32(128.0)
    a0 = a - shift
    b0 = b - shift
    mu_a0 = mu_a - shift
    mu_b0 = mu_b - shift
    sigma_a2 = np.maximum(np.float32(0.0), _convolve_separable_valid(a0 * a0, kernel) - mu_a0 * mu_a0)
    sigma_b2 = np.maximum(np.float32(0.0), _convolve_separable_valid(b0 * b0, kernel) - mu_b0 * mu_b0)
    sigma_ab = _convolve_separable_valid(a0 * b0, kernel) - mu_a0 * mu_b0

    c1 = np.float32(SSIM_C1)
    c2 = np.float32(SSIM_C2)
    num = (np.float32(2.0) * mu_ab + c1) * (np.float32(2.0) * sigma_ab + c2)
    den = (mu_a2 + mu_b2 + c1) * (sigma_a2 + sigma_b2 + c2)
    return float(np.clip(np.mean(num / den, dtype=np.float64), -1.0, 1.0))


def compare_rgb_arrays(
    baseline_rgb: np.ndarray,
    candidate_rgb: np.ndarray,
    *,
    min_ssim: float = DEFAULT_MIN_SSIM,
    max_changed_pixel_pct: float = DEFAULT_MAX_CHANGED_PIXEL_PCT,
    channel_delta_threshold: int = CHANGED_PIXEL_CHANNEL_DELTA,
) -> Dict[str, object]:
    """Compute SSIM (RGB mean + Rec.709 luma) and pixel-delta metrics between two RGB arrays."""
    if baseline_rgb.shape != candidate_rgb.shape:
        return {
            "passed": False,
            "sizeMismatch": True,
            "baselineSize": [int(baseline_rgb.shape[1]), int(baseline_rgb.shape[0])],
            "candidateSize": [int(candidate_rgb.shape[1]), int(candidate_rgb.shape[0])],
            "ssim": 0.0,
            "ssimLuma": 0.0,
            "changedPixelPct": 100.0,
            "meanPixelDeltaPct": 100.0,
            "maxChannelDelta": 255,
            "reason": (
                f"resolution mismatch: baseline {baseline_rgb.shape[1]}x{baseline_rgb.shape[0]} "
                f"!= candidate {candidate_rgb.shape[1]}x{candidate_rgb.shape[0]}"
            ),
        }

    diff = np.abs(baseline_rgb.astype(np.int16) - candidate_rgb.astype(np.int16))
    max_per_px = np.max(diff, axis=2)
    changed_pct = float(np.mean(max_per_px > channel_delta_threshold) * 100.0)
    mean_delta_pct = float(np.mean(diff) / 255.0 * 100.0)
    max_channel_delta = int(np.max(max_per_px)) if max_per_px.size else 0

    if max_channel_delta == 0:
        ssim_rgb = 1.0
        ssim_luma = 1.0
    else:
        channel_ssims = [
            compute_ssim_2d(baseline_rgb[:, :, ch], candidate_rgb[:, :, ch]) for ch in range(3)
        ]
        ssim_rgb = float(sum(channel_ssims) / 3.0)
        ssim_luma = compute_ssim_2d(rgb_to_rec709_luma(baseline_rgb), rgb_to_rec709_luma(candidate_rgb))

    passed = (ssim_rgb >= min_ssim) or (changed_pct < max_changed_pixel_pct)
    reason = "ok"
    if not passed:
        reason = (
            f"visual diff exceeded threshold: SSIM={ssim_rgb:.4f} (< {min_ssim:.2f}) "
            f"and changedPixelPct={changed_pct:.3f}% (>= {max_changed_pixel_pct:.2f}%)"
        )
    return {
        "passed": passed,
        "sizeMismatch": False,
        "ssim": round(ssim_rgb, 6),
        "ssimLuma": round(ssim_luma, 6),
        "changedPixelPct": round(changed_pct, 4),
        "meanPixelDeltaPct": round(mean_delta_pct, 4),
        "maxChannelDelta": max_channel_delta,
        "reason": reason,
    }


def _detect_solid_band_corruption(rgb: np.ndarray) -> Tuple[bool, str]:
    """Detect corrupted GPU readback bands (>= 35% contiguous identical solid-color rows)."""
    height = rgb.shape[0]
    if height < 32:
        return False, ""
    row_min = np.min(rgb, axis=1)
    row_max = np.max(rgb, axis=1)
    solid_rows = np.all(row_min == row_max, axis=1)
    if not np.any(solid_rows):
        return False, ""
    # Only flag pure solid sentinel bands (exact black, pure white, or pure magenta) that repeat identically.
    first_px = rgb[:, 0, :]
    is_black = np.all(first_px == 0, axis=1)
    is_white = np.all(first_px == 255, axis=1)
    is_magenta = (first_px[:, 0] >= 235) & (first_px[:, 1] <= 20) & (first_px[:, 2] >= 235)
    bad_mask = solid_rows & (is_black | is_white | is_magenta)
    max_run = 0
    cur_run = 0
    for flag in bad_mask:
        if bool(flag):
            cur_run += 1
            if cur_run > max_run:
                max_run = cur_run
        else:
            cur_run = 0
    frac = max_run / float(height)
    if frac >= MIN_SOLID_BAND_FRACTION:
        return True, f"solid corrupted band spans {frac * 100.0:.1f}% of frame height"
    return False, ""


def _is_worldgrid_tile(tile_rgb: np.ndarray, tile_luma: np.ndarray) -> bool:
    """Return True when a 64x64 tile matches UE5 WorldGridMaterial neutral grey checkerboard."""
    r = tile_rgb[:, :, 0].astype(np.int16)
    g = tile_rgb[:, :, 1].astype(np.int16)
    b = tile_rgb[:, :, 2].astype(np.int16)
    neutral = (
        (np.abs(r - g) < 5)
        & (np.abs(g - b) < 5)
        & (np.abs(r - b) < 5)
        & (tile_luma >= 95.0)
        & (tile_luma <= 185.0)
    )
    if float(np.mean(neutral)) < WORLDGRID_MIN_NEUTRAL_FRACTION:
        return False

    p20, p50, p80 = (float(v) for v in np.percentile(tile_luma, (20.0, 50.0, 80.0)))
    spread = p80 - p20
    if spread < WORLDGRID_MIN_LUMA_SPREAD or float(np.std(tile_luma)) < WORLDGRID_MIN_STD:
        return False

    near_modes = (np.abs(tile_luma - p20) <= 12.0) | (np.abs(tile_luma - p80) <= 12.0)
    valley_lo = p20 + 0.30 * spread
    valley_hi = p80 - 0.30 * spread
    in_valley = (tile_luma > valley_lo) & (tile_luma < valley_hi)
    if float(np.mean(near_modes)) < WORLDGRID_MIN_MODE_COVERAGE:
        return False
    if float(np.mean(in_valley)) > WORLDGRID_MAX_VALLEY_FRACTION:
        return False

    binary = tile_luma > p50
    x_trans = float(np.mean(np.sum(binary[:, 1:] != binary[:, :-1], axis=1)))
    y_trans = float(np.mean(np.sum(binary[1:, :] != binary[:-1, :], axis=0)))
    if not (1.5 <= x_trans <= 32.0 and 1.5 <= y_trans <= 32.0):
        return False

    centered = tile_luma - float(np.mean(tile_luma))
    power = np.abs(np.fft.fft2(centered)) ** 2
    power[0, 0] = 0.0
    mean_power = float(np.mean(power))
    if mean_power <= 1e-9:
        return False
    peak_ratio = float(np.max(power)) / mean_power
    return peak_ratio >= WORLDGRID_MIN_FFT_PEAK_RATIO


def detect_worldgrid_checkerboard(rgb: np.ndarray, luma: Optional[np.ndarray] = None) -> Dict[str, object]:
    """Scan non-overlapping 64x64 tiles for UE5 WorldGridMaterial checkerboard patches."""
    h, w = rgb.shape[:2]
    if h < WORLDGRID_TILE_PX or w < WORLDGRID_TILE_PX:
        return {"detected": False, "flaggedTiles": 0, "totalTiles": 0}
    luma_arr = rgb_to_rec709_luma(rgb) if luma is None else luma
    tile_h = h // WORLDGRID_TILE_PX
    tile_w = w // WORLDGRID_TILE_PX
    flagged = 0
    for ty in range(tile_h):
        y0 = ty * WORLDGRID_TILE_PX
        y1 = y0 + WORLDGRID_TILE_PX
        for tx in range(tile_w):
            x0 = tx * WORLDGRID_TILE_PX
            x1 = x0 + WORLDGRID_TILE_PX
            if _is_worldgrid_tile(rgb[y0:y1, x0:x1], luma_arr[y0:y1, x0:x1]):
                flagged += 1
    total_tiles = tile_h * tile_w
    min_required = 1 if total_tiles <= 4 else WORLDGRID_MIN_TILES
    return {
        "detected": flagged >= min_required,
        "flaggedTiles": flagged,
        "totalTiles": total_tiles,
    }


def _detect_magenta_block(
    magenta_mask: np.ndarray,
    block_px: int = MAGENTA_BLOCK_PX,
    min_fraction: float = MAGENTA_BLOCK_MIN_FRACTION,
) -> bool:
    """Detect localized contiguous magenta shader-error patches (e.g., >= 32x32 block)."""
    h, w = magenta_mask.shape
    if h < block_px or w < block_px or not bool(np.any(magenta_mask)):
        return False
    integral = (
        np.pad(magenta_mask.astype(np.int32), ((1, 0), (1, 0)), mode="constant")
        .cumsum(axis=0)
        .cumsum(axis=1)
    )
    sums = (
        integral[block_px:, block_px:]
        - integral[:-block_px, block_px:]
        - integral[block_px:, :-block_px]
        + integral[:-block_px, :-block_px]
    )
    return int(np.max(sums)) >= int(block_px * block_px * min_fraction)


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_num(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _check_sidecar_integrity(
    meta: Optional[Dict[str, object]],
    *,
    require_sidecar: bool = False,
) -> Tuple[List[str], int, List[str], bool]:
    """Check sidecar material audit and lens blockage, failing closed on missing or negative counts."""
    if not isinstance(meta, dict):
        if require_sidecar:
            return ["missing or invalid capture sidecar metadata"], -1, [], True
        return [], 0, [], False

    reasons: List[str] = []
    missing_count = -1
    missing_list: List[str] = []
    missing_flag = False

    raw_count = meta.get("missingMaterialCount")
    if not _is_strict_int(raw_count) or int(raw_count) < 0:
        missing_flag = True
        reasons.append(f"sidecar missingMaterialCount missing or unaudited ({raw_count!r})")
    else:
        missing_count = int(raw_count)
        if missing_count > 0:
            missing_flag = True
            raw_list = meta.get("missingMaterials")
            if isinstance(raw_list, list):
                missing_list = [str(item) for item in raw_list[:10]]
            reasons.append(f"sidecar missingMaterialCount={missing_count}")

    lens_blocked = meta.get("lensBlocked")
    if lens_blocked is True:
        reasons.append("sidecar lensBlocked=true")
    elif require_sidecar and lens_blocked is not False:
        reasons.append(f"sidecar lensBlocked must be false (got {lens_blocked!r})")

    return reasons, missing_count, missing_list, missing_flag


def _validate_sidecar_pose(
    meta: Dict[str, object],
    expected_pose: Tuple[float, float, float, float, float],
) -> List[str]:
    pose = meta.get("cameraPose")
    if not isinstance(pose, dict):
        return ["sidecar missing cameraPose object"]
    keys = ("eyeXCm", "eyeYCm", "eyeZCm", "eyeYawDeg", "eyePitchDeg")
    if not all(_is_finite_num(pose.get(k)) for k in keys):
        return ["sidecar cameraPose missing finite eye coordinates/angles"]
    ex, ey, ez, eyaw, epitch = expected_pose
    pos_err = max(
        abs(float(pose["eyeXCm"]) - ex),
        abs(float(pose["eyeYCm"]) - ey),
        abs(float(pose["eyeZCm"]) - ez),
    )
    yaw_err = abs(math.remainder(float(pose["eyeYawDeg"]) - eyaw, 360.0))
    pitch_err = abs(float(pose["eyePitchDeg"]) - epitch)
    reasons: List[str] = []
    if pos_err > SIDECAR_POSE_POS_TOL_CM:
        reasons.append(f"sidecar cameraPose position error {pos_err:.2f}cm > {SIDECAR_POSE_POS_TOL_CM:.1f}cm")
    if yaw_err > SIDECAR_POSE_ANGLE_TOL_DEG or pitch_err > SIDECAR_POSE_ANGLE_TOL_DEG:
        reasons.append(
            f"sidecar cameraPose angle error yaw={yaw_err:.2f}deg pitch={pitch_err:.2f}deg "
            f"(> {SIDECAR_POSE_ANGLE_TOL_DEG:.1f}deg)"
        )
    return reasons


def _validate_sidecar_clock_weather(
    meta: Dict[str, object],
    expected_clock: Optional[Tuple[int, int, int]],
    expected_weather: Optional[str],
) -> List[str]:
    reasons: List[str] = []
    if expected_clock is not None:
        clk = meta.get("clock")
        if not isinstance(clk, dict):
            reasons.append("sidecar missing clock object")
        else:
            exp_season, exp_day, exp_tick = expected_clock
            season = clk.get("season")
            day = clk.get("day")
            tick = clk.get("tickInDay")
            if not (_is_strict_int(season) and _is_strict_int(day) and _is_strict_int(tick)):
                reasons.append("sidecar clock missing integer season/day/tickInDay")
            elif season != exp_season or day != exp_day or abs(int(tick) - exp_tick) > SIDECAR_CLOCK_TICK_TOL:
                reasons.append(
                    f"sidecar clock mismatch: got (season={season}, day={day}, tick={tick}) "
                    f"!= expected ({exp_season}, {exp_day}, {exp_tick})"
                )
    if expected_weather is not None:
        weather = meta.get("weather")
        if not isinstance(weather, dict) or not isinstance(weather.get("state"), str):
            reasons.append("sidecar missing weather.state")
        elif weather["state"].casefold() != expected_weather.casefold():
            reasons.append(f"sidecar weather.state={weather['state']!r} != {expected_weather!r}")
    return reasons


def validate_capture_sidecar(
    meta: Optional[Dict[str, object]],
    *,
    expected_filename: str,
    expected_size: Tuple[int, int],
    expected_preset: Optional[str] = None,
    expected_pose: Optional[Tuple[float, float, float, float, float]] = None,
    expected_clock: Optional[Tuple[int, int, int]] = None,
    expected_weather: Optional[str] = None,
    require_packaged: bool = True,
) -> List[str]:
    """Validate capture sidecar identity, packaged flag, resolution, preset, pose, clock, and weather."""
    if not isinstance(meta, dict):
        return ["missing capture sidecar JSON object"]
    reasons: List[str] = []
    if not _is_strict_int(meta.get("schemaVersion")) or meta.get("schemaVersion") != 1:
        reasons.append(f"sidecar schemaVersion={meta.get('schemaVersion')!r} != 1")
    if meta.get("filename") != expected_filename:
        reasons.append(f"sidecar filename={meta.get('filename')!r} != {expected_filename!r}")
    if require_packaged and meta.get("packaged") is not True:
        reasons.append(f"sidecar packaged={meta.get('packaged')!r} (must be true)")
    run_id = meta.get("runId")
    if not isinstance(run_id, str) or not run_id.strip():
        reasons.append("sidecar missing non-empty runId")

    exp_w, exp_h = expected_size
    for w_key, h_key, label in (
        ("observedViewportWidth", "observedViewportHeight", "viewport"),
        ("observedBackbufferWidth", "observedBackbufferHeight", "backbuffer"),
    ):
        vw, vh = meta.get(w_key), meta.get(h_key)
        if not (_is_strict_int(vw) and _is_strict_int(vh)) or (vw, vh) != (exp_w, exp_h):
            reasons.append(f"sidecar {label} size {vw}x{vh} != {exp_w}x{exp_h}")

    if expected_preset is not None:
        for key in ("graphicsQualityPreset", "effectivePreset"):
            val = meta.get(key)
            if not isinstance(val, str) or val.casefold() != expected_preset.casefold():
                reasons.append(f"sidecar {key}={val!r} != {expected_preset!r}")

    if expected_pose is not None:
        reasons.extend(_validate_sidecar_pose(meta, expected_pose))
    reasons.extend(_validate_sidecar_clock_weather(meta, expected_clock, expected_weather))
    return reasons


def check_frame_integrity(
    png_path: Path,
    *,
    expected_size: Optional[Tuple[int, int]] = None,
    meta: Optional[Dict[str, object]] = None,
    require_sidecar: bool = False,
) -> Dict[str, object]:
    """Check one capture PNG for corruption, blankness, magenta shader errors, and missing materials."""
    reasons: List[str] = []
    sidecar_reasons, sidecar_missing_count, sidecar_missing, sidecar_missing_flag = _check_sidecar_integrity(
        meta, require_sidecar=require_sidecar
    )
    reasons.extend(sidecar_reasons)

    try:
        rgb, actual_size = decode_verified_png_rgb(png_path)
    except PNG_DECODE_ERRORS as exc:
        reasons.append(f"corrupted PNG: {exc}")
        return {
            "passed": False,
            "corrupted": True,
            "blank": False,
            "missingMaterial": sidecar_missing_flag,
            "actualSize": None,
            "meanLuma": 0.0,
            "stdLuma": 0.0,
            "magentaPct": 0.0,
            "magentaBlockDetected": False,
            "worldGrid": {"detected": False, "flaggedTiles": 0, "totalTiles": 0},
            "sidecarMissingMaterialCount": sidecar_missing_count,
            "sidecarMissingMaterials": sidecar_missing,
            "reasons": reasons,
        }

    corrupted = False
    if expected_size is not None and actual_size != expected_size:
        corrupted = True
        reasons.append(f"resolution mismatch: {actual_size[0]}x{actual_size[1]} != {expected_size[0]}x{expected_size[1]}")

    luma = rgb_to_rec709_luma(rgb)
    if not bool(np.all(np.isfinite(luma))):
        corrupted = True
        reasons.append("non-finite pixel luminance values")

    mean_luma = float(np.mean(luma))
    std_luma = float(np.std(luma))
    blank = False
    if mean_luma < MIN_MEAN_LUMA:
        blank = True
        reasons.append(f"blank all-black frame (meanLuma={mean_luma:.2f})")
    elif mean_luma > MAX_MEAN_LUMA:
        blank = True
        reasons.append(f"blank all-white frame (meanLuma={mean_luma:.2f})")
    elif std_luma < MIN_STD_LUMA:
        blank = True
        reasons.append(f"blank flat/uniform frame (stdLuma={std_luma:.2f})")

    h, w = rgb.shape[:2]
    center = luma[int(h * 0.2) : max(int(h * 0.2) + 1, int(h * 0.8)), int(w * 0.2) : max(int(w * 0.2) + 1, int(w * 0.8))]
    if float(np.mean(center)) < 1.5 and float(np.max(center)) <= 4.0:
        blank = True
        reasons.append("blank all-black 3D viewport center box")

    magenta_mask = (rgb[:, :, 0] >= 235) & (rgb[:, :, 1] <= 20) & (rgb[:, :, 2] >= 235)
    magenta_pct = float(np.mean(magenta_mask) * 100.0)
    magenta_block = _detect_magenta_block(magenta_mask) if magenta_pct > 0.0 else False
    if magenta_pct > MAX_MAGENTA_PCT:
        corrupted = True
        reasons.append(f"magenta shader-error pixels detected ({magenta_pct:.3f}% > {MAX_MAGENTA_PCT:.1f}%)")
    elif magenta_block:
        corrupted = True
        reasons.append(f"contiguous >= {MAGENTA_BLOCK_PX}x{MAGENTA_BLOCK_PX} magenta shader-error block detected")

    has_band, band_reason = _detect_solid_band_corruption(rgb)
    if has_band and not blank:
        corrupted = True
        reasons.append(band_reason)

    worldgrid = detect_worldgrid_checkerboard(rgb, luma)
    missing_mat = sidecar_missing_flag or bool(worldgrid["detected"])
    if worldgrid["detected"]:
        reasons.append(
            f"WorldGridMaterial checkerboard detected in {worldgrid['flaggedTiles']}/{worldgrid['totalTiles']} tiles"
        )

    return {
        "passed": len(reasons) == 0,
        "corrupted": corrupted,
        "blank": blank,
        "missingMaterial": missing_mat,
        "actualSize": [actual_size[0], actual_size[1]],
        "meanLuma": round(mean_luma, 3),
        "stdLuma": round(std_luma, 3),
        "magentaPct": round(magenta_pct, 4),
        "magentaBlockDetected": magenta_block,
        "worldGrid": worldgrid,
        "sidecarMissingMaterialCount": sidecar_missing_count,
        "sidecarMissingMaterials": sidecar_missing,
        "reasons": reasons,
    }


def _amplified_diff_heatmap(baseline_rgb: np.ndarray, candidate_rgb: np.ndarray, gain: float = 10.0) -> Image.Image:
    """Build a thermal RGB heatmap from 10x-amplified max-channel pixel delta."""
    diff = np.abs(baseline_rgb.astype(np.float32) - candidate_rgb.astype(np.float32))
    mag = np.clip(np.max(diff, axis=2) * gain, 0.0, 255.0) / 255.0
    r = np.clip(np.where(mag < 0.35, 0.0, np.where(mag < 0.70, (mag - 0.35) / 0.35, 1.0)), 0.0, 1.0)
    g = np.clip(np.where(mag < 0.55, 0.0, np.where(mag < 0.90, (mag - 0.55) / 0.35, 1.0)), 0.0, 1.0)
    b = np.clip(np.where(mag < 0.25, mag / 0.25 * 0.85, np.where(mag < 0.60, (0.60 - mag) / 0.35 * 0.85, np.maximum(0.0, (mag - 0.85) / 0.15))), 0.0, 1.0)
    heat = np.stack([r, g, b], axis=2)
    return Image.fromarray(np.round(heat * 255.0).astype(np.uint8), mode="RGB")


def _placeholder_panel(size: Tuple[int, int], title: str, detail: str) -> Image.Image:
    panel = Image.new("RGB", size, (46, 20, 24))
    draw = ImageDraw.Draw(panel)
    draw.rectangle([2, 2, size[0] - 3, size[1] - 3], outline=(210, 82, 82), width=2)
    draw.text((20, size[1] // 2 - 18), title, fill=(255, 210, 210))
    draw.text((20, size[1] // 2 + 4), detail[:72], fill=(230, 170, 170))
    return panel


def _load_panel_image(path: Optional[Path], panel_size: Tuple[int, int], missing_title: str) -> Tuple[Optional[np.ndarray], Image.Image]:
    if path is None or not path.is_file():
        return None, _placeholder_panel(panel_size, missing_title, "File not present")
    try:
        rgb, _ = decode_verified_png_rgb(path)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        return None, _placeholder_panel(panel_size, f"CORRUPTED {missing_title}", str(exc))
    pil_img = Image.fromarray(rgb, mode="RGB")
    resampling = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.BICUBIC)
    return rgb, pil_img.resize(panel_size, resampling)


def generate_visual_diff(
    baseline_path: Optional[Path],
    candidate_path: Optional[Path],
    output_path: Path,
    *,
    waypoint_name: str,
    metrics: Optional[Dict[str, object]] = None,
    failure_reasons: Sequence[str] = (),
    panel_size: Tuple[int, int] = (640, 360),
) -> Path:
    """Create a 3-panel visual diff PNG (Baseline | Candidate | 10x Amplified Diff Heatmap)."""
    pw, ph = panel_size
    header_h = 66
    label_h = 22
    gap = 8
    total_w = pw * 3 + gap * 4
    total_h = header_h + label_h + ph + gap * 2

    canvas = Image.new("RGB", (total_w, total_h), (20, 22, 28))
    draw = ImageDraw.Draw(canvas)

    base_rgb, base_panel = _load_panel_image(baseline_path, panel_size, "MISSING BASELINE")
    cand_rgb, cand_panel = _load_panel_image(candidate_path, panel_size, "MISSING CANDIDATE")

    resampling = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.BICUBIC)
    if base_rgb is not None and cand_rgb is not None:
        if base_rgb.shape == cand_rgb.shape:
            diff_panel = _amplified_diff_heatmap(base_rgb, cand_rgb).resize(panel_size, resampling)
        else:
            diff_panel = _placeholder_panel(
                panel_size,
                "RESOLUTION MISMATCH",
                f"Baseline {base_rgb.shape[1]}x{base_rgb.shape[0]} vs Candidate {cand_rgb.shape[1]}x{cand_rgb.shape[0]}",
            )
    else:
        diff_panel = _placeholder_panel(panel_size, "DIFF UNAVAILABLE", "Baseline or candidate missing/corrupted")

    m = metrics or {}
    ssim_val = m.get("ssim")
    changed_val = m.get("changedPixelPct")
    mean_val = m.get("meanPixelDeltaPct")
    ssim_str = f"{float(ssim_val):.4f}" if isinstance(ssim_val, (int, float)) and math.isfinite(float(ssim_val)) else "n/a"
    chg_str = f"{float(changed_val):.3f}%" if isinstance(changed_val, (int, float)) else "n/a"
    mean_str = f"{float(mean_val):.3f}%" if isinstance(mean_val, (int, float)) else "n/a"

    draw.rectangle([0, 0, total_w, header_h], fill=(32, 24, 28))
    draw.text(
        (14, 12),
        f"FAIL | {waypoint_name} | SSIM: {ssim_str} | Changed Px: {chg_str} | Mean Delta: {mean_str}",
        fill=(255, 224, 130),
    )
    reason_line = "; ".join(str(r) for r in failure_reasons if r) or "visual regression or integrity failure"
    draw.text((14, 36), f"Reasons: {reason_line[:220]}", fill=(255, 160, 160))

    panels = (
        ("BASELINE", base_panel),
        ("CANDIDATE", cand_panel),
        ("10x AMPLIFIED DIFF HEATMAP", diff_panel),
    )
    y_label = header_h + 4
    y_img = header_h + label_h
    for idx, (label, panel) in enumerate(panels):
        x0 = gap + idx * (pw + gap)
        draw.text((x0 + 4, y_label), label, fill=(195, 205, 220))
        canvas.paste(panel, (x0, y_img))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return output_path
