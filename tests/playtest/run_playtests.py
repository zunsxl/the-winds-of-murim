#!/usr/bin/env python3
"""Automated Playtest Harness (PT-01 .. PT-30) for packaged Win64 Test/Development builds."""

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
_PLAYTEST_DIR = str(Path(__file__).resolve().parent)
if _PLAYTEST_DIR not in sys.path:
    sys.path.insert(0, _PLAYTEST_DIR)
from evidence.validators import (  # noqa: E402
    DEC137_V0212_SCRIPT_IDS,
    DEC142_V0213_SCRIPT_IDS,
    DEC147_V0214_SCRIPT_IDS,
    DEC154_V0216_SCRIPT_IDS,
    DEFAULT_NEAR_PLANE_BLOCK_CM,
    PT30_PARITY_BOARDS,
    PT30_V0212_EXTRA_D2_VIEWS,
    PT30_V0213_EXTRA_D5_VIEWS,
    PT30_V0214_EXTRA_VIEWS,
    PT30_V0216_EXTRA_VIEWS,
    validate_pt29_effective_presets,
)

DEFAULT_SCRIPTS_DIR = REPO_ROOT / "tests" / "playtest" / "scripts"
DEFAULT_ROUTES_DIR = REPO_ROOT / "tests" / "playtest" / "routes"
DEFAULT_CAPTURES_DIR = REPO_ROOT / "Saved" / "PlaytestCaptures"
HISTORICAL_V020_BASELINES_DIR = REPO_ROOT / "tests" / "playtest" / "baselines" / "v0.2.0"


def _resolve_default_baselines_dir() -> Path:
    base_root = REPO_ROOT / "tests" / "playtest" / "baselines"
    preferred = base_root / "v0.2.2"
    if preferred.is_dir():
        return preferred
    if base_root.is_dir():
        cands = sorted(
            (p for p in base_root.iterdir() if p.is_dir() and re.match(r"^v\d+\.\d+\.\d+$", p.name)),
            key=lambda p: tuple(int(x) for x in p.name[1:].split(".")),
        )
        if cands:
            return cands[-1]
    return HISTORICAL_V020_BASELINES_DIR


DEFAULT_BASELINES_DIR = _resolve_default_baselines_dir()

LOW_HOST_SCRIPT_IDS = frozenset({"PT-03", "PT-15", "PT-29"})
SMOKE_SCRIPT_IDS = frozenset({"PT-15", "PT-30"})
FIXED_60HZ_CLIP_SCRIPT_IDS = frozenset({"PT-21", "PT-25", "PT-26"})

KNOWN_PLAYTEST_OPS = frozenset({
    "start_session",
    "return_to_title",
    "open_pause_menu",
    "close_pause_menu",
    "open_settings_modal",
    "toggle_hud",
    "quit_app",
    "force_clock",
    "force_weather",
    "advance_ticks",
    "pass_time",
    "toggle_pause",
    "set_camera_pose",
    "home_reset",
    "ui_set_graphics_preset",
    "set_camera_settings",
    "set_resolution",
    "ui_scroll_controls_end",
    "scroll_controls_end",
    "set_cursor_hidden",
    "inject_key",
    "inject_look",
    "inject_wheel",
    "interact_door",
    "return_home",
    "simulate_focus",
    "assert_state",
    "assert_ui",
    "assert_vfx_states",
    "assert_graphics_state",
    "ui_show_cursor_preview",
    "ui_set_control_preview_state",
    "ui_open_settings",
    "ui_open_pass_time",
    "ui_select_pass_time",
    "ui_select_settings_tab",
    "ui_set_base_flight_speed",
    "ui_set_invert_look_y",
    "ui_set_resolution",
    "ui_set_sensitivity",
    "ui_set_window_mode",
    "ui_click",
    "ui_close_settings",
    "wait_frames",
    "wait_seconds",
    "perf_window_begin",
    "begin_perf_window",
    "perf_window_end",
    "end_perf_window",
    "capture_ui_offscreen",
    "ui_capture_offscreen",
    "capture_screenshot",
    "capture_parity_board",
    "capture_motion_pair",
    "sample_telemetry",
    # v0.2.1 evidence protocol opcodes (§2.5)
    "follow_route",
    "probe_subject",
    "record_begin",
    "record_end",
    "sample_contact",
    "audit_coverage",
})

BASELINE_RMSE_LIMIT = 0.025
PT18_ACTIVE_MIN_RMSE = 0.0080
PT18_PAUSED_MAX_RMSE = 0.0060
PT18_PAUSED_ACTIVE_MAX_RATIO = 0.10
PT18_WATER_ACTIVE_MIN_RMSE = 0.0100
PT18_WATER_PAUSED_MAX_RMSE = 0.0060
PT18_FLAME_ACTIVE_MIN_RMSE = 0.0080
PT18_FLAME_PAUSED_MAX_RMSE = 0.0050
PT18_FOLIAGE_ACTIVE_MIN_RMSE = 0.0080
PT18_FOLIAGE_PAUSED_MAX_RMSE = 0.0050
PT18_GRASS_ACTIVE_MIN_RMSE = 0.0060
PT18_GRASS_PAUSED_MAX_RMSE = 0.0050
PT18_CROWN_ACTIVE_MIN_RMSE = 0.0060
PT18_CROWN_PAUSED_MAX_RMSE = 0.0050

VP13_NIGHT_BANK_WATER_MIN_DELTA = 0.035
VP13_SUMMER_RIDGE_GROVE_MIN_DELTA = 0.040
VP13_DEFAULT_CROPS: Dict[str, Dict[str, Tuple[float, float, float, float]]] = {
    "PT-08-dawn.png": {
        "near_bank": (0.12, 0.56, 0.44, 0.80),
        "rear_ridge": (0.18, 0.24, 0.82, 0.46),
    },
    "PT-09-mist.png": {
        "near_bank": (0.14, 0.55, 0.48, 0.80),
        "mid_grove": (0.35, 0.34, 0.72, 0.54),
    },
    "PT-13-hud-night.png": {
        "near_bank": (0.10, 0.56, 0.42, 0.82),
        "water": (0.48, 0.56, 0.82, 0.82),
    },
}

MAX_JSON_BYTES = 65536
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

# 54 v0.2.0 Capture PNG filenames enumerated in docs/specs/v0.2.0-technical-spec.md Test Plan
EXPECTED_CAPTURE_PNGS: Tuple[str, ...] = (
    "PT-01-title.png",
    "PT-03-d1-wharves.png",
    "PT-03-d2-canal.png",
    "PT-03-d3-guild.png",
    "PT-03-d4-teahouse.png",
    "PT-03-d5-terraces.png",
    "PT-03-d6-shrine.png",
    "PT-03-low-d1-wharves.png",
    "PT-03-low-d4-teahouse.png",
    "PT-05-door-targeted.png",
    "PT-05-door-open-interior.png",
    "PT-06-lantern-ward-vista.png",
    "PT-06-signal-tower-lookout.png",
    "PT-06-rooftop-skyline.png",
    "PT-08-dawn.png",
    "PT-08-day.png",
    "PT-08-dusk-lantern-street.png",
    "PT-08-night-lantern-street.png",
    "PT-08-night-harbor-beacon.png",
    "PT-08-night-interior-hearth.png",
    "PT-09-mist.png",
    "PT-09-rain.png",
    "PT-09-snow.png",
    "PT-10-spring.png",
    "PT-10-summer.png",
    "PT-10-autumn.png",
    "PT-10-winter.png",
    "PT-13-hud-day.png",
    "PT-13-hud-night.png",
    "PT-13-hud-snow.png",
    "PT-13-passtime-modal.png",
    "PT-13-settings-720p.png",
    "PT-13-settings-graphics-720p.png",
    "PT-13-settings-16x10.png",
    "PT-13-settings-ultrawide.png",
    "PT-13-states.png",
    "PT-17-lm-blackmarket.png",
    "PT-17-lm-warehouse.png",
    "PT-17-lm-guildhall.png",
    "PT-17-lm-customs.png",
    "PT-17-lm-teahouse.png",
    "PT-17-lm-martial.png",
    "PT-17-lm-shrine.png",
    "PT-17-mod-shop-tea.png",
    "PT-17-mod-study-bed.png",
    "PT-17-mod-kitchen-loft.png",
    "PT-18-active-t0.png",
    "PT-18-active-t1.png",
    "PT-18-paused-t0.png",
    "PT-18-paused-t1.png",
    "PT-18-resumed-t0.png",
    "PT-18-resumed-t1.png",
    "PT-19-rain-threshold-dry.png",
    "PT-19-snow-threshold-dry.png",
    "PT-30-parity-1B-forked-corner.png",
    "PT-30-parity-2A-freight-edge.png",
    "PT-30-parity-3A-round-openings.png",
    "PT-30-parity-4B-canvas-islands.png",
    "PT-30-parity-5B-side-counter.png",
    "PT-30-parity-6A-direct-reveal.png",
    "PT-30-parity-7A-crossing-garlands.png",
    "PT-30-parity-8A-eave-rain.png",
)

# 48 historical standard views matching tests/playtest/baselines/v0.2.0/MANIFEST.json (excluding PT-18 diagnostic and PT-30 Look-Lock boards)
HISTORICAL_V020_STANDARD_VIEWS: Tuple[str, ...] = tuple(
    name for name in EXPECTED_CAPTURE_PNGS if not name.startswith("PT-18-") and not name.startswith("PT-30-")
)

EXPECTED_PNG_DIMENSIONS: Dict[str, Tuple[int, int]] = {
    "PT-03-low-d1-wharves.png": (1920, 1080),
    "PT-03-low-d2-canal.png": (1920, 1080),
    "PT-03-low-d3-guild.png": (1920, 1080),
    "PT-03-low-d4-teahouse.png": (1920, 1080),
    "PT-03-low-d5-terraces.png": (1920, 1080),
    "PT-03-low-d6-shrine.png": (1920, 1080),
    "PT-13-settings-720p.png": (1280, 720),
    "PT-13-settings-graphics-720p.png": (1280, 720),
    "PT-13-settings-16x10.png": (1920, 1200),
    "PT-13-settings-ultrawide.png": (3440, 1440),
    "PT-13-states.png": (1920, 1080),
}
COMPOSED_CAPTURE_PNGS = {"PT-13-states.png"}
LOW_TIER_CAPTURE_PNGS = frozenset({
    "PT-03-low-d1-wharves.png",
    "PT-03-low-d2-canal.png",
    "PT-03-low-d3-guild.png",
    "PT-03-low-d4-teahouse.png",
    "PT-03-low-d5-terraces.png",
    "PT-03-low-d6-shrine.png",
})
RAIN_CAPTURE_PNGS = frozenset({
    "PT-09-rain.png",
    "PT-09-d2-water-stairs-rain.png",
    "PT-09-d3-env-guildwest-arcade-rain.png",
    "PT-09-d3-env-silver-arcade-rain.png",
    "PT-09-d5-cross-stairs-rain.png",
    "PT-09-d6-seacliff-rain.png",
    "PT-18-active-t0.png",
    "PT-18-active-t1.png",
    "PT-18-paused-t0.png",
    "PT-18-paused-t1.png",
    "PT-18-resumed-t0.png",
    "PT-18-resumed-t1.png",
    "PT-19-rain-threshold-dry.png",
    "PT-19-d2-boatshed-rain.png",
    "PT-19-d2-pavilion-rain.png",
    "PT-19-d3-arcade-104-rain.png",
    "PT-19-d3-arcade-109-rain.png",
    "PT-19-d5-cloister-079-rain.png",
    "PT-19-d5-cloister-083-rain.png",
})
SNOW_CAPTURE_PNGS = frozenset({
    "PT-09-snow.png",
    "PT-09-d2-pavilion-snow.png",
    "PT-09-d2-clad-slope-snow.png",
    "PT-09-d3-env-eastcliff-snow.png",
    "PT-09-d3-env-westbank-snow.png",
    "PT-09-d5-overlook-balustrade-snow.png",
    "PT-10-winter.png",
    "PT-13-hud-snow.png",
    "PT-19-snow-threshold-dry.png",
    "PT-19-d2-boatshed-snow.png",
    "PT-19-d2-pavilion-snow.png",
    "PT-19-d3-arcade-104-snow.png",
    "PT-19-d3-arcade-109-snow.png",
    "PT-19-d5-cloister-079-snow.png",
    "PT-19-d5-cloister-083-snow.png",
})
MIST_CAPTURE_PNGS = frozenset({"PT-09-mist.png"})

PII_LEAK_RE = re.compile(
    r"(?:[A-Za-z]:\\{1,2}Users\\{1,2}[^\s\\]+|/(?:Users|home)/[^\s/]+)"
)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

PERF_BUDGETS_BY_TIER = {
    "epic": {
        "width": 2560,
        "height": 1440,
        "p95_frame_ms": 16.6,
        "mean_gpu_ms": 15.1,
        "game_thread_ms": 4.0,
        "render_thread_ms": 5.5,
        "peak_draw_calls": 1400,
        "asset_vram_mib": 3584.0,
    },
    "low": {
        "width": 1920,
        "height": 1080,
        "p95_frame_ms": 16.6,
        "mean_gpu_ms": 15.1,
        "game_thread_ms": 4.0,
        "render_thread_ms": 5.5,
        "peak_draw_calls": 900,
        "asset_vram_mib": 1536.0,
    },
}
PERF_BUDGETS = PERF_BUDGETS_BY_TIER["epic"]

MIN_SHARPNESS_LAP_VAR = 45.0
MIN_SHARPNESS_LAP_ABS = 2.0
CAMERA_MOTION_OPS = {
    "inject_key",
    "inject_look",
    "inject_wheel",
    "interact_door",
    "return_home",
    "home_reset",
    "pass_time",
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


def _is_finite_number(val: object) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(float(val))


def _validate_normalized_roi_box(roi: object, label: str) -> Optional[str]:
    if not isinstance(roi, list) or len(roi) != 4:
        return f"{label} must be a 4-element [x0, y0, x1, y1] array"
    if not all(_is_finite_number(v) for v in roi):
        return f"{label} contains non-finite coordinate"
    x0, y0, x1, y1 = (float(v) for v in roi)
    if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
        return f"{label} invalid normalized bounds [{x0}, {y0}, {x1}, {y1}]"
    return None


def validate_pt18_roi_schema(data: Dict[str, object]) -> List[str]:
    errors: List[str] = []
    v020_keys = ("waterRoi", "flameRoi", "foliageRoi")
    legacy_keys = ("waterRoi", "grassRoi", "crownRoi")
    all_roi_keys = ("waterRoi", "flameRoi", "foliageRoi", "grassRoi", "crownRoi")
    if not any(k in data for k in all_roi_keys):
        return []
    if "flameRoi" in data or "foliageRoi" in data:
        required_keys = v020_keys
    else:
        required_keys = legacy_keys
    for key in required_keys:
        if key not in data:
            errors.append(f"PT-18 schema missing {key}")
    for key in all_roi_keys:
        if key in data:
            err = _validate_normalized_roi_box(data[key], key)
            if err:
                errors.append(err)
    if "waterFlowDir" in data:
        flow_dir = data["waterFlowDir"]
        if not isinstance(flow_dir, list) or len(flow_dir) != 2 or not all(_is_finite_number(v) for v in flow_dir):
            errors.append("PT-18 waterFlowDir must be a 2-element finite vector [dx, dy]")
        elif math.hypot(float(flow_dir[0]), float(flow_dir[1])) <= 1e-6:
            errors.append("PT-18 waterFlowDir must be non-zero")
    return errors


def validate_script_schema(script_path: Path) -> Tuple[bool, Dict[str, object], str]:
    if script_path.stat().st_size > MAX_JSON_BYTES:
        return False, {}, f"{script_path.name}: exceeds 64 KiB cap"
    try:
        data = json.loads(script_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, {}, f"{script_path.name}: invalid JSON ({exc})"

    if not isinstance(data, dict) or data.get("schemaVersion") != 1 or isinstance(data.get("schemaVersion"), bool):
        return False, {}, f"{script_path.name}: missing integer schemaVersion == 1"
    if not isinstance(data.get("id"), str) or not isinstance(data.get("steps"), list) or not data["steps"]:
        return False, {}, f"{script_path.name}: missing id or non-empty steps list"
    if not isinstance(data.get("evidence"), list) or not data["evidence"]:
        return False, {}, f"{script_path.name}: missing non-empty evidence list"

    for idx, step in enumerate(data["steps"]):
        if not isinstance(step, dict) or not isinstance(step.get("op"), str):
            return False, {}, f"{script_path.name}: step {idx} missing string op"
        if step["op"] not in KNOWN_PLAYTEST_OPS:
            return False, {}, f"{script_path.name}: unknown op '{step['op']}' at step {idx}"

    route_idx = data.get("routeIndex")
    if route_idx is not None:
        if not isinstance(route_idx, str) or ".." in Path(route_idx).parts:
            return False, {}, f"{script_path.name}: invalid routeIndex '{route_idx}'"
        rpath = (REPO_ROOT / route_idx).resolve()
        if not rpath.is_relative_to(REPO_ROOT.resolve()) or not rpath.is_file():
            return False, {}, f"{script_path.name}: missing or escaping routeIndex '{route_idx}'"
        if rpath.stat().st_size > MAX_JSON_BYTES:
            return False, {}, f"{script_path.name}: routeIndex exceeds 64 KiB"

    roi_errors = validate_pt18_roi_schema(data)
    if roi_errors:
        return False, {}, f"{script_path.name}: {'; '.join(roi_errors)}"
    return True, data, "ok"


def _compute_script_timeout_sec(script_data: Dict[str, object]) -> int:
    """Compute bounded job-specific timeout from script duration/frames instead of a fixed 300s cap."""
    steps = script_data.get("steps", [])
    est = 120.0
    if isinstance(steps, list):
        for st in steps:
            if not isinstance(st, dict):
                continue
            dur = st.get("durationSec")
            if isinstance(dur, (int, float)) and not isinstance(dur, bool):
                est += float(dur) * 2.5
            max_f = st.get("maxFrames")
            if isinstance(max_f, int) and not isinstance(max_f, bool):
                est += float(max_f) * 0.5
            est += 2.0
    return int(max(180.0, min(14400.0, est)))


def filter_scripts_for_tier_host(
    parsed_scripts: Sequence[Tuple[Path, Dict[str, object]]],
    tier_host: Optional[str],
) -> List[Tuple[Path, Dict[str, object]]]:
    """Filter discovered scripts for --tier-host epic|low execution."""
    if not tier_host or tier_host.lower() == "epic":
        return list(parsed_scripts)
    if tier_host.lower() == "low":
        return [
            (sp, data)
            for sp, data in parsed_scripts
            if str(data.get("id") or sp.stem) in LOW_HOST_SCRIPT_IDS
        ]
    raise ValueError(f"Unsupported --tier-host value: {tier_host!r}")


def select_smoke_scripts(
    parsed_scripts: Sequence[Tuple[Path, Dict[str, object]]],
    *,
    diff_base: Optional[str] = None,
    repo_root: Path = REPO_ROOT,
    include_heavy_clips: bool = False,
) -> List[Tuple[Path, Dict[str, object]]]:
    """Select fast PR/local smoke playtests: PT-15 + PT-30 + diff-scoped route/script hits (excluding 21h 60Hz clip scripts)."""
    selected_ids: set[str] = set(SMOKE_SCRIPT_IDS)
    changed_paths: List[str] = []
    if diff_base:
        try:
            proc = subprocess.run(
                ["git", "-C", str(repo_root), "diff", "--name-only", f"{diff_base}..HEAD"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if proc.returncode == 0:
                changed_paths = [ln.strip().replace("\\", "/") for ln in proc.stdout.splitlines() if ln.strip()]
        except Exception:
            changed_paths = []

    if changed_paths:
        changed_routes = {Path(p).stem.lower() for p in changed_paths if "tests/playtest/routes/" in p}
        for sp, data in parsed_scripts:
            sid = str(data.get("id") or sp.stem)
            if any(p.endswith(f"/{sp.name}") or p == sp.name for p in changed_paths):
                selected_ids.add(sid)
                continue
            blob = json.dumps(data).lower()
            if any(rname in blob for rname in changed_routes):
                selected_ids.add(sid)

    out: List[Tuple[Path, Dict[str, object]]] = []
    for sp, data in parsed_scripts:
        sid = str(data.get("id") or sp.stem)
        if not include_heavy_clips and sid in FIXED_60HZ_CLIP_SCRIPT_IDS:
            continue
        if sid in selected_ids:
            out.append((sp, data))
    return out


def run_local_perf_audit(
    captures_dir: Path,
    *,
    report_path: Optional[Path] = None,
    tier: str = "epic",
) -> Tuple[bool, List[str], Dict[str, object]]:
    """Run decoupled single-workstation PT-15 performance budget audit (no second remote host required)."""
    from evidence.validators import validate_local_workstation_perf_evidence  # local package import

    tier_norm = str(tier or "epic").strip().lower()
    cand_path = report_path or (captures_dir / f"PT-15-{tier_norm}-report.json")
    if not cand_path.is_file() and (captures_dir / "PT-15-report.json").is_file():
        cand_path = captures_dir / "PT-15-report.json"
    rep: Optional[Dict[str, object]] = None
    if cand_path.is_file():
        try:
            loaded = json.loads(cand_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                rep = loaded
        except (OSError, json.JSONDecodeError):
            rep = None

    ok, errs, summary = validate_local_workstation_perf_evidence(rep, tier=tier_norm)
    captures_dir.mkdir(parents=True, exist_ok=True)
    out_path = captures_dir / f"local-perf-audit-{tier_norm}.json"
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return ok, errs, summary


def _is_v0212_spec(spec_path: Optional[Path]) -> bool:
    if spec_path is None:
        return False
    return "v0.2.12" in spec_path.as_posix().lower()


def _is_v0213_spec(spec_path: Optional[Path]) -> bool:
    if spec_path is None:
        return False
    return "v0.2.13" in spec_path.as_posix().lower()


def _is_v0214_spec(spec_path: Optional[Path]) -> bool:
    if spec_path is None:
        return False
    return "v0.2.14" in spec_path.as_posix().lower()


def _is_v0216_spec(spec_path: Optional[Path]) -> bool:
    if spec_path is None:
        return False
    return "v0.2.16" in spec_path.as_posix().lower()


def run_join_evidence_audit(
    captures_dir: Path,
    epic_report_path: Optional[Path] = None,
    low_report_path: Optional[Path] = None,
    comparator_dir: Optional[Path] = None,
    spec_path: Optional[Path] = None,
) -> Tuple[bool, List[str], Dict[str, object]]:
    """Run offline --join-evidence dual-tier + coverage + PT-30/comparator audit."""
    from evidence.validators import join_dual_tier_evidence  # local package import

    def _load_opt_json(p: Path) -> Optional[Dict[str, object]]:
        if not p.is_file():
            return None
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    v0212_mode = _is_v0212_spec(spec_path)
    v0213_mode = _is_v0213_spec(spec_path)
    v0214_mode = _is_v0214_spec(spec_path)
    v0216_mode = _is_v0216_spec(spec_path)
    district_mode = v0212_mode or v0213_mode or v0214_mode or v0216_mode
    epic_rep = _load_opt_json(epic_report_path or (captures_dir / "PT-15-epic-report.json"))
    low_rep = _load_opt_json(low_report_path or (captures_dir / "PT-15-low-report.json"))
    comp_root = comparator_dir or (captures_dir / "comparator_v016")
    comp_manifest = _load_opt_json(comp_root / "comparator_manifest.json")

    cov_ledger_in = _load_opt_json(captures_dir / "coverage_records.json") or {}
    expected_keys = cov_ledger_in.get("expectedKeys", []) if isinstance(cov_ledger_in, dict) else []
    records = cov_ledger_in.get("records", []) if isinstance(cov_ledger_in, dict) else []

    required_scripts: Optional[Sequence[str]] = None
    expected_extra_views: Optional[Sequence[str]] = None
    policy_label = "DEC-137"
    if v0216_mode:
        required_scripts = DEC154_V0216_SCRIPT_IDS
        expected_extra_views = PT30_V0216_EXTRA_VIEWS
        policy_label = "DEC-154"
    elif v0214_mode:
        required_scripts = DEC147_V0214_SCRIPT_IDS
        expected_extra_views = PT30_V0214_EXTRA_VIEWS
        policy_label = "DEC-147"
    elif v0213_mode:
        required_scripts = DEC142_V0213_SCRIPT_IDS
        expected_extra_views = PT30_V0213_EXTRA_D5_VIEWS
        policy_label = "DEC-142"
    elif v0212_mode:
        required_scripts = DEC137_V0212_SCRIPT_IDS
        expected_extra_views = PT30_V0212_EXTRA_D2_VIEWS
        policy_label = "DEC-137"

    ok, errs, ledger = join_dual_tier_evidence(
        epic_rep,
        low_rep,
        expected_keys if isinstance(expected_keys, list) else [],
        records if isinstance(records, list) else [],
        comparator_manifest=comp_manifest,
        comparator_dir=comp_root,
        require_comparator_files=not district_mode,
        require_comparator=not district_mode,
        required_script_ids=required_scripts,
        pt30_captures_dir=captures_dir if district_mode else None,
        pt30_references_dir=(REPO_ROOT / "docs" / "references" / "v0.2.2") if district_mode else None,
        require_pt30_extra_views=district_mode,
        require_pt30_images=district_mode,
        expected_pt30_extra_views=expected_extra_views,
        coverage_policy_label=policy_label,
    )
    if v0216_mode:
        pt29_path = captures_dir / "PT-29-preset-parity.json"
        if pt29_path.is_file():
            pt29_doc = _load_opt_json(pt29_path)
            pt29_recs = pt29_doc.get("records", pt29_doc.get("presets", [])) if isinstance(pt29_doc, dict) else []
            pt29_errs = validate_pt29_effective_presets(pt29_recs if isinstance(pt29_recs, list) else [])
            if pt29_errs:
                errs = list(errs) + pt29_errs
                ledger["errors"] = errs
                ledger["errorCount"] = len(errs)
                ledger["status"] = "FAIL"
                ok = False
    captures_dir.mkdir(parents=True, exist_ok=True)
    out_path = captures_dir / "coverage.json"
    out_path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    return ok, errs, ledger


def audit_artifact_privacy(artifact_path: Path) -> List[str]:
    if not artifact_path.is_file() or artifact_path.suffix.lower() not in {".json", ".csv", ".log", ".txt"}:
        return []
    text = artifact_path.read_text(encoding="utf-8", errors="replace")
    return [m.group(0) for m in PII_LEAK_RE.finditer(text)]


def compute_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def read_png_ihdr_dimensions(png_path: Path) -> Tuple[int, int]:
    """Read (width, height) directly from the PNG IHDR chunk without loading full image pixels."""
    with png_path.open("rb") as fh:
        header = fh.read(33)
    if len(header) < 33 or not header.startswith(PNG_SIGNATURE):
        raise ValueError("Invalid PNG signature")
    length, chunk_type = struct.unpack(">I4s", header[8:16])
    if chunk_type != b"IHDR" or length != 13:
        raise ValueError("Invalid or missing IHDR chunk")
    width, height = struct.unpack(">II", header[16:24])
    if width <= 0 or height <= 0:
        raise ValueError(f"Non-positive IHDR dimensions {width}x{height}")
    return int(width), int(height)


def expected_dimensions_for_png(art_name: str, script_data: Optional[Dict[str, object]] = None) -> Tuple[int, int]:
    if art_name in EXPECTED_PNG_DIMENSIONS:
        return EXPECTED_PNG_DIMENSIONS[art_name]
    if isinstance(script_data, dict):
        res = script_data.get("resolution")
        if isinstance(res, list) and len(res) == 2 and all(_is_finite_number(v) for v in res):
            return int(res[0]), int(res[1])
    return 2560, 1440


def load_and_verify_baseline_manifest(
    baselines_dir: Path,
) -> Tuple[bool, Dict[str, Dict[str, object]], str]:
    """Load baselines/<version>/MANIFEST.json (<=64 KiB, schemaVersion==1) for strict SHA-256 verification."""
    manifest_path = baselines_dir / "MANIFEST.json"
    if not manifest_path.is_file():
        return False, {}, f"MISSING baseline MANIFEST.json in {baselines_dir.name}"
    raw = manifest_path.read_bytes()
    if len(raw) > MAX_JSON_BYTES:
        return False, {}, f"Baseline MANIFEST.json exceeds {MAX_JSON_BYTES} bytes"
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return False, {}, f"Invalid baseline MANIFEST.json ({exc})"

    if not isinstance(doc, dict) or doc.get("schemaVersion") != 1 or isinstance(doc.get("schemaVersion"), bool):
        return False, {}, "Baseline MANIFEST.json missing integer schemaVersion == 1"
    if not isinstance(doc.get("approvedCommitSha"), str) or not doc["approvedCommitSha"].strip():
        return False, {}, "Baseline MANIFEST.json missing approvedCommitSha"
    if not isinstance(doc.get("approvalDecisionId"), str) or not doc["approvalDecisionId"].strip():
        return False, {}, "Baseline MANIFEST.json missing approvalDecisionId"

    entries_raw = doc.get("entries") if "entries" in doc else doc.get("baselines")
    if not isinstance(entries_raw, list) or not entries_raw:
        return False, {}, "Baseline MANIFEST.json missing non-empty entries list"

    entries_map: Dict[str, Dict[str, object]] = {}
    for idx, item in enumerate(entries_raw):
        if not isinstance(item, dict):
            return False, {}, f"Baseline MANIFEST.json entry #{idx} must be an object"
        fname = item.get("filename")
        sha = item.get("sha256")
        w = item.get("width")
        h = item.get("height")
        if not isinstance(fname, str) or not fname or Path(fname).name != fname or ".." in fname:
            return False, {}, f"Baseline MANIFEST.json entry #{idx} invalid filename {fname!r}"
        if not isinstance(sha, str) or not _SHA256_RE.match(sha.lower()):
            return False, {}, f"Baseline MANIFEST.json entry {fname} invalid sha256"
        if not isinstance(w, int) or not isinstance(h, int) or isinstance(w, bool) or isinstance(h, bool) or w <= 0 or h <= 0:
            return False, {}, f"Baseline MANIFEST.json entry {fname} invalid width/height"
        entries_map[fname] = {
            "filename": fname,
            "width": w,
            "height": h,
            "sha256": sha.lower(),
            "composed": bool(item.get("composed", False)),
        }
    return True, entries_map, "ok"


def _sidecar_path_for_png(art_path: Path) -> Path:
    return art_path.with_suffix(".meta.json")


def verify_capture_meta_sidecar(
    art_path: Path,
    art_name: str,
    exp_w: int,
    exp_h: int,
    script_data: Dict[str, object],
) -> Tuple[bool, str]:
    meta_path = _sidecar_path_for_png(art_path)
    if not meta_path.is_file():
        return False, f"{art_name}: MISSING .meta.json sidecar ({meta_path.name})"
    leaks = audit_artifact_privacy(meta_path)
    if leaks:
        return False, f"{meta_path.name}: PRIVACY LEAK ({leaks[0]})"
    if meta_path.stat().st_size > MAX_JSON_BYTES:
        return False, f"{meta_path.name}: exceeds 64 KiB cap"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return False, f"{meta_path.name}: invalid JSON ({exc})"

    if not isinstance(meta, dict) or meta.get("schemaVersion") != 1:
        return False, f"{meta_path.name}: missing schemaVersion == 1"
    if meta.get("filename") != art_name:
        return False, f"{meta_path.name}: filename mismatch ({meta.get('filename')!r} != {art_name!r})"
    expected_id = str(script_data.get("id", ""))
    if expected_id and meta.get("checkId") != expected_id:
        return False, f"{meta_path.name}: checkId mismatch ({meta.get('checkId')!r} != {expected_id!r})"

    for w_key, h_key in (
        ("expectedWidth", "expectedHeight"),
        ("observedViewportWidth", "observedViewportHeight"),
        ("observedBackbufferWidth", "observedBackbufferHeight"),
    ):
        mw, mh = meta.get(w_key), meta.get(h_key)
        if not (_is_finite_number(mw) and _is_finite_number(mh)) or int(mw) != exp_w or int(mh) != exp_h:
            return False, f"{meta_path.name}: {w_key}/{h_key}={mw}x{mh} != {exp_w}x{exp_h}"

    for req_key in ("screenPercentageActual", "graphicsQualityPreset", "activeUpscalerRenderer", "cameraPose", "clock", "weather", "lensBlocked"):
        if req_key not in meta:
            return False, f"{meta_path.name}: missing {req_key}"

    if not isinstance(meta.get("lensBlocked"), bool):
        return False, f"{meta_path.name}: lensBlocked must be boolean, got {meta.get('lensBlocked')!r}"
    if meta.get("lensBlocked") is True:
        return False, f"{meta_path.name}: lensBlocked=true"
    near_hit = meta.get("nearPlaneHitDistanceCm")
    if near_hit is not None and (not _is_finite_number(near_hit) or float(near_hit) < DEFAULT_NEAR_PLANE_BLOCK_CM):
        return False, f"{meta_path.name}: nearPlaneHitDistanceCm={near_hit!r} < {DEFAULT_NEAR_PLANE_BLOCK_CM:.1f}"

    preset = meta.get("graphicsQualityPreset")
    eff_preset = meta.get("effectivePreset")
    if eff_preset is not None and eff_preset != preset:
        return False, f"{meta_path.name}: effectivePreset={eff_preset!r} != graphicsQualityPreset={preset!r}"
    if art_name in LOW_TIER_CAPTURE_PNGS:
        if preset != "Low":
            return False, f"{meta_path.name}: Low-tier capture expected graphicsQualityPreset='Low', got {preset!r}"
    elif script_data.get("resolution") == [2560, 1440]:
        if preset != "Epic":
            return False, f"{meta_path.name}: Epic sign-off capture expected graphicsQualityPreset='Epic', got {preset!r}"

    if meta.get("sheltered") is True and meta.get("wetSurfaceDetected") is True:
        return False, f"{meta_path.name}: sheltered surface reported wetSurfaceDetected=true"
    if meta.get("stretchedSlopeDetected") is True:
        return False, f"{meta_path.name}: stretchedSlopeDetected=true"

    weather = meta.get("weather") if isinstance(meta.get("weather"), dict) else {}
    if art_name in RAIN_CAPTURE_PNGS:
        if weather.get("state") != "Rain" or not _is_finite_number(weather.get("rain")) or float(weather.get("rain", 0.0)) < 0.5:
            return False, f"{meta_path.name}: expected active Rain weather (got {weather!r})"
    elif art_name in SNOW_CAPTURE_PNGS:
        if weather.get("state") != "Snow" or not _is_finite_number(weather.get("snow")) or float(weather.get("snow", 0.0)) < 0.5:
            return False, f"{meta_path.name}: expected active Snow weather (got {weather!r})"
    elif art_name in MIST_CAPTURE_PNGS:
        if weather.get("state") != "OvercastMist":
            return False, f"{meta_path.name}: expected OvercastMist weather (got {weather!r})"

    if art_name in COMPOSED_CAPTURE_PNGS:
        constituents = meta.get("constituents")
        if not meta.get("composed") or not isinstance(constituents, list) or not constituents:
            return False, f"{meta_path.name}: composed capture missing constituents provenance"
    return True, "meta ok"


def _is_shipping_exe_name(path: Path) -> bool:
    return path.name.lower().endswith("-shipping.exe")


def _resolve_non_shipping_exe(cand: Path) -> Optional[Path]:
    """Return a non-Shipping Test/Development executable, or None if Shipping-only/missing."""
    if not cand.is_file():
        return None
    if _is_shipping_exe_name(cand):
        return None
    # UE Win64 staged packages place a top-level bootstrapper `<Project>.exe` alongside
    # `<Project>/Binaries/Win64/<Project>[-Win64-Test|-Win64-Shipping].exe`. Launching the
    # bootstrapper in a Shipping-only staged build spawns `*-Shipping.exe` where
    # `#if !UE_BUILD_SHIPPING` strips `-PlaytestBatch` hooks and causes a hang.
    binaries_dir = cand.parent / cand.stem / "Binaries" / "Win64"
    if binaries_dir.is_dir():
        for target_name in (f"{cand.stem}-Win64-Test.exe", f"{cand.stem}.exe"):
            target = binaries_dir / target_name
            if target.is_file():
                return target
        return None
    return cand


def find_packaged_exe(explicit_exe: Optional[str]) -> Optional[Path]:
    if explicit_exe:
        return _resolve_non_shipping_exe(Path(explicit_exe))
    env_exe = os.environ.get("MURIM_TEST_EXE", "").strip()
    if env_exe:
        return _resolve_non_shipping_exe(Path(env_exe))
    staged_win = REPO_ROOT / "Saved" / "StagedBuilds" / "Windows"
    staged_bin = staged_win / "TheWindsOfMurim" / "Binaries" / "Win64"
    candidates: List[Path] = [
        staged_bin / "TheWindsOfMurim-Win64-Test.exe",
        staged_bin / "TheWindsOfMurim.exe",
        staged_win / "TheWindsOfMurim.exe",
    ]
    for cand in candidates:
        resolved = _resolve_non_shipping_exe(cand)
        if resolved is not None:
            return resolved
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


def _norm_crop_to_pixel_box(size: Tuple[int, int], norm_box: Sequence[float]) -> Tuple[int, int, int, int]:
    w, h = size
    x0 = max(0, min(w - 1, int(round(float(norm_box[0]) * w))))
    y0 = max(0, min(h - 1, int(round(float(norm_box[1]) * h))))
    x1 = max(x0 + 1, min(w, int(round(float(norm_box[2]) * w))))
    y1 = max(y0 + 1, min(h, int(round(float(norm_box[3]) * h))))
    return x0, y0, x1, y1


def _compute_rgb_rmse_normalized(rgb_a, rgb_b) -> Tuple[Optional[float], str]:
    from PIL import ImageChops  # type: ignore

    if rgb_a.size != rgb_b.size:
        return None, f"Resolution mismatch: {rgb_a.size} vs {rgb_b.size}"
    hist = ImageChops.difference(rgb_a, rgb_b).histogram()
    sum_sq_u8 = sum(count * ((idx & 0xFF) ** 2) for idx, count in enumerate(hist))
    pixel_count = max(1, rgb_a.width * rgb_a.height)
    rmse_norm = math.sqrt(sum_sq_u8 / (pixel_count * 3.0)) / 255.0
    return rmse_norm, "ok"


def _decode_png_rgb_stdlib(
    png_path: Path,
    norm_crop: Optional[Sequence[float]] = None,
) -> Tuple[Tuple[int, int], Tuple[int, int], List[bytes]]:
    """Decode an 8/16-bit PNG to 8-bit RGB scanlines using only the Python standard library."""
    width, height, bit_depth, color_type, _, palette, decompressed = _parse_png_chunks(png_path.read_bytes())
    samples_map = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if color_type not in samples_map or bit_depth not in {8, 16} or width <= 0 or height <= 0:
        raise ValueError(f"Unsupported PNG format (color_type={color_type}, bit_depth={bit_depth})")
    samples = samples_map[color_type]
    bytes_per_sample = bit_depth // 8
    bpp = samples * bytes_per_sample
    rows = _unfilter_png_scanlines(decompressed, height, bpp, width * bpp)
    if norm_crop is not None:
        x0, y0, x1, y1 = _norm_crop_to_pixel_box((width, height), norm_crop)
    else:
        x0, y0, x1, y1 = 0, 0, width, height
    rgb_rows: List[bytes] = []
    for row in rows[y0:y1]:
        if color_type == 2 and bit_depth == 8:
            rgb_rows.append(row[x0 * 3 : x1 * 3])
            continue
        out = bytearray((x1 - x0) * 3)
        pos = 0
        for x in range(x0, x1):
            base = x * bpp
            if color_type == 3:
                p_idx = row[base] * 3
                out[pos : pos + 3] = palette[p_idx : p_idx + 3] if p_idx + 2 < len(palette) else b"\x00\x00\x00"
            elif color_type in {0, 4}:
                g = row[base]
                out[pos] = g
                out[pos + 1] = g
                out[pos + 2] = g
            elif bit_depth == 8:
                out[pos] = row[base]
                out[pos + 1] = row[base + 1]
                out[pos + 2] = row[base + 2]
            else:
                out[pos] = row[base]
                out[pos + 1] = row[base + 2]
                out[pos + 2] = row[base + 4]
            pos += 3
        rgb_rows.append(bytes(out))
    return (width, height), (x1 - x0, y1 - y0), rgb_rows


def _fft_1d(vec: List[complex], inverse: bool = False) -> List[complex]:
    n = len(vec)
    out = list(vec)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            out[i], out[j] = out[j], out[i]
    length = 2
    sign = 2.0 * math.pi if inverse else -2.0 * math.pi
    while length <= n:
        half = length >> 1
        w_step = cmath.exp(complex(0.0, sign / length))
        for start in range(0, n, length):
            w = 1.0 + 0.0j
            for k in range(half):
                u = out[start + k]
                v = out[start + k + half] * w
                out[start + k] = u + v
                out[start + k + half] = u - v
                w *= w_step
        length <<= 1
    if inverse:
        inv_n = 1.0 / n
        return [c * inv_n for c in out]
    return out


def _fft_2d(grid: List[List[complex]], inverse: bool = False) -> List[List[complex]]:
    row_fft = [_fft_1d(row, inverse) for row in grid]
    h = len(row_fft)
    w = len(row_fft[0]) if h else 0
    cols = [_fft_1d([row_fft[y][x] for y in range(h)], inverse) for x in range(w)]
    return [[cols[x][y] for x in range(w)] for y in range(h)]


def _subpixel_parabolic(vec_prev: float, vec_curr: float, vec_next: float) -> float:
    denom = 2.0 * (vec_prev - 2.0 * vec_curr + vec_next)
    if abs(denom) <= 1e-12:
        return 0.0
    return float(max(-0.5, min(0.5, (vec_prev - vec_next) / denom)))


def _compute_phase_correlation_shift_stdlib(
    png_a: Path,
    png_b: Path,
    norm_crop: Optional[Sequence[float]] = None,
) -> Tuple[float, float]:
    full_a, (w, h), rows_a = _decode_png_rgb_stdlib(png_a, norm_crop)
    full_b, _, rows_b = _decode_png_rgb_stdlib(png_b, norm_crop)
    if full_a != full_b:
        raise ValueError(f"Resolution mismatch: {full_a} vs {full_b}")

    def _to_lum(rows: List[bytes]) -> List[List[float]]:
        inv = 1.0 / 255.0
        mat: List[List[float]] = []
        total = 0.0
        for row in rows:
            lrow = [
                (0.2126 * row[i] + 0.7152 * row[i + 1] + 0.0722 * row[i + 2]) * inv
                for i in range(0, w * 3, 3)
            ]
            total += sum(lrow)
            mat.append(lrow)
        mean = total / max(1, w * h)
        return [[v - mean for v in lrow] for lrow in mat]

    lum_a = _to_lum(rows_a)
    lum_b = _to_lum(rows_b)
    win_y = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (h - 1)) for i in range(h)] if h > 1 else [1.0]
    win_x = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (w - 1)) for i in range(w)] if w > 1 else [1.0]
    ph = 1 << max(0, h - 1).bit_length()
    pw = 1 << max(0, w - 1).bit_length()

    def _pad_windowed(lum: List[List[float]]) -> List[List[complex]]:
        pad = [[0.0j] * pw for _ in range(ph)]
        for y in range(h):
            wy = win_y[y]
            src = lum[y]
            dst = pad[y]
            for x in range(w):
                dst[x] = complex(src[x] * wy * win_x[x], 0.0)
        return pad

    fa = _fft_2d(_pad_windowed(lum_a), False)
    fb = _fft_2d(_pad_windowed(lum_b), False)
    norm_cross: List[List[complex]] = []
    for y in range(ph):
        row_a = fa[y]
        row_b = fb[y]
        nc_row: List[complex] = []
        for x in range(pw):
            cross = row_b[x] * row_a[x].conjugate()
            mag = abs(cross)
            nc_row.append(cross / mag if mag > 1e-12 else 0.0j)
        norm_cross.append(nc_row)

    corr_c = _fft_2d(norm_cross, True)
    corr = [[c.real for c in row] for row in corr_c]
    peak_y, peak_x, peak_val = 0, 0, corr[0][0]
    for y in range(ph):
        row = corr[y]
        for x in range(pw):
            if row[x] > peak_val:
                peak_val = row[x]
                peak_y, peak_x = y, x

    sub_y = _subpixel_parabolic(corr[(peak_y - 1) % ph][peak_x], corr[peak_y][peak_x], corr[(peak_y + 1) % ph][peak_x])
    sub_x = _subpixel_parabolic(corr[peak_y][(peak_x - 1) % pw], corr[peak_y][peak_x], corr[peak_y][(peak_x + 1) % pw])
    dx = float(peak_x if peak_x <= pw // 2 else peak_x - pw) + sub_x
    dy = float(peak_y if peak_y <= ph // 2 else peak_y - ph) + sub_y
    return dx, dy


def compute_png_rmse_normalized(
    png_a: Path,
    png_b: Path,
    norm_crop: Optional[Sequence[float]] = None,
) -> Tuple[Optional[float], str]:
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        try:
            full_a, (cw, ch), rows_a = _decode_png_rgb_stdlib(png_a, norm_crop)
            full_b, _, rows_b = _decode_png_rgb_stdlib(png_b, norm_crop)
        except Exception as exc:  # noqa: BLE001
            return None, f"Invalid PNG ({exc})"
        if full_a != full_b:
            return None, f"Resolution mismatch: {full_a} vs {full_b}"
        sum_sq_u8 = 0
        for row_a, row_b in zip(rows_a, rows_b):
            for ca, cb in zip(row_a, row_b):
                d = ca - cb
                sum_sq_u8 += d * d
        pixel_count = max(1, cw * ch)
        return math.sqrt(sum_sq_u8 / (pixel_count * 3.0)) / 255.0, "ok"

    with Image.open(png_a) as img_a, Image.open(png_b) as img_b:
        rgb_a = img_a.convert("RGB")
        rgb_b = img_b.convert("RGB")
        if rgb_a.size != rgb_b.size:
            return None, f"Resolution mismatch: {rgb_a.size} vs {rgb_b.size}"
        if norm_crop is not None:
            px_box = _norm_crop_to_pixel_box(rgb_a.size, norm_crop)
            rgb_a = rgb_a.crop(px_box)
            rgb_b = rgb_b.crop(px_box)
        return _compute_rgb_rmse_normalized(rgb_a, rgb_b)


def compute_phase_correlation_shift(
    png_a: Path,
    png_b: Path,
    norm_crop: Optional[Sequence[float]] = None,
) -> Tuple[float, float]:
    """Compute sub-pixel 2D FFT phase-correlation shift (dx, dy) from image A to image B."""
    try:
        from PIL import Image  # type: ignore
        import numpy as np  # type: ignore
    except ImportError:
        return _compute_phase_correlation_shift_stdlib(png_a, png_b, norm_crop)

    with Image.open(png_a) as im_a, Image.open(png_b) as im_b:
        rgb_a = im_a.convert("RGB")
        rgb_b = im_b.convert("RGB")
        if rgb_a.size != rgb_b.size:
            raise ValueError(f"Resolution mismatch: {rgb_a.size} vs {rgb_b.size}")
        if norm_crop is not None:
            box = _norm_crop_to_pixel_box(rgb_a.size, norm_crop)
            rgb_a = rgb_a.crop(box)
            rgb_b = rgb_b.crop(box)
        arr_a = np.asarray(rgb_a, dtype=np.float64)
        arr_b = np.asarray(rgb_b, dtype=np.float64)

    lum_a = (0.2126 * arr_a[..., 0] + 0.7152 * arr_a[..., 1] + 0.0722 * arr_a[..., 2]) / 255.0
    lum_b = (0.2126 * arr_b[..., 0] + 0.7152 * arr_b[..., 1] + 0.0722 * arr_b[..., 2]) / 255.0
    lum_a = lum_a - np.mean(lum_a)
    lum_b = lum_b - np.mean(lum_b)

    h, w = lum_a.shape
    win = np.outer(np.hanning(h), np.hanning(w))
    fa = np.fft.rfft2(lum_a * win)
    fb = np.fft.rfft2(lum_b * win)
    # Cross-power spectrum where positive shift moves features from A(x,y) to B(x+dx, y+dy)
    cross = fb * np.conj(fa)
    mag = np.abs(cross)
    norm_cross = np.where(mag > 1e-12, cross / mag, 0.0)
    corr = np.fft.irfft2(norm_cross, s=(h, w))

    peak_y, peak_x = np.unravel_index(np.argmax(corr), corr.shape)
    sub_y = _subpixel_parabolic(corr[(peak_y - 1) % h, peak_x], corr[peak_y, peak_x], corr[(peak_y + 1) % h, peak_x])
    sub_x = _subpixel_parabolic(corr[peak_y, (peak_x - 1) % w], corr[peak_y, peak_x], corr[peak_y, (peak_x + 1) % w])

    dx = float(peak_x if peak_x <= w // 2 else peak_x - w) + sub_x
    dy = float(peak_y if peak_y <= h // 2 else peak_y - h) + sub_y
    return dx, dy


def compute_crop_luminance_and_contrast(png_path: Path, norm_box: Sequence[float]) -> Tuple[float, float]:
    """Compute Rec.709 mean luminance and Michelson contrast on a normalized sky/HUD-excluded crop."""
    try:
        from PIL import Image  # type: ignore
        import numpy as np  # type: ignore
    except ImportError:
        _, (cw, ch), rows = _decode_png_rgb_stdlib(png_path, norm_box)
        inv = 1.0 / 255.0
        total = 0.0
        l_min = 1.0
        l_max = 0.0
        for row in rows:
            for i in range(0, cw * 3, 3):
                val = (0.2126 * row[i] + 0.7152 * row[i + 1] + 0.0722 * row[i + 2]) * inv
                total += val
                if val < l_min:
                    l_min = val
                if val > l_max:
                    l_max = val
        count = max(1, cw * ch)
        mean_lum = total / count
        michelson = (l_max - l_min) / max(1e-6, l_max + l_min)
        return mean_lum, michelson

    with Image.open(png_path) as im:
        rgb = im.convert("RGB")
        box = _norm_crop_to_pixel_box(rgb.size, norm_box)
        arr = np.asarray(rgb.crop(box), dtype=np.float64) / 255.0
    lum = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
    mean_lum = float(np.mean(lum))
    l_max = float(np.max(lum))
    l_min = float(np.min(lum))
    michelson = (l_max - l_min) / max(1e-6, l_max + l_min)
    return mean_lum, michelson


def verify_vp13_crop_luminance(
    captures_dir: Path,
    crop_overrides: Optional[Dict[str, Dict[str, Tuple[float, float, float, float]]]] = None,
) -> Tuple[bool, List[str]]:
    """Verify V-P1-3 sky/HUD-excluded near-bank, mid-grove, and rear-ridge luminance separation."""
    crops_table = crop_overrides or VP13_DEFAULT_CROPS
    ok = True
    notes: List[str] = []

    for png_name, regions in crops_table.items():
        png_path = captures_dir / png_name
        if not png_path.is_file():
            continue
        metrics: Dict[str, Tuple[float, float]] = {}
        for region_name, box in regions.items():
            mean_l, michelson = compute_crop_luminance_and_contrast(png_path, box)
            metrics[region_name] = (mean_l, michelson)
            notes.append(f"V-P1-3 {png_name} [{region_name}]: L={mean_l:.4f}, C={michelson:.4f}")

        if png_name == "PT-13-hud-night.png" and "near_bank" in metrics and "water" in metrics:
            delta = abs(metrics["near_bank"][0] - metrics["water"][0])
            if delta < VP13_NIGHT_BANK_WATER_MIN_DELTA:
                ok = False
                notes.append(
                    f"V-P1-3 FAIL {png_name}: |L_bank - L_water|={delta:.4f} < {VP13_NIGHT_BANK_WATER_MIN_DELTA:.3f}"
                )
        elif png_name == "PT-21-summer-midday-vista.png" and "rear_ridge" in metrics and "mid_grove" in metrics:
            delta = abs(metrics["rear_ridge"][0] - metrics["mid_grove"][0])
            if delta < VP13_SUMMER_RIDGE_GROVE_MIN_DELTA:
                ok = False
                notes.append(
                    f"V-P1-3 FAIL {png_name}: |L_ridge - L_grove|={delta:.4f} < {VP13_SUMMER_RIDGE_GROVE_MIN_DELTA:.3f}"
                )
    return ok, notes


def _check_img_sharpness(img) -> Tuple[bool, str]:
    from PIL import ImageFilter  # type: ignore

    gray = img.convert("L")
    w, h = gray.size
    crop = gray.crop((int(w * 0.10), int(h * 0.10), max(int(w * 0.10) + 1, int(w * 0.90)), max(int(h * 0.10) + 1, int(h * 0.90))))
    pos_img = crop.filter(ImageFilter.Kernel((3, 3), [0, -1, 0, -1, 4, -1, 0, -1, 0], scale=4, offset=0))
    neg_img = crop.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=4, offset=0))
    if crop.width > 2 and crop.height > 2:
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
    """Validate ghost camera coordinates against Shuangjin bounds and prior static set_camera_pose steps."""
    if not any(k in payload for k in ("posXCm", "posYCm", "posZCm", "pitchDeg", "focusXCm", "focusYCm")):
        return []
    errors: List[str] = []
    if "posXCm" in payload or "posYCm" in payload:
        for axis, lo, hi in (
            ("posXCm", -25500.0, 23500.0),
            ("posYCm", -28000.0, 28000.0),
            ("posZCm", 95.0, 16000.0),
        ):
            if axis in payload:
                val = payload.get(axis)
                if not _is_finite_number(val):
                    errors.append(f"NON-FINITE {axis}={val!r}")
                elif not (lo - 5.0 <= float(val) <= hi + 5.0):
                    errors.append(f"CAMERA OUT OF BOUNDS {axis}={float(val):.1f}")
        if "pitchDeg" in payload:
            pitch = payload.get("pitchDeg")
            if not _is_finite_number(pitch):
                errors.append(f"NON-FINITE pitchDeg={pitch!r}")
            elif not (-85.1 <= float(pitch) <= 85.1):
                errors.append(f"CAMERA PITCH OUT OF BOUNDS pitchDeg={float(pitch):.2f}")

    last_pose = _find_static_camera_pose(script_data, art_name)
    if not last_pose:
        return errors
    for key, pkey, tol in (("posXCm", "x", 2.0), ("posYCm", "y", 2.0), ("posZCm", "z", 2.0)):
        if _is_finite_number(payload.get(key)) and _is_finite_number(last_pose.get(pkey)):
            delta = abs(float(payload[key]) - float(last_pose[pkey]))
            if delta > tol:
                errors.append(f"CAMERA DRIFT {key}={float(payload[key]):.2f} vs set_camera_pose.{pkey}={float(last_pose[pkey]):.2f}")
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


def verify_pt18_motion_pairs(
    captures_dir: Path,
    script_data: Optional[Dict[str, object]] = None,
) -> Tuple[bool, List[str]]:
    """Verify PT-18 full-frame, regional ROI RMSE, pause ratio, and downstream water flow."""
    pair_specs: List[Tuple[str, str, Optional[float], Optional[float], bool]] = [
        ("PT-18-active-t0.png", "PT-18-active-t1.png", PT18_ACTIVE_MIN_RMSE, None, True),
        ("PT-18-paused-t0.png", "PT-18-paused-t1.png", None, PT18_PAUSED_MAX_RMSE, True),
        ("PT-18-resumed-t0.png", "PT-18-resumed-t1.png", PT18_ACTIVE_MIN_RMSE, None, False),
    ]
    roi_defs: Tuple[Tuple[str, float, float], ...] = (
        ("waterRoi", PT18_WATER_ACTIVE_MIN_RMSE, PT18_WATER_PAUSED_MAX_RMSE),
        ("flameRoi", PT18_FLAME_ACTIVE_MIN_RMSE, PT18_FLAME_PAUSED_MAX_RMSE),
        ("foliageRoi", PT18_FOLIAGE_ACTIVE_MIN_RMSE, PT18_FOLIAGE_PAUSED_MAX_RMSE),
        ("grassRoi", PT18_GRASS_ACTIVE_MIN_RMSE, PT18_GRASS_PAUSED_MAX_RMSE),
        ("crownRoi", PT18_CROWN_ACTIVE_MIN_RMSE, PT18_CROWN_PAUSED_MAX_RMSE),
    )

    ok = True
    notes: List[str] = []
    active_rmse: Optional[float] = None
    paused_rmse: Optional[float] = None

    has_rois = isinstance(script_data, dict) and any(k in script_data for k, _, _ in roi_defs)
    if isinstance(script_data, dict) and has_rois:
        schema_errs = validate_pt18_roi_schema(script_data)
        if schema_errs:
            ok = False
            notes.extend(schema_errs)

    flow_dir = [1.0, 0.0]
    if isinstance(script_data, dict) and isinstance(script_data.get("waterFlowDir"), list) and len(script_data["waterFlowDir"]) == 2:
        flow_dir = [float(script_data["waterFlowDir"][0]), float(script_data["waterFlowDir"][1])]
    flow_mag = math.hypot(flow_dir[0], flow_dir[1])
    flow_unit = (flow_dir[0] / flow_mag, flow_dir[1] / flow_mag) if flow_mag > 1e-6 else (1.0, 0.0)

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
        is_paused = name_a == "PT-18-paused-t0.png"
        if name_a == "PT-18-active-t0.png":
            active_rmse = rmse_norm
        elif is_paused:
            paused_rmse = rmse_norm
        pair_ok = (min_rmse is None or rmse_norm >= min_rmse) and (max_rmse is None or rmse_norm <= max_rmse)
        if not pair_ok:
            ok = False
        bound_desc = f">= {min_rmse:.4f}" if min_rmse is not None else f"<= {max_rmse:.4f}"
        notes.append(f"{name_a} vs {name_b}: RMSE={rmse_norm:.4f} (expected {bound_desc})")

        if has_rois and isinstance(script_data, dict):
            for roi_key, roi_act_min, roi_pause_max in roi_defs:
                roi_box = script_data.get(roi_key)
                if not isinstance(roi_box, list) or len(roi_box) != 4:
                    continue
                roi_rmse, roi_status = compute_png_rmse_normalized(path_a, path_b, norm_crop=roi_box)
                if roi_rmse is None:
                    ok = False
                    notes.append(f"PT-18 {roi_key} ({name_a}): {roi_status}")
                    continue
                roi_ok = (roi_rmse <= roi_pause_max) if is_paused else (roi_rmse >= roi_act_min)
                if not roi_ok:
                    ok = False
                roi_bound = f"<= {roi_pause_max:.4f}" if is_paused else f">= {roi_act_min:.4f}"
                notes.append(f"PT-18 {roi_key} ({name_a}): RMSE={roi_rmse:.4f} (expected {roi_bound})")

            if name_a == "PT-18-active-t0.png" and isinstance(script_data.get("waterRoi"), list):
                try:
                    dx, dy = compute_phase_correlation_shift(path_a, path_b, norm_crop=script_data["waterRoi"])
                    proj = dx * flow_unit[0] + dy * flow_unit[1]
                    if proj <= 0.0:
                        ok = False
                    notes.append(f"PT-18 waterRoi phase shift=({dx:.2f}, {dy:.2f}) downstream_proj={proj:.2f} px (expected > 0.0)")
                except Exception as exc:  # noqa: BLE001
                    ok = False
                    notes.append(f"PT-18 waterRoi phase correlation failed: {exc}")

    if active_rmse is not None and paused_rmse is not None:
        if active_rmse <= 0.0:
            ok = False
            notes.append(
                f"PT-18 pause/active ratio invalid (active_rmse={active_rmse:.4f}, paused_rmse={paused_rmse:.4f})"
            )
        else:
            ratio = paused_rmse / active_rmse
            if ratio > PT18_PAUSED_ACTIVE_MAX_RATIO:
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


def _resolve_pt15_tier_key(target_obj: Dict[str, object], label: str) -> str:
    raw_tier = str(target_obj.get("tier") or "").strip().lower()
    if raw_tier in PERF_BUDGETS_BY_TIER:
        return raw_tier
    if "low" in label.lower() or target_obj.get("graphicsQualityPreset") == 0:
        return "low"
    return "epic"


def _check_pt15_window_metrics(
    target_obj: Dict[str, object],
    budgets: Dict[str, object],
    label: str,
    errors: List[str],
) -> None:
    tier_key = _resolve_pt15_tier_key(target_obj, label)
    tier_defaults = PERF_BUDGETS_BY_TIER[tier_key]
    tier_budgets_raw = budgets.get(tier_key)
    tier_budgets = tier_budgets_raw if isinstance(tier_budgets_raw, dict) else budgets

    ceiling_checks = (
        ("p95FrameMs", tier_budgets.get("p95FrameMs", tier_defaults["p95_frame_ms"])),
        ("meanGpuMs", tier_budgets.get("meanGpuMs", tier_defaults["mean_gpu_ms"])),
        ("meanGameThreadMs", tier_budgets.get("meanGameThreadMs", tier_defaults["game_thread_ms"])),
        ("meanRenderThreadMs", tier_budgets.get("meanRenderThreadMs", tier_defaults["render_thread_ms"])),
        ("peakDrawCalls", tier_budgets.get("peakDrawCalls", tier_defaults["peak_draw_calls"])),
        ("assetVramMiB", tier_budgets.get("assetVramMiB", tier_defaults["asset_vram_mib"])),
    )
    for field, limit in ceiling_checks:
        raw = target_obj.get(field)
        if not _is_finite_number(raw):
            errors.append(f"MISSING/NON-FINITE {field} in {label} telemetry")
        elif float(raw) > float(limit):
            errors.append(f"BUDGET EXCEEDED {label} {field}={float(raw):.3f} > {limit}")

    for positive_field in ("meanGpuMs", "p95FrameMs", "peakDrawCalls", "assetVramMiB", "peakTextureVramMiB"):
        raw = target_obj.get(positive_field)
        if not _is_finite_number(raw):
            errors.append(f"MISSING/NON-FINITE {positive_field} in {label} telemetry")
        elif float(raw) <= 0.0:
            errors.append(f"INVALID ZERO TELEMETRY {label} {positive_field}={float(raw):.3f} <= 0.0")

    for count_field in ("validFrameSampleCount", "validGpuSampleCount"):
        raw_count = target_obj.get(count_field)
        if not _is_finite_number(raw_count):
            errors.append(f"MISSING/NON-FINITE {count_field} in {label} telemetry")
        elif int(raw_count) < 60:
            errors.append(f"INSUFFICIENT SAMPLES {label} {count_field}={int(raw_count)} < 60")

    exp_w = int(tier_budgets.get("width", tier_defaults["width"]))
    exp_h = int(tier_budgets.get("height", tier_defaults["height"]))
    bb_w = target_obj.get("backbufferWidth")
    bb_h = target_obj.get("backbufferHeight")
    if not (_is_finite_number(bb_w) and _is_finite_number(bb_h)) or int(bb_w) != exp_w or int(bb_h) != exp_h:
        errors.append(f"INVALID BACKBUFFER {label} {bb_w}x{bb_h} != {exp_w}x{exp_h}")

    pct = target_obj.get("screenPercentageActual")
    if not _is_finite_number(pct) or abs(float(pct) - 100.0) > 0.5:
        errors.append(f"INVALID SCREEN_PERCENTAGE {label} screenPercentageActual={pct} != 100.0+-0.5")


def check_perf_budgets(payload: Dict[str, object], script_data: Optional[Dict[str, object]] = None) -> List[str]:
    """Verify PT-14/PT-15/PT-16 telemetry against locked budgets and validity gates."""
    check_id = str(payload.get("checkId", ""))
    errors: List[str] = []
    if check_id == "PT-15":
        budgets = (
            script_data.get("budgets")
            if isinstance(script_data, dict) and isinstance(script_data.get("budgets"), dict)
            else {}
        )
        _check_pt15_window_metrics(payload, budgets, "PT-15", errors)
        windows = payload.get("windows")
        if isinstance(windows, list) and windows:
            for idx, win in enumerate(windows):
                if isinstance(win, dict):
                    win_name = str(win.get("name") or f"window[{idx}]")
                    _check_pt15_window_metrics(win, budgets, f"PT-15[{win_name}]", errors)
    elif check_id == "PT-14":
        ticks = payload.get("totalTicks")
        if _is_finite_number(ticks) and float(ticks) < 0.0:
            errors.append(f"NEGATIVE CLOCK TICKS in PT-14: {ticks}")
    elif check_id == "PT-16":
        pos_z = payload.get("posZCm")
        if not _is_finite_number(pos_z):
            errors.append("MISSING/NON-FINITE posZCm in PT-16 telemetry")
        elif float(pos_z) < 95.0:
            errors.append(f"WATER CLEARANCE FAIL posZCm={float(pos_z):.2f} < 95.0")
    return errors


def _verify_png_artifact(
    art_path: Path,
    art_name: str,
    script_data: Dict[str, object],
    baselines_dir: Path,
    candidate_mode: bool,
    strict_baseline: bool = False,
    manifest_entries: Optional[Dict[str, Dict[str, object]]] = None,
) -> Tuple[bool, str]:
    exp_w, exp_h = expected_dimensions_for_png(art_name, script_data)
    try:
        actual_w, actual_h = read_png_ihdr_dimensions(art_path)
    except Exception as exc:  # noqa: BLE001
        return False, f"{art_name}: INVALID PNG IHDR ({exc})"
    if (actual_w, actual_h) != (exp_w, exp_h):
        return (
            False,
            f"{art_name}: IHDR RESOLUTION MISMATCH {actual_w}x{actual_h} != expected {exp_w}x{exp_h} (0px tolerance)",
        )

    meta_ok, meta_msg = verify_capture_meta_sidecar(art_path, art_name, exp_w, exp_h, script_data)
    if not meta_ok:
        return False, meta_msg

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
        return True, f"{art_name}: {actual_w}x{actual_h}; {non_blank_msg}; {sharp_msg}; MOTION-PAIR (pairwise RMSE)"

    baseline = baselines_dir / art_name
    if not baseline.is_file():
        if candidate_mode and not strict_baseline:
            return True, f"{art_name}: {actual_w}x{actual_h}; {non_blank_msg}; {sharp_msg}; UNBASELINED (--candidate pending sign-off)"
        mode_tag = " under --strict-baseline" if strict_baseline else ""
        return False, f"{art_name}: MISSING BASELINE{mode_tag}"

    if strict_baseline:
        if manifest_entries is None or art_name not in manifest_entries:
            return False, f"{art_name}: MISSING MANIFEST.json entry under --strict-baseline"
        entry = manifest_entries[art_name]
        base_sha = compute_sha256(baseline)
        if base_sha != entry["sha256"]:
            return False, f"{art_name}: BASELINE SHA-256 MISMATCH against MANIFEST.json"
        base_w, base_h = read_png_ihdr_dimensions(baseline)
        if (base_w, base_h) != (entry["width"], entry["height"]):
            return False, f"{art_name}: BASELINE IHDR {base_w}x{base_h} != MANIFEST {entry['width']}x{entry['height']}"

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
    if candidate_mode and not strict_baseline:
        return True, f"{art_name}: {actual_w}x{actual_h}; {non_blank_msg}; {sharp_msg}; CANDIDATE (pending sign-off; vs baseline {msg})"
    return matched, f"{art_name}: {actual_w}x{actual_h}; {non_blank_msg}; {sharp_msg}; {msg}"


def verify_evidence(
    script_data: Dict[str, object],
    captures_dir: Path,
    baselines_dir: Path,
    candidate_mode: bool = False,
    strict_baseline: bool = False,
    manifest_entries: Optional[Dict[str, Dict[str, object]]] = None,
) -> Tuple[bool, List[str]]:
    notes: List[str] = []
    ok = True
    evidence_list = script_data.get("evidence", [])
    if not isinstance(evidence_list, list):
        return False, ["Invalid evidence field"]

    if strict_baseline and manifest_entries is None and str(script_data.get("kind", "")) == "Capture":
        man_ok, loaded_entries, man_msg = load_and_verify_baseline_manifest(baselines_dir)
        if not man_ok:
            return False, [man_msg]
        manifest_entries = loaded_entries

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
            png_ok, png_msg = _verify_png_artifact(
                art_path,
                art_name,
                script_data,
                baselines_dir,
                candidate_mode=candidate_mode,
                strict_baseline=strict_baseline,
                manifest_entries=manifest_entries,
            )
            ok &= png_ok
            notes.append(png_msg)

    if str(script_data.get("id", "")) == "PT-18":
        pair_ok, pair_notes = verify_pt18_motion_pairs(captures_dir, script_data=script_data)
        ok &= pair_ok
        notes.extend(pair_notes)

    if str(script_data.get("id", "")) == "PT-30":
        from evidence.validators import validate_pt30_parity_manifest  # local package import

        parity_files = {cap for cap, _, _ in PT30_PARITY_BOARDS}
        extra_views = [
            str(item)
            for item in evidence_list
            if isinstance(item, str) and item.lower().endswith(".png") and item not in parity_files
        ]
        parity_errs = validate_pt30_parity_manifest(
            captures_dir,
            references_dir=REPO_ROOT / "docs" / "references" / "v0.2.2",
            require_images=True,
            expected_extra_views=extra_views or None,
        )
        if parity_errs:
            ok = False
            notes.extend(parity_errs)
        else:
            extra_note = f" + {len(extra_views)} district views" if extra_views else ""
            notes.append(f"PT-30 parity index OK (8/8 matched boards{extra_note})")

    if str(script_data.get("id", "")) in {"PT-08", "PT-09", "PT-13", "PT-21"}:
        subset_crops = {
            name: regions
            for name, regions in VP13_DEFAULT_CROPS.items()
            if name in {str(x) for x in evidence_list}
        }
        if subset_crops:
            vp13_ok, vp13_notes = verify_vp13_crop_luminance(captures_dir, crop_overrides=subset_crops)
            ok &= vp13_ok
            notes.extend(vp13_notes)

    return ok, notes


def _fit_crop_preserve_aspect(rgb_img, crop_box: Tuple[int, int, int, int], max_w: int, max_h: int):
    from PIL import Image  # type: ignore

    x0, y0, x1, y1 = crop_box
    x0 = max(0, min(rgb_img.width - 1, x0))
    y0 = max(0, min(rgb_img.height - 1, y0))
    x1 = max(x0 + 1, min(rgb_img.width, x1))
    y1 = max(y0 + 1, min(rgb_img.height, y1))
    cropped = rgb_img.crop((x0, y0, x1, y1))
    scale = min(float(max_w) / float(cropped.width), float(max_h) / float(cropped.height), 1.0)
    new_w = max(1, int(round(cropped.width * scale)))
    new_h = max(1, int(round(cropped.height * scale)))
    if (new_w, new_h) != cropped.size:
        resampling = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.BICUBIC)
        cropped = cropped.resize((new_w, new_h), resampling)
    return cropped


def _read_widget_bounds_from_sidecar(png_path: Path) -> Dict[str, Tuple[int, int, int, int]]:
    meta_path = _sidecar_path_for_png(png_path)
    if not meta_path.is_file():
        return {}
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    raw_bounds = meta.get("widgetBounds")
    if not isinstance(raw_bounds, dict):
        return {}
    parsed: Dict[str, Tuple[int, int, int, int]] = {}
    for key, val in raw_bounds.items():
        if isinstance(val, list) and len(val) == 4 and all(isinstance(v, (int, float)) for v in val):
            x0, y0, x1, y1 = (int(val[0]), int(val[1]), int(val[2]), int(val[3]))
            if x1 > x0 + 2 and y1 > y0 + 2:
                parsed[str(key)] = (x0, y0, x1, y1)
    return parsed


def _compose_pt13_sheets(captures_dir: Path) -> None:
    """Assemble PT-13-states.png from measured Slate widget bounds and archive per-state originals."""
    try:
        from PIL import Image, ImageDraw  # type: ignore
    except ImportError:
        return

    states = ("idle", "hover", "pressed", "selected", "disabled")
    disp_paths = [captures_dir / f"_PT-13-st-disp-{s}.png" for s in states]
    cam_paths = [captures_dir / f"_PT-13-st-cam-{s}.png" for s in states]
    pass_paths = [captures_dir / f"_PT-13-st-pass-{s}.png" for s in states]
    has_pass_slices = all(p.is_file() for p in pass_paths)

    if all(p.is_file() for p in disp_paths) and all(p.is_file() for p in cam_paths):
        sheet = Image.new("RGB", (1920, 1080), (24, 22, 20))
        draw = ImageDraw.Draw(sheet)
        col_w = 1920 // 5
        cell_w = col_w - 20

        constituent_paths: List[Path] = [*disp_paths, *cam_paths]
        if has_pass_slices:
            constituent_paths.extend(pass_paths)

        for idx, state in enumerate(states):
            col_x = idx * col_w
            draw.text((col_x + 12, 12), f"STATE: {state.upper()}", fill=(235, 224, 198))
            d_bounds = _read_widget_bounds_from_sidecar(disp_paths[idx])
            c_bounds = _read_widget_bounds_from_sidecar(cam_paths[idx])
            p_bounds = _read_widget_bounds_from_sidecar(pass_paths[idx]) if has_pass_slices else {}
            with Image.open(disp_paths[idx]) as im_d, Image.open(cam_paths[idx]) as im_c:
                d_rgb = im_d.convert("RGB")
                c_rgb = im_c.convert("RGB")

                ptr_box = d_bounds.get("pointer", (928, 128, 1028, 208))
                tab_box = d_bounds.get("tabButtons", (560, 344, 1360, 404))
                disp_box = d_bounds.get("dropdownsCheckbox", (560, 412, 1360, 620))
                cam_box = c_bounds.get("slidersCheckbox", (560, 412, 1360, 620))
                act_box = d_bounds.get("actionButtons", (560, 740, 1360, 816))
                ov_box = d_bounds.get("modalOverview", (530, 210, 1390, 870))

                rows: List[Tuple[str, object, int, int]] = [
                    ("POINTER", _fit_crop_preserve_aspect(d_rgb, ptr_box, cell_w, 72), 40, 56),
                    ("TAB BUTTONS", _fit_crop_preserve_aspect(d_rgb, tab_box, cell_w, 50), 138, 154),
                    ("DROPDOWNS & CHECKBOX", _fit_crop_preserve_aspect(d_rgb, disp_box, cell_w, 136), 214, 230),
                    ("SLIDERS & CHECKBOX", _fit_crop_preserve_aspect(c_rgb, cam_box, cell_w, 112), 376, 392),
                ]
                if has_pass_slices:
                    with Image.open(pass_paths[idx]) as im_p:
                        p_rgb = im_p.convert("RGB")
                        pass_box = p_bounds.get("passTimePresets", (640, 590, 1280, 740))
                        rows.append(("PASS TIME PRESETS", _fit_crop_preserve_aspect(p_rgb, pass_box, cell_w, 72), 514, 530))
                rows.append(("ACTION BUTTONS", _fit_crop_preserve_aspect(d_rgb, act_box, cell_w, 76), 614, 630))
                rows.append(("MODAL OVERVIEW", _fit_crop_preserve_aspect(d_rgb, ov_box, cell_w, 300), 720, 738))

                for label, crop_img, label_y, paste_y in rows:
                    draw.text((col_x + 12, label_y), label, fill=(196, 162, 103))
                    paste_x = col_x + 10 + (cell_w - crop_img.width) // 2
                    sheet.paste(crop_img, (paste_x, paste_y))

        sheet_path = captures_dir / "PT-13-states.png"
        sheet.save(sheet_path)

        originals_dir = captures_dir / "PT-13-states-originals"
        originals_dir.mkdir(parents=True, exist_ok=True)

        # Archive individual per-state originals + sidecars and emit PT-13-states.meta.json
        constituents_meta: List[Dict[str, object]] = []
        base_meta: Optional[Dict[str, object]] = None
        for cpath in constituent_paths:
            cmeta_path = _sidecar_path_for_png(cpath)
            shutil.copy2(cpath, originals_dir / cpath.name)
            if cmeta_path.is_file():
                shutil.copy2(cmeta_path, originals_dir / cmeta_path.name)
            if not cmeta_path.is_file():
                continue
            try:
                cmeta = json.loads(cmeta_path.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                continue
            if base_meta is None:
                base_meta = cmeta
            constituents_meta.append({
                "filename": cpath.name,
                "archivedPath": f"PT-13-states-originals/{cpath.name}",
                "sha256": compute_sha256(cpath),
                "width": cmeta.get("observedBackbufferWidth", 1920),
                "height": cmeta.get("observedBackbufferHeight", 1080),
                "graphicsQualityPreset": cmeta.get("graphicsQualityPreset", "Epic"),
                "widgetBounds": cmeta.get("widgetBounds", {}),
            })

        if base_meta is not None and constituents_meta:
            composed_meta = {
                "schemaVersion": 1,
                "checkId": "PT-13",
                "filename": "PT-13-states.png",
                "expectedWidth": 1920,
                "expectedHeight": 1080,
                "observedViewportWidth": 1920,
                "observedViewportHeight": 1080,
                "observedBackbufferWidth": 1920,
                "observedBackbufferHeight": 1080,
                "screenPercentageActual": base_meta.get("screenPercentageActual", 100.0),
                "graphicsQualityPreset": base_meta.get("graphicsQualityPreset", "Epic"),
                "activeUpscalerRenderer": base_meta.get("activeUpscalerRenderer", "TSR"),
                "cameraPose": base_meta.get("cameraPose", {}),
                "lensBlocked": base_meta.get("lensBlocked", False) if isinstance(base_meta.get("lensBlocked"), bool) else False,
                "nearPlaneHitDistanceCm": base_meta.get("nearPlaneHitDistanceCm", 5000.0),
                "clock": base_meta.get("clock", {}),
                "weather": base_meta.get("weather", {}),
                "composed": True,
                "originalsDir": "PT-13-states-originals",
                "constituents": constituents_meta,
            }
            _sidecar_path_for_png(sheet_path).write_text(json.dumps(composed_meta, indent=2) + "\n", encoding="utf-8")

    for tmp in [*disp_paths, *cam_paths, *pass_paths]:
        for target in (tmp, _sidecar_path_for_png(tmp)):
            if target.is_file():
                target.unlink()


def _build_pt30_parity_index(
    captures_dir: Path,
    references_dir: Optional[Path] = None,
) -> None:
    """Build PT-30-parity-index.{json,html} pairing all 8 Epic 1440p captures side-by-side against Look-Lock boards."""
    ref_dir = references_dir or (REPO_ROOT / "docs" / "references" / "v0.2.2")
    try:
        ref_rel_dir = ref_dir.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        ref_rel_dir = "docs/references/v0.2.2"

    pairs: List[Dict[str, object]] = []
    html_rows: List[str] = []
    for cap_file, ref_file, board_id in PT30_PARITY_BOARDS:
        cap_path = captures_dir / cap_file
        meta_path = _sidecar_path_for_png(cap_path)
        meta: Dict[str, object] = {}
        if meta_path.is_file():
            try:
                loaded = json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    meta = loaded
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                meta = {}
        ref_rel_path = f"{ref_rel_dir}/{ref_file}"
        pairs.append({
            "boardId": board_id,
            "captureFile": cap_file,
            "captureMetaFile": meta_path.name,
            "referenceBoardFile": ref_file,
            "referenceRelPath": ref_rel_path,
            "referenceExists": (ref_dir / ref_file).is_file(),
            "captureSha256": compute_sha256(cap_path) if cap_path.is_file() else None,
            "parityBoard": meta.get("parityBoard"),
            "observedWidth": meta.get("observedBackbufferWidth", 2560),
            "observedHeight": meta.get("observedBackbufferHeight", 1440),
            "lensBlocked": meta.get("lensBlocked") if isinstance(meta.get("lensBlocked"), bool) else None,
            "nearPlaneHitDistanceCm": meta.get("nearPlaneHitDistanceCm"),
        })
        html_rows.append(
            f"<tr><td><strong>{board_id}</strong></td>"
            f"<td><img src=\"../../{ref_rel_path}\" alt=\"Ref {board_id}\" style=\"max-width:640px\"></td>"
            f"<td><img src=\"{cap_file}\" alt=\"Capture {board_id}\" style=\"max-width:640px\"></td></tr>"
        )

    parity_set = {cap_file for cap_file, _, _ in PT30_PARITY_BOARDS}
    extra_candidates: List[str] = list(
        dict.fromkeys(
            [*PT30_V0212_EXTRA_D2_VIEWS, *PT30_V0213_EXTRA_D5_VIEWS, *PT30_V0214_EXTRA_VIEWS, *PT30_V0216_EXTRA_VIEWS]
        )
    )
    for png_p in sorted(captures_dir.glob("PT-30-*.png")):
        if png_p.name not in parity_set and png_p.name not in extra_candidates:
            extra_candidates.append(png_p.name)

    extra_views: List[Dict[str, object]] = []
    extra_d2_views: List[Dict[str, object]] = []
    extra_d5_views: List[Dict[str, object]] = []
    extra_v0214_views: List[Dict[str, object]] = []
    extra_v0216_views: List[Dict[str, object]] = []
    extra_html_rows: List[str] = []
    d2_set = set(PT30_V0212_EXTRA_D2_VIEWS)
    d5_set = set(PT30_V0213_EXTRA_D5_VIEWS)
    v0214_set = set(PT30_V0214_EXTRA_VIEWS)
    v0216_set = set(PT30_V0216_EXTRA_VIEWS)
    for extra_file in extra_candidates:
        cap_path = captures_dir / extra_file
        meta_path = _sidecar_path_for_png(cap_path)
        if not cap_path.is_file() and not meta_path.is_file():
            continue
        meta: Dict[str, object] = {}
        if meta_path.is_file():
            try:
                loaded = json.loads(meta_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    meta = loaded
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                meta = {}
        entry = {
            "captureFile": extra_file,
            "captureMetaFile": meta_path.name,
            "captureSha256": compute_sha256(cap_path) if cap_path.is_file() else None,
            "subjectId": meta.get("subjectId"),
            "observedWidth": meta.get("observedBackbufferWidth", 2560),
            "observedHeight": meta.get("observedBackbufferHeight", 1440),
            "lensBlocked": meta.get("lensBlocked") if isinstance(meta.get("lensBlocked"), bool) else None,
            "nearPlaneHitDistanceCm": meta.get("nearPlaneHitDistanceCm"),
        }
        extra_views.append(entry)
        if extra_file in v0216_set:
            extra_v0216_views.append(entry)
        if extra_file in v0214_set:
            extra_v0214_views.append(entry)
        if extra_file in d5_set or "-d5-" in extra_file.lower():
            extra_d5_views.append(entry)
        if extra_file in d2_set or "-d2-" in extra_file.lower():
            extra_d2_views.append(entry)
        extra_html_rows.append(
            f"<tr><td><strong>{Path(extra_file).stem}</strong></td>"
            f"<td><img src=\"{extra_file}\" alt=\"{extra_file}\" style=\"max-width:640px\"></td></tr>"
        )

    index_payload = {
        "schemaVersion": 1,
        "checkId": "PT-30",
        "boardCount": len(PT30_PARITY_BOARDS),
        "extraViewCount": len(extra_views),
        "extraD2ViewCount": len(extra_d2_views),
        "extraD5ViewCount": len(extra_d5_views),
        "extraV0214ViewCount": len(extra_v0214_views),
        "extraV0216ViewCount": len(extra_v0216_views),
        "referencesRelDir": ref_rel_dir,
        "pairs": pairs,
        "extraViews": extra_views,
        "extraD2Views": extra_d2_views,
        "extraD5Views": extra_d5_views,
        "extraV0214Views": extra_v0214_views,
        "extraV0216Views": extra_v0216_views,
    }
    captures_dir.mkdir(parents=True, exist_ok=True)
    (captures_dir / "PT-30-parity-index.json").write_text(
        json.dumps(index_payload, indent=2) + "\n",
        encoding="utf-8",
    )
    extra_section = (
        "<h2>District Sub-Zone &amp; Protected-Route Views</h2>"
        "<table border=\"1\" cellspacing=\"0\" cellpadding=\"6\">"
        "<tr><th>View</th><th>In-Engine Epic 1440p Capture</th></tr>"
        + "".join(extra_html_rows)
        + "</table>"
        if extra_html_rows
        else ""
    )
    html_doc = (
        "<!doctype html><html><head><meta charset=\"utf-8\">"
        "<title>PT-30 Look-Lock Parity &amp; District Review Index</title></head><body>"
        "<h1>PT-30 Eight-Board Look-Lock Parity</h1>"
        "<table border=\"1\" cellspacing=\"0\" cellpadding=\"6\">"
        "<tr><th>Board</th><th>Locked Reference</th><th>In-Engine Epic 1440p Capture</th></tr>"
        + "".join(html_rows)
        + "</table>"
        + extra_section
        + "</body></html>\n"
    )
    (captures_dir / "PT-30-parity-index.html").write_text(html_doc, encoding="utf-8")


def _encode_recorded_clips_for_script(
    script_data: Dict[str, object],
    captures_dir: Path,
    *,
    clip_codec: str = "h264",
) -> Tuple[bool, List[str]]:
    """Encode captured <stem>_frames/ PNG sequences into verified H.264/HEVC (PR/smoke) or lossless FFV1/MKV (nightly)."""
    stems = _extract_record_clip_stems(script_data)
    if not stems:
        return True, []
    codec_norm = str(clip_codec or "h264").strip().lower()
    if codec_norm == "none":
        return True, [f"CLIP SKIP {stem} (clip_codec=none)" for stem in stems]

    from evidence.recorder import (  # local package import
        EvidenceBlockedError,
        encode_png_sequence_to_video,
        resolve_ffmpeg_bin,
    )

    ffmpeg_bin = resolve_ffmpeg_bin()
    notes: List[str] = []
    ok = True
    ext = ".mkv" if codec_norm == "ffv1" else ".mp4"
    for stem in stems:
        frames_dir = captures_dir / f"{stem}_frames"
        if not frames_dir.is_dir():
            continue
        clip_json_path = captures_dir / f"{stem}.clip.json"
        clip_meta: Dict[str, object] = {}
        if clip_json_path.is_file():
            try:
                loaded = json.loads(clip_json_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    clip_meta = loaded
            except (OSError, UnicodeDecodeError, json.JSONDecodeError):
                clip_meta = {}
        fps = int(clip_meta.get("fps", 60)) if isinstance(clip_meta.get("fps"), (int, float)) else 60
        out_vid = captures_dir / f"{stem}{ext}"
        if ffmpeg_bin is None:
            ok = False
            notes.append(f"BLOCKED: ffmpeg/ffmpeg.exe not found for {out_vid.name}")
            continue
        manifest = None
        last_exc: Optional[Exception] = None
        for attempt in range(3):
            try:
                manifest = encode_png_sequence_to_video(
                    frames_dir=frames_dir,
                    output_path=out_vid,
                    codec=codec_norm,
                    fps=fps,
                    ffmpeg_bin=ffmpeg_bin,
                    cleanup_raw_after_verify=False,
                )
                break
            except (EvidenceBlockedError, ValueError) as exc:
                last_exc = exc
                if "UtilAcceptVsock" in str(exc) and attempt < 2:
                    time.sleep(2.0)
                    continue
                break
        if manifest is not None:
            clip_meta["codec"] = manifest["codec"]
            clip_meta["container"] = manifest["container"]
            clip_meta["mkvFile"] = manifest["mkvFile"]
            clip_meta["mkvSha256"] = manifest["mkvSha256"]
            clip_meta["verifiedFrames"] = manifest["frameCount"]
            clip_meta["frames"] = manifest["frames"]
            clip_json_path.write_text(json.dumps(clip_meta, indent=2) + "\n", encoding="utf-8")
            notes.append(
                f"CLIP OK {out_vid.name} ({manifest['codec']}, {manifest['frameCount']} frames, "
                f"sha256={str(manifest['mkvSha256'])[:12]})"
            )
        else:
            ok = False
            notes.append(f"CLIP FAIL {stem}: {last_exc}")
    return ok, notes


ISOLATED_SCRIPT_IDS = frozenset({"PT-01", "PT-02", "PT-11", "PT-12", "PT-13", "PT-15"})
ISOLATED_STEP_OPS = frozenset(
    {"set_resolution", "set_graphics_preset", "set_display_settings", "corrupt_settings_ini", "reload_settings"}
)


def _extract_record_clip_stems(script_data: Dict[str, object]) -> List[str]:
    stems: List[str] = []
    for step in (script_data.get("steps", []) if isinstance(script_data.get("steps"), list) else []):
        if not isinstance(step, dict) or step.get("op") != "record_begin":
            continue
        raw_stem = str(step.get("clipStem") or step.get("output") or step.get("target") or "").strip()
        if not raw_stem:
            continue
        stem = Path(raw_stem).stem
        if stem and stem not in stems:
            stems.append(stem)
    return stems


def _collect_script_output_dirs(script_data: Dict[str, object]) -> List[str]:
    return [f"{stem}_frames" for stem in _extract_record_clip_stems(script_data)]


def _collect_script_outputs(script_data: Dict[str, object]) -> List[str]:
    evidence_items = script_data.get("evidence", []) if isinstance(script_data.get("evidence"), list) else []
    step_outputs: List[str] = []
    for step in (script_data.get("steps", []) if isinstance(script_data.get("steps"), list) else []):
        if not isinstance(step, dict):
            continue
        op = step.get("op")
        if op in {
            "capture_screenshot",
            "capture_parity_board",
            "capture_ui_offscreen",
            "ui_capture_offscreen",
            "follow_route",
            "record_end",
            "probe_subject",
            "sample_contact",
            "audit_coverage",
        } and step.get("output"):
            step_outputs.append(str(step["output"]))
        elif op == "capture_motion_pair" and step.get("output"):
            base = Path(str(step["output"])).name
            if base.lower().endswith(".png"):
                base = base[:-4]
            step_outputs.extend([f"{base}-t0.png", f"{base}-t1.png"])
    for stem in _extract_record_clip_stems(script_data):
        step_outputs.extend([f"{stem}.clip.json", f"{stem}.mkv"])
    if str(script_data.get("id", "")) == "PT-13":
        for state in ("idle", "hover", "pressed", "selected", "disabled"):
            step_outputs.append(f"_PT-13-st-pass-{state}.png")
    unique_outputs = list(dict.fromkeys(str(item) for item in [*evidence_items, *step_outputs]))
    copy_candidates: List[str] = list(unique_outputs)
    for item in unique_outputs:
        if item.lower().endswith(".png"):
            copy_candidates.append(str(Path(item).with_suffix(".meta.json")))
    return copy_candidates


def _remove_stale_artifacts(
    dirs: Sequence[Optional[Path]],
    files: Sequence[str],
    output_dirs: Sequence[str],
) -> None:
    """Delete stale file and directory outputs before launching a playtest run."""
    active_dirs = [d for d in dirs if d is not None]
    for item in files:
        for d in active_dirs:
            stale = d / item
            if stale.is_file():
                stale.unlink()
    for dir_name in output_dirs:
        for d in active_dirs:
            stale_dir = d / dir_name
            if stale_dir.is_dir():
                shutil.rmtree(stale_dir)


def _copy_packaged_script_artifacts(
    packaged_captures_dir: Path,
    captures_dir: Path,
    copy_candidates: Sequence[str],
    output_dirs: Sequence[str],
) -> None:
    """Copy file and directory outputs (including continuous _frames sequences) from packaged captures dir."""
    captures_dir.mkdir(parents=True, exist_ok=True)
    for item in copy_candidates:
        src = packaged_captures_dir / item
        if src.is_file():
            dst = captures_dir / item
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    for dir_name in output_dirs:
        src_dir = packaged_captures_dir / dir_name
        if src_dir.is_dir():
            dst_dir = captures_dir / dir_name
            if dst_dir.exists():
                shutil.rmtree(dst_dir)
            shutil.copytree(src_dir, dst_dir)


def partition_scripts_for_batching(
    parsed_scripts: Sequence[Tuple[Path, Dict[str, object]]],
) -> Tuple[
    List[Tuple[Path, Dict[str, object]]],
    List[Tuple[Path, Dict[str, object]]],
    List[Tuple[Path, Dict[str, object]]],
]:
    """Split scripts into (isolated, capture_batch, assert_measure_batch) safely."""
    isolated: List[Tuple[Path, Dict[str, object]]] = []
    capture_batch: List[Tuple[Path, Dict[str, object]]] = []
    other_batch: List[Tuple[Path, Dict[str, object]]] = []

    for sp, data in parsed_scripts:
        sid = str(data.get("id") or sp.stem)
        res = data.get("resolution", [1920, 1080])
        res_tuple = (
            (int(res[0]), int(res[1]))
            if isinstance(res, list) and len(res) == 2
            else (1920, 1080)
        )
        steps = data.get("steps", []) if isinstance(data.get("steps"), list) else []
        mutates_env = any(isinstance(st, dict) and str(st.get("op", "")) in ISOLATED_STEP_OPS for st in steps)
        is_capture = str(data.get("kind", "")) == "Capture"
        if sid in ISOLATED_SCRIPT_IDS or sid in FIXED_60HZ_CLIP_SCRIPT_IDS or mutates_env:
            isolated.append((sp, data))
        elif is_capture and res_tuple in {(2560, 1440), (1920, 1080)}:
            capture_batch.append((sp, data))
        elif not is_capture and res_tuple == (1920, 1080):
            other_batch.append((sp, data))
        else:
            isolated.append((sp, data))
    return isolated, capture_batch, other_batch


HEARTBEAT_INTERVAL_SEC = 30.0


def _run_ue_process_with_heartbeat(
    cmd: Sequence[str],
    *,
    cwd: Path,
    timeout_sec: float,
    label: str,
    heartbeat_sec: float = HEARTBEAT_INTERVAL_SEC,
) -> int:
    """Launch UE5 non-interactively and emit flushed heartbeat lines so upstream monitors never see silent stalls."""
    start = time.monotonic()
    print(f"[PLAYTEST-HARNESS] Starting {label} (timeout={int(timeout_sec)}s)...", flush=True)
    proc = subprocess.Popen(
        list(cmd),
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    last_beat = start
    try:
        while True:
            rc = proc.poll()
            if rc is not None:
                elapsed = time.monotonic() - start
                print(f"[PLAYTEST-HARNESS] Finished {label} (exit={rc}, elapsed={elapsed:.1f}s).", flush=True)
                return int(rc)
            now = time.monotonic()
            elapsed = now - start
            if timeout_sec > 0 and elapsed >= timeout_sec:
                proc.kill()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
                print(f"[PLAYTEST-HARNESS] Timed out {label} after {elapsed:.1f}s.", file=sys.stderr, flush=True)
                raise subprocess.TimeoutExpired(list(cmd), timeout_sec)
            if heartbeat_sec > 0 and (now - last_beat) >= heartbeat_sec:
                last_beat = now
                print(f"[PLAYTEST-HARNESS] Running {label}... ({int(elapsed)}s elapsed)", flush=True)
            time.sleep(min(0.5, heartbeat_sec if heartbeat_sec > 0 else 0.5))
    except BaseException:
        if proc.poll() is None:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        raise


def run_single_playtest(
    exe_path: Path,
    script_path: Path,
    script_data: Dict[str, object],
    captures_dir: Path,
    baselines_dir: Path,
    candidate_mode: bool = False,
    strict_baseline: bool = False,
    manifest_entries: Optional[Dict[str, Dict[str, object]]] = None,
    clip_codec: str = "h264",
) -> Tuple[bool, str]:
    res = script_data.get("resolution", [1920, 1080])
    res_x = int(res[0]) if isinstance(res, list) and len(res) == 2 else 1920
    res_y = int(res[1]) if isinstance(res, list) and len(res) == 2 else 1080
    script_id = str(script_data.get("id") or script_path.stem)
    script_arg = _to_exe_script_arg(exe_path, script_path)
    packaged_captures_dir = _resolve_packaged_captures_dir(exe_path)
    copy_candidates = _collect_script_outputs(script_data)
    output_dirs = _collect_script_output_dirs(script_data)
    _remove_stale_artifacts((captures_dir, packaged_captures_dir), copy_candidates, output_dirs)

    cmd = [
        str(exe_path),
        f"-PlaytestScript={script_arg}",
        f"-MurimPlaytestIni=Saved/Playtest/{script_id}_run.ini",
        "-ForceSeed=20260101",
        "-Windowed",
        f"-ResX={res_x}",
        f"-ResY={res_y}",
        "-nosound",
        "-unattended",
    ]
    if script_id in FIXED_60HZ_CLIP_SCRIPT_IDS:
        cmd.extend(["-usefixedtimestep", "-fps=60", "-Deterministic"])
    elif str(script_data.get("kind", "")) == "Capture":
        cmd.extend(["-usefixedtimestep", "-fps=30", "-Deterministic"])
    run_cwd = exe_path.parent if str(exe_path).lower().endswith(".exe") else REPO_ROOT
    rc = _run_ue_process_with_heartbeat(
        cmd,
        cwd=run_cwd,
        timeout_sec=_compute_script_timeout_sec(script_data),
        label=script_id,
    )
    if rc != 0:
        return False, f"Process exited with code {rc}"

    if packaged_captures_dir is not None and packaged_captures_dir.resolve() != captures_dir.resolve():
        _copy_packaged_script_artifacts(packaged_captures_dir, captures_dir, copy_candidates, output_dirs)

    if script_id == "PT-13":
        _compose_pt13_sheets(captures_dir)
    elif script_id == "PT-30":
        _build_pt30_parity_index(captures_dir)

    mkv_ok, mkv_notes = _encode_recorded_clips_for_script(script_data, captures_dir, clip_codec=clip_codec)

    ok, notes = verify_evidence(
        script_data,
        captures_dir,
        baselines_dir,
        candidate_mode=candidate_mode,
        strict_baseline=strict_baseline,
        manifest_entries=manifest_entries,
    )
    all_notes = [*mkv_notes, *notes]
    return (ok and mkv_ok), "; ".join(all_notes) if all_notes else "PASS"


def run_playtest_batch(
    exe_path: Path,
    batch_items: Sequence[Tuple[Path, Dict[str, object]]],
    batch_label: str,
    deterministic_capture: bool,
    captures_dir: Path,
    baselines_dir: Path,
    candidate_mode: bool = False,
    strict_baseline: bool = False,
    manifest_entries: Optional[Dict[str, Dict[str, object]]] = None,
    clip_codec: str = "h264",
) -> Dict[str, Tuple[bool, str]]:
    """Run multiple compatible 1080p scripts in one UE5 process with automatic per-script fallback."""
    packaged_captures_dir = _resolve_packaged_captures_dir(exe_path)
    all_outputs: List[str] = []
    all_output_dirs: List[str] = []
    for _, data in batch_items:
        all_outputs.extend(_collect_script_outputs(data))
        all_output_dirs.extend(_collect_script_output_dirs(data))
    dedup_outputs = list(dict.fromkeys(all_outputs))
    dedup_output_dirs = list(dict.fromkeys(all_output_dirs))
    _remove_stale_artifacts((captures_dir, packaged_captures_dir), dedup_outputs, dedup_output_dirs)

    manifest_dir = REPO_ROOT / "Saved" / "Playtest"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest_dir / f"batch_{batch_label}.json"
    manifest_payload = {
        "schemaVersion": 1,
        "scripts": [_to_exe_script_arg(exe_path, sp) for sp, _ in batch_items],
    }
    manifest_path.write_text(json.dumps(manifest_payload, indent=2) + "\n", encoding="utf-8")

    batch_res = batch_items[0][1].get("resolution", [1920, 1080]) if batch_items else [1920, 1080]
    batch_w = int(batch_res[0]) if isinstance(batch_res, list) and len(batch_res) == 2 else 1920
    batch_h = int(batch_res[1]) if isinstance(batch_res, list) and len(batch_res) == 2 else 1080
    cmd = [
        str(exe_path),
        f"-PlaytestBatch={_to_exe_script_arg(exe_path, manifest_path)}",
        f"-MurimPlaytestIni=Saved/Playtest/batch_{batch_label}.ini",
        "-ForceSeed=20260101",
        "-Windowed",
        f"-ResX={batch_w}",
        f"-ResY={batch_h}",
        "-nosound",
        "-unattended",
    ]
    if deterministic_capture:
        cmd.extend(["-usefixedtimestep", "-fps=30", "-Deterministic"])

    run_cwd = exe_path.parent if str(exe_path).lower().endswith(".exe") else REPO_ROOT
    batch_rc = _run_ue_process_with_heartbeat(
        cmd,
        cwd=run_cwd,
        timeout_sec=max(300, 120 * len(batch_items)),
        label=f"batch:{batch_label} ({len(batch_items)} scripts)",
    )

    if batch_rc == 0 and packaged_captures_dir is not None and packaged_captures_dir.resolve() != captures_dir.resolve():
        _copy_packaged_script_artifacts(packaged_captures_dir, captures_dir, dedup_outputs, dedup_output_dirs)

    if any(str(d.get("id") or sp.stem) == "PT-13" for sp, d in batch_items):
        _compose_pt13_sheets(captures_dir)
    if any(str(d.get("id") or sp.stem) == "PT-30" for sp, d in batch_items):
        _build_pt30_parity_index(captures_dir)

    results: Dict[str, Tuple[bool, str]] = {}
    for sp, data in batch_items:
        if batch_rc == 0:
            ok, notes = verify_evidence(
                data,
                captures_dir,
                baselines_dir,
                candidate_mode=candidate_mode,
                strict_baseline=strict_baseline,
                manifest_entries=manifest_entries,
            )
            if ok:
                results[sp.stem] = (True, "; ".join(notes) if notes else "PASS")
                continue
        # Automatic isolated fallback on batch failure or missing/failed individual evidence
        results[sp.stem] = run_single_playtest(
            exe_path,
            sp,
            data,
            captures_dir,
            baselines_dir,
            candidate_mode=candidate_mode,
            strict_baseline=strict_baseline,
            manifest_entries=manifest_entries,
            clip_codec=clip_codec,
        )
    return results


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Run The Winds of Murim v0.2.2 PT-01..PT-30 playtests.")
    parser.add_argument("--filter", default=None, help="Regex filter for playtest IDs (e.g. 'PT-03|PT-08')")
    parser.add_argument("--exe", default=None, help="Path to packaged Win64 Test/Development executable")
    parser.add_argument("--scripts-dir", type=Path, default=DEFAULT_SCRIPTS_DIR)
    parser.add_argument("--captures-dir", type=Path, default=DEFAULT_CAPTURES_DIR)
    parser.add_argument("--baselines-dir", type=Path, default=DEFAULT_BASELINES_DIR)
    parser.add_argument("--spec", type=Path, default=None, help="Optional technical spec path (e.g. docs/specs/v0.2.2-technical-spec.md)")
    parser.add_argument("--validate-only", action="store_true", help="Validate PT-* JSON scripts without running UE5")
    parser.add_argument(
        "--tier-host",
        choices=("epic", "low"),
        default=None,
        help="Target reference host role: 'epic' (full suite + Epic PT-15) or 'low' (Low PT-15 + Low parity).",
    )
    parser.add_argument(
        "--join-evidence",
        action="store_true",
        help="Run offline obligatory combined audit joining Epic host, Low host, comparator, and coverage ledger.",
    )
    parser.add_argument("--epic-report", type=Path, default=None, help="Optional path to Epic PT-15 report JSON for --join-evidence.")
    parser.add_argument("--low-report", type=Path, default=None, help="Optional path to Low PT-15 report JSON for --join-evidence.")
    parser.add_argument("--comparator-dir", type=Path, default=None, help="Optional path to v0.1.6 Home Valley comparator bundle.")
    parser.add_argument(
        "--capture-only",
        "--candidate",
        dest="candidate",
        action="store_true",
        help="Run Assert/Measure checks and generate non-blank candidate captures allowing unbaselined PNGs.",
    )
    parser.add_argument(
        "--strict-baseline",
        action="store_true",
        help="Enforce MANIFEST.json SHA-256 verification and <= 0.025 (2.5%%) RMSE match against baselines-dir.",
    )
    parser.add_argument(
        "--no-batch",
        action="store_true",
        help="Disable multi-script batching (-PlaytestBatch) and launch one UE5 process per PT script.",
    )
    parser.add_argument(
        "--framing-audit",
        action="store_true",
        help="Enumerate all camera keys and route segments, reject empty or blocked lenses, and report calibrated subject IDs.",
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Fast PR/local smoke mode (<5m): single-tier PT-15 + PT-30 8 Look-Lock boards + diff-scoped route captures (excludes 21h 60Hz clip scripts).",
    )
    parser.add_argument(
        "--diff-base",
        default=None,
        help="Optional git base ref used with --smoke to pull in diff-scoped playtest/route scripts.",
    )
    parser.add_argument(
        "--include-heavy-clips",
        action="store_true",
        help="Include heavy 60Hz continuous clip scripts (PT-21/PT-25/PT-26) when running --smoke.",
    )
    parser.add_argument(
        "--clip-codec",
        choices=("h264", "hevc", "ffv1", "none"),
        default=None,
        help="Video clip codec for record_begin scripts (default: h264 for fast PR/smoke; ffv1 with --nightly-clips).",
    )
    parser.add_argument(
        "--nightly-clips",
        action="store_true",
        help="Use lossless FFV1/MKV roundtrip clip encoding (nightly certification mode).",
    )
    parser.add_argument(
        "--local-perf-audit",
        action="store_true",
        help="Validate single-host local workstation PT-15 performance telemetry without requiring a second legacy GPU host.",
    )
    args = parser.parse_args(argv)

    if args.local_perf_audit:
        local_tier = args.tier_host or "epic"
        local_rep = args.low_report if local_tier == "low" else args.epic_report
        ok_local, local_errs, _ = run_local_perf_audit(
            args.captures_dir,
            report_path=local_rep,
            tier=local_tier,
        )
        if ok_local:
            print(f"PASS: --local-perf-audit ({local_tier}) workstation telemetry met locked budgets.")
            return 0
        for err in local_errs:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    if args.framing_audit:
        from evidence.validators import run_framing_audit  # local package import

        ok_frame, frame_errs, report = run_framing_audit(
            scripts_dir=args.scripts_dir,
            routes_dir=DEFAULT_ROUTES_DIR,
            data_dir=REPO_ROOT / "Content" / "Data",
            captures_dir=args.captures_dir,
            spec_path=args.spec,
            script_filter=args.filter,
        )
        args.captures_dir.mkdir(parents=True, exist_ok=True)
        out_path = args.captures_dir / "framing-audit-report.json"
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if ok_frame:
            subjects = report.get("calibratedSubjectIds", [])
            sample_preview = ", ".join(subjects[:10]) if isinstance(subjects, list) else ""
            print(
                f"PASS: --framing-audit enumerated {report['cameraKeyCount']} camera keys, "
                f"traversed {report['routeSegmentCount']} route segments, "
                f"calibrated {report['calibratedSubjectCount']} subject IDs "
                f"(sample: {sample_preview})."
            )
            return 0
        for err in frame_errs:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    if args.join_evidence:
        ok_join, join_errs, _ = run_join_evidence_audit(
            args.captures_dir,
            epic_report_path=args.epic_report,
            low_report_path=args.low_report,
            comparator_dir=args.comparator_dir,
            spec_path=args.spec,
        )
        if ok_join:
            print("PASS: --join-evidence dual-tier, coverage, and parity audit succeeded.")
            return 0
        for err in join_errs:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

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

    parsed_scripts = filter_scripts_for_tier_host(parsed_scripts, args.tier_host)
    if args.smoke:
        parsed_scripts = select_smoke_scripts(
            parsed_scripts,
            diff_base=args.diff_base,
            include_heavy_clips=bool(args.include_heavy_clips),
        )
    if not parsed_scripts:
        print(f"ERROR: No playtest scripts matched filter/smoke/tier-host criteria.", file=sys.stderr)
        return 2

    effective_clip_codec = args.clip_codec or ("ffv1" if args.nightly_clips else "h264")

    if args.validate_only:
        mode_note = f" (--smoke, codec={effective_clip_codec})" if args.smoke else ""
        print(f"PASS: Validated {len(parsed_scripts)} playtest script(s){mode_note}.")
        return 0

    exe_path = find_packaged_exe(args.exe)
    if exe_path is None:
        print(
            "BLOCKED: Packaged Test/Development executable not found (Shipping-only staged builds "
            "omit playtest automation hooks and are rejected). Package a Win64 Development/Test "
            "build, pass --exe, or set MURIM_TEST_EXE.",
            file=sys.stderr,
        )
        return 2

    strict_baseline = bool(args.strict_baseline)
    candidate_mode = bool(args.candidate) and not strict_baseline
    manifest_entries: Optional[Dict[str, Dict[str, object]]] = None
    if strict_baseline:
        man_ok, manifest_entries, man_msg = load_and_verify_baseline_manifest(args.baselines_dir)
        if not man_ok:
            print(f"FAIL {man_msg}", file=sys.stderr)
            return 1

    args.captures_dir.mkdir(parents=True, exist_ok=True)
    results_map: Dict[str, Tuple[bool, str]] = {}
    if args.no_batch or len(parsed_scripts) <= 1:
        for sp, data in parsed_scripts:
            results_map[sp.stem] = run_single_playtest(
                exe_path,
                sp,
                data,
                args.captures_dir,
                args.baselines_dir,
                candidate_mode=candidate_mode,
                strict_baseline=strict_baseline,
                manifest_entries=manifest_entries,
                clip_codec=effective_clip_codec,
            )
    else:
        isolated, capture_batch, other_batch = partition_scripts_for_batching(parsed_scripts)
        for sp, data in isolated:
            results_map[sp.stem] = run_single_playtest(
                exe_path,
                sp,
                data,
                args.captures_dir,
                args.baselines_dir,
                candidate_mode=candidate_mode,
                strict_baseline=strict_baseline,
                manifest_entries=manifest_entries,
                clip_codec=effective_clip_codec,
            )
        if len(capture_batch) > 1:
            results_map.update(
                run_playtest_batch(
                    exe_path,
                    capture_batch,
                    "capture_1440p",
                    True,
                    args.captures_dir,
                    args.baselines_dir,
                    candidate_mode=candidate_mode,
                    strict_baseline=strict_baseline,
                    manifest_entries=manifest_entries,
                    clip_codec=effective_clip_codec,
                )
            )
        else:
            for sp, data in capture_batch:
                results_map[sp.stem] = run_single_playtest(
                    exe_path,
                    sp,
                    data,
                    args.captures_dir,
                    args.baselines_dir,
                    candidate_mode=candidate_mode,
                    strict_baseline=strict_baseline,
                    manifest_entries=manifest_entries,
                    clip_codec=effective_clip_codec,
                )
        if len(other_batch) > 1:
            results_map.update(
                run_playtest_batch(
                    exe_path,
                    other_batch,
                    "assert_measure_1080p",
                    False,
                    args.captures_dir,
                    args.baselines_dir,
                    candidate_mode=candidate_mode,
                    strict_baseline=strict_baseline,
                    manifest_entries=manifest_entries,
                    clip_codec=effective_clip_codec,
                )
            )
        else:
            for sp, data in other_batch:
                results_map[sp.stem] = run_single_playtest(
                    exe_path,
                    sp,
                    data,
                    args.captures_dir,
                    args.baselines_dir,
                    candidate_mode=candidate_mode,
                    strict_baseline=strict_baseline,
                    manifest_entries=manifest_entries,
                    clip_codec=effective_clip_codec,
                )

    failures = 0
    for sp, _ in parsed_scripts:
        ok, detail = results_map[sp.stem]
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {sp.stem}: {detail}", flush=True)
        if not ok:
            failures += 1

    if args.filter is None and args.tier_host != "low":
        expected_pngs = sorted({
            str(item)
            for _, data in parsed_scripts
            for item in (data.get("evidence") or [])
            if isinstance(item, str) and item.lower().endswith(".png")
        })
        missing_pngs = [name for name in expected_pngs if not (args.captures_dir / name).is_file()]
        if missing_pngs:
            print(f"[FAIL] Missing expected capture PNG(s): {', '.join(missing_pngs)}", file=sys.stderr, flush=True)
            failures += 1
        else:
            try:
                disp_dir = args.captures_dir.relative_to(REPO_ROOT).as_posix()
            except ValueError:
                disp_dir = args.captures_dir.name
            print(f"[SUMMARY] Generated all {len(expected_pngs)}/{len(expected_pngs)} expected capture PNGs in {disp_dir}.", flush=True)

    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
