"""Build provenance verification and external soak report re-validation."""

from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from tests.playtest.hardened import HARDENED_SCHEMA_VERSION
from tests.playtest.hardened.image_metrics import compute_sha256

SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")


def _is_strict_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_finite_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))


def git_head_sha(repo_root: Path) -> str:
    """Return full 40-char git HEAD SHA or 'unknown' outside a git checkout."""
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


def git_is_dirty(repo_root: Path) -> Optional[bool]:
    """Return True if git checkout has uncommitted changes, False if clean, None if unknown."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "status", "--porcelain"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0:
            return bool(proc.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def compute_source_digest(repo_root: Path) -> Optional[str]:
    """Compute canonical Source/ SHA-256 digest matching tools/shuangjin/engine/compiled.py."""
    source_dir = repo_root / "Source"
    if not source_dir.is_dir():
        return None
    hashes: Dict[str, str] = {}
    for path in source_dir.rglob("*"):
        if path.is_file():
            content = path.read_bytes().replace(b"\r\n", b"\n")
            hashes[path.relative_to(repo_root).as_posix()] = hashlib.sha256(content).hexdigest()
    if not hashes:
        return None
    payload = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def load_package_receipt(repo_root: Path) -> Optional[Dict[str, object]]:
    """Load Saved/Crossings/package.json receipt if present and valid."""
    receipt_path = repo_root / "Saved" / "Crossings" / "package.json"
    if not receipt_path.is_file():
        return None
    try:
        doc = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return doc if isinstance(doc, dict) else None


def collect_build_provenance(exe_path: Optional[Path], repo_root: Path) -> Dict[str, object]:
    """Collect verifiable git, Source/, packaged executable, and package.json provenance."""
    git_sha = git_head_sha(repo_root)
    dirty = git_is_dirty(repo_root)
    src_sha = compute_source_digest(repo_root)
    exe_sha = compute_sha256(exe_path) if (exe_path is not None and exe_path.is_file()) else None
    receipt = load_package_receipt(repo_root)

    rec_exe = str(receipt.get("gameModuleSha256", "")).lower() if isinstance(receipt, dict) else ""
    rec_src = str(receipt.get("sourceSha256", "")).lower() if isinstance(receipt, dict) else ""
    rec_exe_valid = rec_exe if SHA256_HEX_RE.match(rec_exe) else None
    rec_src_valid = rec_src if SHA256_HEX_RE.match(rec_src) else None

    exe_match = (exe_sha == rec_exe_valid) if (exe_sha and rec_exe_valid) else None
    src_match = (src_sha == rec_src_valid) if (src_sha and rec_src_valid) else None

    return {
        "gitCommit": git_sha,
        "dirtyWorkingTree": dirty,
        "sourceSha256": src_sha,
        "executableSha256": exe_sha,
        "packageReceiptFound": receipt is not None,
        "packageReceiptGameModuleSha256": rec_exe_valid,
        "packageReceiptSourceSha256": rec_src_valid,
        "packageReceiptExeMatch": exe_match,
        "packageReceiptSourceMatch": src_match,
    }


def check_build_provenance_consistency(
    provenance: Dict[str, object],
    *,
    live_execution: bool,
) -> List[str]:
    """Reject stale or mismatched packaged binaries when a package.json receipt is present."""
    if not live_execution or not provenance.get("packageReceiptFound"):
        return []
    reasons: List[str] = []
    if provenance.get("packageReceiptExeMatch") is False:
        reasons.append(
            "build provenance mismatch: packaged executable SHA-256 does not match Saved/Crossings/package.json"
        )
    if provenance.get("packageReceiptSourceMatch") is False:
        reasons.append(
            "build provenance mismatch: current Source/ digest does not match Saved/Crossings/package.json"
        )
    return reasons


def validate_material_audit_dict(
    mat_doc: Optional[Dict[str, object]],
    *,
    expected_check_id: str,
    expected_run_id: Optional[str] = None,
    missing_error: str = "missing material audit JSON",
) -> Dict[str, object]:
    """Strictly validate a C++ audit_materials JSON output file (fail-closed)."""
    if not isinstance(mat_doc, dict):
        return {
            "passed": False,
            "auditedComponentCount": 0,
            "auditedSlotCount": 0,
            "missingMaterialCount": -1,
            "reasons": [missing_error],
        }
    reasons: List[str] = []
    if mat_doc.get("checkId") != expected_check_id:
        reasons.append(f"material audit checkId={mat_doc.get('checkId')!r} != {expected_check_id!r}")
    if expected_run_id is not None and mat_doc.get("runId") != expected_run_id:
        reasons.append(f"material audit runId={mat_doc.get('runId')!r} != {expected_run_id!r}")

    comp = mat_doc.get("auditedComponentCount")
    slots = mat_doc.get("auditedSlotCount")
    missing = mat_doc.get("missingMaterialCount")
    if not _is_strict_int(comp) or int(comp) <= 0:
        reasons.append(f"material audit auditedComponentCount={comp!r} must be > 0")
    if not _is_strict_int(slots) or int(slots) <= 0:
        reasons.append(f"material audit auditedSlotCount={slots!r} must be > 0")
    if not _is_strict_int(missing) or int(missing) != 0:
        reasons.append(f"material audit missingMaterialCount={missing!r} must be integer 0")

    return {
        "passed": len(reasons) == 0,
        "runId": mat_doc.get("runId"),
        "auditedComponentCount": int(comp) if _is_strict_int(comp) else 0,
        "auditedSlotCount": int(slots) if _is_strict_int(slots) else 0,
        "missingMaterialCount": int(missing) if _is_strict_int(missing) else -1,
        "reasons": reasons,
    }


def _revalidate_soak_log(log_audit: object) -> List[str]:
    if not isinstance(log_audit, dict):
        return ["external soak missing logAudit object"]
    reasons: List[str] = []
    if log_audit.get("passed") is not True:
        reasons.append("external soak logAudit.passed is not true")
    if not _is_strict_int(log_audit.get("exitCode")) or log_audit["exitCode"] != 0:
        reasons.append(f"external soak logAudit.exitCode={log_audit.get('exitCode')!r} != 0")
    if log_audit.get("timedOut") is not False:
        reasons.append("external soak logAudit.timedOut is not false")
    if log_audit.get("mapLoaded") is not True:
        reasons.append("external soak logAudit.mapLoaded is not true")
    if log_audit.get("scriptFinishedPass") is not True or log_audit.get("scriptFinishedFail") is not False:
        reasons.append("external soak logAudit script completion invalid")
    for key in ("crashCount", "ensureCount", "fatalLogCount", "missingMaterialCount", "stuckWarningCount"):
        val = log_audit.get(key)
        if not _is_strict_int(val) or int(val) != 0:
            reasons.append(f"external soak logAudit.{key}={val!r} != 0")
    return reasons


def _revalidate_soak_perf(
    perf: object,
    *,
    max_mean_frame_ms: float,
    max_hitches_per_min: float,
    max_memory_growth_pct: float,
    min_soak_duration_sec: float,
    expected_resolution: Tuple[int, int],
) -> List[str]:
    if not isinstance(perf, dict):
        return ["external soak missing performance object"]
    reasons: List[str] = []

    frames = perf.get("wallFrameCount")
    if not _is_strict_int(frames) or int(frames) <= 0:
        reasons.append(f"external soak wallFrameCount={frames!r} must be > 0")

    dur = perf.get("wallDurationSec")
    if not _is_finite_number(dur) or float(dur) < min_soak_duration_sec:
        reasons.append(f"external soak wallDurationSec={dur!r} < required {min_soak_duration_sec:.1f}s")

    mean_ms = perf.get("meanWallFrameMs")
    if not _is_finite_number(mean_ms) or float(mean_ms) <= 0.0 or float(mean_ms) > max_mean_frame_ms:
        reasons.append(f"external soak meanWallFrameMs={mean_ms!r} exceeds (0, {max_mean_frame_ms:.1f}]ms")

    hitches = perf.get("hitchCount33ms")
    hpm = perf.get("hitchesPerMinute")
    if not _is_strict_int(hitches) or int(hitches) < 0:
        reasons.append(f"external soak hitchCount33ms={hitches!r} invalid")
    if not _is_finite_number(hpm) or float(hpm) < 0.0 or float(hpm) >= max_hitches_per_min:
        reasons.append(f"external soak hitchesPerMinute={hpm!r} >= {max_hitches_per_min:.1f}")
    elif _is_strict_int(hitches) and _is_finite_number(dur) and float(dur) > 0.0:
        recomputed_hpm = (int(hitches) / float(dur)) * 60.0
        if recomputed_hpm >= max_hitches_per_min:
            reasons.append(f"external soak recomputed hitchesPerMinute={recomputed_hpm:.3f} >= {max_hitches_per_min:.1f}")

    mem_base = perf.get("memoryBaselineMiB")
    mem_end = perf.get("memoryEndMiB")
    mem_growth = perf.get("memoryNetGrowthPct")
    if not _is_finite_number(mem_base) or float(mem_base) <= 0.0 or not _is_finite_number(mem_end) or float(mem_end) <= 0.0:
        reasons.append("external soak memoryBaselineMiB/memoryEndMiB must be positive")
    else:
        recomputed_growth = ((float(mem_end) - float(mem_base)) / float(mem_base)) * 100.0
        if recomputed_growth >= max_memory_growth_pct:
            reasons.append(f"external soak recomputed memoryNetGrowthPct={recomputed_growth:.3f}% >= {max_memory_growth_pct:.1f}%")
    if not _is_finite_number(mem_growth) or float(mem_growth) >= max_memory_growth_pct:
        reasons.append(f"external soak memoryNetGrowthPct={mem_growth!r} >= {max_memory_growth_pct:.1f}%")

    exp_res = [int(expected_resolution[0]), int(expected_resolution[1])]
    if perf.get("viewportSize") != exp_res or perf.get("backbufferSize") != exp_res:
        reasons.append(
            f"external soak resolution mismatch: viewport={perf.get('viewportSize')!r} "
            f"backbuffer={perf.get('backbufferSize')!r} != {exp_res!r}"
        )
    return reasons


def _revalidate_soak_hero_and_materials(
    hero_check: object,
    material_audit: object,
    *,
    min_hero_travel_cm: float,
) -> List[str]:
    reasons: List[str] = []
    if not isinstance(hero_check, dict):
        reasons.append("external soak missing heroCheck object")
    else:
        if hero_check.get("passed") is not True:
            reasons.append("external soak heroCheck.passed is not true")
        if not _is_strict_int(hero_check.get("stuckEventCount")) or hero_check["stuckEventCount"] != 0:
            reasons.append(f"external soak stuckEventCount={hero_check.get('stuckEventCount')!r} != 0")
        if not _is_strict_int(hero_check.get("missingMaterialCount")) or hero_check["missingMaterialCount"] != 0:
            reasons.append(f"external soak heroCheck.missingMaterialCount={hero_check.get('missingMaterialCount')!r} != 0")
        failed_asserts = hero_check.get("failedAssertions")
        if not isinstance(failed_asserts, list) or len(failed_asserts) != 0:
            reasons.append("external soak heroCheck has failed or missing assertions")
        hero = hero_check.get("hero")
        if not isinstance(hero, dict):
            reasons.append("external soak missing heroCheck.hero object")
        else:
            if hero.get("active") is not True or hero.get("hasBody") is not True:
                reasons.append("external soak hero.active/hasBody not true")
            rescues = hero.get("rescues")
            if not _is_strict_int(rescues) or int(rescues) != 0:
                reasons.append(f"external soak hero.rescues={rescues!r} != 0")
            travel = hero.get("totalTravelCm")
            if not _is_finite_number(travel) or float(travel) < min_hero_travel_cm:
                reasons.append(f"external soak hero.totalTravelCm={travel!r} < {min_hero_travel_cm:.1f}cm")

    if not isinstance(material_audit, dict):
        reasons.append("external soak missing materialAudit object")
    else:
        mat_check = validate_material_audit_dict(
            {**material_audit, "checkId": "HP-SOAK"},
            expected_check_id="HP-SOAK",
        )
        if not mat_check["passed"]:
            reasons.extend(f"external soak {r}" for r in mat_check["reasons"])
    return reasons


def _revalidate_soak_provenance(
    soak_prov: object,
    expected_provenance: Optional[Dict[str, object]],
) -> List[str]:
    if not isinstance(soak_prov, dict):
        return ["external soak missing buildProvenance metadata"]
    reasons: List[str] = []
    soak_exe = soak_prov.get("executableSha256")
    soak_src = soak_prov.get("sourceSha256")
    if not isinstance(soak_exe, str) or not SHA256_HEX_RE.match(soak_exe.lower()):
        reasons.append("external soak buildProvenance missing valid executableSha256")
    if expected_provenance is not None:
        exp_exe = expected_provenance.get("executableSha256")
        if isinstance(exp_exe, str) and exp_exe and (not isinstance(soak_exe, str) or soak_exe.lower() != exp_exe.lower()):
            reasons.append("external soak executableSha256 does not match current packaged binary")
        exp_src = expected_provenance.get("sourceSha256")
        if isinstance(exp_src, str) and exp_src and (not isinstance(soak_src, str) or soak_src.lower() != exp_src.lower()):
            reasons.append("external soak sourceSha256 does not match current checkout Source/")
    return reasons


def revalidate_external_soak_report(
    path: Path,
    *,
    max_mean_frame_ms: float,
    max_hitches_per_min: float,
    max_memory_growth_pct: float,
    min_soak_duration_sec: float,
    min_hero_travel_cm: float,
    expected_resolution: Tuple[int, int],
    expected_provenance: Optional[Dict[str, object]],
) -> Dict[str, object]:
    """Load and strictly re-validate an external HP-SOAK JSON report against thresholds and build provenance."""
    if not path.is_file():
        return {"checkId": "HP-SOAK", "passed": False, "revalidated": True, "reasons": [f"missing soak report {path.name}"]}
    try:
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {"checkId": "HP-SOAK", "passed": False, "revalidated": True, "reasons": [f"invalid soak report JSON: {exc}"]}
    if not isinstance(doc, dict):
        return {"checkId": "HP-SOAK", "passed": False, "revalidated": True, "reasons": ["soak report must be a JSON object"]}

    soak: Optional[Dict[str, object]] = None
    soak_prov: object = None
    soak_elapsed: Optional[float] = None
    if doc.get("schemaVersion") == HARDENED_SCHEMA_VERSION and isinstance(doc.get("soak"), dict):
        soak = doc["soak"]
        soak_prov = doc.get("buildProvenance") or soak.get("buildProvenance")
        raw_el = doc.get("totalElapsedSec", soak.get("elapsedSec"))
        soak_elapsed = float(raw_el) if _is_finite_number(raw_el) else None
    elif doc.get("checkId") == "HP-SOAK" and "soak" not in doc:
        soak = doc
        soak_prov = doc.get("buildProvenance")
        raw_el = doc.get("elapsedSec")
        soak_elapsed = float(raw_el) if _is_finite_number(raw_el) else None

    if soak is None or soak.get("checkId") != "HP-SOAK":
        return {
            "checkId": "HP-SOAK",
            "passed": False,
            "revalidated": True,
            "reasons": ["external soak report does not contain a valid HP-SOAK payload"],
        }

    reasons: List[str] = []
    reasons.extend(_revalidate_soak_log(soak.get("logAudit")))
    reasons.extend(
        _revalidate_soak_perf(
            soak.get("performance"),
            max_mean_frame_ms=max_mean_frame_ms,
            max_hitches_per_min=max_hitches_per_min,
            max_memory_growth_pct=max_memory_growth_pct,
            min_soak_duration_sec=min_soak_duration_sec,
            expected_resolution=expected_resolution,
        )
    )
    reasons.extend(
        _revalidate_soak_hero_and_materials(
            soak.get("heroCheck"),
            soak.get("materialAudit"),
            min_hero_travel_cm=min_hero_travel_cm,
        )
    )
    reasons.extend(_revalidate_soak_provenance(soak_prov, expected_provenance))

    return {
        "checkId": "HP-SOAK",
        "passed": len(reasons) == 0,
        "revalidated": True,
        "elapsedSec": round(soak_elapsed, 3) if soak_elapsed is not None else None,
        "buildProvenance": soak_prov if isinstance(soak_prov, dict) else None,
        "logAudit": soak.get("logAudit"),
        "performance": soak.get("performance"),
        "heroCheck": soak.get("heroCheck"),
        "materialAudit": soak.get("materialAudit"),
        "reasons": reasons,
    }
