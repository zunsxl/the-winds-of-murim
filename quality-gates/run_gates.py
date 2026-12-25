#!/usr/bin/env python3
"""Unified CLI runner for The Winds of Murim deterministic quality gates (Unreal Engine 5).

Exit codes:
  0 = PASS (all requested gates passed)
  1 = FAIL (one or more gates reported blocking Critical/High findings)
  2 = BLOCKED (missing required inputs/tools, invalid CLI usage, or blocked gate)
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

# Ensure local package import works regardless of current working directory
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from gates.art_inventory_gate import run_art_inventory_gate
from gates.art_quality_gate import run_art_quality_gate
from gates.cache import GateResultCache, build_repo_state
from gates.code_quality_gate import run_code_quality_gate
from gates.common import EXIT_BLOCKED, EXIT_FAIL, EXIT_PASS, GateReport, iter_repo_files, run_cmd
from gates.config_integrity_gate import run_config_integrity_gate
from gates.correctness_maintainability_gate import run_correctness_maintainability_gate
from gates.data_integrity_gate import run_data_integrity_gate
from gates.product_spec_gate import run_product_spec_gate
from gates.python_quality_gate import run_python_quality_gate
from gates.repo_hygiene_gate import run_repo_hygiene_gate
from gates.requirements_architecture_gate import run_requirements_architecture_gate
from gates.scan_context import ScanContext
from gates.security_privacy_gate import run_security_privacy_gate
from gates.test_impact_gate import run_test_impact_gate
from gates.ue5_cpp_safety_gate import run_ue5_cpp_safety_gate

AVAILABLE_GATES: Dict[str, str] = {
    "repo-hygiene": "Check merge-conflict markers & git merge-tree mergeability, forbidden artifacts, Git LFS pointers, Windows path/UTF-8 hygiene, and skill/config parity.",
    "config-integrity": "Verify VERSION/DefaultGame.ini parity, DefaultEngine.ini/MurimCollisionChannels.h sync, .uproject/.Build.cs symmetry, and T-TOOL-06 release notices.",
    "security-privacy": "Scan specs, configs, scripts, C++, and Python AST for secrets, PII/local paths, unsafe sinks, debug gating, and unpinned deps.",
    "python-quality": "AST-verify Python syntax/escapes, unsafe sinks, structural defect patterns, broken relative imports, debug breakpoints, and complexity.",
    "ue5-cpp-safety": "Check UE5 UHT .generated.h ordering, unmanaged UObject*/TObjectPtr GC hazards, unchecked Cast<T>()->, Shipping check() side effects, IWYU includes, and lifecycle safety.",
    "code-quality": "Check UE5 module/include boundaries, per-tick allocations, complexity/size thresholds, consolidated duplication, and warnings-as-errors.",
    "correctness-maintainability": "Check Core determinism, collision-channel safety, validated parsing, JSON schemas, delegate teardown, test hygiene, and optional Automation tests.",
    "data-integrity": "Validate Content/Data JSONs, Shuangjin schema-3 SHA-256/door/air-link integrity, playtest route manifests & PT scripts, and diff-scoped art headers.",
    "test-impact": "Deterministically map changed files to impacted Python test suites and execute them in parallel with per-suite timeouts.",
    "product-spec": "Validate a product spec's structure, IDs, testability, links, and product-level boundaries.",
    "art-inventory": "Validate a product spec's ART-XXX inventory, exact counts, dispositions, options, and sourcing.",
    "art-quality": "Compare supplied source art (PNG textures/tiles/sprites, FBX static/skeletal meshes, fonts) against a spec's Art delivery contracts and check Unreal import readiness.",
    "requirements-architecture": "Validate a technical spec's baseline SHA, AC traceability, ticket DAG, execution plan, and art contracts.",
}

PR_PRESET_GATES: Tuple[str, ...] = (
    "repo-hygiene",
    "config-integrity",
    "security-privacy",
    "python-quality",
    "ue5-cpp-safety",
    "code-quality",
    "correctness-maintainability",
    "data-integrity",
    "test-impact",
)

FAST_PR_PRESET_GATES: Tuple[str, ...] = (
    "repo-hygiene",
    "config-integrity",
    "security-privacy",
    "python-quality",
    "ue5-cpp-safety",
    "code-quality",
    "correctness-maintainability",
    "data-integrity",
)

GATE_PRESETS: Dict[str, Tuple[str, ...]] = {
    "pr": PR_PRESET_GATES,
    "pr-fast": FAST_PR_PRESET_GATES,
}

# Instant Tier-0 gates run first when --fail-fast is enabled
FAST_TIER_GATES = frozenset({"repo-hygiene", "config-integrity", "security-privacy"})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_gates.py",
        description="Run one or more deterministic quality gates for The Winds of Murim (Unreal Engine 5).",
    )
    parser.add_argument(
        "gates",
        nargs="*",
        help=f"Gate name(s) to run: {', '.join(AVAILABLE_GATES.keys())}",
    )
    parser.add_argument(
        "--preset",
        choices=tuple(GATE_PRESETS.keys()),
        default=None,
        help="Expand a named gate bundle ('pr' = all 9 PR gates; 'pr-fast' = 8 static/data gates without test execution)",
    )
    parser.add_argument("--list", action="store_true", help="List available deterministic quality gates and exit")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path (default: current directory)")
    parser.add_argument(
        "--spec",
        default=None,
        type=Path,
        help="Path to product spec (docs/specs/vX.Y.Z.md) or technical spec (docs/specs/vX.Y.Z-technical-spec.md)",
    )
    parser.add_argument(
        "--product-spec",
        default=None,
        type=Path,
        help="Path to approved product spec (for product-spec/art-inventory when combined with a technical --spec, or explicit override for requirements-architecture)",
    )
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md (for approvals & waivers)")
    parser.add_argument("--base", default=None, help="Base git revision for diff-scoped gates")
    parser.add_argument("--head", default=None, help="Head git revision for diff-scoped gates")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit file or directory paths to scan")
    parser.add_argument("--art-dir", default=None, type=Path, help="Directory containing supplied art files for art-quality")
    parser.add_argument("--art-id", nargs="*", dest="art_ids", default=None, help="Optional ART-NNN ID(s) to scope art-quality validation")
    parser.add_argument("--require-imported", action="store_true", help="Require each contracted source file's imported .uasset under Content/ in art-quality")
    parser.add_argument("--no-git", action="store_true", help="Skip git baseline commit lookup in requirements-architecture")
    parser.add_argument("--no-merge-check", action="store_true", help="Skip git merge-tree mergeability preflight in repo-hygiene")
    parser.add_argument("--dry-run", action="store_true", help="Select impacted test suites in test-impact without executing them")
    parser.add_argument("--test-timeout", type=int, default=60, help="Per-suite timeout in seconds for test-impact (default: 60)")
    parser.add_argument("--run-tools", action="store_true", help="Run clang-format --dry-run --Werror in code-quality")
    parser.add_argument("--run-tests", action="store_true", help="Run focused tests (tools/verify-all.sh or UE Automation via UE_EDITOR_CMD) in correctness-maintainability")
    parser.add_argument("--suite", default=None, help="Focused suite name when using --run-tests with tools/verify-all.sh")
    parser.add_argument("--filter", dest="test_filter", default=None, help="Test filter expression when using --run-tests")
    parser.add_argument("--max-fn-lines", type=int, default=60, help="Code quality function line threshold (default: 60)")
    parser.add_argument("--max-nesting", type=int, default=4, help="Code quality nesting depth threshold (default: 4)")
    parser.add_argument("--max-params", type=int, default=5, help="Code quality parameter count threshold (default: 5)")
    parser.add_argument("--max-complexity", type=int, default=15, help="Code quality cyclomatic complexity threshold (default: 15)")
    parser.add_argument("--dup-lines", type=int, default=10, help="Code quality duplicate block window in lines (default: 10)")
    parser.add_argument(
        "--jobs",
        default="auto",
        help="Number of parallel gate workers ('auto' or positive integer; default: auto)",
    )
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Run instant Tier-0 gates (repo-hygiene, config-integrity, security-privacy) first and short-circuit remaining gates on failure",
    )
    parser.add_argument(
        "--cache-dir",
        default=None,
        type=Path,
        help="Optional directory for content-addressed SHA-256 deterministic gate result caching",
    )
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown", help="Output format (default: markdown)")
    return parser


def _resolve_opt(path: Optional[Path]) -> Optional[Path]:
    return path.expanduser().resolve() if path is not None else None


def _parse_jobs(raw: str, gate_count: int) -> int:
    val = str(raw).strip().lower()
    if val == "auto":
        return max(1, min(gate_count, os.cpu_count() or 4, 8))
    try:
        parsed = int(val)
    except ValueError as exc:
        raise ValueError(f"Invalid --jobs value '{raw}': expected 'auto' or positive integer") from exc
    if parsed < 1:
        raise ValueError(f"Invalid --jobs value '{raw}': must be >= 1")
    return min(parsed, max(1, gate_count))


def _resolve_effective_decisions(repo: Path, decisions: Optional[Path]) -> Optional[Path]:
    if decisions is not None:
        return decisions
    candidate = repo / "docs" / "decisions.md"
    return candidate if candidate.is_file() else None


def _build_workspace_cache_state(
    repo: Path,
    ctx: ScanContext,
    base: Optional[str],
    head: Optional[str],
    paths: Optional[Sequence[str]],
    decisions: Optional[Path],
    spec: Optional[Path],
    product_spec: Optional[Path],
) -> Optional[Dict[str, Any]]:
    """Build a sound, fast workspace state fingerprint for content-addressed gate caching.

    In a git repo, `(base_sha, head_sha, git status --porcelain, dirty/untracked file hashes)`
    uniquely captures the entire repository tree plus any uncommitted edits in <15ms on clean
    checkouts. In non-git directories, hashes all non-ignored files directly.
    """
    extra_files: List[Path] = []
    for opt in (spec, product_spec):
        if opt is not None and opt.is_file():
            extra_files.append(opt)

    refs_to_warm = [r for r in dict.fromkeys((base, head, "HEAD")) if r]

    def _fetch_status() -> Tuple[int, str]:
        code, out, _ = run_cmd(
            ["git", "-c", "core.quotepath=false", "status", "--porcelain", "-uall"],
            cwd=repo,
        )
        return code, out

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_refs = pool.submit(ctx.prewarm_refs, refs_to_warm)
        fut_status = pool.submit(_fetch_status)
        in_git = fut_refs.result()
        status_code, status_out = fut_status.result()

    if in_git:
        base_sha = ctx.rev_parse(base) if base else ""
        working_head_sha = ctx.rev_parse("HEAD") or ""
        head_sha = ctx.rev_parse(head) if head else working_head_sha
        # If explicit --base/--head were passed and either is invalid, skip caching (gate will return BLOCKED)
        if (base and not base_sha) or (head and not head_sha):
            return None
        if status_code != 0:
            return None

        dirty_paths: List[Path] = []
        dirty_keys: Set[str] = set()
        status_lines: List[str] = []
        for raw_line in status_out.splitlines():
            if not raw_line:
                continue
            status_lines.append(raw_line)
            path_part = raw_line[3:].strip()
            if " -> " in path_part:
                path_part = path_part.split(" -> ", 1)[1].strip()
            if path_part.startswith('"') and path_part.endswith('"'):
                path_part = path_part[1:-1]
            if path_part:
                dp = (repo / path_part).resolve()
                dirty_paths.append(dp)
                dirty_keys.add(os.path.normcase(os.path.normpath(str(dp))))

        if paths:
            tracked_set: Optional[Set[str]] = None
            for fp in iter_repo_files(repo, paths=paths):
                resolved = fp.resolve()
                norm_key = os.path.normcase(os.path.normpath(str(resolved)))
                if norm_key in dirty_keys:
                    continue
                if not resolved.is_relative_to(repo):
                    extra_files.append(resolved)
                else:
                    if tracked_set is None:
                        ls = ctx.ls_files()
                        tracked_set = (
                            {os.path.normcase(p.replace("\\", "/")) for p in ls} if ls is not None else set()
                        )
                    rel_posix = os.path.normcase(resolved.relative_to(repo).as_posix())
                    if rel_posix not in tracked_set:
                        extra_files.append(resolved)
            for raw_p in paths:
                cand = Path(raw_p)
                if not cand.is_absolute():
                    cand = repo / cand
                if not cand.exists():
                    extra_files.append(cand)

        state = build_repo_state(
            repo=repo,
            target_files=dirty_paths,
            base_sha=base_sha,
            head_sha=head_sha,
            decisions_path=decisions,
            extra_files=extra_files,
            ctx=ctx,
        )
        state["working_head_sha"] = working_head_sha
        state["git_status_sha"] = hashlib.sha256("\n".join(sorted(status_lines)).encode("utf-8")).hexdigest()
        return state

    # Non-git directory fallback: always hash full repo files plus any external --paths files
    # so companion files (Build.cs, headers, configs, skills) are always part of the cache key.
    target_files = list(iter_repo_files(repo))
    if paths:
        target_files.extend(iter_repo_files(repo, paths=paths))
    return build_repo_state(
        repo=repo,
        target_files=target_files,
        decisions_path=decisions,
        extra_files=extra_files,
        ctx=ctx,
    )


def _compute_art_hydration_digest(
    repo: Path,
    ctx: Optional[ScanContext],
    base: Optional[str],
    head: Optional[str],
    paths: Optional[Sequence[str]],
) -> str:
    """Compute a fast SHA-256 fingerprint over scoped ArtSource/ and Staging/ files on disk.

    Detects Git LFS smudge/hydration transitions even when `git status` is clean and `HEAD` is
    unchanged by hashing `(rel_posix, file_size, first_64_bytes)` for each existing scoped file.
    """
    candidates: Dict[str, Path] = {}
    repo_resolved = repo.resolve()

    if base and head:
        changed = ctx.changed_files(base, head) if ctx is not None else None
        if changed:
            for rel in changed:
                rel_posix = rel.replace("\\", "/")
                low = rel_posix.lower()
                if low.startswith("artsource/") or low.startswith("staging/"):
                    candidates[rel_posix] = repo_resolved / rel_posix
    elif paths:
        for fp in iter_repo_files(repo_resolved, paths=paths):
            try:
                rel_posix = fp.resolve().relative_to(repo_resolved).as_posix()
            except ValueError:
                rel_posix = fp.as_posix()
            low = rel_posix.lower()
            if low.startswith("artsource/") or low.startswith("staging/"):
                candidates[rel_posix] = fp

    hasher = hashlib.sha256()
    for rel_posix in sorted(candidates):
        fp = candidates[rel_posix]
        try:
            if not fp.is_file():
                continue
            st = fp.stat()
            with fp.open("rb") as fh:
                head64 = fh.read(64)
        except OSError:
            continue
        hasher.update(rel_posix.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(str(st.st_size).encode("ascii"))
        hasher.update(b"\x00")
        hasher.update(head64)
        hasher.update(b"\x00")
    return hasher.hexdigest()


def _gate_cache_options(
    gate_name: str,
    args: argparse.Namespace,
    spec: Optional[Path],
    product_spec: Optional[Path],
    art_dir: Optional[Path],
    repo: Optional[Path] = None,
    ctx: Optional[ScanContext] = None,
) -> Optional[Dict[str, Any]]:
    """Return canonical options dict for caching, or None if this gate invocation must not be cached."""
    if gate_name == "test-impact":
        return None
    if gate_name == "correctness-maintainability" and args.run_tests:
        return None
    if gate_name == "code-quality" and args.run_tools:
        return None
    if gate_name == "art-quality":
        return None

    opts: Dict[str, Any] = {
        "base": args.base or "",
        "head": args.head or "",
        "paths": list(args.paths) if args.paths else [],
        "spec": str(spec) if spec else "",
        "product_spec": str(product_spec) if product_spec else "",
    }
    if gate_name == "repo-hygiene":
        opts["check_mergeability"] = not args.no_merge_check
    elif gate_name == "code-quality":
        opts.update(
            {
                "max_fn_lines": args.max_fn_lines,
                "max_nesting": args.max_nesting,
                "max_params": args.max_params,
                "max_complexity": args.max_complexity,
                "dup_lines": args.dup_lines,
            }
        )
    elif gate_name == "requirements-architecture":
        opts["no_git"] = bool(args.no_git)
    elif gate_name == "data-integrity" and ((args.base and args.head) or args.paths):
        effective_repo = repo if repo is not None else args.repo.resolve()
        opts["art_hydration_digest"] = _compute_art_hydration_digest(
            repo=effective_repo,
            ctx=ctx,
            base=args.base,
            head=args.head,
            paths=args.paths,
        )
    return opts


def _dispatch_gate(
    gate_name: str,
    *,
    repo: Path,
    args: argparse.Namespace,
    spec: Optional[Path],
    product_spec: Optional[Path],
    decisions: Optional[Path],
    art_dir: Optional[Path],
    ctx: ScanContext,
) -> GateReport:
    if gate_name == "repo-hygiene":
        return run_repo_hygiene_gate(
            repo=repo,
            base=args.base,
            head=args.head,
            paths=args.paths,
            decisions_path=decisions,
            check_mergeability=not args.no_merge_check,
            ctx=ctx,
        )

    if gate_name == "config-integrity":
        return run_config_integrity_gate(
            repo=repo,
            base=args.base,
            head=args.head,
            paths=args.paths,
            decisions_path=decisions,
            ctx=ctx,
        )

    if gate_name == "ue5-cpp-safety":
        return run_ue5_cpp_safety_gate(
            repo=repo,
            base=args.base,
            head=args.head,
            paths=args.paths,
            decisions_path=decisions,
            ctx=ctx,
        )

    if gate_name == "python-quality":
        return run_python_quality_gate(
            repo=repo,
            base=args.base,
            head=args.head,
            paths=args.paths,
            decisions_path=decisions,
            ctx=ctx,
        )

    if gate_name == "data-integrity":
        return run_data_integrity_gate(
            repo=repo,
            base=args.base,
            head=args.head,
            paths=args.paths,
            decisions_path=decisions,
            ctx=ctx,
        )

    if gate_name == "test-impact":
        return run_test_impact_gate(
            repo=repo,
            base=args.base,
            head=args.head,
            paths=args.paths,
            decisions_path=decisions,
            timeout_sec=args.test_timeout,
            dry_run=args.dry_run,
            ctx=ctx,
        )

    if gate_name == "product-spec":
        ps_target = product_spec or spec
        if ps_target is None:
            r = GateReport(gate="Product Spec", target="(none)", _finding_prefix="PS")
            r.add_blocked("`--spec <path>` (or `--product-spec <path>`) is required for `product-spec`.")
            return r
        return run_product_spec_gate(ps_target, repo, decisions)

    if gate_name == "art-inventory":
        ai_target = product_spec or spec
        if ai_target is None:
            r = GateReport(gate="Art Inventory", target="(none)", _finding_prefix="AI")
            r.add_blocked("`--spec <path>` (or `--product-spec <path>`) is required for `art-inventory`.")
            return r
        return run_art_inventory_gate(ai_target, repo, decisions)

    if gate_name == "art-quality":
        if spec is None:
            r = GateReport(gate="Art Quality", target="(none)", _finding_prefix="AQ")
            r.add_blocked("`--spec <tech-spec-or-contract-path>` is required for `art-quality`.")
            return r
        return run_art_quality_gate(
            spec_path=spec,
            repo=repo,
            art_dir=art_dir,
            base=args.base,
            head=args.head,
            paths=args.paths,
            art_ids=args.art_ids,
            decisions_path=decisions,
            require_imported=args.require_imported,
        )

    if gate_name == "requirements-architecture":
        if spec is None:
            r = GateReport(gate="Requirements & Architecture", target="(none)", _finding_prefix="RA")
            r.add_blocked("`--spec <tech-spec-path>` is required for `requirements-architecture`.")
            return r
        return run_requirements_architecture_gate(
            tech_spec_path=spec,
            product_spec_path=product_spec,
            repo=repo,
            decisions_path=decisions,
            check_git=not args.no_git,
        )

    if gate_name == "security-privacy":
        return run_security_privacy_gate(
            repo=repo,
            spec_path=spec,
            base=args.base,
            head=args.head,
            paths=args.paths,
            decisions_path=decisions,
            ctx=ctx,
        )

    if gate_name == "code-quality":
        return run_code_quality_gate(
            repo=repo,
            base=args.base,
            head=args.head,
            paths=args.paths,
            decisions_path=decisions,
            max_fn_lines=args.max_fn_lines,
            max_nesting=args.max_nesting,
            max_params=args.max_params,
            max_complexity=args.max_complexity,
            dup_lines=args.dup_lines,
            run_tools=args.run_tools,
            ctx=ctx,
        )

    if gate_name == "correctness-maintainability":
        return run_correctness_maintainability_gate(
            repo=repo,
            base=args.base,
            head=args.head,
            paths=args.paths,
            spec_path=spec,
            decisions_path=decisions,
            run_tests=args.run_tests,
            suite=args.suite,
            test_filter=args.test_filter,
            ctx=ctx,
        )

    raise ValueError(f"Unsupported gate: {gate_name}")


def _run_batch(
    batch_gates: Sequence[str],
    runner: Callable[[str], GateReport],
    jobs: int,
) -> Dict[str, GateReport]:
    if jobs <= 1 or len(batch_gates) <= 1:
        return {name: runner(name) for name in batch_gates}

    workers = min(jobs, len(batch_gates))
    results: Dict[str, GateReport] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {name: pool.submit(runner, name) for name in batch_gates}
        for name in batch_gates:
            results[name] = futures[name].result()
    return results


def main(argv: Optional[List[str]] = None) -> int:
    total_t0 = time.perf_counter()
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(errors="backslashreplace")
            except (OSError, ValueError):
                pass
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list:
        for name, desc in AVAILABLE_GATES.items():
            print(f"{name:28s}  {desc}")
        return EXIT_PASS

    requested: List[str] = []
    if args.preset:
        requested.extend(GATE_PRESETS[args.preset])
    requested.extend(args.gates)
    # Deduplicate preserving deterministic order
    selected_gates: List[str] = list(dict.fromkeys(requested))

    if not selected_gates:
        parser.print_help(sys.stderr)
        return EXIT_BLOCKED

    unknown = [g for g in selected_gates if g not in AVAILABLE_GATES]
    if unknown:
        print(f"Error: unknown gate(s): {', '.join(unknown)}", file=sys.stderr)
        print(f"Available gates: {', '.join(AVAILABLE_GATES.keys())}", file=sys.stderr)
        return EXIT_BLOCKED

    try:
        jobs = _parse_jobs(args.jobs, len(selected_gates))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_BLOCKED

    repo = args.repo.resolve()
    spec = _resolve_opt(args.spec)
    product_spec = _resolve_opt(args.product_spec)
    decisions = _resolve_opt(args.decisions)
    art_dir = _resolve_opt(args.art_dir)
    effective_decisions = _resolve_effective_decisions(repo, decisions)

    ctx = ScanContext(repo)
    cache: Optional[GateResultCache] = None
    cache_repo_state: Optional[Dict[str, Any]] = None
    if args.cache_dir is not None:
        cache = GateResultCache(args.cache_dir.expanduser().resolve())
        cache_repo_state = _build_workspace_cache_state(
            repo=repo,
            ctx=ctx,
            base=args.base,
            head=args.head,
            paths=args.paths,
            decisions=effective_decisions,
            spec=spec,
            product_spec=product_spec,
        )
    elif args.base and args.head:
        # Non-cached diff run: pre-warm refs (1 call) + diff (1 call) on main thread before fan-out
        if ctx.prewarm_refs([args.base, args.head]):
            if ctx.rev_parse(args.base) and ctx.rev_parse(args.head):
                ctx.changed_status(args.base, args.head)

    def execute_one(gate_name: str) -> GateReport:
        t0 = time.perf_counter()
        cache_key: Optional[str] = None
        if cache is not None and cache_repo_state is not None:
            opts = _gate_cache_options(gate_name, args, spec, product_spec, art_dir, repo=repo, ctx=ctx)
            if opts is not None:
                cache_key = cache.make_key(gate_name, opts, cache_repo_state)
                hit = cache.get(cache_key)
                if hit is not None:
                    hit.duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                    hit.cache_hit = True
                    return hit

        report = _dispatch_gate(
            gate_name,
            repo=repo,
            args=args,
            spec=spec,
            product_spec=product_spec,
            decisions=decisions,
            art_dir=art_dir,
            ctx=ctx,
        )
        report.duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        report.cache_hit = False

        if cache is not None and cache_key is not None and report.decision != "BLOCKED":
            cache.put(cache_key, report)
        return report

    reports_by_name: Dict[str, GateReport] = {}
    skipped_gates: List[str] = []

    if args.fail_fast:
        tier0 = [g for g in selected_gates if g in FAST_TIER_GATES]
        rest = [g for g in selected_gates if g not in FAST_TIER_GATES]
        if tier0 and rest:
            reports_by_name.update(_run_batch(tier0, execute_one, jobs))
            if any(reports_by_name[g].decision != "PASS" for g in tier0):
                skipped_gates = list(rest)
            else:
                reports_by_name.update(_run_batch(rest, execute_one, jobs))
        else:
            reports_by_name.update(_run_batch(selected_gates, execute_one, jobs))
    else:
        reports_by_name.update(_run_batch(selected_gates, execute_one, jobs))

    reports = [reports_by_name[g] for g in selected_gates if g in reports_by_name]

    # Aggregate decision: FAIL overrides BLOCKED; BLOCKED overrides PASS
    if any(r.decision == "FAIL" for r in reports):
        overall_code = EXIT_FAIL
        overall_decision = "FAIL"
    elif any(r.decision == "BLOCKED" for r in reports):
        overall_code = EXIT_BLOCKED
        overall_decision = "BLOCKED"
    else:
        overall_code = EXIT_PASS
        overall_decision = "PASS"

    total_duration_ms = round((time.perf_counter() - total_t0) * 1000.0, 2)

    if args.format == "json":
        payload = {
            "overall_decision": overall_decision,
            "exit_code": overall_code,
            "total_duration_ms": total_duration_ms,
            "jobs": jobs,
            "skipped_gates": skipped_gates,
            "gates": [r.to_dict() for r in reports],
        }
        print(json.dumps(payload, indent=2))
    else:
        output = "\n\n---\n\n".join(r.to_markdown() for r in reports)
        if skipped_gates:
            output += f"\n\n---\n\n_Fail-fast skipped remaining gate(s): {', '.join(skipped_gates)}_"
        print(output)

    return overall_code


if __name__ == "__main__":
    sys.exit(main())
