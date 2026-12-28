#!/usr/bin/env python3
"""Subprocess-aware coverage.py runner and per-directory report aggregator.

Runs unittest targets concurrently with coverage.py parallel + subprocess tracking
in an isolated temporary directory (keeping the repository checkout spotless),
combines all parent and child shards, and produces deterministic per-directory
and per-file line-coverage summaries.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

if __name__ == "__main__":
    sys.dont_write_bytecode = True

_GIT_CONTEXT_ENV_KEYS = frozenset(
    {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR", "COVERAGE_FILE"}
)
_COV_SUBPROC_STRIP_KEYS = _GIT_CONTEXT_ENV_KEYS | {"COVERAGE_PROCESS_START"}
_TEST_PY_NAME_RE = re.compile(r"^(?:test_.*|.*_test)\.py$", re.IGNORECASE)

CORE_COVERAGE_DIRS: Tuple[str, ...] = (
    "quality-gates/tests",
    ".agents/skills/issues-pipeline/scripts",
    ".agents/skills/release-pipeline/scripts",
    ".agents/skills/verification-pipeline/scripts",
    ".agents/skills/windows-build/scripts",
    ".agents/skills/workflow/scripts",
)

CORE_COVERAGE_FILES: Tuple[str, ...] = (
    "tests/test_pipeline_git_fixture.py",
)

TOOLS_COVERAGE_DIRS: Tuple[str, ...] = (
    "tools/perf",
    "tools/city",
    "tools/terrain",
    "tools/dcc",
    "tools/dcc/hero/animation",
    "tools/dcc/hero/character",
    "tools/ue_import",
    "tools/shuangjin/common",
    "tools/shuangjin/engine",
    "tools/shuangjin/survey",
    "tools/shuangjin/surface",
)

# Explicit headless suites inside mixed pure-Python/Blender directories.
TOOLS_EXPLICIT_SUITES: Tuple[str, ...] = (
    "tools/art/verify_release_notices.py",
    "tools/test_phase2_tooling.py",
    "tools/dcc/shuangjin_r2/test_r2_pure_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_audit_assemble_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_tiles_engine_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_face_hair_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_groom_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_surface_cov.py",
    "tools/dcc/shuangjin_r2/test_check_hair.py",
    "tools/dcc/shuangjin_r2/test_check_head.py",
    "tools/shuangjin/nature/test_nature_pure_cov.py",
    "tools/shuangjin/nature/test_nature_placement_cov.py",
    "tools/shuangjin/nature/test_repair.py",
    "tools/shuangjin/nature/test_planting.py",
    "tools/shuangjin/infra/test_infra_pure_cov.py",
    "tools/shuangjin/infra/test_infra_check_cov.py",
    "tools/shuangjin/infra/test_forks.py",
    "tools/shuangjin/dressing/test_dressing_pure_cov.py",
)

# Dedicated tools/art suites (excludes legacy v0.2.20 city art regression sweeps
# in tools/art/test_shuangjin_*.py that read historical LFS art snapshots).
TOOLS_ART_PREFIX_EXCLUSION = "tools/art/test_shuangjin_"


@dataclass
class SuiteRunResult:
    target: str
    status: str  # PASS | FAIL | TIMEOUT | ERROR
    duration_ms: int
    returncode: int
    tail: str = ""


def coverage_available() -> bool:
    """Return True if the coverage.py package is importable in the active interpreter."""
    return importlib.util.find_spec("coverage") is not None


def resolve_rcfile(repo: Path, rcfile: Optional[Path] = None) -> Path:
    """Locate the coverage.py configuration file (.coveragerc)."""
    if rcfile is not None:
        return Path(rcfile).expanduser().resolve()
    candidate = Path(repo).resolve() / ".coveragerc"
    if candidate.is_file():
        return candidate
    fallback = Path(__file__).resolve().parents[1] / ".coveragerc"
    return fallback if fallback.is_file() else candidate


def _discover_dir_tests(repo: Path, rel_dir: str) -> List[str]:
    folder = repo / rel_dir
    if not folder.is_dir():
        return []
    found: List[str] = []
    for fp in sorted(folder.glob("*.py")):
        if _TEST_PY_NAME_RE.match(fp.name):
            found.append(fp.relative_to(repo).as_posix())
    return found


def discover_scoped_suites(repo: Path, group: str = "all") -> List[str]:
    """Deterministically collect unittest targets for core, tools, or all scoped modules."""
    repo_resolved = Path(repo).resolve()
    targets: List[str] = []
    if group in ("core", "all"):
        for rel_dir in CORE_COVERAGE_DIRS:
            targets.extend(_discover_dir_tests(repo_resolved, rel_dir))
        for rel_file in CORE_COVERAGE_FILES:
            if (repo_resolved / rel_file).is_file():
                targets.append(rel_file)
    if group in ("tools", "all"):
        for rel_dir in TOOLS_COVERAGE_DIRS:
            for item in _discover_dir_tests(repo_resolved, rel_dir):
                if item != "tools/terrain/test_shuangjin_terrain.py":
                    targets.append(item)
        for item in _discover_dir_tests(repo_resolved, "tools/art"):
            if not item.startswith(TOOLS_ART_PREFIX_EXCLUSION):
                targets.append(item)
        for extra in TOOLS_EXPLICIT_SUITES:
            if (repo_resolved / extra).is_file():
                targets.append(extra)
    return sorted(set(targets))


def _directory_bucket(rel_posix: str) -> str:
    """Group a repository-relative source file into a human-readable directory bucket."""
    parts = rel_posix.split("/")
    if parts[0] == ".agents" and len(parts) >= 4:
        return "/".join(parts[:4])
    if parts[0] == "quality-gates":
        return "quality-gates"
    if parts[0] == "tests":
        return "tests"
    if parts[0] == "tools" and len(parts) >= 5 and parts[1] == "dcc" and parts[2] == "hero":
        return "/".join(parts[:4])
    if parts[0] == "tools" and len(parts) >= 4 and parts[1] == "dcc" and parts[2] == "shuangjin_r2":
        return "/".join(parts[:3])
    if parts[0] == "tools" and len(parts) >= 4 and parts[1] == "shuangjin":
        return "/".join(parts[:3])
    if parts[0] == "tools" and len(parts) >= 3:
        return "/".join(parts[:2])
    return parts[0] if len(parts) >= 2 else "."


def _normalize_cov_rel(raw_path: str, repo: Path) -> str:
    candidate = Path(raw_path)
    repo_resolved = repo.resolve()
    if candidate.is_absolute():
        try:
            return candidate.resolve().relative_to(repo_resolved).as_posix()
        except ValueError:
            return candidate.as_posix()
    rel = raw_path.replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return rel.lstrip("/")


def build_directory_summary(cov_data: Dict[str, Any], repo: Path) -> Dict[str, Any]:
    """Aggregate coverage.py JSON output into per-directory and total statistics."""
    files_map = cov_data.get("files") if isinstance(cov_data.get("files"), dict) else {}
    buckets: Dict[str, Dict[str, Any]] = {}
    file_rows: List[Dict[str, Any]] = []
    total_stmts = 0
    total_covered = 0
    total_missed = 0

    for raw_name, info in sorted(files_map.items()):
        summary = info.get("summary") if isinstance(info, dict) else None
        if not isinstance(summary, dict):
            continue
        rel = _normalize_cov_rel(raw_name, repo)
        stmts = int(summary.get("num_statements", 0))
        if stmts == 0:
            continue
        covered = int(summary.get("covered_lines", 0))
        missed = int(summary.get("missing_lines", max(0, stmts - covered)))
        pct = round((100.0 * covered / stmts), 2) if stmts > 0 else 100.0
        file_rows.append(
            {
                "file": rel,
                "statements": stmts,
                "covered": covered,
                "missed": missed,
                "percent": pct,
            }
        )
        bucket = _directory_bucket(rel)
        entry = buckets.setdefault(
            bucket,
            {"directory": bucket, "files": 0, "statements": 0, "covered": 0, "missed": 0},
        )
        entry["files"] += 1
        entry["statements"] += stmts
        entry["covered"] += covered
        entry["missed"] += missed
        total_stmts += stmts
        total_covered += covered
        total_missed += missed

    directories: List[Dict[str, Any]] = []
    for key in sorted(buckets):
        entry = buckets[key]
        stmts = entry["statements"]
        entry["percent"] = round((100.0 * entry["covered"] / stmts), 2) if stmts > 0 else 100.0
        directories.append(entry)

    total_pct = round((100.0 * total_covered / total_stmts), 2) if total_stmts > 0 else 0.0
    return {
        "total": {
            "files": len(file_rows),
            "statements": total_stmts,
            "covered": total_covered,
            "missed": total_missed,
            "percent": total_pct,
        },
        "directories": directories,
        "files": file_rows,
    }


def format_directory_table(summary: Dict[str, Any], *, show_files: bool = False) -> str:
    """Format a per-directory (and optionally per-file) plain-text coverage report."""
    lines = [
        f"{'Directory':<46} {'Files':>5} {'Stmts':>7} {'Miss':>6} {'Cover':>7}",
        "-" * 75,
    ]
    for row in summary["directories"]:
        lines.append(
            f"{row['directory']:<46} {row['files']:>5} {row['statements']:>7} "
            f"{row['missed']:>6} {row['percent']:>6.2f}%"
        )
    tot = summary["total"]
    lines.append("-" * 75)
    lines.append(
        f"{'TOTAL':<46} {tot['files']:>5} {tot['statements']:>7} "
        f"{tot['missed']:>6} {tot['percent']:>6.2f}%"
    )
    if show_files:
        lines.append("")
        lines.append(f"{'File':<66} {'Stmts':>6} {'Miss':>6} {'Cover':>7}")
        lines.append("-" * 89)
        for frow in sorted(summary["files"], key=lambda item: (item["percent"], item["file"])):
            lines.append(
                f"{frow['file']:<66} {frow['statements']:>6} {frow['missed']:>6} {frow['percent']:>6.2f}%"
            )
    return "\n".join(lines)


def format_directory_markdown(summary: Dict[str, Any]) -> str:
    """Format a GitHub-flavored Markdown per-directory coverage table."""
    lines = [
        "| Directory | Files | Stmts | Miss | Cover |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in summary["directories"]:
        lines.append(
            f"| `{row['directory']}` | {row['files']} | {row['statements']} | "
            f"{row['missed']} | {row['percent']:.2f}% |"
        )
    tot = summary["total"]
    lines.append(
        f"| **TOTAL** | **{tot['files']}** | **{tot['statements']}** | "
        f"**{tot['missed']}** | **{tot['percent']:.2f}%** |"
    )
    return "\n".join(lines)


def _extract_tail(stdout: str, stderr: str, max_lines: int = 6) -> str:
    combined = "\n".join(part.strip() for part in (stderr, stdout) if part and part.strip())
    lines = [ln for ln in combined.splitlines() if ln.strip()]
    if not lines:
        return "(no output)"
    text = " | ".join(lines[-max_lines:])
    return ("..." + text[-497:]) if len(text) > 500 else text


def _anchor_rc_entry(entry: str, repo_root: Path) -> str:
    """Anchor a repo-relative path or glob in coverage source/omit to repo_root."""
    stripped = entry.strip()
    if not stripped or stripped.startswith(("#", ";", "*")) or Path(stripped).is_absolute():
        return stripped
    # Join with POSIX slash without resolving wildcards or stripping dot-directories like `.agents/`.
    rel = stripped.replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    return f"{repo_root.as_posix().rstrip('/')}/{rel.lstrip('/')}"


def _rewrite_rc_list_value(raw_val: str, repo_root: Path) -> str:
    if not raw_val.strip():
        return raw_val
    return ", ".join(_anchor_rc_entry(part, repo_root) for part in raw_val.split(","))


def _rewrite_rc_list_line(
    line: str,
    stripped: str,
    active_list_key: Optional[str],
    list_keys: Tuple[str, ...],
    repo_root: Path,
    *,
    drop_key: Optional[str] = None,
    skip_data_file: bool = False,
) -> Tuple[Optional[str], Optional[str]]:
    """Process one non-header line inside [run] or [report] and return (emitted_line, next_list_key)."""
    if not stripped or stripped.startswith(("#", ";")):
        if drop_key and active_list_key == drop_key:
            return None, active_list_key
        return line, active_list_key
    if line[:1] in (" ", "\t") and active_list_key in list_keys:
        if drop_key and active_list_key == drop_key:
            return None, active_list_key
        return f"    {_anchor_rc_entry(stripped, repo_root)}", active_list_key
    key, sep, val = line.partition("=")
    key_low = key.strip().lower()
    if sep and skip_data_file and key_low == "data_file":
        return None, None
    if sep and key_low in list_keys:
        if drop_key and key_low == drop_key:
            return None, key_low
        rewritten = _rewrite_rc_list_value(val, repo_root)
        return (f"{key.strip()} = {rewritten}" if rewritten.strip() else f"{key.strip()} ="), key_low
    return line, None


def _build_temp_rcfile(
    base_rc: Path,
    data_file: Path,
    dest_rc: Path,
    repo: Optional[Path] = None,
    *,
    strip_report_omit: bool = False,
) -> Path:
    """Materialize a run- or report-specific .coveragerc with isolated data_file and repo-anchored paths.

    When ``strip_report_omit=True`` (used for ``coverage run`` / ``COVERAGE_PROCESS_START``),
    the ``[report] omit`` list is omitted from the serialized run config so Windows' 32,767-char
    environment variable limit is never exceeded even with explicit per-file exclusions in deep
    worktrees. The paired report config (``strip_report_omit=False``) retains every explicit
    ``[report] omit`` entry anchored to ``repo`` for ``coverage combine`` and ``coverage json``.
    """
    raw = base_rc.read_text(encoding="utf-8") if base_rc.is_file() else "[run]\nparallel = True\npatch = subprocess\n"
    repo_root = repo.resolve() if repo is not None else base_rc.resolve().parent
    out_lines: List[str] = []
    section = ""
    active_list_key: Optional[str] = None
    inserted = False

    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            section = stripped.lower()
            active_list_key = None
            out_lines.append(line)
            if section == "[run]" and not inserted:
                out_lines.append(f"data_file = {data_file.as_posix()}")
                inserted = True
            continue
        if section == "[run]":
            emitted, active_list_key = _rewrite_rc_list_line(
                line, stripped, active_list_key, ("source", "omit"), repo_root, skip_data_file=True
            )
            if emitted is not None:
                out_lines.append(emitted)
        elif section == "[report]":
            emitted, active_list_key = _rewrite_rc_list_line(
                line,
                stripped,
                active_list_key,
                ("omit",),
                repo_root,
                drop_key="omit" if strip_report_omit else None,
            )
            if emitted is not None:
                out_lines.append(emitted)
        else:
            out_lines.append(line)

    if not inserted:
        out_lines.insert(0, "[run]")
        out_lines.insert(1, f"data_file = {data_file.as_posix()}")
    dest_rc.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return dest_rc


def _decode_stream(raw: Any) -> str:
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")
    return str(raw or "")


def _unavailable_summary(error: str) -> Dict[str, Any]:
    return {
        "available": False,
        "error": error,
        "total": {"files": 0, "statements": 0, "covered": 0, "missed": 0, "percent": 0.0},
        "directories": [],
        "files": [],
    }


def _sanitized_cov_env() -> Dict[str, str]:
    """Build a clean environment for coverage CLI invocations (ignoring ambient COVERAGE_FILE)."""
    return {k: v for k, v in os.environ.items() if k not in _COV_SUBPROC_STRIP_KEYS}


def preflight_rcfile(repo: Path, rc_path: Path, timeout_sec: int = 15) -> Tuple[bool, str]:
    """Verify coverage.py accepts rc_path and can start a trivial run before executing tests."""
    try:
        with tempfile.TemporaryDirectory(prefix="murim-cov-pf-") as pf_dir:
            pf_root = Path(pf_dir)
            pf_script = pf_root / "probe.py"
            pf_script.write_text("x = 1\n", encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "coverage",
                    "run",
                    f"--rcfile={rc_path}",
                    f"--data-file={(pf_root / '.cov').as_posix()}",
                    str(pf_script),
                ],
                cwd=str(repo),
                env=_sanitized_cov_env(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_sec,
                check=False,
                shell=False,
            )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"coverage preflight failed: {exc}"
    if proc.returncode != 0:
        return False, f"coverage preflight failed: {_extract_tail(proc.stdout, proc.stderr)}"
    return True, ""


def _run_suite_under_coverage(
    repo: Path,
    target_rel: str,
    rc_path: Path,
    timeout_sec: int,
) -> SuiteRunResult:
    fp = (repo / target_rel).resolve()
    cmd = [
        sys.executable, "-B", "-m", "coverage", "run",
        f"--rcfile={rc_path}",
        "-m", "unittest", "discover", "-s", str(fp.parent), "-p", fp.name,
    ]
    env = _sanitized_cov_env()
    existing_pp = env.get("PYTHONPATH")
    env["PYTHONPATH"] = os.pathsep.join([str(fp.parent), str(repo), *([existing_pp] if existing_pp else [])])
    env["COVERAGE_PROCESS_START"] = str(rc_path)
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd, cwd=str(repo), env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout_sec, shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        elapsed = int((time.perf_counter() - t0) * 1000)
        tail = _extract_tail(_decode_stream(exc.stdout), _decode_stream(exc.stderr))
        return SuiteRunResult(target_rel, "TIMEOUT", elapsed, -1, f"Timed out after {timeout_sec}s: {tail}")
    except OSError as exc:
        return SuiteRunResult(target_rel, "ERROR", int((time.perf_counter() - t0) * 1000), 127, str(exc))
    elapsed = int((time.perf_counter() - t0) * 1000)
    if proc.returncode == 0:
        return SuiteRunResult(target_rel, "PASS", elapsed, 0)
    return SuiteRunResult(target_rel, "FAIL", elapsed, proc.returncode, _extract_tail(proc.stdout, proc.stderr))


def combine_and_summarize(
    repo: Path,
    rc_path: Path,
    out_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Combine parallel coverage shards and build the per-directory summary dict."""
    cov_env = _sanitized_cov_env()
    try:
        comb = subprocess.run(
            [sys.executable, "-B", "-m", "coverage", "combine", f"--rcfile={rc_path}"],
            cwd=str(repo),
            env=cov_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            shell=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return _unavailable_summary(f"coverage combine failed: {exc}")
    if comb.returncode != 0:
        return _unavailable_summary(_extract_tail(comb.stdout, comb.stderr) or "coverage combine failed")

    try:
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "coverage.json"
            proc = subprocess.run(
                [sys.executable, "-B", "-m", "coverage", "json", f"--rcfile={rc_path}", "-o", str(json_path)],
                cwd=str(repo),
                env=cov_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
                shell=False,
            )
            if proc.returncode != 0 or not json_path.is_file():
                return _unavailable_summary(_extract_tail(proc.stdout, proc.stderr))
            cov_data = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
        return _unavailable_summary(f"coverage json failed: {exc}")

    if not isinstance(cov_data, dict):
        return _unavailable_summary("coverage json payload was not a JSON object")

    summary = build_directory_summary(cov_data, repo)
    summary["available"] = True
    if out_dir is not None:
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "coverage-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
            (out_dir / "coverage-report.txt").write_text(
                format_directory_table(summary, show_files=True) + "\n", encoding="utf-8"
            )
        except OSError as exc:
            return _unavailable_summary(f"failed to write coverage artifacts to {out_dir}: {exc}")
    return summary


def run_suites_with_coverage(
    repo: Path,
    suites: Sequence[str],
    *,
    rcfile: Optional[Path] = None,
    max_workers: int = 4,
    timeout_sec: int = 240,
    out_dir: Optional[Path] = None,
) -> Tuple[List[SuiteRunResult], Dict[str, Any]]:
    """Run unittest suites concurrently under coverage.py and return (results, summary)."""
    repo_resolved = Path(repo).resolve()
    if not coverage_available():
        return [], {
            "available": False,
            "error": "coverage package is not installed in the active Python environment",
            "total": {"files": 0, "statements": 0, "covered": 0, "missed": 0, "percent": 0.0},
            "directories": [],
            "files": [],
        }

    base_rc = resolve_rcfile(repo_resolved, rcfile)
    with tempfile.TemporaryDirectory(prefix="murim-cov-") as td:
        tdp = Path(td)
        data_file = tdp / ".coverage"
        run_rc = _build_temp_rcfile(
            base_rc, data_file, tdp / "run.coveragerc", repo=repo_resolved, strip_report_omit=True
        )
        report_rc = _build_temp_rcfile(
            base_rc, data_file, tdp / "report.coveragerc", repo=repo_resolved, strip_report_omit=False
        )
        ordered = list(suites)
        workers = max(1, min(max_workers, len(ordered))) if ordered else 1
        by_target: Dict[str, SuiteRunResult] = {}
        if workers <= 1 or len(ordered) <= 1:
            for target in ordered:
                by_target[target] = _run_suite_under_coverage(repo_resolved, target, run_rc, timeout_sec)
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                futs = {
                    pool.submit(_run_suite_under_coverage, repo_resolved, target, run_rc, timeout_sec): target
                    for target in ordered
                }
                for fut in concurrent.futures.as_completed(futs):
                    res = fut.result()
                    by_target[res.target] = res
        results = [by_target[t] for t in ordered]
        summary = combine_and_summarize(repo_resolved, report_rc, out_dir=out_dir)
    return results, summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Subprocess-aware coverage.py runner and per-directory reporter")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--rcfile", default=None, type=Path, help="Path to .coveragerc (default: <repo>/.coveragerc)")
    parser.add_argument("--group", choices=("core", "tools", "all"), default="all", help="Suite group when --suites omitted")
    parser.add_argument("--suites", nargs="*", default=None, help="Explicit repo-relative unittest files to execute")
    parser.add_argument("--workers", type=int, default=4, help="Parallel test workers (default: 4)")
    parser.add_argument("--timeout", type=int, default=240, help="Per-suite timeout in seconds (default: 240)")
    parser.add_argument("--out-dir", default=None, type=Path, help="Optional directory for coverage-summary.json & report")
    parser.add_argument("--json-out", default=None, type=Path, help="Optional file path to write JSON summary")
    parser.add_argument("--fail-under", type=float, default=0.0, help="Optional minimum total % (0 = report-only)")
    parser.add_argument("--show-files", action="store_true", help="Include per-file breakdown in text output")
    parser.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    repo = args.repo.resolve()
    suites = list(args.suites) if args.suites else discover_scoped_suites(repo, group=args.group)
    results, summary = run_suites_with_coverage(
        repo,
        suites,
        rcfile=args.rcfile,
        max_workers=args.workers,
        timeout_sec=args.timeout,
        out_dir=args.out_dir,
    )
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    failed = [r for r in results if r.status != "PASS"]
    if args.format == "json":
        payload = {
            "suites": [
                {"target": r.target, "status": r.status, "duration_ms": r.duration_ms, "returncode": r.returncode, "tail": r.tail}
                for r in results
            ],
            "coverage": summary,
        }
        print(json.dumps(payload, indent=2))
    elif args.format == "markdown":
        print(format_directory_markdown(summary))
    else:
        for res in failed:
            print(f"{res.status}: {res.target} ({res.duration_ms}ms) -> {res.tail}", file=sys.stderr)
        print(format_directory_table(summary, show_files=args.show_files))

    if not summary.get("available"):
        print(f"Coverage unavailable: {summary.get('error', 'unknown error')}", file=sys.stderr)
        return 2
    if failed:
        return 1
    if args.fail_under > 0.0 and summary["total"]["percent"] < args.fail_under:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
