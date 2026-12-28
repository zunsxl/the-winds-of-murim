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
    PNG_DECODE_ERRORS,
    check_frame_integrity,
    compare_rgb_arrays,
    compute_sha256,
    decode_verified_png_rgb,
    generate_visual_diff,
    read_png_ihdr_dimensions,
    validate_capture_sidecar,
)
from tests.playtest.hardened.log_auditor import (  # noqa: E402
    audit_log_file,
    find_pii_leaks,
    sanitize_path_for_report,
    sanitize_report_tree,
    summarize_log_audits,
)
from tests.playtest.hardened.provenance import (  # noqa: E402
    check_build_provenance_consistency,
    collect_build_provenance,
    git_head_sha,
    load_package_receipt,
    revalidate_external_soak_report,
    validate_material_audit_dict,
)
from tests.playtest.hardened.scenarios import (  # noqa: E402
    CaptureWaypoint,
    DEFAULT_SWEEP_WAYPOINTS,
    SWEEP_CONDITIONS,
    TICKS_PER_HOUR,
    build_capture_sweep_script,
    build_critical_path_script,
    build_soak_script,
    serialize_script_compact,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
MAX_MANIFEST_BYTES = 65536
MAX_CERTIFIED_BUDGET_SEC = 300.0
MEAN_FRAME_CONSISTENCY_TOL_MS = 0.25
GPU_CONTENDER_PREFIXES = ("thewindsofmurim", "unrealeditor")
WEATHER_NAME_BY_CODE: Dict[int, str] = {0: "Clear", 1: "OvercastMist", 2: "Rain", 3: "Snow"}
REQUIRED_ISOLATION_FLAGS: Tuple[str, ...] = ("-RenderOffscreen", "-MurimNoCursorWarp", "-unattended")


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
    min_soak_duration_sec: float = 300.0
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


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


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
    seen: set[Path] = set()
    found: List[Path] = []
    for root in search_roots:
        if not root.is_dir():
            continue
        for archive_dir in root.glob("archive-*"):
            exe = archive_dir / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim.exe"
            if exe.is_file() and not _is_shipping_exe(exe):
                resolved = exe.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(exe)
    found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return found


def discover_packaged_exe(explicit_exe: Optional[str], repo_root: Path = REPO_ROOT) -> Optional[Path]:
    """Auto-discover a packaged Win64 Development/Test executable, preferring package.json receipt match."""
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

    receipt = load_package_receipt(repo_root)
    expected_sha: Optional[str] = None
    if isinstance(receipt, dict):
        raw_sha = str(receipt.get("gameModuleSha256", "")).lower()
        if SHA256_RE.match(raw_sha):
            expected_sha = raw_sha
        raw_archive = receipt.get("archiveDir") or receipt.get("archivePath")
        if isinstance(raw_archive, str) and raw_archive.strip():
            archive_roots.insert(0, Path(raw_archive).parent)

    archive_roots.append(Path("E:/twom-build"))
    candidates: List[Path] = []
    for cand in _archive_exe_candidates(archive_roots):
        resolved = resolve_packaged_dev_exe(cand)
        if resolved is not None:
            candidates.append(resolved)

    staged_bin = repo_root / "Saved" / "StagedBuilds" / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64"
    for name in ("TheWindsOfMurim.exe", "TheWindsOfMurim-Win64-Test.exe"):
        resolved = resolve_packaged_dev_exe(staged_bin / name)
        if resolved is not None:
            candidates.append(resolved)

    if not candidates:
        return None
    if expected_sha is not None:
        for cand in candidates:
            try:
                if compute_sha256(cand) == expected_sha:
                    return cand
            except OSError:
                continue
    return candidates[0]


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


def _select_perf_metrics(telemetry: Dict[str, object], window_name: str) -> Optional[Dict[str, object]]:
    """Select the exact named performance window from C++ telemetry (no silent fallback)."""
    windows = telemetry.get("windows")
    if not isinstance(windows, list):
        return None
    for win in windows:
        if isinstance(win, dict) and win.get("name") == window_name:
            return win
    return None


def _get_finite(src: Dict[str, object], key: str) -> Optional[float]:
    val = src.get(key)
    return float(val) if _is_finite_number(val) else None


def _get_strict_int(src: Dict[str, object], key: str) -> Optional[int]:
    val = src.get(key)
    return int(val) if _is_strict_int(val) else None


def _round_opt(val: Optional[float], ndigits: int = 3) -> Optional[float]:
    return round(val, ndigits) if val is not None else None


def _pick_int(primary: Dict[str, object], fallback: Dict[str, object], key: str) -> Optional[int]:
    val = _get_strict_int(primary, key)
    return val if val is not None else _get_strict_int(fallback, key)


def _check_resolution_pair(
    win: Dict[str, object],
    telemetry: Dict[str, object],
    expected_resolution: Tuple[int, int],
) -> Tuple[Optional[List[int]], Optional[List[int]], List[str]]:
    reasons: List[str] = []
    vw = _pick_int(win, telemetry, "viewportWidth")
    vh = _pick_int(win, telemetry, "viewportHeight")
    bw = _pick_int(win, telemetry, "backbufferWidth")
    bh = _pick_int(win, telemetry, "backbufferHeight")
    vp = [vw, vh] if (vw is not None and vh is not None) else None
    bb = [bw, bh] if (bw is not None and bh is not None) else None
    exp = [int(expected_resolution[0]), int(expected_resolution[1])]
    if vp != exp:
        reasons.append(f"viewport resolution {vp!r} != expected {exp!r}")
    if bb != exp:
        reasons.append(f"backbuffer resolution {bb!r} != expected {exp!r}")
    return vp, bb, reasons


def _evaluate_perf_and_memory(
    telemetry: Dict[str, object],
    thresholds: HardenedThresholds,
    *,
    window_name: str,
    expected_resolution: Tuple[int, int] = (1920, 1080),
    require_min_duration_sec: float = 0.0,
) -> Dict[str, object]:
    """Strictly evaluate named window wall-clock frame time, hitches, memory growth, and resolution."""
    win = _select_perf_metrics(telemetry, window_name)
    if win is None:
        return {
            "passed": False,
            "windowName": window_name,
            "wallFrameCount": 0,
            "wallDurationSec": None,
            "meanWallFrameMs": None,
            "p50WallFrameMs": None,
            "p95WallFrameMs": None,
            "p99WallFrameMs": None,
            "peakWallFrameMs": None,
            "hitchCount33ms": None,
            "hitchesPerMinute": None,
            "memoryBaselineMiB": None,
            "memoryEndMiB": None,
            "memoryPeakMiB": None,
            "memoryNetGrowthPct": None,
            "vramBaselineMiB": None,
            "vramEndMiB": None,
            "vramNetGrowthPct": None,
            "viewportSize": None,
            "backbufferSize": None,
            "reasons": [f"missing required performance window '{window_name}'"],
        }

    wall_frames = _get_strict_int(win, "wallFrameCount")
    wall_dur = _get_finite(win, "wallDurationSec")
    mean_ms = _get_finite(win, "meanWallFrameMs")
    hitch_count = _get_strict_int(win, "hitchCount33ms")
    hitches_per_min = _get_finite(win, "hitchesPerMinute")
    if hitches_per_min is None and hitch_count is not None and wall_dur is not None and wall_dur > 0.0:
        hitches_per_min = (hitch_count / wall_dur) * 60.0

    mem_base = _get_finite(win, "memoryBaselineMiB")
    mem_end = _get_finite(win, "memoryEndMiB")
    mem_growth = _get_finite(win, "memoryNetGrowthPct")
    if mem_growth is None and mem_base is not None and mem_base > 0.0 and mem_end is not None:
        mem_growth = ((mem_end - mem_base) / mem_base) * 100.0

    vp_size, bb_size, reasons = _check_resolution_pair(win, telemetry, expected_resolution)

    if wall_frames is None or wall_frames <= 0:
        reasons.append(f"wallFrameCount={wall_frames!r} must be > 0")
    if wall_dur is None or wall_dur <= 0.0:
        reasons.append(f"wallDurationSec={wall_dur!r} must be > 0")
    if mean_ms is None or mean_ms <= 0.0:
        reasons.append(f"missing or non-positive meanWallFrameMs ({mean_ms!r})")
    elif mean_ms > thresholds.max_mean_frame_ms:
        reasons.append(f"meanWallFrameMs={mean_ms:.2f}ms > {thresholds.max_mean_frame_ms:.1f}ms")
    if wall_frames is not None and wall_frames > 0 and wall_dur is not None and wall_dur > 0.0:
        implied_mean = (wall_dur * 1000.0) / wall_frames
        if implied_mean > thresholds.max_mean_frame_ms:
            reasons.append(f"recomputed meanWallFrameMs={implied_mean:.2f}ms > {thresholds.max_mean_frame_ms:.1f}ms")
        elif mean_ms is not None and abs(implied_mean - mean_ms) > MEAN_FRAME_CONSISTENCY_TOL_MS:
            reasons.append(
                f"meanWallFrameMs={mean_ms:.3f}ms inconsistent with wallDurationSec/wallFrameCount ({implied_mean:.3f}ms)"
            )

    if hitch_count is None or hitch_count < 0:
        reasons.append(f"missing or negative hitchCount33ms ({hitch_count!r})")
    if hitches_per_min is None or hitches_per_min < 0.0:
        reasons.append("missing or invalid hitchesPerMinute telemetry")
    elif hitches_per_min >= thresholds.max_hitches_per_min:
        reasons.append(f"hitchesPerMinute={hitches_per_min:.2f} >= {thresholds.max_hitches_per_min:.1f}")
    elif hitch_count is not None and wall_dur is not None and wall_dur > 0.0:
        recomputed_hpm = (hitch_count / wall_dur) * 60.0
        if recomputed_hpm >= thresholds.max_hitches_per_min:
            reasons.append(f"recomputed hitchesPerMinute={recomputed_hpm:.2f} >= {thresholds.max_hitches_per_min:.1f}")

    if mem_base is None or mem_base <= 0.0 or mem_end is None or mem_end <= 0.0:
        reasons.append(f"memoryBaselineMiB={mem_base!r}/memoryEndMiB={mem_end!r} must be positive")
    else:
        recomputed_growth = ((mem_end - mem_base) / mem_base) * 100.0
        if recomputed_growth >= thresholds.max_memory_growth_pct:
            reasons.append(f"recomputed memoryNetGrowthPct={recomputed_growth:.2f}% >= {thresholds.max_memory_growth_pct:.1f}%")
    if mem_growth is None:
        reasons.append("missing memoryNetGrowthPct telemetry")
    elif mem_growth >= thresholds.max_memory_growth_pct:
        reasons.append(f"memoryNetGrowthPct={mem_growth:.2f}% >= {thresholds.max_memory_growth_pct:.1f}%")

    if require_min_duration_sec > 0.0 and (wall_dur is None or wall_dur < require_min_duration_sec):
        reasons.append(f"wallDurationSec={wall_dur} < required {require_min_duration_sec:.1f}s")

    return {
        "passed": len(reasons) == 0,
        "windowName": window_name,
        "wallFrameCount": wall_frames or 0,
        "wallDurationSec": _round_opt(wall_dur),
        "meanWallFrameMs": _round_opt(mean_ms),
        "p50WallFrameMs": _round_opt(_get_finite(win, "p50WallFrameMs")),
        "p95WallFrameMs": _round_opt(_get_finite(win, "p95WallFrameMs")),
        "p99WallFrameMs": _round_opt(_get_finite(win, "p99WallFrameMs")),
        "peakWallFrameMs": _round_opt(_get_finite(win, "peakWallFrameMs")),
        "hitchCount33ms": hitch_count,
        "hitchesPerMinute": _round_opt(hitches_per_min),
        "memoryBaselineMiB": _round_opt(mem_base, 2),
        "memoryEndMiB": _round_opt(mem_end, 2),
        "memoryPeakMiB": _round_opt(_get_finite(win, "memoryPeakMiB"), 2),
        "memoryNetGrowthPct": _round_opt(mem_growth),
        "vramBaselineMiB": _round_opt(_get_finite(win, "vramBaselineMiB"), 2),
        "vramEndMiB": _round_opt(_get_finite(win, "vramEndMiB"), 2),
        "vramNetGrowthPct": _round_opt(_get_finite(win, "vramNetGrowthPct")),
        "viewportSize": vp_size,
        "backbufferSize": bb_size,
        "reasons": reasons,
    }


def _evaluate_hero_and_assertions(
    telemetry: Dict[str, object],
    thresholds: HardenedThresholds,
    *,
    expected_check_id: Optional[str] = None,
) -> Dict[str, object]:
    """Validate hero liveness, stuck watchdog, integer missingMaterialCount==0, and C++ assertions."""
    reasons: List[str] = []
    if expected_check_id is not None and telemetry.get("checkId") != expected_check_id:
        reasons.append(f"telemetry checkId={telemetry.get('checkId')!r} != {expected_check_id!r}")
    if telemetry.get("passed") is not True:
        reasons.append("telemetry reported passed=false")

    raw_stuck = telemetry.get("stuckEventCount")
    if not _is_strict_int(raw_stuck) or int(raw_stuck) < 0:
        reasons.append(f"invalid stuckEventCount={raw_stuck!r}")
        stuck_count = -1
    else:
        stuck_count = int(raw_stuck)

    hero = telemetry.get("hero") if isinstance(telemetry.get("hero"), dict) else {}
    hero_stuck = hero.get("stuckEventCount") if hero else None
    if hero and (not _is_strict_int(hero_stuck) or int(hero_stuck) < 0):
        reasons.append(f"invalid hero.stuckEventCount={hero_stuck!r}")
    elif _is_strict_int(hero_stuck):
        stuck_count = max(stuck_count, int(hero_stuck))
    if stuck_count > 0:
        reasons.append(f"stuckEventCount={stuck_count} (> 0)")

    if not hero:
        reasons.append("missing hero telemetry object")
    else:
        if hero.get("active") is not True:
            reasons.append("hero.active is not true")
        if hero.get("hasBody") is not True:
            reasons.append("hero.hasBody is not true")
        rescues = hero.get("rescues")
        if not _is_strict_int(rescues) or int(rescues) != 0:
            reasons.append(f"hero.rescues={rescues!r} (must be integer 0)")
        travel = hero.get("totalTravelCm")
        if not _is_finite_number(travel) or float(travel) < thresholds.min_hero_travel_cm:
            reasons.append(f"hero.totalTravelCm={travel} < {thresholds.min_hero_travel_cm:.1f}cm")

    raw_missing = telemetry.get("missingMaterialCount")
    if not _is_strict_int(raw_missing) or int(raw_missing) != 0:
        reasons.append(f"telemetry missingMaterialCount={raw_missing!r} (must be integer 0)")
        missing_count = int(raw_missing) if _is_strict_int(raw_missing) else -1
    else:
        missing_count = 0

    raw_assertions = telemetry.get("assertions")
    failed_assertions: List[str] = []
    if not isinstance(raw_assertions, list):
        reasons.append("missing assertions list in telemetry")
    else:
        for entry in raw_assertions:
            text = str(entry)
            if ": FAIL" in text:
                failed_assertions.append(text)
    if failed_assertions:
        reasons.append(f"failedAssertions={len(failed_assertions)}")

    return {
        "passed": len(reasons) == 0,
        "stuckEventCount": stuck_count,
        "missingMaterialCount": missing_count,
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


def _parse_baseline_manifest_doc(baselines_dir: Path) -> Tuple[bool, Optional[Dict[str, object]], Dict[str, Dict[str, object]], str]:
    manifest_path = baselines_dir / "MANIFEST.json"
    if not manifest_path.is_file():
        return False, None, {}, f"missing MANIFEST.json in {baselines_dir.name}"
    raw = manifest_path.read_bytes()
    if len(raw) > MAX_MANIFEST_BYTES:
        return False, None, {}, f"MANIFEST.json exceeds {MAX_MANIFEST_BYTES} bytes"
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return False, None, {}, f"invalid MANIFEST.json: {exc}"
    if not isinstance(doc, dict) or not _is_strict_int(doc.get("schemaVersion")) or doc.get("schemaVersion") != 1:
        return False, None, {}, "MANIFEST.json missing integer schemaVersion == 1"
    entries_raw = doc.get("entries")
    if not isinstance(entries_raw, list) or not entries_raw:
        return False, None, {}, "MANIFEST.json missing non-empty entries list"
    entries: Dict[str, Dict[str, object]] = {}
    for idx, item in enumerate(entries_raw):
        if not isinstance(item, dict):
            return False, None, {}, f"MANIFEST.json entry #{idx} is not an object"
        fname = item.get("filename")
        sha = item.get("sha256")
        w, h = item.get("width"), item.get("height")
        if not isinstance(fname, str) or not fname or Path(fname).name != fname or ".." in fname:
            return False, None, {}, f"MANIFEST.json entry #{idx} invalid filename"
        if not isinstance(sha, str) or not SHA256_RE.match(sha.lower()):
            return False, None, {}, f"MANIFEST.json entry {fname} invalid sha256"
        if not _is_strict_int(w) or not _is_strict_int(h) or int(w) <= 0 or int(h) <= 0:
            return False, None, {}, f"MANIFEST.json entry {fname} invalid dimensions"
        entries[fname] = {"filename": fname, "sha256": sha.lower(), "width": int(w), "height": int(h)}
    return True, doc, entries, "ok"


def load_baseline_manifest(baselines_dir: Path) -> Tuple[bool, Dict[str, Dict[str, object]], str]:
    """Load and validate SHA-256 baseline MANIFEST.json (schemaVersion 1, <= 64 KiB)."""
    ok, _doc, entries, msg = _parse_baseline_manifest_doc(baselines_dir)
    return ok, entries, msg


def load_baseline_manifest_provenance(baselines_dir: Path) -> Optional[Dict[str, object]]:
    """Return honest provenance metadata from MANIFEST.json if valid."""
    ok, doc, _entries, _msg = _parse_baseline_manifest_doc(baselines_dir)
    if not ok or not isinstance(doc, dict):
        return None
    return {
        "baselineStatus": doc.get("baselineStatus") or ("approved" if doc.get("approvedCommitSha") else "unspecified"),
        "approvalRecord": doc.get("approvalRecord"),
        "capturedFromCommit": doc.get("capturedFromCommit") or doc.get("approvedCommitSha"),
        "dirtyWorkingTree": doc.get("dirtyWorkingTree"),
        "sourceSha256": doc.get("sourceSha256"),
        "executableSha256": doc.get("executableSha256"),
        "preset": doc.get("preset"),
        "resolution": doc.get("resolution"),
    }


def write_baseline_manifest(
    baselines_dir: Path,
    captures_dir: Path,
    waypoints: Sequence[CaptureWaypoint],
    *,
    commit_sha: str,
    preset: str,
    resolution: Tuple[int, int],
    baseline_status: str = "self-seeded-regression-reference",
    approval_record: Optional[str] = None,
    dirty_working_tree: Optional[bool] = None,
    source_sha256: Optional[str] = None,
    executable_sha256: Optional[str] = None,
) -> Path:
    """Copy verified capture PNGs into baselines_dir and write provenance-stamped SHA-256 MANIFEST.json."""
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
        "baselineStatus": baseline_status,
        "approvalRecord": approval_record,
        "capturedFromCommit": commit_sha,
        "dirtyWorkingTree": dirty_working_tree,
        "sourceSha256": source_sha256,
        "executableSha256": executable_sha256,
        "preset": preset,
        "resolution": [int(resolution[0]), int(resolution[1])],
        "entries": entries,
    }
    manifest_path = baselines_dir / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    return manifest_path


def _compare_with_baseline(
    wp: CaptureWaypoint,
    cand_path: Path,
    base_path: Path,
    *,
    thresholds: HardenedThresholds,
    manifest_entries: Optional[Dict[str, Dict[str, object]]],
    cand_corrupted: bool,
) -> Tuple[Optional[Dict[str, object]], List[str]]:
    reasons: List[str] = []
    if not base_path.is_file():
        return None, [f"missing baseline PNG {wp.filename}"]
    if manifest_entries is None or wp.filename not in manifest_entries:
        return None, [f"missing baseline MANIFEST.json entry for {wp.filename}"]
    entry = manifest_entries[wp.filename]
    if compute_sha256(base_path) != entry["sha256"]:
        return None, [f"baseline SHA-256 mismatch for {wp.filename}"]
    if cand_corrupted:
        return None, []
    try:
        base_rgb, _ = decode_verified_png_rgb(base_path)
        cand_rgb, _ = decode_verified_png_rgb(cand_path)
    except PNG_DECODE_ERRORS as exc:
        return None, [f"visual comparison decode failed: {exc}"]
    visual_diff = compare_rgb_arrays(
        base_rgb,
        cand_rgb,
        min_ssim=thresholds.min_ssim,
        max_changed_pixel_pct=thresholds.max_changed_pixel_pct,
    )
    if not visual_diff["passed"]:
        reasons.append(str(visual_diff["reason"]))
    return visual_diff, reasons


def _verify_single_waypoint_capture(
    wp: CaptureWaypoint,
    captures_dir: Path,
    baselines_dir: Path,
    diffs_dir: Path,
    *,
    expected_size: Tuple[int, int],
    expected_preset: str,
    thresholds: HardenedThresholds,
    manifest_entries: Optional[Dict[str, Dict[str, object]]],
    enforce_baselines: bool,
    repo_root: Path,
) -> Dict[str, object]:
    """Validate frame integrity, strict sidecar contract, and baseline visual diff for one waypoint."""
    cand_path = captures_dir / wp.filename
    meta_path = cand_path.with_suffix(".meta.json")
    base_path = baselines_dir / wp.filename
    reasons: List[str] = []

    if not cand_path.is_file():
        reasons.append(f"missing capture PNG {wp.filename}")
        diff_out = diffs_dir / f"{wp.name}__{wp.condition}_diff.png"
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
            "runId": None,
            "captured": False,
            "passed": False,
            "integrity": {"passed": False, "corrupted": True, "blank": False, "missingMaterial": True, "reasons": reasons},
            "visualDiff": None,
            "diffArtifact": sanitize_path_for_report(diff_out, repo_root),
            "reasons": reasons,
        }

    meta: Optional[Dict[str, object]] = None
    if meta_path.is_file():
        meta, meta_err = _load_json_dict(meta_path)
        if meta is None:
            reasons.append(meta_err)
    else:
        reasons.append(f"missing sidecar {meta_path.name}")

    integrity = check_frame_integrity(cand_path, expected_size=expected_size, meta=meta, require_sidecar=True)
    if not integrity["passed"]:
        reasons.extend(str(r) for r in integrity["reasons"])

    if meta is not None:
        hour, season, day, weather_code = SWEEP_CONDITIONS[wp.condition]
        sidecar_errs = validate_capture_sidecar(
            meta,
            expected_filename=wp.filename,
            expected_size=expected_size,
            expected_preset=expected_preset,
            expected_pose=wp.pose,
            expected_clock=(season, day, round(hour * TICKS_PER_HOUR)),
            expected_weather=WEATHER_NAME_BY_CODE.get(weather_code),
            require_packaged=True,
        )
        reasons.extend(sidecar_errs)

    visual_diff: Optional[Dict[str, object]] = None
    if enforce_baselines:
        visual_diff, cmp_reasons = _compare_with_baseline(
            wp,
            cand_path,
            base_path,
            thresholds=thresholds,
            manifest_entries=manifest_entries,
            cand_corrupted=bool(integrity["corrupted"]),
        )
        reasons.extend(cmp_reasons)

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

    run_id = str(meta["runId"]) if isinstance(meta, dict) and isinstance(meta.get("runId"), str) else None
    return {
        "waypoint": wp.name,
        "district": wp.district,
        "condition": wp.condition,
        "filename": wp.filename,
        "runId": run_id,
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


def _validate_sweep_telemetry(
    captures_dir: Path,
    resolution: Tuple[int, int],
) -> Tuple[bool, List[str]]:
    tel_doc, tel_err = _load_json_dict(captures_dir / "HP-SWEEP-telemetry.json")
    if tel_doc is None:
        return False, [f"sweepTelemetry:{tel_err}"]
    reasons: List[str] = []
    if tel_doc.get("checkId") != "HP-SWEEP":
        reasons.append(f"sweepTelemetry:checkId={tel_doc.get('checkId')!r} != 'HP-SWEEP'")
    if tel_doc.get("passed") is not True:
        reasons.append("sweepTelemetry:passed is not true")
    raw_missing = tel_doc.get("missingMaterialCount")
    if not _is_strict_int(raw_missing) or int(raw_missing) != 0:
        reasons.append(f"sweepTelemetry:missingMaterialCount={raw_missing!r} != 0")
    exp = [int(resolution[0]), int(resolution[1])]
    vp = [tel_doc.get("viewportWidth"), tel_doc.get("viewportHeight")]
    bb = [tel_doc.get("backbufferWidth"), tel_doc.get("backbufferHeight")]
    if vp != exp or bb != exp:
        reasons.append(f"sweepTelemetry:resolution viewport={vp!r} backbuffer={bb!r} != {exp!r}")
    raw_asserts = tel_doc.get("assertions")
    if not isinstance(raw_asserts, list):
        reasons.append("sweepTelemetry:missing assertions list")
    elif any(": FAIL" in str(item) for item in raw_asserts):
        reasons.append("sweepTelemetry:one or more script assertions failed")
    return len(reasons) == 0, reasons


def evaluate_capture_sweep_artifacts(
    captures_dir: Path,
    log_path: Path,
    baselines_dir: Path,
    diffs_dir: Path,
    *,
    waypoints: Sequence[CaptureWaypoint] = DEFAULT_SWEEP_WAYPOINTS,
    preset: str = "High",
    resolution: Tuple[int, int] = (1920, 1080),
    thresholds: HardenedThresholds = HardenedThresholds(),
    exit_code: int = 0,
    timed_out: bool = False,
    elapsed_sec: float = 0.0,
    enforce_baselines: bool = True,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, object]:
    """Audit capture sweep log, 100% waypoint capture, sidecars, material audit, telemetry, and diffs."""
    log_audit = audit_log_file(log_path, exit_code=exit_code, timed_out=timed_out, repo_root=repo_root)
    manifest_ok, manifest_entries, manifest_msg = (
        load_baseline_manifest(baselines_dir) if enforce_baselines else (True, None, "not_required")
    )
    baseline_prov = load_baseline_manifest_provenance(baselines_dir) if enforce_baselines else None
    results = [
        _verify_single_waypoint_capture(
            wp,
            captures_dir,
            baselines_dir,
            diffs_dir,
            expected_size=resolution,
            expected_preset=preset,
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

    run_ids = sorted({str(r["runId"]) for r in results if r.get("runId")})
    expected_run_id = run_ids[0] if len(run_ids) == 1 else None
    mat_doc, mat_err = _load_json_dict(captures_dir / "HP-SWEEP-materials.json")
    material_audit = validate_material_audit_dict(
        mat_doc,
        expected_check_id="HP-SWEEP",
        expected_run_id=expected_run_id,
        missing_error=mat_err,
    )
    sweep_tel_ok, sweep_tel_reasons = _validate_sweep_telemetry(captures_dir, resolution)

    reasons: List[str] = []
    if not log_audit["passed"]:
        reasons.extend(f"log:{r}" for r in log_audit["reasons"])
    if enforce_baselines and not manifest_ok:
        reasons.append(f"baselineManifest:{manifest_msg}")
    if captured_count != len(waypoints):
        reasons.append(f"captured {captured_count}/{len(waypoints)} waypoints")
    if len(run_ids) != 1:
        reasons.append(f"inconsistent or missing sweep runId across sidecars ({len(run_ids)} distinct)")
    if blank_count > 0 or corrupted_count > 0:
        reasons.append(f"blankFrames={blank_count}, corruptedFrames={corrupted_count}")
    if missing_mat_count > 0:
        reasons.append(f"missingMaterialFrames={missing_mat_count}")
    if not material_audit["passed"]:
        reasons.extend(f"materialAudit:{r}" for r in material_audit["reasons"])
    if not sweep_tel_ok:
        reasons.extend(sweep_tel_reasons)
    if passed_count != len(waypoints):
        reasons.append(f"failedWaypoints={len(waypoints) - passed_count}")

    return {
        "passed": len(reasons) == 0,
        "elapsedSec": round(elapsed_sec, 3),
        "runId": expected_run_id,
        "expectedWaypoints": len(waypoints),
        "capturedWaypoints": captured_count,
        "passedWaypoints": passed_count,
        "blankFrames": blank_count,
        "corruptedFrames": corrupted_count,
        "missingMaterialFrames": missing_mat_count,
        "auditMissingMaterialCount": material_audit["missingMaterialCount"],
        "materialAudit": material_audit,
        "sweepTelemetryOk": sweep_tel_ok,
        "baselineManifestOk": manifest_ok,
        "baselineManifestMessage": manifest_msg,
        "baselineProvenance": baseline_prov,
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
    resolution: Tuple[int, int] = (1920, 1080),
    thresholds: HardenedThresholds = HardenedThresholds(),
    exit_code: int = 0,
    timed_out: bool = False,
    elapsed_sec: float = 0.0,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, object]:
    """Audit one critical-path run's log, telemetry, perf, memory, material audit, and hero watchdog."""
    check_id = f"HP-CRIT-{run_index:02d}"
    log_audit = audit_log_file(log_path, exit_code=exit_code, timed_out=timed_out, repo_root=repo_root)
    tel_doc, tel_err = _load_json_dict(run_dir / f"{check_id}-telemetry.json")
    mat_doc, mat_err = _load_json_dict(run_dir / f"{check_id}-materials.json")
    material_audit = validate_material_audit_dict(
        mat_doc,
        expected_check_id=check_id,
        required_run_id_prefix=f"{check_id}_",
        missing_error=mat_err,
    )

    reasons: List[str] = []
    if not log_audit["passed"]:
        reasons.extend(f"log:{r}" for r in log_audit["reasons"])
    if not material_audit["passed"]:
        reasons.extend(f"materialAudit:{r}" for r in material_audit["reasons"])

    perf_eval: Dict[str, object] = {"passed": False, "reasons": [tel_err]}
    hero_eval: Dict[str, object] = {"passed": False, "reasons": [tel_err]}
    if tel_doc is None:
        reasons.append(tel_err)
    else:
        perf_eval = _evaluate_perf_and_memory(
            tel_doc, thresholds, window_name="critical_path", expected_resolution=resolution
        )
        hero_eval = _evaluate_hero_and_assertions(tel_doc, thresholds, expected_check_id=check_id)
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
        "materialAudit": material_audit,
        "reasons": reasons,
    }


def evaluate_soak_artifacts(
    soak_dir: Path,
    log_path: Path,
    *,
    resolution: Tuple[int, int] = (1920, 1080),
    thresholds: HardenedThresholds = HardenedThresholds(),
    exit_code: int = 0,
    timed_out: bool = False,
    elapsed_sec: float = 0.0,
    repo_root: Path = REPO_ROOT,
) -> Dict[str, object]:
    """Audit a 5-minute soak run's log, sustained frame time, hitches, memory growth, materials, and hero health."""
    log_audit = audit_log_file(log_path, exit_code=exit_code, timed_out=timed_out, repo_root=repo_root)
    tel_doc, tel_err = _load_json_dict(soak_dir / "HP-SOAK-telemetry.json")
    mat_doc, mat_err = _load_json_dict(soak_dir / "HP-SOAK-materials.json")
    material_audit = validate_material_audit_dict(
        mat_doc,
        expected_check_id="HP-SOAK",
        required_run_id_prefix="HP-SOAK_",
        missing_error=mat_err,
    )

    reasons: List[str] = []
    if not log_audit["passed"]:
        reasons.extend(f"log:{r}" for r in log_audit["reasons"])
    if not material_audit["passed"]:
        reasons.extend(f"materialAudit:{r}" for r in material_audit["reasons"])

    perf_eval: Dict[str, object] = {"passed": False, "reasons": [tel_err]}
    hero_eval: Dict[str, object] = {"passed": False, "reasons": [tel_err]}
    if tel_doc is None:
        reasons.append(tel_err)
    else:
        perf_eval = _evaluate_perf_and_memory(
            tel_doc,
            thresholds,
            window_name="soak_5min",
            expected_resolution=resolution,
            require_min_duration_sec=thresholds.min_soak_duration_sec,
        )
        hero_eval = _evaluate_hero_and_assertions(tel_doc, thresholds, expected_check_id="HP-SOAK")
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
        "materialAudit": material_audit,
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
    launched_commands: Optional[List[Tuple[str, ...]]] = None,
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
    if launched_commands is not None:
        launched_commands.append(tuple(proc_res.command))

    for name in copy_names:
        src = packaged_captures / name
        if src.is_file():
            dst = dest_dir / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    return proc_res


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
) -> Tuple[Optional[bool], Optional[bool], Optional[bool], List[str], List[str]]:
    if not critical_runs:
        return None, None, None, [], []
    stability_ok = True
    perf_ok = True
    memory_ok = True
    failures: List[str] = []
    incomplete_reasons: List[str] = []
    passed_crit = sum(1 for r in critical_runs if r["passed"])
    if passed_crit != len(critical_runs):
        stability_ok = False
        failures.append(
            f"criticalPath stability failed: {passed_crit}/{len(critical_runs)} green "
            f"(required {thresholds.required_consecutive_runs}/{thresholds.required_consecutive_runs})"
        )
    elif len(critical_runs) < thresholds.required_consecutive_runs:
        stability_ok = False
        incomplete_reasons.append(
            f"incomplete stability coverage: {len(critical_runs)}/{thresholds.required_consecutive_runs} "
            "consecutive critical-path runs executed"
        )
    for run in critical_runs:
        perf_obj = run.get("performance")
        perf_reasons = [str(x) for x in perf_obj["reasons"]] if isinstance(perf_obj, dict) else ["missing performance"]
        if not isinstance(perf_obj, dict) or perf_obj.get("wallDurationSec") is None:
            perf_ok = False
            memory_ok = False
        else:
            if any("memory" in x.lower() for x in perf_reasons):
                memory_ok = False
            if any("memory" not in x.lower() for x in perf_reasons):
                perf_ok = False
        if not run["passed"]:
            failures.extend(f"{run['checkId']}: {msg}" for msg in run["reasons"])
    return stability_ok, perf_ok, memory_ok, failures, incomplete_reasons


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
) -> Tuple[Optional[bool], Optional[bool], Optional[bool], Optional[bool], List[str]]:
    if soak_result is None:
        return None, None, None, None, []
    if bool(soak_result.get("passed")):
        return True, True, True, True, []
    soak_reasons = [str(x) for x in soak_result.get("reasons", [])]
    perf_obj = soak_result.get("performance")
    missing_perf = not isinstance(perf_obj, dict) or perf_obj.get("wallDurationSec") is None
    mem_ok = (not missing_perf) and (not any("memory" in x.lower() for x in soak_reasons))
    perf_ok = (not missing_perf) and (
        not any(
            any(tok in x.lower() for tok in ("frame", "hitch", "duration", "resolution", "window", "elapsed"))
            for x in soak_reasons
        )
    )
    stab_ok = not any(
        any(tok in x.lower() for tok in ("log", "hero", "material", "provenance", "payload", "verdict"))
        for x in soak_reasons
    )
    return False, stab_ok, perf_ok, mem_ok, [f"soak: {msg}" for msg in soak_reasons]


def _combine_opt_bool(a: Optional[bool], b: Optional[bool]) -> Optional[bool]:
    if a is None:
        return b
    if b is None:
        return a
    return a and b


def _derive_host_input_isolation(
    mode: str,
    launched_commands: Sequence[Tuple[str, ...]],
) -> Tuple[Optional[bool], Dict[str, object]]:
    if mode == "verify-only":
        return None, {
            "mode": "offline_verify_only",
            "configured": None,
            "independentlyObserved": False,
            "launchedProcesses": 0,
        }
    if not launched_commands:
        return False, {
            "mode": "no_processes_launched",
            "configured": False,
            "independentlyObserved": False,
            "launchedProcesses": 0,
        }
    all_flags = all(all(flag in cmd for flag in REQUIRED_ISOLATION_FLAGS) for cmd in launched_commands)
    return all_flags, {
        "mode": "offscreen_hidden_configured" if all_flags else "unisolated_flags",
        "configured": all_flags,
        "requiredFlags": list(REQUIRED_ISOLATION_FLAGS),
        "hiddenProcess": os.name == "nt",
        "independentlyObserved": False,
        "launchedProcesses": len(launched_commands),
    }


def _scope_for_mode(mode: str, *, update_baselines: bool = False) -> str:
    if mode == "sweep" and update_baselines:
        return "baseline_seed_only"
    return {
        "pipeline": "full_pipeline",
        "soak": "soak_only",
        "sweep": "capture_sweep_only",
        "verify-only": "verify_only",
    }.get(mode, mode)


def _timing_summary(
    *,
    mode: str,
    total_elapsed_sec: float,
    soak_seconds: int,
    soak_result: Optional[Dict[str, object]],
    enforce_budget: bool,
) -> Dict[str, object]:
    soak_elapsed: Optional[float] = None
    if isinstance(soak_result, dict) and _is_finite_number(soak_result.get("elapsedSec")):
        soak_elapsed = round(float(soak_result["elapsedSec"]), 3)
    if mode == "pipeline" and soak_seconds <= 0:
        combined = round(total_elapsed_sec + (soak_elapsed or 0.0), 3)
        contract = "standard_pipeline_under_300s_with_provenance_matched_300s_soak"
    elif mode == "soak":
        combined = round(total_elapsed_sec, 3)
        contract = "standalone_300s_steady_state_soak_not_subject_to_pipeline_budget"
    elif mode == "sweep":
        combined = round(total_elapsed_sec, 3)
        contract = "standalone_capture_sweep"
    elif mode == "verify-only":
        combined = round(total_elapsed_sec, 3)
        contract = "offline_artifact_verification"
    else:
        combined = round(total_elapsed_sec, 3)
        contract = "inline_soak_exceeds_300s_wall_clock_budget"
    return {
        "totalElapsedSec": round(total_elapsed_sec, 3),
        "soakElapsedSec": soak_elapsed,
        "combinedElapsedSec": combined,
        "budgetEnforced": enforce_budget,
        "timingContract": contract,
    }


def _build_pipeline_report(
    *,
    mode: str,
    total_elapsed_sec: float,
    soak_seconds: int,
    update_baselines: bool,
    thresholds: HardenedThresholds,
    critical_runs: List[Dict[str, object]],
    sweep_result: Optional[Dict[str, object]],
    soak_result: Optional[Dict[str, object]],
    enforce_budget: bool,
    build_provenance: Dict[str, object],
    launched_commands: Sequence[Tuple[str, ...]],
    extra_failures: Sequence[str] = (),
) -> Dict[str, object]:
    """Assemble the single machine-readable pass/fail/incomplete JSON report."""
    crit_stab, crit_perf, crit_mem, failures, incomplete_reasons = _evaluate_critical_criteria(
        critical_runs, thresholds
    )
    failures.extend(extra_failures)
    failures.extend(check_build_provenance_consistency(build_provenance, live_execution=(mode != "verify-only")))

    diff_artifacts: List[str] = []
    sweep_ok: Optional[bool] = None
    if sweep_result is not None:
        diff_artifacts.extend(str(p) for p in sweep_result.get("diffArtifacts", []))
        if update_baselines and mode == "sweep":
            sweep_ok = None if bool(sweep_result["passed"]) else False
        else:
            sweep_ok = bool(sweep_result["passed"])
        if not bool(sweep_result["passed"]):
            failures.extend(f"sweep: {msg}" for msg in sweep_result.get("reasons", []))

    soak_ok, soak_stab, soak_perf, soak_mem, soak_failures = _evaluate_soak_criteria(soak_result)
    failures.extend(soak_failures)

    stability_ok = _combine_opt_bool(crit_stab, soak_stab)
    perf_ok = _combine_opt_bool(crit_perf, soak_perf)
    memory_ok = _combine_opt_bool(crit_mem, soak_mem)

    if not critical_runs and sweep_result is None and soak_result is None and not extra_failures:
        failures.append("no playtest, capture sweep, or soak artifacts were evaluated")

    if mode in ("pipeline", "verify-only") and (critical_runs or sweep_result is not None or soak_result is not None):
        if not critical_runs:
            incomplete_reasons.append(
                f"incomplete certification: missing {thresholds.required_consecutive_runs} critical-path runs"
            )
        if sweep_result is None:
            incomplete_reasons.append("incomplete certification: missing deterministic capture sweep")
        if soak_result is None:
            incomplete_reasons.append(
                "incomplete certification: missing validated 300s soak report (pass --soak-report)"
            )

    budget_ok: Optional[bool] = None
    if enforce_budget:
        if thresholds.budget_sec <= 0.0 or thresholds.budget_sec > MAX_CERTIFIED_BUDGET_SEC:
            budget_ok = False
            failures.append(
                f"budgetSec={thresholds.budget_sec} exceeds certified range (0, {MAX_CERTIFIED_BUDGET_SEC:.1f}]s"
            )
        else:
            budget_ok = total_elapsed_sec < thresholds.budget_sec
            if not budget_ok:
                failures.append(f"speed budget exceeded: {total_elapsed_sec:.1f}s >= {thresholds.budget_sec:.1f}s")

    if failures:
        status = "FAIL"
    elif incomplete_reasons:
        status = "INCOMPLETE"
    else:
        status = "PASS"
    all_failures = failures + incomplete_reasons
    all_passed = status == "PASS"

    host_isolated, host_isolation_detail = _derive_host_input_isolation(mode, launched_commands)
    timing = _timing_summary(
        mode=mode,
        total_elapsed_sec=total_elapsed_sec,
        soak_seconds=soak_seconds,
        soak_result=soak_result,
        enforce_budget=enforce_budget,
    )
    baseline_prov = sweep_result.get("baselineProvenance") if isinstance(sweep_result, dict) else None

    return {
        "schemaVersion": HARDENED_SCHEMA_VERSION,
        "mode": mode,
        "scope": _scope_for_mode(mode, update_baselines=update_baselines),
        "status": status,
        "passed": all_passed,
        "baselineSeeded": bool(mode == "sweep" and update_baselines and sweep_result is not None and sweep_result["passed"]),
        "hostInputIsolated": host_isolated,
        "hostInputIsolation": host_isolation_detail,
        "timestampUtc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "gitCommit": build_provenance["gitCommit"],
        "buildProvenance": build_provenance,
        "baselineProvenance": baseline_prov,
        "totalElapsedSec": timing["totalElapsedSec"],
        "soakElapsedSec": timing["soakElapsedSec"],
        "combinedElapsedSec": timing["combinedElapsedSec"],
        "budgetSec": thresholds.budget_sec,
        "budgetEnforced": timing["budgetEnforced"],
        "budgetPassed": budget_ok,
        "timingContract": timing["timingContract"],
        "requestedSoakSeconds": soak_seconds if soak_seconds > 0 else None,
        "thresholds": {
            "requiredConsecutiveRuns": thresholds.required_consecutive_runs,
            "maxMeanFrameMs": thresholds.max_mean_frame_ms,
            "maxHitchesPerMin": thresholds.max_hitches_per_min,
            "maxMemoryGrowthPct": thresholds.max_memory_growth_pct,
            "minSsim": thresholds.min_ssim,
            "maxChangedPixelPct": thresholds.max_changed_pixel_pct,
            "budgetSec": thresholds.budget_sec,
            "minSoakDurationSec": thresholds.min_soak_duration_sec,
            "minHeroTravelCm": thresholds.min_hero_travel_cm,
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
        "failures": all_failures,
    }


def _load_external_soak_report(
    path: Path,
    *,
    thresholds: HardenedThresholds,
    resolution: Tuple[int, int],
    expected_provenance: Optional[Dict[str, object]],
) -> Dict[str, object]:
    return revalidate_external_soak_report(
        path,
        max_mean_frame_ms=thresholds.max_mean_frame_ms,
        max_hitches_per_min=thresholds.max_hitches_per_min,
        max_memory_growth_pct=thresholds.max_memory_growth_pct,
        min_soak_duration_sec=thresholds.min_soak_duration_sec,
        min_hero_travel_cm=thresholds.min_hero_travel_cm,
        expected_resolution=resolution,
        expected_provenance=expected_provenance,
    )


def _run_verify_only_stage(
    out_dir: Path,
    baselines_dir: Path,
    *,
    runs: int,
    preset: str,
    resolution: Tuple[int, int],
    soak_report_path: Optional[Path],
    thresholds: HardenedThresholds,
    waypoints: Sequence[CaptureWaypoint],
    build_provenance: Dict[str, object],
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
                    idx, run_dir, log_path, resolution=resolution, thresholds=thresholds, repo_root=repo_root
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
            preset=preset,
            resolution=resolution,
            thresholds=thresholds,
            enforce_baselines=True,
            repo_root=repo_root,
        )
    soak_result: Optional[Dict[str, object]] = None
    if soak_report_path is not None:
        soak_result = _load_external_soak_report(
            soak_report_path,
            thresholds=thresholds,
            resolution=resolution,
            expected_provenance=build_provenance,
        )
    elif (out_dir / "soak").is_dir() or (logs_dir / "soak.log").is_file():
        soak_result = evaluate_soak_artifacts(
            out_dir / "soak", logs_dir / "soak.log", resolution=resolution, thresholds=thresholds, repo_root=repo_root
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
    launched_commands: List[Tuple[str, ...]],
    repo_root: Path,
) -> List[Dict[str, object]]:
    logs_dir = out_dir / "logs"
    results: List[Dict[str, object]] = []
    for idx in range(1, runs + 1):
        run_dir = out_dir / f"crit_{idx:02d}"
        log_path = logs_dir / f"crit_{idx:02d}.log"
        script = build_critical_path_script(run_index=idx, preset=preset, resolution=resolution)
        proc = _stage_and_run_script(
            exe_path,
            script,
            run_dir,
            log_path,
            deterministic=False,
            timeout_sec=120.0,
            runner=runner,
            launched_commands=launched_commands,
        )
        results.append(
            evaluate_critical_path_run_artifacts(
                idx,
                run_dir,
                log_path,
                resolution=resolution,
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
    build_provenance: Dict[str, object],
    runner: ProcessRunner,
    launched_commands: List[Tuple[str, ...]],
    repo_root: Path,
) -> Dict[str, object]:
    sweep_dir = out_dir / "sweep"
    sweep_log = out_dir / "logs" / "sweep.log"
    sweep_script = build_capture_sweep_script(waypoints=waypoints, preset=preset, resolution=resolution)
    proc = _stage_and_run_script(
        exe_path,
        sweep_script,
        sweep_dir,
        sweep_log,
        deterministic=True,
        timeout_sec=180.0,
        runner=runner,
        launched_commands=launched_commands,
    )
    sweep_result = evaluate_capture_sweep_artifacts(
        sweep_dir,
        sweep_log,
        baselines_dir,
        out_dir / "diffs",
        waypoints=waypoints,
        preset=preset,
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
            commit_sha=str(build_provenance.get("gitCommit") or git_head_sha(repo_root)),
            preset=preset,
            resolution=resolution,
            dirty_working_tree=build_provenance.get("dirtyWorkingTree") if isinstance(build_provenance.get("dirtyWorkingTree"), bool) else None,
            source_sha256=str(build_provenance["sourceSha256"]) if build_provenance.get("sourceSha256") else None,
            executable_sha256=str(build_provenance["executableSha256"]) if build_provenance.get("executableSha256") else None,
        )
        sweep_result["baselineProvenance"] = load_baseline_manifest_provenance(baselines_dir)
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
    launched_commands: List[Tuple[str, ...]],
    repo_root: Path,
) -> Dict[str, object]:
    soak_dir = out_dir / "soak"
    soak_log = out_dir / "logs" / "soak.log"
    soak_script = build_soak_script(duration_sec=duration_sec, preset=preset, resolution=resolution)
    proc = _stage_and_run_script(
        exe_path,
        soak_script,
        soak_dir,
        soak_log,
        deterministic=False,
        timeout_sec=duration_sec + 180.0,
        runner=runner,
        launched_commands=launched_commands,
    )
    return evaluate_soak_artifacts(
        soak_dir,
        soak_log,
        resolution=resolution,
        thresholds=thresholds,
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
    build_provenance = collect_build_provenance(exe_path, repo_root)
    launched_commands: List[Tuple[str, ...]] = []
    critical_runs: List[Dict[str, object]] = []
    sweep_result: Optional[Dict[str, object]] = None
    soak_result: Optional[Dict[str, object]] = None
    extra_failures: List[str] = []

    if update_baselines and mode != "sweep":
        extra_failures.append(
            "--update-baselines is prohibited outside standalone --mode sweep (cannot certify while overwriting baselines)"
        )
    elif mode == "verify-only":
        critical_runs, sweep_result, soak_result = _run_verify_only_stage(
            out_dir,
            baselines_dir,
            runs=runs,
            preset=preset,
            resolution=resolution,
            soak_report_path=soak_report_path,
            thresholds=thresholds,
            waypoints=waypoints,
            build_provenance=build_provenance,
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
                launched_commands=launched_commands,
                repo_root=repo_root,
            )
        if mode in ("pipeline", "sweep"):
            sweep_result = _run_sweep_stage(
                exe_path,
                out_dir,
                baselines_dir,
                preset=preset,
                resolution=resolution,
                update_baselines=(update_baselines and mode == "sweep"),
                thresholds=thresholds,
                waypoints=waypoints,
                build_provenance=build_provenance,
                runner=runner,
                launched_commands=launched_commands,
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
                launched_commands=launched_commands,
                repo_root=repo_root,
            )
        elif soak_report_path is not None:
            soak_result = _load_external_soak_report(
                soak_report_path,
                thresholds=thresholds,
                resolution=resolution,
                expected_provenance=build_provenance,
            )

    enforce_budget = mode == "pipeline"
    report = _build_pipeline_report(
        mode=mode,
        total_elapsed_sec=time.monotonic() - started,
        soak_seconds=soak_seconds,
        update_baselines=update_baselines,
        thresholds=thresholds,
        critical_runs=critical_runs,
        sweep_result=sweep_result,
        soak_result=soak_result,
        enforce_budget=enforce_budget,
        build_provenance=build_provenance,
        launched_commands=launched_commands,
        extra_failures=extra_failures,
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
    parser.add_argument("--soak-report", type=Path, default=None, help="Pre-verified HP-SOAK JSON report to re-validate and attach.")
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
    if args.update_baselines and args.mode != "sweep":
        print("ERROR: --update-baselines is only allowed in standalone --mode sweep", file=sys.stderr)
        return 2
    if args.budget_sec <= 0.0 or args.budget_sec > MAX_CERTIFIED_BUDGET_SEC:
        print(f"ERROR: --budget-sec must be in (0, {MAX_CERTIFIED_BUDGET_SEC:.0f}]", file=sys.stderr)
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
        required_consecutive_runs=3,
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
