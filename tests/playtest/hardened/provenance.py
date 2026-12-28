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
CITY_MAP_REL = "Content/Maps/L_ShuangjinCrossings.umap"
CITY_DETAIL_MAP_REL = "Content/Maps/L_ShuangjinCrossings_Detail.umap"
CITY_ASSET_FOLDERS: Tuple[str, ...] = (
    "Shuangjin",
    "Core",
    "Materials",
    "UI",
    "VFX",
    "Data",
    "Environment/Lighting",
    "Environment/Shuangjin/Motion",
)
CITY_ASSET_SUFFIXES = {".uasset", ".uexp", ".ubulk", ".uptnl", ".json"}
MEAN_FRAME_CONSISTENCY_TOL_MS = 0.25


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


def _clean_engine_config(text: str) -> bytes:
    cleaned = re.sub(r"(?ms)^\[/Script/AndroidFileServerEditor\..*?(?=^\[|\Z)", "", text)
    return (cleaned.rstrip("\n") + "\n").encode("utf-8")


def compute_content_digests(repo_root: Path) -> Optional[Dict[str, str]]:
    """Compute canonical map/atmosphere/cityInputs SHA-256 digests matching tools/shuangjin/engine/capture.py."""
    map_path = repo_root / CITY_MAP_REL
    uproject_path = repo_root / "TheWindsOfMurim.uproject"
    config_dir = repo_root / "Config"
    if not (map_path.is_file() and uproject_path.is_file() and config_dir.is_dir()):
        return None

    paths: List[Path] = [map_path, uproject_path, *(p for p in config_dir.rglob("*.ini") if p.is_file())]
    detail_path = repo_root / CITY_DETAIL_MAP_REL
    if detail_path.is_file():
        paths.append(detail_path)
    for folder in CITY_ASSET_FOLDERS:
        root_folder = repo_root / "Content" / folder
        if root_folder.is_dir():
            paths.extend(
                p for p in root_folder.rglob("*") if p.is_file() and p.suffix.lower() in CITY_ASSET_SUFFIXES
            )

    hashes: Dict[str, str] = {}
    for path in paths:
        name = path.relative_to(repo_root).as_posix()
        if path.suffix.lower() in (".ini", ".uproject"):
            text = path.read_text(encoding="utf-8")
            raw = _clean_engine_config(text) if name == "Config/DefaultEngine.ini" else text.encode("utf-8")
            hashes[name] = hashlib.sha256(raw).hexdigest()
        else:
            with path.open("rb") as stream:
                if stream.peek(64).startswith(b"version https://git-lfs.github.com/spec/"):
                    return None
                hashes[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    manifest = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "mapSha256": hashes[CITY_MAP_REL],
        "atmosphereSha256": hashes.get("Content/Data/Crossings/Atmosphere.json", ""),
        "cityInputsSha256": hashlib.sha256(b"city-inputs-v1\n" + manifest).hexdigest(),
    }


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


def _valid_hex_sha(receipt: Optional[Dict[str, object]], key: str) -> Optional[str]:
    if not isinstance(receipt, dict):
        return None
    raw = str(receipt.get(key, "")).lower()
    return raw if SHA256_HEX_RE.match(raw) else None


def collect_build_provenance(exe_path: Optional[Path], repo_root: Path) -> Dict[str, object]:
    """Collect verifiable git, Source/, cooked content, executable, and package.json provenance."""
    git_sha = git_head_sha(repo_root)
    dirty = git_is_dirty(repo_root)
    src_sha = compute_source_digest(repo_root)
    content = compute_content_digests(repo_root)
    exe_sha = compute_sha256(exe_path) if (exe_path is not None and exe_path.is_file()) else None
    receipt = load_package_receipt(repo_root)

    rec_exe = _valid_hex_sha(receipt, "gameModuleSha256")
    rec_src = _valid_hex_sha(receipt, "sourceSha256")
    rec_pkg = _valid_hex_sha(receipt, "packageSha256")
    rec_map = _valid_hex_sha(receipt, "mapSha256")
    rec_atmo = _valid_hex_sha(receipt, "atmosphereSha256")
    rec_city = _valid_hex_sha(receipt, "cityInputsSha256")

    map_sha = content["mapSha256"] if content else None
    atmo_sha = content["atmosphereSha256"] if content else None
    city_sha = content["cityInputsSha256"] if content else None

    return {
        "gitCommit": git_sha,
        "dirtyWorkingTree": dirty,
        "sourceSha256": src_sha,
        "executableSha256": exe_sha,
        "mapSha256": map_sha,
        "atmosphereSha256": atmo_sha,
        "cityInputsSha256": city_sha,
        "packageReceiptFound": receipt is not None,
        "packageReceiptGameModuleSha256": rec_exe,
        "packageReceiptSourceSha256": rec_src,
        "packageReceiptPackageSha256": rec_pkg,
        "packageReceiptExeMatch": (exe_sha == rec_exe) if (exe_sha and rec_exe) else None,
        "packageReceiptSourceMatch": (src_sha == rec_src) if (src_sha and rec_src) else None,
        "packageReceiptMapMatch": (map_sha == rec_map) if (map_sha and rec_map) else None,
        "packageReceiptAtmosphereMatch": (atmo_sha == rec_atmo) if (atmo_sha and rec_atmo) else None,
        "packageReceiptCityInputsMatch": (city_sha == rec_city) if (city_sha and rec_city) else None,
    }


def check_build_provenance_consistency(
    provenance: Dict[str, object],
    *,
    live_execution: bool,
) -> List[str]:
    """Require verified package.json receipt matching executable, Source/, and cooked content on live runs."""
    if not live_execution:
        return []
    if provenance.get("packageReceiptFound") is not True:
        return [
            "build provenance missing: Saved/Crossings/package.json receipt not found or invalid "
            "(run tools/shuangjin/engine/package.py build)"
        ]
    reasons: List[str] = []
    if provenance.get("packageReceiptExeMatch") is not True:
        reasons.append(
            "build provenance mismatch: packaged executable SHA-256 does not match Saved/Crossings/package.json"
        )
    if provenance.get("packageReceiptSourceMatch") is not True:
        reasons.append(
            "build provenance mismatch: current Source/ digest does not match Saved/Crossings/package.json"
        )
    if provenance.get("cityInputsSha256") is not None:
        for match_key, label in (
            ("packageReceiptMapMatch", "L_ShuangjinCrossings map"),
            ("packageReceiptAtmosphereMatch", "Atmosphere.json"),
            ("packageReceiptCityInputsMatch", "cooked city inputs"),
        ):
            if provenance.get(match_key) is not True:
                reasons.append(
                    f"build provenance mismatch: current {label} digest does not match Saved/Crossings/package.json"
                )
    return reasons


def validate_material_audit_dict(
    mat_doc: Optional[Dict[str, object]],
    *,
    expected_check_id: str,
    expected_run_id: Optional[str] = None,
    required_run_id_prefix: Optional[str] = None,
    missing_error: str = "missing material audit JSON",
) -> Dict[str, object]:
    """Strictly validate a C++ audit_materials JSON output file (fail-closed)."""
    if not isinstance(mat_doc, dict):
        return {
            "passed": False,
            "checkId": None,
            "runId": None,
            "auditedComponentCount": 0,
            "auditedSlotCount": 0,
            "missingMaterialCount": -1,
            "reasons": [missing_error],
        }
    reasons: List[str] = []
    if mat_doc.get("checkId") != expected_check_id:
        reasons.append(f"material audit checkId={mat_doc.get('checkId')!r} != {expected_check_id!r}")
    run_id = mat_doc.get("runId")
    if expected_run_id is not None and run_id != expected_run_id:
        reasons.append(f"material audit runId={run_id!r} != {expected_run_id!r}")
    if required_run_id_prefix is not None:
        if not isinstance(run_id, str) or not run_id.startswith(required_run_id_prefix):
            reasons.append(f"material audit runId={run_id!r} must start with {required_run_id_prefix!r}")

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
        "checkId": mat_doc.get("checkId"),
        "runId": run_id,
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
    if perf.get("passed") is not True:
        reasons.append("external soak performance.passed is not true")
    if perf.get("windowName") != "soak_5min":
        reasons.append(f"external soak performance.windowName={perf.get('windowName')!r} != 'soak_5min'")
    perf_reasons = perf.get("reasons")
    if perf_reasons is not None and (not isinstance(perf_reasons, list) or len(perf_reasons) != 0):
        reasons.append("external soak performance.reasons is non-empty")

    frames = perf.get("wallFrameCount")
    if not _is_strict_int(frames) or int(frames) <= 0:
        reasons.append(f"external soak wallFrameCount={frames!r} must be > 0")

    dur = perf.get("wallDurationSec")
    if not _is_finite_number(dur) or float(dur) < min_soak_duration_sec:
        reasons.append(f"external soak wallDurationSec={dur!r} < required {min_soak_duration_sec:.1f}s")

    mean_ms = perf.get("meanWallFrameMs")
    if not _is_finite_number(mean_ms) or float(mean_ms) <= 0.0 or float(mean_ms) > max_mean_frame_ms:
        reasons.append(f"external soak meanWallFrameMs={mean_ms!r} exceeds (0, {max_mean_frame_ms:.1f}]ms")
    if _is_strict_int(frames) and int(frames) > 0 and _is_finite_number(dur) and float(dur) > 0.0:
        implied_mean = (float(dur) * 1000.0) / int(frames)
        if implied_mean > max_mean_frame_ms:
            reasons.append(f"external soak recomputed meanWallFrameMs={implied_mean:.3f}ms > {max_mean_frame_ms:.1f}ms")
        elif _is_finite_number(mean_ms) and abs(implied_mean - float(mean_ms)) > MEAN_FRAME_CONSISTENCY_TOL_MS:
            reasons.append(
                f"external soak meanWallFrameMs={float(mean_ms):.3f}ms inconsistent with "
                f"wallDurationSec/wallFrameCount ({implied_mean:.3f}ms)"
            )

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
            hero_stuck = hero.get("stuckEventCount")
            if not _is_strict_int(hero_stuck) or int(hero_stuck) != 0:
                reasons.append(f"external soak hero.stuckEventCount={hero_stuck!r} != 0")
            rescues = hero.get("rescues")
            if not _is_strict_int(rescues) or int(rescues) != 0:
                reasons.append(f"external soak hero.rescues={rescues!r} != 0")
            travel = hero.get("totalTravelCm")
            if not _is_finite_number(travel) or float(travel) < min_hero_travel_cm:
                reasons.append(f"external soak hero.totalTravelCm={travel!r} < {min_hero_travel_cm:.1f}cm")

    if not isinstance(material_audit, dict):
        reasons.append("external soak missing materialAudit object")
    else:
        if material_audit.get("passed") is not True:
            reasons.append("external soak materialAudit.passed is not true")
        mat_check = validate_material_audit_dict(
            material_audit,
            expected_check_id="HP-SOAK",
            required_run_id_prefix="HP-SOAK_",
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
    if not isinstance(soak_exe, str) or not SHA256_HEX_RE.match(soak_exe.lower()):
        reasons.append("external soak buildProvenance missing valid executableSha256")
    if expected_provenance is not None:
        for key, label in (
            ("executableSha256", "executableSha256"),
            ("sourceSha256", "sourceSha256"),
            ("mapSha256", "mapSha256"),
            ("atmosphereSha256", "atmosphereSha256"),
            ("cityInputsSha256", "cityInputsSha256"),
            ("packageReceiptPackageSha256", "packageSha256"),
        ):
            exp_val = expected_provenance.get(key)
            if isinstance(exp_val, str) and exp_val:
                got_val = soak_prov.get(key)
                if not isinstance(got_val, str) or got_val.lower() != exp_val.lower():
                    reasons.append(f"external soak {label} does not match current checkout/build")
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

    reasons: List[str] = []
    soak: Optional[Dict[str, object]] = None
    soak_prov: object = None
    soak_elapsed: Optional[float] = None
    if doc.get("schemaVersion") == HARDENED_SCHEMA_VERSION and isinstance(doc.get("soak"), dict):
        if doc.get("status") != "PASS" or doc.get("passed") is not True:
            reasons.append(f"external soak report verdict is not PASS (status={doc.get('status')!r}, passed={doc.get('passed')!r})")
        if doc.get("failures") not in (None, []):
            reasons.append("external soak report contains recorded failures")
        soak = doc["soak"]
        soak_prov = doc.get("buildProvenance") or soak.get("buildProvenance")
        raw_el = soak.get("elapsedSec") if _is_finite_number(soak.get("elapsedSec")) else doc.get("totalElapsedSec")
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

    if soak.get("passed") is not True:
        reasons.append("external soak payload passed is not true")
    if soak.get("reasons") not in (None, []):
        reasons.append("external soak payload contains recorded failure reasons")

    perf = soak.get("performance")
    wall_dur = float(perf["wallDurationSec"]) if isinstance(perf, dict) and _is_finite_number(perf.get("wallDurationSec")) else None
    if soak_elapsed is None or soak_elapsed <= 0.0:
        reasons.append("external soak missing positive elapsedSec")
    elif wall_dur is not None and soak_elapsed < wall_dur:
        reasons.append(f"external soak elapsedSec={soak_elapsed:.3f}s < measured wallDurationSec={wall_dur:.3f}s")

    reasons.extend(_revalidate_soak_log(soak.get("logAudit")))
    reasons.extend(
        _revalidate_soak_perf(
            perf,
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
        "performance": perf,
        "heroCheck": soak.get("heroCheck"),
        "materialAudit": soak.get("materialAudit"),
        "reasons": reasons,
    }
