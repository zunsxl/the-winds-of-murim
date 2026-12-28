"""Deterministic Requirements & Architecture Gate (RA-1 .. RA-9; RA-10 retired under DEC-171)."""

from __future__ import annotations

import argparse
import fnmatch
import itertools
import json
import posixpath
import re
import sys
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Set, Tuple

from .common import (
    GateReport,
    MarkdownTable,
    Section,
    TableRow,
    clean_md_id,
    expand_prefixed_ids,
    extract_markdown_links,
    find_section,
    git_commit_exists,
    is_git_repo,
    load_waivers,
    parse_sections,
    parse_tables,
    strip_fenced_code_blocks,
)

SHA_RE = re.compile(r"\b([0-9a-f]{7,40})\b", re.IGNORECASE)
PLACEHOLDER_RE = re.compile(r"\b(?:TBD|TODO|FIXME|TBA|WIP)\b|\?\?\?")
VERSION_FILE_RE = re.compile(
    r"v(\d+\.\d+\.\d+)(-proto)?(?:-technical(?:-spec)?)?\.md$",
    re.IGNORECASE,
)
# Unreal Engine 5: Config/DefaultGame.ini [/Script/EngineSettings.GeneralProjectSettings] ProjectVersion=X.Y.Z
PROJECT_VERSION_RE = re.compile(r"ProjectVersion[^0-9]*(\d+\.\d+\.\d+)", re.IGNORECASE)
CHECK_PREFIXES = ("T-CORE", "T-ENG", "T-ART", "T-BLD", "T-TOOL", "T-BAL", "LINT-ART", "PT")
REQ_PREFIXES = ("F", "CE", "CP", "CD", "EC", "RC", "AC")


def _extract_product_requirements(product_text: str) -> Tuple[Set[str], Set[str]]:
    """Return (requirement_ids, art_ids) from the product spec."""
    sections = parse_sections(product_text)
    reqs: Set[str] = set()
    arts: Set[str] = set()

    for sec in sections:
        if re.search(r"^(?:features|controls|developer|(?:player-visible\s+)?edge\s+cases|acceptance\s+criteria|release\s+acceptance)", sec.title, re.IGNORECASE):
            reqs.update(re.findall(r"\bAC-[A-Z0-9-]*\d\b", sec.body))
            for tbl in parse_tables(sec.body, start_line_offset=sec.start_line + 1):
                if tbl.headers and tbl.headers[0].strip().lower() == "id":
                    for row in tbl.rows:
                        cid = clean_md_id(row.cells[0])
                        if re.fullmatch(r"(?:F|CE|CP|CD|EC|AC|RC)-[A-Z0-9-]+", cid):
                            reqs.add(cid)

    rel_sec = find_section(sections, r"^(?:release\s+acceptance|acceptance\s+criteria)\b")
    if rel_sec:
        for line in rel_sec.body.splitlines():
            m = re.match(r"^\s*(\d+)\.\s+\S", line)
            if m:
                reqs.add(f"RC-{m.group(1)}")

    art_sec = find_section(sections, r"^art\s+(?:requirements|inventory)\b")
    if art_sec:
        for tbl in parse_tables(art_sec.body, start_line_offset=art_sec.start_line + 1):
            if tbl.headers and tbl.headers[0].strip().lower() == "id":
                for row in tbl.rows:
                    cid = clean_md_id(row.cells[0])
                    if re.fullmatch(r"ART-\d{3}", cid):
                        arts.add(cid)

    return reqs, arts


def _expand_all_checks(text: str) -> Set[str]:
    checks: Set[str] = set()
    for pref in CHECK_PREFIXES:
        checks |= expand_prefixed_ids(text, pref)
    return checks


def _expand_all_reqs(text: str) -> Set[str]:
    reqs: Set[str] = set()
    for pref in REQ_PREFIXES:
        reqs |= expand_prefixed_ids(text, pref)
    # Also catch custom AC-XXX-N style IDs
    for m in re.finditer(r"\b(AC-[A-Z0-9]+-\d+)\b", text):
        reqs.add(m.group(1))
    return reqs


FILE_RANGE_RE = re.compile(r"`([^`]*?)(\d+)([^`/]*)`\s*[–\-]\s*`([^`]*?)(\d+)([^`/]*)`")


def _normalize_path_pattern(raw: str) -> str:
    cleaned = raw.strip().strip("`'\"").replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    if not cleaned:
        return ""
    if cleaned.endswith("/") and len(cleaned) > 1:
        return posixpath.normpath(cleaned) + "/"
    return posixpath.normpath(cleaned)


def _expand_braces(pattern: str) -> List[str]:
    open_idx = pattern.find("{")
    close_idx = pattern.find("}", open_idx + 1) if open_idx != -1 else -1
    if open_idx == -1 or close_idx == -1:
        return [pattern]
    prefix = pattern[:open_idx]
    suffix = pattern[close_idx + 1 :]
    options = [opt.strip() for opt in pattern[open_idx + 1 : close_idx].split(",") if opt.strip()]
    expanded: List[str] = []
    for opt in options:
        expanded.extend(_expand_braces(f"{prefix}{opt}{suffix}"))
    return expanded


def _looks_like_repo_path(token: str) -> bool:
    cleaned = token.strip()
    if not cleaned or " " in cleaned or cleaned.lower() in ("none", "n/a"):
        return False
    if cleaned in ("VERSION", "TheWindsOfMurim.uproject", ".clang-format", ".gitignore"):
        return True
    return "/" in cleaned or "." in cleaned


def _extract_paths_from_clause(clause: str) -> Set[str]:
    found: Set[str] = set()
    cleaned_clause = clause
    for m in FILE_RANGE_RE.finditer(clause):
        pref_a, start_s, suf_a = m.group(1), m.group(2), m.group(3)
        pref_b, end_s, suf_b = m.group(4), m.group(5), m.group(6)
        if pref_a == pref_b and suf_a == suf_b and int(end_s) >= int(start_s) and (int(end_s) - int(start_s)) <= 100:
            width = len(start_s)
            for num in range(int(start_s), int(end_s) + 1):
                found.add(_normalize_path_pattern(f"{pref_a}{num:0{width}d}{suf_a}"))
            cleaned_clause = cleaned_clause.replace(m.group(0), " ")
    for tok in re.findall(r"`([^`]+)`", cleaned_clause):
        if _looks_like_repo_path(tok):
            for exp in _expand_braces(tok):
                norm = _normalize_path_pattern(exp)
                if norm:
                    found.add(norm)
    return found


def _extract_inline_ticket_paths(scope_cell: str) -> Set[str]:
    """Extract expanded paths from inline **Owns:** and **Shared edits:** clauses."""
    owns_m = re.search(r"\*\*Owns:\*\*\s*(.+?)(?:\.\s*\*\*Shared edits:\*\*|\*\*Shared edits:\*\*|$)", scope_cell, re.S)
    shared_m = re.search(r"\*\*Shared edits:\*\*\s*(.+?)(?:\.\s*$|$)", scope_cell, re.S)
    paths: Set[str] = set()
    if owns_m:
        paths |= _extract_paths_from_clause(owns_m.group(1))
    if shared_m:
        paths |= _extract_paths_from_clause(shared_m.group(1))
    return paths


def _extract_owned_paths_by_ticket(notes: str, tickets: List[str]) -> Dict[str, Set[str]]:
    """Extract backtick-quoted path segments associated with each ticket in an Execution plan note."""
    result: Dict[str, Set[str]] = {t: set() for t in tickets}
    # Split on semicolons or ticket mentions
    for t in tickets:
        # Find substring starting at this ticket up to the next ticket mention or end
        pat = re.compile(rf"\b{re.escape(t)}\b([^;]*)", re.IGNORECASE)
        for m in pat.finditer(notes):
            result[t] |= _extract_paths_from_clause(m.group(1))
    return result


def _has_glob(pattern: str) -> bool:
    return any(ch in pattern for ch in ("*", "?", "["))


def _matches_pattern(rel_path: str, pattern: str) -> bool:
    path = _normalize_path_pattern(rel_path).rstrip("/")
    pat = _normalize_path_pattern(pattern)
    if not path or not pat:
        return False
    if pat.endswith("/"):
        return path == pat[:-1] or path.startswith(pat)
    if _has_glob(pat):
        if fnmatch.fnmatch(path, pat):
            return True
        if pat.endswith("/**") and (path == pat[:-3] or path.startswith(pat[:-2])):
            return True
        return False
    return path == pat or path.startswith(pat + "/")


def _literal_prefix(pattern: str) -> str:
    cut = len(pattern)
    for ch in ("*", "?", "["):
        idx = pattern.find(ch)
        if idx != -1 and idx < cut:
            cut = idx
    if cut < len(pattern):
        return pattern[:cut]
    return pattern.rstrip("/") + "/"


def _literal_suffix(pattern: str) -> str:
    if not _has_glob(pattern) or pattern.endswith(("/", "/**", "/*")):
        return ""
    last_wild = max(pattern.rfind("*"), pattern.rfind("?"), pattern.rfind("]"))
    if last_wild == -1 or last_wild + 1 >= len(pattern):
        return ""
    return pattern[last_wild + 1 :]


def _paths_overlap(p1: str, p2: str) -> bool:
    a = _normalize_path_pattern(p1)
    b = _normalize_path_pattern(p2)
    if not a or not b:
        return False
    if a == b:
        return True
    if _matches_pattern(a.rstrip("/"), b) or _matches_pattern(b.rstrip("/"), a):
        return True
    if _has_glob(a) or _has_glob(b):
        lit_a = _literal_prefix(a)
        lit_b = _literal_prefix(b)
        if lit_a and lit_b and not (lit_a.startswith(lit_b) or lit_b.startswith(lit_a)):
            return False
        suf_a = _literal_suffix(a)
        suf_b = _literal_suffix(b)
        if suf_a and suf_b and not (suf_a.endswith(suf_b) or suf_b.endswith(suf_a)):
            return False
        if not a.endswith("/") and not b.endswith("/"):
            ext_a = Path(a).suffix.lower() if not _has_glob(Path(a).suffix) else ""
            ext_b = Path(b).suffix.lower() if not _has_glob(Path(b).suffix) else ""
            if ext_a and ext_b and ext_a != ext_b:
                return False
        return True
    return False


def _compute_transitive_ancestors(defined_tickets: Dict[str, Tuple[int, Set[str], Set[str], Set[str]]]) -> Dict[str, Set[str]]:
    memo: Dict[str, Set[str]] = {}

    def _collect(tid: str, visiting: Set[str]) -> Set[str]:
        if tid in memo:
            return memo[tid]
        anc: Set[str] = set()
        for dep in defined_tickets[tid][1]:
            if dep in defined_tickets and dep not in visiting:
                anc.add(dep)
                anc |= _collect(dep, visiting | {dep})
        memo[tid] = anc
        return anc

    for tid in defined_tickets:
        _collect(tid, {tid})
    return memo


# ticket ID -> (line, tickets it depends on, product requirements, checks)
_Tickets = Dict[str, Tuple[int, Set[str], Set[str], Set[str]]]


@dataclass
class _TechSpec:
    path: Path
    text: str
    sections: List[Section]
    all_slugs: Set[str]
    non_code_lines: List[Tuple[int, str]]


def _read_tech_spec(path: Path) -> _TechSpec:
    text = path.read_text(encoding="utf-8", errors="replace")
    sections = parse_sections(text)
    return _TechSpec(path, text, sections, {s.slug for s in sections}, strip_fenced_code_blocks(text))


def _column(row: TableRow, *words: str) -> str:
    """The first cell whose column name contains one of the words."""
    return next((cell for name, cell in row.by_header.items() if any(word in name for word in words)), "")


def _companion_product_spec(tech_spec: Path) -> Optional[Path]:
    """The product spec that is named after the same version and lies in the same folder."""
    vm = VERSION_FILE_RE.search(tech_spec.name)
    if not vm:
        return None
    ver, proto = vm.group(1), vm.group(2) or ""
    names = [f"v{ver}{proto}.md", f"v{ver}{proto}-spec.md", *([f"v{ver}.md"] if proto else [])]
    return next((tech_spec.parent / name for name in names if (tech_spec.parent / name).is_file()), None)


def _linked_product_spec(spec: _TechSpec) -> Optional[Path]:
    """The first other Markdown file that the header links to."""
    for _, _, _, target in extract_markdown_links(spec.text[:2000]):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        rel_part = target.split("#", 1)[0]
        if rel_part.lower().endswith(".md"):
            linked = (spec.path.parent / rel_part).resolve()
            if linked.is_file() and linked != spec.path.resolve():
                return linked
    return None


def _find_product_spec(spec: _TechSpec) -> Optional[Path]:
    """The sibling `vX.Y.Z.md` of a `-technical-spec.md`, the file its header links to, or a legacy unified spec itself."""
    if re.search(r"-technical(?:-spec)?\.md$", spec.path.name, re.IGNORECASE):
        return _companion_product_spec(spec.path) or _linked_product_spec(spec)
    if find_section(spec.sections, r"^features\b", r"^art\s+(?:requirements|inventory)\b") is not None:
        return spec.path
    return None


def _check_header(spec: _TechSpec, report: GateReport, product_arts: Set[str]) -> None:
    """RA-1: Required header metadata & core sections."""
    ra1_missing: List[str] = []
    if not re.search(r"implementation\s+baseline", spec.text, re.IGNORECASE):
        ra1_missing.append("Implementation baseline")
        report.add_finding(
            "RA-1",
            "HIGH",
            f"{spec.path.name}:1",
            "Technical spec header is missing `Implementation baseline` commit SHA.",
            "Record the implementation baseline commit SHA in the spec header.",
        )

    required_sections = [
        ("Overview", (r"\boverview\b", r"\bquantitative\s+design\b", r"\bsystems?\s+architecture\b")),
        ("Implementation tickets", (r"\bimplementation\s+tickets\b", r"\btickets\b")),
        ("Test plan", (r"\btest\s+plan\b", r"\btest\s*(?:&|and)\s*pipeline\s+verification\b")),
        ("Version", (r"\bversion\b",)),
        ("Risks and technical decisions", (r"\brisks\b",)),
    ]
    if product_arts:
        required_sections.insert(1, ("Art delivery contracts", (r"\bart\s+delivery\s+contracts?\b", r"\basset\s+pipeline\b")))

    for label, pats in required_sections:
        sec = find_section(spec.sections, *pats)
        if sec is None or not sec.body.strip():
            ra1_missing.append(label)
            report.add_finding(
                "RA-1",
                "HIGH",
                spec.path.name,
                f"Required technical spec section `{label}` is missing or empty.",
                f"Add a populated `{label}` section.",
            )

    report.add_check(
        "RA-1",
        "Required header metadata and core technical spec sections present",
        "PASS" if not ra1_missing else "FAIL",
        "All required sections present" if not ra1_missing else f"Missing: {', '.join(ra1_missing)}",
    )


def _check_baseline(spec: _TechSpec, report: GateReport, repo: Path, check_git: bool) -> None:
    """RA-2: Implementation baseline commit exists in git."""
    baseline_line = ""
    baseline_line_no = 1
    for ln, line in spec.non_code_lines:
        if re.search(r"implementation\s+baseline", line, re.IGNORECASE):
            baseline_line = line
            baseline_line_no = ln
            break
    sha_match = SHA_RE.search(baseline_line) if baseline_line else None
    if not sha_match:
        report.add_finding(
            "RA-2",
            "HIGH",
            f"{spec.path.name}:{baseline_line_no}",
            "Could not parse a git commit SHA from the `Implementation baseline` line.",
            "Specify the exact 7–40 character git commit SHA in `Implementation baseline`.",
        )
        report.add_check("RA-2", "Baseline commit SHA valid in repository", "FAIL", "No commit SHA found")
    elif not check_git or not is_git_repo(repo):
        report.add_check("RA-2", "Baseline commit SHA valid in repository", "SKIP", f"Git verification skipped (SHA `{sha_match.group(1)}`)")
    else:
        sha = sha_match.group(1)
        if git_commit_exists(repo, sha):
            report.add_check("RA-2", "Baseline commit SHA valid in repository", "PASS", f"Commit `{sha}` verified")
        else:
            report.add_finding(
                "RA-2",
                "HIGH",
                f"{spec.path.name}:{baseline_line_no}",
                f"Baseline commit `{sha}` does not exist in repository `{repo}`.",
                "Update `Implementation baseline` to an existing commit SHA in git history.",
            )
            report.add_check("RA-2", "Baseline commit SHA valid in repository", "FAIL", f"Commit `{sha}` not found")


def _read_tickets(
    spec: _TechSpec, report: GateReport, table: Optional[MarkdownTable]
) -> Tuple[_Tickets, Dict[str, Set[str]], bool]:
    """RA-4: the tickets, the paths each one names in its scope, and whether a row is wrong."""
    defined_tickets: _Tickets = {}
    inline_ticket_paths: Dict[str, Set[str]] = {}
    ra4_fail = False
    if table is None:
        report.add_finding(
            "RA-4",
            "HIGH",
            spec.path.name,
            "No `Implementation tickets` table with an `ID` column found.",
            "Add an `Implementation tickets` table listing all `ARCH-NNN` tickets.",
        )
        return defined_tickets, inline_ticket_paths, True
    for row in table.rows:
        tid = clean_md_id(row.cells[0])
        if not re.fullmatch(r"ARCH-\d{3}", tid):
            ra4_fail = True
            report.add_finding(
                "RA-4",
                "HIGH",
                f"{spec.path.name}:{row.line_no}",
                f"Invalid ticket ID `{tid}` (expected `ARCH-NNN`).",
                "Use stable `ARCH-001`, `ARCH-002`, ... ticket IDs.",
            )
            continue
        if tid in defined_tickets:
            ra4_fail = True
            report.add_finding(
                "RA-4",
                "HIGH",
                f"{spec.path.name}:{row.line_no}",
                f"Duplicate ticket ID `{tid}`.",
                "Ensure every implementation ticket has a unique ID.",
            )
            continue
        dep_cell = _column(row, "depend")
        ac_cell = next((v for k, v in row.by_header.items() if k.strip().lower() in ("ac", "acs", "acceptance criteria", "product ac")), "")
        chk_cell = _column(row, "check", "verif")
        scope_cell = _column(row, "scope", "contract")
        if not scope_cell.strip():
            ra4_fail = True
            report.add_finding(
                "RA-4",
                "HIGH",
                f"{spec.path.name}:{row.line_no}",
                f"Ticket `{tid}` has an empty Scope/Contract cell.",
                "Link the ticket to exact spec sections, interfaces, and files.",
            )
        deps = expand_prefixed_ids(dep_cell, "ARCH")
        acs = _expand_all_reqs(ac_cell)
        chks = _expand_all_checks(chk_cell)
        defined_tickets[tid] = (row.line_no, deps, acs, chks)
        inline_ticket_paths[tid] = _extract_inline_ticket_paths(scope_cell)
    return defined_tickets, inline_ticket_paths, ra4_fail


def _has_bad_dependency(spec: _TechSpec, report: GateReport, defined_tickets: _Tickets) -> bool:
    """RA-4: every ticket depends on other tickets that exist."""
    ra4_fail = False
    for tid, (ln, deps, _, _) in defined_tickets.items():
        for dep in sorted(deps):
            if dep == tid:
                ra4_fail = True
                report.add_finding(
                    "RA-4",
                    "HIGH",
                    f"{spec.path.name}:{ln}",
                    f"Ticket `{tid}` depends on itself.",
                    "Remove the self-dependency.",
                )
            elif dep not in defined_tickets:
                ra4_fail = True
                report.add_finding(
                    "RA-4",
                    "HIGH",
                    f"{spec.path.name}:{ln}",
                    f"Ticket `{tid}` depends on undefined ticket `{dep}`.",
                    "Define the prerequisite ticket or fix the dependency ID.",
                )
    return ra4_fail


def _has_cycle(spec: _TechSpec, report: GateReport, defined_tickets: _Tickets) -> bool:
    """RA-4: the tickets form a DAG (Kahn's algorithm)."""
    in_deg: Dict[str, int] = {t: 0 for t in defined_tickets}
    adj: Dict[str, List[str]] = {t: [] for t in defined_tickets}
    for tid, (_, deps, _, _) in defined_tickets.items():
        for dep in deps:
            if dep in defined_tickets and dep != tid:
                adj[dep].append(tid)
                in_deg[tid] += 1
    q = deque(sorted(t for t, d in in_deg.items() if d == 0))
    visited = 0
    while q:
        cur = q.popleft()
        visited += 1
        for nxt in sorted(adj[cur]):
            in_deg[nxt] -= 1
            if in_deg[nxt] == 0:
                q.append(nxt)
    if visited < len(defined_tickets):
        cyclic = sorted(t for t, d in in_deg.items() if d > 0)
        report.add_finding(
            "RA-4",
            "HIGH",
            spec.path.name,
            f"Ticket dependency graph contains a cycle involving: {', '.join(cyclic)}.",
            "Break the cycle so tickets form a DAG.",
        )
        return True
    return False


def _check_tickets(
    spec: _TechSpec, report: GateReport, table: Optional[MarkdownTable]
) -> Tuple[_Tickets, Dict[str, Set[str]]]:
    """RA-4: the ticket table and its dependency graph."""
    defined_tickets, inline_ticket_paths, ra4_fail = _read_tickets(spec, report, table)
    ra4_fail |= _has_bad_dependency(spec, report, defined_tickets)
    ra4_fail |= _has_cycle(spec, report, defined_tickets)
    report.add_check(
        "RA-4",
        "Ticket schema valid and dependency graph acyclic",
        "PASS" if not ra4_fail else "FAIL",
        f"{len(defined_tickets)} ticket(s) validated" if not ra4_fail else "Ticket schema/DAG error(s)",
    )
    return defined_tickets, inline_ticket_paths


def _overlapping_paths(bounds: Dict[str, Set[str]], ta: str, tb: str) -> Iterator[Tuple[str, str]]:
    for pa in sorted(bounds.get(ta, set())):
        for pb in sorted(bounds.get(tb, set())):
            if _paths_overlap(pa, pb):
                yield pa, pb


def _read_plan(
    spec: _TechSpec, report: GateReport, plan: MarkdownTable, bounds: Dict[str, Set[str]]
) -> Tuple[Dict[str, int], Set[Tuple[str, str]]]:
    """RA-5: each ticket's group, and the pairs that the plan runs side by side on the same paths.

    Adds the paths that a plan note assigns to a ticket which names none itself to `bounds`.
    """
    ticket_group: Dict[str, int] = {}
    reported: Set[Tuple[str, str]] = set()
    for row in plan.rows:
        gm = re.search(r"\d+", row.cells[0].strip())
        row_tickets = sorted(expand_prefixed_ids(_column(row, "ticket"), "ARCH"))
        notes_owned = _extract_owned_paths_by_ticket(_column(row, "note"), row_tickets)
        for t in row_tickets:
            ticket_group[t] = int(gm.group(0)) if gm else 0
            if not bounds.get(t) and notes_owned.get(t):
                bounds[t] = set(notes_owned[t])
        if not re.search(r"\byes\b", _column(row, "parallel"), re.IGNORECASE):
            continue
        for ta, tb in itertools.combinations(row_tickets, 2):
            for pa, pb in _overlapping_paths(bounds, ta, tb):
                reported.add((ta, tb))
                report.add_finding(
                    "RA-5",
                    "HIGH",
                    f"{spec.path.name}:{row.line_no}",
                    f"Parallel tickets `{ta}` and `{tb}` declare overlapping owned paths `{pa}` and `{pb}`.",
                    "Sequence the overlapping tickets into separate groups or separate their file ownership.",
                )
    return ticket_group, reported


def _has_unordered_overlap(
    spec: _TechSpec,
    report: GateReport,
    defined_tickets: _Tickets,
    bounds: Dict[str, Set[str]],
    plan: Tuple[Dict[str, int], Set[Tuple[str, str]]],
) -> bool:
    """RA-5: tickets without a `Depends on` order between them own different paths.

    They can run at the same time under DAG streaming, even from different groups.
    """
    ticket_group, reported = plan
    ancestors = _compute_transitive_ancestors(defined_tickets)
    found = False
    for ta, tb in itertools.combinations(sorted(defined_tickets), 2):
        if (ta, tb) in reported or ta in ancestors.get(tb, set()) or tb in ancestors.get(ta, set()):
            continue
        overlap = next(_overlapping_paths(bounds, ta, tb), None)
        if overlap is None:
            continue
        found = True
        report.add_finding(
            "RA-5",
            "HIGH",
            f"{spec.path.name}:{defined_tickets[ta][0]}",
            f"DAG-incomparable tickets `{ta}` (group {ticket_group.get(ta, 0)}) and `{tb}` (group {ticket_group.get(tb, 0)}) "
            f"declare overlapping paths `{overlap[0]}` and `{overlap[1]}` without a `Depends on` edge.",
            "Add an explicit `Depends on` dependency or separate their `Owns` / `Shared edits` boundaries so DAG streaming stays conflict-free.",
        )
    return found


def _has_bad_order(
    spec: _TechSpec, report: GateReport, defined_tickets: _Tickets, plan: MarkdownTable, ticket_group: Dict[str, int]
) -> bool:
    """RA-5: the plan holds every ticket, each one after the tickets it depends on."""
    location, failed = f"{spec.path.name}:{plan.header_line}", False
    missing_from_plan = sorted(set(defined_tickets) - set(ticket_group))
    if missing_from_plan:
        failed = True
        report.add_finding(
            "RA-5",
            "HIGH",
            location,
            f"Ticket(s) missing from Execution plan: {', '.join(missing_from_plan)}.",
            "Include every `ARCH-NNN` ticket in the Execution plan.",
        )
    for tid, (_, deps, _, _) in defined_tickets.items():
        for dep in sorted(deps):
            if tid in ticket_group and dep in ticket_group and ticket_group[dep] >= ticket_group[tid]:
                failed = True
                report.add_finding(
                    "RA-5",
                    "HIGH",
                    location,
                    f"Execution plan orders `{tid}` (group {ticket_group[tid]}) before or alongside prerequisite `{dep}` (group {ticket_group[dep]}).",
                    f"Place `{tid}` in a later execution group than `{dep}`.",
                )
    return failed


def _check_execution_plan(
    spec: _TechSpec,
    report: GateReport,
    defined_tickets: _Tickets,
    inline_ticket_paths: Dict[str, Set[str]],
    plan: Optional[MarkdownTable],
) -> None:
    """RA-5: Execution plan completeness, ordering, and parallel ownership conflicts."""
    if plan is None or not plan.rows:
        ra5_fail = True
        report.add_finding(
            "RA-5",
            "HIGH",
            spec.path.name,
            "Execution plan table (with `Group` column) is missing or empty.",
            "Add an Execution plan table ordering all `ARCH-NNN` tickets into dependency groups.",
        )
    else:
        bounds = {tid: set(paths) for tid, paths in inline_ticket_paths.items()}
        ticket_group, reported = _read_plan(spec, report, plan, bounds)
        ra5_fail = bool(reported)
        ra5_fail |= _has_unordered_overlap(spec, report, defined_tickets, bounds, (ticket_group, reported))
        ra5_fail |= _has_bad_order(spec, report, defined_tickets, plan, ticket_group)

    report.add_check(
        "RA-5",
        "Execution plan covers all tickets in dependency order with disjoint parallel ownership",
        "PASS" if not ra5_fail else "FAIL",
        "Execution plan valid" if not ra5_fail else "Execution plan ordering/ownership error(s)",
    )


def _read_test_plan(spec: _TechSpec) -> Tuple[Set[str], Optional[MarkdownTable]]:
    """The check IDs that the test plan defines, and its table that maps product requirements to checks."""
    test_sec = find_section(spec.sections, r"\btest\s+plan\b", r"\btest\s*(?:&|and)\s*pipeline\s+verification\b")
    defined_checks: Set[str] = set()
    ac_coverage_tbl = None
    if test_sec:
        for tbl in parse_tables(test_sec.body, start_line_offset=test_sec.start_line + 1):
            if not tbl.headers:
                continue
            h0 = tbl.headers[0].strip().lower()
            if "product ac" in h0 or "acceptance" in h0 or h0 == "ac":
                ac_coverage_tbl = tbl
            elif h0 == "id":
                for row in tbl.rows:
                    cid = clean_md_id(row.cells[0])
                    if re.fullmatch(r"(?:T-[A-Z]+-\d+|LINT-ART-\d+|PT-\d+)", cid):
                        defined_checks.add(cid)
    return defined_checks, ac_coverage_tbl


def _check_test_ids(
    spec: _TechSpec,
    report: GateReport,
    defined_tickets: _Tickets,
    defined_checks: Set[str],
    ac_coverage_tbl: Optional[MarkdownTable],
) -> None:
    """RA-6: Test-plan check ID integrity (all referenced checks defined)."""
    referenced_checks: Set[str] = set()
    ra6_fail = False
    for tid, (ln, _, _, chks) in defined_tickets.items():
        referenced_checks |= chks
        missing = sorted(chks - defined_checks)
        if missing:
            ra6_fail = True
            report.add_finding(
                "RA-6",
                "HIGH",
                f"{spec.path.name}:{ln}",
                f"Ticket `{tid}` references undefined test-plan check(s): {', '.join(missing)}.",
                "Define every referenced check ID in the Test plan tables.",
            )

    if ac_coverage_tbl:
        for row in ac_coverage_tbl.rows:
            chk_cell = _column(row, "check")
            chks = _expand_all_checks(chk_cell)
            referenced_checks |= chks
            missing = sorted(chks - defined_checks)
            if missing:
                ra6_fail = True
                report.add_finding(
                    "RA-6",
                    "HIGH",
                    f"{spec.path.name}:{row.line_no}",
                    f"AC coverage row references undefined check(s): {', '.join(missing)}.",
                    "Define every referenced check ID in the Test plan tables.",
                )

    orphan_checks = sorted(defined_checks - referenced_checks)
    if orphan_checks:
        report.add_finding(
            "RA-6",
            "LOW",
            spec.path.name,
            f"Check ID(s) defined in Test plan but not linked from any ticket or AC row: {', '.join(orphan_checks)}.",
            "Link orphan check IDs from a ticket or AC coverage row, or remove unused checks.",
        )

    report.add_check(
        "RA-6",
        "All referenced test-plan check IDs are defined in the Test plan",
        "PASS" if not ra6_fail else "FAIL",
        f"{len(defined_checks)} check(s) defined, {len(referenced_checks)} referenced",
    )


def _check_traceability(
    spec: _TechSpec,
    report: GateReport,
    product_reqs: Set[str],
    defined_tickets: _Tickets,
    ac_coverage_tbl: Optional[MarkdownTable],
) -> None:
    """RA-3: Complete AC traceability (Product Req -> Spec § + Ticket + Check)."""
    if not product_reqs:
        report.add_check("RA-3", "Complete product AC traceability", "BLOCKED", "Product spec missing or has no IDs")
    elif ac_coverage_tbl is None:
        report.add_finding(
            "RA-3",
            "HIGH",
            spec.path.name,
            "No Acceptance-criterion coverage table found under Test plan.",
            "Add an `Acceptance-criterion coverage` table mapping every product requirement to spec section, ticket, and check ID.",
        )
        report.add_check("RA-3", "Complete product AC traceability", "FAIL", "Coverage table missing")
    else:
        traced_reqs: Set[str] = set()
        ra3_fail = False
        for row in ac_coverage_tbl.rows:
            ac_col = row.cells[0]
            spec_col = _column(row, "spec")
            tkt_col = _column(row, "ticket")
            chk_col = _column(row, "check")
            row_reqs = _expand_all_reqs(ac_col)
            # Also handle rows like "F-07" being covered via CD-1 or explicit mention
            traced_reqs |= row_reqs
            has_spec = bool(spec_col.strip() and spec_col.strip() != "—")
            has_tkt = bool(expand_prefixed_ids(tkt_col, "ARCH"))
            has_chk = bool(_expand_all_checks(chk_col))
            if not (has_spec and has_tkt and has_chk):
                ra3_fail = True
                report.add_finding(
                    "RA-3",
                    "HIGH",
                    f"{spec.path.name}:{row.line_no}",
                    f"Incomplete traceability row `{ac_col.strip()}` (spec={has_spec}, ticket={has_tkt}, check={has_chk}).",
                    "Populate Spec section, Ticket ID (`ARCH-NNN`), and Check ID (`T-...`/`PT-...`) for every row.",
                )

        # Also count requirements explicitly traced in the Tickets table (e.g. F-03, F-04, F-05, F-06, F-07)
        ticket_traced_reqs: Set[str] = set()
        for _, (_, _, acs, _) in defined_tickets.items():
            ticket_traced_reqs |= acs
        # Check section headings referencing F-XX (e.g., "## 5. Camera (F-03, F-04...)")
        heading_traced_reqs: Set[str] = set()
        for sec in spec.sections:
            heading_traced_reqs |= _expand_all_reqs(sec.title)

        all_traced = traced_reqs | (ticket_traced_reqs & heading_traced_reqs)
        untraced = sorted(product_reqs - all_traced)
        # Allow parent feature F-XX if its constituent controls/checks are traced in coverage table & headings
        truly_untraced: List[str] = []
        for req in untraced:
            if req.startswith("F-") and req in heading_traced_reqs:
                continue
            truly_untraced.append(req)

        if truly_untraced:
            ra3_fail = True
            report.add_finding(
                "RA-3",
                "HIGH",
                spec.path.name,
                f"Product requirement(s) not traced in technical spec coverage: {', '.join(truly_untraced)}.",
                "Map every product feature, control, edge case, and release check to a spec section, ticket, and check ID.",
            )

        report.add_check(
            "RA-3",
            "Complete product AC traceability (spec section, ticket, and check)",
            "PASS" if not ra3_fail else "FAIL",
            f"{len(product_reqs) - len(truly_untraced)}/{len(product_reqs)} product requirement(s) traced",
        )


def _check_art_contracts(spec: _TechSpec, report: GateReport, product_arts: Set[str]) -> None:
    """RA-7: Art delivery contract coverage."""
    if not product_arts:
        report.add_check("RA-7", "Art delivery contracts cover all product ART-XXX items", "SKIP", "No product ART-XXX items")
    else:
        art_contract_sec = find_section(spec.sections, r"\bart\s+delivery\s+contracts?\b", r"\basset\s+pipeline\b")
        ra7_fail = False
        if art_contract_sec is None:
            ra7_fail = True
            report.add_finding(
                "RA-7",
                "HIGH",
                spec.path.name,
                f"Product spec defines {len(product_arts)} art item(s) but technical spec has no Art delivery contracts section.",
                "Add an `Art delivery contracts` section covering every `ART-XXX` item.",
            )
        else:
            covered_arts = set(re.findall(r"\bART-\d{3}\b", art_contract_sec.body))
            missing_arts = sorted(product_arts - covered_arts)
            if missing_arts:
                ra7_fail = True
                report.add_finding(
                    "RA-7",
                    "HIGH",
                    f"{spec.path.name}:{art_contract_sec.start_line}",
                    f"Missing art delivery contract(s) for: {', '.join(missing_arts)}.",
                    "Add delivery contracts (dimensions, format, naming, destination path, import settings, ticket link) for every `ART-XXX`.",
                )
        report.add_check(
            "RA-7",
            "Art delivery contracts cover all product ART-XXX items",
            "PASS" if not ra7_fail else "FAIL",
            f"{len(product_arts)} product ART-XXX item(s) checked",
        )


def _check_version(spec: _TechSpec, report: GateReport) -> None:
    """RA-8: Version / ProjectVersion matches spec filename."""
    ver_sec = find_section(spec.sections, r"\bversion\b")
    vm_file = VERSION_FILE_RE.search(spec.path.name)
    ra8_fail = False
    if ver_sec is None:
        ra8_fail = True
        report.add_finding(
            "RA-8",
            "HIGH",
            spec.path.name,
            "Missing `Version` section specifying `ProjectVersion`.",
            "Add a `Version` section stating the exact `ProjectVersion` for `Config/DefaultGame.ini` (`[/Script/EngineSettings.GeneralProjectSettings]`).",
        )
    else:
        bm = PROJECT_VERSION_RE.search(ver_sec.body)
        if not bm:
            ra8_fail = True
            report.add_finding(
                "RA-8",
                "HIGH",
                f"{spec.path.name}:{ver_sec.start_line}",
                "No `ProjectVersion` (`X.Y.Z`) found in the `Version` section.",
                "State `ProjectVersion=X.Y.Z` explicitly.",
            )
        elif vm_file and bm.group(1) != vm_file.group(1):
            ra8_fail = True
            report.add_finding(
                "RA-8",
                "HIGH",
                f"{spec.path.name}:{ver_sec.start_line}",
                f"`ProjectVersion` (`{bm.group(1)}`) does not match spec filename version (`{vm_file.group(1)}`).",
                "Align `ProjectVersion` with the spec's semantic version.",
            )
    report.add_check(
        "RA-8",
        "Version section declares ProjectVersion matching spec version",
        "PASS" if not ra8_fail else "FAIL",
        "ProjectVersion matches spec version" if not ra8_fail else "Missing or mismatched ProjectVersion",
    )


def _check_placeholders_and_links(spec: _TechSpec, report: GateReport) -> None:
    """RA-9: No unresolved placeholders and all relative links resolve."""
    ra9_hits = 0
    for ln, line in spec.non_code_lines:
        cleaned = re.sub(r"`[^`]*`", "", line)
        pm = PLACEHOLDER_RE.search(cleaned)
        if pm:
            ra9_hits += 1
            report.add_finding(
                "RA-9",
                "HIGH",
                f"{spec.path.name}:{ln}",
                f"Unresolved placeholder `{pm.group(0)}` in technical spec.",
                "Replace every placeholder with an exact contract or value.",
            )

    for ln, _, _, target in extract_markdown_links(spec.text):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        if target.startswith("#"):
            anchor = target[1:].lower()
            if anchor not in spec.all_slugs:
                ra9_hits += 1
                report.add_finding(
                    "RA-9",
                    "HIGH",
                    f"{spec.path.name}:{ln}",
                    f"Broken internal anchor `#{anchor}`.",
                    "Fix the anchor to match a heading in this document.",
                )
            continue
        path_part = target.split("#", 1)[0]
        resolved = (spec.path.parent / path_part).resolve()
        if not resolved.exists():
            ra9_hits += 1
            report.add_finding(
                "RA-9",
                "HIGH",
                f"{spec.path.name}:{ln}",
                f"Broken relative link `{target}`.",
                f"Fix the link path or ensure `{path_part}` exists.",
            )

    report.add_check(
        "RA-9",
        "No unresolved placeholders and all local links/anchors resolve",
        "PASS" if ra9_hits == 0 else "FAIL",
        "No placeholders or broken links" if ra9_hits == 0 else f"{ra9_hits} placeholder/link issue(s)",
    )


def run_requirements_architecture_gate(
    tech_spec_path: Path,
    product_spec_path: Optional[Path],
    repo: Path,
    decisions_path: Optional[Path] = None,
    check_git: bool = True,
) -> GateReport:
    report = GateReport(
        gate="Requirements & Architecture",
        target=str(tech_spec_path),
        _finding_prefix="RA",
    )

    if not tech_spec_path.is_file():
        report.add_blocked(f"Technical spec not found: {tech_spec_path}")
        report.add_check("RA-1", "Required header and sections present", "BLOCKED", f"Missing file: {tech_spec_path}")
        return report

    if decisions_path is None:
        candidate = repo / "docs" / "decisions.md"
        if candidate.is_file():
            decisions_path = candidate
    waivers = load_waivers(decisions_path)

    spec = _read_tech_spec(tech_spec_path)
    if product_spec_path is None:
        product_spec_path = _find_product_spec(spec)
    product_reqs: Set[str] = set()
    product_arts: Set[str] = set()
    if product_spec_path is None or not product_spec_path.is_file():
        report.add_blocked(
            f"Product spec is required for traceability checks (not found: {product_spec_path})."
        )
    else:
        product_text = product_spec_path.read_text(encoding="utf-8", errors="replace")
        product_reqs, product_arts = _extract_product_requirements(product_text)

    _check_header(spec, report, product_arts)
    _check_baseline(spec, report, repo, check_git)

    tickets_sec = find_section(spec.sections, r"\bimplementation\s+tickets\b", r"^tickets\b")
    tables = parse_tables(tickets_sec.body, start_line_offset=tickets_sec.start_line + 1) if tickets_sec else []
    ticket_table = next((t for t in tables if t.headers and t.headers[0].strip().lower() == "id"), None)
    plan_table = next((t for t in tables if t.headers and re.search(r"group", t.headers[0], re.IGNORECASE)), None)
    tickets, inline_ticket_paths = _check_tickets(spec, report, ticket_table)
    _check_execution_plan(spec, report, tickets, inline_ticket_paths, plan_table)

    defined_checks, coverage_table = _read_test_plan(spec)
    _check_test_ids(spec, report, tickets, defined_checks, coverage_table)
    _check_traceability(spec, report, product_reqs, tickets, coverage_table)
    _check_art_contracts(spec, report, product_arts)
    _check_version(spec, report)
    _check_placeholders_and_links(spec, report)
    # RA-10 (automated playtests only / PROC-002) retired under DEC-171.

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Requirements & Architecture Gate")
    parser.add_argument("--spec", required=True, type=Path, help="Path to technical spec markdown file")
    parser.add_argument("--product-spec", default=None, type=Path, help="Path to approved product spec")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--no-git", action="store_true", help="Skip git baseline commit lookup")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    report = run_requirements_architecture_gate(
        args.spec.resolve(),
        args.product_spec.resolve() if args.product_spec else None,
        args.repo.resolve(),
        args.decisions,
        check_git=not args.no_git,
    )
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.to_markdown())
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
