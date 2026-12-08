"""Deterministic Code Quality & Design Gate (CQ-1 .. CQ-9) for the Unreal Engine 5 C++ project."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .common import (
    CORE_MODULE,
    CPP_EXTS,
    EDITOR_MODULE,
    GAME_MODULE,
    GateReport,
    extract_cpp_methods,
    git_changed_files,
    git_rev_parse,
    is_build_rules_file,
    is_core_file,
    is_game_file,
    is_git_repo,
    is_test_file,
    iter_repo_files,
    line_of,
    load_waivers,
    run_cmd,
    strip_cpp_comments_and_strings,
)

CODE_EXTS = CPP_EXTS | {".cs", ".py", ".js", ".ts"}

# Headers that pull Engine, rendering, UI, or editor code into a translation unit.
ENGINE_INCLUDE_RE = re.compile(
    r'^[ \t]*#[ \t]*include[ \t]*[<"]'
    r"(?:Engine/|GameFramework/|Components/|Kismet/|Blueprint/|Animation/|Camera/|Materials/|Particles/"
    r"|Sound/|Widgets/|Framework/|Slate|Editor/|EditorFramework/|Subsystems/|Engine\.h|EngineMinimal\.h"
    r"|EngineUtils\.h|Editor\.h|UnrealEd|UObject/|CoreUObject\.h|"
    + GAME_MODULE
    + r"/|"
    + EDITOR_MODULE
    + r"/)",
    re.MULTILINE,
)
EDITOR_INCLUDE_RE = re.compile(
    r'^[ \t]*#[ \t]*include[ \t]*[<"](?:Editor/|EditorFramework/|Editor\.h|UnrealEd|AssetToolsModule\.h'
    r"|LevelEditor\.h|"
    + EDITOR_MODULE
    + r"/)",
    re.MULTILINE,
)
# Modules the pure Core module must never depend on (anything ending in "Editor" is also forbidden).
CORE_FORBIDDEN_MODULES = {
    "CoreUObject", "Engine", "UnrealEd", "Slate", "SlateCore", "UMG", "InputCore", "EnhancedInput",
    "RenderCore", "RHI", "Renderer", "AIModule", "NavigationSystem", "PhysicsCore", "Chaos", "Niagara",
    "AudioMixer", "Landscape", "GameplayTags", "GameplayAbilities", GAME_MODULE, EDITOR_MODULE,
}
EDITOR_ONLY_MODULES = {"UnrealEd", EDITOR_MODULE, "LevelEditor", "AssetTools", "EditorFramework", "EditorSubsystem"}
MODULE_LIST_RE = re.compile(
    r"\b(?:Public|Private)DependencyModuleNames\s*\.\s*(?:AddRange|Add)\s*\((.*?)\)\s*;", re.DOTALL
)
QUOTED_NAME_RE = re.compile(r'"([A-Za-z_]\w*)"')

PER_FRAME_METHODS = {"Tick", "TickComponent", "NativeTick", "TickActor"}
HOT_ALLOC_RE = re.compile(
    r"\bnew\s+[A-Za-z_]|\b(?:NewObject|MakeShared|MakeShareable|MakeUnique|LoadObject|StaticLoadObject"
    r"|FindObject|SpawnActor(?:Deferred)?)\s*[<(]"
    r"|\bFString::(?:Printf|Format)\s*\(|\bUGameplayStatics::(?:GetAllActors\w*|GetActorOfClass)\s*\("
    r"|\bTActorIterator\s*<|\bTObjectIterator\s*<|\b(?:FindComponentByClass|GetComponentByClass|GetComponents)\s*[<(]"
)
LOCAL_CONTAINER_RE = re.compile(r"^\s*(?:const\s+)?T(?:Array|Map|Set|MultiMap)\s*<.*>\s+[A-Za-z_]\w*\s*(?:;|=|\(|\{)")
CORE_DEBUG_RE = re.compile(
    r"\b(?:UE_LOG|UE_LOGFMT|printf|wprintf|OutputDebugString\w*|DrawDebug\w+)\s*\(|\bstd::(?:cout|cerr|clog)\b"
    r"|\bAddOnScreenDebugMessage\s*\(|\bFPlatformMisc::LowLevelOutputDebugString\w*\s*\("
)
TODO_MARKER_RE = re.compile(r"(?://|#)\s*(?:TODO|FIXME|HACK|XXX)\b")
DUP_SKIP_PREFIXES = (
    "#include", "#pragma", "using ", "namespace ", "import ", "from ", "UPROPERTY(", "UFUNCTION(",
    "GENERATED_BODY", "GENERATED_UCLASS_BODY", "UCLASS(", "USTRUCT(", "UENUM(", "UMETA(",
)


def _rel_posix(fp: Path, repo: Path) -> str:
    try:
        return fp.relative_to(repo).as_posix()
    except ValueError:
        return fp.as_posix()


def _collect_code_files(
    repo: Path,
    base: Optional[str],
    head: Optional[str],
    paths: Optional[Sequence[str]],
    report: GateReport,
) -> List[Path]:
    if base or head:
        if not (base and head):
            report.add_blocked("Both --base and --head are required for git diff mode.")
            return []
        if not is_git_repo(repo):
            report.add_blocked(f"Not a git repository: {repo}")
            return []
        if not git_rev_parse(repo, base) or not git_rev_parse(repo, head):
            report.add_blocked(f"Invalid git revision(s): base={base}, head={head}")
            return []
        changed = git_changed_files(repo, base, head)
        if changed is None:
            report.add_blocked(f"Failed to compute git diff {base}...{head}")
            return []
        return [repo / r for r in changed if (repo / r).is_file() and (repo / r).suffix.lower() in CODE_EXTS]

    if paths:
        return iter_repo_files(repo, paths=paths, exts=CODE_EXTS)

    default_roots = [p for p in ("Source", "Plugins", "tools") if (repo / p).exists()]
    if not default_roots:
        return []
    return iter_repo_files(repo, paths=default_roots, exts=CODE_EXTS)


def _unguarded_matches(cleaned: str, raw: str, pattern: re.Pattern[str], guard_tokens: Sequence[str]) -> List[int]:
    """Return 1-based lines where `pattern` matches outside an `#if` block naming any guard token.

    `cleaned` has comments/strings blanked (preprocessor lines intact); include paths are read from `raw`.
    """
    hits: List[int] = []
    stack: List[bool] = []
    raw_lines = raw.splitlines()
    for ln, line in enumerate(cleaned.splitlines(), start=1):
        stripped = line.strip()
        if re.match(r"#\s*if", stripped):
            stack.append(any(tok in stripped for tok in guard_tokens) and "!" not in stripped)
        elif re.match(r"#\s*else|#\s*elif", stripped):
            if stack:
                stack[-1] = False
        elif re.match(r"#\s*endif", stripped):
            if stack:
                stack.pop()
        elif not any(stack):
            src = raw_lines[ln - 1] if ln - 1 < len(raw_lines) else line
            if pattern.match(src):
                hits.append(ln)
    return hits


def _module_dependencies(build_cs: str) -> List[Tuple[str, int, bool]]:
    """Return (module, line, editor_guarded) for each dependency listed in a `.Build.cs` file."""
    cleaned = strip_cpp_comments_and_strings(build_cs)
    deps: List[Tuple[str, int, bool]] = []
    # Brace ranges opened by `if (Target.bBuildEditor ...)` / `if (Target.Type == TargetType.Editor)`.
    guarded: List[Tuple[int, int]] = []
    for gm in re.finditer(r"\bif\s*\(\s*Target\s*\.\s*(?:bBuildEditor|Type\s*==\s*TargetType\s*\.\s*Editor)\b[^)]*\)\s*\{", cleaned):
        open_idx = gm.end() - 1
        depth = 0
        for j in range(open_idx, len(cleaned)):
            if cleaned[j] == "{":
                depth += 1
            elif cleaned[j] == "}":
                depth -= 1
                if depth == 0:
                    guarded.append((open_idx, j))
                    break
    for mm in MODULE_LIST_RE.finditer(cleaned):
        # Names are string literals, which the cleaner blanked; read them from the original text.
        segment = build_cs[mm.start(1) : mm.end(1)]
        is_guarded = any(a <= mm.start() <= b for a, b in guarded)
        for name in QUOTED_NAME_RE.findall(segment):
            deps.append((name, line_of(cleaned, mm.start()), is_guarded))
    return deps


def _detect_duplicates(
    files: Sequence[Path],
    repo: Path,
    window: int,
) -> List[Tuple[str, List[Tuple[str, int]]]]:
    """Detect exact normalized blocks of `window` non-trivial code lines across files."""
    buckets: Dict[str, List[Tuple[str, int]]] = {}
    for fp in files:
        rel = _rel_posix(fp, repo)
        raw = fp.read_text(encoding="utf-8", errors="replace")
        cleaned = strip_cpp_comments_and_strings(raw) if fp.suffix.lower() in CPP_EXTS | {".cs"} else raw
        norm_lines: List[Tuple[int, str]] = []
        for ln, line in enumerate(cleaned.splitlines(), start=1):
            s = re.sub(r"\s+", " ", line).strip()
            # Skip trivial brace-only, include/import-only, reflection-macro, or empty lines
            if not s or s in {"{", "}", "};", "else", "else {", "public:", "private:", "protected:"}:
                continue
            if s.startswith(DUP_SKIP_PREFIXES):
                continue
            norm_lines.append((ln, s))

        if len(norm_lines) < window:
            continue
        for i in range(0, len(norm_lines) - window + 1):
            chunk = "\n".join(x[1] for x in norm_lines[i : i + window])
            if len(chunk) < 120:
                continue
            digest = hashlib.sha256(chunk.encode("utf-8")).hexdigest()[:16]
            start_ln = norm_lines[i][0]
            buckets.setdefault(digest, []).append((rel, start_ln))

    # Deduplicate overlapping consecutive windows for the same file
    groups: List[Tuple[str, List[Tuple[str, int]]]] = []
    seen_pairs: set[Tuple[Tuple[str, int], ...]] = set()
    for digest, locs in buckets.items():
        distinct: List[Tuple[str, int]] = []
        for rel, ln in locs:
            if not any(r == rel and abs(l - ln) < window for r, l in distinct):
                distinct.append((rel, ln))
        if len(distinct) >= 2:
            key = tuple(distinct)
            if key not in seen_pairs:
                seen_pairs.add(key)
                groups.append((digest, distinct))
    return groups


def run_code_quality_gate(
    repo: Path,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    decisions_path: Optional[Path] = None,
    max_fn_lines: int = 60,
    max_nesting: int = 4,
    max_params: int = 5,
    max_complexity: int = 15,
    dup_lines: int = 10,
    run_tools: bool = False,
) -> GateReport:
    target_desc = f"{base}...{head}" if base and head else (", ".join(paths) if paths else str(repo))
    report = GateReport(
        gate="Code Quality & Design",
        target=target_desc,
        _finding_prefix="CQ",
    )

    if decisions_path is None:
        candidate = repo / "docs" / "decisions.md"
        if candidate.is_file():
            decisions_path = candidate
    waivers = load_waivers(decisions_path)

    files = _collect_code_files(repo, base, head, paths, report)
    if report.blocked_reasons:
        report.add_check("CQ-1", "Module and include dependency direction", "BLOCKED", "; ".join(report.blocked_reasons))
        return report

    cpp_files = [f for f in files if f.suffix.lower() in CPP_EXTS]

    # ------------------------------------------------------------------
    # CQ-1: Module & include dependency rules
    # ------------------------------------------------------------------
    cq1_hits = 0
    for fp in cpp_files:
        rel = _rel_posix(fp, repo)
        raw = fp.read_text(encoding="utf-8", errors="replace")
        cleaned = strip_cpp_comments_and_strings(raw)
        raw_lines = raw.splitlines()
        if is_core_file(rel):
            for ln, line in enumerate(cleaned.splitlines(), start=1):
                if not line.lstrip().startswith("#"):
                    continue
                src = raw_lines[ln - 1]
                if ENGINE_INCLUDE_RE.match(src):
                    cq1_hits += 1
                    report.add_finding(
                        "CQ-1",
                        "HIGH",
                        f"{rel}:{ln}",
                        f"`{CORE_MODULE}` file breaks the pure C++ layer boundary: `{src.strip()}`.",
                        f"Keep `Source/{CORE_MODULE}/` on the `Core` module only (no Engine, UObject, UI, game, or editor headers).",
                    )
            if re.search(r"\b(?:UCLASS|USTRUCT|UENUM|UINTERFACE|UFUNCTION|UPROPERTY)\s*\(|\bGENERATED_BODY\s*\(", cleaned):
                cq1_hits += 1
                report.add_finding(
                    "CQ-1",
                    "HIGH",
                    rel,
                    f"`{CORE_MODULE}` file uses UObject reflection macros, which require `CoreUObject`.",
                    "Use plain C++ structs/classes in Core; expose them to Blueprint/UObject code from the game module.",
                )
        elif is_game_file(rel):
            for ln in _unguarded_matches(cleaned, raw, EDITOR_INCLUDE_RE, ("WITH_EDITOR",)):
                cq1_hits += 1
                report.add_finding(
                    "CQ-1",
                    "HIGH",
                    f"{rel}:{ln}",
                    "Runtime game file includes an editor header outside `#if WITH_EDITOR`.",
                    f"Move editor-only code to `Source/{EDITOR_MODULE}/` or wrap it in `#if WITH_EDITOR`.",
                )

    build_rules = sorted((repo / "Source").glob("*/*.Build.cs")) if (repo / "Source").is_dir() else []
    for build_cs in build_rules:
        rel = _rel_posix(build_cs, repo)
        module = build_cs.name[: -len(".Build.cs")]
        text = build_cs.read_text(encoding="utf-8", errors="replace")
        for dep, ln, guarded in _module_dependencies(text):
            if module == CORE_MODULE and (dep in CORE_FORBIDDEN_MODULES or dep.endswith("Editor")):
                cq1_hits += 1
                report.add_finding(
                    "CQ-1",
                    "HIGH",
                    f"{rel}:{ln}",
                    f"`{CORE_MODULE}` depends on higher-layer module `{dep}`.",
                    f"Limit `{CORE_MODULE}.Build.cs` to the `Core` module; move engine-facing code to `{GAME_MODULE}`.",
                )
            elif module == GAME_MODULE and (dep in EDITOR_ONLY_MODULES or dep.endswith("Editor")) and not guarded:
                cq1_hits += 1
                report.add_finding(
                    "CQ-1",
                    "HIGH",
                    f"{rel}:{ln}",
                    f"Runtime module `{GAME_MODULE}` depends on editor module `{dep}` without a `Target.bBuildEditor` guard.",
                    f"Add editor modules only inside `if (Target.bBuildEditor) {{ ... }}`, or move the code to `{EDITOR_MODULE}`.",
                )

    report.add_check(
        "CQ-1",
        "Module and include dependency direction preserved",
        "SKIP" if not cpp_files and not build_rules else ("PASS" if cq1_hits == 0 else "FAIL"),
        f"Checked {len(cpp_files)} C++ file(s) and {len(build_rules)} .Build.cs file(s); {cq1_hits} violation(s)",
    )

    # ------------------------------------------------------------------
    # CQ-2: No per-frame allocations or world lookups in Tick paths
    # ------------------------------------------------------------------
    cq2_hits = 0
    game_cpp = [f for f in cpp_files if is_game_file(_rel_posix(f, repo)) and not is_test_file(_rel_posix(f, repo))]
    for fp in game_cpp:
        rel = _rel_posix(fp, repo)
        raw = fp.read_text(encoding="utf-8", errors="replace")
        for method in extract_cpp_methods(raw):
            if method.name not in PER_FRAME_METHODS:
                continue
            hm = HOT_ALLOC_RE.search(method.body)
            if hm:
                cq2_hits += 1
                report.add_finding(
                    "CQ-2",
                    "HIGH",
                    f"{rel}:{method.start_line}",
                    f"Per-frame function `{method.qualified_name}()` allocates or searches the world (`{hm.group(0).strip()}`).",
                    "Cache actors/components in `BeginPlay`, pre-size reusable members, and avoid object/string creation per tick.",
                )
                continue
            for body_line in method.body.splitlines():
                if LOCAL_CONTAINER_RE.match(body_line) and "TInlineAllocator" not in body_line and not re.search(r">\s*[&*]", body_line) and "static" not in body_line:
                    cq2_hits += 1
                    report.add_finding(
                        "CQ-2",
                        "HIGH",
                        f"{rel}:{method.start_line}",
                        f"Per-frame function `{method.qualified_name}()` declares a heap-allocating local container (`{body_line.strip()}`).",
                        "Reuse a member container (`Reset()` each tick) or use `TInlineAllocator` for small fixed sizes.",
                    )
                    break

    report.add_check(
        "CQ-2",
        "No per-frame heap allocations, object creation, or world searches in Tick functions",
        "SKIP" if not game_cpp else ("PASS" if cq2_hits == 0 else "FAIL"),
        f"Checked {len(game_cpp)} {GAME_MODULE} C++ file(s); {cq2_hits} issue(s)",
    )

    # ------------------------------------------------------------------
    # CQ-3, CQ-4, CQ-5, CQ-6: Function length, nesting, params, cyclomatic complexity
    # ------------------------------------------------------------------
    cq3_high = cq3_med = 0
    cq4_high = cq4_med = 0
    cq5_med = 0
    cq6_high = cq6_med = 0
    methods_checked = 0

    for fp in cpp_files:
        rel = _rel_posix(fp, repo)
        if is_test_file(rel):
            continue
        raw = fp.read_text(encoding="utf-8", errors="replace")
        for m in extract_cpp_methods(raw):
            methods_checked += 1
            length = m.end_line - m.start_line + 1
            if length > max_fn_lines:
                sev = "HIGH" if length > max_fn_lines * 2 else "MEDIUM"
                if sev == "HIGH":
                    cq3_high += 1
                else:
                    cq3_med += 1
                report.add_finding(
                    "CQ-3",
                    sev,
                    f"{rel}:{m.start_line}",
                    f"Function `{m.qualified_name}` is {length} lines long (threshold: {max_fn_lines}).",
                    "Extract cohesive helper functions to keep each unit focused.",
                )
            if m.max_nesting > max_nesting:
                sev = "HIGH" if m.max_nesting > max_nesting + 2 else "MEDIUM"
                if sev == "HIGH":
                    cq4_high += 1
                else:
                    cq4_med += 1
                report.add_finding(
                    "CQ-4",
                    sev,
                    f"{rel}:{m.start_line}",
                    f"Function `{m.qualified_name}` has nesting depth {m.max_nesting} (threshold: {max_nesting}).",
                    "Use early returns or extract nested branches into helper functions.",
                )
            if m.param_count > max_params:
                cq5_med += 1
                report.add_finding(
                    "CQ-5",
                    "MEDIUM",
                    f"{rel}:{m.start_line}",
                    f"Function `{m.qualified_name}` takes {m.param_count} parameters (threshold: {max_params}).",
                    "Group related parameters into an existing or focused parameter struct.",
                )
            if m.complexity > max_complexity:
                sev = "HIGH" if m.complexity > max_complexity + 10 else "MEDIUM"
                if sev == "HIGH":
                    cq6_high += 1
                else:
                    cq6_med += 1
                report.add_finding(
                    "CQ-6",
                    sev,
                    f"{rel}:{m.start_line}",
                    f"Function `{m.qualified_name}` has cyclomatic complexity {m.complexity} (threshold: {max_complexity}).",
                    "Simplify control flow via early returns, lookup tables, or helper extraction.",
                )

    report.add_check(
        "CQ-3",
        f"Function length within threshold (<= {max_fn_lines} lines)",
        "SKIP" if methods_checked == 0 else ("PASS" if cq3_high == 0 else "FAIL"),
        f"Checked {methods_checked} function(s); high={cq3_high}, medium={cq3_med}",
    )
    report.add_check(
        "CQ-4",
        f"Nesting depth within threshold (<= {max_nesting})",
        "SKIP" if methods_checked == 0 else ("PASS" if cq4_high == 0 else "FAIL"),
        f"Checked {methods_checked} function(s); high={cq4_high}, medium={cq4_med}",
    )
    report.add_check(
        "CQ-5",
        f"Function parameter count within threshold (<= {max_params})",
        "SKIP" if methods_checked == 0 else "PASS",
        f"Checked {methods_checked} function(s); medium={cq5_med}",
    )
    report.add_check(
        "CQ-6",
        f"Cyclomatic complexity within threshold (<= {max_complexity})",
        "SKIP" if methods_checked == 0 else ("PASS" if cq6_high == 0 else "FAIL"),
        f"Checked {methods_checked} function(s); high={cq6_high}, medium={cq6_med}",
    )

    # ------------------------------------------------------------------
    # CQ-7: Normalized code duplication detection
    # ------------------------------------------------------------------
    non_test_code = [
        f for f in files
        if not is_test_file(_rel_posix(f, repo)) and not is_build_rules_file(_rel_posix(f, repo))
    ]
    dup_groups = _detect_duplicates(non_test_code, repo, window=dup_lines)
    cq7_high = 0
    cq7_med = 0
    for digest, locs in dup_groups:
        sev = "HIGH" if len(locs) >= 3 else "MEDIUM"
        if sev == "HIGH":
            cq7_high += 1
        else:
            cq7_med += 1
        loc_str = ", ".join(f"{r}:{ln}" for r, ln in locs[:5])
        report.add_finding(
            "CQ-7",
            sev,
            f"{locs[0][0]}:{locs[0][1]}",
            f"Duplicated block (>={dup_lines} non-trivial lines, hash `{digest}`) appears in {len(locs)} places: {loc_str}.",
            "Extract the repeated logic into a single shared helper.",
        )

    report.add_check(
        "CQ-7",
        f"No duplicated non-trivial blocks (>={dup_lines} lines in 3+ places)",
        "SKIP" if not non_test_code else ("PASS" if cq7_high == 0 else "FAIL"),
        f"Checked {len(non_test_code)} file(s); high={cq7_high} (3+ copies), medium={cq7_med} (2 copies)",
    )

    # ------------------------------------------------------------------
    # CQ-8: Debug leftovers & markers
    # ------------------------------------------------------------------
    cq8_high = 0
    cq8_low = 0
    for fp in files:
        rel = _rel_posix(fp, repo)
        raw = fp.read_text(encoding="utf-8", errors="replace")
        if fp.suffix.lower() in CPP_EXTS and is_core_file(rel) and not is_test_file(rel):
            cleaned = strip_cpp_comments_and_strings(raw)
            for ln, line in enumerate(cleaned.splitlines(), start=1):
                if CORE_DEBUG_RE.search(line):
                    cq8_high += 1
                    report.add_finding(
                        "CQ-8",
                        "HIGH",
                        f"{rel}:{ln}",
                        "Logging or debug output call in pure Core code.",
                        "Remove `UE_LOG`/`printf`/debug drawing from Core; return structured warnings/results for the game layer to log.",
                    )
        for ln, line in enumerate(raw.splitlines(), start=1):
            if TODO_MARKER_RE.search(line):
                cq8_low += 1
                report.add_finding(
                    "CQ-8",
                    "LOW",
                    f"{rel}:{ln}",
                    "Leftover TODO/FIXME/HACK marker in code.",
                    "Resolve the marker or remove stale comments before shipping.",
                )

    report.add_check(
        "CQ-8",
        "No debug output leftovers in Core or stale markers",
        "SKIP" if not files else ("PASS" if cq8_high == 0 else "FAIL"),
        f"Core debug calls={cq8_high}, TODO/FIXME markers={cq8_low}",
    )

    # ------------------------------------------------------------------
    # CQ-9: Warnings-as-errors & optional clang-format check
    # ------------------------------------------------------------------
    core_build = repo / "Source" / CORE_MODULE / f"{CORE_MODULE}.Build.cs"
    target_files = sorted((repo / "Source").glob("*.Target.cs")) if (repo / "Source").is_dir() else []
    cq9_fail = False
    cq9_evidence: List[str] = []
    rule_files = ([core_build] if core_build.is_file() else []) + target_files
    if rule_files:
        werror_re = re.compile(r"\bbWarningsAsErrors\s*=\s*true\s*;")
        enabled_in = [
            _rel_posix(f, repo)
            for f in rule_files
            if werror_re.search(strip_cpp_comments_and_strings(f.read_text(encoding="utf-8", errors="replace")))
        ]
        if not enabled_in:
            cq9_fail = True
            report.add_finding(
                "CQ-9",
                "HIGH",
                _rel_posix(rule_files[0], repo),
                "Warnings are not treated as errors: no `bWarningsAsErrors = true;` in "
                f"`{CORE_MODULE}.Build.cs` or any `*.Target.cs`.",
                f"Set `bWarningsAsErrors = true;` in `Source/{CORE_MODULE}/{CORE_MODULE}.Build.cs` or the game `*.Target.cs`.",
            )
        else:
            cq9_evidence.append("warnings-as-errors enabled in " + ", ".join(enabled_in))

    clang_format_cfg = repo / ".clang-format"
    if run_tools and clang_format_cfg.is_file() and cpp_files:
        cmd = ["clang-format", "--dry-run", "--Werror", *[str(f) for f in cpp_files]]
        code, out, err = run_cmd(cmd, cwd=repo)
        if code == 127:
            report.add_blocked("`clang-format` not found while `--run-tools` was requested.")
            report.add_check("CQ-9", "Static checks & formatter verification", "BLOCKED", err.strip())
            report.apply_waivers(waivers)
            return report
        if code != 0:
            cq9_fail = True
            snippet = " | ".join((err or out).strip().splitlines()[:3])
            report.add_finding(
                "CQ-9",
                "HIGH",
                ".clang-format",
                f"`clang-format --dry-run --Werror` reported formatting differences (exit {code}): {snippet}",
                "Run `clang-format -i` on the changed C++ files to match `.clang-format`.",
            )
        else:
            cq9_evidence.append("clang-format passed")

    if not rule_files and not (run_tools and clang_format_cfg.is_file() and cpp_files):
        report.add_check("CQ-9", "Compiler warnings-as-errors and configured static checks", "SKIP", "No Core .Build.cs or *.Target.cs present")
    else:
        report.add_check(
            "CQ-9",
            "Compiler warnings-as-errors and configured static checks",
            "PASS" if not cq9_fail else "FAIL",
            "; ".join(cq9_evidence) if cq9_evidence else "Failed",
        )

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Code Quality & Design Gate")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--base", default=None, help="Base git revision for diff scan")
    parser.add_argument("--head", default=None, help="Head git revision for diff scan")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit file/directory paths to scan")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--max-fn-lines", type=int, default=60)
    parser.add_argument("--max-nesting", type=int, default=4)
    parser.add_argument("--max-params", type=int, default=5)
    parser.add_argument("--max-complexity", type=int, default=15)
    parser.add_argument("--dup-lines", type=int, default=10)
    parser.add_argument("--run-tools", action="store_true", help="Run clang-format --dry-run --Werror if .clang-format exists")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    report = run_code_quality_gate(
        repo=args.repo.resolve(),
        base=args.base,
        head=args.head,
        paths=args.paths,
        decisions_path=args.decisions,
        max_fn_lines=args.max_fn_lines,
        max_nesting=args.max_nesting,
        max_params=args.max_params,
        max_complexity=args.max_complexity,
        dup_lines=args.dup_lines,
        run_tools=args.run_tools,
    )
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.to_markdown())
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
