"""Thread-safe shared scanning context for deterministic quality gates.

A single `ScanContext` instance is created per gate-runner invocation (or lazily inside an
individual gate) so git queries, directory walks, file reads, C++ stripping/method parsing,
Python AST parsing, JSON parsing, and waiver loading happen at most once per path across
all gates executing in the same process.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import threading
import warnings
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple, Union

from .common import (
    GateReport,
    ParsedMethod,
    extract_cpp_methods,
    git_changed_files as _git_changed_files,
    git_rev_parse as _git_rev_parse,
    is_git_repo as _is_git_repo,
    iter_repo_files,
    load_waivers,
    run_cmd,
    strip_cpp_comments_and_strings,
)

_UNSET = object()
_WARNINGS_LOCK = threading.Lock()


def _is_safe_git_ref(ref: str) -> bool:
    return bool(ref) and not ref.lstrip().startswith("-")


def _reject_non_finite_constant(const: str) -> Any:
    raise ValueError(f"Non-finite JSON constant: {const}")


class ScanContext:
    """Thread-safe shared cache of git state, filesystem walks, file contents, and parses."""

    def __init__(self, repo: Path) -> None:
        self.repo: Path = Path(repo).resolve()
        self._lock = threading.RLock()

        # Git state caches
        self._is_git_repo_val: Any = _UNSET
        self._rev_parse_cache: Dict[str, Optional[str]] = {}
        self._changed_status_cache: Dict[Tuple[str, str], Optional[List[Tuple[str, str]]]] = {}
        self._ls_files_val: Any = _UNSET

        # Per-path lazy caches (keyed by normalized case-folded absolute path string)
        self._bytes_cache: Dict[str, bytes] = {}
        self._text_cache: Dict[str, str] = {}
        self._lines_cache: Dict[str, List[str]] = {}
        self._stripped_cpp_cache: Dict[str, str] = {}
        self._stripped_cpp_lines_cache: Dict[str, List[str]] = {}
        self._cpp_methods_cache: Dict[str, List[ParsedMethod]] = {}
        self._python_parse_cache: Dict[
            str, Tuple[Optional[ast.Module], Optional[SyntaxError], List[Tuple[int, str]]]
        ] = {}
        self._python_compile_cache: Dict[
            str, Tuple[Optional[SyntaxError], List[Tuple[int, str]]]
        ] = {}
        self._parsed_json_cache: Dict[str, Tuple[Any, Optional[Exception]]] = {}
        self._sha256_cache: Dict[str, str] = {}

        # Directory walk & waiver caches
        self._repo_files_cache: Dict[
            Tuple[Optional[Tuple[str, ...]], Optional[frozenset[str]]], List[Path]
        ] = {}
        self._waivers_cache: Dict[Optional[str], Dict[str, str]] = {}

    def _resolve_path(self, path: Union[Path, str]) -> Tuple[Path, str]:
        p = Path(path)
        if not p.is_absolute():
            p = self.repo / p
        key = os.path.normcase(os.path.normpath(str(p)))
        return p, key

    # ------------------------------------------------------------------
    # Single-shot cached git state
    # ------------------------------------------------------------------

    def is_git_repo(self) -> bool:
        with self._lock:
            if self._is_git_repo_val is not _UNSET:
                return bool(self._is_git_repo_val)
        val = _is_git_repo(self.repo)
        with self._lock:
            if self._is_git_repo_val is _UNSET:
                self._is_git_repo_val = val
            return bool(self._is_git_repo_val)

    def rev_parse(self, ref: str) -> Optional[str]:
        if not _is_safe_git_ref(ref):
            return None
        with self._lock:
            if ref in self._rev_parse_cache:
                return self._rev_parse_cache[ref]
        sha = _git_rev_parse(self.repo, ref)
        with self._lock:
            self._rev_parse_cache.setdefault(ref, sha)
            return self._rev_parse_cache[ref]

    def prewarm_refs(self, refs: Sequence[str]) -> bool:
        """Resolve `is_git_repo` and multiple git commit refs in a single `git rev-parse` subprocess."""
        clean_refs = [r for r in dict.fromkeys(refs) if _is_safe_git_ref(r)]
        if not clean_refs:
            return self.is_git_repo()
        argv = [
            "git",
            "rev-parse",
            "--is-inside-work-tree",
            *(f"{r}^{{commit}}" for r in clean_refs),
        ]
        code, out, _ = run_cmd(argv, cwd=self.repo)
        lines = [line.strip() for line in out.splitlines() if line.strip()]
        if code == 0 and len(lines) == 1 + len(clean_refs) and lines[0] == "true":
            with self._lock:
                self._is_git_repo_val = True
                for ref, sha in zip(clean_refs, lines[1:]):
                    self._rev_parse_cache[ref] = sha
            return True
        return self.is_git_repo()

    def changed_status(self, base: str, head: str) -> Optional[List[Tuple[str, str]]]:
        """Return list of `(status, rel_path)` pairs via a single `git diff --name-status` call."""
        if not _is_safe_git_ref(base) or not _is_safe_git_ref(head):
            return None
        cache_key = (base, head)
        with self._lock:
            if cache_key in self._changed_status_cache:
                cached = self._changed_status_cache[cache_key]
                return list(cached) if cached is not None else None

        base_sha = self.rev_parse(base)
        head_sha = self.rev_parse(head)
        parsed: Optional[List[Tuple[str, str]]]
        if not base_sha or not head_sha:
            parsed = None
        else:
            code, out, _ = run_cmd(
                [
                    "git",
                    "-c",
                    "core.quotepath=false",
                    "diff",
                    "--name-status",
                    "--no-renames",
                    "-z",
                    f"{base_sha}...{head_sha}",
                    "--",
                ],
                cwd=self.repo,
            )
            if code != 0:
                parsed = None
            else:
                entries: List[Tuple[str, str]] = []
                tokens = out.split("\x00")
                idx = 0
                n_tokens = len(tokens)
                while idx < n_tokens:
                    status = tokens[idx].strip()
                    if not status:
                        idx += 1
                        continue
                    if status.startswith(("R", "C")):
                        if idx + 2 < n_tokens:
                            old_rel = tokens[idx + 1]
                            new_rel = tokens[idx + 2]
                            if old_rel:
                                entries.append(("D", old_rel))
                            if new_rel:
                                entries.append(("A", new_rel))
                            idx += 3
                        else:
                            break
                    else:
                        if idx + 1 < n_tokens:
                            rel = tokens[idx + 1]
                            if rel:
                                entries.append((status, rel))
                            idx += 2
                        else:
                            break
                parsed = entries

        with self._lock:
            self._changed_status_cache[cache_key] = parsed
            return list(parsed) if parsed is not None else None

    def changed_files(self, base: str, head: str) -> Optional[List[str]]:
        """Return ACMR changed relative paths derived from cached `changed_status()`."""
        statuses = self.changed_status(base, head)
        if statuses is None:
            return None
        return [rel for status, rel in statuses if status and status[0] in ("A", "C", "M", "R")]

    def ls_files(self) -> Optional[List[str]]:
        """Return cached list of git-tracked relative paths."""
        with self._lock:
            if self._ls_files_val is not _UNSET:
                return list(self._ls_files_val) if self._ls_files_val is not None else None

        code, out, _ = run_cmd(["git", "-c", "core.quotepath=false", "ls-files"], cwd=self.repo)
        result: Optional[List[str]]
        if code != 0:
            result = None
        else:
            result = [line.strip() for line in out.splitlines() if line.strip()]

        with self._lock:
            self._ls_files_val = result
            return list(result) if result is not None else None

    # ------------------------------------------------------------------
    # Per-path lazy caches
    # ------------------------------------------------------------------

    def read_bytes(self, path: Union[Path, str]) -> bytes:
        p, key = self._resolve_path(path)
        with self._lock:
            cached = self._bytes_cache.get(key)
            if cached is not None:
                return cached
        data = p.read_bytes()
        with self._lock:
            self._bytes_cache.setdefault(key, data)
            return self._bytes_cache[key]

    def read_text(self, path: Union[Path, str]) -> str:
        p, key = self._resolve_path(path)
        with self._lock:
            cached = self._text_cache.get(key)
            if cached is not None:
                return cached
        raw_bytes = self.read_bytes(p)
        text = raw_bytes.decode("utf-8", errors="replace")
        if "\r" in text:
            text = text.replace("\r\n", "\n").replace("\r", "\n")
        with self._lock:
            self._text_cache.setdefault(key, text)
            return self._text_cache[key]

    def read_lines(self, path: Union[Path, str]) -> List[str]:
        p, key = self._resolve_path(path)
        with self._lock:
            cached = self._lines_cache.get(key)
            if cached is not None:
                return cached
        lines = self.read_text(p).splitlines()
        with self._lock:
            self._lines_cache.setdefault(key, lines)
            return self._lines_cache[key]

    def stripped_cpp(self, path: Union[Path, str]) -> str:
        p, key = self._resolve_path(path)
        with self._lock:
            cached = self._stripped_cpp_cache.get(key)
            if cached is not None:
                return cached
        cleaned = strip_cpp_comments_and_strings(self.read_text(p))
        with self._lock:
            self._stripped_cpp_cache.setdefault(key, cleaned)
            return self._stripped_cpp_cache[key]

    def stripped_cpp_lines(self, path: Union[Path, str]) -> List[str]:
        p, key = self._resolve_path(path)
        with self._lock:
            cached = self._stripped_cpp_lines_cache.get(key)
            if cached is not None:
                return cached
        lines = self.stripped_cpp(p).splitlines()
        with self._lock:
            self._stripped_cpp_lines_cache.setdefault(key, lines)
            return self._stripped_cpp_lines_cache[key]

    def cpp_methods(self, path: Union[Path, str]) -> List[ParsedMethod]:
        p, key = self._resolve_path(path)
        with self._lock:
            cached = self._cpp_methods_cache.get(key)
            if cached is not None:
                return cached
        text = self.read_text(p)
        cleaned = self.stripped_cpp(p)
        methods = extract_cpp_methods(text, cleaned=cleaned)
        with self._lock:
            self._cpp_methods_cache.setdefault(key, methods)
            return self._cpp_methods_cache[key]

    def python_ast_and_warnings(
        self,
        path: Union[Path, str],
        *,
        compile_code: bool = True,
    ) -> Tuple[Optional[ast.Module], Optional[SyntaxError], List[Tuple[int, str]]]:
        """Parse (and optionally compile) a Python file with thread-safe `SyntaxWarning` capture."""
        p, key = self._resolve_path(path)
        filename_arg = str(p)

        with self._lock:
            parse_entry = self._python_parse_cache.get(key)

        if parse_entry is None:
            source = self.read_text(p)
            parse_warns: List[Tuple[int, str]] = []
            tree: Optional[ast.Module] = None
            parse_exc: Optional[SyntaxError] = None
            with _WARNINGS_LOCK:
                try:
                    with warnings.catch_warnings(record=True) as w_parse:
                        warnings.simplefilter("always", SyntaxWarning)
                        tree = ast.parse(source, filename=filename_arg)
                    for w in w_parse:
                        if issubclass(w.category, SyntaxWarning) and w.filename == filename_arg:
                            parse_warns.append((w.lineno or 1, str(w.message)))
                except SyntaxError as exc:
                    parse_exc = exc
            parse_entry = (tree, parse_exc, parse_warns)
            with self._lock:
                self._python_parse_cache.setdefault(key, parse_entry)
                parse_entry = self._python_parse_cache[key]

        tree, parse_exc, parse_warns = parse_entry
        if not compile_code or parse_exc is not None or tree is None:
            return tree, parse_exc, list(parse_warns)

        with self._lock:
            comp_entry = self._python_compile_cache.get(key)

        if comp_entry is None:
            comp_warns: List[Tuple[int, str]] = []
            comp_exc: Optional[SyntaxError] = None
            with _WARNINGS_LOCK:
                try:
                    with warnings.catch_warnings(record=True) as w_comp:
                        warnings.simplefilter("always", SyntaxWarning)
                        compile(tree, filename_arg, "exec")
                    for w in w_comp:
                        if issubclass(w.category, SyntaxWarning) and w.filename == filename_arg:
                            comp_warns.append((w.lineno or 1, str(w.message)))
                except SyntaxError as exc:
                    comp_exc = exc
            comp_entry = (comp_exc, comp_warns)
            with self._lock:
                self._python_compile_cache.setdefault(key, comp_entry)
                comp_entry = self._python_compile_cache[key]

        comp_exc, comp_warns = comp_entry
        combined: List[Tuple[int, str]] = []
        seen: Set[Tuple[int, str]] = set()
        for item in (*parse_warns, *comp_warns):
            if item not in seen:
                seen.add(item)
                combined.append(item)

        if comp_exc is not None:
            return None, comp_exc, combined
        return tree, None, combined

    def python_ast(self, path: Union[Path, str]) -> Tuple[Optional[ast.AST], Optional[SyntaxError]]:
        tree, exc, _ = self.python_ast_and_warnings(path, compile_code=False)
        return tree, exc

    def parsed_json(self, path: Union[Path, str]) -> Tuple[Any, Optional[Exception]]:
        """Parse JSON strictly (rejecting invalid UTF-8 and NaN/Infinity constants) once per path."""
        p, key = self._resolve_path(path)
        with self._lock:
            cached = self._parsed_json_cache.get(key)
            if cached is not None:
                return cached
        raw_bytes = self.read_bytes(p)
        result: Tuple[Any, Optional[Exception]]
        try:
            text = raw_bytes.decode("utf-8")
            obj = json.loads(text, parse_constant=_reject_non_finite_constant)
            result = (obj, None)
        except (json.JSONDecodeError, ValueError) as exc:
            result = (None, exc)
        with self._lock:
            self._parsed_json_cache.setdefault(key, result)
            return self._parsed_json_cache[key]

    def file_sha256(self, path: Union[Path, str]) -> str:
        p, key = self._resolve_path(path)
        with self._lock:
            cached = self._sha256_cache.get(key)
            if cached is not None:
                return cached
        digest = hashlib.sha256(self.read_bytes(p)).hexdigest()
        with self._lock:
            self._sha256_cache.setdefault(key, digest)
            return self._sha256_cache[key]

    # ------------------------------------------------------------------
    # Directory discovery, waivers, and shared diff/path file collection
    # ------------------------------------------------------------------

    def repo_files(
        self,
        paths: Optional[Sequence[str]] = None,
        exts: Optional[Set[str]] = None,
    ) -> List[Path]:
        norm_paths: Optional[Tuple[str, ...]] = (
            tuple(str(p).replace("\\", "/") for p in paths) if paths is not None else None
        )
        norm_exts: Optional[frozenset[str]] = (
            frozenset(e.lower() for e in exts) if exts is not None else None
        )
        cache_key = (norm_paths, norm_exts)
        with self._lock:
            cached = self._repo_files_cache.get(cache_key)
            if cached is not None:
                return list(cached)

        found = iter_repo_files(self.repo, paths=paths, exts=exts)
        with self._lock:
            self._repo_files_cache.setdefault(cache_key, found)
            return list(self._repo_files_cache[cache_key])

    def waivers(self, decisions_path: Optional[Path]) -> Dict[str, str]:
        key: Optional[str] = None
        if decisions_path is not None:
            _, key = self._resolve_path(decisions_path)
        with self._lock:
            cached = self._waivers_cache.get(key)
            if cached is not None:
                return dict(cached)
        loaded = load_waivers(decisions_path)
        with self._lock:
            self._waivers_cache.setdefault(key, loaded)
            return dict(self._waivers_cache[key])

    def collect_files(
        self,
        base: Optional[str] = None,
        head: Optional[str] = None,
        paths: Optional[Sequence[str]] = None,
        exts: Optional[Set[str]] = None,
        default_roots: Optional[Sequence[str]] = None,
        report: Optional[GateReport] = None,
    ) -> List[Path]:
        """Resolve target files from git diff, explicit paths, or default roots with cached git calls."""
        if base or head:
            if not (base and head):
                if report is not None:
                    report.add_blocked("Both --base and --head are required for git diff mode.")
                return []
            if not self.is_git_repo():
                if report is not None:
                    report.add_blocked(f"Not a git repository: {self.repo}")
                return []
            if not self.rev_parse(base) or not self.rev_parse(head):
                if report is not None:
                    report.add_blocked(f"Invalid git revision(s): base={base}, head={head}")
                return []
            changed = self.changed_files(base, head)
            if changed is None:
                if report is not None:
                    report.add_blocked(f"Failed to compute git diff {base}...{head}")
                return []
            exts_lower = {e.lower() for e in exts} if exts is not None else None
            matched: List[Path] = []
            for rel in changed:
                fp = self.repo / rel
                if fp.is_file() and (exts_lower is None or fp.suffix.lower() in exts_lower):
                    matched.append(fp)
            return matched

        if paths:
            return self.repo_files(paths=paths, exts=exts)

        if default_roots is not None:
            existing_roots = [p for p in default_roots if (self.repo / p).exists()]
            if not existing_roots:
                return []
            return self.repo_files(paths=existing_roots, exts=exts)

        return self.repo_files(paths=None, exts=exts)


# ---------------------------------------------------------------------------
# Shared duck-typed ScanContext adapters & standard CLI runner
# ---------------------------------------------------------------------------

def ctx_is_git_repo(repo: Path, ctx: object) -> bool:
    if ctx is not None:
        attr = getattr(ctx, "is_git_repo", None)
        if isinstance(attr, bool):
            return attr
        if callable(attr):
            try:
                return bool(attr())
            except TypeError:
                return bool(attr(repo))
    return _is_git_repo(repo)


def ctx_rev_parse(repo: Path, ref: str, ctx: object) -> Optional[str]:
    if ctx is not None:
        fn = getattr(ctx, "rev_parse", None) or getattr(ctx, "git_rev_parse", None)
        if callable(fn):
            try:
                return fn(ref)
            except TypeError:
                return fn(repo, ref)
    return _git_rev_parse(repo, ref)


def ctx_changed_files(repo: Path, base: str, head: str, ctx: object) -> Optional[List[str]]:
    if ctx is not None:
        for name in ("git_changed_files", "changed_files", "get_changed_files"):
            attr = getattr(ctx, name, None)
            if isinstance(attr, (list, tuple)):
                return list(attr)
            if callable(attr):
                for call_args in ((base, head), (repo, base, head), ()):
                    try:
                        res = attr(*call_args)
                        if res is None or isinstance(res, list):
                            return res
                    except TypeError:
                        continue
    return _git_changed_files(repo, base, head)


def ctx_deleted_files(repo: Path, base: str, head: str, ctx: object) -> List[str]:
    if not _is_safe_git_ref(base) or not _is_safe_git_ref(head):
        return []
    if ctx is not None:
        status_fn = getattr(ctx, "changed_status", None)
        if callable(status_fn):
            try:
                statuses = status_fn(base, head)
                if statuses is not None:
                    return [rel for st, rel in statuses if st and st[0] == "D"]
            except TypeError:
                pass
        attr = getattr(ctx, "deleted_files", None)
        if isinstance(attr, (list, tuple)):
            return list(attr)
        if callable(attr):
            try:
                res = attr(base, head)
                return list(res) if res else []
            except TypeError:
                res = attr(repo, base, head)
                return list(res) if res else []
    base_sha = ctx_rev_parse(repo, base, ctx)
    head_sha = ctx_rev_parse(repo, head, ctx)
    if not base_sha or not head_sha:
        return []
    code, out, _ = run_cmd(
        [
            "git",
            "-c",
            "core.quotepath=false",
            "diff",
            "--name-only",
            "--no-renames",
            "--diff-filter=D",
            "-z",
            f"{base_sha}...{head_sha}",
            "--",
        ],
        cwd=repo,
    )
    if code != 0:
        return []
    return [tok for tok in out.split("\x00") if tok]


def ctx_ls_files(repo: Path, ctx: object) -> Optional[List[str]]:
    if ctx is not None:
        fn = getattr(ctx, "ls_files", None)
        if callable(fn):
            try:
                res = fn()
            except TypeError:
                res = fn(repo)
            return [p.replace("\\", "/") for p in res] if res is not None else None
    code, out, _ = run_cmd(["git", "-c", "core.quotepath=false", "ls-files"], cwd=repo)
    if code != 0:
        return None
    return [line.strip().replace("\\", "/") for line in out.splitlines() if line.strip()]


def ctx_read_bytes(fp: Path, ctx: object) -> bytes:
    if ctx is not None:
        reader = getattr(ctx, "read_bytes", None)
        if callable(reader):
            return reader(fp)
    return fp.read_bytes()


def ctx_read_text(fp: Path, ctx: object) -> str:
    if ctx is not None:
        reader = getattr(ctx, "read_text", None)
        if callable(reader):
            try:
                res = reader(fp)
                if isinstance(res, str):
                    return res
            except TypeError:
                pass
    return fp.read_text(encoding="utf-8", errors="replace")


def ctx_stripped_cpp(fp: Path, raw: str, ctx: object) -> str:
    if ctx is not None:
        for attr in ("stripped_cpp", "strip_cpp", "cleaned_cpp", "strip_cpp_comments_and_strings"):
            fn = getattr(ctx, attr, None)
            if callable(fn):
                for arg in (fp, raw):
                    try:
                        res = fn(arg)
                        if isinstance(res, str):
                            return res
                    except TypeError:
                        continue
    return strip_cpp_comments_and_strings(raw)


def ctx_cpp_methods(fp: Path, raw: str, ctx: object) -> List[ParsedMethod]:
    if ctx is not None:
        for attr in ("cpp_methods", "extract_cpp_methods"):
            fn = getattr(ctx, attr, None)
            if callable(fn):
                for arg in (fp, raw):
                    try:
                        res = fn(arg)
                        if isinstance(res, list):
                            return res
                    except TypeError:
                        continue
    return extract_cpp_methods(raw)


def ctx_load_waivers(repo: Path, decisions_path: Optional[Path], ctx: object) -> Dict[str, str]:
    if decisions_path is None:
        if ctx is not None:
            cached = getattr(ctx, "waivers", None)
            if isinstance(cached, dict):
                return cached
        candidate = repo / "docs" / "decisions.md"
        if candidate.is_file():
            decisions_path = candidate
    if ctx is not None:
        for attr in ("waivers", "load_waivers"):
            fn = getattr(ctx, attr, None)
            if callable(fn):
                try:
                    res = fn(decisions_path)
                    if isinstance(res, dict):
                        return res
                except TypeError:
                    continue
    return load_waivers(decisions_path)


def ctx_iter_repo_files(
    repo: Path,
    paths: Optional[Sequence[str]],
    exts: Optional[Set[str]],
    ctx: object,
) -> List[Path]:
    if ctx is not None:
        for attr in ("repo_files", "iter_repo_files"):
            fn = getattr(ctx, attr, None)
            if callable(fn):
                for call_args in ((), (repo,)):
                    try:
                        res = fn(*call_args, paths=paths, exts=exts)
                        if isinstance(res, list):
                            return res
                    except TypeError:
                        continue
    return iter_repo_files(repo, paths=paths, exts=exts)


def run_standard_gate_cli(
    description: str,
    run_fn: Callable[..., GateReport],
    argv: Optional[List[str]] = None,
) -> int:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--base", default=None, help="Base git revision for diff scan")
    parser.add_argument("--head", default=None, help="Head git revision for diff scan")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit file/directory paths to scan")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    report = run_fn(
        repo=args.repo.resolve(),
        base=args.base,
        head=args.head,
        paths=args.paths,
        decisions_path=args.decisions,
    )
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.to_markdown())
    return report.exit_code
