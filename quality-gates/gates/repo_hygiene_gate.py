"""Deterministic Repository Hygiene Gate (RH-1 .. RH-5) for The Winds of Murim (UE5)."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import fnmatch
import json
import os
import posixpath
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from .common import (
    CPP_EXTS,
    FORBIDDEN_DOC_EXACT,
    FORBIDDEN_DOC_PREFIXES,
    GateReport,
    canonicalize_doc_policy_path,
    run_cmd,
)
from .scan_context import (
    ScanContext,
    ctx_changed_files as _ctx_changed_files,
    ctx_deleted_files as _ctx_deleted_files,
    ctx_is_git_repo as _ctx_is_git_repo,
    ctx_load_waivers as _ctx_load_waivers,
    ctx_ls_files as _ctx_ls_files,
    ctx_read_bytes,
    ctx_rev_parse as _ctx_rev_parse,
)

# Text file extensions inspected for merge conflict markers and encoding hygiene.
TEXT_EXTS: Set[str] = {
    ".md", ".cs", ".json", ".xml", ".ini", ".uproject", ".uplugin",
    ".sh", ".ps1", ".bat", ".cmd", ".py", ".js", ".ts", ".yml", ".yaml",
    ".txt", ".cfg", ".usf", ".ush", ".hlsl", ".html", ".css", ".toml",
    ".csv", ".tsv", ".gitattributes", ".gitignore",
} | CPP_EXTS

EXTENSIONLESS_TEXT_NAMES: Set[str] = {
    "version", "makefile", "dockerfile", "license", "readme", "notices",
    ".gitattributes", ".gitignore", ".editorconfig", ".clang-format",
}

BOM_FORBIDDEN_EXTS: Set[str] = {".json", ".py", ".sh", ".yml", ".yaml"}

FORBIDDEN_DIR_SEGMENTS: Set[str] = {
    "binaries",
    "intermediate",
    "saved",
    "deriveddatacache",
    ".venv",
    "__pycache__",
}

FORBIDDEN_FILENAMES: Set[str] = {
    ".env.local",
    ".ds_store",
    "thumbs.db",
}

FORBIDDEN_EXTS: Set[str] = {".pdb", ".pyc", ".pyo"}

# Pre-existing historical large non-LFS artifacts tracked on main prior to RH-3 introduction.
# Grandfathered ONLY during unscoped full-repo scans (reported in report.notes); any new or
# modified occurrence in diff (--base/--head) or explicit --paths scans is still flagged HIGH.
LEGACY_OVERSIZED_NON_LFS_FILES: Set[str] = {
    "ArtSource/Raw3D/Rocks/Raw_Rock_Cliff_01.ply",
    "docs/references/v0.2.1/v0.2.1-look-lock.pdf",
    "docs/references/v0.2.2/v0.2.2-look-lock.pdf",
}

WINDOWS_RESERVED_NAMES: Set[str] = {
    "con", "prn", "aux", "nul",
    "com1", "com2", "com3", "com4", "com5", "com6", "com7", "com8", "com9",
    "lpt1", "lpt2", "lpt3", "lpt4", "lpt5", "lpt6", "lpt7", "lpt8", "lpt9",
}
WINDOWS_ILLEGAL_CHARS_RE = re.compile(r'[<>:"|?*\x00-\x1f]')

CONFLICT_OPEN_RE = re.compile(r"^<<<<<<< [^\r\n]+$")
CONFLICT_SEP_RE = re.compile(r"^=======$")
CONFLICT_CLOSE_RE = re.compile(r"^>>>>>>> [^\r\n]+$")

MERGE_TREE_STAGE_RE = re.compile(r"^\d{6}\s+[0-9a-fA-F]{40,64}\s+[123]\t(.+)$")
MERGE_TREE_CONFLICT_RE = re.compile(r"^CONFLICT\s*\([^)]*\):.*?\bin\s+(.+)$")

KEBAB_CASE_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
LFS_POINTER_HEADER = b"version https://git-lfs.github.com/spec/v1"
LFS_MAX_POINTER_BYTES = 1024

_GIT_CONTEXT_ENV_KEYS = frozenset(
    {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR"}
)


# ---------------------------------------------------------------------------
# Optional GateContext (ctx) duck-typed adapters
# ---------------------------------------------------------------------------

def _git_clean_env() -> Optional[Dict[str, str]]:
    if any(k in os.environ for k in _GIT_CONTEXT_ENV_KEYS):
        return {k: v for k, v in os.environ.items() if k not in _GIT_CONTEXT_ENV_KEYS}
    return None


def _ctx_read_bytes(fp: Path, ctx: object, cache: Dict[Path, bytes]) -> bytes:
    if isinstance(ctx, ScanContext):
        return ctx.read_bytes(fp)
    if fp in cache:
        return cache[fp]
    data = ctx_read_bytes(fp, ctx)
    cache[fp] = data
    return data


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _suffix_lower_str(name: str) -> str:
    dot = name.rfind(".")
    if dot <= 0 or dot == len(name) - 1:
        return ""
    if name[dot - 1] == ".":
        return Path(name).suffix.lower()
    return name[dot:].lower()


def _is_text_path(rel: str) -> bool:
    slash = rel.rfind("/")
    name = rel[slash + 1 :] if slash != -1 else rel
    if _suffix_lower_str(name) in TEXT_EXTS:
        return True
    return name.lower() in EXTENSIONLESS_TEXT_NAMES


def _rel_posix(fp: Path, repo: Path) -> str:
    try:
        return fp.relative_to(repo).as_posix()
    except ValueError:
        return fp.as_posix()


def _walk_dir_all(root: Path, repo: Path) -> List[str]:
    found: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d != ".git")
        for fn in sorted(filenames):
            found.append(_rel_posix(Path(dirpath) / fn, repo))
    return found


def _collect_targets(
    repo: Path,
    base: Optional[str],
    head: Optional[str],
    paths: Optional[Sequence[str]],
    ctx: object,
    report: GateReport,
) -> Tuple[List[str], bool, bool, Optional[str], Optional[str]]:
    """Return (target_rel_paths, is_git_diff_mode, is_full_repo_mode, base_sha, head_sha)."""
    if base or head:
        if not (base and head):
            report.add_blocked("Both --base and --head are required for git diff mode.")
            return [], False, False, None, None
        if base.startswith("-") or head.startswith("-"):
            report.add_blocked(f"Invalid git revision(s) starting with '-': base={base}, head={head}")
            return [], False, False, None, None
        if isinstance(ctx, ScanContext) and (
            base not in ctx._rev_parse_cache or head not in ctx._rev_parse_cache
        ):
            ctx.prewarm_refs([base, head])
        if not _ctx_is_git_repo(repo, ctx):
            report.add_blocked(f"Not a git repository: {repo}")
            return [], False, False, None, None
        base_sha = _ctx_rev_parse(repo, base, ctx)
        head_sha = _ctx_rev_parse(repo, head, ctx)
        if not base_sha or not head_sha or base_sha.startswith("-") or head_sha.startswith("-"):
            report.add_blocked(f"Invalid git revision(s): base={base}, head={head}")
            return [], False, False, None, None
        changed = _ctx_changed_files(repo, base, head, ctx)
        if changed is None:
            report.add_blocked(f"Failed to compute git diff {base}...{head}")
            return [], False, False, None, None
        rels = sorted({c.replace("\\", "/") for c in changed if c.strip()})
        return rels, True, False, base_sha, head_sha

    if paths:
        rels_set: Set[str] = set()
        for raw in paths:
            # Collapse leading double-slashes (e.g. "//.agents/x") to avoid Windows UNC network lookups.
            cleaned_raw = raw
            if cleaned_raw.startswith(("//", "\\\\")):
                cleaned_raw = cleaned_raw.lstrip("/\\")
            p = Path(cleaned_raw)
            full = p if p.is_absolute() else (repo / p)
            try:
                is_file = full.is_file()
                is_dir = False if is_file else full.is_dir()
            except OSError:
                is_file = False
                is_dir = False
            if is_file:
                rels_set.add(_rel_posix(full, repo))
            elif is_dir:
                rels_set.update(_walk_dir_all(full, repo))
            else:
                # Preserve non-existent path string so RH-2 / RH-4 can still inspect path segments if passed
                rel_raw = cleaned_raw.replace("\\", "/")
                while rel_raw.startswith("./"):
                    rel_raw = rel_raw[2:]
                rels_set.add(rel_raw.lstrip("/"))
        return sorted(rels_set), False, False, None, None

    # Full-repo mode
    if _ctx_is_git_repo(repo, ctx):
        tracked = _ctx_ls_files(repo, ctx)
        if tracked is not None:
            return sorted(set(tracked)), False, True, None, None

    return sorted(set(_walk_dir_all(repo, repo))), False, True, None, None


# ---------------------------------------------------------------------------
# .gitattributes LFS matcher
# ---------------------------------------------------------------------------

def parse_gitattributes_lfs_rules(gitattributes_path: Path) -> List[Tuple[str, bool]]:
    """Parse .gitattributes into ordered (pattern, is_lfs) rules honoring later overrides."""
    if not gitattributes_path.is_file():
        return []
    rules: List[Tuple[str, bool]] = []
    text = gitattributes_path.read_text(encoding="utf-8", errors="replace")
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith('"'):
            end_q = line.find('"', 1)
            if end_q == -1:
                continue
            pattern = line[1:end_q]
            attrs = line[end_q + 1 :].split()
        else:
            parts = line.split()
            if len(parts) < 2:
                continue
            pattern = parts[0]
            attrs = parts[1:]

        lfs_state: Optional[bool] = None
        for tok in attrs:
            if tok == "filter=lfs":
                lfs_state = True
            elif tok in ("-filter", "!filter") or tok.startswith("filter="):
                lfs_state = False
        if lfs_state is not None:
            rules.append((pattern.replace("\\", "/"), lfs_state))
    return rules


class _LfsMatcher:
    """Compiled .gitattributes LFS matcher honoring last-matching-rule precedence."""

    def __init__(self, rules: Sequence[Tuple[str, bool]]) -> None:
        self.rules = list(rules)
        self._prefix_suffix_map: Dict[str, bool] = {}
        self._tail_compiled: List[Tuple[bool, Optional[str], re.Pattern[str], bool]] = []
        in_prefix = True
        for pattern, is_lfs in rules:
            pat = pattern.lstrip("/")
            is_basename = "/" not in pat
            # Fast-path simple single-dot `*.ext` basename patterns
            simple_suffix: Optional[str] = None
            if is_basename and pat.startswith("*.") and not any(c in pat[2:] for c in "*?[]"):
                simple_suffix = pat[1:]  # e.g. ".png"
            if in_prefix and simple_suffix is not None and "." not in pat[2:]:
                self._prefix_suffix_map[simple_suffix] = is_lfs
                continue
            in_prefix = False
            rx = re.compile(fnmatch.translate(pat))
            self._tail_compiled.append((is_basename, simple_suffix, rx, is_lfs))

    def is_lfs(self, rel_posix: str) -> bool:
        state = False
        if self._prefix_suffix_map:
            slash = rel_posix.rfind("/")
            name = rel_posix[slash + 1 :] if slash != -1 else rel_posix
            dot = name.rfind(".")
            if dot != -1:
                val = self._prefix_suffix_map.get(name[dot:])
                if val is not None:
                    state = val
        if not self._tail_compiled:
            return state
        basename: Optional[str] = None
        for is_basename, simple_suffix, rx, is_lfs in self._tail_compiled:
            if simple_suffix is not None:
                if rel_posix.endswith(simple_suffix):
                    state = is_lfs
            elif is_basename:
                if basename is None:
                    basename = rel_posix.rsplit("/", 1)[-1]
                if rx.match(basename):
                    state = is_lfs
            else:
                if rx.match(rel_posix):
                    state = is_lfs
        return state


def is_lfs_tracked(rel_posix: str, rules: Sequence[Tuple[str, bool]]) -> bool:
    return _LfsMatcher(rules).is_lfs(rel_posix)


def _is_valid_lfs_pointer(blob: bytes) -> bool:
    return (
        blob.startswith(LFS_POINTER_HEADER)
        and b"oid sha256:" in blob
        and b"size " in blob
    )


def _query_git_blobs(
    repo: Path,
    head: str,
    rels: Sequence[str],
    lfs_matcher: _LfsMatcher,
    max_non_lfs_bytes: int,
) -> Tuple[List[Tuple[str, str, str, str]], List[str]]:
    """Pure-data worker for RH-3 blob inspection (safe to run concurrently with other git queries)."""
    if not rels:
        return [], []
    env = _git_clean_env()
    check_input = "".join(f"{head}:{rel}\n" for rel in rels).encode("utf-8")
    proc = subprocess.run(
        ["git", "cat-file", "--batch-check=%(objecttype) %(objectsize)"],
        cwd=str(repo),
        env=env,
        input=check_input,
        capture_output=True,
        shell=False,
    )
    if proc.returncode != 0:
        return [], [
            f"RH-3: git cat-file --batch-check exited with code {proc.returncode}; skipped blob inspection."
        ]

    out_lines = proc.stdout.decode("utf-8", errors="replace").splitlines()
    findings: List[Tuple[str, str, str, str]] = []
    notes: List[str] = []
    pointer_candidates: List[str] = []

    for rel, line in zip(rels, out_lines):
        parts = line.split()
        if len(parts) < 2 or parts[0] != "blob":
            continue
        try:
            blob_size = int(parts[1])
        except ValueError:
            continue

        if lfs_matcher.is_lfs(rel):
            if blob_size == 0:
                # Per Git LFS spec, 0-byte files are stored as empty blobs rather than pointer files.
                continue
            if blob_size > LFS_MAX_POINTER_BYTES:
                findings.append(
                    (
                        "HIGH",
                        rel,
                        f"LFS-tracked file committed as raw {blob_size:,}-byte git blob instead of a Git LFS pointer.",
                        "Ensure Git LFS is installed (`git lfs install`), re-stage the file via LFS, and rewrite the branch commit.",
                    )
                )
            else:
                pointer_candidates.append(rel)
        else:
            if blob_size > max_non_lfs_bytes:
                findings.append(
                    (
                        "HIGH",
                        rel,
                        f"Non-LFS file is {blob_size:,} bytes (limit: {max_non_lfs_bytes:,} bytes).",
                        "Track large binary assets with Git LFS in `.gitattributes` or reduce the file size below the cap.",
                    )
                )

    if pointer_candidates:
        batch_input = "".join(f"{head}:{rel}\n" for rel in pointer_candidates).encode("utf-8")
        bproc = subprocess.run(
            ["git", "cat-file", "--batch"],
            cwd=str(repo),
            env=env,
            input=batch_input,
            capture_output=True,
            shell=False,
        )
        if bproc.returncode != 0:
            notes.append(
                f"RH-3: git cat-file --batch exited with code {bproc.returncode}; skipped LFS pointer body validation."
            )
            return findings, notes

        buf = bproc.stdout
        pos = 0
        buf_len = len(buf)
        for rel in pointer_candidates:
            nl = buf.find(b"\n", pos)
            if nl == -1:
                break
            hdr = buf[pos:nl].decode("utf-8", errors="replace").split()
            pos = nl + 1
            if len(hdr) >= 3 and hdr[1] == "blob":
                sz = int(hdr[2])
                content = buf[pos : pos + sz]
                pos += sz + 1  # skip trailing newline
                if not _is_valid_lfs_pointer(content):
                    findings.append(
                        (
                            "HIGH",
                            rel,
                            f"LFS-tracked file blob ({sz} bytes) is not a valid Git LFS pointer.",
                            "Re-add the file through Git LFS (`git add --renormalize`) so the git object stores an LFS pointer.",
                        )
                    )
            elif pos > buf_len:
                break

    return findings, notes


def _batch_inspect_git_blobs(
    repo: Path,
    head: str,
    rels: Sequence[str],
    lfs_matcher: _LfsMatcher,
    max_non_lfs_bytes: int,
    report: GateReport,
) -> int:
    """Inspect all target blobs at `<head>` using at most two batched `git cat-file` calls."""
    findings, notes = _query_git_blobs(repo, head, rels, lfs_matcher, max_non_lfs_bytes)
    report.notes.extend(notes)
    for sev, rel, msg, rem in findings:
        report.add_finding("RH-3", sev, rel, msg, rem)
    return len(findings)


# ---------------------------------------------------------------------------
# RH-1 merge-tree preflight
# ---------------------------------------------------------------------------

def _query_git_mergeability(
    repo: Path,
    base: str,
    head: str,
    base_sha: Optional[str] = None,
    head_sha: Optional[str] = None,
) -> Tuple[Optional[Tuple[int, str, str]], Optional[str]]:
    resolved_base = base_sha or base
    resolved_head = head_sha or head
    if resolved_base.startswith("-") or resolved_head.startswith("-"):
        return None, "RH-1: rejected git revision starting with '-'; skipped mergeability check."
    res = run_cmd(
        ["git", "-c", "core.quotepath=false", "merge-tree", "--write-tree", "--", resolved_base, resolved_head],
        cwd=repo,
    )
    return res, None


def _apply_git_mergeability(
    base: str,
    head: str,
    cmd_res: Optional[Tuple[int, str, str]],
    err_note: Optional[str],
    report: GateReport,
) -> Tuple[int, str]:
    if err_note is not None or cmd_res is None:
        if err_note:
            report.notes.append(err_note)
        return 0, "skipped"
    code, out, err = cmd_res
    if code == 0:
        return 0, "clean"
    if code == 1:
        conflicts: List[str] = []
        seen: Set[str] = set()
        for line in out.splitlines():
            sm = MERGE_TREE_STAGE_RE.match(line)
            if sm:
                p = sm.group(1).strip()
                if p not in seen:
                    seen.add(p)
                    conflicts.append(p)
                continue
            cm = MERGE_TREE_CONFLICT_RE.match(line)
            if cm:
                p = cm.group(1).strip()
                if p not in seen:
                    seen.add(p)
                    conflicts.append(p)
        conflict_summary = ", ".join(conflicts[:10]) if conflicts else "(see git merge-tree output)"
        if len(conflicts) > 10:
            conflict_summary += f" (+{len(conflicts) - 10} more)"
        loc = conflicts[0] if conflicts else f"{base}...{head}"
        report.add_finding(
            "RH-1",
            "HIGH",
            loc,
            f"Branch `{head}` has merge conflicts against `{base}` ({len(conflicts)} file(s): {conflict_summary}).",
            f"Merge or rebase `{base}` into `{head}` and resolve all conflicts before running PR review.",
        )
        return 1, "conflict"

    combined = f"{out}\n{err}".lower()
    if code == 129 or "unknown option" in combined or "unrecognized" in combined or "usage:" in combined:
        report.notes.append("RH-1: `git merge-tree --write-tree` unsupported by installed git; skipped mergeability check.")
        return 0, "skipped"

    report.notes.append(f"RH-1: `git merge-tree --write-tree` returned exit code {code}; skipped mergeability check.")
    return 0, "skipped"


def _check_git_mergeability(
    repo: Path,
    base: str,
    head: str,
    report: GateReport,
    base_sha: Optional[str] = None,
    head_sha: Optional[str] = None,
) -> Tuple[int, str]:
    cmd_res, err_note = _query_git_mergeability(repo, base, head, base_sha=base_sha, head_sha=head_sha)
    return _apply_git_mergeability(base, head, cmd_res, err_note, report)


# ---------------------------------------------------------------------------
# RH-5 agent skill mirror parity & orchestrator.json validation
# ---------------------------------------------------------------------------

def _matches_any_council_seat(config: Dict[str, object], coord: Dict[str, object]) -> bool:
    pipeline = config.get("releasePipeline") if isinstance(config.get("releasePipeline"), dict) else config.get("audit")
    if not isinstance(pipeline, dict):
        return False
    council = pipeline.get("council")
    if not isinstance(council, list):
        return False
    for seat in council:
        if not isinstance(seat, dict):
            continue
        if (
            seat.get("providerInstanceId") == coord.get("providerInstanceId")
            and seat.get("model") == coord.get("model")
            and (seat.get("options") or {}) == (coord.get("options") or {})
        ):
            return True
    return False


def _is_contained_existing_file(repo_root: Path, rel_path: object) -> bool:
    if not isinstance(rel_path, str) or not rel_path.strip():
        return False
    p = Path(rel_path)
    if p.is_absolute():
        return False
    resolved = (repo_root / p).resolve()
    return repo_root in resolved.parents and resolved.is_file()


def _is_contained_rel_path(repo_root: Path, rel_path: object) -> bool:
    if not isinstance(rel_path, str) or not rel_path.strip():
        return False
    p = Path(rel_path)
    if p.is_absolute():
        return False
    resolved = (repo_root / p).resolve()
    return repo_root in resolved.parents


def _validate_model_slot(slot: str, entry: object, errors: List[str]) -> None:
    if not isinstance(entry, dict):
        errors.append(f"{slot}: must be a JSON object")
        return
    provider = entry.get("providerInstanceId")
    if not isinstance(provider, str) or not provider.strip():
        errors.append(f"{slot}: missing or invalid providerInstanceId")
    model = entry.get("model")
    if not isinstance(model, str) or not model.strip():
        errors.append(f"{slot}: missing or invalid model")
    opts = entry.get("options")
    if not isinstance(opts, dict):
        errors.append(f"{slot}: options must be a JSON object")


_FORBIDDEN_DOC_EXACT = FORBIDDEN_DOC_EXACT
_FORBIDDEN_DOC_PREFIXES = FORBIDDEN_DOC_PREFIXES
_canonicalize_doc_policy_path = canonicalize_doc_policy_path


def _validate_doc_path_lists(
    pipeline_key: str,
    documentation: Dict[str, object],
    orch_errors: List[str],
) -> None:
    allowed_docs = documentation.get("allowedDocPaths")
    if allowed_docs is not None:
        if not isinstance(allowed_docs, list) or not allowed_docs:
            orch_errors.append(f"{pipeline_key}.documentation.allowedDocPaths must be a non-empty list.")
        else:
            for doc_p in allowed_docs:
                norm_dp = _canonicalize_doc_policy_path(doc_p)
                low_dp = norm_dp.lower() if norm_dp else ""
                bad_target = (
                    norm_dp is None
                    or low_dp in _FORBIDDEN_DOC_EXACT
                    or any(low_dp.startswith(fp) for fp in _FORBIDDEN_DOC_PREFIXES)
                    or (not norm_dp.endswith("/") and not low_dp.endswith(".md"))
                )
                if bad_target:
                    orch_errors.append(
                        f"{pipeline_key}.documentation.allowedDocPaths contains invalid or protected path `{doc_p}`."
                    )
    immut_docs = documentation.get("immutableDocPaths")
    if immut_docs is not None:
        if not isinstance(immut_docs, list) or any(_canonicalize_doc_policy_path(p) is None for p in immut_docs):
            orch_errors.append(
                f"{pipeline_key}.documentation.immutableDocPaths must be a list of canonical relative repo paths."
            )


def _validate_documentation_section(
    pipeline_key: str,
    documentation: object,
    repo_root: Path,
    orch_errors: List[str],
) -> None:
    if documentation is None:
        return
    if not isinstance(documentation, dict):
        orch_errors.append(f"{pipeline_key}.documentation must be a JSON object.")
        return
    _validate_model_slot(f"{pipeline_key}.documentation", documentation, orch_errors)
    if "fallback" in documentation:
        _validate_model_slot(
            f"{pipeline_key}.documentation.fallback", documentation.get("fallback"), orch_errors
        )
    if not _is_contained_existing_file(repo_root, documentation.get("rolePrompt")):
        orch_errors.append(
            f"{pipeline_key}.documentation.rolePrompt must point to an existing file inside repo root."
        )
    for bool_key in ("enabled", "readOnly", "allowNewDocs"):
        if bool_key in documentation and not isinstance(documentation.get(bool_key), bool):
            orch_errors.append(f"{pipeline_key}.documentation.{bool_key} must be a boolean.")
    if "maxRounds" in documentation:
        mr = documentation.get("maxRounds")
        if isinstance(mr, bool) or not isinstance(mr, int) or mr < 1:
            orch_errors.append(f"{pipeline_key}.documentation.maxRounds must be an integer >= 1.")
    _validate_doc_path_lists(pipeline_key, documentation, orch_errors)


def _check_agent_skills_and_orchestrator(
    repo: Path,
    ctx: object,
    bytes_cache: Dict[Path, bytes],
    report: GateReport,
    orch_deleted: bool = False,
) -> Tuple[int, str]:
    hits = 0
    repo_root = repo.resolve()
    agents_skills_dir = repo / ".agents" / "skills"
    claude_skills_dir = repo / ".claude" / "skills"

    agent_skills: Dict[str, Path] = {}
    if agents_skills_dir.is_dir():
        for sk in sorted(agents_skills_dir.glob("*/SKILL.md")):
            agent_skills[sk.parent.name] = sk

    claude_skills: Dict[str, Path] = {}
    if claude_skills_dir.is_dir():
        for sk in sorted(claude_skills_dir.glob("*/SKILL.md")):
            claude_skills[sk.parent.name] = sk

    all_skill_names = sorted(set(agent_skills.keys()) | set(claude_skills.keys()))
    for name in all_skill_names:
        a_path = agent_skills.get(name)
        c_path = claude_skills.get(name)
        if a_path is not None and c_path is None:
            hits += 1
            report.add_finding(
                "RH-5",
                "HIGH",
                f".agents/skills/{name}/SKILL.md",
                f"Skill `{name}` is missing its mirror at `.claude/skills/{name}/SKILL.md`.",
                f"Copy `.agents/skills/{name}/SKILL.md` to `.claude/skills/{name}/SKILL.md` byte-for-byte.",
            )
        elif c_path is not None and a_path is None:
            hits += 1
            report.add_finding(
                "RH-5",
                "HIGH",
                f".claude/skills/{name}/SKILL.md",
                f"Orphan Claude skill mirror `.claude/skills/{name}/SKILL.md` has no canonical `.agents/skills/{name}/SKILL.md`.",
                f"Remove the orphan mirror or create the canonical `.agents/skills/{name}/SKILL.md`.",
            )
        elif a_path is not None and c_path is not None:
            a_bytes = _ctx_read_bytes(a_path, ctx, bytes_cache)
            c_bytes = _ctx_read_bytes(c_path, ctx, bytes_cache)
            if a_bytes != c_bytes:
                hits += 1
                report.add_finding(
                    "RH-5",
                    "HIGH",
                    f".claude/skills/{name}/SKILL.md",
                    f"Skill mirror `.claude/skills/{name}/SKILL.md` differs from `.agents/skills/{name}/SKILL.md`.",
                    f"Sync `.claude/skills/{name}/SKILL.md` to match `.agents/skills/{name}/SKILL.md` byte-for-byte.",
                )

    orch_path = repo / ".agents" / "orchestrator.json"
    orch_errors: List[str] = []
    if not orch_path.is_file():
        if (repo / ".agents").is_dir() or orch_deleted:
            orch_errors.append("Missing required `.agents/orchestrator.json`.")
    else:
        try:
            raw = _ctx_read_bytes(orch_path, ctx, bytes_cache)
            config = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            orch_errors.append(f"Invalid JSON/UTF-8 in `.agents/orchestrator.json`: {exc}")
            config = None

        if config is not None and not isinstance(config, dict):
            orch_errors.append("`.agents/orchestrator.json` root must be a JSON object.")
            config = None

        if isinstance(config, dict):
            project = config.get("project")
            if not isinstance(project, dict) or not all(
                isinstance(project.get(k), str) and str(project.get(k)).strip()
                for k in ("name", "repository", "defaultBase")
            ):
                orch_errors.append("`project` must be a JSON object with non-empty `name`, `repository`, and `defaultBase`.")

            if "workspace" in config:
                workspace = config.get("workspace")
                if not isinstance(workspace, dict):
                    orch_errors.append("`workspace` must be a JSON object.")
                elif "toolConcurrency" in workspace:
                    tc = workspace.get("toolConcurrency")
                    if not isinstance(tc, dict):
                        orch_errors.append("`workspace.toolConcurrency` must be a JSON object.")
                    else:
                        tc_default = tc.get("default")
                        if type(tc_default) is not int or tc_default < 1:
                            orch_errors.append("`workspace.toolConcurrency.default` must be an integer >= 1.")
                        tc_hosts = tc.get("hosts")
                        if tc_hosts is not None:
                            if not isinstance(tc_hosts, dict):
                                orch_errors.append("`workspace.toolConcurrency.hosts` must be a JSON object.")
                            else:
                                for host_key, limit in tc_hosts.items():
                                    if not isinstance(host_key, str) or not host_key.strip():
                                        orch_errors.append(
                                            "`workspace.toolConcurrency.hosts` keys must be non-empty strings."
                                        )
                                    elif type(limit) is not int or limit < 1:
                                        orch_errors.append(
                                            f"`workspace.toolConcurrency.hosts.{host_key}` must be an integer >= 1."
                                        )

            workers = config.get("workers")
            if not isinstance(workers, dict) or not workers:
                orch_errors.append("`workers` must be a non-empty JSON object.")
            else:
                for role_id, entry in workers.items():
                    _validate_model_slot(f"workers.{role_id}", entry, orch_errors)
                    if isinstance(entry, dict) and "fallback" in entry:
                        _validate_model_slot(f"workers.{role_id}.fallback", entry.get("fallback"), orch_errors)
                    if isinstance(entry, dict) and not _is_contained_existing_file(repo_root, entry.get("rolePrompt")):
                        orch_errors.append(f"workers.{role_id}.rolePrompt must point to an existing file inside repo root.")

            pipeline_key = "releasePipeline" if "releasePipeline" in config else "audit"
            audit = config.get(pipeline_key)
            if not isinstance(audit, dict):
                orch_errors.append(f"`{pipeline_key}` must be a JSON object.")
            else:
                coord = audit.get("coordinator")
                _validate_model_slot(f"{pipeline_key}.coordinator", coord, orch_errors)

                council = audit.get("council")
                if not isinstance(council, list) or not council:
                    orch_errors.append(f"`{pipeline_key}.council` must be a non-empty list.")
                else:
                    seen_ids: Set[str] = set()
                    for idx, seat in enumerate(council):
                        seat_id = seat.get("id") if isinstance(seat, dict) else None
                        if not isinstance(seat_id, str) or not seat_id.strip():
                            orch_errors.append(f"{pipeline_key}.council[{idx}]: missing non-empty string `id`.")
                        elif seat_id in seen_ids:
                            orch_errors.append(f"{pipeline_key}.council.{seat_id}: duplicate council seat `id`.")
                        else:
                            seen_ids.add(seat_id)
                        _validate_model_slot(f"{pipeline_key}.council[{idx}]", seat, orch_errors)

                if isinstance(coord, dict) and str(coord.get("countsAsCouncilSeatMode", "auto")) == "auto":
                    expected = _matches_any_council_seat(config, coord)
                    if bool(coord.get("countsAsCouncilSeat")) != expected:
                        orch_errors.append(
                            f"{pipeline_key}.coordinator.countsAsCouncilSeat is out of sync (expected {expected} for mode 'auto')."
                        )

                gates = audit.get("gates")
                if (
                    not isinstance(gates, list)
                    or not gates
                    or any(not isinstance(g, str) or not KEBAB_CASE_RE.match(g) for g in gates)
                ):
                    orch_errors.append(f"`{pipeline_key}.gates` must be a non-empty list of kebab-case gate names.")

                dispatch_key = "dispatch" if "dispatch" in audit else "poller"
                dispatch_cfg = audit.get(dispatch_key)
                if "poller" in audit:
                    _validate_model_slot(f"{pipeline_key}.poller", audit.get("poller"), orch_errors)
                if not isinstance(dispatch_cfg, dict):
                    orch_errors.append(f"`{pipeline_key}.{dispatch_key}` must be a JSON object.")
                else:
                    allowed = dispatch_cfg.get("allowedAuthors")
                    if not isinstance(allowed, list) or not [
                        a for a in allowed if isinstance(a, str) and a.strip()
                    ]:
                        orch_errors.append(
                            f"`{pipeline_key}.{dispatch_key}.allowedAuthors` must be a non-empty list of non-empty strings."
                        )

                tech_debt = audit.get("techDebtFile")
                if not _is_contained_rel_path(repo_root, tech_debt):
                    orch_errors.append(f"`{pipeline_key}.techDebtFile` must be a relative path contained within repo root.")

                remediation = audit.get("remediation")
                if isinstance(remediation, dict):
                    for role_id, entry in remediation.items():
                        _validate_model_slot(f"{pipeline_key}.remediation.{role_id}", entry, orch_errors)
                        if isinstance(entry, dict) and "fallback" in entry:
                            _validate_model_slot(
                                f"{pipeline_key}.remediation.{role_id}.fallback", entry.get("fallback"), orch_errors
                            )
                        if isinstance(entry, dict) and not _is_contained_existing_file(
                            repo_root, entry.get("rolePrompt")
                        ):
                            orch_errors.append(
                                f"{pipeline_key}.remediation.{role_id}.rolePrompt must point to an existing file inside repo root."
                            )

                escalation = audit.get("escalation")
                if isinstance(escalation, dict):
                    _validate_model_slot(f"{pipeline_key}.escalation", escalation, orch_errors)
                    if "fallback" in escalation:
                        _validate_model_slot(f"{pipeline_key}.escalation.fallback", escalation.get("fallback"), orch_errors)
                    if not _is_contained_existing_file(repo_root, escalation.get("rolePrompt")):
                        orch_errors.append(
                            f"{pipeline_key}.escalation.rolePrompt must point to an existing file inside repo root."
                        )

                _validate_documentation_section(
                    pipeline_key, audit.get("documentation"), repo_root, orch_errors
                )

    for err in orch_errors:
        hits += 1
        report.add_finding(
            "RH-5",
            "HIGH",
            ".agents/orchestrator.json",
            err,
            "Fix `.agents/orchestrator.json` (or run `workflow_config.py validate`) so schema and rolePrompt paths are valid.",
        )

    return hits, f"Checked {len(all_skill_names)} skill mirror(s) and orchestrator.json; {hits} issue(s)"


# ---------------------------------------------------------------------------
# Main Gate Entrypoint
# ---------------------------------------------------------------------------

def run_repo_hygiene_gate(
    repo: Path,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    decisions_path: Optional[Path] = None,
    check_mergeability: bool = True,
    max_non_lfs_bytes: int = 5 * 1024 * 1024,
    ctx: object = None,
) -> GateReport:
    target_desc = (
        f"{base}...{head}"
        if (base and head)
        else (", ".join(paths) if paths else str(repo))
    )
    report = GateReport(
        gate="Repo Hygiene",
        target=target_desc,
        _finding_prefix="RH",
    )

    waivers = _ctx_load_waivers(repo, decisions_path, ctx)

    target_rels, is_git_diff, is_full_repo, base_sha, head_sha = _collect_targets(
        repo, base, head, paths, ctx, report
    )
    if report.blocked_reasons:
        report.add_check("RH-1", "Merge conflict markers & mergeability", "BLOCKED", "; ".join(report.blocked_reasons))
        return report

    deleted_rels: List[str] = []
    if is_git_diff and base and head:
        deleted_rels = sorted(
            {p.replace("\\", "/") for p in _ctx_deleted_files(repo, base, head, ctx) if p.strip()}
        )

    bytes_cache: Dict[Path, bytes] = {}
    repo_str = str(repo)
    lfs_rules = parse_gitattributes_lfs_rules(repo / ".gitattributes")
    lfs_matcher = _LfsMatcher(lfs_rules)

    # Launch independent git diff queries concurrently while scanning local files on main thread.
    git_pool: Optional[ThreadPoolExecutor] = None
    fut_merge = None
    fut_blobs = None
    fut_ls_tree = None
    if is_git_diff and head_sha:
        n_git_tasks = (1 if (check_mergeability and base and head) else 0) + (1 if target_rels else 0) + 1
        git_pool = ThreadPoolExecutor(max_workers=min(3, n_git_tasks))
        if check_mergeability and base and head:
            fut_merge = git_pool.submit(_query_git_mergeability, repo, base, head, base_sha, head_sha)
        if target_rels:
            fut_blobs = git_pool.submit(
                _query_git_blobs, repo, head_sha, target_rels, lfs_matcher, max_non_lfs_bytes
            )
        fut_ls_tree = git_pool.submit(
            run_cmd,
            ["git", "-c", "core.quotepath=false", "ls-tree", "-r", "--name-only", "--", head_sha],
            repo,
        )

    try:
        text_items: List[Tuple[str, Path]] = []
        for rel in target_rels:
            if _is_text_path(rel) and os.path.isfile(os.path.join(repo_str, rel)):
                text_items.append((rel, repo / rel))

        # ------------------------------------------------------------------
        # RH-1: Merge conflict markers & mergeability preflight
        # ------------------------------------------------------------------
        rh1_hits = 0
        text_bytes_list: List[Tuple[str, bytes]] = []
        for rel, fp in text_items:
            raw = _ctx_read_bytes(fp, ctx, bytes_cache)
            text_bytes_list.append((rel, raw))
            # Fast pre-filter on bytes before UTF-8 decode/line scanning
            if b"<<<<<<< " not in raw and b">>>>>>> " not in raw:
                continue
            text = raw.decode("utf-8", errors="replace")
            open_lines: List[int] = []
            sep_lines: List[int] = []
            close_lines: List[int] = []
            for ln, line in enumerate(text.splitlines(), start=1):
                if CONFLICT_OPEN_RE.match(line):
                    open_lines.append(ln)
                elif CONFLICT_SEP_RE.match(line):
                    sep_lines.append(ln)
                elif CONFLICT_CLOSE_RE.match(line):
                    close_lines.append(ln)

            if open_lines and sep_lines and close_lines:
                rh1_hits += 1
                report.add_finding(
                    "RH-1",
                    "CRITICAL",
                    f"{rel}:{open_lines[0]}",
                    f"Unresolved Git merge conflict block detected (`<<<<<<<` / `=======` / `>>>>>>>`, {len(open_lines)} marker(s)).",
                    "Resolve all merge conflict markers completely before committing.",
                )
            elif open_lines or close_lines:
                first_ln = open_lines[0] if open_lines else close_lines[0]
                rh1_hits += 1
                report.add_finding(
                    "RH-1",
                    "CRITICAL",
                    f"{rel}:{first_ln}",
                    "Dangling Git merge conflict marker (`<<<<<<< ` or `>>>>>>> `) detected at start of line.",
                    "Remove leftover merge conflict markers and verify the merged section.",
                )

        merge_status = "skipped"
        if fut_merge is not None and base and head:
            cmd_res, err_note = fut_merge.result()
            m_hits, merge_status = _apply_git_mergeability(base, head, cmd_res, err_note, report)
            rh1_hits += m_hits
        elif check_mergeability and is_git_diff and base and head:
            m_hits, merge_status = _check_git_mergeability(
                repo, base, head, report, base_sha=base_sha, head_sha=head_sha
            )
            rh1_hits += m_hits

        report.add_check(
            "RH-1",
            "No merge conflict markers and branch merges cleanly",
            "PASS" if rh1_hits == 0 else "FAIL",
            f"Scanned {len(text_items)} text file(s); merge-tree={merge_status}; {rh1_hits} issue(s)",
        )

        # ------------------------------------------------------------------
        # RH-2: Forbidden generated / machine-local artifacts
        # ------------------------------------------------------------------
        rh2_hits = 0
        for rel in target_rels:
            parts = [p for p in rel.split("/") if p]
            if not parts:
                continue
            if len(parts) > 1:
                bad_dir = next((p.lower() for p in parts[:-1] if p.lower() in FORBIDDEN_DIR_SEGMENTS), None)
                if bad_dir is not None:
                    rh2_hits += 1
                    report.add_finding(
                        "RH-2",
                        "CRITICAL",
                        rel,
                        f"Forbidden generated/machine-local directory `{bad_dir}/` tracked or modified.",
                        "Remove generated artifacts from Git (`git rm --cached`) and ensure they are ignored in `.gitignore`.",
                    )
                    continue

            fname = parts[-1]
            fname_low = fname.lower()
            ext_low = _suffix_lower_str(fname)

            if fname_low in FORBIDDEN_FILENAMES or ext_low in FORBIDDEN_EXTS:
                rh2_hits += 1
                report.add_finding(
                    "RH-2",
                    "CRITICAL",
                    rel,
                    f"Forbidden generated/machine-local artifact `{fname}` tracked or modified.",
                    "Delete or untrack the artifact and keep machine-local/build files out of version control.",
                )

        report.add_check(
            "RH-2",
            "No forbidden generated or machine-local artifacts",
            "PASS" if rh2_hits == 0 else "FAIL",
            f"Checked {len(target_rels)} path(s); {rh2_hits} forbidden artifact(s)",
        )

        # ------------------------------------------------------------------
        # RH-3: Git LFS pointer integrity & oversized non-LFS files
        # ------------------------------------------------------------------
        rh3_hits = 0
        if is_git_diff and head_sha:
            if fut_blobs is not None:
                blob_findings, blob_notes = fut_blobs.result()
                report.notes.extend(blob_notes)
                for sev, rel, msg, rem in blob_findings:
                    report.add_finding("RH-3", sev, rel, msg, rem)
                rh3_hits = len(blob_findings)
            rh3_evidence = f"Inspected {len(target_rels)} git blob(s) at {head} ({len(lfs_rules)} LFS rule(s)); {rh3_hits} issue(s)"
        else:
            report.notes.append(
                "RH-3: raw Git LFS blob verification runs in git diff mode (--base/--head); checked on-disk non-LFS size cap."
            )
            grandfathered: List[str] = []
            checked_non_lfs = 0
            text_size_map = {rel: len(raw) for rel, raw in text_bytes_list}
            for rel in target_rels:
                if lfs_matcher.is_lfs(rel):
                    continue
                sz = text_size_map.get(rel)
                if sz is None:
                    try:
                        sz = os.stat(os.path.join(repo_str, rel)).st_size
                    except OSError:
                        continue
                checked_non_lfs += 1
                if sz > max_non_lfs_bytes:
                    if is_full_repo and rel in LEGACY_OVERSIZED_NON_LFS_FILES:
                        grandfathered.append(f"{rel} ({sz:,} B)")
                        continue
                    rh3_hits += 1
                    report.add_finding(
                        "RH-3",
                        "HIGH",
                        rel,
                        f"Non-LFS file is {sz:,} bytes (limit: {max_non_lfs_bytes:,} bytes).",
                        "Track large binary assets with Git LFS in `.gitattributes` or reduce the file size below the cap.",
                    )
            if grandfathered:
                report.notes.append(
                    "RH-3: grandfathered pre-existing oversized non-LFS file(s) in full-repo scan "
                    f"(enforced in diff/--paths mode): {', '.join(grandfathered)}"
                )
            rh3_evidence = f"Checked {checked_non_lfs} non-LFS file(s) on disk; {rh3_hits} issue(s)"

        report.add_check(
            "RH-3",
            "Git LFS pointer integrity and non-LFS file size cap",
            "PASS" if rh3_hits == 0 else "FAIL",
            rh3_evidence,
        )

        # ------------------------------------------------------------------
        # RH-4: Cross-platform Windows path safety & text encoding hygiene
        # ------------------------------------------------------------------
        rh4_hits = 0

        # 4a. Case-insensitive path collisions
        target_set = set(target_rels)
        needs_full_collision_scan = True
        collision_universe = list(target_rels)
        if is_git_diff and head_sha:
            code, tree_out, _ = (
                fut_ls_tree.result()
                if fut_ls_tree is not None
                else run_cmd(
                    ["git", "-c", "core.quotepath=false", "ls-tree", "-r", "--name-only", "--", head_sha],
                    cwd=repo,
                )
            )
            if code == 0 and tree_out.strip():
                has_bs = "\\" in tree_out
                tracked_all = [
                    line.strip().replace("\\", "/") if has_bs else line.strip()
                    for line in tree_out.splitlines()
                    if line.strip()
                ]
            else:
                tracked_all = _ctx_ls_files(repo, ctx) or []

            if tracked_all:
                target_lowers = {r.lower() for r in target_rels}
                if len(target_lowers) == len(target_rels) and not any(
                    (p.lower() in target_lowers and p not in target_set) for p in tracked_all
                ):
                    needs_full_collision_scan = False
                else:
                    collision_universe = sorted(set(tracked_all) | target_set)

        if needs_full_collision_scan:
            lower_to_path: Dict[str, str] = {}
            for rel in collision_universe:
                low = rel.lower()
                if low in lower_to_path and lower_to_path[low] != rel:
                    other = lower_to_path[low]
                    # In diff/path mode, only report if at least one side is in target_rels
                    if is_full_repo or (rel in target_set or other in target_set):
                        rh4_hits += 1
                        report.add_finding(
                            "RH-4",
                            "HIGH",
                            rel,
                            f"Windows case-insensitive path collision between `{other}` and `{rel}`.",
                            "Rename one of the paths so all repository paths remain unique case-insensitively.",
                        )
                else:
                    lower_to_path[low] = rel

        # 4b. Windows reserved segments & illegal filename characters
        illegal_search = WINDOWS_ILLEGAL_CHARS_RE.search
        reserved = WINDOWS_RESERVED_NAMES
        for rel in target_rels:
            has_illegal = bool(illegal_search(rel))
            for seg in rel.split("/"):
                if not seg:
                    continue
                if seg[-1] in (" ", "."):
                    rh4_hits += 1
                    report.add_finding(
                        "RH-4",
                        "HIGH",
                        rel,
                        f"Path segment `{seg}` ends with a trailing space or dot (invalid on Windows).",
                        "Rename the file or directory without trailing spaces or periods.",
                    )
                    break
                dot_idx = seg.find(".")
                stem = (seg[:dot_idx] if dot_idx != -1 else seg).lower()
                if stem in reserved:
                    rh4_hits += 1
                    report.add_finding(
                        "RH-4",
                        "HIGH",
                        rel,
                        f"Path segment `{seg}` uses Windows reserved device name `{stem.upper()}`.",
                        "Rename the file or directory to avoid Windows reserved device names.",
                    )
                    break
                if has_illegal and illegal_search(seg):
                    rh4_hits += 1
                    report.add_finding(
                        "RH-4",
                        "HIGH",
                        rel,
                        f"Path segment `{seg}` contains illegal Windows filename character(s).",
                        "Remove `< > : \" | ? *` and control characters from the path.",
                    )
                    break

        # 4c. UTF-8 decoding, NUL byte detection, and BOM rejection on strict text/config files
        for rel, raw in text_bytes_list:
            if b"\x00" in raw:
                rh4_hits += 1
                report.add_finding(
                    "RH-4",
                    "HIGH",
                    rel,
                    "Text/source file contains NUL (`\\x00`) byte(s).",
                    "Re-save the file as clean UTF-8 text without binary NUL bytes.",
                )
                continue
            if not raw.isascii():
                try:
                    raw.decode("utf-8")
                except UnicodeDecodeError as exc:
                    rh4_hits += 1
                    report.add_finding(
                        "RH-4",
                        "HIGH",
                        rel,
                        f"Text/source file is not valid UTF-8: {exc}.",
                        "Convert the file encoding to UTF-8.",
                    )
                    continue
                slash = rel.rfind("/")
                ext_low = _suffix_lower_str(rel[slash + 1 :] if slash != -1 else rel)
                if ext_low in BOM_FORBIDDEN_EXTS and raw.startswith(b"\xef\xbb\xbf"):
                    rh4_hits += 1
                    report.add_finding(
                        "RH-4",
                        "HIGH",
                        rel,
                        f"UTF-8 BOM (`0xEF 0xBB 0xBF`) found in `{ext_low}` file.",
                        "Re-save the file as UTF-8 without BOM.",
                    )

        report.add_check(
            "RH-4",
            "Cross-platform Windows path safety and UTF-8 text encoding hygiene",
            "PASS" if rh4_hits == 0 else "FAIL",
            f"Checked {len(target_rels)} path(s) and {len(text_items)} text file(s); {rh4_hits} issue(s)",
        )
    finally:
        if git_pool is not None:
            git_pool.shutdown(wait=True)

    # ------------------------------------------------------------------
    # RH-5: Agent skill mirror parity & orchestrator.json schema integrity
    # ------------------------------------------------------------------
    has_agent_dirs = (repo / ".agents").is_dir() or (repo / ".claude").is_dir()
    agents_in_scope = (
        (is_full_repo and has_agent_dirs)
        or any(
            rel.lower().startswith(".agents/") or rel.lower().startswith(".claude/")
            for rel in (*target_rels, *deleted_rels)
        )
    )
    orch_deleted = any(rel.lower() == ".agents/orchestrator.json" for rel in deleted_rels)
    if agents_in_scope:
        rh5_hits, rh5_ev = _check_agent_skills_and_orchestrator(
            repo, ctx, bytes_cache, report, orch_deleted=orch_deleted
        )
        report.add_check(
            "RH-5",
            "Agent skill mirror parity and orchestrator.json schema integrity",
            "PASS" if rh5_hits == 0 else "FAIL",
            rh5_ev,
        )
    else:
        report.add_check(
            "RH-5",
            "Agent skill mirror parity and orchestrator.json schema integrity",
            "SKIP",
            "No `.agents/` or `.claude/` files in scope",
        )

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Repository Hygiene Gate (RH-1 .. RH-5)")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--base", default=None, help="Base git revision for diff scan")
    parser.add_argument("--head", default=None, help="Head git revision for diff scan")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit file/directory paths to scan")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--no-mergeability", action="store_true", help="Skip git merge-tree preflight check")
    parser.add_argument(
        "--max-non-lfs-bytes",
        type=int,
        default=5 * 1024 * 1024,
        help="Maximum allowed size in bytes for non-LFS tracked files (default: 5 MiB)",
    )
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    report = run_repo_hygiene_gate(
        repo=args.repo.resolve(),
        base=args.base,
        head=args.head,
        paths=args.paths,
        decisions_path=args.decisions.resolve() if args.decisions else None,
        check_mergeability=not args.no_mergeability,
        max_non_lfs_bytes=args.max_non_lfs_bytes,
    )
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.to_markdown())
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
