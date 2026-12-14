"""Isolated v0.1.6 Home Valley comparator driver and bundle validator.

Enforces §3 and PT-25 comparator integrity:
- Clean, LFS-complete, read-only-source checkout of v0.1.6 (a653138faa52984916df42b5128ab331d474b512).
- Uses preserved v0.1.6 packaged Test/Development build with legacy 2400-tick clock ops.
- Separate comparator source identity (never a modified v0.2.1 city executable or static stills).
- Fails closed whenever exact source or continuous footage cannot be certified.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .recorder import DEFAULT_CLIP_FPS, EvidenceBlockedError, sha256_file, validate_frame_index_sequence

HOME_VALLEY_V016_COMMIT = "a653138faa52984916df42b5128ab331d474b512"
HOME_VALLEY_V016_RELEASE = "v0.1.6"
LEGACY_TICKS_PER_DAY = 2400

EXPECTED_COMPARATOR_CLIP_KEYS: Tuple[str, ...] = (
    "HV-water-confluence-day-stationary",
    "HV-water-confluence-day-moving",
    "HV-water-confluence-night-stationary",
    "HV-water-confluence-night-moving",
    "HV-water-confluence-rain-stationary",
    "HV-water-confluence-rain-moving",
)

# Legacy v0.1.6 2400 ticks/day mapping: 12:00 -> 1200, 23:00 -> 2300.
_CONDITION_TO_LEGACY_CLOCK = {
    "day": {"year": 1, "season": 0, "day": 3, "tickInDay": 1200, "weather": 0},
    "night": {"year": 1, "season": 0, "day": 3, "tickInDay": 2300, "weather": 0},
    "rain": {"year": 1, "season": 0, "day": 3, "tickInDay": 1200, "weather": 2},
}

_LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/v1"


def verify_comparator_checkout(
    checkout_dir: Path,
    expected_commit: str = HOME_VALLEY_V016_COMMIT,
    expected_exe_sha256: Optional[str] = None,
    exe_rel_path: Optional[str] = None,
) -> Tuple[bool, List[str]]:
    """Verify an isolated v0.1.6 checkout is unmodified, exact-commit, and LFS-hydrated."""
    errors: List[str] = []
    if not checkout_dir.is_dir():
        return False, [f"COMPARATOR CHECKOUT MISSING: {checkout_dir.name}"]

    try:
        head_proc = subprocess.run(
            ["git", "-C", str(checkout_dir), "rev-parse", "HEAD"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except OSError as exc:
        return False, [f"COMPARATOR GIT ERROR: {exc}"]

    if head_proc.returncode != 0:
        return False, ["COMPARATOR NOT A GIT CHECKOUT"]

    actual_commit = head_proc.stdout.strip()
    if actual_commit != expected_commit:
        errors.append(
            f"WRONG COMPARATOR COMMIT: expected {expected_commit}, got {actual_commit}"
        )

    status_proc = subprocess.run(
        ["git", "-C", str(checkout_dir), "status", "--porcelain"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=15,
    )
    if status_proc.returncode != 0 or status_proc.stdout.strip():
        errors.append("MODIFIED COMPARATOR CHECKOUT: working tree is not clean")

    # Check LFS hydration on Content/ binary assets (reject raw LFS pointer stubs)
    content_dir = checkout_dir / "Content"
    if content_dir.is_dir():
        for asset in content_dir.rglob("*.uasset"):
            try:
                if asset.stat().st_size < 256:
                    head_bytes = asset.read_bytes()[:48]
                    if head_bytes.startswith(_LFS_POINTER_PREFIX):
                        errors.append(f"UNHYDRATED LFS OBJECT in comparator: {asset.name}")
                        break
            except OSError:
                errors.append(f"UNREADABLE COMPARATOR ASSET: {asset.name}")
                break

    if exe_rel_path:
        exe_path = checkout_dir / exe_rel_path
        if not exe_path.is_file():
            errors.append(f"COMPARATOR EXECUTABLE MISSING: {exe_rel_path}")
        elif expected_exe_sha256:
            actual_sha = sha256_file(exe_path)
            if actual_sha != expected_exe_sha256:
                errors.append(
                    f"COMPARATOR EXECUTABLE SHA256 MISMATCH: expected {expected_exe_sha256[:12]}, got {actual_sha[:12]}"
                )

    return len(errors) == 0, errors


def build_legacy_v016_script(
    clip_key: str,
    condition: str,
    moving: bool,
    duration_sec: float = 12.0,
) -> Dict[str, object]:
    """Generate a bounded external v0.1.6 script using legacy 2400-tick and arm/pitch ops."""
    if condition not in _CONDITION_TO_LEGACY_CLOCK:
        raise ValueError(f"Unsupported comparator condition: {condition!r}")
    if duration_sec < 12.0:
        raise ValueError("Comparator clips must be uninterrupted >= 12.0 s")

    cfg = _CONDITION_TO_LEGACY_CLOCK[condition]
    steps: List[Dict[str, object]] = [
        {"op": "start_session"},
        {
            "op": "force_clock",
            "year": cfg["year"],
            "season": cfg["season"],
            "day": cfg["day"],
            "tickInDay": cfg["tickInDay"],
            "speed": 1,
            "flag": False,
        },
        {"op": "force_weather", "speed": cfg["weather"], "flag": True},
        {
            "op": "set_camera_pose",
            "x": 1800.0,
            "y": -900.0,
            "z": 420.0,
            "yaw": 32.0,
            "pitch": -28.0,
        },
        {"op": "wait_frames", "frames": 120},
    ]
    if moving:
        steps.extend(
            [
                {"op": "inject_key", "forward": 1, "right": 0, "up": 0, "flag": False},
                {"op": "wait_seconds", "durationSec": float(duration_sec)},
                {"op": "inject_key", "forward": 0, "right": 0, "up": 0, "flag": False},
            ]
        )
    else:
        steps.append({"op": "wait_seconds", "durationSec": float(duration_sec)})

    steps.extend(
        [
            {"op": "sample_telemetry", "target": clip_key, "output": f"{clip_key}.telemetry.json"},
            {"op": "quit_app"},
        ]
    )

    return {
        "schemaVersion": 1,
        "id": clip_key,
        "kind": "Comparator",
        "sourceRelease": HOME_VALLEY_V016_RELEASE,
        "sourceCommitSha": HOME_VALLEY_V016_COMMIT,
        "legacyTicksPerDay": LEGACY_TICKS_PER_DAY,
        "resolution": [1920, 1080],
        "framingPreset": "High",
        "isolatedIni": f"Saved/Playtest/comparator_{clip_key}.ini",
        "steps": steps,
    }


def validate_comparator_bundle(
    bundle_dir: Path,
    manifest_data: Dict[str, object],
    candidate_executable_sha256: Optional[str] = None,
    require_files_on_disk: bool = True,
) -> List[str]:
    """Validate all 6 continuous Home Valley v0.1.6 comparator clips and fail closed on anomalies."""
    errors: List[str] = []
    if not isinstance(manifest_data, dict):
        return ["INVALID COMPARATOR MANIFEST: expected JSON object"]
    schema_ver = manifest_data.get("schemaVersion")
    if isinstance(schema_ver, bool) or schema_ver != 1:
        errors.append("INVALID COMPARATOR MANIFEST schemaVersion (expected 1)")

    release = manifest_data.get("sourceRelease")
    commit = manifest_data.get("sourceCommitSha")
    exe_sha = manifest_data.get("sourceExecutableSha256")
    if release != HOME_VALLEY_V016_RELEASE:
        errors.append(f"WRONG COMPARATOR RELEASE: expected {HOME_VALLEY_V016_RELEASE}, got {release!r}")
    if commit != HOME_VALLEY_V016_COMMIT:
        errors.append(f"WRONG COMPARATOR COMMIT: expected {HOME_VALLEY_V016_COMMIT}, got {commit!r}")
    if not isinstance(exe_sha, str) or len(exe_sha) != 64:
        errors.append("MISSING COMPARATOR EXECUTABLE SHA256")
    elif candidate_executable_sha256 and exe_sha == candidate_executable_sha256:
        errors.append("COMPARATOR EXECUTABLE SUBSTITUTION: matches v0.2.1 candidate executable SHA256")

    if manifest_data.get("cleanCheckout") is not True:
        errors.append("UNCERTIFIED COMPARATOR: cleanCheckout is not true")
    if manifest_data.get("lfsComplete") is not True:
        errors.append("UNCERTIFIED COMPARATOR: lfsComplete is not true")

    clips = manifest_data.get("clips")
    if not isinstance(clips, list):
        return errors + ["MISSING COMPARATOR CLIPS LIST"]

    by_key: Dict[str, Dict[str, object]] = {}
    for entry in clips:
        if not isinstance(entry, dict):
            errors.append("INVALID COMPARATOR CLIP ENTRY")
            continue
        key = str(entry.get("clipKey", ""))
        if key in by_key:
            errors.append(f"DUPLICATE COMPARATOR CLIP KEY: {key}")
        by_key[key] = entry

    expected_set = set(EXPECTED_COMPARATOR_CLIP_KEYS)
    missing = sorted(expected_set - set(by_key.keys()))
    extra = sorted(set(by_key.keys()) - expected_set)
    if missing:
        errors.append(f"MISSING COMPARATOR CLIPS: {', '.join(missing)}")
    if extra:
        errors.append(f"UNEXPECTED COMPARATOR CLIPS: {', '.join(extra)}")

    for key in EXPECTED_COMPARATOR_CLIP_KEYS:
        entry = by_key.get(key)
        if not entry:
            continue
        mode = entry.get("captureMode")
        if mode != "continuous_video":
            errors.append(
                f"COMPARATOR {key}: invalid captureMode={mode!r} (continuous_video required; stills/synthetic rejected)"
            )
        if entry.get("framingPreset") != "High":
            errors.append(f"COMPARATOR {key}: expected framingPreset='High', got {entry.get('framingPreset')!r}")
        if entry.get("framingResolution") != [1920, 1080]:
            errors.append(f"COMPARATOR {key}: expected framingResolution=[1920, 1080]")
        duration = entry.get("durationSec")
        if not isinstance(duration, (int, float)) or isinstance(duration, bool) or float(duration) < 12.0:
            errors.append(f"COMPARATOR {key}: durationSec={duration!r} < 12.0s")
        for roi_key in ("riverRoi", "poolRoi"):
            roi = entry.get(roi_key)
            if not isinstance(roi, list) or len(roi) != 4:
                errors.append(f"COMPARATOR {key}: missing valid {roi_key}")
        frames = entry.get("frames")
        fps = int(entry.get("fps", DEFAULT_CLIP_FPS))
        if isinstance(frames, list) and frames:
            seq_errs = validate_frame_index_sequence(frames, expected_fps=fps)
            errors.extend(f"COMPARATOR {key}: {e}" for e in seq_errs)
        else:
            errors.append(f"COMPARATOR {key}: missing frame index records")

        if require_files_on_disk:
            mkv_name = str(entry.get("mkvFile", ""))
            bundle_root = bundle_dir.resolve()
            if not mkv_name or Path(mkv_name).is_absolute() or ".." in Path(mkv_name).parts:
                errors.append(f"COMPARATOR {key}: invalid or escaping MKV file path {mkv_name!r}")
            else:
                mkv_path = (bundle_root / mkv_name).resolve()
                if not mkv_path.is_relative_to(bundle_root):
                    errors.append(f"COMPARATOR {key}: MKV file path escapes bundle_dir {mkv_name!r}")
                elif not mkv_path.is_file():
                    errors.append(f"COMPARATOR {key}: missing MKV file {mkv_name!r}")
                else:
                    expected_sha = str(entry.get("mkvSha256", ""))
                    if len(expected_sha) != 64 or sha256_file(mkv_path) != expected_sha:
                        errors.append(f"COMPARATOR {key}: MKV SHA256 mismatch")

    return errors


def require_certified_comparator(
    bundle_dir: Path,
    manifest_path: Path,
    candidate_executable_sha256: Optional[str] = None,
) -> Dict[str, object]:
    """Load and certify the v0.1.6 comparator bundle or raise EvidenceBlockedError."""
    if not manifest_path.is_file():
        raise EvidenceBlockedError(f"BLOCKED: comparator manifest missing ({manifest_path.name})")
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvidenceBlockedError(f"BLOCKED: unreadable comparator manifest: {exc}") from exc
    errs = validate_comparator_bundle(
        bundle_dir,
        data,
        candidate_executable_sha256=candidate_executable_sha256,
        require_files_on_disk=True,
    )
    if errs:
        raise EvidenceBlockedError("BLOCKED: comparator certification failed: " + "; ".join(errs))
    return data
