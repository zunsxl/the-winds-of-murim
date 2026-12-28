#!/usr/bin/env python3
"""Hardened packaged Win64 Development playtest & deterministic capture sweep pipeline."""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests.playtest.hardened import (  # noqa: E402
    DEFAULT_BASELINES_REL,
    DEFAULT_OUT_REL,
    DEFAULT_REPORT_REL,
    HARDENED_SCHEMA_VERSION,
)
from tests.playtest.hardened.image_metrics import (  # noqa: E402
    DEFAULT_MAX_CHANGED_PIXEL_PCT,
    DEFAULT_MIN_SSIM,
    check_frame_integrity,
    compare_rgb_arrays,
    compute_sha256,
    decode_verified_png_rgb,
    generate_visual_diff,
    read_png_ihdr_dimensions,
)
from tests.playtest.hardened.log_auditor import (  # noqa: E402
    audit_log_file,
    find_pii_leaks,
    sanitize_path_for_report,
    sanitize_report_tree,
    summarize_log_audits,
)
from tests.playtest.hardened.scenarios import (  # noqa: E402
    CaptureWaypoint,
    DEFAULT_SWEEP_WAYPOINTS,
    build_capture_sweep_script,
    build_critical_path_script,
    build_soak_script,
    serialize_script_compact,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_MANIFEST_BYTES = 65536
GPU_CONTENDER_PREFIXES = ("thewindsofmurim", "unrealeditor")


def list_foreign_ue_processes() -> List[Tuple[int, str]]:
    """Return running (pid, exe_name) pairs for foreign UE5/TheWindsOfMurim processes."""
    try:
        from tools.shuangjin.common.dcc import alive, live_processes  # local repo helper
    except ImportError:
        return []
    found: List[Tuple[int, str]] = []
    for pid, name in live_processes().items():
        if name.endswith(".exe") and name.startswith(GPU_CONTENDER_PREFIXES) and alive(pid):
            found.append((pid, name))
    return sorted(found)


def wait_for_gpu_idle(
    max_wait_sec: float,
    *,
    poll_sec: float = 1.5,
    lister: Callable[[], List[Tuple[int, str]]] = list_foreign_ue_processes,
) -> Tuple[bool, float]:
    """Wait up to max_wait_sec before budget start for foreign UE5/game processes to exit."""
    if max_wait_sec <= 0.0:
        return True, 0.0
    start = time.monotonic()
    deadline = start + float(max_wait_sec)
    notified = False
    while True:
        contenders = lister()
        if not contenders:
            return True, round(time.monotonic() - start, 3)
        now = time.monotonic()
        if now >= deadline:
            names = sorted({name for _, name in contenders})
            print(
                f"[HARDENED-PLAYTEST] GPU-idle wait expired after {now - start:.1f}s "
                f"({len(contenders)} process(es) still active: {', '.join(names)}).",
                file=sys.stderr,
                flush=True,
            )
            return False, round(now - start, 3)
        if not notified:
            names = sorted({name for _, name in contenders})
            print(
                f"[HARDENED-PLAYTEST] Waiting up to {max_wait_sec:.0f}s for {len(contenders)} "
                f"foreign UE process(es) ({', '.join(names)}) to exit...",
                flush=True,
            )
            notified = True
        time.sleep(min(poll_sec, max(0.05, deadline - now)))


@dataclass(frozen=True)
class HardenedThresholds:
    """Enforced acceptance thresholds for the hardened packaged playtest pipeline."""

    required_consecutive_runs: int = 3
    max_mean_frame_ms: float = 16.6
    max_hitches_per_min: float = 3.0
    max_memory_growth_pct: float = 5.0
    min_ssim: float = DEFAULT_MIN_SSIM
    max_changed_pixel_pct: float = DEFAULT_MAX_CHANGED_PIXEL_PCT
    budget_sec: float = 300.0
    min_soak_duration_sec: float = 270.0
    min_hero_travel_cm: float = 800.0


@dataclass(frozen=True)
class ProcessResult:
    """Outcome of one isolated offscreen packaged game invocation."""

    exit_code: int
    elapsed_sec: float
    timed_out: bool
    log_path: Path
    command: Tuple[str, ...]


ProcessRunner = Callable[[Sequence[str], Path, Path, float], ProcessResult]


def _is_finite_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def _is_shipping_exe(path: Path) -> bool:
    return path.name.lower().endswith("-shipping.exe")


def resolve_packaged_dev_exe(candidate: Path) -> Optional[Path]:
    """Resolve a non-Shipping Win64 Development/Test executable, rejecting Shipping binaries."""
    if not candidate.is_file() or _is_shipping_exe(candidate):
        return None
    binaries_dir = candidate.parent / candidate.stem / "Binaries" / "Win64"
    if binaries_dir.is_dir():
        for name in (f"{candidate.stem}.exe", f"{candidate.stem}-Win64-Test.exe"):
            target = binaries_dir / name
            if target.is_file() and not _is_shipping_exe(target):
                return target
        return None
    return candidate


def _read_env_local(repo_root: Path) -> Dict[str, str]:
    env_path = repo_root / ".env.local"
    if not env_path.is_file():
        return {}
    values: Dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, val = line.split("=", 1)
            values[key.strip()] = val.strip().strip('"')
    return values


def _archive_exe_candidates(search_roots: Sequence[Path]) -> List[Path]:
    found: List[Path] = []
    for root in search_roots:
        if not root.is_dir():
            continue
        for archive_dir in root.glob("archive-*"):
            exe = archive_dir / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            if exe.is_file() and not _is_shipping_exe(exe):
                found.append(exe)
    found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return found


def discover_packaged_exe(explicit_exe: Optional[str], repo_root: Path = REPO_ROOT) -> Optional[Path]:
    """Auto-discover a packaged Win64 Development/Test executable (never Shipping)."""
    if explicit_exe:
        return resolve_packaged_dev_exe(Path(explicit_exe))

    env_exe = os.environ.get("MURIM_TEST_EXE", "").strip()
    if env_exe:
        return resolve_packaged_dev_exe(Path(env_exe))

    archive_roots: List[Path] = []
    env_local = _read_env_local(repo_root)
    ddc_dir = env_local.get("TWOM_UE_DDC_DIR", "").strip()
    if ddc_dir:
        archive_roots.append(Path(ddc_dir).parent)

    receipt_path = repo_root / "Saved" / "Crossings" / "package.json"
    if receipt_path.is_file():
        try:
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            if isinstance(receipt, dict):
                raw_archive = receipt.get("archiveDir") or receipt.get("archivePath")
                if isinstance(raw_archive, str) and raw_archive.strip():
                    archive_roots.insert(0, Path(raw_archive).parent)
        except (OSError, json.JSONDecodeError):
            pass

    archive_roots.append(Path("E:/twom-build"))
    for cand in _archive_exe_candidates(archive_roots):
        resolved = resolve_packaged_dev_exe(cand)
        if resolved is not None:
            return resolved

    staged_bin = repo_root / "Saved" / "StagedBuilds" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64"
    for name in ("TheWindsOfMurim.exe", "TheWindsOfMurim-Win64-Test.exe"):
        resolved = resolve_packaged_dev_exe(staged_bin / name)
        if resolved is not None:
            return resolved
    return None


def resolve_packaged_game_root(exe_path: Path) -> Path:
    """Resolve the packaged `<Project>` directory containing `Saved/`."""
    if exe_path.parent.name == "Win64" and len(exe_path.parents) >= 3 and exe_path.parents[1].name == "Binaries":
        return exe_path.parents[2]
    nested = exe_path.parent / "TheWindsOfMurim"
    if nested.is_dir():
        return nested
    return exe_path.parent


def build_ue_launch_command(
    exe_path: Path,
    script_arg: str,
    run_id: str,
    *,
    resolution: Tuple[int, int] = (1920, 1080),
    deterministic: bool = False,
    fps: int = 30,
    seed: int = 20260101,
) -> List[str]:
    """Construct zero-host-input-hijack packaged UE5 launch flags."""
    cmd = [
        str(exe_path),
        f"-PlaytestScript={script_arg}",
        f"-PlaytestRunId={run_id}",
        f"-MurimPlaytestIni=Saved/Playtest/hardened_{run_id}.ini",
        f"-ForceSeed={seed}",
        "-RenderOffscreen",
        "-MurimNoCursorWarp",
        "-unattended",
        "-nosound",
        "-nosplash",
        "-Windowed",
        f"-ResX={int(resolution[0])}",
        f"-ResY={int(resolution[1])}",
        "-ForceRes",
        "-devlog",
        "-stdout",
        "-FullStdOutLogOutput",
    ]
    if deterministic:
        cmd.extend(["-usefixedtimestep", f"-fps={int(fps)}", "-Deterministic"])
    return cmd


def _create_kill_on_close_job() -> Optional[int]:
    """Create a Win32 Job Object that terminates all child processes on handle close."""
    if os.name != "nt" or ctypes.sizeof(ctypes.c_void_p) != 8:
        return None
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    kernel.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    kernel.SetInformationJobObject.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL

    handle = kernel.CreateJobObjectW(None, None)
    if not handle:
        return None
    limits = (ctypes.c_byte * 144)()  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION (x64)
    ctypes.c_uint32.from_buffer(limits, 16).value = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel.SetInformationJobObject(handle, 9, limits, len(limits)):
        kernel.CloseHandle(handle)
        return None
    return int(handle)


def _assign_process_to_job(job_handle: int, proc_handle: int) -> None:
    if os.name != "nt" or not job_handle:
        return
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    kernel.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel.AssignProcessToJobObject(wintypes.HANDLE(job_handle), wintypes.HANDLE(proc_handle))


def _close_win32_handle(handle: Optional[int]) -> None:
    if os.name != "nt" or not handle:
        return
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    kernel.CloseHandle(wintypes.HANDLE(handle))


def run_isolated_ue_process(
    cmd: Sequence[str],
    cwd: Path,
    log_path: Path,
    timeout_sec: float,
) -> ProcessResult:
    """Launch packaged UE5 hidden offscreen with Win32 Job Object and live log streaming."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    timed_out = False
    exit_code = -1

    popen_kwargs: Dict[str, object] = {
        "cwd": str(cwd),
        "stdin": subprocess.DEVNULL,
        "stderr": subprocess.STDOUT,
    }
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = 0  # SW_HIDE
        popen_kwargs["startupinfo"] = startupinfo
        popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    job_handle = _create_kill_on_close_job()
    try:
        with log_path.open("wb") as log_fh:
            popen_kwargs["stdout"] = log_fh
            proc = subprocess.Popen(list(cmd), **popen_kwargs)
            if job_handle:
                _assign_process_to_job(job_handle, int(proc._handle))
            try:
                exit_code = int(proc.wait(timeout=max(1.0, float(timeout_sec))))
            except subprocess.TimeoutExpired:
                timed_out = True
                proc.kill()
                try:
                    proc.wait(timeout=15.0)
                except subprocess.TimeoutExpired:
                    pass
                exit_code = -1
    finally:
        _close_win32_handle(job_handle)

    return ProcessResult(
        exit_code=exit_code,
        elapsed_sec=round(time.monotonic() - start, 3),
        timed_out=timed_out,
        log_path=log_path,
        command=tuple(cmd),
    )


def _select_perf_metrics(telemetry: Dict[str, object], window_name: Optional[str] = None) -> Dict[str, object]:
    """Select the target perf window metrics from C++ telemetry, falling back to top-level."""
    windows = telemetry.get("windows")
    if isinstance(windows, list) and windows:
        if window_name:
            for win in windows:
                if isinstance(win, dict) and win.get("name") == window_name:
                    return win
        if isinstance(windows[-1], dict):
            return windows[-1]
    return telemetry


def _extract_metric_float(primary: Dict[str, object], fallback: Dict[str, object], *keys: str) -> Optional[float]:
    for key in keys:
        for src in (primary, fallback):
            val = src.get(key)
            if _is_finite_number(val):
                return float(val)
    return None


def _round_opt(val: Optional[float], ndigits: int = 3) -> Optional[float]:
    return round(val, ndigits) if val is not None else None


def _int_opt(val: Optional[float]) -> Optional[int]:
    return int(val) if val is not None else None


def _evaluate_perf_and_memory(
    telemetry: Dict[str, object],
    thresholds: HardenedThresholds,
    *,
    window_name: Optional[str] = None,
    require_min_duration_sec: float = 0.0,
) -> Dict[str, object]:
    """Evaluate wall-clock frame time, hitch rate, and net memory growth against thresholds."""
    win = _select_perf_metrics(telemetry, window_name)
    mean_ms = _extract_metric_float(win, telemetry, "meanWallFrameMs", "meanFrameMs")
    wall_dur = _extract_metric_float(win, telemetry, "wallDurationSec")
    hitch_count = _extract_metric_float(win, telemetry, "hitchCount33ms")
    hitches_per_min = _extract_metric_float(win, telemetry, "hitchesPerMinute")
    if hitches_per_min is None and hitch_count is not None and wall_dur and wall_dur > 0.0:
        hitches_per_min = (hitch_count / wall_dur) * 60.0

    mem_base = _extract_metric_float(win, telemetry, "memoryBaselineMiB")
    mem_end = _extract_metric_float(win, telemetry, "memoryEndMiB")
    mem_growth = _extract_metric_float(win, telemetry, "memoryNetGrowthPct")
    if mem_growth is None and mem_base and mem_base > 0.0 and mem_end is not None:
        mem_growth = ((mem_end - mem_base) / mem_base) * 100.0

    reasons: List[str] = []
    if mean_ms is None:
        reasons.append("missing meanWallFrameMs telemetry")
    elif mean_ms > thresholds.max_mean_frame_ms:
        reasons.append(f"meanWallFrameMs={mean_ms:.2f}ms > {thresholds.max_mean_frame_ms:.1f}ms")

    if hitches_per_min is None:
        reasons.append("missing hitchesPerMinute telemetry")
    elif hitches_per_min >= thresholds.max_hitches_per_min:
        reasons.append(f"hitchesPerMinute={hitches_per_min:.2f} >= {thresholds.max_hitches_per_min:.1f}")

    if mem_growth is None:
        reasons.append("missing memoryNetGrowthPct telemetry")
    elif mem_growth >= thresholds.max_memory_growth_pct:
        reasons.append(f"memoryNetGrowthPct={mem_growth:.2f}% >= {thresholds.max_memory_growth_pct:.1f}%")

    if require_min_duration_sec > 0.0 and (wall_dur is None or wall_dur < require_min_duration_sec):
        reasons.append(f"wallDurationSec={wall_dur} < required {require_min_duration_sec:.1f}s")

    return {
        "passed": len(reasons) == 0,
        "wallFrameCount": _int_opt(_extract_metric_float(win, telemetry, "wallFrameCount", "frameCount")) or 0,
        "wallDurationSec": _round_opt(wall_dur),
        "meanWallFrameMs": _round_opt(mean_ms),
        "p50WallFrameMs": _round_opt(_extract_metric_float(win, telemetry, "p50WallFrameMs")),
        "p95WallFrameMs": _round_opt(_extract_metric_float(win, telemetry, "p95WallFrameMs", "p95FrameMs")),
        "p99WallFrameMs": _round_opt(_extract_metric_float(win, telemetry, "p99WallFrameMs")),
        "peakWallFrameMs": _round_opt(_extract_metric_float(win, telemetry, "peakWallFrameMs", "peakFrameMs")),
        "hitchCount33ms": _int_opt(hitch_count),
        "hitchesPerMinute": _round_opt(hitches_per_min),
        "memoryBaselineMiB": _round_opt(mem_base, 2),
        "memoryEndMiB": _round_opt(mem_end, 2),
        "memoryPeakMiB": _round_opt(_extract_metric_float(win, telemetry, "memoryPeakMiB"), 2),
        "memoryNetGrowthPct": _round_opt(mem_growth),
        "vramBaselineMiB": _round_opt(_extract_metric_float(win, telemetry, "vramBaselineMiB"), 2),
        "vramEndMiB": _round_opt(_extract_metric_float(win, telemetry, "vramEndMiB"), 2),
        "vramNetGrowthPct": _round_opt(_extract_metric_float(win, telemetry, "vramNetGrowthPct")),
        "reasons": reasons,
    }


def _evaluate_hero_and_assertions(
    telemetry: Dict[str, object],
    thresholds: HardenedThresholds,
) -> Dict[str, object]:
    """Validate hero liveness, stuck watchdog, missing materials, and C++ script assertions."""
    reasons: List[str] = []
    if telemetry.get("passed") is not True:
        reasons.append("telemetry reported passed=false")

    stuck_count = telemetry.get("stuckEventCount", 0)
    if not isinstance(stuck_count, int) or isinstance(stuck_count, bool):
        stuck_count = 0
    hero = telemetry.get("hero") if isinstance(telemetry.get("hero"), dict) else {}
    hero_stuck = hero.get("stuckEventCount", 0)
    if isinstance(hero_stuck, int) and not isinstance(hero_stuck, bool):
        stuck_count = max(stuck_count, hero_stuck)
    if stuck_count > 0:
        reasons.append(f"stuckEventCount={stuck_count} (> 0)")

    if not hero:
        reasons.append("missing hero telemetry object")
    else:
        if hero.get("active") is not True:
            reasons.append("hero.active is not true")
        if hero.get("hasBody") is not True:
            reasons.append("hero.hasBody is not true")
        rescues = hero.get("rescues", 0)
        if isinstance(rescues, (int, float)) and int(rescues) > 0:
            reasons.append(f"hero.rescues={int(rescues)} (> 0)")
        travel = hero.get("totalTravelCm")
        if not _is_finite_number(travel) or float(travel) < thresholds.min_hero_travel_cm:
            reasons.append(f"hero.totalTravelCm={travel} < {thresholds.min_hero_travel_cm:.1f}cm")

    missing_mats = telemetry.get("missingMaterialCount", 0)
    if isinstance(missing_mats, (int, float)) and int(missing_mats) > 0:
        reasons.append(f"telemetry missingMaterialCount={int(missing_mats)}")

    raw_assertions = telemetry.get("assertions")
    failed_assertions: List[str] = []
    if isinstance(raw_assertions, list):
        for entry in raw_assertions:
            text = str(entry)
            if ": FAIL" in text:
                failed_assertions.append(text)
    if failed_assertions:
        reasons.append(f"failedAssertions={len(failed_assertions)}")

    return {
        "passed": len(reasons) == 0,
        "stuckEventCount": stuck_count,
        "missingMaterialCount": int(missing_mats) if isinstance(missing_mats, (int, float)) else 0,
        "hero": hero,
        "failedAssertions": failed_assertions[:15],
        "reasons": reasons,
    }


def _load_json_dict(path: Path) -> Tuple[Optional[Dict[str, object]], str]:
    if not path.is_file():
        return None, f"missing artifact {path.name}"
    try:
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, f"invalid JSON in {path.name}: {exc}"
    if not isinstance(doc, dict):
        return None, f"expected JSON object in {path.name}"
    return doc, "ok"


def load_baseline_manifest(baselines_dir: Path) -> Tuple[bool, Dict[str, Dict[str, object]], str]:
    """Load and validate SHA-256 baseline MANIFEST.json (schemaVersion 1, <= 64 KiB)."""
    manifest_path = baselines_dir / "MANIFEST.json"
    if not manifest_path.is_file():
        return False, {}, f"missing MANIFEST.json in {baselines_dir.name}"
    raw = manifest_path.read_bytes()
    if len(raw) > MAX_MANIFEST_BYTES:
        return False, {}, f"MANIFEST.json exceeds {MAX_MANIFEST_BYTES} bytes"
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return False, {}, f"invalid MANIFEST.json: {exc}"
    if not isinstance(doc, dict) or doc.get("schemaVersion") != 1 or isinstance(doc.get("schemaVersion"), bool):
        return False, {}, "MANIFEST.json missing integer schemaVersion == 1"
    entries_raw = doc.get("entries")
    if not isinstance(entries_raw, list) or not entries_raw:
        return False, {}, "MANIFEST.json missing non-empty entries list"
    entries: Dict[str, Dict[str, object]] = {}
    for idx, item in enumerate(entries_raw):
        if not isinstance(item, dict):
            return False, {}, f"MANIFEST.json entry #{idx} is not an object"
        fname = item.get("filename")
        sha = item.get("sha256")
        w, h = item.get("width"), item.get("height")
        if not isinstance(fname, str) or not fname or Path(fname).name != fname or ".." in fname:
            return False, {}, f"MANIFEST.json entry #{idx} invalid filename"
        if not isinstance(sha, str) or not SHA256_RE.match(sha.lower()):
            return False, {}, f"MANIFEST.json entry {fname} invalid sha256"
        if not isinstance(w, int) or not isinstance(h, int) or isinstance(w, bool) or isinstance(h, bool) or w <= 0 or h <= 0:
            return False, {}, f"MANIFEST.json entry {fname} invalid dimensions"
        entries[fname] = {"filename": fname, "sha256": sha.lower(), "width": w, "height": h}
    return True, entries, "ok"


def write_baseline_manifest(
    baselines_dir: Path,
    captures_dir: Path,
    waypoints: Sequence[CaptureWaypoint],
    *,
    commit_sha: str,
    preset: str,
    resolution: Tuple[int, int],
) -> Path:
    """Copy verified capture PNGs into baselines_dir and write SHA-256 MANIFEST.json."""
    baselines_dir.mkdir(parents=True, exist_ok=True)
    entries: List[Dict[str, object]] = []
    for wp in waypoints:
        src = captures_dir / wp.filename
        if not src.is_file():
            raise ValueError(f"cannot write baseline; missing capture {wp.filename}")
        dst = baselines_dir / wp.filename
        shutil.copy2(src, dst)
        w, h = read_png_ihdr_dimensions(dst)
        entries.append({
            "filename": wp.filename,
            "waypoint": wp.name,
            "district": wp.district,
            "condition": wp.condition,
            "sha256": compute_sha256(dst),
            "width": w,
            "height": h,
        })
    manifest = {
        "schemaVersion": 1,
        "approvedCommitSha": commit_sha,
        "preset": preset,
        "resolution": [int(resolution[0]), int(resolution[1])],
        "entries": entries,
    }
    manifest_path = baselines_dir / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    return manifest_path


def _verify_single_waypoint_capture(
    wp: CaptureWaypoint,
    captures_dir: Path,
    baselines_dir: Path,
    diffs_dir: Path,
    *,
    expected_size: Tuple[int, int],
    thresholds: HardenedThresholds,
    manifest_entries: Optional[Dict[str, Dict[str, object]]],
    enforce_baselines: bool,
    repo_root: Path,
) -> Dict[str, object]:
    """Validate frame integrity, sidecar metadata, and baseline visual diff for one waypoint."""
    cand_path = captures_dir / wp.filename
    meta_path = cand_path.with_suffix(".meta.json")
    meta: Optional[Dict[str, object]] = None
    reasons: List[str] = []

    if not cand_path.is_file():
        reasons.append(f"missing capture PNG {wp.filename}")
        diff_out = diffs_dir / f"{wp.name}__{wp.condition}_diff.png"
        base_path = baselines_dir / wp.filename
        generate_visual_diff(
            base_path if base_path.is_file() else None,
            None,
            diff_out,
            waypoint_name=f"{wp.name} ({wp.condition})",
            failure_reasons=reasons,
        )
        return {
            "waypoint": wp.name,
            "district": wp.district,
            "condition": wp.condition,
            "filename": wp.filename,
            "captured": False,
            "passed": False,
            "integrity": {"passed": False, "corrupted": True, "blank": False, "missingMaterial": False, "reasons": reasons},
            "visualDiff": None,
            "diffArtifact": sanitize_path_for_report(diff_out, repo_root),
            "reasons": reasons,
        }

    if meta_path.is_file():
        meta, meta_err = _load_json_dict(meta_path)
        if meta is None:
            reasons.append(meta_err)
    else:
        reasons.append(f"missing sidecar {meta_path.name}")

    integrity = check_frame_integrity(cand_path, expected_size=expected_size, meta=meta)
    if not integrity["passed"]:
        reasons.extend(str(r) for r in integrity["reasons"])

    visual_diff: Optional[Dict[str, object]] = None
    base_path = baselines_dir / wp.filename
    if enforce_baselines:
        if not base_path.is_file():
            reasons.append(f"missing baseline PNG {wp.filename}")
        elif manifest_entries is None or wp.filename not in manifest_entries:
            reasons.append(f"missing baseline MANIFEST.json entry for {wp.filename}")
        else:
            entry = manifest_entries[wp.filename]
            actual_sha = compute_sha256(base_path)
            if actual_sha != entry["sha256"]:
                reasons.append(f"baseline SHA-256 mismatch for {wp.filename}")
            else:
                try:
                    base_rgb, _ = decode_verified_png_rgb(base_path)
                    cand_rgb, _ = decode_verified_png_rgb(cand_path)
                    visual_diff = compare_rgb_arrays(
                        base_rgb,
                        cand_rgb,
                        min_ssim=thresholds.min_ssim,
                        max_changed_pixel_pct=thresholds.max_changed_pixel_pct,
                    )
                    if not visual_diff["passed"]:
                        reasons.append(str(visual_diff["reason"]))
                except (OSError, ValueError) as exc:
                    reasons.append(f"visual comparison failed: {exc}")

    diff_rel: Optional[str] = None
    if reasons:
        diff_out = diffs_dir / f"{wp.name}__{wp.condition}_diff.png"
        generate_visual_diff(
            base_path if base_path.is_file() else None,
            cand_path if cand_path.is_file() else None,
            diff_out,
            waypoint_name=f"{wp.name} ({wp.condition})",
            metrics=visual_diff,
            failure_reasons=reasons,
        )
        diff_rel = sanitize_path_for_report(diff_out, repo_root)

    return {
        "waypoint": wp.name,
        "district": wp.district,
        "condition": wp.condition,
        "filename": wp.filename,
        "captured": True,
        "passed": len(reasons) == 0,
        "integrity": integrity,
        "visualDiff": visual_diff,
        "diffArtifact": diff_rel,
        "reasons": reasons,
    }


def _tally_sweep_results(results: Sequence[Dict[str, object]]) -> Tuple[int, int, int, int, int, List[str]]:
    captured = 0
    passed = 0
    blank = 0
    corrupted = 0
    missing_mat = 0
    diffs: List[str] = []
    for res in results:
        captured += int(bool(res["captured"]))
        passed += int(bool(res["passed"]))
        integ = res["integrity"]
        blank += int(bool(integ["blank"]))
        corrupted += int(bool(integ["corrupted"]))
        missing_mat += int(bool(integ["missingMaterial"]))
        if res["diffArtifact"]:
            diffs.append(str(res["diffArtifact"]))
    return captured, passed, blank, corrupted, missing_mat, diffs


def evaluate_capture_sweep_artifacts(
    captures_dir: Path,
    log_path: Path,
    baselines_dir: Path,
    diffs_dir: Path,
    *,
    waypoints: Sequence[CaptureWaypoint] = DEFAULT_SWEEP_WAYPOINTS,
    resolution: Tuple[int, int] = (1920, 1080),
    thresholds: HardenedThresholds = HardenedThresholds(),
    exit_code: int = 0,
    timed_out: bool = False,
    elapsed_sec: float = 0.0,
    enforce_baselines: bool = True,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, object]:
    """Audit capture sweep log, 100% waypoint capture, integrity, and visual diffs."""
    log_audit = audit_log_file(log_path, exit_code=exit_code, timed_out=timed_out, repo_root=repo_root)
    manifest_ok, manifest_entries, manifest_msg = (
        load_baseline_manifest(baselines_dir) if enforce_baselines else (True, None, "not_required")
    )
    results = [
        _verify_single_waypoint_capture(
            wp,
            captures_dir,
            baselines_dir,
            diffs_dir,
            expected_size=resolution,
            thresholds=thresholds,
            manifest_entries=manifest_entries,
            enforce_baselines=enforce_baselines,
            repo_root=repo_root,
        )
        for wp in waypoints
    ]
    captured_count, passed_count, blank_count, corrupted_count, missing_mat_count, diff_artifacts = _tally_sweep_results(
        results
    )
    mat_doc, _ = _load_json_dict(captures_dir / "HP-SWEEP-materials.json")
    raw_audit_missing = mat_doc.get("missingMaterialCount", 0) if isinstance(mat_doc, dict) else 0
    audit_missing = int(raw_audit_missing) if _is_finite_number(raw_audit_missing) else 0

    reasons: List[str] = []
    if not log_audit["passed"]:
        reasons.extend(f"log:{r}" for r in log_audit["reasons"])
    if enforce_baselines and not manifest_ok:
        reasons.append(f"baselineManifest:{manifest_msg}")
    if captured_count != len(waypoints):
        reasons.append(f"captured {captured_count}/{len(waypoints)} waypoints")
    if blank_count > 0 or corrupted_count > 0:
        reasons.append(f"blankFrames={blank_count}, corruptedFrames={corrupted_count}")
    if missing_mat_count > 0 or audit_missing > 0:
        reasons.append(f"missingMaterialFrames={missing_mat_count}, auditMissing={audit_missing}")
    if passed_count != len(waypoints):
        reasons.append(f"failedWaypoints={len(waypoints) - passed_count}")

    return {
        "passed": len(reasons) == 0,
        "elapsedSec": round(elapsed_sec, 3),
        "expectedWaypoints": len(waypoints),
        "capturedWaypoints": captured_count,
        "passedWaypoints": passed_count,
        "blankFrames": blank_count,
        "corruptedFrames": corrupted_count,
        "missingMaterialFrames": missing_mat_count,
        "auditMissingMaterialCount": audit_missing,
        "baselineManifestOk": manifest_ok,
        "baselineManifestMessage": manifest_msg,
        "logAudit": log_audit,
        "waypoints": results,
        "diffArtifacts": diff_artifacts,
        "reasons": reasons,
    }


def evaluate_critical_path_run_artifacts(
    run_index: int,
    run_dir: Path,
    log_path: Path,
    *,
    thresholds: HardenedThresholds = HardenedThresholds(),
    exit_code: int = 0,
    timed_out: bool = False,
    elapsed_sec: float = 0.0,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, object]:
    """Audit one critical-path run's log, telemetry, perf, memory, and hero watchdog."""
    check_id = f"HP-CRIT-{run_index:02d}"
    log_audit = audit_log_file(log_path, exit_code=exit_code, timed_out=timed_out, repo_root=repo_root)
    tel_doc, tel_err = _load_json_dict(run_dir / f"{check_id}-telemetry.json")

    reasons: List[str] = []
    if not log_audit["passed"]:
        reasons.extend(f"log:{r}" for r in log_audit["reasons"])

    perf_eval: Dict[str, object] = {"passed": False, "reasons": [tel_err]}
    hero_eval: Dict[str, object] = {"passed": False, "reasons": [tel_err]}
    if tel_doc is None:
        reasons.append(tel_err)
    else:
        perf_eval = _evaluate_perf_and_memory(tel_doc, thresholds, window_name="critical_path")
        hero_eval = _evaluate_hero_and_assertions(tel_doc, thresholds)
        if not perf_eval["passed"]:
            reasons.extend(f"perf:{r}" for r in perf_eval["reasons"])
        if not hero_eval["passed"]:
            reasons.extend(f"hero:{r}" for r in hero_eval["reasons"])

    return {
        "runIndex": run_index,
        "checkId": check_id,
        "passed": len(reasons) == 0,
        "elapsedSec": round(elapsed_sec, 3),
        "logAudit": log_audit,
        "performance": perf_eval,
        "heroCheck": hero_eval,
        "reasons": reasons,
    }


def evaluate_soak_artifacts(
    soak_dir: Path,
    log_path: Path,
    *,
    thresholds: HardenedThresholds = HardenedThresholds(),
    exit_code: int = 0,
    timed_out: bool = False,
    elapsed_sec: float = 0.0,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, object]:
    """Audit a 5-minute soak run's log, sustained frame time, hitches, memory growth, and hero health."""
    log_audit = audit_log_file(log_path, exit_code=exit_code, timed_out=timed_out, repo_root=repo_root)
    tel_doc, tel_err = _load_json_dict(soak_dir / "HP-SOAK-telemetry.json")

    reasons: List[str] = []
    if not log_audit["passed"]:
        reasons.extend(f"log:{r}" for r in log_audit["reasons"])

    perf_eval: Dict[str, object] = {"passed": False, "reasons": [tel_err]}
    hero_eval: Dict[str, object] = {"passed": False, "reasons": [tel_err]}
    if tel_doc is None:
        reasons.append(tel_err)
    else:
        perf_eval = _evaluate_perf_and_memory(
            tel_doc,
            thresholds,
            window_name="soak_5min",
            require_min_duration_sec=thresholds.min_soak_duration_sec,
        )
        hero_eval = _evaluate_hero_and_assertions(tel_doc, thresholds)
        if not perf_eval["passed"]:
            reasons.extend(f"perf:{r}" for r in perf_eval["reasons"])
        if not hero_eval["passed"]:
            reasons.extend(f"hero:{r}" for r in hero_eval["reasons"])

    return {
        "checkId": "HP-SOAK",
        "passed": len(reasons) == 0,
        "elapsedSec": round(elapsed_sec, 3),
        "logAudit": log_audit,
        "performance": perf_eval,
        "heroCheck": hero_eval,
        "reasons": reasons,
    }


def _stage_and_run_script(
    exe_path: Path,
    script_data: Dict[str, object],
    dest_dir: Path,
    log_path: Path,
    *,
    deterministic: bool,
    timeout_sec: float,
    runner: ProcessRunner,
) -> ProcessResult:
    """Stage script under packaged game's Saved/, execute UE5 offscreen, and copy outputs to dest_dir."""
    game_root = resolve_packaged_game_root(exe_path)
    packaged_captures = game_root / "Saved" / "PlaytestCaptures"
    packaged_scripts = game_root / "Saved" / "PlaytestHardened" / "scripts"
    packaged_scripts.mkdir(parents=True, exist_ok=True)
    dest_dir.mkdir(parents=True, exist_ok=True)

    check_id = str(script_data.get("id", "HP"))
    run_id = f"{check_id}_{uuid.uuid4().hex[:8]}"
    script_file = packaged_scripts / f"{run_id}.json"
    script_file.write_text(serialize_script_compact(script_data), encoding="utf-8", newline="\n")

    evidence = [str(item) for item in (script_data.get("evidence") or []) if isinstance(item, str)]
    copy_names = list(evidence)
    for name in evidence:
        if name.lower().endswith(".png"):
            copy_names.append(str(Path(name).with_suffix(".meta.json")))

    for name in copy_names:
        for folder in (packaged_captures, dest_dir):
            stale = folder / name
            if stale.is_file():
                stale.unlink()

    res_raw = script_data.get("resolution", [1920, 1080])
    resolution = (int(res_raw[0]), int(res_raw[1])) if isinstance(res_raw, list) and len(res_raw) == 2 else (1920, 1080)
    script_arg = script_file.relative_to(game_root).as_posix()
    cmd = build_ue_launch_command(
        exe_path,
        script_arg,
        run_id,
        resolution=resolution,
        deterministic=deterministic,
    )
    proc_res = runner(cmd, game_root, log_path, timeout_sec)

    for name in copy_names:
        src = packaged_captures / name
        if src.is_file():
            dst = dest_dir / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    return proc_res


def _git_head_sha(repo_root: Path) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return "unknown"


def _write_sanitized_report(report_path: Path, payload: Dict[str, object], repo_root: Path) -> Dict[str, object]:
    """Sanitize every string in payload, assert zero PII leaks, and write JSON report."""
    sanitized = sanitize_report_tree(payload, repo_root)
    assert isinstance(sanitized, dict)
    encoded = json.dumps(sanitized, indent=2) + "\n"
    leaks = find_pii_leaks(encoded)
    if leaks:
        raise ValueError(f"Refusing to emit report containing local user path/PII: {leaks[0]}")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(encoded, encoding="utf-8", newline="\n")
    return sanitized


def _evaluate_critical_criteria(
    critical_runs: Sequence[Dict[str, object]],
    thresholds: HardenedThresholds,
) -> Tuple[bool, bool, bool, List[str]]:
    stability_ok = True
    perf_ok = True
    memory_ok = True
    failures: List[str] = []
    if not critical_runs:
        return stability_ok, perf_ok, memory_ok, failures
    passed_crit = sum(1 for r in critical_runs if r["passed"])
    if len(critical_runs) < thresholds.required_consecutive_runs or passed_crit != len(critical_runs):
        stability_ok = False
        failures.append(
            f"criticalPath stability failed: {passed_crit}/{len(critical_runs)} green "
            f"(required {thresholds.required_consecutive_runs}/{thresholds.required_consecutive_runs})"
        )
    for run in critical_runs:
        perf_reasons = [str(x) for x in run["performance"]["reasons"]]
        if any("memory" in x.lower() for x in perf_reasons):
            memory_ok = False
        if any("memory" not in x.lower() for x in perf_reasons):
            perf_ok = False
        if not run["passed"]:
            failures.extend(f"{run['checkId']}: {msg}" for msg in run["reasons"])
    return stability_ok, perf_ok, memory_ok, failures


def _collect_audits(
    critical_runs: Sequence[Dict[str, object]],
    sweep_result: Optional[Dict[str, object]],
    soak_result: Optional[Dict[str, object]],
) -> List[Tuple[str, Dict[str, object]]]:
    audits = [(str(r["checkId"]), r["logAudit"]) for r in critical_runs]
    if sweep_result is not None and isinstance(sweep_result.get("logAudit"), dict):
        audits.append(("HP-SWEEP", sweep_result["logAudit"]))
    if soak_result is not None and isinstance(soak_result.get("logAudit"), dict):
        audits.append(("HP-SOAK", soak_result["logAudit"]))
    return audits


def _evaluate_soak_criteria(
    soak_result: Optional[Dict[str, object]],
) -> Tuple[bool, bool, bool, bool, List[str]]:
    if soak_result is None or bool(soak_result.get("passed")):
        return True, True, True, True, []
    soak_reasons = [str(x) for x in soak_result.get("reasons", [])]
    mem_ok = not any("memory" in x.lower() for x in soak_reasons)
    perf_ok = not any("frame" in x.lower() or "hitch" in x.lower() for x in soak_reasons)
    stab_ok = not any("log:" in x.lower() or "hero:" in x.lower() for x in soak_reasons)
    return False, stab_ok, perf_ok, mem_ok, [f"soak: {msg}" for msg in soak_reasons]


def _build_pipeline_report(
    *,
    mode: str,
    total_elapsed_sec: float,
    thresholds: HardenedThresholds,
    critical_runs: List[Dict[str, object]],
    sweep_result: Optional[Dict[str, object]],
    soak_result: Optional[Dict[str, object]],
    enforce_budget: bool,
    repo_root: Path,
) -> Dict[str, object]:
    """Assemble the single machine-readable pass/fail JSON report."""
    stability_ok, perf_ok, memory_ok, failures = _evaluate_critical_criteria(critical_runs, thresholds)
    diff_artifacts: List[str] = []

    sweep_ok = True
    if sweep_result is not None:
        sweep_ok = bool(sweep_result["passed"])
        diff_artifacts.extend(str(p) for p in sweep_result.get("diffArtifacts", []))
        if not sweep_ok:
            failures.extend(f"sweep: {msg}" for msg in sweep_result.get("reasons", []))

    if not critical_runs and sweep_result is None and soak_result is None:
        failures.append("no playtest, capture sweep, or soak artifacts were evaluated")

    soak_ok, soak_stab, soak_perf, soak_mem, soak_failures = _evaluate_soak_criteria(soak_result)
    stability_ok = stability_ok and soak_stab
    perf_ok = perf_ok and soak_perf
    memory_ok = memory_ok and soak_mem
    failures.extend(soak_failures)

    budget_ok = (not enforce_budget) or (total_elapsed_sec < thresholds.budget_sec)
    if not budget_ok:
        failures.append(f"speed budget exceeded: {total_elapsed_sec:.1f}s >= {thresholds.budget_sec:.1f}s")

    all_passed = stability_ok and perf_ok and memory_ok and sweep_ok and soak_ok and budget_ok and not failures
    return {
        "schemaVersion": HARDENED_SCHEMA_VERSION,
        "mode": mode,
        "status": "PASS" if all_passed else "FAIL",
        "passed": all_passed,
        "hostInputIsolated": True,
        "timestampUtc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "gitCommit": _git_head_sha(repo_root),
        "totalElapsedSec": round(total_elapsed_sec, 3),
        "budgetSec": thresholds.budget_sec,
        "budgetPassed": budget_ok,
        "thresholds": {
            "requiredConsecutiveRuns": thresholds.required_consecutive_runs,
            "maxMeanFrameMs": thresholds.max_mean_frame_ms,
            "maxHitchesPerMin": thresholds.max_hitches_per_min,
            "maxMemoryGrowthPct": thresholds.max_memory_growth_pct,
            "minSsim": thresholds.min_ssim,
            "maxChangedPixelPct": thresholds.max_changed_pixel_pct,
            "budgetSec": thresholds.budget_sec,
            "minSoakDurationSec": thresholds.min_soak_duration_sec,
        },
        "criteria": {
            "stability": stability_ok,
            "performance": perf_ok,
            "memory": memory_ok,
            "captureSweep": sweep_ok,
            "soak": soak_ok,
            "speedBudget": budget_ok,
        },
        "logSummary": summarize_log_audits(_collect_audits(critical_runs, sweep_result, soak_result)),
        "criticalPathRuns": critical_runs,
        "captureSweep": sweep_result,
        "soak": soak_result,
        "diffArtifacts": diff_artifacts,
        "failures": failures,
    }


def _load_external_soak_report(path: Path) -> Dict[str, object]:
    doc, err = _load_json_dict(path)
    if doc is None:
        return {"passed": False, "reasons": [f"external soak report error: {err}"]}
    if isinstance(doc.get("soak"), dict):
        return doc["soak"]
    return doc


def _run_verify_only_stage(
    out_dir: Path,
    baselines_dir: Path,
    *,
    runs: int,
    resolution: Tuple[int, int],
    soak_report_path: Optional[Path],
    thresholds: HardenedThresholds,
    waypoints: Sequence[CaptureWaypoint],
    repo_root: Path,
) -> Tuple[List[Dict[str, object]], Optional[Dict[str, object]], Optional[Dict[str, object]]]:
    diffs_dir = out_dir / "diffs"
    logs_dir = out_dir / "logs"
    critical_runs: List[Dict[str, object]] = []
    for idx in range(1, runs + 1):
        run_dir = out_dir / f"crit_{idx:02d}"
        log_path = logs_dir / f"crit_{idx:02d}.log"
        if run_dir.is_dir() or log_path.is_file():
            critical_runs.append(
                evaluate_critical_path_run_artifacts(
                    idx, run_dir, log_path, thresholds=thresholds, repo_root=repo_root
                )
            )
    sweep_result: Optional[Dict[str, object]] = None
    sweep_dir = out_dir / "sweep"
    sweep_log = logs_dir / "sweep.log"
    if sweep_dir.is_dir() or sweep_log.is_file():
        sweep_result = evaluate_capture_sweep_artifacts(
            sweep_dir,
            sweep_log,
            baselines_dir,
            diffs_dir,
            waypoints=waypoints,
            resolution=resolution,
            thresholds=thresholds,
            enforce_baselines=True,
            repo_root=repo_root,
        )
    soak_result: Optional[Dict[str, object]] = None
    if soak_report_path is not None:
        soak_result = _load_external_soak_report(soak_report_path)
    elif (out_dir / "soak").is_dir() or (logs_dir / "soak.log").is_file():
        soak_result = evaluate_soak_artifacts(
            out_dir / "soak", logs_dir / "soak.log", thresholds=thresholds, repo_root=repo_root
        )
    return critical_runs, sweep_result, soak_result


def _run_critical_path_stage(
    exe_path: Path,
    out_dir: Path,
    *,
    runs: int,
    preset: str,
    resolution: Tuple[int, int],
    thresholds: HardenedThresholds,
    runner: ProcessRunner,
    repo_root: Path,
) -> List[Dict[str, object]]:
    logs_dir = out_dir / "logs"
    results: List[Dict[str, object]] = []
    for idx in range(1, runs + 1):
        run_dir = out_dir / f"crit_{idx:02d}"
        log_path = logs_dir / f"crit_{idx:02d}.log"
        script = build_critical_path_script(run_index=idx, preset=preset, resolution=resolution)
        proc = _stage_and_run_script(
            exe_path, script, run_dir, log_path, deterministic=False, timeout_sec=120.0, runner=runner
        )
        results.append(
            evaluate_critical_path_run_artifacts(
                idx,
                run_dir,
                log_path,
                thresholds=thresholds,
                exit_code=proc.exit_code,
                timed_out=proc.timed_out,
                elapsed_sec=proc.elapsed_sec,
                repo_root=repo_root,
            )
        )
    return results


def _run_sweep_stage(
    exe_path: Path,
    out_dir: Path,
    baselines_dir: Path,
    *,
    preset: str,
    resolution: Tuple[int, int],
    update_baselines: bool,
    thresholds: HardenedThresholds,
    waypoints: Sequence[CaptureWaypoint],
    runner: ProcessRunner,
    repo_root: Path,
) -> Dict[str, object]:
    sweep_dir = out_dir / "sweep"
    sweep_log = out_dir / "logs" / "sweep.log"
    sweep_script = build_capture_sweep_script(waypoints=waypoints, preset=preset, resolution=resolution)
    proc = _stage_and_run_script(
        exe_path, sweep_script, sweep_dir, sweep_log, deterministic=True, timeout_sec=180.0, runner=runner
    )
    sweep_result = evaluate_capture_sweep_artifacts(
        sweep_dir,
        sweep_log,
        baselines_dir,
        out_dir / "diffs",
        waypoints=waypoints,
        resolution=resolution,
        thresholds=thresholds,
        exit_code=proc.exit_code,
        timed_out=proc.timed_out,
        elapsed_sec=proc.elapsed_sec,
        enforce_baselines=not update_baselines,
        repo_root=repo_root,
    )
    if update_baselines and sweep_result["passed"]:
        write_baseline_manifest(
            baselines_dir,
            sweep_dir,
            waypoints,
            commit_sha=_git_head_sha(repo_root),
            preset=preset,
            resolution=resolution,
        )
    return sweep_result


def _run_soak_stage(
    exe_path: Path,
    out_dir: Path,
    *,
    duration_sec: int,
    preset: str,
    resolution: Tuple[int, int],
    thresholds: HardenedThresholds,
    runner: ProcessRunner,
    repo_root: Path,
) -> Dict[str, object]:
    soak_dir = out_dir / "soak"
    soak_log = out_dir / "logs" / "soak.log"
    soak_script = build_soak_script(duration_sec=duration_sec, preset=preset, resolution=resolution)
    soak_thresholds = HardenedThresholds(
        required_consecutive_runs=thresholds.required_consecutive_runs,
        max_mean_frame_ms=thresholds.max_mean_frame_ms,
        max_hitches_per_min=thresholds.max_hitches_per_min,
        max_memory_growth_pct=thresholds.max_memory_growth_pct,
        min_ssim=thresholds.min_ssim,
        max_changed_pixel_pct=thresholds.max_changed_pixel_pct,
        budget_sec=thresholds.budget_sec,
        min_soak_duration_sec=min(thresholds.min_soak_duration_sec, duration_sec * 0.85),
        min_hero_travel_cm=thresholds.min_hero_travel_cm,
    )
    proc = _stage_and_run_script(
        exe_path, soak_script, soak_dir, soak_log, deterministic=False, timeout_sec=duration_sec + 180.0, runner=runner
    )
    return evaluate_soak_artifacts(
        soak_dir,
        soak_log,
        thresholds=soak_thresholds,
        exit_code=proc.exit_code,
        timed_out=proc.timed_out,
        elapsed_sec=proc.elapsed_sec,
        repo_root=repo_root,
    )


def run_pipeline(
    *,
    mode: str,
    exe_path: Optional[Path],
    out_dir: Path,
    baselines_dir: Path,
    report_path: Path,
    runs: int = 3,
    preset: str = "High",
    resolution: Tuple[int, int] = (1920, 1080),
    soak_seconds: int = 0,
    soak_report_path: Optional[Path] = None,
    update_baselines: bool = False,
    thresholds: HardenedThresholds = HardenedThresholds(),
    waypoints: Sequence[CaptureWaypoint] = DEFAULT_SWEEP_WAYPOINTS,
    runner: ProcessRunner = run_isolated_ue_process,
    repo_root: Path = REPO_ROOT,
) -> Tuple[int, Dict[str, object]]:
    """Execute the requested hardened playtest mode and emit a sanitized JSON report."""
    started = time.monotonic()
    critical_runs: List[Dict[str, object]] = []
    sweep_result: Optional[Dict[str, object]] = None
    soak_result: Optional[Dict[str, object]] = None

    if mode == "verify-only":
        critical_runs, sweep_result, soak_result = _run_verify_only_stage(
            out_dir,
            baselines_dir,
            runs=runs,
            resolution=resolution,
            soak_report_path=soak_report_path,
            thresholds=thresholds,
            waypoints=waypoints,
            repo_root=repo_root,
        )
    else:
        if exe_path is None:
            raise FileNotFoundError("Packaged Win64 Development executable not found (Shipping builds are rejected).")
        if mode == "pipeline":
            critical_runs = _run_critical_path_stage(
                exe_path,
                out_dir,
                runs=runs,
                preset=preset,
                resolution=resolution,
                thresholds=thresholds,
                runner=runner,
                repo_root=repo_root,
            )
        if mode in ("pipeline", "sweep"):
            sweep_result = _run_sweep_stage(
                exe_path,
                out_dir,
                baselines_dir,
                preset=preset,
                resolution=resolution,
                update_baselines=update_baselines,
                thresholds=thresholds,
                waypoints=waypoints,
                runner=runner,
                repo_root=repo_root,
            )
        if mode == "soak" or (mode == "pipeline" and soak_seconds > 0):
            soak_result = _run_soak_stage(
                exe_path,
                out_dir,
                duration_sec=soak_seconds if soak_seconds > 0 else 300,
                preset=preset,
                resolution=resolution,
                thresholds=thresholds,
                runner=runner,
                repo_root=repo_root,
            )
        elif soak_report_path is not None:
            soak_result = _load_external_soak_report(soak_report_path)

    enforce_budget = mode == "pipeline" and soak_seconds <= 0
    report = _build_pipeline_report(
        mode=mode,
        total_elapsed_sec=time.monotonic() - started,
        thresholds=thresholds,
        critical_runs=critical_runs,
        sweep_result=sweep_result,
        soak_result=soak_result,
        enforce_budget=enforce_budget,
        repo_root=repo_root,
    )
    sanitized = _write_sanitized_report(report_path, report, repo_root)
    return (0 if sanitized["passed"] else 1), sanitized


def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the hardened packaged Win64 Development playtest & capture sweep pipeline."
    )
    parser.add_argument(
        "--mode",
        choices=("pipeline", "soak", "sweep", "verify-only"),
        default="pipeline",
        help="Execution mode (default: pipeline = 3x critical-path + deterministic capture sweep).",
    )
    parser.add_argument("--exe", default=None, help="Path to packaged Win64 Development/Test executable.")
    parser.add_argument("--runs", type=int, default=3, help="Number of consecutive critical-path runs (default: 3).")
    parser.add_argument("--preset", choices=("Low", "Medium", "High", "Epic"), default="High")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--budget-sec", type=float, default=300.0, help="Total standard pipeline time budget in seconds.")
    parser.add_argument(
        "--wait-for-gpu-idle",
        type=float,
        default=0.0,
        help="Optional seconds to wait (before budget timer starts) for foreign UE/game processes to exit.",
    )
    parser.add_argument("--soak-seconds", type=int, default=0, help="Soak duration in seconds (default 300 in --mode soak).")
    parser.add_argument("--soak-report", type=Path, default=None, help="Optional pre-verified soak JSON report to include.")
    parser.add_argument("--update-baselines", action="store_true", help="Write verified sweep PNGs + SHA-256 MANIFEST.json.")
    parser.add_argument("--out-dir", type=Path, default=REPO_ROOT / DEFAULT_OUT_REL)
    parser.add_argument("--baselines-dir", type=Path, default=REPO_ROOT / DEFAULT_BASELINES_REL)
    parser.add_argument("--report", type=Path, default=REPO_ROOT / DEFAULT_REPORT_REL)
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parse_args(argv)
    if args.runs < 1:
        print("ERROR: --runs must be >= 1", file=sys.stderr)
        return 2
    if args.width < 640 or args.height < 360:
        print("ERROR: --width/--height must be >= 640x360", file=sys.stderr)
        return 2

    exe_path: Optional[Path] = None
    if args.mode != "verify-only":
        exe_path = discover_packaged_exe(args.exe, repo_root=REPO_ROOT)
        if exe_path is None:
            print(
                "BLOCKED: Packaged Win64 Development/Test executable not found "
                "(Shipping builds are rejected). Pass --exe or set MURIM_TEST_EXE.",
                file=sys.stderr,
            )
            return 2

    if args.mode != "verify-only" and args.wait_for_gpu_idle > 0.0:
        wait_for_gpu_idle(float(args.wait_for_gpu_idle))

    soak_sec = args.soak_seconds if args.soak_seconds > 0 else (300 if args.mode == "soak" else 0)
    thresholds = HardenedThresholds(
        required_consecutive_runs=args.runs if args.mode == "pipeline" else 3,
        budget_sec=float(args.budget_sec),
    )
    code, report = run_pipeline(
        mode=args.mode,
        exe_path=exe_path,
        out_dir=args.out_dir,
        baselines_dir=args.baselines_dir,
        report_path=args.report,
        runs=args.runs,
        preset=args.preset,
        resolution=(args.width, args.height),
        soak_seconds=soak_sec,
        soak_report_path=args.soak_report,
        update_baselines=bool(args.update_baselines),
        thresholds=thresholds,
        repo_root=REPO_ROOT,
    )
    rel_report = sanitize_path_for_report(args.report, REPO_ROOT)
    print(
        f"[HARDENED-PLAYTEST] {report['status']} mode={args.mode} "
        f"elapsed={report['totalElapsedSec']}s report={rel_report}",
        flush=True,
    )
    for fail in report.get("failures", []):
        print(f"  [FAIL] {fail}", file=sys.stderr, flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
