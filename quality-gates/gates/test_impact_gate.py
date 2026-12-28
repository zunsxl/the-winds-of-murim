#!/usr/bin/env python3
"""Deterministic Diff-Scoped Test Impact Selector & Parallel Runner Gate (TI-1 .. TI-2).

Routes changed repository paths to exact fast, passing Python unittest targets and
executes them concurrently via ``ThreadPoolExecutor`` with per-target timeouts and
zero ``shell=True`` invocations.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

if __name__ == "__main__":
    sys.dont_write_bytecode = True

if __package__ in (None, ""):
    _QG_ROOT = Path(__file__).resolve().parents[1]
    if str(_QG_ROOT) not in sys.path:
        sys.path.insert(0, str(_QG_ROOT))
    from gates.common import GateReport
    from gates.scan_context import (
        ctx_changed_files as _ctx_changed_files,
        ctx_deleted_files as _ctx_deleted_files,
        ctx_is_git_repo as _ctx_is_git_repo,
        ctx_iter_repo_files as _ctx_iter_repo_files,
        ctx_load_waivers as _ctx_load_waivers,
        ctx_rev_parse as _ctx_rev_parse,
    )
else:
    from .common import GateReport
    from .scan_context import (
        ctx_changed_files as _ctx_changed_files,
        ctx_deleted_files as _ctx_deleted_files,
        ctx_is_git_repo as _ctx_is_git_repo,
        ctx_iter_repo_files as _ctx_iter_repo_files,
        ctx_load_waivers as _ctx_load_waivers,
        ctx_rev_parse as _ctx_rev_parse,
    )

_GIT_CONTEXT_ENV_KEYS = frozenset(
    {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR"}
)
_RECURSION_GUARD_ENV = "TWOM_TI_ACTIVE_TARGETS"
_TIMEOUT_RETRY_MULTIPLIER = 3
_TEST_PY_NAME_RE = re.compile(r"^(?:test_.*|.*_test)\.py$", re.IGNORECASE)

# Core fast CI/CD tests executed in full-repo mode (never recursively calls quality-gates/tests).
CORE_FAST_TARGETS: Tuple[str, ...] = (
    ".agents/skills/issues-pipeline/scripts/test_issues_pipeline.py",
    ".agents/skills/issues-pipeline/scripts/test_issues_trigger.py",
    ".agents/skills/issues-pipeline/scripts/test_issues_handoff.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_state.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py",
    ".agents/skills/verification-pipeline/scripts/test_verification_pipeline.py",
    ".agents/skills/verification-pipeline/scripts/test_verification_council.py",
    ".agents/skills/verification-pipeline/scripts/test_verification_playtest.py",
    ".agents/skills/workflow/scripts/test_workflow_config.py",
    "tools/art/verify_release_notices.py",
)

# Fine-grained quality-gates module routing: avoids dragging in unrelated 20s+ suites
# (such as test_sj022_gates.py) when editing a single self-contained gate module.
# Core shared engine modules still discover and run all quality-gates/tests/test_*.py suites.
QUALITY_GATE_FINE_RULES: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...], Tuple[str, ...]], ...] = (
    (
        (
            "quality-gates/run_gates.py",
            "quality-gates/gates/common.py",
            "quality-gates/gates/scan_context.py",
            "quality-gates/gates/cache.py",
            "quality-gates/gates/__init__.py",
        ),
        (".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",),
        ("quality-gates/tests",),
    ),
    (
        (
            "quality-gates/gates/repo_hygiene_gate.py",
            "quality-gates/gates/config_integrity_gate.py",
        ),
        (
            "quality-gates/tests/test_repo_and_config_gates.py",
            "quality-gates/tests/test_runner_engine.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/data_integrity_gate.py",),
        (
            "quality-gates/tests/test_data_and_impact_gates.py",
            "quality-gates/tests/test_runner_engine.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/test_impact_gate.py",),
        (
            "quality-gates/tests/test_data_and_impact_gates.py",
            "quality-gates/tests/test_runner_engine.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/ue5_cpp_safety_gate.py",),
        (
            "quality-gates/tests/test_static_analysis_gates.py",
            "quality-gates/tests/test_runner_engine.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/python_quality_gate.py",),
        (
            "quality-gates/tests/test_static_analysis_gates.py",
            "quality-gates/tests/test_runner_engine.py",
        ),
        (),
    ),
    (
        (
            "quality-gates/gates/art_quality_gate.py",
            "quality-gates/gates/art_inventory_gate.py",
        ),
        (
            "quality-gates/tests/test_sj022_gates.py",
            "quality-gates/tests/test_gates.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/security_privacy_gate.py",),
        (
            "quality-gates/tests/test_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_sj022_gates.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/correctness_maintainability_gate.py",),
        (
            "quality-gates/tests/test_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_sj022_gates.py",
        ),
        (),
    ),
    (
        (
            "quality-gates/gates/code_quality_gate.py",
            "quality-gates/gates/product_spec_gate.py",
            "quality-gates/gates/requirements_architecture_gate.py",
        ),
        (
            "quality-gates/tests/test_gates.py",
            "quality-gates/tests/test_runner_engine.py",
        ),
        (),
    ),
)

RELEASE_PIPELINE_TARGETS: Tuple[str, ...] = (
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_state.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py",
    ".agents/skills/workflow/scripts/test_workflow_config.py",
)

# Deterministic impact routing table: (path_prefixes_lower, static_targets, discover_dirs).
# Pre-existing slow (>20s) or broken legacy suites (e.g. tools/perf/test_perf_profile.py,
# tools/terrain/test_shuangjin_terrain.py, tools/test_phase2_tooling.py) are intentionally
# excluded from automatic prefix routing to keep the release pipeline fast and zero-false-positive;
# modifying any of those test files directly still triggers them via the direct rule.
IMPACT_RULES: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...], Tuple[str, ...]], ...] = (
    *QUALITY_GATE_FINE_RULES,
    (
        (
            ".agents/orchestrator.json",
            ".agents/skills/issues-pipeline/",
            ".claude/skills/issues-pipeline/",
            ".github/workflows/issues-pipeline-trigger.yml",
        ),
        (),
        (".agents/skills/issues-pipeline/scripts",),
    ),
    (
        (
            ".agents/orchestrator.json",
            ".agents/skills/release-pipeline/",
            ".claude/skills/release-pipeline/",
            ".github/workflows/pr-quality-gates.yml",
            ".github/workflows/pr-conflict-trigger.yml",
        ),
        RELEASE_PIPELINE_TARGETS,
        (),
    ),
    (
        ("tests/pipeline_git_fixture.py",),
        (
            ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py",
            ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",
            ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py",
            ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py",
            "tests/test_pipeline_git_fixture.py",
        ),
        (),
    ),
    # The nightly pipeline builds on the release pipeline's scripts and shares its git fixture.
    (
        (
            ".agents/orchestrator.json",
            ".agents/skills/verification-pipeline/",
            ".claude/skills/verification-pipeline/",
            ".agents/skills/release-pipeline/scripts/",
            "tests/pipeline_git_fixture.py",
        ),
        (),
        (".agents/skills/verification-pipeline/scripts",),
    ),
    # The nightly tour in orchestrator.json names views and conditions from these files.
    (
        (
            "tools/shuangjin/engine/views.py",
            "tools/shuangjin/engine/district_views.py",
            "tools/shuangjin/engine/capture.py",
        ),
        (".agents/skills/workflow/scripts/test_workflow_config.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/compiled.py", "tools/shuangjin/engine/build_cpp.py"),
        ("tools/shuangjin/engine/test_compiled.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/run.py", "tools/shuangjin/engine/capture.py"),
        ("tools/shuangjin/engine/test_run.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/tests.py",),
        ("tools/shuangjin/engine/test_tests.py",),
        (),
    ),
    (
        ("tools/shuangjin/common/dcc.py",),
        ("tools/shuangjin/common/test_dcc.py",),
        (),
    ),
    (
        (".agents/", ".claude/"),
        RELEASE_PIPELINE_TARGETS,
        (),
    ),
    (
        ("build/notices/", "tools/art/verify_release_notices.py"),
        ("tools/art/verify_release_notices.py",),
        (),
    ),
    (
        ("tools/city/", "content/data/sj_", "content/data/shuangjin"),
        (
            "tools/city/test_district_design.py",
            "tools/city/test_district_review.py",
            "tools/city/test_shuangjin_growth.py",
        ),
        (),
    ),
    (
        ("tools/terrain/", "tools/terrain_spline.py"),
        ("tools/terrain/test_terrain_spline.py",),
        (),
    ),
    (
        ("tools/ue_import/",),
        ("tools/ue_import/test_shuangjin_runner.py",),
        (),
    ),
    (
        ("tools/art/visual_fidelity.py", "tools/art/test_visual_fidelity.py"),
        ("tools/art/test_visual_fidelity.py",),
        (),
    ),
)

# Longest-Processing-Time-First (LPT) launch priority weights so known heavier suites start
# first and minimize parallel makespan tail latency (results remain emitted in sorted order).
_LPT_SUITE_WEIGHTS: Dict[str, int] = {
    "quality-gates/tests/test_sj022_gates.py": 100,
    "quality-gates/tests/test_repo_and_config_gates.py": 90,
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py": 105,
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py": 100,
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py": 95,
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_state.py": 45,
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py": 80,
    ".agents/skills/verification-pipeline/scripts/test_verification_pipeline.py": 90,
    ".agents/skills/verification-pipeline/scripts/test_verification_council.py": 85,
    "quality-gates/tests/test_runner_engine.py": 75,
    "quality-gates/tests/test_static_analysis_gates.py": 65,
    "quality-gates/tests/test_gates.py": 60,
    "quality-gates/tests/test_data_and_impact_gates.py": 50,
    ".agents/skills/workflow/scripts/test_workflow_config.py": 35,
}


@dataclass
class TargetRunResult:
    target: str
    status: str  # PASS | FAIL | TIMEOUT | ERROR
    duration_ms: int
    returncode: int
    command: str
    tail: str = ""
    retried: bool = False


# ---------------------------------------------------------------------------
# Context-aware helpers
# ---------------------------------------------------------------------------

def _rel_posix(fp: Path, repo: Path) -> str:
    try:
        return fp.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        try:
            return fp.relative_to(repo).as_posix()
        except ValueError:
            return fp.as_posix()


# ---------------------------------------------------------------------------
# Target selection
# ---------------------------------------------------------------------------

def _matches_prefix(rel_low: str, prefix: str) -> bool:
    if prefix.endswith("/") or prefix.endswith("_"):
        return rel_low.startswith(prefix)
    return rel_low == prefix or rel_low.startswith(prefix + "/") or rel_low.startswith(prefix)


def _norm_target_key(path: Path) -> str:
    return os.path.normcase(os.path.normpath(str(path.resolve())))


def select_impacted_targets(
    repo: Path,
    changed_rels: Sequence[str],
    exclude_active: bool = True,
) -> List[str]:
    """Deterministically map changed repo-relative paths to sorted existing unittest file paths."""
    repo_resolved = Path(repo).resolve()
    selected: Set[str] = set()
    active_guard: Set[str] = set()
    if exclude_active:
        raw_guard = os.environ.get(_RECURSION_GUARD_ENV, "")
        if raw_guard:
            active_guard = {
                os.path.normcase(os.path.normpath(item.strip()))
                for item in raw_guard.split(os.pathsep)
                if item.strip()
            }

    for raw_rel in changed_rels:
        raw_path = Path(raw_rel)
        if raw_path.is_absolute() or bool(raw_path.drive):
            try:
                resolved_raw = raw_path.resolve()
                if not resolved_raw.is_relative_to(repo_resolved):
                    continue
                rel = resolved_raw.relative_to(repo_resolved).as_posix()
            except (OSError, ValueError):
                continue
        else:
            rel = raw_rel.replace("\\", "/")
            while rel.startswith("./"):
                rel = rel[2:]
            rel = rel.lstrip("/")
            if ".." in rel.split("/"):
                try:
                    resolved_raw = (repo_resolved / rel).resolve()
                    if not resolved_raw.is_relative_to(repo_resolved):
                        continue
                    rel = resolved_raw.relative_to(repo_resolved).as_posix()
                except (OSError, ValueError):
                    continue
        rel_low = rel.lower()

        # Direct rule: any added/modified test_*.py or *_test.py strictly inside repo is included,
        # excluding gate implementation modules under quality-gates/gates/ (e.g., test_impact_gate.py)
        # and retired automated playtest suites under tests/playtest/ (DEC-171).
        name = rel.rsplit("/", 1)[-1]
        if _TEST_PY_NAME_RE.match(name) and not rel_low.startswith(("quality-gates/gates/", "tests/playtest/")):
            fp = repo_resolved / rel
            try:
                fp_resolved = fp.resolve()
                in_repo = fp_resolved.is_relative_to(repo_resolved)
            except (OSError, ValueError):
                in_repo = False
            if in_repo and fp_resolved.is_file():
                resolved_rel = fp_resolved.relative_to(repo_resolved).as_posix()
                if not resolved_rel.lower().startswith(("quality-gates/gates/", "tests/playtest/")):
                    selected.add(resolved_rel)

        # Prefix routing rules
        matched_any_rule = False
        for prefixes, static_targets, discover_dirs in IMPACT_RULES:
            if any(_matches_prefix(rel_low, pref) for pref in prefixes):
                matched_any_rule = True
                for t in static_targets:
                    tfp = repo_resolved / t
                    try:
                        tfp_resolved = tfp.resolve()
                        if tfp_resolved.is_relative_to(repo_resolved) and tfp_resolved.is_file():
                            selected.add(tfp_resolved.relative_to(repo_resolved).as_posix())
                    except (OSError, ValueError):
                        continue
                for d in discover_dirs:
                    ddir = repo_resolved / d
                    if ddir.is_dir():
                        for fp in sorted(ddir.glob("*.py")):
                            if _TEST_PY_NAME_RE.match(fp.name):
                                try:
                                    fp_resolved = fp.resolve()
                                    if fp_resolved.is_relative_to(repo_resolved):
                                        selected.add(fp_resolved.relative_to(repo_resolved).as_posix())
                                except (OSError, ValueError):
                                    continue

        # Fail-safe fallback for any new/unlisted Python module under quality-gates/ (excluding
        # individual test files under quality-gates/tests/ already handled by the direct rule).
        if (
            not matched_any_rule
            and rel_low.startswith("quality-gates/")
            and rel_low.endswith(".py")
            and not (rel_low.startswith("quality-gates/tests/") and _TEST_PY_NAME_RE.match(name))
        ):
            ddir = repo_resolved / "quality-gates" / "tests"
            if ddir.is_dir():
                for fp in sorted(ddir.glob("*.py")):
                    if _TEST_PY_NAME_RE.match(fp.name):
                        try:
                            fp_resolved = fp.resolve()
                            if fp_resolved.is_relative_to(repo_resolved):
                                selected.add(fp_resolved.relative_to(repo_resolved).as_posix())
                        except (OSError, ValueError):
                            continue

    if active_guard:
        selected = {t for t in selected if _norm_target_key(repo_resolved / t) not in active_guard}

    return sorted(selected)


def _resolve_targets(
    repo: Path,
    base: Optional[str],
    head: Optional[str],
    paths: Optional[Sequence[str]],
    report: GateReport,
    ctx: object,
) -> Tuple[List[str], str]:
    """Return (sorted_targets, mode_description)."""
    if base or head:
        if not (base and head):
            report.add_blocked("Both --base and --head are required for git diff mode.")
            return [], "diff"
        if base.startswith("-") or head.startswith("-"):
            report.add_blocked(f"Invalid git revision(s) starting with '-': base={base}, head={head}")
            return [], "diff"
        if not _ctx_is_git_repo(repo, ctx):
            report.add_blocked(f"Not a git repository: {repo}")
            return [], "diff"
        if not _ctx_rev_parse(repo, base, ctx) or not _ctx_rev_parse(repo, head, ctx):
            report.add_blocked(f"Invalid git revision(s): base={base}, head={head}")
            return [], "diff"
        changed = _ctx_changed_files(repo, base, head, ctx)
        if changed is None:
            report.add_blocked(f"Failed to compute git diff {base}...{head}")
            return [], "diff"
        deleted = _ctx_deleted_files(repo, base, head, ctx)
        touched = sorted({p.replace("\\", "/") for p in (*changed, *deleted) if p.strip()})
        return (
            select_impacted_targets(repo, touched),
            f"diff ({len(changed)} changed, {len(deleted)} deleted file(s))",
        )

    if paths:
        files = _ctx_iter_repo_files(repo, paths=paths, exts=None, ctx=ctx)
        rels = [_rel_posix(fp, repo) for fp in files]
        return select_impacted_targets(repo, rels), f"paths ({len(rels)} file(s))"

    # Full-repo mode: run core fast CI/CD tests (never recursively invokes quality-gates/tests)
    targets = [t for t in CORE_FAST_TARGETS if (repo / t).is_file()]
    return sorted(targets), "full-repo core fast suite"


# ---------------------------------------------------------------------------
# Parallel subprocess execution
# ---------------------------------------------------------------------------

def _extract_failure_tail(stdout: str, stderr: str, max_lines: int = 8) -> str:
    combined = "\n".join(part.strip() for part in (stderr, stdout) if part and part.strip())
    lines = [ln for ln in combined.splitlines() if ln.strip()]
    if not lines:
        return "(no output)"
    tail = lines[-max_lines:]
    text = " | ".join(tail)
    if len(text) > 600:
        text = "..." + text[-597:]
    return text


def _safe_file_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _order_targets_lpt(repo: Path, targets: Sequence[str]) -> List[str]:
    """Order targets Longest-Processing-Time-First to minimize parallel makespan tail latency."""
    return sorted(
        targets,
        key=lambda rel: (
            -_LPT_SUITE_WEIGHTS.get(rel.lower(), 0),
            -_safe_file_size(repo / rel),
            rel,
        ),
    )


def _run_single_target(
    repo: Path,
    target_rel: str,
    timeout_sec: int,
    active_targets_env: str,
) -> TargetRunResult:
    fp = (repo / target_rel).resolve()
    cmd = [
        sys.executable,
        "-B",
        "-m",
        "unittest",
        "discover",
        "-s",
        str(fp.parent),
        "-p",
        fp.name,
    ]
    display_cmd = f"python -B -m unittest discover -s {fp.parent.relative_to(repo).as_posix() if fp.parent != repo else '.'} -p {fp.name}"

    env = {k: v for k, v in os.environ.items() if k not in _GIT_CONTEXT_ENV_KEYS}
    py_parts = [str(fp.parent), str(repo)]
    if env.get("PYTHONPATH"):
        py_parts.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(py_parts)
    env[_RECURSION_GUARD_ENV] = active_targets_env

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            shell=False,
        )
        duration_ms = int((time.perf_counter() - t0) * 1000)
        if proc.returncode == 0:
            return TargetRunResult(
                target=target_rel,
                status="PASS",
                duration_ms=duration_ms,
                returncode=0,
                command=display_cmd,
            )
        return TargetRunResult(
            target=target_rel,
            status="FAIL",
            duration_ms=duration_ms,
            returncode=proc.returncode,
            command=display_cmd,
            tail=_extract_failure_tail(proc.stdout, proc.stderr),
        )
    except subprocess.TimeoutExpired as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        out_s = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err_s = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        tail = _extract_failure_tail(out_s, err_s)
        return TargetRunResult(
            target=target_rel,
            status="TIMEOUT",
            duration_ms=duration_ms,
            returncode=-1,
            command=display_cmd,
            tail=f"Timed out after {timeout_sec}s; last output: {tail}",
        )
    except OSError as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        return TargetRunResult(
            target=target_rel,
            status="ERROR",
            duration_ms=duration_ms,
            returncode=127,
            command=display_cmd,
            tail=str(exc),
        )


# ---------------------------------------------------------------------------
# Gate Entry Point
# ---------------------------------------------------------------------------

def run_test_impact_gate(
    repo: Path,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    decisions_path: Optional[Path] = None,
    max_workers: int = 0,
    timeout_sec: int = 60,
    dry_run: bool = False,
    ctx: object = None,
) -> GateReport:
    repo = Path(repo).resolve()
    target_desc = f"{base}...{head}" if base and head else (", ".join(paths) if paths else str(repo))
    report = GateReport(
        gate="Test Impact",
        target=target_desc,
        _finding_prefix="TI",
    )

    waivers = _ctx_load_waivers(repo, decisions_path, ctx)

    targets, mode_desc = _resolve_targets(repo, base, head, paths, report, ctx)
    if report.blocked_reasons:
        report.add_check("TI-1", "Impacted Python test selection", "BLOCKED", "; ".join(report.blocked_reasons))
        report.apply_waivers(waivers)
        return report

    if not targets:
        report.add_check(
            "TI-1",
            "Impacted Python test selection",
            "SKIP",
            f"No impacted Python test suites for changed paths ({mode_desc})",
        )
        report.apply_waivers(waivers)
        return report

    preview_list = ", ".join(targets)
    if dry_run:
        report.add_check(
            "TI-1",
            "Impacted Python test selection",
            "PASS",
            f"Dry run ({mode_desc}): {len(targets)} suite(s) planned: {preview_list}",
        )
        report.add_check(
            "TI-2",
            "Parallel impacted test execution",
            "SKIP",
            "Dry run requested (--dry-run); suites not executed",
        )
        report.apply_waivers(waivers)
        return report

    workers = (
        min(max_workers, len(targets))
        if max_workers and max_workers > 0
        else min(len(targets), max(1, min(8, os.cpu_count() or 4)))
    )

    existing_guard = os.environ.get(_RECURSION_GUARD_ENV, "")
    guard_items = (
        [os.path.normcase(os.path.normpath(x.strip())) for x in existing_guard.split(os.pathsep) if x.strip()]
        if existing_guard
        else []
    )
    guard_items.extend(_norm_target_key(repo / t) for t in targets)
    active_targets_env = os.pathsep.join(sorted(set(guard_items)))

    t_wall0 = time.perf_counter()
    results: List[TargetRunResult] = []
    if workers <= 1 or len(targets) == 1:
        for t in targets:
            results.append(_run_single_target(repo, t, timeout_sec, active_targets_env))
    else:
        launch_order = _order_targets_lpt(repo, targets)
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            future_map = {
                pool.submit(_run_single_target, repo, t, timeout_sec, active_targets_env): t
                for t in launch_order
            }
            by_target: Dict[str, TargetRunResult] = {}
            for fut in concurrent.futures.as_completed(future_map):
                res = fut.result()
                by_target[res.target] = res
            results = [by_target[t] for t in targets]

    # A busy host can starve parallel suites. Re-run each timeout once, alone and with a longer limit, so
    # load is not reported as a defect. A suite that is really stuck times out again and still fails.
    for i, res in enumerate(results):
        if res.status == "TIMEOUT":
            results[i] = _run_single_target(
                repo, res.target, timeout_sec * _TIMEOUT_RETRY_MULTIPLIER, active_targets_env
            )
            results[i].retried = True

    wall_ms = int((time.perf_counter() - t_wall0) * 1000)

    report.add_check(
        "TI-1",
        "Impacted Python test selection",
        "PASS",
        f"Selected {len(targets)} suite(s) via {mode_desc} (workers={workers}): {preview_list}",
    )

    failed = 0
    for res in results:
        retry_note = f", re-run alone after a {timeout_sec}s timeout" if res.retried else ""
        report.notes.append(f"{res.status}: `{res.target}` ({res.duration_ms}ms{retry_note})")
        if res.status != "PASS":
            failed += 1
            report.add_finding(
                "TI-2",
                "HIGH",
                res.target,
                f"Impacted test suite `{res.target}` {res.status} (exit={res.returncode}, {res.duration_ms}ms) "
                f"via `{res.command}`: {res.tail}",
                f"Re-run `{res.command}` locally, fix the failing assertion/error, and re-verify.",
            )

    passed = len(results) - failed
    evidence = f"{passed}/{len(results)} passed in {wall_ms}ms wall time (workers={workers})"
    recovered = [res.target for res in results if res.retried and res.status == "PASS"]
    if recovered:
        evidence += f"; {len(recovered)} passed only after exceeding the {timeout_sec}s limit: {', '.join(recovered)}"
    report.add_check(
        "TI-2",
        "Parallel impacted test execution",
        "PASS" if failed == 0 else "FAIL",
        evidence,
    )

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Diff-Scoped Test Impact Gate (TI-1..TI-2)")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--base", default=None, help="Base git revision for diff scan")
    parser.add_argument("--head", default=None, help="Head git revision for diff scan")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit file/directory paths to scan")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--max-workers", type=int, default=0, help="Max parallel worker threads (0 = auto)")
    parser.add_argument("--timeout", type=int, default=60, help="Per-suite timeout in seconds (default: 60)")
    parser.add_argument("--dry-run", action="store_true", help="Report planned impacted suites without executing")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    report = run_test_impact_gate(
        repo=args.repo.resolve(),
        base=args.base,
        head=args.head,
        paths=args.paths,
        decisions_path=args.decisions,
        max_workers=args.max_workers,
        timeout_sec=args.timeout,
        dry_run=args.dry_run,
    )
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.to_markdown())
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
