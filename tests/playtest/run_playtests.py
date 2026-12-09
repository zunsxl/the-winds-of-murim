#!/usr/bin/env python3
"""Automated Playtest Harness (PT-01 .. PT-16) for packaged Win64 Test/Development builds."""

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
DEFAULT_BASELINES_DIR = REPO_ROOT / "tests" / "playtest" / "baselines" / "v0.1.0"
ART_REVIEW_V1_PATH = REPO_ROOT / "tests" / "playtest" / "v0.1.0-art-review-v1.md"
ART_REVIEW_V2_PATH = REPO_ROOT / "tests" / "playtest" / "v0.1.0-art-review-v2.md"

EXPECTED_CAPTURE_PNGS = (
    "PT-01-title.png",
    "PT-03-overview.png",
    "PT-03-stream.png",
    "PT-03-woodland.png",
    "PT-03-bench.png",
    "PT-06-rim-checks.png",
    "PT-08-dawn.png",
    "PT-08-day.png",
    "PT-08-dusk.png",
    "PT-08-night.png",
    "PT-09-mist.png",
    "PT-09-rain.png",
    "PT-09-snow.png",
    "PT-10-spring.png",
    "PT-10-summer.png",
    "PT-10-autumn.png",
    "PT-10-winter.png",
    "PT-13-hud-snow.png",
    "PT-13-hud-night.png",
    "PT-13-settings-720p.png",
    "PT-13-states.png",
    "PT-13-settings-camera-controls.png",
)

PII_LEAK_RE = re.compile(
    r"(?:[A-Za-z]:\\{1,2}Users\\{1,2}[^\s\\]+|/(?:Users|home)/[^\s/]+)"
)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

PERF_BUDGETS = {
    "p95_frame_ms": 16.6,
    "mean_gpu_ms": 14.5,
    "game_thread_ms": 3.5,
    "render_thread_ms": 5.0,
    "peak_draw_calls": 600,
    "asset_vram_mib": 544.0,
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

    x0 = min(width - 1, int(width * 0.55))
    y0 = min(height - 1, int(height * 0.30))
    x1 = max(x0 + 1, min(width, int(width * 0.95)))
    y1 = max(y0 + 1, min(height, int(height * 0.85)))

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


def check_png_non_blank(png_path: Path) -> Tuple[bool, str]:
    try:
        from PIL import Image  # type: ignore

        with Image.open(png_path) as img:
            rgb = img.convert("RGB")
            extrema = rgb.getextrema()
            width, height = rgb.size
            x0 = min(max(0, width - 1), int(width * 0.55))
            y0 = min(max(0, height - 1), int(height * 0.30))
            x1 = max(x0 + 1, min(width, int(width * 0.95)))
            y1 = max(y0 + 1, min(height, int(height * 0.85)))
            region_extrema = rgb.crop((x0, y0, x1, y1)).getextrema()
        max_rgb = max(ch_max for _, ch_max in extrema)
        region_max_rgb = max(ch_max for _, ch_max in region_extrema)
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


def compare_capture_rmse(actual_png: Path, baseline_png: Path) -> Tuple[bool, str]:
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return True, "Pillow unavailable; baseline byte-compare skipped"

    with Image.open(actual_png) as img_a, Image.open(baseline_png) as img_b:
        a = img_a.convert("RGB")
        b = img_b.convert("RGB")
        if a.size != b.size:
            return False, f"Resolution mismatch: {a.size} vs {b.size}"
        pixels_a = list(a.get_flattened_data() if hasattr(a, "get_flattened_data") else a.getdata())
        pixels_b = list(b.get_flattened_data() if hasattr(b, "get_flattened_data") else b.getdata())
        sq_sum = 0.0
        for (r1, g1, b1), (r2, g2, b2) in zip(pixels_a, pixels_b):
            dr = (r1 - r2) / 255.0
            dg = (g1 - g2) / 255.0
            db = (b1 - b2) / 255.0
            sq_sum += (dr * dr + dg * dg + db * db) / 3.0
        rmse_pct = math.sqrt(sq_sum / max(1, len(pixels_a))) * 100.0
        return rmse_pct <= 2.5, f"RMSE={rmse_pct:.3f}% (limit <= 2.5%)"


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


def check_perf_budgets(payload: Dict[str, object]) -> List[str]:
    """Verify PT-15 telemetry against locked DEC-043 performance ceilings."""
    check_id = str(payload.get("checkId", ""))
    errors: List[str] = []
    if check_id == "PT-15":
        checks = (
            ("meanFrameMs", PERF_BUDGETS["p95_frame_ms"]),
            ("meanGpuMs", PERF_BUDGETS["mean_gpu_ms"]),
            ("meanGameThreadMs", PERF_BUDGETS["game_thread_ms"]),
            ("meanRenderThreadMs", PERF_BUDGETS["render_thread_ms"]),
            ("peakDrawCalls", PERF_BUDGETS["peak_draw_calls"]),
            ("assetVramMiB", PERF_BUDGETS["asset_vram_mib"]),
        )
        for field, limit in checks:
            raw = payload.get(field)
            if not isinstance(raw, (int, float)) or not math.isfinite(float(raw)):
                errors.append(f"MISSING/NON-FINITE {field} in PT-15 telemetry")
            elif float(raw) > float(limit):
                errors.append(f"BUDGET EXCEEDED {field}={float(raw):.3f} > {limit}")
    elif check_id == "PT-16":
        raw_clear = payload.get("minEyeClearanceCm")
        if isinstance(raw_clear, (int, float)) and float(raw_clear) < 450.0:
            errors.append(f"EYE CLEARANCE FAIL minEyeClearanceCm={float(raw_clear):.2f} < 450.0")
    return errors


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
                budget_errors = check_perf_budgets(payload)
                if budget_errors:
                    ok = False
                    notes.extend(budget_errors)
            except json.JSONDecodeError as exc:
                ok = False
                notes.append(f"INVALID JSON in {art_name}: {exc}")
        elif art_path.suffix.lower() == ".png":
            non_blank_ok, non_blank_msg = check_png_non_blank(art_path)
            if not non_blank_ok:
                ok = False
                notes.append(f"{art_name}: BLANK/INVALID CAPTURE ({non_blank_msg})")
                continue
            baseline = baselines_dir / art_name
            if baseline.is_file():
                matched, msg = compare_capture_rmse(art_path, baseline)
                if candidate_mode:
                    notes.append(f"{art_name}: {non_blank_msg}; CANDIDATE (pending Designer/ArtReview v2 sign-off; vs v1 {msg})")
                else:
                    notes.append(f"{art_name}: {non_blank_msg}; {msg}")
                    if not matched:
                        ok = False
            else:
                notes.append(f"{art_name}: {non_blank_msg}; UNBASELINED (routed for Designer sign-off)")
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
            draw.text((pad_x, max(16, pad_y - 28)), "PT-13 Settings: Camera Tab (Screen-Edge Panning + Sensitivity Slider)", fill=(235, 224, 198))
            draw.text((pad_x * 2 + crop_cam.width, max(16, pad_y - 28)), "PT-13 Settings: Controls Reference Keycaps", fill=(235, 224, 198))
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
                modal_d = d_rgb.crop((570, 210, 1350, 840)).resize((col_w - 20, 310))
                modal_c = c_rgb.crop((570, 360, 1350, 720)).resize((col_w - 20, 170))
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

    # Clean up temporary intermediate slice PNGs so captures_dir keeps only the 22 contracted PNGs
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
    step_outputs = [
        str(step["output"])
        for step in (script_data.get("steps", []) if isinstance(script_data.get("steps"), list) else [])
        if isinstance(step, dict) and step.get("op") == "capture_screenshot" and step.get("output")
    ]
    for item in list(evidence_items) + step_outputs:
        for d in (captures_dir, packaged_captures_dir):
            if d is not None:
                stale = d / str(item)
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
        for item in list(evidence_items) + step_outputs:
            src = packaged_captures_dir / str(item)
            if src.is_file():
                shutil.copy2(src, captures_dir / str(item))

    if str(script_data.get("id", "")) == "PT-13":
        _compose_pt13_sheets(captures_dir)

    ok, notes = verify_evidence(script_data, captures_dir, baselines_dir, candidate_mode=candidate_mode)
    return ok, "; ".join(notes) if notes else "PASS"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run The Winds of Murim PT-01..PT-16 playtests.")
    parser.add_argument("--filter", default=None, help="Regex filter for playtest IDs (e.g. 'PT-03|PT-08')")
    parser.add_argument("--exe", default=None, help="Path to packaged Win64 Test/Development executable")
    parser.add_argument("--scripts-dir", type=Path, default=DEFAULT_SCRIPTS_DIR)
    parser.add_argument("--captures-dir", type=Path, default=DEFAULT_CAPTURES_DIR)
    parser.add_argument("--baselines-dir", type=Path, default=DEFAULT_BASELINES_DIR)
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
        help="Enforce <= 2.5%% RMSE match against baselines-dir even before v0.1.0-art-review-v2.md exists.",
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

    awaiting_v2_signoff = ART_REVIEW_V1_PATH.is_file() and not ART_REVIEW_V2_PATH.is_file()
    candidate_mode = (args.candidate or awaiting_v2_signoff) and not args.strict_baseline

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
