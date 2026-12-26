#!/usr/bin/env python3
"""Deterministic documentation impact analyzer, behavior extractor, and edit/commit verifier.

Runs inside the trusted Release Pipeline (Step 2A) with zero third-party dependencies:
  - ``analyze``: Extracts verified behavioral deltas from ``merge-base(base, head)..head``
    using batched ``git cat-file --batch`` blob reads, maps changes to living docs,
    runs deterministic DOC-1..DOC-4 checks, and decides whether an LLM doc-sync pass is
    needed (fast-skipping formatting/comment-only, test-only, version-only, and clean doc PRs).
  - ``verify-edits``: Deterministically enforces HEAD pinning (``--expected-head``),
    zero staged index changes, zero ignored files in ``.agents/``/``.claude/``,
    ancestor-to-leaf symlink/junction rejection, Git tree/index mode verification
    (rejecting ``120000`` symlinks on Windows ``core.symlinks=false``), strict
    living-doc & candidate-set containment, and full DOC-1..DOC-4 re-verification
    (including on no-op worker responses).
  - ``verify-commit``: Pre-push commit proof verifying exactly one commit on top of
    ``--expected-parent``, clean worktree/index, preserved regular ``100644``/``100755``
    tree modes only (``100644`` for new files; rejecting mode/type changes and symlinks),
    strict living-doc & candidate-set containment, and zero DOC-1..DOC-4 issues.
  - ``check``: Standalone deterministic living-doc integrity audit on a repo or diff.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import ast
import importlib.util
import json
import os
import posixpath
import re
import subprocess
import unicodedata
import urllib.parse
from pathlib import Path
from typing import Any, Iterator

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from release_pipeline_state import is_safe_ref_name, is_valid_sha

_QG_COMMON_PATH = Path(__file__).resolve().parents[4] / "quality-gates" / "gates" / "common.py"
_qg_common = sys.modules.get("_twom_qg_common")
if _qg_common is None:
    _qg_spec = importlib.util.spec_from_file_location("_twom_qg_common", str(_QG_COMMON_PATH))
    if _qg_spec is None or _qg_spec.loader is None:
        raise RuntimeError(f"Unable to load shared policy module: {_QG_COMMON_PATH}")
    _qg_common = importlib.util.module_from_spec(_qg_spec)
    sys.modules["_twom_qg_common"] = _qg_common
    _qg_spec.loader.exec_module(_qg_common)

SUBPROCESS_TIMEOUT_SEC = 30

_GIT_ENV_STRIP = frozenset(
    {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR"}
)

WIN_DRIVE_RE = re.compile(r"^[A-Za-z]:")

WIN_USER_PATH_RE = re.compile(
    r"[A-Za-z]:[/\\](?:Users|Documents and Settings)[/\\][^/\\\s`'\"]+",
    re.IGNORECASE,
)
POSIX_USER_PATH_RE = re.compile(r"(?<![A-Za-z0-9_.-])/(?:Users|home)/[^/\s`'\"]+")

# Hardcoded immutable/forbidden paths (single authoritative source in quality-gates/gates/common.py).
HARD_IMMUTABLE_EXACT = _qg_common.FORBIDDEN_DOC_EXACT
HARD_IMMUTABLE_PREFIXES = _qg_common.FORBIDDEN_DOC_PREFIXES

# Canonical living documentation paths for The Winds of Murim.
DEFAULT_ALLOWED_DOC_PATHS: tuple[str, ...] = (
    "docs/README.md",
    "docs/scope.md",
    "docs/vision.md",
    "docs/art-direction.md",
    "docs/visual-fidelity.md",
    "docs/city-life-contract.md",
    "docs/atlas/cities/README.md",
    "docs/atlas/cities/shuangjin/README.md",
    "docs/atlas/cities/shuangjin/architecture.md",
    "docs/atlas/cities/shuangjin/review.md",
    "ArtSource/ART_README.md",
    "ArtSource/Shuangjin/CITY_PROGRESS.md",
    "quality-gates/README.md",
)

# Paths whose standalone changes never require an LLM documentation sync pass.
TRIVIAL_SKIP_EXACT = frozenset(
    {
        "version",
        "docs/tech-debt.md",
        ".gitignore",
        ".gitattributes",
        ".clang-format",
    }
)

_TEST_FILE_RE = re.compile(
    r"(?:^|/)(?:test_[^/]+\.py|[^/]+_test\.py|[^/]+(?:Test|Tests|Spec)\.cpp|[^/]+(?:Test|Tests|Spec)\.h)$",
    re.IGNORECASE,
)

# Single-pass linear-time C++ lexical token regex (raw strings, comments, C++17 pp-numbers incl. exponent
# digit separators, splices, standalone escapes, and single-line strings/chars; unclosed raw/block match to \Z).
_CPP_TOKEN_RE = re.compile(
    r'(?P<raw>(?:u8|u|U|L)?R"(?P<delim>[^()\s\\]{0,16})\(.*?(?:\)(?P=delim)"|\Z))'
    r"|(?P<lcom>//(?:\\[ \t]*\n|[^\n])*)"
    r"|(?P<bcom>/\*.*?(?:\*/|\Z))"
    r"|(?P<num>(?<![A-Za-z0-9_])(?:\d|\.\d)(?:[eEpP][+-]|'[0-9A-Za-z_]|[0-9A-Za-z_.])*)"
    r"|(?P<splice>\\[ \t]*\n)"
    r"|(?P<esc>\\[^\n])"
    r'|(?P<str>(?:u8|u|U|L)?"(?:\\[ \t]*\n|\\[^\n]|[^"\\\n])*")'
    r"|(?P<chr>(?:u8|u|U|L)?'(?:\\[ \t]*\n|\\[^\n]|[^'\\\n])*')",
    re.DOTALL,
)
# Linear-time C# lexical token regex (supports @"..." verbatim strings with "" escapes; unclosed match to \Z).
_CS_TOKEN_RE = re.compile(
    r'(?P<vstr>@"(?:""|[^"])*(?:"|\Z))'
    r"|(?P<lcom>//[^\n]*)"
    r"|(?P<bcom>/\*.*?(?:\*/|\Z))"
    r"|(?P<num>(?<![A-Za-z0-9_])(?:\d|\.\d)(?:[eEpP][+-]|[0-9A-Za-z_.])*)"
    r"|(?P<esc>\\[^\n])"
    r'|(?P<str>"(?:\\[^\n]|[^"\\\n])*")'
    r"|(?P<chr>'(?:\\[^\n]|[^'\\\n])*')",
    re.DOTALL,
)
_CS_DIRECTIVE_RE = re.compile(r"(?:^|[\r\n\u0085\u2028\u2029])[ \t]*#")
_MD_REF_DEF_RE = re.compile(r"^\s{0,3}\[(?!\^)([^\]]+)\]:\s*(<[^>\n]+>|\S+)")
_GATE_TABLE_ROW_RE = re.compile(r"^\|\s*`([a-z0-9-]+)`\s*\|", re.MULTILINE)
_GATE_LIST_ITEM_RE = re.compile(r"^\s*[-*]\s+`([a-z0-9-]+)`(?:\s|$|:|—|-)", re.MULTILINE)
_CPP_MACRO_DECL_RE = re.compile(
    r"\b(?P<kind>UCLASS|USTRUCT|UENUM)\s*\([^)]*\)\s*(?:class|struct|enum(?:\s+class)?)\s+"
    r"(?:[A-Z0-9_]+_API\s+)?(?P<name>[A-Za-z_][A-Za-z0-9_]*)",
    re.MULTILINE,
)
_CPP_UFUNCTION_RE = re.compile(
    r"\bUFUNCTION\s*\([^)]*\)\s*(?:(?:virtual|static|FORCEINLINE|inline|const)\s+)*"
    r"[A-Za-z_][A-Za-z0-9_:<>*&\s]*?\b(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*\(",
    re.MULTILINE,
)
_CPP_COLLISION_RE = re.compile(
    r"\b(?P<name>ECC_Murim[A-Za-z0-9_]+)\s*=\s*(?P<channel>ECC_GameTraceChannel\d+)"
)

# Markdown parsing regexes.
_MD_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_MD_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_MD_INLINE_CODE_RE = re.compile(r"(`+)([^`]*?)\1")
_MD_INLINE_LINK_STRIP_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_MD_EMPH_BOLD_UNDER_RE = re.compile(r"(?<!\w)__(.+?)__(?!\w)")
_MD_EMPH_ITAL_UNDER_RE = re.compile(r"(?<!\w)_([^_]+)_(?!\w)")
_HTML_ID_ATTR_RE = re.compile(
    r"<[A-Za-z][A-Za-z0-9:-]*\b[^>]*?\b(?:id|name)\s*=\s*(?:\"([^\"]+)\"|'([^']+)'|([^\s\"'>]+))",
    re.IGNORECASE,
)
_CONFLICT_OPEN_RE = re.compile(r"^<{7}(?:\s|$)")
_CONFLICT_MID_RE = re.compile(r"^={7}$")
_CONFLICT_CLOSE_RE = re.compile(r"^>{7}(?:\s|$)")

_REGULAR_FILE_MODES = frozenset({"100644", "100755"})
_GIT_IN_PROGRESS_MARKERS = (
    "MERGE_HEAD",
    "CHERRY_PICK_HEAD",
    "REBASE_HEAD",
    "REVERT_HEAD",
    "BISECT_LOG",
    "rebase-merge",
    "rebase-apply",
)


def _norm_rel(raw: str) -> str:
    """Canonicalize a repo-relative path; returns empty string if unsafe/escaping."""
    if not isinstance(raw, str):
        return ""
    s = raw.strip().replace("\\", "/")
    if not s or "\x00" in s or WIN_DRIVE_RE.match(s):
        return ""
    is_dir = s.endswith("/")
    s = s.lstrip("/")
    if not s:
        return ""
    raw_parts = [p for p in s.split("/") if p]
    if any(p == ".." for p in raw_parts):
        return ""
    norm = posixpath.normpath("/".join(raw_parts))
    if norm in ("", ".", "..") or norm.startswith("../"):
        return ""
    return f"{norm}/" if is_dir else norm


def _is_junction_path(path: Path | str) -> bool:
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            return bool(isjunction(path))
        except OSError:
            return True
    return False


def _is_link_or_junction(path: Path) -> bool:
    return path.is_symlink() or _is_junction_path(path)


def _has_link_or_junction_component(repo_root: Path, rel_path: str) -> bool:
    """Inspect every component from repo_root down to rel_path for symlinks or junctions."""
    if _is_link_or_junction(repo_root):
        return True
    cur = repo_root
    for part in Path(rel_path).parts:
        cur = cur / part
        if _is_link_or_junction(cur):
            return True
    return False


def _exists_exact_case(repo_root: Path, resolved_target: Path) -> bool:
    """Verify target exists with exact filename/directory casing (important on Windows)."""
    if not resolved_target.exists():
        return False
    if resolved_target == repo_root:
        return True
    try:
        rel_parts = resolved_target.relative_to(repo_root).parts
    except ValueError:
        return False
    cur = repo_root
    for part in rel_parts:
        try:
            names = {entry.name for entry in os.scandir(cur)}
        except OSError:
            return False
        if part not in names:
            return False
        cur = cur / part
    return True


def _git_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in _GIT_ENV_STRIP}


def _git_run(repo_dir: Path, args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "-c", "core.quotepath=false", *args],
        env=_git_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=SUBPROCESS_TIMEOUT_SEC,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed ({proc.returncode}): {proc.stderr.strip()}")
    return proc


def _resolve_commits_and_merge_base(repo_dir: Path, base_ref: str, head_ref: str) -> tuple[str, str, str]:
    if not is_safe_ref_name(base_ref):
        raise ValueError(f"Unsafe git ref: {base_ref}")
    if not is_safe_ref_name(head_ref):
        raise ValueError(f"Unsafe git ref: {head_ref}")
    out = _git_run(
        repo_dir,
        ["rev-parse", f"{base_ref}^{{commit}}", f"{head_ref}^{{commit}}"],
    ).stdout
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if len(lines) != 2 or not all(is_valid_sha(s) for s in lines):
        raise ValueError(f"Could not resolve commit SHAs for '{base_ref}' and '{head_ref}'")
    base_sha, head_sha = lines[0], lines[1]
    mb_proc = _git_run(repo_dir, ["merge-base", base_sha, head_sha], check=False)
    mb_out = mb_proc.stdout.strip()
    merge_base = mb_out if (mb_proc.returncode == 0 and is_valid_sha(mb_out)) else base_sha
    return base_sha, head_sha, merge_base


def _git_batch_read_blob_bytes(
    repo_dir: Path,
    specs: list[tuple[str, str]],
) -> dict[tuple[str, str], bytes | None]:
    """Read many (sha, rel_path) raw blob bytes in a single ``git cat-file --batch`` invocation."""
    results: dict[tuple[str, str], bytes | None] = {}
    unique_specs = list(dict.fromkeys(specs))
    if not unique_specs:
        return results

    stdin_payload = "".join(f"{sha}:{rel}\n" for sha, rel in unique_specs).encode("utf-8")
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), "-c", "core.quotepath=false", "cat-file", "--batch"],
        input=stdin_payload,
        env=_git_env(),
        capture_output=True,
        check=False,
        timeout=SUBPROCESS_TIMEOUT_SEC,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git cat-file --batch failed ({proc.returncode})")

    buf = proc.stdout
    pos = 0
    total = len(buf)
    for spec in unique_specs:
        nl = buf.find(b"\n", pos)
        if nl == -1:
            results[spec] = None
            break
        header = buf[pos:nl].decode("utf-8", errors="replace")
        pos = nl + 1
        if header.endswith(" missing") or header.endswith(" ambiguous"):
            results[spec] = None
            continue
        parts = header.rsplit(" ", 2)
        if len(parts) != 3 or parts[1] != "blob":
            if len(parts) == 3 and parts[2].isdigit():
                pos = min(total, pos + int(parts[2]) + 1)
            results[spec] = None
            continue
        size = int(parts[2])
        results[spec] = buf[pos : pos + size]
        pos = min(total, pos + size + 1)
    return results


def _git_batch_read_blobs(
    repo_dir: Path,
    specs: list[tuple[str, str]],
) -> dict[tuple[str, str], str | None]:
    raw_map = _git_batch_read_blob_bytes(repo_dir, specs)
    return {
        k: (v.decode("utf-8", errors="replace") if v is not None else None)
        for k, v in raw_map.items()
    }


class _TreeSnapshot:
    """Immutable pinned Git-tree view preserving Git modes, with optional working-tree overlays (verify-edits)."""

    def __init__(
        self,
        repo_dir: Path,
        ref_sha: str,
        tree_entries: dict[str, str],
        overlays: dict[str, bytes] | None = None,
    ) -> None:
        self.repo_dir = repo_dir
        self.ref_sha = ref_sha
        self.overlays: dict[str, bytes] = dict(overlays) if overlays else {}
        self.tree_modes: dict[str, str] = dict(tree_entries)
        for ov_rel in self.overlays:
            self.tree_modes.setdefault(ov_rel, "100644")
        self.tree_paths: set[str] = set(self.tree_modes.keys())
        self.tree_dirs: set[str] = set()
        for p in self.tree_paths:
            cur = posixpath.dirname(p)
            while cur and cur not in self.tree_dirs:
                self.tree_dirs.add(cur)
                cur = posixpath.dirname(cur)
        self._blob_cache: dict[str, bytes | None] = {}

    def mode_of(self, rel: str) -> str | None:
        return self.tree_modes.get(rel)

    def is_regular_file(self, rel: str) -> bool:
        return self.tree_modes.get(rel) in _REGULAR_FILE_MODES

    def non_regular_component_mode(self, rel: str) -> str | None:
        cleaned = rel.rstrip("/")
        if not cleaned or cleaned == ".":
            return None
        prefix = ""
        for part in cleaned.split("/"):
            prefix = f"{prefix}/{part}" if prefix else part
            mode = self.tree_modes.get(prefix)
            if mode is not None and mode not in _REGULAR_FILE_MODES:
                return mode
        return None

    def has_path(self, rel: str) -> bool:
        if rel in ("", "."):
            return True
        cleaned = rel.rstrip("/")
        return cleaned in self.tree_paths or cleaned in self.tree_dirs

    def has_file(self, rel: str) -> bool:
        return rel in self.tree_paths

    def preload(self, rels: list[str]) -> None:
        missing = [
            r
            for r in dict.fromkeys(rels)
            if r in self.tree_paths
            and r not in self.overlays
            and r not in self._blob_cache
            and self.is_regular_file(r)
        ]
        if not missing:
            return
        fetched = _git_batch_read_blob_bytes(self.repo_dir, [(self.ref_sha, r) for r in missing])
        for r in missing:
            self._blob_cache[r] = fetched.get((self.ref_sha, r))

    def read_bytes(self, rel: str) -> bytes | None:
        if rel in self.overlays:
            return self.overlays[rel]
        if rel not in self.tree_paths or not self.is_regular_file(rel):
            return None
        if rel not in self._blob_cache:
            self.preload([rel])
        return self._blob_cache.get(rel)

    def read_text(self, rel: str) -> str | None:
        raw = self.read_bytes(rel)
        if raw is None:
            return None
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return None


def _git_diff_status(repo_dir: Path, base_sha: str, head_sha: str) -> list[tuple[str, str]]:
    out = _git_run(
        repo_dir,
        ["diff", "--name-status", "--no-renames", "-z", f"{base_sha}...{head_sha}", "--"],
    ).stdout
    tokens = out.split("\x00")
    entries: list[tuple[str, str]] = []
    idx = 0
    while idx < len(tokens):
        status = tokens[idx]
        idx += 1
        if not status:
            continue
        code = status[0].upper()
        if code in ("R", "C"):
            if idx + 1 >= len(tokens):
                break
            old_p = _norm_rel(tokens[idx])
            new_p = _norm_rel(tokens[idx + 1])
            idx += 2
            if old_p:
                entries.append(("D", old_p))
            if new_p:
                entries.append(("A", new_p))
        else:
            if idx >= len(tokens):
                break
            rel = _norm_rel(tokens[idx])
            idx += 1
            if rel:
                entries.append((code, rel))
    return entries


def _parse_git_mode_entries(stdout: str) -> dict[str, str]:
    """Parse NUL-delimited ``<mode> ...\\t<path>`` lines from ``git ls-tree -z`` or ``git ls-files --stage -z``."""
    modes: dict[str, str] = {}
    for entry in stdout.split("\x00"):
        if not entry or "\t" not in entry:
            continue
        meta, rel = entry.split("\t", 1)
        parts = meta.split(" ")
        norm = _norm_rel(rel)
        if parts and norm:
            modes[norm] = parts[0]
    return modes


def _git_tree_entries(repo_dir: Path, ref_sha: str) -> dict[str, str]:
    """Return ``{exact_case_rel_path: git_mode}`` for all entries at ``ref_sha``."""
    out = _git_run(repo_dir, ["ls-tree", "-r", "-z", ref_sha]).stdout
    return _parse_git_mode_entries(out)


def _git_tree_modes(repo_dir: Path, ref: str, paths: list[str]) -> dict[str, str]:
    """Return {canonical_rel_path: git_mode} from git ls-tree for the requested paths."""
    if not paths:
        return {}
    proc = _git_run(repo_dir, ["ls-tree", "-r", "-z", ref, "--", *paths], check=False)
    return _parse_git_mode_entries(proc.stdout) if proc.returncode == 0 else {}


def _git_index_modes(repo_dir: Path, paths: list[str]) -> dict[str, str]:
    """Return {canonical_rel_path: git_mode} from git ls-files --stage for the requested paths."""
    if not paths:
        return {}
    proc = _git_run(repo_dir, ["ls-files", "--stage", "-z", "--", *paths], check=False)
    return _parse_git_mode_entries(proc.stdout) if proc.returncode == 0 else {}


def _load_doc_config(config_path: Path | None) -> dict[str, Any]:
    if config_path is None or not config_path.is_file():
        return {}
    with config_path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        return {}
    pipeline = data.get("releasePipeline")
    if not isinstance(pipeline, dict):
        pipeline = data.get("audit")
    if not isinstance(pipeline, dict):
        return {}
    doc_cfg = pipeline.get("documentation")
    return doc_cfg if isinstance(doc_cfg, dict) else {}


_strict_canonical_policy_path = _qg_common.canonicalize_doc_policy_path


def _resolve_doc_policy(doc_cfg: dict[str, Any]) -> dict[str, Any]:
    """Fail-closed policy resolution matching workflow_config.py and RH-5 validation."""
    errors: list[str] = []

    raw_enabled = doc_cfg.get("enabled", True)
    if not isinstance(raw_enabled, bool):
        errors.append("documentation.enabled must be a boolean")
        enabled = False
    else:
        enabled = raw_enabled

    raw_allow_new = doc_cfg.get("allowNewDocs", False)
    if not isinstance(raw_allow_new, bool):
        errors.append("documentation.allowNewDocs must be a boolean")
        allow_new = False
    else:
        allow_new = raw_allow_new

    if "readOnly" in doc_cfg and not isinstance(doc_cfg.get("readOnly"), bool):
        errors.append("documentation.readOnly must be a boolean")

    if "maxRounds" in doc_cfg:
        mr = doc_cfg.get("maxRounds")
        if isinstance(mr, bool) or not isinstance(mr, int) or mr < 1:
            errors.append("documentation.maxRounds must be an integer >= 1")

    allowed: list[str] = []
    if "allowedDocPaths" not in doc_cfg:
        allowed = list(DEFAULT_ALLOWED_DOC_PATHS)
    else:
        raw_allowed = doc_cfg.get("allowedDocPaths")
        if not isinstance(raw_allowed, list) or not raw_allowed:
            errors.append("documentation.allowedDocPaths must be a non-empty list")
        else:
            for item in raw_allowed:
                norm = _strict_canonical_policy_path(item)
                low = norm.lower() if norm else ""
                if (
                    norm is None
                    or low in HARD_IMMUTABLE_EXACT
                    or any(low.startswith(p) for p in HARD_IMMUTABLE_PREFIXES)
                    or (not norm.endswith("/") and not low.endswith(".md"))
                ):
                    errors.append(f"documentation.allowedDocPaths contains invalid or protected path '{item}'")
                else:
                    allowed.append(norm)

    extra_immut: list[str] = []
    if "immutableDocPaths" in doc_cfg:
        raw_immut = doc_cfg.get("immutableDocPaths")
        if not isinstance(raw_immut, list):
            errors.append("documentation.immutableDocPaths must be a list")
        else:
            for item in raw_immut:
                norm = _strict_canonical_policy_path(item)
                if norm is None:
                    errors.append(f"documentation.immutableDocPaths contains invalid path '{item}'")
                else:
                    extra_immut.append(norm.lower())

    return {
        "enabled": enabled,
        "allowNewDocs": allow_new,
        "allowedDocPaths": allowed,
        "extraImmutable": extra_immut,
        "policyErrors": errors,
    }


def _matches_immutable(rel_path: str, extra_immutable: list[str]) -> bool:
    norm = _norm_rel(rel_path)
    if not norm:
        return True
    low = norm.lower()
    if low in HARD_IMMUTABLE_EXACT:
        return True
    if any(low.startswith(pfx) for pfx in HARD_IMMUTABLE_PREFIXES):
        return True
    for pat in extra_immutable:
        if pat.endswith("/"):
            if low.startswith(pat):
                return True
        elif low == pat:
            return True
    return False


def _matches_allowed(rel_path: str, allowed_paths: list[str]) -> bool:
    norm = _norm_rel(rel_path)
    if not norm:
        return False
    low = norm.lower()
    if not low.endswith(".md"):
        return False
    for entry in allowed_paths:
        e_norm = _norm_rel(entry).lower()
        if not e_norm:
            continue
        if e_norm.endswith("/"):
            if low.startswith(e_norm):
                return True
        elif low == e_norm:
            return True
    return False


def is_allowed_living_doc(rel_path: str, policy: dict[str, Any]) -> bool:
    norm = _norm_rel(rel_path)
    if not norm:
        return False
    if _matches_immutable(norm, policy["extraImmutable"]):
        return False
    return _matches_allowed(norm, policy["allowedDocPaths"])


def _is_test_path(rel_path: str) -> bool:
    low = _norm_rel(rel_path).lower()
    # Production quality-gate modules (e.g. quality-gates/gates/test_impact_gate.py) are not unit tests.
    if low.startswith("quality-gates/gates/"):
        return False
    if _TEST_FILE_RE.search(low):
        return True
    # Production playtest routes, evidence validators/recorders, and runner harness define shipped behavior.
    if low.startswith(("tests/playtest/routes/", "tests/playtest/evidence/")) or low == "tests/playtest/run_playtests.py":
        return False
    return low.startswith("tests/") or "/tests/" in f"/{low}"


# ---------------------------------------------------------------------------
# Deterministic Behavior Extraction (Python AST, C++, JSON, INI, Art)
# ---------------------------------------------------------------------------

def _strip_docstrings_copy(tree: ast.AST) -> ast.AST:
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = getattr(node, "body", None)
            if (
                isinstance(body, list)
                and body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                body.pop(0)
    return tree


def _extract_dict_str_keys(val: ast.AST | None) -> list[str]:
    if not isinstance(val, ast.Dict):
        return []
    return sorted(
        {
            k.value
            for k in val.keys
            if isinstance(k, ast.Constant) and isinstance(k.value, str)
        }
    )


def _extract_py_top_level(tree: ast.Module) -> tuple[dict[str, list[str]], list[str], list[str], list[str]]:
    functions: dict[str, list[str]] = {}
    classes: list[str] = []
    gates: list[str] = []
    presets: list[str] = []

    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and not stmt.name.startswith("_"):
            all_args = stmt.args.posonlyargs + stmt.args.args + stmt.args.kwonlyargs
            functions[stmt.name] = [a.arg for a in all_args]
            continue
        if isinstance(stmt, ast.ClassDef) and not stmt.name.startswith("_"):
            classes.append(stmt.name)
            continue
        if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            continue
        str_keys = _extract_dict_str_keys(stmt.value)
        if not str_keys:
            continue
        targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
        for tgt in targets:
            if not isinstance(tgt, ast.Name):
                continue
            if tgt.id in ("AVAILABLE_GATES", "GATES"):
                gates = str_keys
            elif tgt.id in ("GATE_PRESETS", "PRESETS"):
                presets = str_keys

    return functions, sorted(set(classes)), gates, presets


def _extract_py_cli_usage(tree: ast.Module) -> tuple[list[str], list[str]]:
    subcommands: set[str] = set()
    flags: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        attr = node.func.attr
        if attr == "add_parser" and node.args:
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                subcommands.add(first.value)
        elif attr == "add_argument":
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value.startswith("--"):
                    flags.add(arg.value)
    return sorted(subcommands), sorted(flags)


def _extract_py_facts(source: str | None) -> dict[str, Any]:
    empty: dict[str, Any] = {
        "parseOk": False,
        "functions": {},
        "classes": [],
        "cliSubcommands": [],
        "cliFlags": [],
        "registeredGates": [],
        "registeredPresets": [],
        "astNormalized": "",
    }
    if not source:
        return empty
    try:
        tree = ast.parse(source)
        functions, classes, gates, presets = _extract_py_top_level(tree)
        subcommands, flags = _extract_py_cli_usage(tree)
        norm_dump = ast.dump(_strip_docstrings_copy(tree), include_attributes=False)
    except (SyntaxError, RecursionError, ValueError):
        return empty

    return {
        "parseOk": True,
        "functions": functions,
        "classes": classes,
        "cliSubcommands": subcommands,
        "cliFlags": flags,
        "registeredGates": gates,
        "registeredPresets": presets,
        "astNormalized": norm_dump,
    }


def _diff_py_behavior(rel_path: str, base_src: str | None, head_src: str | None) -> dict[str, Any]:
    bf = _extract_py_facts(base_src)
    hf = _extract_py_facts(head_src)
    formatting_only = (
        bf["parseOk"]
        and hf["parseOk"]
        and bf["astNormalized"] == hf["astNormalized"]
        and base_src is not None
        and head_src is not None
    )
    b_funcs = bf["functions"]
    h_funcs = hf["functions"]
    added_funcs = sorted(set(h_funcs) - set(b_funcs))
    removed_funcs = sorted(set(b_funcs) - set(h_funcs))
    sig_changed = sorted(k for k in (set(b_funcs) & set(h_funcs)) if b_funcs[k] != h_funcs[k])

    return {
        "path": rel_path,
        "kind": "python",
        "formattingOnly": formatting_only,
        "addedFunctions": added_funcs,
        "removedFunctions": removed_funcs,
        "signatureChangedFunctions": sig_changed,
        "addedClasses": sorted(set(hf["classes"]) - set(bf["classes"])),
        "removedClasses": sorted(set(bf["classes"]) - set(hf["classes"])),
        "addedCliSubcommands": sorted(set(hf["cliSubcommands"]) - set(bf["cliSubcommands"])),
        "removedCliSubcommands": sorted(set(bf["cliSubcommands"]) - set(hf["cliSubcommands"])),
        "addedCliFlags": sorted(set(hf["cliFlags"]) - set(bf["cliFlags"])),
        "removedCliFlags": sorted(set(bf["cliFlags"]) - set(hf["cliFlags"])),
        "addedGates": sorted(set(hf["registeredGates"]) - set(bf["registeredGates"])),
        "removedGates": sorted(set(bf["registeredGates"]) - set(hf["registeredGates"])),
        "addedPresets": sorted(set(hf["registeredPresets"]) - set(bf["registeredPresets"])),
    }


_CPP_LINE_SPLICE_RE = re.compile(r"\\[ \t]*\n")


def _strip_cpp_comments_preserving_literals(source: str, *, is_csharp: bool = False) -> str:
    """Strip C++/C# comments (block comment -> single space) while preserving literals verbatim."""
    text = source.replace("\r\n", "\n")
    token_re = _CS_TOKEN_RE if is_csharp else _CPP_TOKEN_RE

    def _repl(match: re.Match[str]) -> str:
        kind = match.lastgroup
        if kind in ("lcom", "splice"):
            return ""
        if kind == "bcom":
            return " "
        if kind == "str" and not is_csharp:
            return _CPP_LINE_SPLICE_RE.sub("", match.group(0))
        return match.group(0)

    return token_re.sub(_repl, text)


def _flush_cpp_code_gap(gap: str) -> str:
    collapsed = re.sub(r"[ \t]+", " ", gap)
    collapsed = re.sub(r" *\n *", "\n", collapsed)
    return re.sub(r"\n+", "\n", collapsed)


def _normalize_cpp_for_equivalence(source: str, *, is_csharp: bool = False) -> str:
    """Single-pass linear-time C++/C# normalizer: comments -> single space, literals verbatim."""
    text = source.replace("\r\n", "\n")
    token_re = _CS_TOKEN_RE if is_csharp else _CPP_TOKEN_RE
    out: list[str] = []
    gap_buf: list[str] = []
    pos = 0

    for match in token_re.finditer(text):
        if match.start() > pos:
            gap_buf.append(text[pos : match.start()])
        kind = match.lastgroup
        if kind in ("lcom", "splice"):
            pass
        elif kind == "bcom":
            gap_buf.append(" ")
        elif kind in ("num", "esc"):
            gap_buf.append(match.group(0))
        else:
            if gap_buf:
                out.append(_flush_cpp_code_gap("".join(gap_buf)))
                gap_buf.clear()
            lit = match.group(0)
            if kind == "str" and not is_csharp:
                lit = _CPP_LINE_SPLICE_RE.sub("", lit)
            out.append(lit)
        pos = match.end()

    if pos < len(text):
        gap_buf.append(text[pos:])
    if gap_buf:
        out.append(_flush_cpp_code_gap("".join(gap_buf)))
    return "".join(out).strip(" \t\n")


def _extract_cpp_facts(source: str | None, *, is_csharp: bool = False) -> dict[str, Any]:
    if not source:
        return {"types": set(), "ufunctions": set(), "collisions": {}, "normalized": ""}
    stripped = _strip_cpp_comments_preserving_literals(source, is_csharp=is_csharp)
    types = {f"{m.group('kind')}:{m.group('name')}" for m in _CPP_MACRO_DECL_RE.finditer(stripped)}
    ufuncs = {m.group("name") for m in _CPP_UFUNCTION_RE.finditer(stripped)}
    collisions = {m.group("name"): m.group("channel") for m in _CPP_COLLISION_RE.finditer(stripped)}
    normalized = _normalize_cpp_for_equivalence(source, is_csharp=is_csharp)
    return {"types": types, "ufunctions": ufuncs, "collisions": collisions, "normalized": normalized}


def _has_cpp_line_splice(source: str | None) -> bool:
    """Return True if source contains any backslash-newline splice outside raw string literals."""
    if not source or "\\" not in source:
        return False
    text = source.replace("\r\n", "\n")
    pos = 0
    for match in _CPP_TOKEN_RE.finditer(text):
        if match.start() > pos and _CPP_LINE_SPLICE_RE.search(text[pos : match.start()]):
            return True
        if match.lastgroup != "raw" and _CPP_LINE_SPLICE_RE.search(match.group(0)):
            return True
        pos = match.end()
    return pos < len(text) and bool(_CPP_LINE_SPLICE_RE.search(text[pos:]))


def _has_ambiguous_csharp_literal(source: str | None) -> bool:
    """Return True if C# source uses raw/interpolated strings, directives, or non-LF line terminators."""
    if not source:
        return False
    if '"""' in source or '$"' in source or '$@"' in source or '@$"' in source:
        return True
    if "\r" in source.replace("\r\n", "\n"):
        return True
    if any(ch in source for ch in ("\u0085", "\u2028", "\u2029")):
        return True
    return bool(_CS_DIRECTIVE_RE.search(source))


def _has_unclosed_cpp_construct(source: str | None, *, is_csharp: bool = False) -> bool:
    """Return True if source contains an unterminated block comment, raw string, or C# verbatim string."""
    if not source:
        return False
    text = source.replace("\r\n", "\n")
    token_re = _CS_TOKEN_RE if is_csharp else _CPP_TOKEN_RE
    for match in token_re.finditer(text):
        kind = match.lastgroup
        tok = match.group(0)
        if kind == "bcom" and (len(tok) < 4 or not tok.endswith("*/")):
            return True
        if kind == "raw":
            end_tok = f"){match.group('delim')}\""
            if len(tok) < tok.index("(") + 1 + len(end_tok) or not tok.endswith(end_tok):
                return True
        if kind == "vstr":
            tail = tok[2:]
            if (len(tail) - len(tail.rstrip('"'))) % 2 == 0:
                return True
    return False


def _diff_cpp_behavior(rel_path: str, base_src: str | None, head_src: str | None) -> dict[str, Any]:
    is_csharp = rel_path.lower().endswith(".cs")
    bf = _extract_cpp_facts(base_src, is_csharp=is_csharp)
    hf = _extract_cpp_facts(head_src, is_csharp=is_csharp)
    if base_src is None or head_src is None:
        formatting_only = False
    elif base_src.replace("\r\n", "\n") == head_src.replace("\r\n", "\n"):
        formatting_only = True
    elif _has_unclosed_cpp_construct(base_src, is_csharp=is_csharp) or _has_unclosed_cpp_construct(
        head_src, is_csharp=is_csharp
    ):
        formatting_only = False
    elif is_csharp and (_has_ambiguous_csharp_literal(base_src) or _has_ambiguous_csharp_literal(head_src)):
        formatting_only = False
    elif (not is_csharp) and (_has_cpp_line_splice(base_src) or _has_cpp_line_splice(head_src)):
        # Conservatively disable formatting-only skip when backslash-newline splices are present
        # (avoids false negatives on subtle Phase-2 splices such as /* *\n/ or continued #define).
        formatting_only = False
    else:
        formatting_only = bf["normalized"] == hf["normalized"]
    added_col = sorted(k for k in hf["collisions"] if k not in bf["collisions"])
    changed_col = sorted(
        k for k in (set(bf["collisions"]) & set(hf["collisions"])) if bf["collisions"][k] != hf["collisions"][k]
    )
    return {
        "path": rel_path,
        "kind": "cpp",
        "formattingOnly": formatting_only,
        "addedReflectedTypes": sorted(hf["types"] - bf["types"]),
        "removedReflectedTypes": sorted(bf["types"] - hf["types"]),
        "addedUFunctions": sorted(hf["ufunctions"] - bf["ufunctions"]),
        "addedCollisionChannels": added_col,
        "changedCollisionChannels": changed_col,
    }


def _json_exact_equal(a: Any, b: Any) -> bool:
    """Type-preserving JSON equality (distinguishes bool True/False from int 1/0)."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return len(a) == len(b) and all(k in b and _json_exact_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_json_exact_equal(x, y) for x, y in zip(a, b))
    return bool(a == b)


def _flatten_json_keys(obj: Any, prefix: str = "", depth: int = 0) -> set[str]:
    if depth > 2 or not isinstance(obj, dict):
        return set()
    keys: set[str] = set()
    for k, v in obj.items():
        full = f"{prefix}.{k}" if prefix else str(k)
        keys.add(full)
        if isinstance(v, dict):
            keys.update(_flatten_json_keys(v, full, depth + 1))
    return keys


def _diff_json_behavior(rel_path: str, base_src: str | None, head_src: str | None) -> dict[str, Any]:
    def _parse(txt: str | None) -> tuple[bool, Any]:
        if txt is None:
            return False, None
        try:
            return True, json.loads(txt)
        except (json.JSONDecodeError, RecursionError, ValueError):
            return False, None

    b_ok, b_obj = _parse(base_src)
    h_ok, h_obj = _parse(head_src)
    formatting_only = b_ok and h_ok and _json_exact_equal(b_obj, h_obj)
    b_keys = _flatten_json_keys(b_obj)
    h_keys = _flatten_json_keys(h_obj)
    return {
        "path": rel_path,
        "kind": "json",
        "formattingOnly": formatting_only,
        "addedKeys": sorted(h_keys - b_keys)[:25],
        "removedKeys": sorted(b_keys - h_keys)[:25],
        "schemaVersion": h_obj.get("schemaVersion") if isinstance(h_obj, dict) else None,
        "partsCount": len(h_obj["parts"]) if isinstance(h_obj, dict) and isinstance(h_obj.get("parts"), list) else None,
    }


def _parse_ini_entries(source: str | None) -> list[tuple[str, str]]:
    if not source:
        return []
    section = ""
    entries: list[tuple[str, str]] = []
    for raw in source.replace("\r\n", "\n").splitlines():
        line = raw.strip()
        if not line or line.startswith((";", "#")):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line
            continue
        entries.append((section, line))
    return entries


def _diff_ini_behavior(rel_path: str, base_src: str | None, head_src: str | None) -> dict[str, Any]:
    b_entries = _parse_ini_entries(base_src)
    h_entries = _parse_ini_entries(head_src)
    formatting_only = base_src is not None and head_src is not None and b_entries == h_entries
    b_non_ver = [
        e
        for e in b_entries
        if not (e[0] == "[/Script/EngineSettings.GeneralProjectSettings]" and e[1].startswith("ProjectVersion="))
    ]
    h_non_ver = [
        e
        for e in h_entries
        if not (e[0] == "[/Script/EngineSettings.GeneralProjectSettings]" and e[1].startswith("ProjectVersion="))
    ]
    trivial_version_only = (
        rel_path.lower() == "config/defaultgame.ini"
        and base_src is not None
        and head_src is not None
        and b_non_ver == h_non_ver
    )
    return {
        "path": rel_path,
        "kind": "ini",
        "formattingOnly": formatting_only,
        "trivialVersionOnly": trivial_version_only,
    }


def _extract_file_behavior_from_blobs(
    status: str,
    rel_path: str,
    base_src: str | None,
    head_src: str | None,
) -> dict[str, Any]:
    ext = Path(rel_path.lower()).suffix
    if ext == ".py":
        return _diff_py_behavior(rel_path, None if status == "A" else base_src, None if status == "D" else head_src)
    if ext in (".h", ".hpp", ".cpp", ".cc", ".inl", ".cs"):
        return _diff_cpp_behavior(rel_path, None if status == "A" else base_src, None if status == "D" else head_src)
    if ext == ".json":
        return _diff_json_behavior(rel_path, None if status == "A" else base_src, None if status == "D" else head_src)
    if ext == ".ini":
        return _diff_ini_behavior(rel_path, None if status == "A" else base_src, None if status == "D" else head_src)
    return {"path": rel_path, "kind": "asset_or_config", "status": status, "formattingOnly": False}


# ---------------------------------------------------------------------------
# Candidate Living Documentation Mapping
# ---------------------------------------------------------------------------

def map_changed_file_to_candidate_docs(rel_path: str) -> list[str]:
    low = _norm_rel(rel_path).lower()
    candidates: list[str] = []

    if low.startswith("quality-gates/") and not _is_test_path(low):
        candidates.append("quality-gates/README.md")

    if low == ".agents/orchestrator.json" or low.startswith(
        (".agents/skills/release-pipeline/", ".github/workflows/", "tools/install-git-hooks")
    ):
        candidates.append("quality-gates/README.md")

    if low.startswith(("artsource/", "staging/", "tools/art/", "tools/dcc/", "tools/terrain/", "tools/ue_import/")):
        if not low.endswith(".md"):
            candidates.append("ArtSource/ART_README.md")
            if "shuangjin" in low or "/sj_" in low or "sj0" in low:
                candidates.append("ArtSource/Shuangjin/CITY_PROGRESS.md")

    if low.startswith(("tools/city/", "content/data/sj_", "content/data/shuangjin")):
        candidates.extend(
            [
                "docs/atlas/cities/shuangjin/README.md",
                "docs/atlas/cities/shuangjin/architecture.md",
                "docs/city-life-contract.md",
                "ArtSource/Shuangjin/CITY_PROGRESS.md",
            ]
        )

    if low.startswith("source/") and not _is_test_path(low):
        candidates.extend(["docs/scope.md", "docs/README.md"])
        if low.endswith((".build.cs", "murimcollisionchannels.h")):
            candidates.append("quality-gates/README.md")

    if low in ("thewindsofmurim.uproject", "config/defaultengine.ini", "config/defaultgame.ini") or low.startswith("build/notices/"):
        candidates.append("quality-gates/README.md")

    if low.startswith(("content/materials/", "content/vfx/", "content/environment/", "content/ui/")):
        candidates.extend(["docs/visual-fidelity.md", "docs/art-direction.md", "ArtSource/ART_README.md"])

    if low.startswith("tests/playtest/") and not low.endswith(".md") and not _is_test_path(low):
        candidates.extend(["docs/atlas/cities/shuangjin/review.md", "docs/city-life-contract.md"])

    return candidates


def compute_candidate_docs(
    repo_dir: Path,
    changed_entries: list[tuple[str, str]],
    policy: dict[str, Any],
    *,
    pinned_tree_paths: set[str] | None = None,
) -> tuple[list[str], list[str], list[str]]:
    """Return ``(candidate_docs, already_updated_living_docs, out_of_scope_doc_notes)``."""
    cand_set: set[str] = set()
    updated_living: set[str] = set()
    notes: list[str] = []

    def _exists_in_scope(rel_p: str) -> bool:
        if pinned_tree_paths is not None:
            return _norm_rel(rel_p) in pinned_tree_paths
        return (repo_dir / rel_p).is_file()

    for status, rel in changed_entries:
        if status != "D" and is_allowed_living_doc(rel, policy) and _exists_in_scope(rel):
            updated_living.add(rel)
            cand_set.add(rel)
        if rel.lower().startswith((".agents/skills/", ".claude/skills/", ".agents/orchestrator.json")):
            note = "Skill/workflow metadata changed (.agents/ or .claude/); doc worker cannot edit skill prompts — update SKILL.md mirrors manually if behavior changed."
            if note not in notes:
                notes.append(note)
        for mapped in map_changed_file_to_candidate_docs(rel):
            if is_allowed_living_doc(mapped, policy) and _exists_in_scope(mapped):
                cand_set.add(mapped)

    return sorted(cand_set), sorted(updated_living), notes


# ---------------------------------------------------------------------------
# Deterministic Documentation Checks (DOC-1 .. DOC-4)
# ---------------------------------------------------------------------------

def github_heading_slug(raw_heading: str) -> str:
    text = _MD_INLINE_LINK_STRIP_RE.sub(r"\1", raw_heading)
    text = text.replace("`", "").replace("*", "").replace("~", "")
    text = _MD_EMPH_BOLD_UNDER_RE.sub(r"\1", text)
    text = _MD_EMPH_ITAL_UNDER_RE.sub(r"\1", text)
    text = text.strip().lower()
    out: list[str] = []
    for ch in text:
        if ch == " ":
            out.append("-")
        elif ch in ("-", "_"):
            out.append(ch)
        elif unicodedata.category(ch)[0] in ("L", "N"):
            out.append(ch)
    return "".join(out)


def _strip_inline_code(line: str) -> str:
    return _MD_INLINE_CODE_RE.sub("", line)


def _iter_unfenced_markdown_lines(text: str) -> Iterator[tuple[int, str]]:
    """Yield ``(1-based lineno, line)`` for all lines outside fenced Markdown code blocks."""
    in_fence = False
    fence_char = ""
    fence_len = 0
    for lineno, line in enumerate(text.replace("\r\n", "\n").splitlines(), start=1):
        fm = _MD_FENCE_RE.match(line)
        if fm:
            tok = fm.group(1)
            if not in_fence:
                in_fence = True
                fence_char = tok[0]
                fence_len = len(tok)
            elif tok[0] == fence_char and len(tok) >= fence_len:
                in_fence = False
            continue
        if not in_fence:
            yield lineno, line


def extract_markdown_anchors(text: str) -> set[str]:
    """Extract GitHub ATX heading anchors AND explicit HTML ``id``/``name`` anchors."""
    anchors: set[str] = set()
    counts: dict[str, int] = {}

    for _lineno, line in _iter_unfenced_markdown_lines(text):
        cleaned = _strip_inline_code(line)
        for hm_id in _HTML_ID_ATTR_RE.finditer(cleaned):
            raw_id = hm_id.group(1) or hm_id.group(2) or hm_id.group(3) or ""
            if raw_id.strip():
                anchors.add(raw_id.strip().lower())

        hm = _MD_HEADING_RE.match(line)
        if not hm:
            continue
        base = github_heading_slug(hm.group(2))
        if not base:
            continue
        seen = counts.get(base, 0)
        counts[base] = seen + 1
        anchors.add(base if seen == 0 else f"{base}-{seen}")
    return anchors


def _iter_markdown_link_targets(line: str) -> list[str]:
    """Extract Markdown link/image targets with balanced-parenthesis support."""
    targets: list[str] = []
    idx = 0
    n = len(line)
    while idx < n:
        bracket = line.find("](", idx)
        if bracket == -1:
            break
        start = bracket + 2
        depth = 1
        cur = start
        while cur < n and depth > 0:
            ch = line[cur]
            if ch == "\\" and cur + 1 < n:
                cur += 2
                continue
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            cur += 1
        if depth == 0:
            targets.append(line[start:cur])
            idx = cur + 1
        else:
            idx = start
    return targets


def _parse_link_target(raw_target: str) -> str:
    target = raw_target.strip()
    if target.startswith("<") and ">" in target:
        return target[1 : target.index(">")].strip()
    parts = target.split(None, 1)
    return parts[0] if parts else ""


def _parse_local_link_target(
    rel_path: str,
    lineno: int,
    raw_target: str,
) -> tuple[str, str, bool, str, dict[str, Any] | None]:
    """Parse a raw Markdown link target; returns ``(target, decoded_file, has_hash, anchor_part, error_issue)``."""
    target = _parse_link_target(raw_target)
    if not target or target.startswith(
        ("http://", "https://", "mailto:", "tel:", "data:", "file://", "javascript:")
    ):
        return "", "", False, "", None
    if "<" in target or ">" in target:
        return "", "", False, "", None

    file_part, has_hash, anchor_part = target.partition("#")
    decoded_file = urllib.parse.unquote(file_part.split("?", 1)[0])
    if "\x00" in decoded_file or "\x00" in anchor_part:
        return target, decoded_file, has_hash, anchor_part, {
            "rule": "DOC-1",
            "severity": "HIGH",
            "path": f"{rel_path}:{lineno}",
            "message": f"Invalid NUL byte in local Markdown link '{target}'.",
        }
    if decoded_file.startswith(("//", "\\\\")) or WIN_DRIVE_RE.match(decoded_file):
        return target, decoded_file, has_hash, anchor_part, {
            "rule": "DOC-1",
            "severity": "HIGH",
            "path": f"{rel_path}:{lineno}",
            "message": f"Network or absolute path '{target}' is not allowed in local Markdown links.",
        }
    return target, decoded_file, has_hash, anchor_part, None


def _validate_single_link(
    repo_root: Path,
    doc_path: Path,
    rel_path: str,
    lineno: int,
    raw_target: str,
    anchor_cache: dict[Path, set[str]],
) -> dict[str, Any] | None:
    target, decoded_file, has_hash, anchor_part, err = _parse_local_link_target(rel_path, lineno, raw_target)
    if err is not None or not target:
        return err

    if decoded_file:
        try:
            resolved = (doc_path.parent / decoded_file).resolve()
        except (OSError, ValueError):
            return {
                "rule": "DOC-1",
                "severity": "HIGH",
                "path": f"{rel_path}:{lineno}",
                "message": f"Invalid local Markdown link path '{target}'.",
            }
        if resolved != repo_root and repo_root not in resolved.parents:
            return {
                "rule": "DOC-1",
                "severity": "HIGH",
                "path": f"{rel_path}:{lineno}",
                "message": f"Local link '{target}' escapes repository root.",
            }
        lexical = Path(os.path.normpath(str(doc_path.parent / decoded_file)))
        if not resolved.exists() or not _exists_exact_case(repo_root, lexical):
            return {
                "rule": "DOC-1",
                "severity": "HIGH",
                "path": f"{rel_path}:{lineno}",
                "message": f"Broken local Markdown link '{target}' (target missing or case-mismatched).",
            }
        target_md = resolved
    else:
        target_md = doc_path

    if has_hash and anchor_part and target_md.is_file() and target_md.suffix.lower() == ".md":
        if target_md not in anchor_cache:
            try:
                anchor_cache[target_md] = extract_markdown_anchors(target_md.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError):
                anchor_cache[target_md] = set()
        if urllib.parse.unquote(anchor_part).lower() not in anchor_cache[target_md]:
            return {
                "rule": "DOC-1",
                "severity": "HIGH",
                "path": f"{rel_path}:{lineno}",
                "message": f"Broken Markdown heading anchor '#{anchor_part}' in link '{target}'.",
            }
    return None


def _extract_markdown_line_targets(line: str) -> list[str]:
    """Return inline ``[...](target)`` targets plus reference-definition ``[label]: target`` targets."""
    targets = _iter_markdown_link_targets(_strip_inline_code(line))
    ref_m = _MD_REF_DEF_RE.match(line)
    if ref_m:
        targets.append(ref_m.group(2))
    return targets


def _validate_single_link_snapshot(
    snapshot: _TreeSnapshot,
    rel_path: str,
    lineno: int,
    raw_target: str,
    anchor_cache: dict[str, set[str]],
) -> dict[str, Any] | None:
    target, decoded_file, has_hash, anchor_part, err = _parse_local_link_target(rel_path, lineno, raw_target)
    if err is not None or not target:
        return err

    doc_dir = posixpath.dirname(_norm_rel(rel_path))
    if decoded_file:
        joined = posixpath.normpath(posixpath.join(doc_dir, decoded_file)) if doc_dir else posixpath.normpath(decoded_file)
        if joined == ".." or joined.startswith("../") or joined.startswith("/"):
            return {
                "rule": "DOC-1",
                "severity": "HIGH",
                "path": f"{rel_path}:{lineno}",
                "message": f"Local link '{target}' escapes repository root.",
            }
        bad_mode = snapshot.non_regular_component_mode(joined)
        if bad_mode is not None:
            return {
                "rule": "DOC-1",
                "severity": "HIGH",
                "path": f"{rel_path}:{lineno}",
                "message": f"Local Markdown link '{target}' targets or traverses a non-regular Git entry (mode '{bad_mode}').",
            }
        if not snapshot.has_path(joined):
            return {
                "rule": "DOC-1",
                "severity": "HIGH",
                "path": f"{rel_path}:{lineno}",
                "message": f"Broken local Markdown link '{target}' (target missing from Git tree or case-mismatched).",
            }
        target_rel = joined
    else:
        target_rel = _norm_rel(rel_path)

    if has_hash and anchor_part and target_rel.lower().endswith(".md") and snapshot.is_regular_file(target_rel):
        if target_rel not in anchor_cache:
            tgt_txt = snapshot.read_text(target_rel)
            anchor_cache[target_rel] = extract_markdown_anchors(tgt_txt) if tgt_txt is not None else set()
        if urllib.parse.unquote(anchor_part).lower() not in anchor_cache[target_rel]:
            return {
                "rule": "DOC-1",
                "severity": "HIGH",
                "path": f"{rel_path}:{lineno}",
                "message": f"Broken Markdown heading anchor '#{anchor_part}' in link '{target}'.",
            }
    return None


def _check_doc_links(
    repo_root: Path,
    rel_path: str,
    text: str,
    anchor_cache: dict[Any, set[str]],
    *,
    snapshot: _TreeSnapshot | None = None,
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    doc_path = (repo_root / rel_path).resolve()

    for lineno, line in _iter_unfenced_markdown_lines(text):
        for raw_target in _extract_markdown_line_targets(line):
            if snapshot is not None:
                issue = _validate_single_link_snapshot(snapshot, rel_path, lineno, raw_target, anchor_cache)
            else:
                issue = _validate_single_link(repo_root, doc_path, rel_path, lineno, raw_target, anchor_cache)
            if issue is not None:
                issues.append(issue)
    return issues


def _check_doc_hygiene_bytes(rel_path: str, raw: bytes) -> tuple[str | None, list[dict[str, Any]]]:
    issues: list[dict[str, Any]] = []
    if raw.startswith(b"\xef\xbb\xbf"):
        issues.append(
            {
                "rule": "DOC-3",
                "severity": "HIGH",
                "path": f"{rel_path}:1",
                "message": "Living documentation file starts with a UTF-8 BOM.",
            }
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        issues.append(
            {
                "rule": "DOC-3",
                "severity": "HIGH",
                "path": rel_path,
                "message": f"Invalid UTF-8 encoding in living documentation file: {exc}",
            }
        )
        return None, issues

    in_conflict = False
    for lineno, line in _iter_unfenced_markdown_lines(text):
        if _CONFLICT_OPEN_RE.match(line):
            in_conflict = True
            issues.append(
                {
                    "rule": "DOC-3",
                    "severity": "CRITICAL",
                    "path": f"{rel_path}:{lineno}",
                    "message": "Unresolved Git merge conflict marker ('<<<<<<<') found in documentation.",
                }
            )
        elif _CONFLICT_CLOSE_RE.match(line):
            in_conflict = False
            issues.append(
                {
                    "rule": "DOC-3",
                    "severity": "CRITICAL",
                    "path": f"{rel_path}:{lineno}",
                    "message": "Unresolved Git merge conflict marker ('>>>>>>>') found in documentation.",
                }
            )
        elif in_conflict and _CONFLICT_MID_RE.match(line):
            issues.append(
                {
                    "rule": "DOC-3",
                    "severity": "CRITICAL",
                    "path": f"{rel_path}:{lineno}",
                    "message": "Unresolved Git merge conflict separator ('=======') found in documentation.",
                }
            )
        if WIN_USER_PATH_RE.search(line) or POSIX_USER_PATH_RE.search(line):
            issues.append(
                {
                    "rule": "DOC-3",
                    "severity": "HIGH",
                    "path": f"{rel_path}:{lineno}",
                    "message": "Hardcoded local user directory path found in documentation.",
                }
            )
    return text, issues


def _check_doc_hygiene(
    repo_root: Path,
    rel_path: str,
    *,
    snapshot: _TreeSnapshot | None = None,
) -> tuple[str | None, list[dict[str, Any]]]:
    if snapshot is not None:
        if not snapshot.has_file(rel_path):
            return None, []
        bad_mode = snapshot.non_regular_component_mode(rel_path)
        if bad_mode is not None:
            return None, [
                {
                    "rule": "DOC-3",
                    "severity": "HIGH",
                    "path": rel_path,
                    "message": f"Living documentation path has non-regular Git mode '{bad_mode}' (symlink/gitlink forbidden).",
                }
            ]
        raw = snapshot.read_bytes(rel_path)
        if raw is None:
            return None, []
        return _check_doc_hygiene_bytes(rel_path, raw)

    full = repo_root / rel_path
    if _has_link_or_junction_component(repo_root, rel_path):
        return None, [
            {
                "rule": "DOC-3",
                "severity": "HIGH",
                "path": rel_path,
                "message": "Living documentation path (or an ancestor directory) is a symlink or junction.",
            }
        ]
    if not full.is_file():
        return None, []
    return _check_doc_hygiene_bytes(rel_path, full.read_bytes())


def _extract_documented_gate_ids(readme_text: str) -> set[str]:
    """Extract exact backticked gate identifiers from catalog table rows or bullet list items."""
    documented: set[str] = set()
    for _lineno, line in _iter_unfenced_markdown_lines(readme_text):
        tm = _GATE_TABLE_ROW_RE.match(line)
        if tm:
            documented.add(tm.group(1))
            continue
        lm = _GATE_LIST_ITEM_RE.match(line)
        if lm:
            documented.add(lm.group(1))
    return documented


def _check_gate_catalog_sync(
    repo_root: Path,
    *,
    snapshot: _TreeSnapshot | None = None,
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    if snapshot is not None:
        readme_text = snapshot.read_text("quality-gates/README.md")
        run_gates_text = snapshot.read_text("quality-gates/run_gates.py")
        orch_text = snapshot.read_text(".agents/orchestrator.json")
    else:
        readme_p = repo_root / "quality-gates" / "README.md"
        readme_text = readme_p.read_text(encoding="utf-8", errors="replace") if readme_p.is_file() else None
        rg_p = repo_root / "quality-gates" / "run_gates.py"
        run_gates_text = rg_p.read_text(encoding="utf-8", errors="replace") if rg_p.is_file() else None
        orch_p = repo_root / ".agents" / "orchestrator.json"
        orch_text = orch_p.read_text(encoding="utf-8", errors="replace") if orch_p.is_file() else None

    if readme_text is None:
        return issues
    documented_gates = _extract_documented_gate_ids(readme_text)

    if run_gates_text is not None:
        facts = _extract_py_facts(run_gates_text)
        for gate_name in facts["registeredGates"]:
            if gate_name not in documented_gates:
                issues.append(
                    {
                        "rule": "DOC-2",
                        "severity": "HIGH",
                        "path": "quality-gates/README.md",
                        "message": f"Registered quality gate '{gate_name}' in quality-gates/run_gates.py is missing from quality-gates/README.md.",
                    }
                )

    if orch_text is not None:
        try:
            cfg = json.loads(orch_text)
        except json.JSONDecodeError:
            cfg = None
        if isinstance(cfg, dict):
            pipeline = cfg.get("releasePipeline") if isinstance(cfg.get("releasePipeline"), dict) else cfg.get("audit")
            if isinstance(pipeline, dict) and isinstance(pipeline.get("gates"), list):
                for gate_name in pipeline["gates"]:
                    if isinstance(gate_name, str) and gate_name and gate_name not in documented_gates:
                        issues.append(
                            {
                                "rule": "DOC-4",
                                "severity": "HIGH",
                                "path": "quality-gates/README.md",
                                "message": f"Configured pipeline gate '{gate_name}' in .agents/orchestrator.json is missing from quality-gates/README.md.",
                            }
                        )
    return issues


def run_deterministic_doc_checks(
    repo_root: Path,
    doc_paths: list[str],
    *,
    inbound_doc_pool: list[str] | None = None,
    snapshot: _TreeSnapshot | None = None,
) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    anchor_cache: dict[Any, set[str]] = {}
    norm_docs = sorted({_norm_rel(p) for p in doc_paths if _norm_rel(p)})
    norm_docs_lower = {p.lower() for p in norm_docs}

    if snapshot is not None:
        preload_list = list(norm_docs)
        if inbound_doc_pool:
            preload_list.extend(_norm_rel(p) for p in inbound_doc_pool if _norm_rel(p))
        if "quality-gates/readme.md" in norm_docs_lower:
            preload_list.extend(["quality-gates/README.md", "quality-gates/run_gates.py", ".agents/orchestrator.json"])
        snapshot.preload(preload_list)

    for rel in norm_docs:
        text, hyg_issues = _check_doc_hygiene(repo_root, rel, snapshot=snapshot)
        issues.extend(hyg_issues)
        if text is not None:
            issues.extend(_check_doc_links(repo_root, rel, text, anchor_cache, snapshot=snapshot))

    if inbound_doc_pool:
        for rel in sorted({_norm_rel(p) for p in inbound_doc_pool if _norm_rel(p)}):
            if rel.lower() in norm_docs_lower:
                continue
            if snapshot is not None:
                text = snapshot.read_text(rel)
            else:
                full = repo_root / rel
                if not full.is_file() or _has_link_or_junction_component(repo_root, rel):
                    continue
                try:
                    text = full.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
            if text is not None:
                issues.extend(_check_doc_links(repo_root, rel, text, anchor_cache, snapshot=snapshot))

    if "quality-gates/readme.md" in norm_docs_lower:
        issues.extend(_check_gate_catalog_sync(repo_root, snapshot=snapshot))

    return issues


def _existing_living_docs(repo_root: Path, policy: dict[str, Any]) -> list[str]:
    found: set[str] = set()
    for raw in policy["allowedDocPaths"]:
        norm = _norm_rel(raw)
        if not norm:
            continue
        if norm.endswith("/"):
            base_dir = repo_root / norm.rstrip("/")
            if base_dir.is_dir() and not _has_link_or_junction_component(repo_root, norm.rstrip("/")):
                for md_file in base_dir.rglob("*.md"):
                    if not md_file.is_file():
                        continue
                    rel = md_file.relative_to(repo_root).as_posix()
                    if is_allowed_living_doc(rel, policy):
                        found.add(rel)
        elif (repo_root / norm).is_file() and is_allowed_living_doc(norm, policy):
            found.add(norm)
    return sorted(found)


def _git_tree_paths(repo_dir: Path, ref_sha: str) -> set[str]:
    """Return exact-case set of all tracked repo-relative paths at ``ref_sha``."""
    return set(_git_tree_entries(repo_dir, ref_sha).keys())


def _extract_doc_local_links(rel_doc: str, text: str) -> list[tuple[str, str, str]]:
    """Return list of ``(raw_target, resolved_rel_or_empty, anchor_or_empty)`` for local links."""
    doc_dir = posixpath.dirname(_norm_rel(rel_doc))
    results: list[tuple[str, str, str]] = []
    for _lineno, line in _iter_unfenced_markdown_lines(text):
        for raw_target in _extract_markdown_line_targets(line):
            target = _parse_link_target(raw_target)
            if not target or target.startswith(
                ("http://", "https://", "mailto:", "tel:", "data:", "file://", "javascript:")
            ):
                continue
            if "<" in target or ">" in target:
                continue
            file_part, _has_hash, anchor_part = target.partition("#")
            decoded_file = urllib.parse.unquote(file_part.split("?", 1)[0])
            decoded_anchor = urllib.parse.unquote(anchor_part) if anchor_part else ""
            if not decoded_file:
                results.append((target, _norm_rel(rel_doc), decoded_anchor))
                continue
            if "\x00" in decoded_file or decoded_file.startswith(("//", "\\\\")) or WIN_DRIVE_RE.match(decoded_file):
                results.append((target, "__INVALID__", decoded_anchor))
                continue
            joined = posixpath.normpath(posixpath.join(doc_dir, decoded_file)) if doc_dir else posixpath.normpath(decoded_file)
            results.append((target, joined, decoded_anchor))
    return results


def _pinned_doc_needs_attention(
    links: list[tuple[str, str, str]],
    target_low: set[str],
    snapshot: _TreeSnapshot,
    anchor_cache: dict[str, set[str]],
) -> bool:
    for _raw, resolved_rel, anchor in links:
        if resolved_rel == "__INVALID__" or resolved_rel.startswith("../") or resolved_rel == "..":
            return True
        if resolved_rel.lower() in target_low:
            return True
        if snapshot.non_regular_component_mode(resolved_rel) is not None:
            return True
        if not snapshot.has_path(resolved_rel):
            return True
        if anchor and resolved_rel.lower().endswith(".md") and snapshot.is_regular_file(resolved_rel):
            if resolved_rel not in anchor_cache:
                tgt_txt = snapshot.read_text(resolved_rel) or ""
                anchor_cache[resolved_rel] = extract_markdown_anchors(tgt_txt)
            if anchor.lower() not in anchor_cache[resolved_rel]:
                return True
    return False


def _find_pinned_inbound_and_broken_docs(
    repo_dir: Path,
    ref_sha: str,
    changed_link_targets: list[str],
    policy: dict[str, Any],
    *,
    tree_entries: dict[str, str] | None = None,
) -> list[str]:
    """Deterministically find living docs at ``ref_sha`` that link to a changed target OR have a DOC-1/DOC-3 break."""
    if tree_entries is None:
        tree_entries = _git_tree_entries(repo_dir, ref_sha)
    snapshot = _TreeSnapshot(repo_dir, ref_sha, tree_entries)
    living_at_ref = sorted(p for p in snapshot.tree_paths if is_allowed_living_doc(p, policy))
    if not living_at_ref:
        return []

    target_low = {_norm_rel(p).lower() for p in changed_link_targets if _norm_rel(p)}
    matched: set[str] = set()
    regular_living: list[str] = []
    for doc in living_at_ref:
        if snapshot.non_regular_component_mode(doc) is not None:
            matched.add(doc)
        else:
            regular_living.append(doc)

    snapshot.preload(regular_living)
    doc_links: dict[str, list[tuple[str, str, str]]] = {}
    extra_md_rels: list[str] = []
    for doc in regular_living:
        text = snapshot.read_text(doc)
        if not text:
            continue
        links = _extract_doc_local_links(doc, text)
        doc_links[doc] = links
        for _raw, resolved_rel, anchor in links:
            if anchor and resolved_rel.lower().endswith(".md") and snapshot.is_regular_file(resolved_rel):
                extra_md_rels.append(resolved_rel)

    if extra_md_rels:
        snapshot.preload(extra_md_rels)

    anchor_cache: dict[str, set[str]] = {}
    for doc, links in doc_links.items():
        if _pinned_doc_needs_attention(links, target_low, snapshot, anchor_cache):
            matched.add(doc)
    return sorted(matched)


def _compute_candidate_scope(
    repo_dir: Path,
    base_sha: str,
    ref_sha: str,
    policy: dict[str, Any],
) -> tuple[list[tuple[str, str]], list[str], list[str], list[str], bool, dict[str, str]]:
    """Identical pinned-snapshot candidate & inbound-check scope across analyze, verify-edits, verify-commit, and check."""
    changed_entries = _git_diff_status(repo_dir, base_sha, ref_sha)
    tree_entries = _git_tree_entries(repo_dir, ref_sha)
    candidate_docs, already_updated, out_of_scope_notes = compute_candidate_docs(
        repo_dir, changed_entries, policy, pinned_tree_paths=set(tree_entries.keys())
    )
    changed_link_targets = [
        rel
        for st, rel in changed_entries
        if rel.lower().endswith(".md")
        or st in ("D", "T")
        or (st != "D" and tree_entries.get(rel) not in _REGULAR_FILE_MODES)
    ]
    needs_inbound_scan = bool(changed_link_targets) or bool(candidate_docs)
    if needs_inbound_scan:
        pinned_extra = _find_pinned_inbound_and_broken_docs(
            repo_dir, ref_sha, changed_link_targets, policy, tree_entries=tree_entries
        )
        candidate_docs = sorted(set(candidate_docs) | set(pinned_extra))
    return changed_entries, candidate_docs, already_updated, out_of_scope_notes, needs_inbound_scan, tree_entries


def _pinned_living_docs(tree_paths: set[str], policy: dict[str, Any]) -> list[str]:
    return sorted(p for p in tree_paths if is_allowed_living_doc(p, policy))


# ---------------------------------------------------------------------------
# Subcommand: analyze
# ---------------------------------------------------------------------------

def _has_meaningful_behavior_delta(
    changed_entries: list[tuple[str, str]],
    behavior_items: list[dict[str, Any]],
) -> tuple[bool, str]:
    non_trivial_code: list[str] = []
    for _status, rel in changed_entries:
        low = rel.lower()
        if low.endswith(".md") or _is_test_path(low) or low in TRIVIAL_SKIP_EXACT:
            continue
        non_trivial_code.append(rel)

    if not non_trivial_code:
        if any(_is_test_path(rel) for _s, rel in changed_entries) and not any(
            rel.lower().endswith(".md") for _s, rel in changed_entries
        ):
            return False, "tests_only"
        if all(rel.lower().endswith(".md") for _s, rel in changed_entries) and changed_entries:
            return False, "docs_only_clean"
        if all(rel.lower() in TRIVIAL_SKIP_EXACT for _s, rel in changed_entries) and changed_entries:
            return False, "trivial_metadata_only"
        return False, "no_behavior_changes"

    behavior_by_path = {item["path"]: item for item in behavior_items}
    meaningful = [
        p
        for p in non_trivial_code
        if not behavior_by_path.get(p, {}).get("formattingOnly", False)
        and not behavior_by_path.get(p, {}).get("trivialVersionOnly", False)
    ]
    if not meaningful:
        if all(behavior_by_path.get(p, {}).get("trivialVersionOnly", False) for p in non_trivial_code):
            return False, "trivial_metadata_only"
        return False, "formatting_or_comments_only"
    return True, "behavior_changes_require_doc_verification"


def _analyze_behavior_items(
    repo_dir: Path,
    merge_base_sha: str,
    head_sha: str,
    changed_entries: list[tuple[str, str]],
) -> list[dict[str, Any]]:
    inspectable = [
        (st, rel)
        for st, rel in changed_entries
        if not rel.lower().endswith(".md") and not _is_test_path(rel) and rel.lower() not in TRIVIAL_SKIP_EXACT
    ]
    blob_exts = frozenset({".py", ".h", ".hpp", ".cpp", ".cc", ".inl", ".cs", ".json", ".ini"})
    specs: list[tuple[str, str]] = []
    for st, rel in inspectable:
        if Path(rel.lower()).suffix not in blob_exts:
            continue
        if st != "A":
            specs.append((merge_base_sha, rel))
        if st != "D":
            specs.append((head_sha, rel))

    blobs = _git_batch_read_blobs(repo_dir, specs)
    items = [
        _extract_file_behavior_from_blobs(
            st,
            rel,
            blobs.get((merge_base_sha, rel)),
            blobs.get((head_sha, rel)),
        )
        for st, rel in inspectable
    ]
    items.sort(key=lambda item: item["path"])
    return items


def cmd_analyze(args: argparse.Namespace) -> int:
    repo_dir = Path(args.repo).resolve()
    cfg_path = Path(args.config).resolve() if args.config else None
    policy = _resolve_doc_policy(_load_doc_config(cfg_path))
    if policy["policyErrors"]:
        print(json.dumps({"valid": False, "needsDocUpdate": False, "policyErrors": policy["policyErrors"]}, indent=2))
        return 1

    base_sha, head_sha, merge_base_sha = _resolve_commits_and_merge_base(repo_dir, args.base, args.head)
    changed_entries, candidate_docs, already_updated, out_of_scope_notes, needs_inbound_scan, tree_entries = _compute_candidate_scope(
        repo_dir, base_sha, head_sha, policy
    )
    changed_files = [rel for _st, rel in changed_entries]
    behavior_items = _analyze_behavior_items(repo_dir, merge_base_sha, head_sha, changed_entries)

    snapshot = _TreeSnapshot(repo_dir, head_sha, tree_entries)
    inbound_pool = _pinned_living_docs(snapshot.tree_paths, policy) if needs_inbound_scan else None
    deterministic_issues = run_deterministic_doc_checks(
        repo_dir, candidate_docs, inbound_doc_pool=inbound_pool, snapshot=snapshot
    )

    if not policy["enabled"]:
        needs_update = False
        reason = "disabled"
    elif deterministic_issues:
        needs_update = True
        reason = "deterministic_doc_issues_found"
    elif not candidate_docs:
        needs_update = False
        reason = "no_candidate_docs"
    else:
        needs_update, reason = _has_meaningful_behavior_delta(changed_entries, behavior_items)

    payload = {
        "enabled": policy["enabled"],
        "baseSha": base_sha,
        "mergeBaseSha": merge_base_sha,
        "headSha": head_sha,
        "changedFileCount": len(changed_files),
        "changedFiles": changed_files,
        "needsDocUpdate": needs_update,
        "reason": reason,
        "candidateDocs": candidate_docs,
        "alreadyUpdatedDocs": already_updated,
        "allowedDocPaths": policy["allowedDocPaths"],
        "immutableDocPrefixes": sorted(
            set(HARD_IMMUTABLE_PREFIXES) | set(HARD_IMMUTABLE_EXACT) | set(policy["extraImmutable"])
        ),
        "allowNewDocs": policy["allowNewDocs"],
        "verifiedBehavior": behavior_items,
        "deterministicIssues": deterministic_issues,
        "notes": out_of_scope_notes,
    }
    print(json.dumps(payload, indent=2))
    return 0


# ---------------------------------------------------------------------------
# Subcommands: verify-edits & verify-commit
# ---------------------------------------------------------------------------

def _parse_porcelain_z(repo_dir: Path, extra_args: list[str] | None = None) -> list[tuple[str, str]]:
    cmd = ["status", "--porcelain", "-z", "--untracked-files=all"]
    if extra_args:
        cmd.extend(extra_args)
    out = _git_run(repo_dir, cmd).stdout
    tokens = out.split("\x00")
    entries: list[tuple[str, str]] = []
    idx = 0
    while idx < len(tokens):
        rec = tokens[idx]
        idx += 1
        if not rec or len(rec) < 4:
            continue
        xy = rec[:2]
        path_a = _norm_rel(rec[3:])
        if "R" in xy or "C" in xy:
            if idx < len(tokens):
                path_b = _norm_rel(tokens[idx])
                idx += 1
                if path_b:
                    entries.append(("D ", path_b))
            if path_a:
                entries.append(("A ", path_a))
        else:
            entries.append((xy, path_a))
    return entries


def _check_git_clean_head_and_ops(
    repo_dir: Path,
    expected_head: str,
    forbidden: list[dict[str, str]],
) -> None:
    if not is_valid_sha(expected_head):
        raise ValueError(f"Invalid --expected-head SHA: {expected_head}")
    actual_head = _git_run(repo_dir, ["rev-parse", "--verify", "HEAD^{commit}"]).stdout.strip()
    if actual_head.lower() != expected_head.lower():
        forbidden.append({"path": "HEAD", "reason": "head_drift_unexpected_commit"})

    for marker in _GIT_IN_PROGRESS_MARKERS:
        p = _git_run(repo_dir, ["rev-parse", "--git-path", marker], check=False).stdout.strip()
        if p and (repo_dir / p if not Path(p).is_absolute() else Path(p)).exists():
            forbidden.append({"path": marker, "reason": "unexpected_git_operation_in_progress"})


def _check_ignored_protected_files(repo_dir: Path, forbidden: list[dict[str, str]]) -> None:
    """Detect untracked ignored files dropped under .agents/ or .claude/ (excluding __pycache__)."""
    protected_dirs = [d for d in (".agents", ".claude") if (repo_dir / d).exists()]
    if not protected_dirs:
        return
    entries = _parse_porcelain_z(repo_dir, ["--ignored=matching", "--", *protected_dirs])
    for xy, rel in entries:
        if xy != "!!" or not rel:
            continue
        parts_low = [p.lower() for p in Path(rel).parts]
        if "__pycache__" in parts_low or rel.lower().endswith((".pyc", ".pyo")):
            continue
        forbidden.append({"path": rel, "reason": "ignored_protected_file_created"})


def _validate_edit_entry(
    repo_dir: Path,
    xy: str,
    rel: str,
    policy: dict[str, Any],
    candidate_set_low: set[str] | None,
    tree_modes: dict[str, str],
    index_modes: dict[str, str],
) -> str | None:
    if xy[0] not in (" ", "?"):
        return "staged_index_changes_forbidden"
    if "D" in xy:
        return "deleting_files_forbidden"
    is_untracked = xy == "??" or "A" in xy
    if is_untracked and not policy["allowNewDocs"]:
        return "creating_new_files_forbidden"
    if _matches_immutable(rel, policy["extraImmutable"]):
        return "immutable_or_protected_path"
    if not _matches_allowed(rel, policy["allowedDocPaths"]):
        return "outside_allowed_living_docs"
    if candidate_set_low is not None and rel.lower() not in candidate_set_low:
        return "outside_candidate_docs"

    if not is_untracked:
        t_mode = tree_modes.get(rel)
        i_mode = index_modes.get(rel)
        if t_mode not in _REGULAR_FILE_MODES or i_mode not in _REGULAR_FILE_MODES:
            return "non_regular_git_mode_forbidden"

    if _has_link_or_junction_component(repo_dir, rel):
        return "symlink_or_junction_forbidden"

    full = repo_dir / rel
    resolved = full.resolve()
    if repo_dir not in resolved.parents or not resolved.is_file():
        return "escapes_repo_or_not_regular_file"
    resolved_rel = resolved.relative_to(repo_dir).as_posix()
    if _matches_immutable(resolved_rel, policy["extraImmutable"]) or not _matches_allowed(
        resolved_rel, policy["allowedDocPaths"]
    ):
        return "resolved_path_forbidden"
    return None


def cmd_verify_edits(args: argparse.Namespace) -> int:
    repo_dir = Path(args.repo).resolve()
    cfg_path = Path(args.config).resolve() if args.config else None
    policy = _resolve_doc_policy(_load_doc_config(cfg_path))
    if policy["policyErrors"]:
        print(
            json.dumps(
                {
                    "valid": False,
                    "hasChanges": False,
                    "allowedModifiedFiles": [],
                    "candidateDocs": [],
                    "forbiddenFiles": [{"path": ".agents/orchestrator.json", "reason": e} for e in policy["policyErrors"]],
                    "deterministicIssues": [],
                    "policyErrors": policy["policyErrors"],
                },
                indent=2,
            )
        )
        return 1

    forbidden: list[dict[str, str]] = []
    _check_git_clean_head_and_ops(repo_dir, args.expected_head, forbidden)
    _check_ignored_protected_files(repo_dir, forbidden)

    candidate_docs: list[str] = []
    candidate_set_low: set[str] | None = None
    any_md_changed = False
    tree_entries: dict[str, str] | None = None
    if args.base:
        base_sha, head_sha, _ = _resolve_commits_and_merge_base(repo_dir, args.base, args.expected_head)
        _, candidate_docs, _, _, any_md_changed, tree_entries = _compute_candidate_scope(
            repo_dir, base_sha, head_sha, policy
        )
        # Always enforce candidate set when --base is provided (even when empty).
        candidate_set_low = {c.lower() for c in candidate_docs}

    status_entries = _parse_porcelain_z(repo_dir)
    all_paths = [rel for _xy, rel in status_entries if rel]
    tree_modes = _git_tree_modes(repo_dir, "HEAD", all_paths)
    index_modes = _git_index_modes(repo_dir, all_paths)

    allowed_modified: list[str] = []
    seen: set[str] = set()
    for xy, rel in status_entries:
        if not rel or rel in seen:
            continue
        seen.add(rel)
        err_reason = _validate_edit_entry(
            repo_dir, xy, rel, policy, candidate_set_low, tree_modes, index_modes
        )
        if err_reason is not None:
            forbidden.append({"path": rel, "reason": err_reason})
        else:
            allowed_modified.append(rel)

    allowed_modified.sort()
    docs_to_verify = sorted(set(candidate_docs) | set(allowed_modified))
    deterministic_issues: list[dict[str, Any]] = []
    if docs_to_verify or any_md_changed or allowed_modified:
        if tree_entries is None:
            tree_entries = _git_tree_entries(repo_dir, args.expected_head)
        overlays = {rel: (repo_dir / rel).read_bytes() for rel in allowed_modified if (repo_dir / rel).is_file()}
        snapshot = _TreeSnapshot(repo_dir, args.expected_head, tree_entries, overlays=overlays)
        inbound_pool = _pinned_living_docs(snapshot.tree_paths, policy) if (any_md_changed or allowed_modified) else None
        deterministic_issues = run_deterministic_doc_checks(
            repo_dir, docs_to_verify, inbound_doc_pool=inbound_pool, snapshot=snapshot
        )
    valid = not forbidden and not deterministic_issues

    payload = {
        "valid": valid,
        "hasChanges": bool(allowed_modified or forbidden),
        "allowedModifiedFiles": allowed_modified,
        "candidateDocs": candidate_docs,
        "forbiddenFiles": forbidden,
        "deterministicIssues": deterministic_issues,
    }
    print(json.dumps(payload, indent=2))
    return 0 if valid else 1


def _parse_raw_commit_diff(repo_dir: Path, parent_sha: str, head_sha: str) -> list[tuple[str, str, str, str]]:
    """Return list of (status_code, old_mode, new_mode, rel_path) from git diff --raw --no-renames -z."""
    out = _git_run(
        repo_dir,
        ["diff", "--raw", "--no-renames", "-z", parent_sha, head_sha, "--"],
    ).stdout
    tokens = out.split("\x00")
    entries: list[tuple[str, str, str, str]] = []
    idx = 0
    while idx < len(tokens):
        meta = tokens[idx]
        idx += 1
        if not meta or not meta.startswith(":"):
            continue
        if idx >= len(tokens):
            break
        rel = _norm_rel(tokens[idx])
        idx += 1
        parts = meta[1:].split(" ")
        if len(parts) >= 5 and rel:
            old_mode = parts[0]
            new_mode = parts[1]
            status = parts[4][0].upper()
            entries.append((status, old_mode, new_mode, rel))
    return entries


def _validate_commit_entry(
    status: str,
    old_mode: str,
    new_mode: str,
    rel: str,
    policy: dict[str, Any],
    candidate_set_low: set[str] | None,
) -> str | None:
    if status == "D":
        return "deleting_files_forbidden"
    if status == "A" and not policy["allowNewDocs"]:
        return "creating_new_files_forbidden"
    if status not in ("M", "A"):
        return f"unsupported_commit_status_{status}"
    if new_mode not in _REGULAR_FILE_MODES:
        return f"non_regular_commit_mode_{new_mode}"
    if status == "M" and old_mode != new_mode:
        return f"file_mode_changed_{old_mode}_to_{new_mode}"
    if status == "A" and new_mode != "100644":
        return f"new_file_mode_must_be_100644_got_{new_mode}"
    if _matches_immutable(rel, policy["extraImmutable"]):
        return "immutable_or_protected_path"
    if not _matches_allowed(rel, policy["allowedDocPaths"]):
        return "outside_allowed_living_docs"
    if candidate_set_low is not None and rel.lower() not in candidate_set_low:
        return "outside_candidate_docs"
    return None


def cmd_verify_commit(args: argparse.Namespace) -> int:
    repo_dir = Path(args.repo).resolve()
    cfg_path = Path(args.config).resolve() if args.config else None
    policy = _resolve_doc_policy(_load_doc_config(cfg_path))
    if policy["policyErrors"]:
        print(
            json.dumps(
                {
                    "valid": False,
                    "committedFiles": [],
                    "forbiddenFiles": [{"path": ".agents/orchestrator.json", "reason": e} for e in policy["policyErrors"]],
                    "deterministicIssues": [],
                    "policyErrors": policy["policyErrors"],
                },
                indent=2,
            )
        )
        return 1

    expected_parent = str(args.expected_parent)
    if not is_valid_sha(expected_parent):
        raise ValueError(f"Invalid --expected-parent SHA: {expected_parent}")
    if not is_safe_ref_name(args.head):
        raise ValueError(f"Unsafe --head ref: {args.head}")

    forbidden: list[dict[str, str]] = []
    head_sha = _git_run(repo_dir, ["rev-parse", "--verify", f"{args.head}^{{commit}}"]).stdout.strip()
    checked_out_head = _git_run(repo_dir, ["rev-parse", "--verify", "HEAD^{commit}"]).stdout.strip()
    if head_sha.lower() != checked_out_head.lower():
        forbidden.append({"path": "HEAD", "reason": "commit_head_does_not_match_checkout"})

    parents_line = _git_run(repo_dir, ["rev-list", "--parents", "-n", "1", head_sha]).stdout.strip().split()
    parents = parents_line[1:]
    if len(parents) != 1 or parents[0].lower() != expected_parent.lower():
        forbidden.append({"path": "HEAD", "reason": "unexpected_commit_parent_or_count"})

    if _parse_porcelain_z(repo_dir):
        forbidden.append({"path": ".", "reason": "worktree_or_index_not_clean"})
    _check_ignored_protected_files(repo_dir, forbidden)

    candidate_docs: list[str] = []
    candidate_set_low: set[str] | None = None
    any_md_changed = False
    if args.base:
        base_sha, _, _ = _resolve_commits_and_merge_base(repo_dir, args.base, expected_parent)
        _, candidate_docs, _, _, any_md_changed, _ = _compute_candidate_scope(
            repo_dir, base_sha, expected_parent, policy
        )
        candidate_set_low = {c.lower() for c in candidate_docs}

    committed_files: list[str] = []
    raw_entries = _parse_raw_commit_diff(repo_dir, expected_parent, head_sha)
    if not raw_entries:
        forbidden.append({"path": "HEAD", "reason": "empty_doc_commit"})

    for status, old_mode, new_mode, rel in raw_entries:
        err_reason = _validate_commit_entry(status, old_mode, new_mode, rel, policy, candidate_set_low)
        if err_reason is not None:
            forbidden.append({"path": rel, "reason": err_reason})
        else:
            committed_files.append(rel)

    committed_files.sort()
    docs_to_verify = sorted(set(candidate_docs) | set(committed_files))
    deterministic_issues: list[dict[str, Any]] = []
    if docs_to_verify or any_md_changed or committed_files:
        head_tree_entries = _git_tree_entries(repo_dir, head_sha)
        snapshot = _TreeSnapshot(repo_dir, head_sha, head_tree_entries)
        inbound_pool = _pinned_living_docs(snapshot.tree_paths, policy) if (any_md_changed or committed_files) else None
        deterministic_issues = run_deterministic_doc_checks(
            repo_dir, docs_to_verify, inbound_doc_pool=inbound_pool, snapshot=snapshot
        )
    valid = not forbidden and not deterministic_issues
    payload = {
        "valid": valid,
        "headSha": head_sha,
        "expectedParent": expected_parent,
        "committedFiles": committed_files,
        "candidateDocs": candidate_docs,
        "forbiddenFiles": forbidden,
        "deterministicIssues": deterministic_issues,
    }
    print(json.dumps(payload, indent=2))
    return 0 if valid else 1


# ---------------------------------------------------------------------------
# Subcommand: check (standalone deterministic living-doc integrity audit)
# ---------------------------------------------------------------------------

def cmd_check(args: argparse.Namespace) -> int:
    repo_dir = Path(args.repo).resolve()
    cfg_path = Path(args.config).resolve() if args.config else None
    policy = _resolve_doc_policy(_load_doc_config(cfg_path))
    if policy["policyErrors"]:
        print(json.dumps({"valid": False, "checkedDocs": [], "issueCount": 0, "deterministicIssues": [], "policyErrors": policy["policyErrors"]}, indent=2))
        return 1

    inbound_pool: list[str] | None = None
    snapshot: _TreeSnapshot | None = None
    if args.base:
        head_ref = args.head or "HEAD"
        base_sha, head_sha, _ = _resolve_commits_and_merge_base(repo_dir, args.base, head_ref)
        if args.paths:
            tree_entries = _git_tree_entries(repo_dir, head_sha)
            snapshot = _TreeSnapshot(repo_dir, head_sha, tree_entries)
            target_docs = [_norm_rel(p) for p in args.paths if _norm_rel(p)]
        else:
            _, target_docs, _, _, needs_inbound, tree_entries = _compute_candidate_scope(
                repo_dir, base_sha, head_sha, policy
            )
            snapshot = _TreeSnapshot(repo_dir, head_sha, tree_entries)
            if needs_inbound:
                inbound_pool = _pinned_living_docs(snapshot.tree_paths, policy)
    elif args.head:
        if not is_safe_ref_name(args.head):
            raise ValueError(f"Unsafe --head ref: {args.head}")
        head_sha = _git_run(repo_dir, ["rev-parse", "--verify", f"{args.head}^{{commit}}"]).stdout.strip()
        tree_entries = _git_tree_entries(repo_dir, head_sha)
        snapshot = _TreeSnapshot(repo_dir, head_sha, tree_entries)
        target_docs = (
            [_norm_rel(p) for p in args.paths if _norm_rel(p)]
            if args.paths
            else _pinned_living_docs(snapshot.tree_paths, policy)
        )
    elif args.paths:
        target_docs = [_norm_rel(p) for p in args.paths if _norm_rel(p)]
    else:
        target_docs = _existing_living_docs(repo_dir, policy)

    issues = run_deterministic_doc_checks(
        repo_dir, target_docs, inbound_doc_pool=inbound_pool, snapshot=snapshot
    )
    payload = {
        "valid": len(issues) == 0,
        "checkedDocs": sorted(set(target_docs)),
        "issueCount": len(issues),
        "deterministicIssues": issues,
    }
    print(json.dumps(payload, indent=2))
    return 0 if not issues else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deterministic documentation impact analyzer, behavior extractor, and edit/commit verifier."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_analyze = sub.add_parser("analyze", help="Analyze diff behavior and map to living documentation targets.")
    p_analyze.add_argument("--config", default=".agents/orchestrator.json")
    p_analyze.add_argument("--repo", default=".")
    p_analyze.add_argument("--base", required=True)
    p_analyze.add_argument("--head", default="HEAD")
    p_analyze.set_defaults(func=cmd_analyze)

    p_verify = sub.add_parser(
        "verify-edits",
        help="Verify HEAD pin, clean index, living-doc boundaries, Git modes, and DOC-1..DOC-4.",
    )
    p_verify.add_argument("--config", default=".agents/orchestrator.json")
    p_verify.add_argument("--repo", default=".")
    p_verify.add_argument("--expected-head", required=True)
    p_verify.add_argument("--base", default=None)
    p_verify.set_defaults(func=cmd_verify_edits)

    p_vcommit = sub.add_parser(
        "verify-commit",
        help="Verify a single coordinator doc commit on top of --expected-parent before pushing.",
    )
    p_vcommit.add_argument("--config", default=".agents/orchestrator.json")
    p_vcommit.add_argument("--repo", default=".")
    p_vcommit.add_argument("--expected-parent", required=True)
    p_vcommit.add_argument("--head", default="HEAD")
    p_vcommit.add_argument("--base", default=None)
    p_vcommit.set_defaults(func=cmd_verify_commit)

    p_check = sub.add_parser("check", help="Run deterministic DOC-1..DOC-4 checks on living docs.")
    p_check.add_argument("--config", default=".agents/orchestrator.json")
    p_check.add_argument("--repo", default=".")
    p_check.add_argument("--base", default=None)
    p_check.add_argument("--head", default=None)
    p_check.add_argument("--paths", nargs="*", default=None)
    p_check.set_defaults(func=cmd_check)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
