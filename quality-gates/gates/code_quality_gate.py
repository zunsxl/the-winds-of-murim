"""Deterministic Code Quality & Design Gate (CQ-1 .. CQ-9) for the Unreal Engine 5 C++ project."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .common import (
    CORE_MODULE,
    CPP_EXTS,
    EDITOR_MODULE,
    GAME_MODULE,
    GateReport,
    LineIndex,
    is_build_rules_file,
    is_core_file,
    is_game_file,
    is_test_file,
    run_cmd,
    strip_cpp_comments_and_strings,
)
from .scan_context import ScanContext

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
_PTR_REF_DECL_RE = re.compile(r">\s*[&*]")
_CORE_UOBJECT_RE = re.compile(r"\b(?:UCLASS|USTRUCT|UENUM|UINTERFACE|UFUNCTION|UPROPERTY)\s*\(|\bGENERATED_BODY\s*\(")
_PP_IF_RE = re.compile(r"#\s*if")
_PP_ELSE_RE = re.compile(r"#\s*else|#\s*elif")
_PP_ENDIF_RE = re.compile(r"#\s*endif")
_EDITOR_GUARD_RE = re.compile(
    r"\bif\s*\(\s*Target\s*\.\s*(?:bBuildEditor|Type\s*==\s*TargetType\s*\.\s*Editor)\b[^)]*\)\s*\{"
)
_WS_RE = re.compile(r"\s+")
_WERROR_RE = re.compile(r"\bbWarningsAsErrors\s*=\s*true\s*;")
CORE_DEBUG_RE = re.compile(
    r"\b(?:UE_LOG|UE_LOGFMT|printf|wprintf|OutputDebugString\w*|DrawDebug\w+)\s*\(|\bstd::(?:cout|cerr|clog)\b"
    r"|\bAddOnScreenDebugMessage\s*\(|\bFPlatformMisc::LowLevelOutputDebugString\w*\s*\("
)
TODO_MARKER_RE = re.compile(r"(?://|#)\s*(?:TODO|FIXME|HACK|XXX)\b")
DUP_SKIP_PREFIXES = (
    "#include", "#pragma", "using ", "namespace ", "import ", "from ", "UPROPERTY(", "UFUNCTION(",
    "GENERATED_BODY", "GENERATED_UCLASS_BODY", "UCLASS(", "USTRUCT(", "UENUM(", "UMETA(",
)
_DUP_TRIVIAL_LINES = frozenset({"{", "}", "};", "else", "else {", "public:", "private:", "protected:"})


def _rel_posix(fp: Path, repo: Path) -> str:
    try:
        return fp.relative_to(repo).as_posix()
    except ValueError:
        return fp.as_posix()


def _unguarded_matches(
    cleaned_lines: Sequence[str],
    raw_lines: Sequence[str],
    pattern: re.Pattern[str],
    guard_tokens: Sequence[str],
) -> List[int]:
    """Return 1-based lines where `pattern` matches outside an `#if` block naming any guard token.

    `cleaned_lines` has comments/strings blanked (preprocessor lines intact); include paths are read from `raw_lines`.
    """
    hits: List[int] = []
    stack: List[bool] = []
    raw_len = len(raw_lines)
    for ln, line in enumerate(cleaned_lines, start=1):
        stripped = line.strip()
        if stripped.startswith("#"):
            if _PP_IF_RE.match(stripped):
                stack.append(any(tok in stripped for tok in guard_tokens) and "!" not in stripped)
                continue
            if _PP_ELSE_RE.match(stripped):
                if stack:
                    stack[-1] = False
                continue
            if _PP_ENDIF_RE.match(stripped):
                if stack:
                    stack.pop()
                continue
        if not any(stack):
            src = raw_lines[ln - 1] if ln - 1 < raw_len else line
            if pattern.match(src):
                hits.append(ln)
    return hits


def _module_dependencies(build_cs: str, cleaned: Optional[str] = None) -> List[Tuple[str, int, bool]]:
    """Return (module, line, editor_guarded) for each dependency listed in a `.Build.cs` file."""
    clean_src = strip_cpp_comments_and_strings(build_cs) if cleaned is None else cleaned
    line_index = LineIndex(clean_src)
    deps: List[Tuple[str, int, bool]] = []
    # Brace ranges opened by `if (Target.bBuildEditor ...)` / `if (Target.Type == TargetType.Editor)`.
    guarded: List[Tuple[int, int]] = []
    for gm in _EDITOR_GUARD_RE.finditer(clean_src):
        open_idx = gm.end() - 1
        depth = 0
        for j in range(open_idx, len(clean_src)):
            if clean_src[j] == "{":
                depth += 1
            elif clean_src[j] == "}":
                depth -= 1
                if depth == 0:
                    guarded.append((open_idx, j))
                    break
    for mm in MODULE_LIST_RE.finditer(clean_src):
        # Names are string literals, which the cleaner blanked; read them from the original text.
        segment = build_cs[mm.start(1) : mm.end(1)]
        is_guarded = any(a <= mm.start() <= b for a, b in guarded)
        ln = line_index.line_of(mm.start())
        for name in QUOTED_NAME_RE.findall(segment):
            deps.append((name, ln, is_guarded))
    return deps


@dataclass
class _DuplicateBlock:
    digest: str
    norm_line_count: int
    occurrences: List[Tuple[str, int, int]]  # (rel_path, start_line, end_line)


def _detect_duplicates(
    files: Sequence[Path],
    repo: Path,
    window: int,
    ctx: ScanContext,
    rel_map: Optional[Dict[Path, str]] = None,
) -> List[_DuplicateBlock]:
    """Detect maximal consolidated duplicated blocks (>= `window` non-trivial lines) across files."""
    str_to_id: Dict[str, int] = {}
    id_freq: List[int] = []
    id_len: List[int] = []
    file_data: List[Tuple[str, List[int], List[int], List[str]]] = []
    file_lines_by_rel: Dict[str, Tuple[List[int], List[str]]] = {}

    trivial = _DUP_TRIVIAL_LINES
    skip_prefixes = DUP_SKIP_PREFIXES
    cpp_cs_exts = CPP_EXTS | {".cs"}

    for fp in files:
        rel = rel_map[fp] if rel_map is not None else ctx.rel_posix(fp)
        lines = ctx.stripped_cpp_lines(fp) if fp.suffix.lower() in cpp_cs_exts else ctx.read_lines(fp)
        line_nums: List[int] = []
        line_ids: List[int] = []
        line_strs: List[str] = []
        append_num = line_nums.append
        append_id = line_ids.append
        append_str = line_strs.append
        for ln, line in enumerate(lines, start=1):
            parts = line.split()
            if not parts:
                continue
            s = parts[0] if len(parts) == 1 else " ".join(parts)
            # Skip trivial brace-only, include/import-only, reflection-macro, or empty lines
            if s in trivial or s.startswith(skip_prefixes):
                continue
            lid = str_to_id.get(s)
            if lid is None:
                lid = len(id_freq)
                str_to_id[s] = lid
                id_freq.append(1)
                id_len.append(len(s))
            else:
                id_freq[lid] += 1
            append_num(ln)
            append_id(lid)
            append_str(s)

        file_lines_by_rel[rel] = (line_nums, line_strs)
        if len(line_ids) >= window:
            file_data.append((rel, line_nums, line_ids, line_strs))

    # A duplicated window of `window` lines can ONLY occur inside a contiguous run where every
    # normalized line appears at least twice across the scanned corpus (100% exact prefilter).
    buckets: Dict[Tuple[int, ...], List[Tuple[str, int]]] = {}
    sep_overhead = window - 1
    for rel, _line_nums, line_ids, _line_strs in file_data:
        n = len(line_ids)
        run_start = 0
        cur_len = 0
        for idx, lid in enumerate(line_ids):
            if id_freq[lid] < 2:
                run_start = idx + 1
                cur_len = 0
                continue
            cur_len += id_len[lid]
            run_len = idx - run_start + 1
            if run_len > window:
                cur_len -= id_len[line_ids[idx - window]]
                run_len = window
            if run_len == window and (cur_len + sep_overhead) >= 120:
                start_i = idx - window + 1
                key = tuple(line_ids[start_i : idx + 1])
                bucket = buckets.get(key)
                if bucket is None:
                    buckets[key] = [(rel, start_i)]
                else:
                    bucket.append((rel, start_i))

    # Group non-overlapping window matches by identical (file_tuple, relative_norm_offsets)
    # so contiguous/overlapping shifted windows merge into a single maximal block.
    grouped_anchors: Dict[Tuple[Tuple[str, ...], Tuple[int, ...]], List[int]] = {}
    for locs in buckets.values():
        if len(locs) < 2:
            continue
        distinct: List[Tuple[str, int]] = []
        for rel, norm_idx in locs:
            if not any(r == rel and abs(idx - norm_idx) < window for r, idx in distinct):
                distinct.append((rel, norm_idx))
        if len(distinct) < 2:
            continue
        distinct.sort()
        file_tuple = tuple(r for r, _ in distinct)
        anchor = distinct[0][1]
        rel_offsets = tuple(idx - anchor for _, idx in distinct)
        grouped_anchors.setdefault((file_tuple, rel_offsets), []).append(anchor)

    # Merge overlapping or immediately contiguous sliding windows into maximal spans.
    candidates: List[Tuple[Tuple[str, ...], Tuple[int, ...], int, int]] = []
    for (file_tuple, rel_offsets), anchor_list in grouped_anchors.items():
        anchors = sorted(set(anchor_list))
        cur_start = anchors[0]
        cur_end = cur_start + window - 1
        for a in anchors[1:]:
            if a <= cur_end + 1:
                if a + window - 1 > cur_end:
                    cur_end = a + window - 1
            else:
                candidates.append((file_tuple, rel_offsets, cur_start, cur_end))
                cur_start = a
                cur_end = a + window - 1
        candidates.append((file_tuple, rel_offsets, cur_start, cur_end))

    # Drop any candidate whose occurrences are all strictly contained within a single
    # higher-copy or longer accepted maximal block.
    candidates.sort(key=lambda c: (-len(c[0]), -(c[3] - c[2] + 1), c[0], c[2]))
    accepted_raw: List[Tuple[Tuple[str, ...], Tuple[int, ...], int, int]] = []
    accepted_occ_sets: List[List[Tuple[str, int, int]]] = []
    for cand in candidates:
        file_tuple, rel_offsets, cs, ce = cand
        cand_occs = [(r, cs + off, ce + off) for r, off in zip(file_tuple, rel_offsets)]
        subsumed = False
        for acc_occs in accepted_occ_sets:
            if len(acc_occs) < len(cand_occs):
                continue
            if all(
                any(ar == cr and a_s <= c_s and c_e <= a_e for ar, a_s, a_e in acc_occs)
                for cr, c_s, c_e in cand_occs
            ):
                subsumed = True
                break
        if not subsumed:
            accepted_raw.append(cand)
            accepted_occ_sets.append(cand_occs)

    blocks: List[_DuplicateBlock] = []
    for file_tuple, rel_offsets, cs, ce in accepted_raw:
        norm_count = ce - cs + 1
        occurrences = [
            (r, file_lines_by_rel[r][0][cs + off], file_lines_by_rel[r][0][ce + off])
            for r, off in zip(file_tuple, rel_offsets)
        ]
        block_text = "\n".join(file_lines_by_rel[file_tuple[0]][1][cs : ce + 1])
        digest = hashlib.sha256(block_text.encode("utf-8")).hexdigest()[:16]
        blocks.append(_DuplicateBlock(digest=digest, norm_line_count=norm_count, occurrences=occurrences))

    blocks.sort(key=lambda b: (b.occurrences[0][0], b.occurrences[0][1], b.occurrences[0][2], b.digest))
    return blocks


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
    ctx: Optional[ScanContext] = None,
) -> GateReport:
    t0 = time.perf_counter()
    scan_ctx = ctx if ctx is not None else ScanContext(repo)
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
    waivers = scan_ctx.waivers(decisions_path)

    files = scan_ctx.collect_files(
        base=base,
        head=head,
        paths=paths,
        exts=CODE_EXTS,
        default_roots=("Source", "Plugins", "tools"),
        report=report,
    )
    if report.blocked_reasons:
        report.add_check("CQ-1", "Module and include dependency direction", "BLOCKED", "; ".join(report.blocked_reasons))
        report.duration_ms = (time.perf_counter() - t0) * 1000.0
        return report

    rel_by_path: Dict[Path, str] = {fp: scan_ctx.rel_posix(fp) for fp in files}
    cpp_files = [f for f in files if f.suffix.lower() in CPP_EXTS]

    # ------------------------------------------------------------------
    # CQ-1: Module & include dependency rules
    # ------------------------------------------------------------------
    cq1_hits = 0
    for fp in cpp_files:
        rel = rel_by_path[fp]
        if is_core_file(rel):
            cleaned = scan_ctx.stripped_cpp(fp)
            raw_lines = scan_ctx.read_lines(fp)
            if "#" in cleaned:
                for ln, line in enumerate(scan_ctx.stripped_cpp_lines(fp), start=1):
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
            if _CORE_UOBJECT_RE.search(cleaned):
                cq1_hits += 1
                report.add_finding(
                    "CQ-1",
                    "HIGH",
                    rel,
                    f"`{CORE_MODULE}` file uses UObject reflection macros, which require `CoreUObject`.",
                    "Use plain C++ structs/classes in Core; expose them to Blueprint/UObject code from the game module.",
                )
        elif is_game_file(rel):
            raw = scan_ctx.read_text(fp)
            if ("Editor" in raw or "UnrealEd" in raw or "AssetToolsModule" in raw) and EDITOR_INCLUDE_RE.search(raw):
                for ln in _unguarded_matches(
                    scan_ctx.stripped_cpp_lines(fp),
                    scan_ctx.read_lines(fp),
                    EDITOR_INCLUDE_RE,
                    ("WITH_EDITOR",),
                ):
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
        rel = scan_ctx.rel_posix(build_cs)
        module = build_cs.name[: -len(".Build.cs")]
        text = scan_ctx.read_text(build_cs)
        cleaned = scan_ctx.stripped_cpp(build_cs)
        for dep, ln, guarded in _module_dependencies(text, cleaned=cleaned):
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
    game_cpp = [f for f in cpp_files if is_game_file(rel_by_path[f]) and not is_test_file(rel_by_path[f])]
    for fp in game_cpp:
        rel = rel_by_path[fp]
        for method in scan_ctx.cpp_methods(fp):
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
                if (
                    LOCAL_CONTAINER_RE.match(body_line)
                    and "TInlineAllocator" not in body_line
                    and not _PTR_REF_DECL_RE.search(body_line)
                    and "static" not in body_line
                ):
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
        rel = rel_by_path[fp]
        if is_test_file(rel):
            continue
        for m in scan_ctx.cpp_methods(fp):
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
    # CQ-7: Normalized code duplication detection (consolidated maximal blocks)
    # ------------------------------------------------------------------
    non_test_code = [
        f for f in files
        if not is_test_file(rel_by_path[f]) and not is_build_rules_file(rel_by_path[f])
    ]
    dup_blocks = _detect_duplicates(non_test_code, repo, window=dup_lines, ctx=scan_ctx, rel_map=rel_by_path)
    cq7_high = 0
    cq7_med = 0
    for blk in dup_blocks:
        sev = "HIGH" if len(blk.occurrences) >= 3 else "MEDIUM"
        if sev == "HIGH":
            cq7_high += 1
        else:
            cq7_med += 1
        first_rel, first_start, first_end = blk.occurrences[0]
        loc_str = ", ".join(f"{r}:{s}..{e}" for r, s, e in blk.occurrences[:5])
        report.add_finding(
            "CQ-7",
            sev,
            f"{first_rel}:{first_start}..{first_end}",
            f"Duplicated block ({blk.norm_line_count} non-trivial lines, hash `{blk.digest}`) appears in {len(blk.occurrences)} places: {loc_str}.",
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
        rel = rel_by_path[fp]
        if fp.suffix.lower() in CPP_EXTS and is_core_file(rel) and not is_test_file(rel):
            cleaned = scan_ctx.stripped_cpp(fp)
            if CORE_DEBUG_RE.search(cleaned):
                for ln, line in enumerate(scan_ctx.stripped_cpp_lines(fp), start=1):
                    if CORE_DEBUG_RE.search(line):
                        cq8_high += 1
                        report.add_finding(
                            "CQ-8",
                            "HIGH",
                            f"{rel}:{ln}",
                            "Logging or debug output call in pure Core code.",
                            "Remove `UE_LOG`/`printf`/debug drawing from Core; return structured warnings/results for the game layer to log.",
                        )
        raw = scan_ctx.read_text(fp)
        if ("TODO" in raw or "FIXME" in raw or "HACK" in raw or "XXX" in raw) and TODO_MARKER_RE.search(raw):
            for ln, line in enumerate(scan_ctx.read_lines(fp), start=1):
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
        enabled_in = [
            _rel_posix(f, repo)
            for f in rule_files
            if _WERROR_RE.search(scan_ctx.stripped_cpp(f))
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
            report.duration_ms = (time.perf_counter() - t0) * 1000.0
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
    report.duration_ms = (time.perf_counter() - t0) * 1000.0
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
