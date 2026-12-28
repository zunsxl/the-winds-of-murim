"""Strict UE5 packaged log auditor and PII/path sanitizer for hardened playtests."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

GAME_MAP_MARKER = "Bringing World /Game/Maps/L_ShuangjinCrossings"
SCRIPT_PASS_MARKER = "Playtest script finished: PASS"
SCRIPT_FAIL_MARKER = "Playtest script finished: FAIL"

TIMESTAMP_PREFIX_RE = re.compile(r"^(?:\[[\d.:\-]+\])?(?:\[\s*\d+\])?")
PII_PATH_RE = re.compile(
    r"""(?:[A-Za-z]:(?:\\{1,2}|/)Users(?:\\{1,2}|/)[^\s\\/"'`<>]+|/(?:Users|home)/[^\s/"'`<>]+)""",
    re.IGNORECASE,
)
DRIVE_PATH_RE = re.compile(r"""[A-Za-z]:\\[^\s"'`<>]+""")

CRASH_RE = re.compile(
    r"Fatal error:|Unhandled Exception|(?<!Playtest )Assertion failed:|"
    r"=== Critical error: ===|\bLog\w+:\s*Fatal:|^\w+:\s*Fatal:",
    re.IGNORECASE,
)
ENSURE_RE = re.compile(r"Ensure condition failed|=== Handled ensure: ===", re.IGNORECASE)
FATAL_LOG_RE = re.compile(
    r"(?:\bLog\w+|^\w+):\s*Error:|Playtest assertion failed:|City atmosphere rejected|"
    r"Hero mesh .* is not here yet|Rejected invalid -MurimPlaytestIni",
    re.IGNORECASE,
)
MISSING_MATERIAL_RE = re.compile(
    r"Default ?Material will be used|WorldGridMaterial|used on Nanite static mesh|"
    r"missing usage flag|Failed to compile Material|Failed to load.*Material",
    re.IGNORECASE,
)
BENIGN_MATERIAL_LOG_RE = re.compile(
    r"LogStreaming:\s*Display:\s*Partially loaded package\s+/Engine/EngineMaterials/"
    r"(?:WorldGridMaterial|Default\w*Material)\b",
    re.IGNORECASE,
)
STUCK_LOG_RE = re.compile(r"Playtest hero stuck detected", re.IGNORECASE)

MAX_SNIPPETS_PER_CATEGORY = 25
MAX_SNIPPET_CHARS = 240


def sanitize_text(text: str, repo_root: Optional[Path] = None) -> str:
    """Redact local user paths and strip checkout prefixes so no PII enters reports."""
    cleaned = TIMESTAMP_PREFIX_RE.sub("", text).strip()
    if repo_root is not None:
        for variant in {str(repo_root), repo_root.as_posix()}:
            cleaned = re.sub(re.escape(variant) + r"[\\/]?", "", cleaned, flags=re.IGNORECASE)
    cleaned = PII_PATH_RE.sub("<redacted>", cleaned)
    return cleaned[:MAX_SNIPPET_CHARS]


def sanitize_path_for_report(path: Path, repo_root: Path) -> str:
    """Return a repo-relative POSIX path, or sanitized filename if outside the repo."""
    try:
        rel = path.resolve().relative_to(repo_root.resolve()).as_posix()
        return PII_PATH_RE.sub("<redacted>", rel)
    except ValueError:
        return PII_PATH_RE.sub("<redacted>", path.name)


def find_pii_leaks(text: str) -> List[str]:
    """Return any matched local user path strings found in text (empty means clean)."""
    return [m.group(0) for m in PII_PATH_RE.finditer(text)]


def sanitize_report_tree(value: object, repo_root: Optional[Path] = None) -> object:
    """Recursively sanitize every string in a JSON-serializable object tree."""
    if isinstance(value, str):
        out = value
        if repo_root is not None:
            for variant in {str(repo_root), repo_root.as_posix()}:
                out = re.sub(re.escape(variant) + r"[\\/]?", "", out, flags=re.IGNORECASE)
        return PII_PATH_RE.sub("<redacted>", out)
    if isinstance(value, list):
        return [sanitize_report_tree(item, repo_root) for item in value]
    if isinstance(value, tuple):
        return [sanitize_report_tree(item, repo_root) for item in value]
    if isinstance(value, dict):
        return {str(k): sanitize_report_tree(v, repo_root) for k, v in value.items()}
    return value


def _append_bounded(bucket: List[str], snippet: str) -> None:
    if len(bucket) < MAX_SNIPPETS_PER_CATEGORY:
        bucket.append(snippet)


def audit_log_text(
    log_text: str,
    *,
    exit_code: int = 0,
    timed_out: bool = False,
    repo_root: Optional[Path] = None,
    require_map_marker: bool = True,
    require_script_pass: bool = True,
) -> Dict[str, object]:
    """Audit packaged UE5 stdout/log text for crashes, ensures, fatal logs, missing materials, and completion."""
    crashes: List[str] = []
    ensures: List[str] = []
    fatal_logs: List[str] = []
    missing_materials: List[str] = []
    stuck_warnings: List[str] = []

    crash_count = 0
    ensure_count = 0
    fatal_log_count = 0
    missing_material_count = 0
    stuck_warning_count = 0

    map_loaded = False
    saw_script_pass = False
    saw_script_fail = False

    for raw_line in log_text.splitlines():
        line = TIMESTAMP_PREFIX_RE.sub("", raw_line).strip()
        if not line:
            continue
        if GAME_MAP_MARKER in line:
            map_loaded = True
        if SCRIPT_PASS_MARKER in line:
            saw_script_pass = True
        if SCRIPT_FAIL_MARKER in line:
            saw_script_fail = True

        snippet = sanitize_text(line, repo_root)
        is_crash = bool(CRASH_RE.search(line))
        is_ensure = bool(ENSURE_RE.search(line))
        if is_crash:
            crash_count += 1
            _append_bounded(crashes, snippet)
        if is_ensure:
            ensure_count += 1
            _append_bounded(ensures, snippet)
        if FATAL_LOG_RE.search(line) and not is_crash and not is_ensure:
            fatal_log_count += 1
            _append_bounded(fatal_logs, snippet)
        if MISSING_MATERIAL_RE.search(line) and not BENIGN_MATERIAL_LOG_RE.search(line):
            missing_material_count += 1
            _append_bounded(missing_materials, snippet)
        if STUCK_LOG_RE.search(line):
            stuck_warning_count += 1
            _append_bounded(stuck_warnings, snippet)

    if timed_out:
        crash_count += 1
        _append_bounded(crashes, "process timed out before completing playtest script")
    elif exit_code != 0:
        crash_count += 1
        _append_bounded(crashes, f"non-zero process exit code: {exit_code}")

    reasons: List[str] = []
    if crash_count > 0:
        reasons.append(f"crashes={crash_count}")
    if ensure_count > 0:
        reasons.append(f"ensures={ensure_count}")
    if fatal_log_count > 0:
        reasons.append(f"fatalLogs={fatal_log_count}")
    if missing_material_count > 0:
        reasons.append(f"missingMaterials={missing_material_count}")
    if stuck_warning_count > 0:
        reasons.append(f"stuckWarnings={stuck_warning_count}")
    if require_map_marker and not map_loaded:
        reasons.append(f"missing map marker ({GAME_MAP_MARKER})")
    if require_script_pass and (not saw_script_pass or saw_script_fail):
        reasons.append(
            f"script completion failed (passMarker={saw_script_pass}, failMarker={saw_script_fail})"
        )

    return {
        "passed": len(reasons) == 0,
        "exitCode": int(exit_code),
        "timedOut": bool(timed_out),
        "mapLoaded": map_loaded,
        "scriptFinishedPass": saw_script_pass and not saw_script_fail,
        "scriptFinishedFail": saw_script_fail,
        "crashCount": crash_count,
        "ensureCount": ensure_count,
        "fatalLogCount": fatal_log_count,
        "missingMaterialCount": missing_material_count,
        "stuckWarningCount": stuck_warning_count,
        "crashes": crashes,
        "ensures": ensures,
        "fatalLogs": fatal_logs,
        "missingMaterials": missing_materials,
        "stuckWarnings": stuck_warnings,
        "reasons": reasons,
    }


def audit_log_file(
    log_path: Path,
    *,
    exit_code: int = 0,
    timed_out: bool = False,
    repo_root: Optional[Path] = None,
    require_map_marker: bool = True,
    require_script_pass: bool = True,
) -> Dict[str, object]:
    """Read and audit a UE5 log file from disk."""
    if not log_path.is_file():
        return {
            "passed": False,
            "exitCode": int(exit_code),
            "timedOut": bool(timed_out),
            "mapLoaded": False,
            "scriptFinishedPass": False,
            "scriptFinishedFail": False,
            "crashCount": 1,
            "ensureCount": 0,
            "fatalLogCount": 0,
            "missingMaterialCount": 0,
            "stuckWarningCount": 0,
            "crashes": [f"missing log file: {log_path.name}"],
            "ensures": [],
            "fatalLogs": [],
            "missingMaterials": [],
            "stuckWarnings": [],
            "reasons": [f"missing log file: {log_path.name}"],
        }
    text = log_path.read_text(encoding="utf-8", errors="replace")
    return audit_log_text(
        text,
        exit_code=exit_code,
        timed_out=timed_out,
        repo_root=repo_root,
        require_map_marker=require_map_marker,
        require_script_pass=require_script_pass,
    )


def _safe_nonneg_int(value: object) -> Tuple[int, bool]:
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value, True
    return 0, False


def summarize_log_audits(audits: Sequence[Tuple[str, Dict[str, object]]]) -> Dict[str, object]:
    """Aggregate crash/ensure/fatal/material counts safely across audited runs without failing on malformed dicts."""
    keys = (
        ("crashCount", "totalCrashes"),
        ("ensureCount", "totalEnsures"),
        ("fatalLogCount", "totalFatalLogs"),
        ("missingMaterialCount", "totalMissingMaterials"),
        ("stuckWarningCount", "totalStuckWarnings"),
    )
    totals = {out_key: 0 for _, out_key in keys}
    passed_runs = 0
    invalid_audits = 0
    for _, audit in audits:
        if not isinstance(audit, dict):
            invalid_audits += 1
            continue
        if audit.get("passed") is True:
            passed_runs += 1
        audit_bad = False
        for src_key, out_key in keys:
            val, ok = _safe_nonneg_int(audit.get(src_key, 0))
            totals[out_key] += val
            if not ok:
                audit_bad = True
        if audit_bad:
            invalid_audits += 1
    return {
        "totalRuns": len(audits),
        "passedRuns": passed_runs,
        "invalidAuditCount": invalid_audits,
        **totals,
    }
