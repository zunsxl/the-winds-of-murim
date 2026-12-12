#!/usr/bin/env python3
"""Automated Playtest Harness (PT-01 .. PT-21) for packaged Win64 Test/Development builds."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCRIPTS_DIR = REPO_ROOT / "tests" / "playtest" / "scripts"
DEFAULT_CAPTURES_DIR = REPO_ROOT / "Saved" / "PlaytestCaptures"
DEFAULT_BASELINES_DIR = REPO_ROOT / "tests" / "playtest" / "baselines" / "v0.1.5"
ART_REVIEW_V1_PATH = REPO_ROOT / "tests" / "playtest" / "v0.1.5-art-review-v1.md"

BASELINE_RMSE_LIMIT = 0.025
PT18_ACTIVE_MIN_RMSE = 0.0080
PT18_PAUSED_MAX_RMSE = 0.0060
PT18_PAUSED_ACTIVE_MAX_RATIO = 0.10

EXPECTED_CAPTURE_PNGS = (
    "PT-01-title.png",
    "PT-03-overview.png",
    "PT-03-stream.png",
    "PT-03-woodland.png",
    "PT-03-bench.png",
    "PT-03-pool-flora.png",
    "PT-03-clearing-edge.png",
    "PT-06-rim-checks.png",
    "PT-08-dawn.png",
    "PT-08-day.png",
    "PT-08-dusk.png",
    "PT-08-night.png",
    "PT-08-night-water.png",
    "PT-08-winter-dawn-clear.png",
    "PT-09-mist.png",
    "PT-09-rain.png",
    "PT-09-snow.png",
    "PT-10-spring.png",
    "PT-10-summer.png",
    "PT-10-autumn.png",
    "PT-10-winter.png",
    "PT-13-hud-dawn.png",
    "PT-13-hud-snow.png",
    "PT-13-hud-night.png",
    "PT-13-settings-720p.png",
    "PT-13-settings-graphics.png",
    "PT-13-states.png",
    "PT-13-settings-camera-controls.png",
    "PT-17-spring-petals.png",
    "PT-17-sunlit-motes.png",
    "PT-17-fireflies-dusk.png",
    "PT-17-fireflies-night.png",
    "PT-19-puddle-rain.png",
    "PT-19-puddle-drying.png",
    "PT-19-autumn-winter-puddle-clear.png",
    "PT-19-winter-sparkle.png",
    "PT-20-pool-spring.png",
    "PT-20-pool-autumn.png",
    "PT-20-pool-winter.png",
    "PT-20-debris-rain.png",
    "PT-21-springhead-grotto.png",
    "PT-21-pool-meander-confluence.png",
    "PT-21-south-gorge-outflow.png",
    "PT-21-summer-midday-vista.png",
)

PII_LEAK_RE = re.compile(
    r"(?:[A-Za-z]:\\{1,2}Users\\{1,2}[^\s\\]+|/(?:Users|home)/[^\s/]+)"
)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

PERF_BUDGETS = {
    "p95_frame_ms": 16.6,
    "mean_gpu_ms": 15.1,
    "game_thread_ms": 3.5,
    "render_thread_ms": 5.0,
    "peak_draw_calls": 650,
    "asset_vram_mib": 1024.0,
}

MIN_SHARPNESS_LAP_VAR = 45.0
MIN_SHARPNESS_LAP_ABS = 2.0
CAMERA_MOTION_OPS = {
    "inject_key",
    "inject_mouse_drag",
    "inject_wheel",
    "inject_cursor_wheel",
    "double_click_ground",
    "camera_bookmark",
    "home_reset",
    "compass_north",
    "return_to_title",
    "start_session",
}


def discover_scripts(scripts_dir: Path, filter_expr: Optional[str]) -> List[Path]:
    if not scripts_dir.is_dir():
        return []
    scripts = sorted(scripts_dir.glob("PT-*.json"))
    if filter_expr:
        pattern = re.compile(filter_expr, re.IGNORECASE)
        scripts = [s for s in scripts if pattern.search(s.stem)]
    return scripts


def validate_script_schema(script_path: Path) -> Tuple[bool, Dict[str, object], str]:
    if script_path.stat().st_size > 65536:
        return False, {}, f"{script_path.name}: exceeds 64 KiB cap"
    try:
        data = json.loads(script_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, {}, f"{script_path.name}: invalid JSON ({exc})"

    if not isinstance(data, dict) or data.get("schemaVersion") != 1:
        return False, {}, f"{script_path.name}: missing integer schemaVersion == 1"
    if not isinstance(data.get("id"), str) or not isinstance(data.get("steps"), list) or not data["steps"]:
        return False, {}, f"{script_path.name}: missing id or non-empty steps list"
    if not isinstance(data.get("evidence"), list) or not data["evidence"]:
        return False, {}, f"{script_path.name}: missing non-empty evidence list"
    return True, data, "ok"


def audit_artifact_privacy(artifact_path: Path) -> List[str]:
    if not artifact_path.is_file() or artifact_path.suffix.lower() not in {".json", ".csv", ".log", ".txt"}:
        return []
    text = artifact_path.read_text(encoding="utf-8", errors="replace")
    return [m.group(0) for m in PII_LEAK_RE.finditer(text)]


def find_packaged_exe(explicit_exe: Optional[str]) -> Optional[Path]:
    if explicit_exe:
        cand = Path(explicit_exe)
        return cand if cand.is_file() else None
    candidates: List[Path] = []
    env_exe = os.environ.get("MURIM_TEST_EXE", "").strip()
    if env_exe:
        candidates.append(Path(env_exe))
    candidates.extend([
        REPO_ROOT / "Saved" / "StagedBuilds" / "Windows" / "TheWindsOfMurim.exe",
        REPO_ROOT / "Saved" / "StagedBuilds" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Test.exe",
        REPO_ROOT / "Saved" / "StagedBuilds" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe",
    ])
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def _paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _parse_png_chunks(raw: bytes) -> Tuple[int, int, int, int, int, bytes, bytes]:
    if not raw.startswith(PNG_SIGNATURE):
        raise ValueError("Invalid PNG signature")
    pos = len(PNG_SIGNATURE)
    ihdr: Optional[bytes] = None
    palette = b""
    idat_parts: List[bytes] = []
    while pos + 8 <= len(raw):
        length, chunk_type = struct.unpack(">I4s", raw[pos : pos + 8])
        pos += 8
        if pos + length + 4 > len(raw):
            raise ValueError("Truncated PNG chunk")
        chunk_data = raw[pos : pos + length]
        pos += length + 4
        if chunk_type == b"IHDR":
            ihdr = chunk_data
        elif chunk_type == b"PLTE":
            palette = chunk_data
        elif chunk_type == b"IDAT":
            idat_parts.append(chunk_data)
        elif chunk_type == b"IEND":
            break
    if ihdr is None or len(ihdr) != 13 or not idat_parts:
        raise ValueError("Missing IHDR or IDAT chunk")
    width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", ihdr)
    if comp != 0 or filt != 0 or interlace != 0:
        raise ValueError(f"Unsupported PNG compression/filter/interlace ({comp}/{filt}/{interlace})")
    return width, height, bit_depth, color_type, interlace, palette, zlib.decompress(b"".join(idat_parts))


def _unfilter_png_scanlines(raw_pixels: bytes, height: int, bpp: int, stride: int) -> List[bytes]:
    expected_len = height * (1 + stride)
    if len(raw_pixels) < expected_len:
        raise ValueError("Truncated PNG image data")
    rows: List[bytes] = []
    prev = bytes(stride)
    pos = 0
    for _ in range(height):
        ftype = raw_pixels[pos]
        scan = raw_pixels[pos + 1 : pos + 1 + stride]
        pos += 1 + stride
        if ftype == 0:
            prev = scan
            rows.append(prev)
            continue
        out = bytearray(stride)
        for i in range(stride):
            a = out[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if ftype == 1:
                out[i] = (scan[i] + a) & 0xFF
            elif ftype == 2:
                out[i] = (scan[i] + b) & 0xFF
            elif ftype == 3:
                out[i] = (scan[i] + ((a + b) >> 1)) & 0xFF
            elif ftype == 4:
                out[i] = (scan[i] + _paeth_predictor(a, b, c)) & 0xFF
            else:
                raise ValueError(f"Unsupported PNG filter type: {ftype}")
        prev = bytes(out)
        rows.append(prev)
    return rows


def _scan_png_row_max(
    row: bytes,
    fmt: Tuple[int, int, int, int, bytes],
) -> int:
    color_type, bytes_per_sample, bpp, rgb_channels, palette = fmt
    max_val = 0
    if color_type == 3:
        for idx in row:
            base = idx * 3
            if base + 2 < len(palette):
                max_val = max(max_val, palette[base], palette[base + 1], palette[base + 2])
    elif bytes_per_sample == 1:
        for ch in range(rgb_channels):
            if row:
                ch_max = max(row[ch::bpp])
                if ch_max > max_val:
                    max_val = ch_max
    else:
        for x in range(0, len(row), bpp):
            for ch in range(rgb_channels):
                off = x + ch * 2
                val = (row[off] << 8) | row[off + 1]
                if val > max_val:
                    max_val = val
    return max_val


def _viewport_sample_box(width: int, height: int) -> Tuple[int, int, int, int]:
    """Return 3D viewport sample region (x in [55%,95%], y in [30%,85%]) for non-blank checks."""
    x0 = min(max(0, width - 1), int(width * 0.55))
    y0 = min(max(0, height - 1), int(height * 0.30))
    x1 = max(x0 + 1, min(width, int(width * 0.95)))
    y1 = max(y0 + 1, min(height, int(height * 0.85)))
    return x0, y0, x1, y1


def _max_rgb_stdlib(png_path: Path) -> Tuple[int, int]:
    width, height, bit_depth, color_type, _, palette, decompressed = _parse_png_chunks(png_path.read_bytes())
    samples_map = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if color_type not in samples_map or bit_depth not in {8, 16} or width <= 0 or height <= 0:
        raise ValueError(f"Unsupported PNG format (color_type={color_type}, bit_depth={bit_depth})")
    samples = samples_map[color_type]
    bytes_per_sample = bit_depth // 8
    bpp = samples * bytes_per_sample
    stride = width * bpp
    rows = _unfilter_png_scanlines(decompressed, height, bpp, stride)
    rgb_channels = 1 if color_type in {0, 3, 4} else 3
    fmt = (color_type, bytes_per_sample, bpp, rgb_channels, palette)

    x0, y0, x1, y1 = _viewport_sample_box(width, height)

    max_val = 0
    region_max_val = 0
    for row_idx, row in enumerate(rows):
        row_max = _scan_png_row_max(row, fmt)
        if row_max > max_val:
            max_val = row_max
        if y0 <= row_idx < y1:
            region_slice = row[x0 * bpp : x1 * bpp]
            reg_max = _scan_png_row_max(region_slice, fmt)
            if reg_max > region_max_val:
                region_max_val = reg_max
    return max_val, region_max_val


def _check_rgb_non_blank(rgb) -> Tuple[bool, str]:
    extrema = rgb.getextrema()
    width, height = rgb.size
    x0, y0, x1, y1 = _viewport_sample_box(width, height)
    region_extrema = rgb.crop((x0, y0, x1, y1)).getextrema()
    max_rgb = max(ch_max for _, ch_max in extrema)
    region_max_rgb = max(ch_max for _, ch_max in region_extrema)
    if max_rgb <= 0:
        return False, "All-black capture (max RGB == 0)"
    if region_max_rgb <= 0:
        return False, "All-black 3D viewport region (x in [55%,95%], y in [30%,85%] max RGB == 0)"
    return True, f"max_rgb={max_rgb}, viewport_max_rgb={region_max_rgb}"


def check_png_non_blank(png_path: Path) -> Tuple[bool, str]:
    try:
        from PIL import Image  # type: ignore

        with Image.open(png_path) as img:
            return _check_rgb_non_blank(img.convert("RGB"))
    except ImportError:
        try:
            max_rgb, region_max_rgb = _max_rgb_stdlib(png_path)
        except Exception as exc:  # noqa: BLE001
            return False, f"Invalid PNG ({exc})"
    except Exception as exc:  # noqa: BLE001
        return False, f"Invalid PNG ({exc})"

    if max_rgb <= 0:
        return False, "All-black capture (max RGB == 0)"
    if region_max_rgb <= 0:
        return False, "All-black 3D viewport region (x in [55%,95%], y in [30%,85%] max RGB == 0)"
    return True, f"max_rgb={max_rgb}, viewport_max_rgb={region_max_rgb}"


def _compute_rgb_rmse_normalized(rgb_a, rgb_b) -> Tuple[Optional[float], str]:
    from PIL import ImageChops  # type: ignore

    if rgb_a.size != rgb_b.size:
        return None, f"Resolution mismatch: {rgb_a.size} vs {rgb_b.size}"
    hist = ImageChops.difference(rgb_a, rgb_b).histogram()
    sum_sq_u8 = sum(count * ((idx & 0xFF) ** 2) for idx, count in enumerate(hist))
    pixel_count = max(1, rgb_a.width * rgb_a.height)
    rmse_norm = math.sqrt(sum_sq_u8 / (pixel_count * 3.0)) / 255.0
    return rmse_norm, "ok"


def compute_png_rmse_normalized(png_a: Path, png_b: Path) -> Tuple[Optional[float], str]:
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return None, "Pillow unavailable"

    with Image.open(png_a) as img_a, Image.open(png_b) as img_b:
        return _compute_rgb_rmse_normalized(img_a.convert("RGB"), img_b.convert("RGB"))


def _check_img_sharpness(img) -> Tuple[bool, str]:
    from PIL import ImageFilter  # type: ignore

    gray = img.convert("L")
    w, h = gray.size
    crop = gray.crop((int(w * 0.10), int(h * 0.10), max(int(w * 0.10) + 1, int(w * 0.90)), max(int(h * 0.10) + 1, int(h * 0.90))))
    pos_img = crop.filter(ImageFilter.Kernel((3, 3), [0, -1, 0, -1, 4, -1, 0, -1, 0], scale=4, offset=0))
    neg_img = crop.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=4, offset=0))
    if crop.width > 2 and crop.height > 2:
        # Exclude the 1px outer border left unconvolved (raw luminance) by Pillow's 3x3 Kernel filter.
        inner = (1, 1, crop.width - 1, crop.height - 1)
        pos_img = pos_img.crop(inner)
        neg_img = neg_img.crop(inner)
    pos = pos_img.histogram()
    neg = neg_img.histogram()
    n = float(max(1, pos_img.width * pos_img.height))
    sum_signed = sum((4 * i) * pos[i] - (4 * i) * neg[i] for i in range(256))
    sum_abs = sum((4 * i) * (pos[i] + neg[i]) for i in range(256))
    sum_sq = sum(((4 * i) ** 2) * (pos[i] + neg[i]) for i in range(256))
    mean_signed = sum_signed / n
    lap_abs = sum_abs / n
    lap_var = max(0.0, (sum_sq / n) - (mean_signed * mean_signed))
    if lap_var < MIN_SHARPNESS_LAP_VAR or lap_abs < MIN_SHARPNESS_LAP_ABS:
        return (
            False,
            f"SHARPNESS FAIL lap_var={lap_var:.2f} (min={MIN_SHARPNESS_LAP_VAR}) "
            f"lap_abs={lap_abs:.2f} (min={MIN_SHARPNESS_LAP_ABS})",
        )
    return True, f"lap_var={lap_var:.1f}"


def check_png_sharpness(png_path: Path) -> Tuple[bool, str]:
    """Verify capture PNG is not motion-blurred using central 4-neighbor Laplacian statistics."""
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return True, "Pillow unavailable; sharpness check skipped"

    try:
        with Image.open(png_path) as img:
            return _check_img_sharpness(img)
    except Exception as exc:  # noqa: BLE001
        return False, f"Invalid PNG ({exc})"


def _find_static_camera_pose(script_data: Dict[str, object], art_name: str) -> Optional[Dict[str, object]]:
    steps = script_data.get("steps")
    if not isinstance(steps, list):
        return None
    target_idx = next(
        (i for i, s in enumerate(steps) if isinstance(s, dict) and s.get("op") == "sample_telemetry" and s.get("output") == art_name),
        -1,
    )
    if target_idx <= 0:
        return None
    for step in reversed(steps[:target_idx]):
        if not isinstance(step, dict):
            continue
        op = str(step.get("op", ""))
        if op in CAMERA_MOTION_OPS:
            return None
        if op == "set_camera_pose":
            return step
    return None


def check_focus_drift(script_data: Dict[str, object], payload: Dict[str, object], art_name: str) -> List[str]:
    """Validate camera focus coordinates against world bounds and prior static set_camera_pose steps."""
    if not any(k in payload for k in ("focusXCm", "focusYCm", "effectivePitchDeg")):
        return []
    errors: List[str] = []
    for axis in ("focusXCm", "focusYCm"):
        if axis in payload:
            val = payload.get(axis)
            if not _is_finite_number(val):
                errors.append(f"NON-FINITE {axis}={val!r}")
            elif not (-70000.0 <= float(val) <= 70000.0):
                errors.append(f"FOCUS OUT OF BOUNDS {axis}={float(val):.1f}")
    if "effectivePitchDeg" in payload:
        pitch = payload.get("effectivePitchDeg")
        if not _is_finite_number(pitch):
            errors.append(f"NON-FINITE effectivePitchDeg={pitch!r}")
        elif not (-80.0 <= float(pitch) <= -15.0):
            errors.append(f"CAMERA PITCH OUT OF BOUNDS effectivePitchDeg={float(pitch):.2f}")

    last_pose = _find_static_camera_pose(script_data, art_name)
    if not last_pose:
        return errors
    for key, pkey, tol in (("focusXCm", "x", 2.0), ("focusYCm", "y", 2.0), ("armLengthCm", "armLength", 5.0)):
        if _is_finite_number(payload.get(key)) and _is_finite_number(last_pose.get(pkey)):
            delta = abs(float(payload[key]) - float(last_pose[pkey]))
            if delta > tol:
                errors.append(f"FOCUS DRIFT {key}={float(payload[key]):.2f} vs set_camera_pose.{pkey}={float(last_pose[pkey]):.2f}")
    if _is_finite_number(payload.get("yawDeg")) and _is_finite_number(last_pose.get("yaw")):
        yaw_diff = abs(((float(payload["yawDeg"]) - float(last_pose["yaw"]) + 180.0) % 360.0) - 180.0)
        if yaw_diff > 0.1:
            errors.append(f"YAW DRIFT yawDeg={float(payload['yawDeg']):.2f} vs set_camera_pose.yaw={float(last_pose['yaw']):.2f}")
    return errors


def compare_capture_rmse(actual_png: Path, baseline_png: Path) -> Tuple[bool, str]:
    rmse_norm, status = compute_png_rmse_normalized(actual_png, baseline_png)
    if rmse_norm is None:
        if status == "Pillow unavailable":
            return True, "Pillow unavailable; baseline compare skipped"
        return False, status
    return rmse_norm <= BASELINE_RMSE_LIMIT, f"RMSE={rmse_norm:.4f} ({rmse_norm * 100.0:.3f}%, limit <= {BASELINE_RMSE_LIMIT:.3f})"


def verify_pt18_motion_pairs(captures_dir: Path) -> Tuple[bool, List[str]]:
    """Verify PT-18 active/paused/resumed motion-pair pixel RMSE invariants (EC-16, AC-033)."""
    pair_specs: List[Tuple[str, str, Optional[float], Optional[float], bool]] = [
        ("PT-18-active-t0.png", "PT-18-active-t1.png", PT18_ACTIVE_MIN_RMSE, None, True),
        ("PT-18-paused-t0.png", "PT-18-paused-t1.png", None, PT18_PAUSED_MAX_RMSE, True),
        ("PT-18-resumed-t0.png", "PT-18-resumed-t1.png", PT18_ACTIVE_MIN_RMSE, None, False),
    ]
    ok = True
    notes: List[str] = []
    active_rmse: Optional[float] = None
    paused_rmse: Optional[float] = None
    for name_a, name_b, min_rmse, max_rmse, required in pair_specs:
        path_a = captures_dir / name_a
        path_b = captures_dir / name_b
        if not path_a.is_file() or not path_b.is_file():
            if required:
                ok = False
                notes.append(f"MISSING PT-18 motion pair: {name_a} / {name_b}")
            continue
        rmse_norm, status = compute_png_rmse_normalized(path_a, path_b)
        if rmse_norm is None:
            ok = False
            notes.append(f"PT-18 pair {name_a} vs {name_b}: {status}")
            continue
        if name_a == "PT-18-active-t0.png":
            active_rmse = rmse_norm
        elif name_a == "PT-18-paused-t0.png":
            paused_rmse = rmse_norm
        pair_ok = True
        if min_rmse is not None and rmse_norm < min_rmse:
            pair_ok = False
        if max_rmse is not None and rmse_norm > max_rmse:
            pair_ok = False
        if not pair_ok:
            ok = False
        bound_desc = f">= {min_rmse:.4f}" if min_rmse is not None else f"<= {max_rmse:.4f}"
        notes.append(f"{name_a} vs {name_b}: RMSE={rmse_norm:.4f} (expected {bound_desc})")

    if active_rmse is not None and paused_rmse is not None:
        if active_rmse <= 0.0:
            ok = False
            notes.append(
                f"PT-18 pause/active ratio invalid (active_rmse={active_rmse:.4f}, paused_rmse={paused_rmse:.4f})"
            )
        else:
            ratio = paused_rmse / active_rmse
            ratio_ok = ratio <= PT18_PAUSED_ACTIVE_MAX_RATIO
            if not ratio_ok:
                ok = False
            notes.append(
                f"PT-18 paused/active RMSE ratio={ratio:.4f} (expected <= {PT18_PAUSED_ACTIVE_MAX_RATIO:.2f})"
            )
    return ok, notes


def _resolve_packaged_captures_dir(exe_path: Path) -> Optional[Path]:
    """Return the packaged build's Saved/PlaytestCaptures path when running a staged Win64 build."""
    staged_root = exe_path.parent / "TheWindsOfMurim"
    if staged_root.is_dir():
        return staged_root / "Saved" / "PlaytestCaptures"
    if exe_path.parent.name == "Win64" and len(exe_path.parents) >= 3 and exe_path.parents[1].name == "Binaries":
        return exe_path.parents[2] / "Saved" / "PlaytestCaptures"
    return None


def _to_exe_script_arg(exe_path: Path, script_path: Path) -> str:
    """Convert script path to a Windows path when invoking a Win64 .exe from WSL2."""
    resolved = script_path.resolve()
    if str(exe_path).lower().endswith(".exe"):
        wslpath_bin = shutil.which("wslpath")
        if wslpath_bin:
            return subprocess.check_output([wslpath_bin, "-w", str(resolved)], text=True).strip()
        return str(resolved)
    try:
        return resolved.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return resolved.as_posix()


def _is_finite_number(val: object) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def check_perf_budgets(payload: Dict[str, object], script_data: Optional[Dict[str, object]] = None) -> List[str]:
    """Verify PT-14/PT-15/PT-16 telemetry against locked DEC-052/DEC-056/DEC-058/DEC-061 ceilings."""
    check_id = str(payload.get("checkId", ""))
    errors: List[str] = []
    if check_id == "PT-15":
        budgets = script_data.get("budgets") if isinstance(script_data, dict) and isinstance(script_data.get("budgets"), dict) else {}
        checks = (
            ("p95FrameMs", budgets.get("p95FrameMs", PERF_BUDGETS["p95_frame_ms"])),
            ("meanGpuMs", budgets.get("meanGpuMs", PERF_BUDGETS["mean_gpu_ms"])),
            ("meanGameThreadMs", budgets.get("meanGameThreadMs", PERF_BUDGETS["game_thread_ms"])),
            ("meanRenderThreadMs", budgets.get("meanRenderThreadMs", PERF_BUDGETS["render_thread_ms"])),
            ("peakDrawCalls", budgets.get("peakDrawCalls", PERF_BUDGETS["peak_draw_calls"])),
            ("assetVramMiB", budgets.get("assetVramMiB", PERF_BUDGETS["asset_vram_mib"])),
        )
        for field, limit in checks:
            raw = payload.get(field)
            if not _is_finite_number(raw):
                errors.append(f"MISSING/NON-FINITE {field} in PT-15 telemetry")
            elif float(raw) > float(limit):
                errors.append(f"BUDGET EXCEEDED {field}={float(raw):.3f} > {limit}")
    elif check_id == "PT-14" and payload.get("windSwayTelemetryAvailable") is True:
        dec = payload.get("deciduousWindSwayMultiplier")
        wil = payload.get("willowWindSwayMultiplier")
        bam = payload.get("bambooWindSwayMultiplier")
        if not all(_is_finite_number(v) for v in (dec, wil, bam)):
            errors.append("MISSING/NON-FINITE WindSwayAmplitudeMultiplier telemetry in PT-14")
        elif not (float(bam) > float(wil) > float(dec) > 0.0):
            errors.append(
                f"PT-14 WindSway ordering invalid: deciduous={dec}, willow={wil}, bamboo={bam}"
            )
    elif check_id == "PT-16":
        raw_clear = payload.get("minEyeClearanceCm")
        if not _is_finite_number(raw_clear):
            errors.append("MISSING/NON-FINITE minEyeClearanceCm in PT-16 telemetry")
        elif float(raw_clear) < 450.0:
            errors.append(f"EYE CLEARANCE FAIL minEyeClearanceCm={float(raw_clear):.2f} < 450.0")
    return errors


def _verify_png_artifact(
    art_path: Path,
    art_name: str,
    script_data: Dict[str, object],
    baselines_dir: Path,
    candidate_mode: bool,
) -> Tuple[bool, str]:
    rgb_img = None
    try:
        from PIL import Image  # type: ignore

        with Image.open(art_path) as raw_img:
            rgb_img = raw_img.convert("RGB")
        non_blank_ok, non_blank_msg = _check_rgb_non_blank(rgb_img)
        if not non_blank_ok:
            return False, f"{art_name}: BLANK/INVALID CAPTURE ({non_blank_msg})"
        sharp_ok, sharp_msg = _check_img_sharpness(rgb_img)
    except ImportError:
        non_blank_ok, non_blank_msg = check_png_non_blank(art_path)
        if not non_blank_ok:
            return False, f"{art_name}: BLANK/INVALID CAPTURE ({non_blank_msg})"
        sharp_ok, sharp_msg = True, "Pillow unavailable; sharpness check skipped"
    except Exception as exc:  # noqa: BLE001
        return False, f"{art_name}: BLANK/INVALID CAPTURE (Invalid PNG ({exc}))"

    if not sharp_ok:
        return False, f"{art_name}: {non_blank_msg}; {sharp_msg}"
    if str(script_data.get("kind", "")) == "Measure" or str(script_data.get("id", "")) == "PT-18":
        return True, f"{art_name}: {non_blank_msg}; {sharp_msg}; MOTION-PAIR (pairwise RMSE)"
    baseline = baselines_dir / art_name
    if not baseline.is_file():
        return True, f"{art_name}: {non_blank_msg}; {sharp_msg}; UNBASELINED (routed for Designer sign-off)"
    if rgb_img is not None:
        from PIL import Image  # type: ignore

        with Image.open(baseline) as base_raw:
            rmse_norm, status = _compute_rgb_rmse_normalized(rgb_img, base_raw.convert("RGB"))
        if rmse_norm is None:
            matched, msg = False, status
        else:
            matched = rmse_norm <= BASELINE_RMSE_LIMIT
            msg = f"RMSE={rmse_norm:.4f} ({rmse_norm * 100.0:.3f}%, limit <= {BASELINE_RMSE_LIMIT:.3f})"
    else:
        matched, msg = compare_capture_rmse(art_path, baseline)
    if candidate_mode:
        return True, f"{art_name}: {non_blank_msg}; {sharp_msg}; CANDIDATE (pending Designer/ArtReview sign-off; vs baseline {msg})"
    return matched, f"{art_name}: {non_blank_msg}; {sharp_msg}; {msg}"


def verify_evidence(
    script_data: Dict[str, object],
    captures_dir: Path,
    baselines_dir: Path,
    candidate_mode: bool = False,
) -> Tuple[bool, List[str]]:
    notes: List[str] = []
    ok = True
    evidence_list = script_data.get("evidence", [])
    if not isinstance(evidence_list, list):
        return False, ["Invalid evidence field"]

    for item in evidence_list:
        art_name = str(item)
        art_path = captures_dir / art_name
        if not art_path.is_file():
            ok = False
            notes.append(f"MISSING evidence: {art_name}")
            continue
        leaks = audit_artifact_privacy(art_path)
        if leaks:
            ok = False
            notes.append(f"PRIVACY LEAK in {art_name}: {leaks[0]}")
        if art_path.suffix.lower() == ".json":
            try:
                payload = json.loads(art_path.read_text(encoding="utf-8"))
                if payload.get("passed") is False:
                    ok = False
                    notes.append(f"ASSERT FAIL in {art_name}")
                for err in check_perf_budgets(payload, script_data) + check_focus_drift(script_data, payload, art_name):
                    ok = False
                    notes.append(err)
            except json.JSONDecodeError as exc:
                ok = False
                notes.append(f"INVALID JSON in {art_name}: {exc}")
        elif art_path.suffix.lower() == ".png":
            png_ok, png_msg = _verify_png_artifact(art_path, art_name, script_data, baselines_dir, candidate_mode)
            ok &= png_ok
            notes.append(png_msg)

    if str(script_data.get("id", "")) == "PT-18":
        pair_ok, pair_notes = verify_pt18_motion_pairs(captures_dir)
        ok &= pair_ok
        notes.extend(pair_notes)
    return ok, notes


def _compose_pt13_sheets(captures_dir: Path) -> None:
    """Assemble PT-13-settings-camera-controls.png and PT-13-states.png from captured UI slices."""
    try:
        from PIL import Image, ImageDraw  # type: ignore
    except ImportError:
        return

    tab_cam = captures_dir / "_PT-13-tab-camera.png"
    tab_ctrl = captures_dir / "_PT-13-tab-controls.png"
    if tab_cam.is_file() and tab_ctrl.is_file():
        with Image.open(tab_cam) as im_cam, Image.open(tab_ctrl) as im_ctrl:
            cam_rgb = im_cam.convert("RGB")
            ctrl_rgb = im_ctrl.convert("RGB")
            w, h = cam_rgb.size
            # Crop centered modal region (modal is ~740x600 centered in 1920x1080)
            cx0, cy0 = max(0, (w - 860) // 2), max(0, (h - 720) // 2)
            cx1, cy1 = min(w, cx0 + 860), min(h, cy0 + 720)
            crop_cam = cam_rgb.crop((cx0, cy0, cx1, cy1))
            crop_ctrl = ctrl_rgb.crop((cx0, cy0, cx1, cy1))
            sheet = Image.new("RGB", (1920, 1080), (22, 20, 18))
            pad_x = (1920 - crop_cam.width * 2) // 3
            pad_y = (1080 - crop_cam.height) // 2
            sheet.paste(crop_cam, (pad_x, pad_y))
            sheet.paste(crop_ctrl, (pad_x * 2 + crop_cam.width, pad_y))
            draw = ImageDraw.Draw(sheet)
            draw.text((pad_x, max(16, pad_y - 28)), "PT-13 Settings: Camera Tab (7 Immediate Camera Settings)", fill=(235, 224, 198))
            draw.text((pad_x * 2 + crop_cam.width, max(16, pad_y - 28)), "PT-13 Settings: Controls Reference (22 Keycap Rows)", fill=(235, 224, 198))
            sheet.save(captures_dir / "PT-13-settings-camera-controls.png")

    states = ("idle", "hover", "pressed", "selected", "disabled")
    disp_paths = [captures_dir / f"_PT-13-st-disp-{s}.png" for s in states]
    cam_paths = [captures_dir / f"_PT-13-st-cam-{s}.png" for s in states]
    if all(p.is_file() for p in disp_paths) and all(p.is_file() for p in cam_paths):
        sheet = Image.new("RGB", (1920, 1080), (24, 22, 20))
        draw = ImageDraw.Draw(sheet)
        col_w = 1920 // 5
        for idx, state in enumerate(states):
            with Image.open(disp_paths[idx]) as im_d, Image.open(cam_paths[idx]) as im_c:
                d_rgb = im_d.convert("RGB")
                c_rgb = im_c.convert("RGB")
                # Modal center in 1920x1080 + HUD top + Compass top-right + Cursors
                hud_crop = d_rgb.crop((520, 10, 1140, 82)).resize((col_w - 20, 48))
                modal_d = d_rgb.crop((540, 200, 1380, 850)).resize((col_w - 20, 310))
                modal_c = c_rgb.crop((540, 340, 1380, 740)).resize((col_w - 20, 170))
                comp_crop = d_rgb.crop((1765, 10, 1905, 136))
                sheet.paste(hud_crop, (idx * col_w + 10, 46))
                sheet.paste(modal_d, (idx * col_w + 10, 110))
                sheet.paste(modal_c, (idx * col_w + 10, 434))
                sheet.paste(comp_crop, (idx * col_w + (col_w - comp_crop.width) // 2, 618))
                draw.text((idx * col_w + 16, 16), f"STATE: {state.upper()}", fill=(235, 224, 198))
                draw.text((idx * col_w + 110, 756), f"Compass ({state})", fill=(210, 195, 165))
                if idx == 0:
                    cur_def = d_rgb.crop((895, 115, 1025, 215))
                    sheet.paste(cur_def, (40, 820))
                    draw.text((40, 796), "Cursor: Default", fill=(235, 224, 198))
                elif idx == 1:
                    cur_drag = d_rgb.crop((895, 115, 1025, 215))
                    sheet.paste(cur_drag, (col_w + 40, 820))
                    draw.text((col_w + 40, 796), "Cursor: CameraDrag", fill=(235, 224, 198))
        sheet.save(captures_dir / "PT-13-states.png")

    # Clean up temporary intermediate slice PNGs so captures_dir keeps only the 39 contracted PNGs
    for tmp in [tab_cam, tab_ctrl, *disp_paths, *cam_paths]:
        if tmp.is_file():
            tmp.unlink()


def run_single_playtest(
    exe_path: Path,
    script_path: Path,
    script_data: Dict[str, object],
    captures_dir: Path,
    baselines_dir: Path,
    candidate_mode: bool = False,
) -> Tuple[bool, str]:
    res = script_data.get("resolution", [1920, 1080])
    res_x = int(res[0]) if isinstance(res, list) and len(res) == 2 else 1920
    res_y = int(res[1]) if isinstance(res, list) and len(res) == 2 else 1080
    script_arg = _to_exe_script_arg(exe_path, script_path)
    packaged_captures_dir = _resolve_packaged_captures_dir(exe_path)

    evidence_items = script_data.get("evidence", []) if isinstance(script_data.get("evidence"), list) else []
    step_outputs: List[str] = []
    for step in (script_data.get("steps", []) if isinstance(script_data.get("steps"), list) else []):
        if not isinstance(step, dict) or not step.get("output"):
            continue
        if step.get("op") == "capture_screenshot":
            step_outputs.append(str(step["output"]))
        elif step.get("op") == "capture_motion_pair":
            base = Path(str(step["output"])).name
            if base.lower().endswith(".png"):
                base = base[:-4]
            step_outputs.extend([f"{base}-t0.png", f"{base}-t1.png"])
    unique_outputs = list(dict.fromkeys(str(item) for item in [*evidence_items, *step_outputs]))
    for item in unique_outputs:
        for d in (captures_dir, packaged_captures_dir):
            if d is not None:
                stale = d / item
                if stale.is_file():
                    stale.unlink()

    cmd = [
        str(exe_path),
        f"-PlaytestScript={script_arg}",
        "-ForceSeed=20260101",
        "-Windowed",
        f"-ResX={res_x}",
        f"-ResY={res_y}",
        "-nosound",
        "-unattended",
    ]
    if str(script_data.get("kind", "")) == "Capture":
        cmd.extend(["-usefixedtimestep", "-fps=30", "-Deterministic"])
    run_cwd = exe_path.parent if str(exe_path).lower().endswith(".exe") else REPO_ROOT
    proc = subprocess.run(
        cmd,
        cwd=run_cwd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if proc.returncode != 0:
        return False, f"Process exited with code {proc.returncode}"

    if packaged_captures_dir is not None and packaged_captures_dir.resolve() != captures_dir.resolve():
        for item in unique_outputs:
            src = packaged_captures_dir / item
            if src.is_file():
                shutil.copy2(src, captures_dir / item)

    if str(script_data.get("id", "")) == "PT-13":
        _compose_pt13_sheets(captures_dir)

    ok, notes = verify_evidence(script_data, captures_dir, baselines_dir, candidate_mode=candidate_mode)
    return ok, "; ".join(notes) if notes else "PASS"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run The Winds of Murim PT-01..PT-21 playtests.")
    parser.add_argument("--filter", default=None, help="Regex filter for playtest IDs (e.g. 'PT-03|PT-08')")
    parser.add_argument("--exe", default=None, help="Path to packaged Win64 Test/Development executable")
    parser.add_argument("--scripts-dir", type=Path, default=DEFAULT_SCRIPTS_DIR)
    parser.add_argument("--captures-dir", type=Path, default=DEFAULT_CAPTURES_DIR)
    parser.add_argument("--baselines-dir", type=Path, default=DEFAULT_BASELINES_DIR)
    parser.add_argument("--spec", type=Path, default=None, help="Optional technical spec path (e.g. docs/specs/v0.1.5-technical-spec.md)")
    parser.add_argument("--validate-only", action="store_true", help="Validate PT-* JSON scripts without running UE5")
    parser.add_argument(
        "--capture-only",
        "--candidate",
        dest="candidate",
        action="store_true",
        help="Run Assert/Measure checks and generate non-blank candidate captures without failing on superseded baselines.",
    )
    parser.add_argument(
        "--strict-baseline",
        action="store_true",
        help="Enforce <= 0.025 (2.5%) RMSE match against baselines-dir even before v0.1.5-art-review-v1.md exists.",
    )
    args = parser.parse_args(argv)

    try:
        scripts = discover_scripts(args.scripts_dir, args.filter)
    except re.error as exc:
        print(f"ERROR: Invalid --filter regex '{args.filter}': {exc}", file=sys.stderr)
        return 2
    if not scripts:
        print(f"ERROR: No playtest scripts found under {args.scripts_dir}", file=sys.stderr)
        return 2

    parsed_scripts: List[Tuple[Path, Dict[str, object]]] = []
    for sp in scripts:
        valid, data, msg = validate_script_schema(sp)
        if not valid:
            print(f"FAIL {sp.name}: {msg}", file=sys.stderr)
            return 1
        parsed_scripts.append((sp, data))

    if args.validate_only:
        print(f"PASS: Validated {len(parsed_scripts)} playtest script(s).")
        return 0

    exe_path = find_packaged_exe(args.exe)
    if exe_path is None:
        print("BLOCKED: Packaged executable not found. Pass --exe or set MURIM_TEST_EXE.", file=sys.stderr)
        return 2

    awaiting_signoff = not ART_REVIEW_V1_PATH.is_file()
    candidate_mode = (args.candidate or awaiting_signoff) and not args.strict_baseline

    args.captures_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    for sp, data in parsed_scripts:
        ok, detail = run_single_playtest(
            exe_path,
            sp,
            data,
            args.captures_dir,
            args.baselines_dir,
            candidate_mode=candidate_mode,
        )
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {sp.stem}: {detail}")
        if not ok:
            failures += 1

    if args.filter is None:
        missing_pngs = [name for name in EXPECTED_CAPTURE_PNGS if not (args.captures_dir / name).is_file()]
        if missing_pngs:
            print(f"[FAIL] Missing expected capture PNG(s): {', '.join(missing_pngs)}", file=sys.stderr)
            failures += 1
        else:
            try:
                disp_dir = args.captures_dir.relative_to(REPO_ROOT).as_posix()
            except ValueError:
                disp_dir = args.captures_dir.name
            print(f"[SUMMARY] Generated all {len(EXPECTED_CAPTURE_PNGS)}/{len(EXPECTED_CAPTURE_PNGS)} expected capture PNGs in {disp_dir}.")

    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
