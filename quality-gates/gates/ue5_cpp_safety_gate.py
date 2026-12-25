"""Deterministic UE5 C++ Safety & Hygiene Gate (UE-1 .. UE-7) for The Winds of Murim.

Zero-dependency static analysis calibrated for Unreal Engine 5 C++ modules:
  UE-1 (CRITICAL): UHT `.generated.h`, include guards (`#pragma once`/`#ifndef`), and `GENERATED_BODY()`.
  UE-2 (CRITICAL): Unmanaged `UObject*`/`AActor*`/`TObjectPtr` GC hazards in `UCLASS`/`USTRUCT` fields.
  UE-3 (HIGH):     Unchecked `Cast<T>(...)->` immediate dereferences.
  UE-4 (HIGH):     `check()`/`checkf()` with mutating side effects (stripped in Shipping builds).
  UE-5 (HIGH):     IWYU / non-unity compilation hygiene (matching header first, complete-type includes).
  UE-6 (HIGH):     Runtime `GEngine->` unguarded dereferences & `AddRaw(this, ...)` on `UObject` lifecycle.
  UE-7 (MEDIUM):   Public header `UCLASS` module export macro (`<MODULE>_API`) advisory.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from .common import (
    CPP_EXTS,
    GateReport,
    ParsedMethod,
    is_core_file,
    is_game_file,
    is_test_file,
    line_of,
)
from .scan_context import (
    ctx_changed_files as _ctx_git_changed_files,
    ctx_cpp_methods as _ctx_extract_methods,
    ctx_is_git_repo as _ctx_is_git_repo,
    ctx_iter_repo_files as _ctx_iter_repo_files,
    ctx_load_waivers,
    ctx_read_text as _ctx_read_text,
    ctx_rev_parse as _ctx_rev_parse,
    ctx_stripped_cpp as _ctx_strip_cpp,
    run_standard_gate_cli,
)

HEADER_EXTS = {".h", ".hpp"}
IMPL_EXTS = {".cpp", ".cc", ".cxx"}

INCLUDE_DIRECTIVE_RE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*[<"]([^>"]+)[>"]')
HEADER_GUARD_RE = re.compile(r"^[ \t]*#[ \t]*(?:pragma[ \t]+once\b|ifndef[ \t]+[A-Za-z_]\w*)", re.MULTILINE)
UHT_MACRO_RE = re.compile(r"\b(UCLASS|USTRUCT|UENUM|UINTERFACE)\s*\(")
GENERATED_BODY_RE = re.compile(r"\bGENERATED_(?:UCLASS_|USTRUCT_)?BODY\s*\(")

UCLASS_OR_USTRUCT_RE = re.compile(r"\b(UCLASS|USTRUCT)\s*\(")
CLASS_DECL_AFTER_MACRO_RE = re.compile(
    r"^\s*(?:class|struct)\s+(?:alignas\s*\([^)]*\)\s*)?([^{;]+?)\s*\{"
)
PUBLIC_MODULE_RE = re.compile(r"(?:^|/)Source/([^/]+)/Public/", re.IGNORECASE)
SOURCE_MODULE_RE = re.compile(r"(?:^|/)Source/([^/]+)/(?:Public|Private)/", re.IGNORECASE)

# Matches Unreal UObject / AActor class definitions (not forward declarations ending in ';')
PROJECT_UA_CLASS_RE = re.compile(
    r"\bclass\s+(?:[A-Z0-9_]+_API\s+)?([UA][A-Z]\w*[a-z]\w*)\b\s*(?:final\s*)?(?::|\{)"
)

# Complete-type usage of a U*/A* class in a .cpp file
COMPLETE_TYPE_USE_RE = re.compile(
    r"\b(?:GetSubsystem|FindSubsystem|NewObject|CreateWidget|SpawnActor|SpawnActorDeferred"
    r"|Cast|CastChecked|FindComponentByClass|GetComponentByClass)\s*<\s*(?:const\s+)?([UA][A-Z]\w*[a-z]\w*)\s*>"
    r"|\b([UA][A-Z]\w*[a-z]\w*)\s*::\s*(?:StaticClass\b|[A-Za-z_]\w*\s*\()"
)

# Safe smart-pointer/class/callable wrappers that do not require UPROPERTY for GC liveness
SAFE_PTR_WRAPPER_RE = re.compile(
    r"\b(?:TWeakObjectPtr|TSoftObjectPtr|TSubclassOf|TLazyObjectPtr|TSoftClassPtr"
    r"|TFunction|TUniqueFunction|TFunctionRef|TDelegate|TMulticastDelegate|std::function)\s*<"
)
RAW_UA_PTR_RE = re.compile(r"\b[UA][A-Z]\w*[a-z]\w*\s*\*")
TOBJECT_PTR_RE = re.compile(r"\bTObjectPtr\s*<")
NON_FIELD_PREFIX_RE = re.compile(
    r"^(?:friend|typedef|using|static_assert|enum|class|struct|union|template"
    r"|static|constexpr|consteval|extern|inline|virtual)\b"
)
ELABORATED_PTR_FIELD_RE = re.compile(
    r"^(?:const\s+)?(?:class|struct)\s+[A-Za-z_]\w*(?:\s+const)?\s*\*"
)
MACRO_DECL_PREFIX_RE = re.compile(r"^(?:DECLARE_|SLATE_|UE_|BEGIN_|END_)")
ACCESS_SPEC_RE = re.compile(r"(?:public|private|protected)\s*:")
MEMBER_MACRO_RE = re.compile(r"(UPROPERTY|UFUNCTION|GENERATED_(?:UCLASS_|USTRUCT_)?BODY)\s*\(")
NESTED_TYPE_KW_RE = re.compile(r"(?:class|struct|enum|union|namespace)\b")

# UE-4: check() / checkf() condition side effects
CHECK_MACRO_RE = re.compile(r"(?<![.\w>])(checkf?)\s*\(")
MUTATION_OP_RE = re.compile(r"(?<![=!<>\[])=(?!=)|(?:<<|>>|[+\-*/%&|^])=|\+\+|--")

# UE-6: AddRaw(this, ...) & GEngine-> null guard
ADD_RAW_THIS_RE = re.compile(r"\bAddRaw\s*\(\s*this\b")
GENGINE_DEREF_RE = re.compile(r"\bGEngine\s*->")
GENGINE_GUARD_RE = re.compile(
    r"\bif\s*\([^;{}]*\bGEngine\b(?!\s*->)"
    r"|\bGEngine\s*(?:&&|!=|==|\?)"
    r"|!\s*GEngine\b"
    r"|\b(?:ensure|ensureMsgf|ensureAlways|ensureAlwaysMsgf|check|checkf)\s*\([^;{}]*\bGEngine\b(?!\s*->)"
)
UA_CLASS_NAME_RE = re.compile(r"^[UA][A-Z]")

FileCache = Dict[Path, Tuple[str, str, str]]


# ---------------------------------------------------------------------------
# Optional shared-context (`ctx`) duck-typed cache helpers
# ---------------------------------------------------------------------------

def _rel_posix(fp: Path, repo: Path) -> str:
    try:
        return fp.relative_to(repo).as_posix()
    except ValueError:
        return fp.as_posix()


# ---------------------------------------------------------------------------
# Low-level C++ parsing helpers
# ---------------------------------------------------------------------------

def _skip_balanced(text: str, start: int, open_ch: str, close_ch: str) -> int:
    """Return index immediately after the matching `close_ch` starting at `open_ch`, or len(text)."""
    n = len(text)
    if start >= n or text[start] != open_ch:
        return start
    depth = 0
    i = start
    while i < n:
        ch = text[i]
        if ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def _extract_includes(raw: str, cleaned: str) -> List[Tuple[int, str]]:
    """Return (1-based line_no, include_target) for active `#include` directives."""
    includes: List[Tuple[int, str]] = []
    raw_lines = raw.splitlines()
    for ln, cline in enumerate(cleaned.splitlines(), start=1):
        if "#" not in cline:
            continue
        if re.match(r"^[ \t]*#[ \t]*include\b", cline):
            src = raw_lines[ln - 1] if ln - 1 < len(raw_lines) else cline
            m = INCLUDE_DIRECTIVE_RE.match(src)
            if m:
                includes.append((ln, m.group(1)))
    return includes


def _extract_uht_blocks(cleaned: str) -> List[Tuple[str, str, int, int, int, str]]:
    """Extract (macro_kind, macro_args, macro_line, body_start, body_end, header_decl) for each UCLASS/USTRUCT."""
    blocks: List[Tuple[str, str, int, int, int, str]] = []
    pos = 0
    n = len(cleaned)
    while pos < n:
        m = UCLASS_OR_USTRUCT_RE.search(cleaned, pos)
        if not m:
            break
        kind = m.group(1)
        macro_line = line_of(cleaned, m.start())
        paren_open = m.end() - 1
        after_macro = _skip_balanced(cleaned, paren_open, "(", ")")
        macro_args = cleaned[paren_open + 1 : max(paren_open + 1, after_macro - 1)]
        dm = CLASS_DECL_AFTER_MACRO_RE.match(cleaned[after_macro:])
        if not dm:
            pos = after_macro
            continue
        open_brace = after_macro + dm.end() - 1
        close_after = _skip_balanced(cleaned, open_brace, "{", "}")
        body_start = open_brace + 1
        body_end = max(body_start, close_after - 1)
        header_decl = " ".join(dm.group(1).split())
        blocks.append((kind, macro_args, macro_line, body_start, body_end, header_decl))
        pos = close_after
    return blocks


def _strip_safe_wrappers(type_expr: str) -> str:
    """Remove `TWeakObjectPtr<...>`, `TSoftObjectPtr<...>`, `TSubclassOf<...>`, etc. from a type string."""
    out: List[str] = []
    i = 0
    n = len(type_expr)
    while i < n:
        m = SAFE_PTR_WRAPPER_RE.search(type_expr, i)
        if not m:
            out.append(type_expr[i:])
            break
        out.append(type_expr[i : m.start()])
        i = _skip_balanced(type_expr, m.end() - 1, "<", ">")
    return "".join(out)


def _strip_angle_brackets(text: str) -> str:
    """Remove balanced `<...>` template argument lists from a declaration string."""
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "<":
            end = _skip_balanced(text, i, "<", ">")
            if end < n or (end == n and text[-1] == ">"):
                out.append(" ")
                i = end
                continue
        out.append(text[i])
        i += 1
    return "".join(out)


def _is_unmanaged_uobject_field_stmt(stmt: str) -> bool:
    """Return True if a normalized C++ class-body statement is an unmanaged UObject*/AActor*/TObjectPtr field."""
    if not stmt or MACRO_DECL_PREFIX_RE.match(stmt):
        return False
    if NON_FIELD_PREFIX_RE.match(stmt) and not ELABORATED_PTR_FIELD_RE.match(stmt):
        return False
    decl_head = re.split(r"[={]", stmt, maxsplit=1)[0].strip()
    if not decl_head:
        return False
    no_templates = _strip_angle_brackets(decl_head)
    if "(" in no_templates:
        return False
    if re.search(r"\b(?:static|constexpr|consteval)\b", no_templates):
        return False
    stripped_safe = _strip_safe_wrappers(decl_head)
    return bool(TOBJECT_PTR_RE.search(stripped_safe) or RAW_UA_PTR_RE.search(stripped_safe))


def _scan_next_member_stmt(body: str, start: int) -> Tuple[int, int, bool]:
    """Advance from `start` over one class-body declaration or block. Returns `(stmt_end, next_i, is_block)`."""
    n = len(body)
    i = start
    paren_depth = 0
    saw_open_paren = False
    saw_nested_type = bool(NESTED_TYPE_KW_RE.match(body[i:])) and not bool(ELABORATED_PTR_FIELD_RE.match(body[i:]))

    while i < n:
        ch = body[i]
        if ch == "(":
            paren_depth += 1
            saw_open_paren = True
            i += 1
        elif ch == ")":
            paren_depth = max(0, paren_depth - 1)
            i += 1
        elif ch == ";" and paren_depth == 0:
            return i, i + 1, False
        elif ch == "{" and paren_depth == 0:
            close_after = _skip_balanced(body, i, "{", "}")
            if saw_open_paren or saw_nested_type:
                j = close_after
                while j < n and body[j].isspace():
                    j += 1
                next_i = j + 1 if j < n and body[j] == ";" else close_after
                return close_after, next_i, True
            i = close_after
        else:
            i += 1
    return n, n, False


def _find_unmanaged_uobject_fields(cleaned: str, body_start: int, body_end: int) -> List[Tuple[int, str]]:
    """Return (1-based line_no, declaration_snippet) for unmanaged UObject*/AActor*/TObjectPtr fields."""
    body = cleaned[body_start:body_end]
    body_no_pp = re.sub(r"(?m)^[ \t]*#.*$", lambda m: " " * len(m.group(0)), body)

    hits: List[Tuple[int, str]] = []
    n = len(body_no_pp)
    i = 0
    has_uproperty = False

    while i < n:
        while i < n and body_no_pp[i].isspace():
            i += 1
        if i >= n:
            break

        am = ACCESS_SPEC_RE.match(body_no_pp[i:])
        if am:
            has_uproperty = False
            i += am.end()
            continue

        rm = MEMBER_MACRO_RE.match(body_no_pp[i:])
        if rm:
            has_uproperty = rm.group(1) == "UPROPERTY"
            i = _skip_balanced(body_no_pp, i + rm.end() - 1, "(", ")")
            continue

        stmt_start = i
        stmt_end, i, is_block = _scan_next_member_stmt(body_no_pp, stmt_start)
        cur_uprop = has_uproperty
        has_uproperty = False
        if is_block or cur_uprop:
            continue

        stmt = " ".join(body_no_pp[stmt_start:stmt_end].split()).strip()
        if _is_unmanaged_uobject_field_stmt(stmt):
            hits.append((line_of(cleaned, body_start + stmt_start), stmt[:120]))

    return hits


def _find_unchecked_casts(cleaned: str) -> List[Tuple[int, str]]:
    """Find `Cast<...>(...)->` immediate dereferences, properly handling nested `<>` and `()`."""
    hits: List[Tuple[int, str]] = []
    n = len(cleaned)
    for m in re.finditer(r"\bCast\s*<", cleaned):
        idx = _skip_balanced(cleaned, m.end() - 1, "<", ">")
        while idx < n and cleaned[idx].isspace():
            idx += 1
        if idx >= n or cleaned[idx] != "(":
            continue
        idx = _skip_balanced(cleaned, idx, "(", ")")
        while idx < n and cleaned[idx].isspace():
            idx += 1
        if cleaned[idx : idx + 2] == "->":
            snippet = " ".join(cleaned[m.start() : idx + 2].split())
            hits.append((line_of(cleaned, m.start()), snippet[:100]))
    return hits


def _first_top_level_arg(expr: str) -> str:
    """Return the first comma-separated argument respecting nested `()`, `[]`, `{}`."""
    depth = 0
    for idx, ch in enumerate(expr):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            return expr[:idx]
    return expr


def _find_mutating_checks(cleaned: str) -> List[Tuple[int, str, str]]:
    """Find `check(...)` / `checkf(...)` calls whose condition mutates state."""
    hits: List[Tuple[int, str, str]] = []
    for m in CHECK_MACRO_RE.finditer(cleaned):
        macro = m.group(1)
        open_p = m.end() - 1
        close_after = _skip_balanced(cleaned, open_p, "(", ")")
        inner = cleaned[open_p + 1 : max(open_p + 1, close_after - 1)]
        cond = _first_top_level_arg(inner).strip()
        if cond and MUTATION_OP_RE.search(cond):
            hits.append((line_of(cleaned, m.start()), macro, " ".join(cond.split())[:100]))
    return hits


def _collect_cpp_files(
    repo: Path,
    base: Optional[str],
    head: Optional[str],
    paths: Optional[Sequence[str]],
    report: GateReport,
    ctx: object,
) -> List[Path]:
    if base or head:
        if not (base and head):
            report.add_blocked("Both --base and --head are required for git diff mode.")
            return []
        changed = _ctx_git_changed_files(repo, base, head, ctx)
        if changed is None:
            if not _ctx_is_git_repo(repo, ctx):
                report.add_blocked(f"Not a git repository: {repo}")
            elif not _ctx_rev_parse(repo, base, ctx) or not _ctx_rev_parse(repo, head, ctx):
                report.add_blocked(f"Invalid git revision(s): base={base}, head={head}")
            else:
                report.add_blocked(f"Failed to compute git diff {base}...{head}")
            return []
        return [repo / r for r in changed if (repo / r).is_file() and (repo / r).suffix.lower() in CPP_EXTS]

    if paths:
        return _ctx_iter_repo_files(repo, paths=paths, exts=CPP_EXTS, ctx=ctx)

    default_roots = [p for p in ("Source", "Plugins") if (repo / p).exists()]
    if not default_roots:
        return []
    return _ctx_iter_repo_files(repo, paths=default_roots, exts=CPP_EXTS, ctx=ctx)


def _build_project_header_index(
    repo: Path,
    ctx: object,
) -> Tuple[Dict[Tuple[str, str], str], Dict[str, str], Dict[str, Set[str]]]:
    """Index all Source/Plugins headers for UE-5 IWYU checks."""
    roots = [p for p in ("Source", "Plugins") if (repo / p).exists()]
    if not roots:
        return {}, {}, {}
    all_headers = _ctx_iter_repo_files(repo, paths=roots, exts=HEADER_EXTS, ctx=ctx)
    module_headers: Dict[Tuple[str, str], str] = {}
    class_to_header: Dict[str, str] = {}
    header_includes: Dict[str, Set[str]] = {}

    for h in all_headers:
        rel = _rel_posix(h, repo)
        if is_test_file(rel):
            continue
        mmod = SOURCE_MODULE_RE.search(rel)
        if mmod:
            module_headers[(mmod.group(1).lower(), h.stem)] = h.name
        raw = _ctx_read_text(h, ctx)
        cleaned = _ctx_strip_cpp(h, raw, ctx)
        incs = _extract_includes(raw, cleaned)
        header_includes[h.name] = {Path(target).name for _, target in incs}
        for cm in PROJECT_UA_CLASS_RE.finditer(cleaned):
            class_to_header[cm.group(1)] = h.name

    return module_headers, class_to_header, header_includes


# ---------------------------------------------------------------------------
# Per-check evaluators (UE-1 .. UE-7)
# ---------------------------------------------------------------------------

def _eval_ue1_header_hygiene(headers: Sequence[Path], file_cache: FileCache, report: GateReport) -> None:
    hits = 0
    for fp in headers:
        rel, raw, cleaned = file_cache[fp]
        if not HEADER_GUARD_RE.search(cleaned):
            hits += 1
            report.add_finding(
                "UE-1",
                "CRITICAL",
                f"{rel}:1",
                "Header is missing `#pragma once` (or `#ifndef` include guard).",
                "Add `#pragma once` at the top of the header.",
            )

        uht_matches = UHT_MACRO_RE.findall(cleaned)
        if not uht_matches:
            continue

        includes = _extract_includes(raw, cleaned)
        expected_gen = f"{fp.stem}.generated.h"
        gen_indices = [idx for idx, (_, inc) in enumerate(includes) if Path(inc).name == expected_gen]
        if not gen_indices:
            hits += 1
            report.add_finding(
                "UE-1",
                "CRITICAL",
                f"{rel}:1",
                f"Header uses UHT reflection macro(s) ({', '.join(sorted(set(uht_matches)))}) without `#include \"{expected_gen}\"`.",
                f"Add `#include \"{expected_gen}\"` as the final `#include` directive in `{fp.name}`.",
            )
        elif gen_indices[-1] != len(includes) - 1:
            gen_ln = includes[gen_indices[-1]][0]
            last_ln, last_inc = includes[-1]
            hits += 1
            report.add_finding(
                "UE-1",
                "CRITICAL",
                f"{rel}:{gen_ln}",
                f"`#include \"{expected_gen}\"` must be the last `#include` in the header (found `{last_inc}` after it at line {last_ln}).",
                f"Move `#include \"{expected_gen}\"` below all other `#include` directives so UnrealHeaderTool compiles cleanly.",
            )

        for kind, _args, macro_ln, b_start, b_end, _decl in _extract_uht_blocks(cleaned):
            if not GENERATED_BODY_RE.search(cleaned[b_start:b_end]):
                hits += 1
                report.add_finding(
                    "UE-1",
                    "CRITICAL",
                    f"{rel}:{macro_ln}",
                    f"`{kind}` body is missing `GENERATED_BODY()` (or `GENERATED_{kind}_BODY()`).",
                    "Add `GENERATED_BODY()` as the first line inside the class/struct body.",
                )

    report.add_check(
        "UE-1",
        "UHT .generated.h include ordering, header guards, and GENERATED_BODY()",
        "SKIP" if not headers else ("PASS" if hits == 0 else "FAIL"),
        f"Checked {len(headers)} header(s); {hits} violation(s)",
    )


def _eval_ue2_uobject_gc(prod_headers: Sequence[Path], file_cache: FileCache, report: GateReport) -> None:
    ue2_headers = [f for f in prod_headers if not is_core_file(file_cache[f][0])]
    hits = 0
    for fp in ue2_headers:
        rel, _raw, cleaned = file_cache[fp]
        for _kind, _args, _macro_ln, b_start, b_end, _decl in _extract_uht_blocks(cleaned):
            for ln, snippet in _find_unmanaged_uobject_fields(cleaned, b_start, b_end):
                hits += 1
                report.add_finding(
                    "UE-2",
                    "CRITICAL",
                    f"{rel}:{ln}",
                    f"Unmanaged UObject/AActor pointer member without `UPROPERTY()` risks dangling pointer after GC: `{snippet}`.",
                    "Annotate the member with `UPROPERTY()` (or `UPROPERTY(Transient)`), or switch non-owning references to `TWeakObjectPtr<T>`.",
                )

    report.add_check(
        "UE-2",
        "No unmanaged UObject*/AActor*/TObjectPtr fields in UCLASS/USTRUCT",
        "SKIP" if not ue2_headers else ("PASS" if hits == 0 else "FAIL"),
        f"Checked {len(ue2_headers)} non-Core header(s); {hits} GC hazard(s)",
    )


def _eval_ue3_unchecked_cast(prod_files: Sequence[Path], file_cache: FileCache, report: GateReport) -> None:
    hits = 0
    for fp in prod_files:
        rel, _raw, cleaned = file_cache[fp]
        for ln, snippet in _find_unchecked_casts(cleaned):
            hits += 1
            report.add_finding(
                "UE-3",
                "HIGH",
                f"{rel}:{ln}",
                f"Unchecked immediate dereference on `Cast<T>` result (`{snippet}`): `Cast<T>` returns `nullptr` on type mismatch.",
                "Assign the `Cast<T>(...)` result and null-check it before dereferencing, or use `CastChecked<T>` when the type is guaranteed.",
            )

    report.add_check(
        "UE-3",
        "No unchecked Cast<T>(...)-> immediate dereferences",
        "SKIP" if not prod_files else ("PASS" if hits == 0 else "FAIL"),
        f"Checked {len(prod_files)} non-test C++ file(s); {hits} violation(s)",
    )


def _eval_ue4_mutating_checks(prod_files: Sequence[Path], file_cache: FileCache, report: GateReport) -> None:
    hits = 0
    for fp in prod_files:
        rel, _raw, cleaned = file_cache[fp]
        for ln, macro, cond in _find_mutating_checks(cleaned):
            hits += 1
            report.add_finding(
                "UE-4",
                "HIGH",
                f"{rel}:{ln}",
                f"`{macro}(...)` condition contains a mutating expression (`{cond}`) which is stripped in Shipping builds (`bUseChecksInShipping = false`).",
                "Evaluate the mutating expression before `check()`/`checkf()`, or use `verify()`/`verifyf()` if the side effect must run in Shipping.",
            )

    report.add_check(
        "UE-4",
        "No mutating side effects inside check()/checkf()",
        "SKIP" if not prod_files else ("PASS" if hits == 0 else "FAIL"),
        f"Checked {len(prod_files)} non-test C++ file(s); {hits} violation(s)",
    )


def _eval_ue5_iwyu(
    repo: Path,
    cpps: Sequence[Path],
    prod_cpps: Sequence[Path],
    file_cache: FileCache,
    report: GateReport,
    ctx: object,
) -> None:
    hits = 0
    if cpps:
        module_headers, class_to_header, header_includes = _build_project_header_index(repo, ctx)
        missing_own: Set[Path] = set()

        for fp in cpps:
            rel, raw, cleaned = file_cache[fp]
            mmod = SOURCE_MODULE_RE.search(rel)
            if not mmod:
                continue
            expected_hdr = module_headers.get((mmod.group(1).lower(), fp.stem))
            if not expected_hdr:
                continue
            includes = _extract_includes(raw, cleaned)
            if not includes or Path(includes[0][1]).name != expected_hdr:
                hits += 1
                missing_own.add(fp)
                actual = includes[0][1] if includes else "(none)"
                report.add_finding(
                    "UE-5",
                    "HIGH",
                    f"{rel}:{includes[0][0] if includes else 1}",
                    f"IWYU violation: matching header `{expected_hdr}` must be the first `#include` in `{fp.name}` (found `{actual}`).",
                    f"Move `#include \".../{expected_hdr}\"` to be the first `#include` directive in `{fp.name}`.",
                )

        for fp in prod_cpps:
            rel, raw, cleaned = file_cache[fp]
            direct_inc_names = {Path(target).name for _, target in _extract_includes(raw, cleaned)}
            own_h = f"{fp.stem}.h"
            avail = set(direct_inc_names)
            if own_h in direct_inc_names and own_h in header_includes:
                avail |= header_includes[own_h]

            flagged: Set[str] = set()
            for cm in COMPLETE_TYPE_USE_RE.finditer(cleaned):
                cls = cm.group(1) or cm.group(2)
                if not cls or cls in flagged:
                    continue
                needed_hdr = class_to_header.get(cls)
                if not needed_hdr or needed_hdr in avail or (needed_hdr == own_h and fp in missing_own):
                    continue
                flagged.add(cls)
                hits += 1
                report.add_finding(
                    "UE-5",
                    "HIGH",
                    f"{rel}:{line_of(cleaned, cm.start())}",
                    f"IWYU violation: `{cls}` requires a complete type (`{needed_hdr}`), which is not included in `{fp.name}` or its matching header.",
                    f"Add `#include` for `{needed_hdr}` in `{fp.name}` so non-unity builds succeed.",
                )

    report.add_check(
        "UE-5",
        "IWYU / non-unity header inclusion hygiene",
        "SKIP" if not cpps else ("PASS" if hits == 0 else "FAIL"),
        f"Checked {len(cpps)} .cpp file(s); {hits} violation(s)",
    )


def _eval_ue6_runtime_hazards(
    game_prod_files: Sequence[Path],
    file_cache: FileCache,
    report: GateReport,
    ctx: object,
) -> None:
    hits = 0
    for fp in game_prod_files:
        rel, raw, cleaned = file_cache[fp]
        methods = _ctx_extract_methods(fp, raw, ctx)
        uclass_ranges: List[Tuple[int, int]] = []
        if fp.suffix.lower() in HEADER_EXTS:
            for kind, _args, _mln, b_start, b_end, decl in _extract_uht_blocks(cleaned):
                if kind == "UCLASS" and re.search(r"\b[UA][A-Z]\w*", decl):
                    uclass_ranges.append((line_of(cleaned, b_start), line_of(cleaned, b_end)))

        for meth in methods:
            body_base_line = meth.body_start_line or meth.start_line
            is_uobject_method = (
                ("::" in meth.qualified_name and bool(UA_CLASS_NAME_RE.match(meth.qualified_name.split("::")[-2])))
                or any(a <= meth.start_line <= b for a, b in uclass_ranges)
            )
            if is_uobject_method:
                for am in ADD_RAW_THIS_RE.finditer(meth.body):
                    hits += 1
                    ln = body_base_line + meth.body[: am.start()].count("\n")
                    report.add_finding(
                        "UE-6",
                        "HIGH",
                        f"{rel}:{ln}",
                        f"`AddRaw(this, ...)` inside `UObject`/`AActor` method `{meth.qualified_name}` risks dangling-pointer callback after GC/destruction.",
                        "Use `AddUObject(this, ...)` or `AddWeakLambda(this, ...)` so the delegate auto-unregisters if the UObject is destroyed.",
                    )

            dm = GENGINE_DEREF_RE.search(meth.body)
            if dm and not GENGINE_GUARD_RE.search(meth.body[: dm.start()]):
                hits += 1
                ln = body_base_line + meth.body[: dm.start()].count("\n")
                report.add_finding(
                    "UE-6",
                    "HIGH",
                    f"{rel}:{ln}",
                    f"Unguarded `GEngine->` dereference in `{meth.qualified_name}` without checking `GEngine` first.",
                    "Guard with `if (GEngine)` / `if (!GEngine) { return; }` / `ensure(GEngine)` before dereferencing `GEngine->`.",
                )

    report.add_check(
        "UE-6",
        "Runtime GEngine-> null guards and UObject AddRaw(this) lifecycle safety",
        "SKIP" if not game_prod_files else ("PASS" if hits == 0 else "FAIL"),
        f"Checked {len(game_prod_files)} MurimGame file(s); {hits} hazard(s)",
    )


def _eval_ue7_public_api(prod_headers: Sequence[Path], file_cache: FileCache, report: GateReport) -> None:
    public_headers = [f for f in prod_headers if PUBLIC_MODULE_RE.search(file_cache[f][0])]
    med = 0
    for fp in public_headers:
        rel, _raw, cleaned = file_cache[fp]
        mmod = PUBLIC_MODULE_RE.search(rel)
        if not mmod:
            continue
        expected_api = f"{mmod.group(1).upper()}_API"
        for kind, macro_args, macro_ln, _b_start, _b_end, decl in _extract_uht_blocks(cleaned):
            if kind == "UCLASS" and expected_api not in decl and "MinimalAPI" not in macro_args:
                med += 1
                report.add_finding(
                    "UE-7",
                    "MEDIUM",
                    f"{rel}:{macro_ln}",
                    f"Public `UCLASS` declaration (`{decl[:80]}`) is missing module export macro `{expected_api}`.",
                    f"Add `{expected_api}` (or `UCLASS(MinimalAPI)`) so cross-module linking resolves symbols cleanly.",
                )

    report.add_check(
        "UE-7",
        "Public UCLASS module export macro (<MODULE>_API)",
        "SKIP" if not public_headers else "PASS",
        f"Checked {len(public_headers)} public header(s); medium={med}",
    )


# ---------------------------------------------------------------------------
# Main Gate Entrypoint
# ---------------------------------------------------------------------------

def run_ue5_cpp_safety_gate(
    repo: Path,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    decisions_path: Optional[Path] = None,
    ctx: object = None,
) -> GateReport:
    target_desc = f"{base}...{head}" if base and head else (", ".join(paths) if paths else str(repo))
    report = GateReport(
        gate="UE5 C++ Safety & Hygiene",
        target=target_desc,
        _finding_prefix="UE",
    )

    waivers = ctx_load_waivers(repo, decisions_path, ctx)

    files = _collect_cpp_files(repo, base, head, paths, report, ctx)
    if report.blocked_reasons:
        report.add_check("UE-1", "UHT .generated.h, include guards, and GENERATED_BODY()", "BLOCKED", "; ".join(report.blocked_reasons))
        return report

    file_cache: FileCache = {}
    for fp in files:
        raw = _ctx_read_text(fp, ctx)
        file_cache[fp] = (_rel_posix(fp, repo), raw, _ctx_strip_cpp(fp, raw, ctx))

    headers = [f for f in files if f.suffix.lower() in HEADER_EXTS]
    cpps = [f for f in files if f.suffix.lower() in IMPL_EXTS]
    prod_files = [f for f in files if not is_test_file(file_cache[f][0])]
    prod_headers = [f for f in headers if not is_test_file(file_cache[f][0])]
    prod_cpps = [f for f in cpps if not is_test_file(file_cache[f][0])]
    game_prod_files = [f for f in prod_files if is_game_file(file_cache[f][0])]

    _eval_ue1_header_hygiene(headers, file_cache, report)
    _eval_ue2_uobject_gc(prod_headers, file_cache, report)
    _eval_ue3_unchecked_cast(prod_files, file_cache, report)
    _eval_ue4_mutating_checks(prod_files, file_cache, report)
    _eval_ue5_iwyu(repo, cpps, prod_cpps, file_cache, report, ctx)
    _eval_ue6_runtime_hazards(game_prod_files, file_cache, report, ctx)
    _eval_ue7_public_api(prod_headers, file_cache, report)

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    return run_standard_gate_cli(
        "Deterministic UE5 C++ Safety & Hygiene Gate",
        run_ue5_cpp_safety_gate,
        argv,
    )


if __name__ == "__main__":
    sys.exit(main())
