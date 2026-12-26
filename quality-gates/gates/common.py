"""Shared data structures, parsers, git helpers, and report formatters for deterministic quality gates."""

from __future__ import annotations

import ast
from bisect import bisect_right
import json
import os
import posixpath
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_BLOCKED = 2

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
BLOCKING_SEVERITIES = {"CRITICAL", "HIGH"}


@dataclass
class Finding:
    id: str
    check_id: str
    severity: str
    location: str
    message: str
    remediation: str
    waived: bool = False
    waiver_ref: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {
            "id": self.id,
            "check_id": self.check_id,
            "severity": self.severity,
            "location": self.location,
            "message": self.message,
            "remediation": self.remediation,
            "waived": self.waived,
            "waiver_ref": self.waiver_ref,
        }


@dataclass
class CheckResult:
    check_id: str
    description: str
    status: str  # PASS | FAIL | SKIP | BLOCKED
    evidence: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {
            "check_id": self.check_id,
            "description": self.description,
            "status": self.status,
            "evidence": self.evidence,
        }


@dataclass
class GateReport:
    gate: str
    target: str
    checks: List[CheckResult] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)
    blocked_reasons: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    _finding_prefix: str = "F"
    _finding_seq: int = 0
    duration_ms: float = 0.0
    cache_hit: bool = False

    def next_finding_id(self) -> str:
        self._finding_seq += 1
        return f"{self._finding_prefix}-F-{self._finding_seq:03d}"

    def add_finding(
        self,
        check_id: str,
        severity: str,
        location: str,
        message: str,
        remediation: str,
        waivers: Optional[Dict[str, str]] = None,
    ) -> Finding:
        sev = severity.upper()
        if sev not in SEVERITY_ORDER:
            raise ValueError(f"Unknown severity: {severity}")
        fid = self.next_finding_id()
        waived = False
        waiver_ref = ""
        if waivers and fid in waivers:
            waived = True
            waiver_ref = waivers[fid]
        finding = Finding(
            id=fid,
            check_id=check_id,
            severity=sev,
            location=location,
            message=message,
            remediation=remediation,
            waived=waived,
            waiver_ref=waiver_ref,
        )
        self.findings.append(finding)
        return finding

    def add_check(self, check_id: str, description: str, status: str, evidence: str = "") -> None:
        self.checks.append(CheckResult(check_id=check_id, description=description, status=status, evidence=evidence))

    def add_blocked(self, reason: str) -> None:
        self.blocked_reasons.append(reason)

    def apply_waivers(self, waivers: Dict[str, str]) -> None:
        if not waivers:
            return
        for f in self.findings:
            if f.id in waivers:
                f.waived = True
                f.waiver_ref = waivers[f.id]

    @property
    def decision(self) -> str:
        has_blocking_finding = any(
            (f.severity in BLOCKING_SEVERITIES and not f.waived) for f in self.findings
        )
        if has_blocking_finding:
            return "FAIL"
        if self.blocked_reasons or any(c.status == "BLOCKED" for c in self.checks):
            return "BLOCKED"
        return "PASS"

    @property
    def exit_code(self) -> int:
        dec = self.decision
        if dec == "PASS":
            return EXIT_PASS
        if dec == "FAIL":
            return EXIT_FAIL
        return EXIT_BLOCKED

    def to_dict(self) -> Dict[str, object]:
        return {
            "gate": self.gate,
            "target": self.target,
            "decision": self.decision,
            "exit_code": self.exit_code,
            "duration_ms": round(float(self.duration_ms), 2),
            "cache_hit": bool(self.cache_hit),
            "counts": {
                sev: sum(1 for f in self.findings if f.severity == sev and not f.waived)
                for sev in ("CRITICAL", "HIGH", "MEDIUM", "LOW")
            },
            "waived_count": sum(1 for f in self.findings if f.waived),
            "blocked_reasons": list(self.blocked_reasons),
            "notes": list(self.notes),
            "checks": [c.to_dict() for c in self.checks],
            "findings": [f.to_dict() for f in self.findings],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any], *, cache_hit: Optional[bool] = None) -> "GateReport":
        """Reconstruct a GateReport from a serialized dictionary."""
        checks = [
            CheckResult(
                check_id=str(c["check_id"]),
                description=str(c["description"]),
                status=str(c["status"]),
                evidence=str(c.get("evidence", "")),
            )
            for c in data.get("checks", [])
        ]
        findings = [
            Finding(
                id=str(f["id"]),
                check_id=str(f["check_id"]),
                severity=str(f["severity"]),
                location=str(f["location"]),
                message=str(f["message"]),
                remediation=str(f["remediation"]),
                waived=bool(f.get("waived", False)),
                waiver_ref=str(f.get("waiver_ref", "")),
            )
            for f in data.get("findings", [])
        ]
        prefix = str(data.get("_finding_prefix", "F"))
        seq = int(data.get("_finding_seq", len(findings)))
        if prefix == "F" and findings:
            m = re.match(r"^([A-Z]+)-F-(\d+)$", findings[-1].id)
            if m:
                prefix = m.group(1)
                seq = max(seq, int(m.group(2)))
        return cls(
            gate=str(data["gate"]),
            target=str(data["target"]),
            checks=checks,
            findings=findings,
            blocked_reasons=[str(r) for r in data.get("blocked_reasons", [])],
            notes=[str(n) for n in data.get("notes", [])],
            _finding_prefix=prefix,
            _finding_seq=seq,
            duration_ms=float(data.get("duration_ms", 0.0)),
            cache_hit=bool(data.get("cache_hit", False)) if cache_hit is None else bool(cache_hit),
        )

    def to_markdown(self) -> str:
        lines: List[str] = []
        lines.append(f"## Gate: {self.gate}")
        lines.append(f"- **Target:** `{self.target}`")
        lines.append(f"- **Decision:** **{self.decision}** (exit code `{self.exit_code}`)")
        counts = {
            sev: sum(1 for f in self.findings if f.severity == sev and not f.waived)
            for sev in ("CRITICAL", "HIGH", "MEDIUM", "LOW")
        }
        lines.append(
            "- **Findings:** "
            f"Critical={counts['CRITICAL']}, High={counts['HIGH']}, "
            f"Medium={counts['MEDIUM']}, Low={counts['LOW']}"
            + (
                f" (waived={sum(1 for f in self.findings if f.waived)})"
                if any(f.waived for f in self.findings)
                else ""
            )
        )
        if self.blocked_reasons:
            lines.append("")
            lines.append("### Blocked reasons")
            for reason in self.blocked_reasons:
                lines.append(f"- {reason}")
        if self.notes:
            lines.append("")
            lines.append("### Notes")
            for note in self.notes:
                lines.append(f"- {note}")
        if self.checks:
            lines.append("")
            lines.append("### Checks")
            lines.append("| ID | Status | Check | Evidence |")
            lines.append("|---|---|---|---|")
            for c in self.checks:
                ev = c.evidence.replace("|", "\\|").replace("\n", " ")
                desc = c.description.replace("|", "\\|")
                lines.append(f"| {c.check_id} | {c.status} | {desc} | {ev} |")
        if self.findings:
            lines.append("")
            lines.append("### Findings")
            lines.append("| ID | Check | Severity | Location | Problem | Remediation |")
            lines.append("|---|---|---|---|---|---|")
            sorted_findings = sorted(
                self.findings, key=lambda f: (SEVERITY_ORDER.get(f.severity, 99), f.id)
            )
            for f in sorted_findings:
                sev = f"{f.severity} (WAIVED)" if f.waived else f.severity
                loc = f.location.replace("|", "\\|")
                msg = f.message.replace("|", "\\|").replace("\n", " ")
                rem = f.remediation.replace("|", "\\|").replace("\n", " ")
                lines.append(f"| {f.id} | {f.check_id} | {sev} | `{loc}` | {msg} | {rem} |")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Waiver loader
# ---------------------------------------------------------------------------

WAIVER_RE = re.compile(r"\bWAIVED\s*:\s*([A-Z]{2}-F-\d{3})\b")


def load_waivers(decisions_path: Optional[Path]) -> Dict[str, str]:
    """Load explicit deterministic waivers (`WAIVED: XX-F-NNN`) from docs/decisions.md."""
    waivers: Dict[str, str] = {}
    if not decisions_path or not decisions_path.is_file():
        return waivers
    text = decisions_path.read_text(encoding="utf-8", errors="replace")
    for idx, line in enumerate(text.splitlines(), start=1):
        for m in WAIVER_RE.finditer(line):
            waivers[m.group(1)] = f"{decisions_path.name}:{idx}"
    return waivers


# ---------------------------------------------------------------------------
# Markdown parsing utilities
# ---------------------------------------------------------------------------

@dataclass
class Section:
    level: int
    title: str
    slug: str
    start_line: int  # 1-based line number of heading
    end_line: int  # 1-based inclusive line number of section body
    body: str  # text after heading line up to next heading of same or higher level


@dataclass
class TableRow:
    line_no: int
    cells: List[str]
    by_header: Dict[str, str]


@dataclass
class MarkdownTable:
    header_line: int
    headers: List[str]
    rows: List[TableRow]


# Pass criteria that depend on a person running or judging a playtest (PROC-002: the owner runs no playtests).
HUMAN_JUDGEMENT_RE = re.compile(
    r"\b(?:play[- ]?testers?|testers?|owner\s+playtests?"
    r"|(?:the\s+)?owner\s+(?:records|judges|checks|confirms|decides|watches|plays|runs|verifies|reviews|tests)"
    r"|manual(?:ly)?(?:\s+(?:check|checks|test|tests|tested|checked|review|reviewed|playtest|playtests))?"
    r"|by\s+eye|eyeball(?:ed|ing)?"
    r"|feels?\s+(?:right|good|natural|fair|smooth|responsive|nice|correct)"
    r"|looks?\s+(?:right|good|nice|natural|correct|great)"
    r"|subjective(?:ly)?)\b",
    re.IGNORECASE,
)

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")


def clean_md_id(cell: str) -> str:
    """Strip surrounding whitespace, backticks, and Markdown emphasis markers from a table ID cell."""
    return cell.strip().strip("`*_ ")


def slugify_heading(title: str) -> str:
    """Produce a GitHub-style anchor slug for a Markdown heading."""
    s = title.strip().lower()
    # Strip inline markdown formatting
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"[*_~]", "", s)
    # Replace spaces with hyphens, strip punctuation except word chars and hyphens
    out_chars: List[str] = []
    for ch in s:
        if ch.isalnum() or ch in ("-", "_", " "):
            out_chars.append("-" if ch == " " else ch)
    return "".join(out_chars)


def strip_fenced_code_blocks(text: str) -> List[Tuple[int, str]]:
    """Return list of (1-based line_no, line) excluding lines inside fenced code blocks."""
    result: List[Tuple[int, str]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for idx, line in enumerate(text.splitlines(), start=1):
        m = FENCE_RE.match(line)
        if m:
            marker = m.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            continue
        if not in_fence:
            result.append((idx, line))
    return result


def parse_sections(text: str) -> List[Section]:
    """Parse Markdown headings and their full section bodies (including subsections)."""
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
    lines = text.splitlines()
    headings: List[Tuple[int, int, str]] = []  # (line_idx_0, level, title)
    in_fence = False
    fence_char = ""
    fence_len = 0
    for idx, line in enumerate(lines):
        m = FENCE_RE.match(line)
        if m:
            marker = m.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            continue
        if in_fence:
            continue
        hm = HEADING_RE.match(line)
        if hm:
            headings.append((idx, len(hm.group(1)), hm.group(2).strip()))

    sections: List[Section] = []
    slug_counts: Dict[str, int] = {}
    for i, (start_idx, level, title) in enumerate(headings):
        end_idx = len(lines) - 1
        for j in range(i + 1, len(headings)):
            if headings[j][1] <= level:
                end_idx = headings[j][0] - 1
                break
        base_slug = slugify_heading(title)
        if base_slug in slug_counts:
            slug_counts[base_slug] += 1
            slug = f"{base_slug}-{slug_counts[base_slug]}"
        else:
            slug_counts[base_slug] = 0
            slug = base_slug
        body = "\n".join(lines[start_idx + 1 : end_idx + 1])
        sections.append(
            Section(
                level=level,
                title=title,
                slug=slug,
                start_line=start_idx + 1,
                end_line=end_idx + 1,
                body=body,
            )
        )
    return sections


def find_section(sections: Sequence[Section], *patterns: str) -> Optional[Section]:
    """Return the first section whose title matches any regex pattern (case-insensitive)."""
    for sec in sections:
        for pat in patterns:
            if re.search(pat, sec.title, re.IGNORECASE):
                return sec
    return None


def _split_table_row(line: str) -> List[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    # Split on unescaped pipes
    cells = re.split(r"(?<!\\)\|", stripped)
    return [c.strip().replace("\\|", "|") for c in cells]


TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")


def parse_tables(text: str, start_line_offset: int = 1) -> List[MarkdownTable]:
    """Parse GitHub-flavored Markdown tables outside fenced code blocks."""
    raw_lines = text.splitlines()
    tables: List[MarkdownTable] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    i = 0
    n = len(raw_lines)
    while i < n:
        line = raw_lines[i]
        m = FENCE_RE.match(line)
        if m:
            marker = m.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_len:
                in_fence = False
            i += 1
            continue
        if in_fence:
            i += 1
            continue
        if "|" in line and i + 1 < n and TABLE_SEP_RE.match(raw_lines[i + 1]):
            headers = _split_table_row(line)
            norm_headers = [h.strip().lower() for h in headers]
            header_line = start_line_offset + i
            i += 2
            rows: List[TableRow] = []
            while i < n and "|" in raw_lines[i] and raw_lines[i].strip():
                if FENCE_RE.match(raw_lines[i]):
                    break
                cells = _split_table_row(raw_lines[i])
                # Pad/trim to header length
                while len(cells) < len(norm_headers):
                    cells.append("")
                by_header = {norm_headers[k]: cells[k] for k in range(len(norm_headers))}
                rows.append(TableRow(line_no=start_line_offset + i, cells=cells, by_header=by_header))
                i += 1
            tables.append(MarkdownTable(header_line=header_line, headers=headers, rows=rows))
            continue
        i += 1
    return tables


MD_LINK_RE = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def extract_markdown_links(text: str) -> List[Tuple[int, bool, str, str]]:
    """Extract (line_no, is_image, label, target) from Markdown outside code blocks/spans."""
    links: List[Tuple[int, bool, str, str]] = []
    for line_no, line in strip_fenced_code_blocks(text):
        # Remove inline code spans so code examples don't trigger link checks
        cleaned = re.sub(r"`[^`]*`", "", line)
        for m in MD_LINK_RE.finditer(cleaned):
            links.append((line_no, m.group(1) == "!", m.group(2), m.group(3)))
    return links


# ---------------------------------------------------------------------------
# ID expansion utilities (handles CE-1–CE-5, T-CORE-01–06, 09, ARCH-001–003, etc.)
# ---------------------------------------------------------------------------

def expand_prefixed_ids(text: str, prefix: str) -> Set[str]:
    """Expand IDs and ranges with a fixed prefix such as 'CE', 'T-CORE', 'ARCH', 'ART', 'PT'."""
    results: Set[str] = set()
    # Pattern matches:
    #   PREFIX-01
    #   PREFIX-01–PREFIX-05  or  PREFIX-01–05  or  PREFIX-01 ... PREFIX-05
    #   followed optionally by comma-separated shorthand numbers: , 09, 14 (notes), 15
    esc = re.escape(prefix)
    token_re = re.compile(
        rf"\b{esc}-(\d+)"
        rf"(?:\s*(?:[\u2013\u2014\-]|(?:\.\.\.|\u2026))\s*(?:{esc}-)?(\d+))?"
        rf"((?:\s*,\s*(?:\d+(?:\s*[\u2013\u2014\-]\s*\d+)?)(?:\s*\([^)]*\))?)*)"
    )
    for m in token_re.finditer(text):
        start_str = m.group(1)
        end_str = m.group(2)
        tail = m.group(3) or ""
        width = len(start_str)
        start_num = int(start_str)
        if end_str is not None:
            end_num = int(end_str)
            if end_num >= start_num and (end_num - start_num) <= 200:
                for k in range(start_num, end_num + 1):
                    results.add(f"{prefix}-{k:0{width}d}" if width > 1 else f"{prefix}-{k}")
            else:
                results.add(f"{prefix}-{start_str}")
                results.add(f"{prefix}-{end_str}")
        else:
            results.add(f"{prefix}-{start_str}")
        # Parse comma-separated shorthand tail numbers (e.g. ", 09, 14 (camera), 15")
        if tail:
            for item in re.finditer(r"(\d+)(?:\s*[\u2013\u2014\-]\s*(\d+))?", tail):
                a_str = item.group(1)
                b_str = item.group(2)
                a_num = int(a_str)
                w = max(width, len(a_str)) if width > 1 else len(a_str)
                if b_str is not None:
                    b_num = int(b_str)
                    if b_num >= a_num and (b_num - a_num) <= 200:
                        for k in range(a_num, b_num + 1):
                            results.add(f"{prefix}-{k:0{w}d}" if w > 1 else f"{prefix}-{k}")
                else:
                    results.add(f"{prefix}-{a_num:0{w}d}" if w > 1 else f"{prefix}-{a_num}")
    return results


# ---------------------------------------------------------------------------
# Git utilities (argument-array only, never shell=True)
# ---------------------------------------------------------------------------

_GIT_CONTEXT_ENV_KEYS = frozenset(
    {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR"}
)


def run_cmd(argv: Sequence[str], cwd: Path) -> Tuple[int, str, str]:
    """Run a subprocess safely using an argument array."""
    env: Optional[Dict[str, str]] = None
    if argv and Path(argv[0]).name.lower() in ("git", "git.exe"):
        if any(k in os.environ for k in _GIT_CONTEXT_ENV_KEYS):
            env = {k: v for k, v in os.environ.items() if k not in _GIT_CONTEXT_ENV_KEYS}
    try:
        proc = subprocess.run(
            list(argv),
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except FileNotFoundError:
        return 127, "", f"Command not found: {argv[0]}"


def _is_safe_git_ref(ref: str) -> bool:
    return bool(ref) and not ref.lstrip().startswith("-")


def is_git_repo(repo: Path) -> bool:
    code, out, _ = run_cmd(["git", "rev-parse", "--is-inside-work-tree"], cwd=repo)
    return code == 0 and out.strip() == "true"


def git_commit_exists(repo: Path, sha: str) -> bool:
    if not _is_safe_git_ref(sha):
        return False
    code, _, _ = run_cmd(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=repo)
    return code == 0


def git_rev_parse(repo: Path, ref: str) -> Optional[str]:
    if not _is_safe_git_ref(ref):
        return None
    code, out, _ = run_cmd(["git", "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}"], cwd=repo)
    return out.strip() if code == 0 else None


def git_changed_files(repo: Path, base: str, head: str) -> Optional[List[str]]:
    if not _is_safe_git_ref(base) or not _is_safe_git_ref(head):
        return None
    base_sha = git_rev_parse(repo, base)
    head_sha = git_rev_parse(repo, head)
    if not base_sha or not head_sha:
        return None
    code, out, _ = run_cmd(
        [
            "git",
            "-c",
            "core.quotepath=false",
            "diff",
            "--name-only",
            "--no-renames",
            "--diff-filter=ACMR",
            "-z",
            f"{base_sha}...{head_sha}",
            "--",
        ],
        cwd=repo,
    )
    if code != 0:
        return None
    return [tok for tok in out.split("\x00") if tok]


def git_show_file(repo: Path, ref: str, rel_path: str) -> Optional[str]:
    if not _is_safe_git_ref(ref):
        return None
    norm = rel_path.replace("\\", "/")
    code, out, _ = run_cmd(["git", "show", "--end-of-options", f"{ref}:{norm}"], cwd=repo)
    return out if code == 0 else None


# ---------------------------------------------------------------------------
# Unreal Engine 5 project layout
# ---------------------------------------------------------------------------
#
# The gates assume this module layout (see quality-gates/README.md):
#
#   Source/MurimCore/    pure C++ rules and state; depends only on the `Core` module
#   Source/MurimGame/    game layer: actors, components, input, rendering, UI (UMG)
#   Source/MurimEditor/  editor-only tooling module
#   Source/*/.../Tests/  UE Automation tests (also files named *Test.cpp / *Tests.cpp / *Spec.cpp)
#   Content/Data/        JSON configuration (staged as a non-asset directory)
#   ArtSource/           source art (PNG, FBX, TTF/OTF) mirrored into Content/ as .uasset

CPP_EXTS = {".cpp", ".h", ".hpp", ".inl", ".cc", ".cxx"}
CORE_MODULE = "MurimCore"
GAME_MODULE = "MurimGame"
EDITOR_MODULE = "MurimEditor"


def is_module_file(rel: str, module: str) -> bool:
    low = rel.replace("\\", "/").lower()
    mod = module.lower()
    return low.startswith(f"source/{mod}/") or f"/source/{mod}/" in low


def is_core_file(rel: str) -> bool:
    return is_module_file(rel, CORE_MODULE)


def is_game_file(rel: str) -> bool:
    return is_module_file(rel, GAME_MODULE)


def is_editor_file(rel: str) -> bool:
    return is_module_file(rel, EDITOR_MODULE)


# `RngTests.cpp`, `ShrineSpec.cpp`, `rng_test.cpp` -- but not `Contest.cpp`.
TEST_FILE_RE = re.compile(r"(?:(?<=[a-z0-9])(?:Test|Tests|Spec)|[_.-](?:test|tests|spec))\.(?:cpp|h)$")


def is_test_file(rel: str) -> bool:
    low = rel.replace("\\", "/").lower()
    parts = low.split("/")
    if low.startswith("tests/") or "tests" in parts[:-1] or "test" in parts[:-1]:
        return True
    return bool(TEST_FILE_RE.search(rel.replace("\\", "/").split("/")[-1]))


def is_build_rules_file(rel: str) -> bool:
    low = rel.lower()
    return low.endswith(".build.cs") or low.endswith(".target.cs")


# ---------------------------------------------------------------------------
# C++ comment/string stripping and function parsing
# ---------------------------------------------------------------------------

_RAW_STRING_RE = re.compile(r'(?:u8|u|U|L)?R"([^()\\\s]{0,16})\(')

_CPP_NUM_SEP_PAT = (
    r"(?P<num>\b(?:0[xX](?>[0-9A-Fa-f]+)(?:'(?>[0-9A-Fa-f]+))+"
    r"|0[bB](?>[01]+)(?:'(?>[01]+))+"
    r"|[0-9](?>[0-9A-Za-z]*)(?:'(?>[0-9A-Za-z]+))+))"
)

_CPP_TOKEN_FAST_RE = re.compile(
    r"//[^\n]*"
    r"|/\*[\s\S]*?(?:\*/|\Z)"
    r'|"(?:[^"\\\n]+|\\[\s\S]?)*"?'
    r"|" + _CPP_NUM_SEP_PAT +
    r"|\b(?:u8|u|U|L)'(?:[^'\\\n]+|\\[\s\S]?)*'?"
    r"|'(?:[^'\\\n]+|\\[\s\S]?)*'?"
)

_CPP_TOKEN_RAW_RE = re.compile(
    r"//[^\n]*"
    r"|/\*[\s\S]*?(?:\*/|\Z)"
    r'|\b(?:u8|u|U|L)?R"([^()\\\s]{0,16})\([\s\S]*?(?:\)\1"|\Z)'
    r'|"(?:[^"\\\n]+|\\[\s\S]?)*"?'
    r"|" + _CPP_NUM_SEP_PAT +
    r"|\b(?:u8|u|U|L)'(?:[^'\\\n]+|\\[\s\S]?)*'?"
    r"|'(?:[^'\\\n]+|\\[\s\S]?)*'?"
)


def _blank_cpp_match(match: re.Match[str]) -> str:
    if match.lastgroup == "num":
        return match.group(0).replace("'", " ")
    segment = match.group(0)
    if "\n" not in segment:
        return " " * len(segment)
    return "\n".join(" " * len(part) for part in segment.split("\n"))


def strip_cpp_comments_and_strings(source: str) -> str:
    """Replace C/C++ comments and string/char literals with spaces while preserving line numbers.

    Handles `//` and `/* */` comments, escaped and raw string literals (`R"x(...)x"`, with
    `u8`/`u`/`U`/`L` prefixes), character literals, and C++14 digit separators (`1'000`). Also
    usable on UnrealBuildTool `.Build.cs`/`.Target.cs` rules files, which use the same syntax.
    """
    if not source or ("/" not in source and '"' not in source and "'" not in source):
        return source
    pattern = _CPP_TOKEN_RAW_RE if 'R"' in source else _CPP_TOKEN_FAST_RE
    return pattern.sub(_blank_cpp_match, source)


class LineIndex:
    """O(log N) character-offset to 1-based line-number mapper using bisect_right."""

    __slots__ = ("_line_starts",)

    def __init__(self, text: str) -> None:
        starts: List[int] = [0]
        find = text.find
        append = starts.append
        pos = find("\n")
        while pos != -1:
            append(pos + 1)
            pos = find("\n", pos + 1)
        self._line_starts = starts

    def line_of(self, index: int) -> int:
        if index <= 0:
            return 1
        return bisect_right(self._line_starts, index)


@dataclass
class ParsedMethod:
    name: str  # unqualified name (e.g. `Tick` for `AMurimUnit::Tick`)
    qualified_name: str
    start_line: int
    end_line: int
    param_count: int
    max_nesting: int
    complexity: int
    body: str
    body_start_line: int = 0


_CPP_RET_LINE_SEG = r"(?:(?>[\w:]+)|(?>[*&<>,]+)|(?>[ \t]+))*?"

CPP_FUNCTION_HEADER_RE = re.compile(
    r"(?:^|\n|;|\}|\{)(?>[ \t]*)"
    r"(?:template(?>\s*)<[^;{}]*>(?>\s*))?"
    r"(?:(?:inline|static|virtual|explicit|constexpr|consteval|FORCEINLINE|FORCENOINLINE|extern)(?>\s+))*"
    r"(?:[A-Za-z_]" + _CPP_RET_LINE_SEG + r"(?:\n(?>[ \t]*)(?=\S)" + _CPP_RET_LINE_SEG + r"){0,3}(?<=[\s*&>]))?"
    r"((?:~?[A-Za-z_]\w*::)*~?[A-Za-z_]\w*)(?>[ \t]*(?:\n(?>[ \t]*))?)"
    r"\(((?:(?>[^()]+)|\([^()]*\))*)\)(?>\s*)"
    r"(?:const(?>\s*))?(?:noexcept(?>\s*)(?:\([^()]*\)(?>\s*))?)?(?:(?:override|final)(?>\s*))*"
    r"(?:->(?>\s*)(?:(?>[\w:]+)|(?>[*&<>,]+)|(?>[ \t]+)|\n(?![ \t]*\n))+?(?>\s*))?"
    r"(?::(?>\s*)(?:(?>[^{};\n]+)|\n(?![ \t]*\n))*?)?"
    r"\{",
)

CPP_NON_FUNCTION_NAMES = {
    "if", "for", "while", "switch", "catch", "return", "sizeof", "decltype", "alignof", "do", "else",
    "static_assert", "defined", "TEXT", "check", "checkf", "ensure", "ensureMsgf", "verify", "verifyf",
    "UE_LOG", "UCLASS", "USTRUCT", "UENUM", "UINTERFACE", "UPROPERTY", "UFUNCTION", "GENERATED_BODY",
}


def _count_params(param_str: str) -> int:
    s = param_str.strip()
    if not s or s == "void":
        return 0
    depth = 0
    count = 1
    for ch in s:
        if ch in ("<", "(", "[", "{"):
            depth += 1
        elif ch in (">", ")", "]", "}"):
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            count += 1
    return count


def _measure_brace_body(cleaned: str, open_brace_idx: int) -> Tuple[int, int]:
    """Return (close_brace_idx, max_inner_nesting_depth)."""
    n = len(cleaned)
    if open_brace_idx < 0 or open_brace_idx >= n:
        return n - 1, 0
    find = cleaned.find
    depth = 0
    max_depth = 0
    next_open = find("{", open_brace_idx)
    next_close = find("}", open_brace_idx)
    while next_open != -1 or next_close != -1:
        if next_open != -1 and (next_close == -1 or next_open < next_close):
            depth += 1
            if depth - 1 > max_depth:
                max_depth = depth - 1
            next_open = find("{", next_open + 1)
        else:
            depth -= 1
            if depth == 0:
                return next_close, max_depth
            next_close = find("}", next_close + 1)
    return n - 1, max_depth


CPP_BRANCH_RE = re.compile(r"\b(?:if|for|while|case|catch)\b|&&|\|\||\?")


_CPP_PREPROC_LINE_RE = re.compile(r"(?m)^[ \t]*#.*$")


def extract_cpp_methods(source: str, cleaned: Optional[str] = None) -> List[ParsedMethod]:
    """Deterministically extract C++ function definitions with line span, params, nesting, and complexity.

    Heuristic: matches `Type Class::Name(params) const override {` and in-class inline definitions,
    including constructors with initializer lists. Control statements, lambdas, and macro invocations
    are excluded. Preprocessor lines are ignored.
    """
    base_cleaned = strip_cpp_comments_and_strings(source) if cleaned is None else cleaned
    # Blank preprocessor directives so macros never look like functions.
    no_pp = (
        _CPP_PREPROC_LINE_RE.sub(lambda m: " " * len(m.group(0)), base_cleaned)
        if "#" in base_cleaned
        else base_cleaned
    )
    if "{" not in no_pp:
        return []
    line_index: Optional[LineIndex] = None
    methods: List[ParsedMethod] = []
    pos = 0
    search = CPP_FUNCTION_HEADER_RE.search
    while True:
        m = search(no_pp, pos)
        if not m:
            break
        qualified = m.group(1)
        name = qualified.split("::")[-1]
        open_idx = m.end() - 1
        if name in CPP_NON_FUNCTION_NAMES or name.isupper():
            pos = open_idx + 1
            continue
        close_idx, max_nesting = _measure_brace_body(no_pp, open_idx)
        if line_index is None:
            line_index = LineIndex(no_pp)
        header_start = m.start(1)
        start_line = line_index.line_of(header_start)
        body_start_line = line_index.line_of(open_idx)
        end_line = line_index.line_of(close_idx)
        body = no_pp[open_idx : close_idx + 1]
        methods.append(
            ParsedMethod(
                name=name,
                qualified_name=qualified,
                start_line=start_line,
                end_line=end_line,
                param_count=_count_params(m.group(2)),
                max_nesting=max_nesting,
                complexity=1 + len(CPP_BRANCH_RE.findall(body)),
                body=body,
                body_start_line=body_start_line,
            )
        )
        # Continue after the body so locals inside a function are not parsed as functions.
        pos = close_idx + 1
    return methods


def line_of(text: str, index: int) -> int:
    return text[:index].count("\n") + 1


_DEFAULT_IGNORE_DIRS = frozenset(
    {
        ".git", "Binaries", "Intermediate", "Saved", "DerivedDataCache", ".vs", ".idea",
        "artifacts", "node_modules", "__pycache__", ".venv",
    }
)


def _suffix_lower(name: str) -> str:
    dot = name.rfind(".")
    if dot <= 0 or dot == len(name) - 1:
        return ""
    if name[dot - 1] == ".":
        return Path(name).suffix.lower()
    return name[dot:].lower()


def _scandir_entry_kind(entry: os.DirEntry[str]) -> Tuple[bool, bool]:
    """Return `(is_dir_no_symlink, is_file_follow_symlink)` with zero extra syscalls on regular entries."""
    try:
        if entry.is_dir(follow_symlinks=False):
            return True, False
        is_file = (
            entry.is_file(follow_symlinks=True)
            if entry.is_symlink()
            else entry.is_file(follow_symlinks=False)
        )
        return False, is_file
    except OSError:
        return False, False


def _iter_dir_entries(
    root_path: str,
    root_name: str,
    exts_lower: Optional[Set[str]] = None,
) -> List[Tuple[str, str]]:
    """Walk a single directory tree returning `(file_path_str, suffix_lower)` for matching files."""
    ignore_dirs = _DEFAULT_IGNORE_DIRS
    entries: List[Tuple[str, str]] = []
    append = entries.append
    stack: List[Tuple[str, str]] = [(root_path, root_name)]
    while stack:
        cur_dir, cur_name = stack.pop()
        try:
            with os.scandir(cur_dir) as it:
                for entry in it:
                    name = entry.name
                    is_dir, is_file = _scandir_entry_kind(entry)
                    if is_dir:
                        if name not in ignore_dirs and not (cur_name == ".pi" and name == "npm"):
                            stack.append((entry.path, name))
                    elif is_file:
                        ext = _suffix_lower(name)
                        if exts_lower is None or ext in exts_lower:
                            append((entry.path, ext))
        except OSError:
            continue
    return entries


def _walk_dir_entries(root_path: str, root_name: str) -> List[Tuple[str, str]]:
    """Walk a single directory tree returning `(file_path_str, suffix_lower)` for all non-ignored files."""
    return _iter_dir_entries(root_path, root_name, exts_lower=None)


def iter_repo_files(repo: Path, paths: Optional[Sequence[str]] = None, exts: Optional[Set[str]] = None) -> List[Path]:
    """Collect deterministic sorted list of files from explicit paths or the repo."""
    exts_lower = {e.lower() for e in exts} if exts is not None else None
    roots = [repo / p if not Path(p).is_absolute() else Path(p) for p in paths] if paths else [repo]
    if len(roots) == 1 and roots[0].is_dir():
        found_list = [Path(p_str) for p_str, _ in _iter_dir_entries(str(roots[0]), roots[0].name, exts_lower)]
        found_list.sort()
        return found_list

    found_set: Set[Path] = set()
    for root in roots:
        if root.is_file():
            if exts_lower is None or root.suffix.lower() in exts_lower:
                found_set.add(root)
        elif root.is_dir():
            for p_str, _ in _iter_dir_entries(str(root), root.name, exts_lower):
                found_set.add(Path(p_str))
    return sorted(found_set)


# ---------------------------------------------------------------------------
# Shared Python AST lexical-scope alias resolution helpers (SP-3 & PY-2)
# ---------------------------------------------------------------------------

def _py_extract_target_names(node: ast.AST, out: Set[str]) -> None:
    stack: List[ast.AST] = [node]
    while stack:
        cur = stack.pop()
        if isinstance(cur, ast.Name):
            out.add(cur.id)
        elif isinstance(cur, (ast.Tuple, ast.List)):
            stack.extend(cur.elts)
        elif isinstance(cur, ast.Starred):
            stack.append(cur.value)


def _py_collect_namedexpr_targets(expr: ast.AST, out: Set[str]) -> None:
    """Collect walrus (`:=`) targets evaluated in the enclosing scope (including lambda defaults, excluding bodies)."""
    stack: List[ast.AST] = [expr]
    while stack:
        cur = stack.pop()
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(cur, ast.Lambda):
            largs = cur.args
            if largs.defaults:
                stack.extend(largs.defaults)
            for d in largs.kw_defaults:
                if d is not None:
                    stack.append(d)
            continue
        if isinstance(cur, ast.NamedExpr) and isinstance(cur.target, ast.Name):
            out.add(cur.target.id)
        stack.extend(ast.iter_child_nodes(cur))


def _py_collect_fn_header_namedexprs(st: ast.AST, out: Set[str]) -> None:
    """Collect definition-time walrus (`:=`) targets in a FunctionDef/AsyncFunctionDef header."""
    for dec in getattr(st, "decorator_list", ()):
        _py_collect_namedexpr_targets(dec, out)
    fn_args = getattr(st, "args", None)
    if fn_args is not None:
        for d in fn_args.defaults:
            _py_collect_namedexpr_targets(d, out)
        for d in fn_args.kw_defaults:
            if d is not None:
                _py_collect_namedexpr_targets(d, out)
        if not getattr(st, "type_params", ()):
            for arg_list in (fn_args.posonlyargs, fn_args.args, fn_args.kwonlyargs):
                for a in arg_list:
                    if a.annotation is not None:
                        _py_collect_namedexpr_targets(a.annotation, out)
            if fn_args.vararg is not None and fn_args.vararg.annotation is not None:
                _py_collect_namedexpr_targets(fn_args.vararg.annotation, out)
            if fn_args.kwarg is not None and fn_args.kwarg.annotation is not None:
                _py_collect_namedexpr_targets(fn_args.kwarg.annotation, out)
    ret = getattr(st, "returns", None)
    if ret is not None and not getattr(st, "type_params", ()):
        _py_collect_namedexpr_targets(ret, out)


def py_collect_scope_decls(stmts: Sequence[ast.stmt]) -> Tuple[Set[str], Set[str]]:
    """Collect `global` and `nonlocal` names declared directly in a scope (not entering nested defs/classes)."""
    globals_set: Set[str] = set()
    nonlocals_set: Set[str] = set()
    stack: List[ast.stmt] = list(stmts)
    while stack:
        st = stack.pop()
        if isinstance(st, ast.Global):
            globals_set.update(st.names)
        elif isinstance(st, ast.Nonlocal):
            nonlocals_set.update(st.names)
        elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        else:
            for attr in ("body", "orelse", "finalbody"):
                sub = getattr(st, attr, None)
                if isinstance(sub, list):
                    stack.extend(sub)
            if isinstance(st, ast.Try) or (hasattr(ast, "TryStar") and isinstance(st, getattr(ast, "TryStar"))):
                for h in st.handlers:
                    stack.extend(h.body)
            if hasattr(ast, "Match") and isinstance(st, getattr(ast, "Match")):
                for c in st.cases:
                    stack.extend(c.body)
    return globals_set, nonlocals_set


def _py_extract_match_pattern_names(pattern: ast.AST, out: Set[str]) -> None:
    """Collect variable names bound by Python 3.10+ `match` case patterns (MatchAs, MatchStar, MatchMapping.rest)."""
    stack: List[ast.AST] = [pattern]
    while stack:
        cur = stack.pop()
        name = getattr(cur, "name", None)
        if isinstance(name, str) and name:
            out.add(name)
        rest = getattr(cur, "rest", None)
        if isinstance(rest, str) and rest:
            out.add(rest)
        stack.extend(ast.iter_child_nodes(cur))


def _py_collect_scope_bound_names(stmts: Sequence[ast.stmt], fn_args: Optional[ast.arguments]) -> Set[str]:
    """Lazily collect local variable bindings inside a function scope for `nonlocal` target lookup."""
    bound: Set[str] = set()
    if fn_args is not None:
        for arg_list in (fn_args.posonlyargs, fn_args.args, fn_args.kwonlyargs):
            for a in arg_list:
                bound.add(a.arg)
        if fn_args.vararg is not None:
            bound.add(fn_args.vararg.arg)
        if fn_args.kwarg is not None:
            bound.add(fn_args.kwarg.arg)

    stack: List[ast.stmt] = list(stmts)
    while stack:
        st = stack.pop()
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            bound.add(st.name)
            _py_collect_fn_header_namedexprs(st, bound)
            continue
        if isinstance(st, ast.ClassDef):
            bound.add(st.name)
            for dec in st.decorator_list:
                _py_collect_namedexpr_targets(dec, bound)
            for base_expr in st.bases:
                _py_collect_namedexpr_targets(base_expr, bound)
            for kw in st.keywords:
                _py_collect_namedexpr_targets(kw.value, bound)
            continue
        if isinstance(st, ast.Assign):
            for t in st.targets:
                _py_extract_target_names(t, bound)
                _py_collect_namedexpr_targets(t, bound)
            _py_collect_namedexpr_targets(st.value, bound)
        elif isinstance(st, ast.AnnAssign):
            if st.value is not None or st.simple:
                _py_extract_target_names(st.target, bound)
            _py_collect_namedexpr_targets(st.target, bound)
            _py_collect_namedexpr_targets(st.annotation, bound)
            if st.value is not None:
                _py_collect_namedexpr_targets(st.value, bound)
        elif isinstance(st, ast.AugAssign):
            _py_extract_target_names(st.target, bound)
            _py_collect_namedexpr_targets(st.target, bound)
            _py_collect_namedexpr_targets(st.value, bound)
        elif isinstance(st, ast.Delete):
            for t in st.targets:
                _py_extract_target_names(t, bound)
                _py_collect_namedexpr_targets(t, bound)
        elif hasattr(ast, "TypeAlias") and isinstance(st, getattr(ast, "TypeAlias")):
            _py_extract_target_names(st.name, bound)  # type: ignore[attr-defined]
        elif isinstance(st, ast.Import):
            for alias in st.names:
                bound.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(st, ast.ImportFrom):
            for alias in st.names:
                if alias.name != "*":
                    bound.add(alias.asname or alias.name)
        elif isinstance(st, (ast.For, ast.AsyncFor)):
            _py_extract_target_names(st.target, bound)
            _py_collect_namedexpr_targets(st.target, bound)
            _py_collect_namedexpr_targets(st.iter, bound)
            stack.extend(st.body)
            stack.extend(st.orelse)
        elif isinstance(st, (ast.With, ast.AsyncWith)):
            for item in st.items:
                _py_collect_namedexpr_targets(item.context_expr, bound)
                if item.optional_vars is not None:
                    _py_extract_target_names(item.optional_vars, bound)
                    _py_collect_namedexpr_targets(item.optional_vars, bound)
            stack.extend(st.body)
        elif isinstance(st, (ast.If, ast.While)):
            _py_collect_namedexpr_targets(st.test, bound)
            stack.extend(st.body)
            stack.extend(st.orelse)
        elif isinstance(st, ast.Try) or (hasattr(ast, "TryStar") and isinstance(st, getattr(ast, "TryStar"))):
            stack.extend(st.body)
            for h in st.handlers:
                if h.type is not None:
                    _py_collect_namedexpr_targets(h.type, bound)
                if h.name:
                    bound.add(h.name)
                stack.extend(h.body)
            stack.extend(st.orelse)
            stack.extend(st.finalbody)
        elif hasattr(ast, "Match") and isinstance(st, getattr(ast, "Match")):
            _py_collect_namedexpr_targets(st.subject, bound)  # type: ignore[attr-defined]
            for c in st.cases:  # type: ignore[attr-defined]
                _py_extract_match_pattern_names(c.pattern, bound)
                if c.guard is not None:
                    _py_collect_namedexpr_targets(c.guard, bound)
                stack.extend(c.body)
        else:
            for child in ast.iter_child_nodes(st):
                _py_collect_namedexpr_targets(child, bound)
    return bound


def py_is_class_scope(scope: List[object]) -> bool:
    """Return True if `scope` represents a Python `ClassDef` body scope."""
    raw_info = scope[5]
    return isinstance(raw_info, tuple) and len(raw_info) == 3 and raw_info[0] == "class"


def py_scope_owned_names(scope: List[object]) -> Set[str]:
    """Lazily return local variable names bound directly in `scope` (excluding `global`/`nonlocal`)."""
    cached = scope[6]
    if cached is not None:
        return cached  # type: ignore[return-value]
    raw_info = scope[5]
    if raw_info is None:
        owned: Set[str] = set()
    else:
        if isinstance(raw_info, tuple) and len(raw_info) == 3 and raw_info[0] == "class":
            stmts, fn_args = raw_info[1], raw_info[2]  # type: ignore[misc]
        else:
            stmts, fn_args = raw_info  # type: ignore[misc]
        owned = _py_collect_scope_bound_names(stmts, fn_args)
        if scope[3]:
            owned -= scope[3]  # type: ignore[operator]
        if scope[4]:
            owned -= scope[4]  # type: ignore[operator]
    scope[6] = owned
    return owned


def py_target_scope_for_binding(
    alias_name: str,
    cur_scope: List[object],
    module_scope: List[object],
) -> List[object]:
    """Resolve the true owning lexical scope for an import binding, honoring `global` and `nonlocal`."""
    g_names = cur_scope[3]
    if g_names and alias_name in g_names:  # type: ignore[operator]
        return module_scope
    nl_names = cur_scope[4]
    if nl_names and alias_name in nl_names:  # type: ignore[operator]
        anc: Optional[List[object]] = cur_scope[0]  # type: ignore[assignment]
        while anc is not None and anc is not module_scope:
            if alias_name in py_scope_owned_names(anc):
                return anc
            anc = anc[0]  # type: ignore[assignment]
        parent = cur_scope[0]
        return parent if isinstance(parent, list) else module_scope
    return cur_scope


# ---------------------------------------------------------------------------
# Canonical workflow-embedded Python heredoc extractor (PY-1, PY-2, SP-3, E2E)
# ---------------------------------------------------------------------------

WORKFLOW_PYTHON_REQUIRED_PATHS = frozenset({
    ".github/workflows/release-pipeline-trigger.yml",
    ".github/workflows/issues-pipeline-trigger.yml",
})

_YAML_RUN_BLOCK_RE = re.compile(
    r"^(?P<lead>[ \t]*)(?P<dash>-[ \t]+)?run[ \t]*:[ \t]*(?P<style>[|>])"
    r"(?:(?P<chomp>[+-])(?P<indent>[1-9]?)|(?P<indent2>[1-9])(?P<chomp2>[+-]?)|)[ \t]*(?:#.*)?$"
)
_WORKFLOW_PY_HEREDOC_START_RE = re.compile(
    r"^[ \t]*(?:[^#\r\n]*?(?:\s|[;&|(`$]))?(?:[^\s#\"'`;|&()<>]*[/\\])?python(?:3(?:\.\d+)?)?(?:\.exe)?\b"
    r"[^\r\n#]*?<<(?P<strip>-?)[ \t]*"
    r"(?:'(?P<sq>[A-Za-z0-9_.-]+)'|\"(?P<dq>[A-Za-z0-9_.-]+)\"|\\(?P<esc>[A-Za-z0-9_.-]+)|(?P<bare>[A-Za-z0-9_.-]+))"
    r"(?:\s|[;|&><)]|$)"
)


def _extract_bash_heredocs_from_shell_lines(
    shell_lines: Sequence[Tuple[int, str]],
    blocks: List[Tuple[int, str]],
    errors: List[Tuple[int, str]],
) -> None:
    """Extract Python heredocs from YAML-dedented shell lines using exact Bash `<<` / `<<-` rules."""
    m_len = len(shell_lines)
    k = 0
    while k < m_len:
        open_ln, sline = shell_lines[k]
        stripped = sline.lstrip(" \t")
        if not stripped or stripped.startswith("#"):
            k += 1
            continue
        hm = _WORKFLOW_PY_HEREDOC_START_RE.match(sline)
        if not hm:
            k += 1
            continue

        strip_tabs = hm.group("strip") == "-"
        delim = hm.group("sq") or hm.group("dq") or hm.group("esc") or hm.group("bare") or ""
        found_j = -1
        for j in range(k + 1, m_len):
            cand = shell_lines[j][1]
            if (cand.lstrip("\t") == delim) if strip_tabs else (cand == delim):
                found_j = j
                break
        if found_j < 0:
            prefix = "<<-" if strip_tabs else "<<"
            errors.append((open_ln, f"Unterminated Python heredoc `{prefix}{delim}` in workflow YAML"))
            break

        body_start_ln = shell_lines[k + 1][0] if (k + 1) < found_j else (open_ln + 1)
        raw_body_lines = [shell_lines[t][1] for t in range(k + 1, found_j)]
        py_lines = [ln.lstrip("\t") for ln in raw_body_lines] if strip_tabs else raw_body_lines
        py_src = "\n".join(py_lines)
        if not py_src.strip():
            errors.append((body_start_ln, f"Embedded Python heredoc `<<{delim}` in workflow YAML is empty"))
        else:
            blocks.append((body_start_ln, py_src.rstrip("\n") + "\n"))
        k = found_j + 1


def extract_workflow_python_heredocs(
    yml_text: str,
    *,
    require_heredoc: bool = False,
) -> Tuple[List[Tuple[int, str]], List[Tuple[int, str]]]:
    """Extract embedded Python heredoc script blocks from a GitHub Actions workflow YAML.

    Strips the YAML `run: |` block-scalar indentation consistently across the entire shell script,
    then applies exact Bash `<<` / `<<-` delimiter semantics while preserving Python source
    indentation verbatim (so misaligned terminators or indented Python bodies fail closed).

    Returns `(blocks, errors)` where:
      - `blocks` is a list of `(start_line_1based, exact_python_source)` tuples.
      - `errors` is a list of `(line_1based, error_message)` tuples (unterminated, empty,
        or missing/multiple blocks when `require_heredoc=True`).
    """
    normalized = yml_text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")
    n = len(lines)
    blocks: List[Tuple[int, str]] = []
    errors: List[Tuple[int, str]] = []

    idx = 0
    while idx < n:
        line = lines[idx]
        rm = _YAML_RUN_BLOCK_RE.match(line)
        if rm:
            key_indent = len(rm.group("lead")) + (len(rm.group("dash")) if rm.group("dash") else 0)
            raw_ind = rm.group("indent") or rm.group("indent2") or ""
            explicit_indent = int(raw_ind) if raw_ind else 0
            block_end = idx + 1
            while block_end < n:
                cur_ln = lines[block_end]
                if cur_ln.strip(" ") == "":
                    block_end += 1
                    continue
                lead_sp = len(cur_ln) - len(cur_ln.lstrip(" "))
                if lead_sp > key_indent:
                    block_end += 1
                    continue
                break

            raw_slice = [(j + 1, lines[j]) for j in range(idx + 1, block_end)]
            if explicit_indent > 0:
                block_indent = key_indent + explicit_indent
            else:
                block_indent = 0
                for _, raw_ln in raw_slice:
                    if raw_ln.strip(" ") != "":
                        block_indent = len(raw_ln) - len(raw_ln.lstrip(" "))
                        break

            shell_lines: List[Tuple[int, str]] = []
            bad_yaml_indent = False
            for yaml_ln, raw_ln in raw_slice:
                if raw_ln.strip(" ") == "":
                    shell_lines.append((yaml_ln, raw_ln[block_indent:] if len(raw_ln) >= block_indent else ""))
                else:
                    lead_sp = len(raw_ln) - len(raw_ln.lstrip(" "))
                    if lead_sp < block_indent:
                        bad_yaml_indent = True
                        errors.append(
                            (
                                yaml_ln,
                                f"Workflow YAML block scalar line indentation ({lead_sp}) is less than block indentation ({block_indent})",
                            )
                        )
                        shell_lines.append((yaml_ln, raw_ln))
                    else:
                        shell_lines.append((yaml_ln, raw_ln[block_indent:]))

            if rm.group("style") == ">":
                for yaml_ln, sline in shell_lines:
                    stripped = sline.lstrip(" \t")
                    if stripped and not stripped.startswith("#") and _WORKFLOW_PY_HEREDOC_START_RE.match(sline):
                        errors.append(
                            (
                                yaml_ln,
                                "Folded YAML scalar (`run: >`) cannot safely host a Bash Python heredoc; use literal `run: |`",
                            )
                        )
                        break
            elif not bad_yaml_indent:
                _extract_bash_heredocs_from_shell_lines(shell_lines, blocks, errors)
            idx = block_end
            continue

        stripped = line.lstrip(" \t")
        if stripped and not stripped.startswith("#") and _WORKFLOW_PY_HEREDOC_START_RE.match(line):
            base_indent = len(line) - len(line.lstrip(" "))
            fallback_slice: List[Tuple[int, str]] = []
            end_j = idx
            while end_j < n:
                raw_ln = lines[end_j]
                if raw_ln.strip(" ") == "":
                    fallback_slice.append((end_j + 1, ""))
                else:
                    lead_sp = len(raw_ln) - len(raw_ln.lstrip(" "))
                    if end_j > idx and lead_sp < base_indent:
                        break
                    fallback_slice.append((end_j + 1, raw_ln[min(base_indent, lead_sp) :]))
                end_j += 1
            _extract_bash_heredocs_from_shell_lines(fallback_slice, blocks, errors)
            idx = end_j
            continue

        idx += 1

    if require_heredoc:
        if not blocks and not errors:
            errors.append(
                (
                    1,
                    "Expected an embedded Python heredoc (`python3 - <<'PY' ... PY`) in workflow YAML, but none was found",
                )
            )
        elif len(blocks) > 1:
            errors.append(
                (
                    blocks[1][0],
                    f"Expected exactly 1 embedded Python heredoc in workflow YAML, found {len(blocks)}",
                )
            )

    return blocks, errors


def py_scope_bind_mod(scope: List[object], alias_name: str, mod_name: str) -> None:
    mods = scope[1]
    if mods is None:
        mods = {}
        scope[1] = mods
    bucket = mods.get(alias_name)  # type: ignore[union-attr]
    if bucket is None:
        mods[alias_name] = [mod_name]  # type: ignore[index]
    elif mod_name not in bucket:
        bucket.append(mod_name)


def py_scope_bind_sym(scope: List[object], alias_name: str, entry: Any) -> None:
    syms = scope[2]
    if syms is None:
        syms = {}
        scope[2] = syms
    bucket = syms.get(alias_name)  # type: ignore[union-attr]
    if bucket is None:
        syms[alias_name] = [entry]  # type: ignore[index]
    elif entry not in bucket:
        bucket.append(entry)


# ---------------------------------------------------------------------------
# Shared canonical living-documentation policy helpers (RH-5, workflow_config, release_pipeline_docs)
# ---------------------------------------------------------------------------

FORBIDDEN_DOC_EXACT = frozenset({"docs/decisions.md", "docs/tech-debt.md"})
FORBIDDEN_DOC_PREFIXES: Tuple[str, ...] = (
    ".agents/",
    ".claude/",
    ".github/",
    "docs/specs/",
    "docs/reviews/",
    "docs/references/",
    "tests/playtest/",
    "source/",
    "config/",
    "content/",
    "staging/",
    "build/",
    "tools/",
)
_DOC_POLICY_WIN_DRIVE_RE = re.compile(r"^[A-Za-z]:")


def canonicalize_doc_policy_path(raw: object) -> Optional[str]:
    """Validate and canonicalize a doc-policy repo-relative path (rejects ./, //, \\, .., C:)."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = raw.strip()
    if "\\" in s or "\x00" in s or s.startswith("/") or "//" in s or _DOC_POLICY_WIN_DRIVE_RE.match(s):
        return None
    if Path(s).is_absolute():
        return None
    is_dir = s.endswith("/")
    raw_parts = s.rstrip("/").split("/")
    if not raw_parts or any(p in ("", ".", "..") for p in raw_parts):
        return None
    norm = posixpath.normpath("/".join(raw_parts))
    if norm in ("", ".", "..") or norm.startswith("../"):
        return None
    return f"{norm}/" if is_dir else norm


def is_forbidden_doc_path(raw: object) -> bool:
    """Return True if raw is invalid or falls under a hardcoded immutable/protected doc path."""
    norm = canonicalize_doc_policy_path(raw)
    if norm is None:
        return True
    low = norm.lower()
    return low in FORBIDDEN_DOC_EXACT or any(low.startswith(p) for p in FORBIDDEN_DOC_PREFIXES)
