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
import math
import os
import threading
import warnings
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple, Union

from .common import (
    _DEFAULT_IGNORE_DIRS,
    GateReport,
    ParsedMethod,
    _scandir_entry_kind,
    _suffix_lower,
    _walk_dir_entries,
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


def _parse_finite_float(token: str) -> float:
    val = float(token)
    if not math.isfinite(val):
        raise ValueError(f"Non-finite number: {token}")
    return val


class ScanContext:
    """Thread-safe shared cache of git state, filesystem walks, file contents, and parses."""

    def __init__(self, repo: Path) -> None:
        self.repo: Path = Path(repo).resolve()
        self._lock = threading.RLock()
        self._inflight: Dict[Tuple[str, Any], threading.Event] = {}

        repo_str = str(self.repo)
        sep = os.sep
        self._repo_str: str = repo_str
        self._repo_prefix_norm: str = os.path.normcase(
            repo_str if repo_str.endswith(sep) else repo_str + sep
        )
        self._repo_prefix_len: int = len(self._repo_prefix_norm)
        self._rel_posix_cache: Dict[str, str] = {}
        self._rel_native_cache: Dict[str, str] = {}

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
        self._dir_entries_cache: Dict[str, List[Tuple[str, str]]] = {}
        self._repo_files_cache: Dict[
            Tuple[Optional[Tuple[str, ...]], Optional[frozenset[str]]], List[Path]
        ] = {}
        self._waivers_cache: Dict[Optional[str], Dict[str, str]] = {}

    def _resolve_path(self, path: Union[Path, str]) -> Tuple[Path, str]:
        p = path if isinstance(path, Path) else Path(path)
        if not p.is_absolute():
            p = self.repo / p
        key = os.path.normcase(os.path.normpath(str(p)))
        return p, key

    def _run_single_flight(
        self,
        inflight_key: Tuple[str, Any],
        get_cached: Callable[[], Any],
        store_cached: Callable[[Any], Any],
        compute: Callable[[], Any],
    ) -> Any:
        """Compute and cache a value at most once concurrently without holding `_lock` during `compute()`."""
        cached = get_cached()
        if cached is not _UNSET:
            return cached
        while True:
            with self._lock:
                cached = get_cached()
                if cached is not _UNSET:
                    return cached
                ev = self._inflight.get(inflight_key)
                if ev is None:
                    ev = threading.Event()
                    self._inflight[inflight_key] = ev
                    owner = True
                else:
                    owner = False
            if not owner:
                ev.wait()
                continue
            try:
                val = compute()
            except BaseException:
                with self._lock:
                    self._inflight.pop(inflight_key, None)
                ev.set()
                raise
            with self._lock:
                result = store_cached(val)
                self._inflight.pop(inflight_key, None)
            ev.set()
            return result

    def _single_flight(
        self,
        ns: str,
        key: Any,
        cache: Dict[Any, Any],
        compute: Callable[[], Any],
    ) -> Any:
        return self._run_single_flight(
            (ns, key),
            lambda: cache.get(key, _UNSET),
            lambda val: cache.setdefault(key, val),
            compute,
        )

    def _fast_rel_slice(self, s: str) -> Optional[str]:
        norm = os.path.normcase(s)
        if (
            norm.startswith(self._repo_prefix_norm)
            and ".." not in s
            and "\\\\" not in s
            and "//" not in s
            and "/./" not in s
            and "\\.\\" not in s
        ):
            return s[self._repo_prefix_len :]
        return None

    def rel_posix(self, path: Union[Path, str]) -> str:
        """Fast cached POSIX path relative to `self.repo` (falls back to absolute POSIX path)."""
        s = str(path)
        cached = self._rel_posix_cache.get(s)
        if cached is not None:
            return cached
        sliced = self._fast_rel_slice(s)
        if sliced is not None:
            rel = sliced.replace("\\", "/")
        else:
            p = path if isinstance(path, Path) else Path(s)
            try:
                rel = p.relative_to(self.repo).as_posix()
            except ValueError:
                try:
                    rel = p.resolve().relative_to(self.repo).as_posix()
                except ValueError:
                    rel = p.as_posix()
        self._rel_posix_cache[s] = rel
        return rel

    def rel_native(self, path: Union[Path, str]) -> str:
        """Fast cached native-separator path relative to `self.repo` (matching `str(fp.relative_to(repo))`)."""
        s = str(path)
        cached = self._rel_native_cache.get(s)
        if cached is not None:
            return cached
        sliced = self._fast_rel_slice(s)
        if sliced is not None:
            rel = sliced.replace("/", "\\") if (os.sep == "\\" and "/" in sliced) else sliced
        else:
            p = path if isinstance(path, Path) else Path(s)
            try:
                rel = str(p.relative_to(self.repo))
            except ValueError:
                rel = str(p)
        self._rel_native_cache[s] = rel
        return rel

    # ------------------------------------------------------------------
    # Single-shot cached git state
    # ------------------------------------------------------------------

    def _single_flight_attr(self, ns: str, attr_name: str, compute: Callable[[], Any]) -> Any:
        """Compute and cache a scalar ScanContext attribute once concurrently without holding `_lock`."""
        def _store(val: Any) -> Any:
            if getattr(self, attr_name) is _UNSET:
                setattr(self, attr_name, val)
            return getattr(self, attr_name)

        return self._run_single_flight(
            (ns, attr_name),
            lambda: getattr(self, attr_name),
            _store,
            compute,
        )

    def is_git_repo(self) -> bool:
        return bool(self._single_flight_attr("scalar", "_is_git_repo_val", lambda: _is_git_repo(self.repo)))

    def rev_parse(self, ref: str) -> Optional[str]:
        if not _is_safe_git_ref(ref):
            return None
        return self._single_flight(
            "rev_parse",
            ref,
            self._rev_parse_cache,
            lambda: _git_rev_parse(self.repo, ref),
        )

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

        def _compute() -> Optional[List[Tuple[str, str]]]:
            base_sha = self.rev_parse(base)
            head_sha = self.rev_parse(head)
            if not base_sha or not head_sha:
                return None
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
                return None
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
            return entries

        parsed = self._single_flight("changed_status", cache_key, self._changed_status_cache, _compute)
        return list(parsed) if parsed is not None else None

    def changed_files(self, base: str, head: str) -> Optional[List[str]]:
        """Return ACMR changed relative paths derived from cached `changed_status()`."""
        statuses = self.changed_status(base, head)
        if statuses is None:
            return None
        return [rel for status, rel in statuses if status and status[0] in ("A", "C", "M", "R")]

    def ls_files(self) -> Optional[List[str]]:
        """Return cached list of git-tracked relative paths."""
        def _fetch() -> Optional[List[str]]:
            code, out, _ = run_cmd(["git", "-c", "core.quotepath=false", "ls-files"], cwd=self.repo)
            if code != 0:
                return None
            return [line.strip() for line in out.splitlines() if line.strip()]

        res = self._single_flight_attr("scalar", "_ls_files_val", _fetch)
        return list(res) if res is not None else None

    # ------------------------------------------------------------------
    # Per-path lazy caches
    # ------------------------------------------------------------------

    def read_bytes(self, path: Union[Path, str]) -> bytes:
        p, key = self._resolve_path(path)
        return self._single_flight("read_bytes", key, self._bytes_cache, p.read_bytes)

    def read_text(self, path: Union[Path, str]) -> str:
        p, key = self._resolve_path(path)

        def _compute() -> str:
            raw_bytes = self.read_bytes(p)
            text = raw_bytes.decode("utf-8", errors="replace")
            if "\r" in text:
                text = text.replace("\r\n", "\n").replace("\r", "\n")
            return text

        return self._single_flight("read_text", key, self._text_cache, _compute)

    def read_lines(self, path: Union[Path, str]) -> List[str]:
        p, key = self._resolve_path(path)
        return self._single_flight("read_lines", key, self._lines_cache, lambda: self.read_text(p).splitlines())

    def stripped_cpp(self, path: Union[Path, str]) -> str:
        p, key = self._resolve_path(path)
        return self._single_flight(
            "stripped_cpp",
            key,
            self._stripped_cpp_cache,
            lambda: strip_cpp_comments_and_strings(self.read_text(p)),
        )

    def stripped_cpp_lines(self, path: Union[Path, str]) -> List[str]:
        p, key = self._resolve_path(path)
        return self._single_flight(
            "stripped_cpp_lines",
            key,
            self._stripped_cpp_lines_cache,
            lambda: self.stripped_cpp(p).splitlines(),
        )

    def cpp_methods(self, path: Union[Path, str]) -> List[ParsedMethod]:
        p, key = self._resolve_path(path)

        def _compute() -> List[ParsedMethod]:
            text = self.read_text(p)
            cleaned = self.stripped_cpp(p)
            return extract_cpp_methods(text, cleaned=cleaned)

        return self._single_flight("cpp_methods", key, self._cpp_methods_cache, _compute)

    def _python_parse_input(self, p: Path) -> Union[bytes, str]:
        raw_bytes = self.read_bytes(p)
        if raw_bytes.isascii() and b"coding" not in raw_bytes[:256]:
            return raw_bytes
        return self.read_text(p)

    def python_ast_and_warnings(
        self,
        path: Union[Path, str],
        *,
        compile_code: bool = True,
    ) -> Tuple[Optional[ast.Module], Optional[SyntaxError], List[Tuple[int, str]]]:
        """Parse (and optionally compile) a Python file with thread-safe `SyntaxWarning` capture."""
        p, key = self._resolve_path(path)
        filename_arg = str(p)

        parse_entry = self._python_parse_cache.get(key)
        if parse_entry is None and compile_code:
            # Combined parse + compile under a single warnings context and single-flight slot
            def _parse_and_compile() -> Tuple[Optional[ast.Module], Optional[SyntaxError], List[Tuple[int, str]]]:
                src_input = self._python_parse_input(p)
                parse_warns: List[Tuple[int, str]] = []
                comp_warns: List[Tuple[int, str]] = []
                tree_local: Optional[ast.Module] = None
                parse_exc_local: Optional[SyntaxError] = None
                comp_exc_local: Optional[SyntaxError] = None
                with _WARNINGS_LOCK:
                    with warnings.catch_warnings(record=True) as w_all:
                        warnings.simplefilter("always", SyntaxWarning)
                        try:
                            tree_local = ast.parse(src_input, filename=filename_arg)
                        except SyntaxError as exc:
                            parse_exc_local = exc
                        n_after_parse = len(w_all)
                        for w in w_all:
                            if issubclass(w.category, SyntaxWarning) and w.filename == filename_arg:
                                parse_warns.append((w.lineno or 1, str(w.message)))
                        if parse_exc_local is None and tree_local is not None:
                            try:
                                compile(tree_local, filename_arg, "exec", dont_inherit=True)
                            except SyntaxError as exc:
                                comp_exc_local = exc
                            for w in w_all[n_after_parse:]:
                                if issubclass(w.category, SyntaxWarning) and w.filename == filename_arg:
                                    comp_warns.append((w.lineno or 1, str(w.message)))
                if parse_exc_local is None and tree_local is not None:
                    with self._lock:
                        self._python_compile_cache.setdefault(key, (comp_exc_local, comp_warns))
                return (tree_local, parse_exc_local, parse_warns)

            parse_entry = self._single_flight("py_parse", key, self._python_parse_cache, _parse_and_compile)
        elif parse_entry is None:
            def _parse_only() -> Tuple[Optional[ast.Module], Optional[SyntaxError], List[Tuple[int, str]]]:
                src_input = self._python_parse_input(p)
                parse_warns: List[Tuple[int, str]] = []
                tree_local: Optional[ast.Module] = None
                parse_exc_local: Optional[SyntaxError] = None
                with _WARNINGS_LOCK:
                    try:
                        with warnings.catch_warnings(record=True) as w_parse:
                            warnings.simplefilter("always", SyntaxWarning)
                            tree_local = ast.parse(src_input, filename=filename_arg)
                        for w in w_parse:
                            if issubclass(w.category, SyntaxWarning) and w.filename == filename_arg:
                                parse_warns.append((w.lineno or 1, str(w.message)))
                    except SyntaxError as exc:
                        parse_exc_local = exc
                return (tree_local, parse_exc_local, parse_warns)

            parse_entry = self._single_flight("py_parse", key, self._python_parse_cache, _parse_only)

        tree, parse_exc, parse_warns = parse_entry
        if not compile_code or parse_exc is not None or tree is None:
            return tree, parse_exc, list(parse_warns)

        def _compile_only() -> Tuple[Optional[SyntaxError], List[Tuple[int, str]]]:
            comp_warns: List[Tuple[int, str]] = []
            comp_exc: Optional[SyntaxError] = None
            with _WARNINGS_LOCK:
                try:
                    with warnings.catch_warnings(record=True) as w_comp:
                        warnings.simplefilter("always", SyntaxWarning)
                        compile(tree, filename_arg, "exec", dont_inherit=True)
                    for w in w_comp:
                        if issubclass(w.category, SyntaxWarning) and w.filename == filename_arg:
                            comp_warns.append((w.lineno or 1, str(w.message)))
                except SyntaxError as exc:
                    comp_exc = exc
            return (comp_exc, comp_warns)

        comp_exc, comp_warns = self._single_flight("py_compile", key, self._python_compile_cache, _compile_only)
        if not parse_warns and not comp_warns:
            combined: List[Tuple[int, str]] = []
        else:
            combined = []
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
        """Parse JSON strictly (rejecting invalid UTF-8 and NaN/Infinity/overflow floats) once per path."""
        p, key = self._resolve_path(path)

        def _compute() -> Tuple[Any, Optional[Exception]]:
            raw_bytes = self.read_bytes(p)
            try:
                text = raw_bytes.decode("utf-8")
                obj = json.loads(
                    text,
                    parse_constant=_reject_non_finite_constant,
                    parse_float=_parse_finite_float,
                )
                return (obj, None)
            except (json.JSONDecodeError, ValueError) as exc:
                return (None, exc)

        return self._single_flight("parsed_json", key, self._parsed_json_cache, _compute)

    def file_sha256(self, path: Union[Path, str]) -> str:
        p, key = self._resolve_path(path)
        return self._single_flight(
            "sha256",
            key,
            self._sha256_cache,
            lambda: hashlib.sha256(self.read_bytes(p)).hexdigest(),
        )

    # ------------------------------------------------------------------
    # Directory discovery, waivers, and shared diff/path file collection
    # ------------------------------------------------------------------

    def _walk_dir_cached(self, root_dir: Path) -> List[Tuple[str, str]]:
        key = os.path.normcase(os.path.normpath(str(root_dir)))
        return self._single_flight(
            "dir_walk",
            key,
            self._dir_entries_cache,
            lambda: _walk_dir_entries(str(root_dir), root_dir.name),
        )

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
        cached = self._repo_files_cache.get(cache_key)
        if cached is not None:
            return list(cached)

        def _compute() -> List[Path]:
            if paths is None:
                # Decompose top-level repo scan by immediate subdirectory so subtrees like
                # Source/, tools/, tests/, quality-gates/ are cached once and shared across all gates.
                matched_list: List[Path] = []
                ignore_dirs = _DEFAULT_IGNORE_DIRS
                cur_name = self.repo.name
                try:
                    with os.scandir(str(self.repo)) as it:
                        subdirs: List[Path] = []
                        for entry in it:
                            name = entry.name
                            is_dir, is_file = _scandir_entry_kind(entry)
                            if is_dir:
                                if name not in ignore_dirs and not (cur_name == ".pi" and name == "npm"):
                                    subdirs.append(Path(entry.path))
                            elif is_file and (norm_exts is None or _suffix_lower(name) in norm_exts):
                                matched_list.append(Path(entry.path))
                    for sd in subdirs:
                        for p_str, ext_low in self._walk_dir_cached(sd):
                            if norm_exts is None or ext_low in norm_exts:
                                matched_list.append(Path(p_str))
                except OSError:
                    return iter_repo_files(self.repo, paths=None, exts=exts)
                matched_list.sort()
                return matched_list

            roots = [self.repo / p if not Path(p).is_absolute() else Path(p) for p in paths]
            if len(roots) == 1 and roots[0].is_dir():
                entries = self._walk_dir_cached(roots[0])
                out = [
                    Path(p_str)
                    for p_str, ext_low in entries
                    if norm_exts is None or ext_low in norm_exts
                ]
                out.sort()
                return out

            found_set: Set[Path] = set()
            for root in roots:
                if root.is_file():
                    if norm_exts is None or root.suffix.lower() in norm_exts:
                        found_set.add(root)
                elif root.is_dir():
                    for p_str, ext_low in self._walk_dir_cached(root):
                        if norm_exts is None or ext_low in norm_exts:
                            found_set.add(Path(p_str))
            return sorted(found_set)

        found = self._single_flight("repo_files", cache_key, self._repo_files_cache, _compute)
        return list(found)

    def waivers(self, decisions_path: Optional[Path]) -> Dict[str, str]:
        key: Optional[str] = None
        if decisions_path is not None:
            _, key = self._resolve_path(decisions_path)
        loaded = self._single_flight("waivers", key, self._waivers_cache, lambda: load_waivers(decisions_path))
        return dict(loaded)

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
            if self._is_git_repo_val is _UNSET:
                self.prewarm_refs([base, head])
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
            repo_str = self._repo_str
            for rel in changed:
                if exts_lower is not None:
                    slash = rel.rfind("/")
                    name = rel[slash + 1 :] if slash != -1 else rel
                    if _suffix_lower(name) not in exts_lower:
                        continue
                full_str = os.path.join(repo_str, rel)
                if os.path.isfile(full_str):
                    matched.append(self.repo / rel)
            return matched

        if paths:
            return self.repo_files(paths=paths, exts=exts)

        if default_roots is not None:
            existing_roots = [p for p in default_roots if os.path.exists(os.path.join(self._repo_str, p))]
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


def ctx_rel_posix(fp: Path, repo: Path, ctx: object) -> str:
    if ctx is not None:
        fn = getattr(ctx, "rel_posix", None)
        if callable(fn):
            try:
                res = fn(fp)
                if isinstance(res, str):
                    return res
            except TypeError:
                pass
    try:
        return fp.relative_to(repo).as_posix()
    except ValueError:
        try:
            return fp.resolve().relative_to(repo.resolve()).as_posix()
        except ValueError:
            return fp.as_posix()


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
