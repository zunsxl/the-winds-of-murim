"""Deterministic Python Quality & Static Safety Gate (PY-1 .. PY-5) for The Winds of Murim.

Zero-dependency static analysis powered exclusively by Python's stdlib `ast` and `warnings`:
  PY-1 (CRITICAL/HIGH): Syntax validity (`SyntaxError`) and Python 3.12 `SyntaxWarning` checks.
  PY-2 (CRITICAL):      AST-verified unsafe execution & deserialization sinks.
  PY-3 (HIGH):          High-confidence AST bug patterns (tuple asserts, duplicate dict keys,
                        duplicate definitions in same scope, mutable defaults, bare except,
                        unreachable statements).
  PY-4 (HIGH):          Debug breakpoints & broken relative imports.
  PY-5 (MEDIUM):        Python function complexity, nesting depth, and line-span advisories.
"""

from __future__ import annotations

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
import sys
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple, Union

if __package__ in (None, ""):
    _QG_ROOT = Path(__file__).resolve().parents[1]
    if str(_QG_ROOT) not in sys.path:
        sys.path.insert(0, str(_QG_ROOT))
    from gates.common import (
        GateReport,
        WORKFLOW_PYTHON_REQUIRED_PATHS,
        extract_workflow_python_heredocs,
        is_test_file,
        py_collect_scope_decls as _collect_scope_decls,
        py_is_class_scope as _is_class_scope,
        py_scope_bind_mod as _scope_bind_mod,
        py_scope_bind_sym as _scope_bind_sym_entry,
        py_scope_owned_names as _scope_owned_names,
        py_target_scope_for_binding as _target_scope_for_binding,
    )
    from gates.scan_context import (
        ScanContext,
        _WARNINGS_LOCK,
        ctx_changed_files as _ctx_git_changed_files,
        ctx_is_git_repo as _ctx_is_git_repo,
        ctx_iter_repo_files as _ctx_iter_repo_files,
        ctx_load_waivers,
        ctx_read_text as _ctx_read_text,
        ctx_rel_posix as _ctx_rel_posix,
        ctx_rev_parse as _ctx_rev_parse,
    )
else:
    from .common import (
        GateReport,
        WORKFLOW_PYTHON_REQUIRED_PATHS,
        extract_workflow_python_heredocs,
        is_test_file,
        py_collect_scope_decls as _collect_scope_decls,
        py_is_class_scope as _is_class_scope,
        py_scope_bind_mod as _scope_bind_mod,
        py_scope_bind_sym as _scope_bind_sym_entry,
        py_scope_owned_names as _scope_owned_names,
        py_target_scope_for_binding as _target_scope_for_binding,
    )
    from .scan_context import (
        ScanContext,
        _WARNINGS_LOCK,
        ctx_changed_files as _ctx_git_changed_files,
        ctx_is_git_repo as _ctx_is_git_repo,
        ctx_iter_repo_files as _ctx_iter_repo_files,
        ctx_load_waivers,
        ctx_read_text as _ctx_read_text,
        ctx_rel_posix as _ctx_rel_posix,
        ctx_rev_parse as _ctx_rev_parse,
    )

PY_EXTS = {".py"}
WORKFLOW_YAML_EXTS = {".yml", ".yaml"}
DEFAULT_PY_ROOTS = ("quality-gates", ".agents", "tools", "tests")

SAFE_YAML_LOADERS = frozenset({"SafeLoader", "CSafeLoader", "BaseLoader", "CBaseLoader"})
MUTABLE_DEFAULT_CALLS = frozenset({"list", "dict", "set", "bytearray"})
OVERLOAD_DECORATOR_ATTRS = frozenset({"overload", "setter", "deleter", "getter", "register"})

_NESTING_NODES: Tuple[type, ...] = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.With,
    ast.AsyncWith,
    ast.Try,
)
if hasattr(ast, "TryStar"):
    _NESTING_NODES = _NESTING_NODES + (ast.TryStar,)
if hasattr(ast, "Match"):
    _NESTING_NODES = _NESTING_NODES + (ast.Match,)

# Direct class references for O(1) pointer identity dispatch in AST hot loops
_AST_NAME = ast.Name
_AST_CONSTANT = ast.Constant
_AST_ATTRIBUTE = ast.Attribute
_AST_CALL = ast.Call
_AST_SUBSCRIPT = ast.Subscript
_AST_BINOP = ast.BinOp
_AST_UNARYOP = ast.UnaryOp
_AST_COMPARE = ast.Compare
_AST_BOOLOP = ast.BoolOp
_AST_TUPLE = ast.Tuple
_AST_LIST = ast.List
_AST_SET = ast.Set
_AST_DICT = ast.Dict
_AST_IFEXP = ast.IfExp
_AST_JOINEDSTR = ast.JoinedStr
_AST_FORMATTEDVALUE = ast.FormattedValue
_AST_LISTCOMP = ast.ListComp
_AST_SETCOMP = ast.SetComp
_AST_DICTCOMP = ast.DictComp
_AST_GENEXP = ast.GeneratorExp
_AST_SLICE = ast.Slice
_AST_STARRED = ast.Starred
_AST_NAMEDEXPR = ast.NamedExpr
_AST_LAMBDA = ast.Lambda
_AST_AWAIT = ast.Await
_AST_YIELD = ast.Yield
_AST_YIELDFROM = ast.YieldFrom
_AST_EXPR = ast.Expr
_AST_ASSIGN = ast.Assign
_AST_AUGASSIGN = ast.AugAssign
_AST_ANNASSIGN = ast.AnnAssign
_AST_RETURN = ast.Return
_AST_RAISE = ast.Raise
_AST_BREAK = ast.Break
_AST_CONTINUE = ast.Continue
_AST_DELETE = ast.Delete
_AST_PASS = ast.Pass
_AST_GLOBAL = ast.Global
_AST_NONLOCAL = ast.Nonlocal
_AST_IMPORT = ast.Import
_AST_IMPORTFROM = ast.ImportFrom
_AST_ASSERT = ast.Assert
_AST_IF = ast.If
_AST_FOR = ast.For
_AST_ASYNCFOR = ast.AsyncFor
_AST_WHILE = ast.While
_AST_WITH = ast.With
_AST_ASYNCWITH = ast.AsyncWith
_AST_TRY = ast.Try
_AST_TRYSTAR = getattr(ast, "TryStar", None)
_AST_MATCH = getattr(ast, "Match", None)
_AST_FUNC = ast.FunctionDef
_AST_ASYNCFUNC = ast.AsyncFunctionDef
_AST_CLASS = ast.ClassDef

_SIMPLE_LEAF_STMTS = (_AST_PASS, _AST_BREAK, _AST_CONTINUE, _AST_GLOBAL, _AST_NONLOCAL)
_COMP_SINGLE_ELT = (_AST_LISTCOMP, _AST_SETCOMP, _AST_GENEXP)

FindingTuple = Tuple[str, str, str, str, str]  # (check_id, severity, location, message, remediation)

# Multi-process worker pool thresholds (avoids spawn overhead on small diffs/unit tests)
_MP_MIN_FILES = 12
_MP_MIN_BYTES = 150_000
_MP_WORKER_TIMEOUT_SEC: float = 60.0


# ---------------------------------------------------------------------------
# Optional shared-context (`ctx`) duck-typed cache helpers
# ---------------------------------------------------------------------------

def _rel_posix(fp: Path, repo: Path, ctx: object = None) -> str:
    return _ctx_rel_posix(fp, repo, ctx)


def _is_python_test_file(rel: str) -> bool:
    if is_test_file(rel):
        return True
    slash = rel.rfind("/")
    name = (rel[slash + 1 :] if slash != -1 else rel).lower()
    return name.startswith("test_") or name.endswith("_test.py") or name.endswith("_tests.py") or name == "conftest.py"


def _collect_python_files(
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
        repo_str = str(repo)
        matched: List[Path] = []
        for r in changed:
            if r.lower().endswith(".py") and os.path.isfile(os.path.join(repo_str, r)):
                matched.append(repo / r)
        return matched

    if paths:
        return _ctx_iter_repo_files(repo, paths=paths, exts=PY_EXTS, ctx=ctx)

    default_roots = [p for p in DEFAULT_PY_ROOTS if (repo / p).exists()]
    if not default_roots:
        return []
    return _ctx_iter_repo_files(repo, paths=default_roots, exts=PY_EXTS, ctx=ctx)


def _collect_workflow_yaml_files(
    repo: Path,
    base: Optional[str],
    head: Optional[str],
    paths: Optional[Sequence[str]],
    ctx: object,
) -> List[Path]:
    """Collect `.github/workflows/*.{yml,yaml}` files in scope for embedded-Python PY-1/PY-2 validation."""
    if base and head:
        changed = _ctx_git_changed_files(repo, base, head, ctx)
        if not changed:
            return []
        repo_str = str(repo)
        matched: List[Path] = []
        for r in changed:
            rl = r.lower()
            if (
                rl.startswith(".github/workflows/")
                and (rl.endswith(".yml") or rl.endswith(".yaml"))
                and os.path.isfile(os.path.join(repo_str, r))
            ):
                matched.append(repo / r)
        return matched

    if paths:
        candidates = _ctx_iter_repo_files(repo, paths=paths, exts=WORKFLOW_YAML_EXTS, ctx=ctx)
        return [fp for fp in candidates if _rel_posix(fp, repo, ctx).lower().startswith(".github/workflows/")]

    wf_root = repo / ".github" / "workflows"
    if not wf_root.exists():
        return []
    return _ctx_iter_repo_files(repo, paths=[".github/workflows"], exts=WORKFLOW_YAML_EXTS, ctx=ctx)


def _analyze_workflow_yaml_files(
    repo: Path,
    wf_files: Sequence[Path],
    ctx: object,
) -> Tuple[List[FindingTuple], List[FindingTuple], int, int, int, int]:
    """Extract and run PY-1 + PY-2 static safety checks on workflow-embedded Python heredocs.

    Returns `(py1_findings, py2_findings, wf_py1_targets, wf_parsed_blocks, wf_py1_hits, wf_py2_hits)`.
    """
    py1_findings: List[FindingTuple] = []
    py2_findings: List[FindingTuple] = []
    wf_py1_targets = 0
    wf_parsed_blocks = 0
    wf_py1_hits = 0
    wf_py2_hits = 0

    for fp in wf_files:
        rel = _rel_posix(fp, repo, ctx)
        is_req = rel.lower() in WORKFLOW_PYTHON_REQUIRED_PATHS
        raw = _ctx_read_text(fp, ctx)
        if not is_req and ("python" not in raw.lower() or "<<" not in raw):
            continue

        blocks, ext_errors = extract_workflow_python_heredocs(raw, require_heredoc=is_req)
        if ext_errors and not blocks:
            wf_py1_targets += 1
        for err_ln, err_msg in ext_errors:
            wf_py1_hits += 1
            py1_findings.append(
                (
                    "PY-1",
                    "HIGH",
                    f"{rel}:{err_ln}",
                    f"Workflow embedded Python extraction failed: {err_msg}.",
                    "Provide a single well-formed, terminated Python heredoc in the workflow file.",
                )
            )

        for start_ln, py_src in blocks:
            wf_py1_targets += 1
            padded_src = ("\n" * max(0, start_ln - 1)) + py_src
            tree: Optional[ast.Module] = None
            exc: Optional[SyntaxError] = None
            caught: List[Tuple[int, str]] = []
            with _WARNINGS_LOCK:
                try:
                    with warnings.catch_warnings(record=True) as w_all:
                        warnings.simplefilter("always", SyntaxWarning)
                        tree = ast.parse(padded_src, filename=rel)
                        compile(tree, rel, "exec", dont_inherit=True)
                    for w in w_all:
                        if issubclass(w.category, SyntaxWarning) and w.filename == rel:
                            caught.append((w.lineno or start_ln, str(w.message)))
                except SyntaxError as err:
                    tree = None
                    exc = err

            if exc is not None or tree is None:
                wf_py1_hits += 1
                msg = exc.msg if exc is not None else "unable to parse workflow embedded Python"
                ln = (exc.lineno or start_ln) if exc is not None else start_ln
                py1_findings.append(
                    (
                        "PY-1",
                        "CRITICAL",
                        f"{rel}:{ln}",
                        f"Workflow embedded Python syntax error: {msg}.",
                        "Fix the syntax error in the embedded Python workflow heredoc.",
                    )
                )
                continue

            seen_w: Set[Tuple[int, str]] = set()
            for w_ln, w_msg in caught:
                if (w_ln, w_msg) in seen_w:
                    continue
                seen_w.add((w_ln, w_msg))
                wf_py1_hits += 1
                py1_findings.append(
                    (
                        "PY-1",
                        "HIGH",
                        f"{rel}:{w_ln}",
                        f"Workflow embedded Python SyntaxWarning: {w_msg}.",
                        "Use raw strings (`r\"...\"`) for regex/Windows backslash patterns and `==` for literal comparisons.",
                    )
                )

            wf_parsed_blocks += 1
            py234, p2, _, _, _, _, _ = _analyze_module_single_pass(
                fp,
                rel,
                tree,
                ctx,
                measure_py5=False,
                max_fn_lines=120,
                max_nesting=6,
                max_complexity=25,
            )
            wf_py2_hits += p2
            for f_tuple in py234:
                if f_tuple[0] == "PY-2":
                    py2_findings.append(f_tuple)

    return py1_findings, py2_findings, wf_py1_targets, wf_parsed_blocks, wf_py1_hits, wf_py2_hits


# ---------------------------------------------------------------------------
# AST analysis helpers
# ---------------------------------------------------------------------------

def _resolve_call_target(
    call: ast.Call,
    mod_aliases: Dict[str, str],
    sym_aliases: Dict[str, Tuple[str, str]],
) -> Tuple[Optional[str], Optional[str]]:
    """Return `(module_name, symbol_name)` for a call node, resolving imports/aliases."""
    fn = call.func
    fn_cls = fn.__class__
    if fn_cls is _AST_NAME:
        fn_id = fn.id  # type: ignore[attr-defined]
        if fn_id in sym_aliases:
            return sym_aliases[fn_id]
        return None, fn_id
    if fn_cls is _AST_ATTRIBUTE and fn.value.__class__ is _AST_NAME:  # type: ignore[attr-defined]
        val_id = fn.value.id  # type: ignore[attr-defined]
        mod = mod_aliases.get(val_id, val_id)
        return mod, fn.attr  # type: ignore[attr-defined]
    return None, None


def _has_safe_yaml_loader(call: ast.Call) -> bool:
    loader_node: Optional[ast.AST] = None
    for kw in call.keywords:
        if kw.arg == "Loader":
            loader_node = kw.value
            break
    if loader_node is None and len(call.args) >= 2:
        loader_node = call.args[1]
    if loader_node.__class__ is _AST_NAME and loader_node.id in SAFE_YAML_LOADERS:  # type: ignore[union-attr]
        return True
    if loader_node.__class__ is _AST_ATTRIBUTE and loader_node.attr in SAFE_YAML_LOADERS:  # type: ignore[union-attr]
        return True
    return False


def _has_shell_true(call: ast.Call) -> bool:
    for kw in call.keywords:
        if kw.arg == "shell" and kw.value.__class__ is _AST_CONSTANT and kw.value.value is True:
            return True
    return False


def _is_exempt_duplicate_def(node: ast.AST) -> bool:
    for dec in getattr(node, "decorator_list", ()):
        target = dec.func if dec.__class__ is _AST_CALL else dec
        t_cls = target.__class__
        if t_cls is _AST_NAME and target.id in ("overload", "singledispatch"):
            return True
        if t_cls is _AST_ATTRIBUTE and target.attr in OVERLOAD_DECORATOR_ATTRS:
            return True
    return False


def _check_duplicate_defs(
    stmts: Sequence[ast.stmt],
    scope_prefix: str,
    hits: List[Tuple[int, str, int]],
) -> None:
    """Detect duplicate function/method/class definitions in the same lexical scope."""
    seen: Dict[str, int] = {}
    for st in stmts:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if st.name != "_" and not _is_exempt_duplicate_def(st):
                if st.name in seen:
                    qual = f"{scope_prefix}.{st.name}" if scope_prefix else st.name
                    hits.append((st.lineno, qual, seen[st.name]))
                seen[st.name] = st.lineno
            child_scope = f"{scope_prefix}.{st.name}" if scope_prefix else st.name
            _check_duplicate_defs(st.body, child_scope, hits)


def _stmt_contains_yield(node: ast.AST) -> bool:
    """Return True if `node` contains a `yield` or `yield from` in the current function scope."""
    stack: List[ast.AST] = [node]
    while stack:
        cur = stack.pop()
        cls = cur.__class__
        if cls is _AST_YIELD or cls is _AST_YIELDFROM:
            return True
        if cls is _AST_FUNC or cls is _AST_ASYNCFUNC or cls is _AST_CLASS or cls is _AST_LAMBDA:
            continue
        stack.extend(ast.iter_child_nodes(cur))
    return False


def _check_unreachable_statements(
    stmts: Sequence[ast.stmt],
    hits: List[Tuple[int, str]],
    in_function: bool = False,
) -> None:
    """Detect statements immediately following an unconditional return/raise/break/continue."""
    terminator: Optional[str] = None
    for idx, st in enumerate(stmts):
        if terminator is not None:
            hits.append((st.lineno, terminator))
            break
        if isinstance(st, ast.Return):
            if in_function and any(_stmt_contains_yield(later) for later in stmts[idx + 1 :]):
                continue
            terminator = "return"
            continue
        if isinstance(st, (ast.Raise, ast.Break, ast.Continue)):
            terminator = type(st).__name__.lower()
            continue
        child_in_fn = in_function
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            child_in_fn = True
        elif isinstance(st, ast.ClassDef):
            child_in_fn = False
        for attr in ("body", "orelse", "finalbody"):
            sub = getattr(st, attr, None)
            if isinstance(sub, list):
                _check_unreachable_statements(sub, hits, in_function=child_in_fn)
        if isinstance(st, ast.Try) or (_AST_TRYSTAR is not None and isinstance(st, _AST_TRYSTAR)):
            for handler in st.handlers:
                _check_unreachable_statements(handler.body, hits, in_function=child_in_fn)
        if _AST_MATCH is not None and isinstance(st, _AST_MATCH):
            for case in st.cases:
                _check_unreachable_statements(case.body, hits, in_function=child_in_fn)


def _resolve_relative_import(fp: Path, node: ast.ImportFrom, ctx: object) -> List[str]:
    """Return missing relative import targets (empty list if valid)."""
    base_dir = fp.parent
    for _ in range(node.level - 1):
        base_dir = base_dir.parent

    missing: List[str] = []
    if node.module:
        parts = node.module.split(".")
        target_py = base_dir.joinpath(*parts[:-1], f"{parts[-1]}.py")
        target_pkg = base_dir.joinpath(*parts, "__init__.py")
        if not target_py.is_file() and not target_pkg.is_file():
            missing.append(f"{'.' * node.level}{node.module}")
        return missing

    init_py = base_dir / "__init__.py"
    init_text: Optional[str] = None
    for alias in node.names:
        if alias.name == "*":
            continue
        if (base_dir / f"{alias.name}.py").is_file() or (base_dir / alias.name / "__init__.py").is_file():
            continue
        if init_py.is_file():
            if init_text is None:
                init_text = _ctx_read_text(init_py, ctx)
            if alias.name in init_text:
                continue
        missing.append(f"{'.' * node.level}{alias.name}")
    return missing


def _measure_nesting_stmts(stmts: Sequence[ast.stmt], depth: int = 0) -> int:
    """Compute max control-flow nesting depth over a statement list (skipping nested defs and elif chains)."""
    best = depth
    for st in stmts:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(st, _NESTING_NODES):
            sub_depth = depth + 1
            if sub_depth > best:
                best = sub_depth
            body = getattr(st, "body", None)
            if isinstance(body, list):
                best = max(best, _measure_nesting_stmts(body, sub_depth))
            orelse = getattr(st, "orelse", None)
            if isinstance(orelse, list) and orelse:
                if isinstance(st, ast.If) and len(orelse) == 1 and isinstance(orelse[0], ast.If):
                    best = max(best, _measure_nesting_stmts(orelse, depth))
                else:
                    best = max(best, _measure_nesting_stmts(orelse, sub_depth))
            finalbody = getattr(st, "finalbody", None)
            if isinstance(finalbody, list) and finalbody:
                best = max(best, _measure_nesting_stmts(finalbody, sub_depth))
            if isinstance(st, ast.Try) or (_AST_TRYSTAR is not None and isinstance(st, _AST_TRYSTAR)):
                for handler in st.handlers:
                    best = max(best, _measure_nesting_stmts(handler.body, sub_depth))
            if _AST_MATCH is not None and isinstance(st, _AST_MATCH):
                for case in st.cases:
                    best = max(best, _measure_nesting_stmts(case.body, sub_depth))
    return best


def _measure_nesting(fn_node: ast.AST) -> int:
    """Compute max control-flow nesting depth inside a function (excluding nested defs and elif chains)."""
    body = getattr(fn_node, "body", None)
    return _measure_nesting_stmts(body, 0) if isinstance(body, list) else 0


def _measure_complexity(fn_node: ast.AST) -> int:
    """Compute cyclomatic complexity for a single function without counting nested functions/classes."""
    complexity = 1
    stack = list(ast.iter_child_nodes(fn_node))
    while stack:
        cur = stack.pop()
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(cur, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp)):
            complexity += 1
        elif isinstance(cur, ast.BoolOp):
            complexity += max(0, len(cur.values) - 1)
        elif isinstance(cur, ast.comprehension):
            complexity += 1 + len(cur.ifs)
        elif hasattr(ast, "match_case") and isinstance(cur, ast.match_case):
            complexity += 1
        stack.extend(ast.iter_child_nodes(cur))
    return complexity


def _iter_functions_with_qualname(
    stmts: Sequence[ast.stmt],
    prefix: str = "",
) -> List[Tuple[str, ast.AST]]:
    """Collect `(qualified_name, FunctionDef|AsyncFunctionDef)` recursively."""
    out: List[Tuple[str, ast.AST]] = []
    for st in stmts:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            qual = f"{prefix}.{st.name}" if prefix else st.name
            out.append((qual, st))
            out.extend(_iter_functions_with_qualname(st.body, qual))
        elif isinstance(st, ast.ClassDef):
            qual = f"{prefix}.{st.name}" if prefix else st.name
            out.extend(_iter_functions_with_qualname(st.body, qual))
        else:
            for attr in ("body", "orelse", "finalbody"):
                sub = getattr(st, attr, None)
                if isinstance(sub, list):
                    out.extend(_iter_functions_with_qualname(sub, prefix))
            if isinstance(st, ast.Try) or (_AST_TRYSTAR is not None and isinstance(st, _AST_TRYSTAR)):
                for h in st.handlers:
                    out.extend(_iter_functions_with_qualname(h.body, prefix))
            if _AST_MATCH is not None and isinstance(st, _AST_MATCH):
                for c in st.cases:
                    out.extend(_iter_functions_with_qualname(c.body, prefix))
    return out


# ---------------------------------------------------------------------------
# Fast single-pass AST visitor for PY-2 .. PY-5
# ---------------------------------------------------------------------------

def _scope_bind_sym(scope: List[object], alias_name: str, mod_name: str, sym_name: str) -> None:
    _scope_bind_sym_entry(scope, alias_name, (mod_name, sym_name))


def _resolve_call_targets_scoped(
    call: ast.Call,
    scope: List[object],
    module_scope: List[object],
) -> List[Tuple[Optional[str], Optional[str]]]:
    """Return all candidate `(module_name, symbol_name)` targets using Python lexical scoping (LEGB + global/nonlocal)."""
    fn = call.func
    fn_cls = fn.__class__
    if fn_cls is _AST_NAME:
        fn_id = fn.id  # type: ignore[attr-defined]
        out_name: List[Tuple[Optional[str], Optional[str]]] = []
        if fn_id in ("eval", "exec"):
            out_name.append((None, fn_id))
        matched = False
        cur: Optional[List[object]] = scope
        while cur is not None:
            g_names = cur[3]
            if g_names and fn_id in g_names:  # type: ignore[operator]
                cur = module_scope
            found_here = False
            syms = cur[2]
            if syms is not None and fn_id in syms:  # type: ignore[operator]
                found_here = True
                for pair in syms[fn_id]:  # type: ignore[index]
                    if pair not in out_name:
                        out_name.append(pair)
            mods = cur[1]
            if mods is not None and fn_id in mods:  # type: ignore[operator]
                found_here = True
            if _is_class_scope(cur):
                if found_here:
                    matched = True
                if fn_id in _scope_owned_names(cur):
                    cur = module_scope if cur is not module_scope else None
                    continue
                cur = cur[0]  # type: ignore[assignment]
                continue
            if found_here:
                matched = True
                break
            cur = cur[0]  # type: ignore[assignment]
        if matched and out_name:
            return out_name
        return out_name if out_name else [(None, fn_id)]
    if fn_cls is _AST_ATTRIBUTE and fn.value.__class__ is _AST_NAME:  # type: ignore[attr-defined]
        val_id = fn.value.id  # type: ignore[attr-defined]
        attr = fn.attr  # type: ignore[attr-defined]
        out: List[Tuple[Optional[str], Optional[str]]] = []
        matched = False
        cur = scope
        while cur is not None:
            g_names = cur[3]
            if g_names and val_id in g_names:  # type: ignore[operator]
                cur = module_scope
            found_here = False
            mods = cur[1]
            if mods is not None and val_id in mods:  # type: ignore[operator]
                found_here = True
                for m in mods[val_id]:  # type: ignore[index]
                    cand = (m, attr)
                    if cand not in out:
                        out.append(cand)
            syms = cur[2]
            if syms is not None and val_id in syms:  # type: ignore[operator]
                # Union re-exported module candidates (e.g. `from shutil import os [as o]; o.system(...)`)
                # with any same-scope module aliases and the literal alias name.
                found_here = True
                for _orig_mod, orig_sym in syms[val_id]:  # type: ignore[index]
                    cand = (orig_sym, attr)
                    if cand not in out:
                        out.append(cand)
                lit = (val_id, attr)
                if lit not in out:
                    out.append(lit)
            if _is_class_scope(cur):
                if found_here:
                    matched = True
                # Per CPython LOAD_NAME vs LOAD_CLASSDEREF: class-locally bound names resolve
                # earlier reads against module globals, skipping enclosing function bindings.
                if val_id in _scope_owned_names(cur):
                    cur = module_scope if cur is not module_scope else None
                    continue
                cur = cur[0]  # type: ignore[assignment]
                continue
            if found_here:
                matched = True
                break
            cur = cur[0]  # type: ignore[assignment]
        return out if matched else [(val_id, attr)]
    return []


def _walk_expr_fast(
    root: ast.AST,
    calls: List[Tuple[ast.Call, List[object]]],
    dict_nodes: List[ast.Dict],
    comp_acc: Optional[List[int]],
    scope: List[object],
    enclosing_fn_scope: List[object],
) -> None:
    """Walk an expression subtree collecting `(Call, scope)` / `Dict` nodes and cyclomatic complexity."""
    cls = root.__class__
    if cls is _AST_NAME or cls is _AST_CONSTANT:
        return
    stack: List[ast.AST] = [root]
    pop = stack.pop
    append = stack.append
    extend = stack.extend
    append_call = calls.append
    append_dict = dict_nodes.append
    iter_children = ast.iter_child_nodes

    while stack:
        node = pop()
        cls = node.__class__
        if cls is _AST_NAME or cls is _AST_CONSTANT:
            continue
        if cls is _AST_CALL:
            append_call((node, scope))  # type: ignore[arg-type]
            append(node.func)  # type: ignore[attr-defined]
            if node.args:  # type: ignore[attr-defined]
                extend(node.args)  # type: ignore[attr-defined]
            for kw in node.keywords:  # type: ignore[attr-defined]
                append(kw.value)
            continue
        if cls is _AST_ATTRIBUTE:
            append(node.value)  # type: ignore[attr-defined]
            continue
        if cls is _AST_SUBSCRIPT:
            append(node.value)  # type: ignore[attr-defined]
            append(node.slice)  # type: ignore[attr-defined]
            continue
        if cls is _AST_BINOP:
            append(node.left)  # type: ignore[attr-defined]
            append(node.right)  # type: ignore[attr-defined]
            continue
        if cls is _AST_COMPARE:
            append(node.left)  # type: ignore[attr-defined]
            extend(node.comparators)  # type: ignore[attr-defined]
            continue
        if cls is _AST_BOOLOP:
            vals = node.values  # type: ignore[attr-defined]
            if comp_acc is not None and len(vals) > 1:
                comp_acc[0] += len(vals) - 1
            extend(vals)
            continue
        if cls is _AST_TUPLE or cls is _AST_LIST or cls is _AST_SET:
            extend(node.elts)  # type: ignore[attr-defined]
            continue
        if cls is _AST_DICT:
            append_dict(node)  # type: ignore[arg-type]
            for k in node.keys:  # type: ignore[attr-defined]
                if k is not None:
                    append(k)
            extend(node.values)  # type: ignore[attr-defined]
            continue
        if cls is _AST_UNARYOP:
            append(node.operand)  # type: ignore[attr-defined]
            continue
        if cls is _AST_IFEXP:
            if comp_acc is not None:
                comp_acc[0] += 1
            append(node.test)  # type: ignore[attr-defined]
            append(node.body)  # type: ignore[attr-defined]
            append(node.orelse)  # type: ignore[attr-defined]
            continue
        if cls is _AST_JOINEDSTR:
            for v in node.values:  # type: ignore[attr-defined]
                if v.__class__ is not _AST_CONSTANT:
                    append(v)
            continue
        if cls is _AST_FORMATTEDVALUE:
            append(node.value)  # type: ignore[attr-defined]
            if node.format_spec is not None:  # type: ignore[attr-defined]
                append(node.format_spec)  # type: ignore[attr-defined]
            continue
        if cls in _COMP_SINGLE_ELT:
            gens = node.generators  # type: ignore[attr-defined]
            if scope is enclosing_fn_scope:
                append(node.elt)  # type: ignore[attr-defined]
                for g in gens:
                    if comp_acc is not None:
                        comp_acc[0] += 1 + len(g.ifs)
                    append(g.target)
                    append(g.iter)
                    if g.ifs:
                        extend(g.ifs)
            else:
                # Outermost generator iterable evaluates in enclosing (class) scope;
                # elt, targets, filters, and nested generators skip ClassDef scope per Python LEGB.
                if gens:
                    if comp_acc is not None:
                        comp_acc[0] += 1 + len(gens[0].ifs)
                    append(gens[0].iter)
                    _walk_expr_fast(gens[0].target, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)
                    for cond in gens[0].ifs:
                        _walk_expr_fast(cond, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)
                    for g in gens[1:]:
                        if comp_acc is not None:
                            comp_acc[0] += 1 + len(g.ifs)
                        _walk_expr_fast(g.target, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)
                        _walk_expr_fast(g.iter, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)
                        for cond in g.ifs:
                            _walk_expr_fast(cond, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)
                _walk_expr_fast(node.elt, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            continue
        if cls is _AST_DICTCOMP:
            gens = node.generators  # type: ignore[attr-defined]
            if scope is enclosing_fn_scope:
                append(node.key)  # type: ignore[attr-defined]
                append(node.value)  # type: ignore[attr-defined]
                for g in gens:
                    if comp_acc is not None:
                        comp_acc[0] += 1 + len(g.ifs)
                    append(g.target)
                    append(g.iter)
                    if g.ifs:
                        extend(g.ifs)
            else:
                if gens:
                    if comp_acc is not None:
                        comp_acc[0] += 1 + len(gens[0].ifs)
                    append(gens[0].iter)
                    _walk_expr_fast(gens[0].target, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)
                    for cond in gens[0].ifs:
                        _walk_expr_fast(cond, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)
                    for g in gens[1:]:
                        if comp_acc is not None:
                            comp_acc[0] += 1 + len(g.ifs)
                        _walk_expr_fast(g.target, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)
                        _walk_expr_fast(g.iter, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)
                        for cond in g.ifs:
                            _walk_expr_fast(cond, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)
                _walk_expr_fast(node.key, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                _walk_expr_fast(node.value, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            continue
        if cls is _AST_SLICE:
            if node.lower is not None:  # type: ignore[attr-defined]
                append(node.lower)  # type: ignore[attr-defined]
            if node.upper is not None:  # type: ignore[attr-defined]
                append(node.upper)  # type: ignore[attr-defined]
            if node.step is not None:  # type: ignore[attr-defined]
                append(node.step)  # type: ignore[attr-defined]
            continue
        if cls is _AST_STARRED:
            append(node.value)  # type: ignore[attr-defined]
            continue
        if cls is _AST_NAMEDEXPR:
            append(node.target)  # type: ignore[attr-defined]
            append(node.value)  # type: ignore[attr-defined]
            continue
        if cls is _AST_LAMBDA:
            largs = node.args  # type: ignore[attr-defined]
            if largs.defaults:
                extend(largs.defaults)
            for d in largs.kw_defaults:
                if d is not None:
                    append(d)
            if scope is enclosing_fn_scope:
                append(node.body)  # type: ignore[attr-defined]
            else:
                _walk_expr_fast(node.body, calls, dict_nodes, comp_acc, enclosing_fn_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            continue
        if cls is _AST_AWAIT or cls is _AST_YIELD or cls is _AST_YIELDFROM:
            if node.value is not None:  # type: ignore[attr-defined]
                append(node.value)  # type: ignore[attr-defined]
            continue
        extend(iter_children(node))


def _walk_fn_args_exprs(
    args: ast.arguments,
    calls: List[Tuple[ast.Call, List[object]]],
    dict_nodes: List[ast.Dict],
    comp_acc: Optional[List[int]],
    scope: List[object],
    enclosing_fn_scope: List[object],
) -> None:
    """Walk defaults and annotations of a function's `ast.arguments`."""
    for d in args.defaults:
        _walk_expr_fast(d, calls, dict_nodes, comp_acc, scope, enclosing_fn_scope)
    for d in args.kw_defaults:
        if d is not None:
            _walk_expr_fast(d, calls, dict_nodes, comp_acc, scope, enclosing_fn_scope)
    for arg_list in (args.posonlyargs, args.args, args.kwonlyargs):
        for a in arg_list:
            if a.annotation is not None:
                _walk_expr_fast(a.annotation, calls, dict_nodes, comp_acc, scope, enclosing_fn_scope)
    if args.vararg is not None and args.vararg.annotation is not None:
        _walk_expr_fast(args.vararg.annotation, calls, dict_nodes, comp_acc, scope, enclosing_fn_scope)
    if args.kwarg is not None and args.kwarg.annotation is not None:
        _walk_expr_fast(args.kwarg.annotation, calls, dict_nodes, comp_acc, scope, enclosing_fn_scope)


def _match_call_target_finding(
    call: ast.Call,
    rel: str,
    mod: Optional[str],
    sym: Optional[str],
) -> Tuple[Optional[FindingTuple], Optional[FindingTuple]]:
    """Return `(py2_finding_or_None, py4_finding_or_None)` for one resolved `(mod, sym)` target."""
    py2_f: Optional[FindingTuple] = None
    py4_f: Optional[FindingTuple] = None

    if (mod in (None, "builtins")) and sym in ("eval", "exec"):
        py2_f = (
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            f"Unsafe dynamic code execution sink `{sym}(...)`.",
            "Replace `eval`/`exec` with `ast.literal_eval`, explicit dispatch tables, or structured data parsing.",
        )
    elif mod == "os" and sym in ("system", "popen"):
        py2_f = (
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            f"Unsafe shell execution sink `os.{sym}(...)`.",
            "Use `subprocess.run([...], shell=False)` with an explicit argument list.",
        )
    elif mod == "subprocess" and sym is not None and _has_shell_true(call):
        py2_f = (
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            f"Unsafe `subprocess.{sym}(..., shell=True)` invocation.",
            "Pass an argument array with `shell=False` to prevent shell injection.",
        )
    elif mod == "pickle" and sym in ("load", "loads"):
        py2_f = (
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            f"Unsafe deserialization sink `pickle.{sym}(...)` allows arbitrary code execution on untrusted input.",
            "Use JSON or another data-only serialization format instead of `pickle`.",
        )
    elif mod == "yaml" and sym == "load" and not _has_safe_yaml_loader(call):
        py2_f = (
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            "Unsafe `yaml.load(...)` without `Loader=yaml.SafeLoader` (or `CSafeLoader`).",
            "Use `yaml.safe_load(...)` or pass `Loader=yaml.SafeLoader`.",
        )
    elif mod == "tempfile" and sym == "mktemp":
        py2_f = (
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            "Insecure temporary file creation `tempfile.mktemp(...)` (TOCTOU race vulnerability).",
            "Use `tempfile.NamedTemporaryFile` or `tempfile.mkstemp` instead.",
        )

    if (mod in (None, "builtins") and sym == "breakpoint") or (mod in ("pdb", "ipdb", "pudb") and sym == "set_trace"):
        call_label = f"{mod}.{sym}" if mod else str(sym)
        py4_f = (
            "PY-4",
            "HIGH",
            f"{rel}:{call.lineno}",
            f"Leftover interactive debugger breakpoint `{call_label}()`.",
            "Remove the debugger breakpoint before committing.",
        )

    return py2_f, py4_f


def _collect_call_findings(
    call: ast.Call,
    rel: str,
    mod_aliases: Dict[str, str],
    sym_aliases: Dict[str, Tuple[str, str]],
    out: List[FindingTuple],
) -> Tuple[int, int]:
    """Check one AST Call for PY-2 unsafe sinks and PY-4 debug breakpoints."""
    mod, sym = _resolve_call_target(call, mod_aliases, sym_aliases)
    py2_f, py4_f = _match_call_target_finding(call, rel, mod, sym)
    py2_inc = 0
    py4_inc = 0
    if py2_f is not None:
        py2_inc = 1
        out.append(py2_f)
    if py4_f is not None:
        py4_inc = 1
        out.append(py4_f)
    return py2_inc, py4_inc


def _collect_call_findings_scoped(
    call: ast.Call,
    rel: str,
    scope: List[object],
    module_scope: List[object],
    out: List[FindingTuple],
) -> Tuple[int, int]:
    """Check one AST Call against all lexically resolved candidate targets (at most 1 PY-2 and 1 PY-4 per call)."""
    py2_f: Optional[FindingTuple] = None
    py4_f: Optional[FindingTuple] = None
    for mod, sym in _resolve_call_targets_scoped(call, scope, module_scope):
        p2, p4 = _match_call_target_finding(call, rel, mod, sym)
        if py2_f is None and p2 is not None:
            py2_f = p2
        if py4_f is None and p4 is not None:
            py4_f = p4
        if py2_f is not None and py4_f is not None:
            break
    py2_inc = 0
    py4_inc = 0
    if py2_f is not None:
        py2_inc = 1
        out.append(py2_f)
    if py4_f is not None:
        py4_inc = 1
        out.append(py4_f)
    return py2_inc, py4_inc


def _inspect_call_node(
    call: ast.Call,
    rel: str,
    mod_aliases: Dict[str, str],
    sym_aliases: Dict[str, Tuple[str, str]],
    report: GateReport,
) -> Tuple[int, int]:
    """Check one AST Call for PY-2 unsafe sinks and PY-4 debug breakpoints. Returns `(py2_inc, py4_inc)`."""
    buf: List[FindingTuple] = []
    p2, p4 = _collect_call_findings(call, rel, mod_aliases, sym_aliases, buf)
    for chk, sev, loc, msg, rem in buf:
        report.add_finding(chk, sev, loc, msg, rem)
    return p2, p4


def _collect_dict_dup_findings(node: ast.Dict, rel: str, out: List[FindingTuple]) -> int:
    hits = 0
    seen_keys: Set[Tuple[type, object]] = set()
    for k in node.keys:
        if k is not None and k.__class__ is _AST_CONSTANT:
            val = k.value  # type: ignore[attr-defined]
            key_sig = (type(val), val)
            if key_sig in seen_keys:
                hits += 1
                out.append(
                    (
                        "PY-3",
                        "HIGH",
                        f"{rel}:{getattr(k, 'lineno', node.lineno)}",
                        f"Duplicate constant key {val!r} in dictionary literal.",
                        "Remove or merge the duplicate dictionary key.",
                    )
                )
            else:
                seen_keys.add(key_sig)
    return hits


def _check_dict_duplicate_keys(node: ast.Dict, rel: str, report: GateReport) -> int:
    buf: List[FindingTuple] = []
    hits = _collect_dict_dup_findings(node, rel, buf)
    for chk, sev, loc, msg, rem in buf:
        report.add_finding(chk, sev, loc, msg, rem)
    return hits


def _collect_mutable_default_findings(node: ast.AST, rel: str, out: List[FindingTuple]) -> int:
    hits = 0
    args = node.args  # type: ignore[attr-defined]
    if not args.defaults and not args.kw_defaults:
        return 0
    for d in (*args.defaults, *(x for x in args.kw_defaults if x is not None)):
        d_cls = d.__class__
        is_mutable = d_cls in (_AST_LIST, _AST_DICT, _AST_SET, _AST_LISTCOMP, _AST_DICTCOMP, _AST_SETCOMP) or (
            d_cls is _AST_CALL and d.func.__class__ is _AST_NAME and d.func.id in MUTABLE_DEFAULT_CALLS
        )
        if is_mutable:
            hits += 1
            out.append(
                (
                    "PY-3",
                    "HIGH",
                    f"{rel}:{getattr(d, 'lineno', node.lineno)}",  # type: ignore[attr-defined]
                    f"Mutable default argument in function `{node.name}` is shared across calls.",  # type: ignore[attr-defined]
                    "Default the parameter to `None` and initialize the mutable container inside the function body.",
                )
            )
    return hits


def _check_mutable_defaults(node: ast.AST, rel: str, report: GateReport) -> int:
    buf: List[FindingTuple] = []
    hits = _collect_mutable_default_findings(node, rel, buf)
    for chk, sev, loc, msg, rem in buf:
        report.add_finding(chk, sev, loc, msg, rem)
    return hits


def _analyze_module_single_pass(
    fp: Path,
    rel: str,
    tree: ast.Module,
    ctx: object,
    *,
    measure_py5: bool,
    max_fn_lines: int,
    max_nesting: int,
    max_complexity: int,
) -> Tuple[List[FindingTuple], int, int, int, List[FindingTuple], int, int]:
    """Run PY-2, PY-3, PY-4, and optional PY-5 in a single fast type-dispatched AST traversal.

    Import aliases are resolved per Python lexical scope (LEGB + global/nonlocal, with nested
    functions and nested classes skipping ClassDef body scopes) while retaining all candidate
    targets bound within a scope so conditional fallback imports (if/else, try/except) are never
    masked by branch ordering. PY-3 duplicate definition checks also inspect the bodies of
    functions/classes defined inside control-flow blocks (if/try/with), without false-positiving
    on sibling conditional branches.
    """
    dup_findings: List[FindingTuple] = []
    unreach_findings: List[FindingTuple] = []
    body_findings: List[FindingTuple] = []
    call_findings: List[FindingTuple] = []
    py5_slots: List[Optional[Tuple[str, int, int, int, int]]] = []

    # Scope layout: [parent_scope, mod_aliases, sym_aliases, global_names, nonlocal_names, raw_body_and_args, cached_owned_names]
    module_scope: List[object] = [None, None, None, None, None, None, None]
    calls: List[Tuple[ast.Call, List[object]]] = []
    dict_nodes: List[ast.Dict] = []

    py3_hits = 0
    py4_hits = 0

    def _walk_stmts(
        stmts: Sequence[ast.stmt],
        in_function: bool,
        dup_scope: Optional[str],
        qual_prefix: str,
        nesting_depth: int,
        comp_acc: Optional[List[int]],
        check_unreach: bool,
        cur_scope: List[object],
        enclosing_fn_scope: List[object],
    ) -> int:
        nonlocal py3_hits, py4_hits
        best_nesting = nesting_depth
        seen_defs: Optional[Dict[str, int]] = {} if dup_scope is not None else None
        terminator: Optional[str] = None
        reported_unreach = False

        for idx, st in enumerate(stmts):
            cls = st.__class__

            if check_unreach:
                if terminator is not None:
                    if not reported_unreach:
                        reported_unreach = True
                        py3_hits += 1
                        unreach_findings.append(
                            (
                                "PY-3",
                                "HIGH",
                                f"{rel}:{st.lineno}",
                                f"Unreachable statement immediately following unconditional `{terminator}`.",
                                "Remove dead code or fix the preceding control-flow branch.",
                            )
                        )
                elif cls is _AST_RETURN:
                    if not (in_function and any(_stmt_contains_yield(later) for later in stmts[idx + 1 :])):
                        terminator = "return"
                elif cls is _AST_RAISE or cls is _AST_BREAK or cls is _AST_CONTINUE:
                    terminator = cls.__name__.lower()

            sub_unreach = check_unreach and terminator is None

            if seen_defs is not None and (cls is _AST_FUNC or cls is _AST_ASYNCFUNC or cls is _AST_CLASS):
                st_name = st.name  # type: ignore[attr-defined]
                if st_name != "_" and not _is_exempt_duplicate_def(st):
                    prev_ln = seen_defs.get(st_name)
                    if prev_ln is not None:
                        qual_dup = f"{dup_scope}.{st_name}" if dup_scope else st_name
                        py3_hits += 1
                        dup_findings.append(
                            (
                                "PY-3",
                                "HIGH",
                                f"{rel}:{st.lineno}",
                                f"Duplicate definition `{qual_dup}` shadows earlier definition at line {prev_ln} in the same scope.",
                                "Rename or remove the shadowed definition (or decorate typed overloads with `@overload`).",
                            )
                        )
                    seen_defs[st_name] = st.lineno

            if cls is _AST_EXPR:
                _walk_expr_fast(st.value, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            elif cls is _AST_ASSIGN:
                for tgt in st.targets:  # type: ignore[attr-defined]
                    _walk_expr_fast(tgt, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)
                _walk_expr_fast(st.value, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            elif cls is _AST_RETURN:
                if st.value is not None:  # type: ignore[attr-defined]
                    _walk_expr_fast(st.value, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            elif cls is _AST_IF:
                if comp_acc is not None:
                    comp_acc[0] += 1
                _walk_expr_fast(st.test, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                sub_depth = nesting_depth + 1 if nesting_depth >= 0 else -1
                if sub_depth > best_nesting:
                    best_nesting = sub_depth
                d1 = _walk_stmts(st.body, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                if d1 > best_nesting:
                    best_nesting = d1
                orelse = st.orelse  # type: ignore[attr-defined]
                if orelse:
                    elif_depth = nesting_depth if (len(orelse) == 1 and orelse[0].__class__ is _AST_IF) else sub_depth
                    d2 = _walk_stmts(orelse, in_function, None, qual_prefix, elif_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)
                    if d2 > best_nesting:
                        best_nesting = d2
            elif cls is _AST_FOR or cls is _AST_ASYNCFOR:
                if comp_acc is not None:
                    comp_acc[0] += 1
                _walk_expr_fast(st.target, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                _walk_expr_fast(st.iter, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                sub_depth = nesting_depth + 1 if nesting_depth >= 0 else -1
                if sub_depth > best_nesting:
                    best_nesting = sub_depth
                d1 = _walk_stmts(st.body, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                if d1 > best_nesting:
                    best_nesting = d1
                if st.orelse:  # type: ignore[attr-defined]
                    d2 = _walk_stmts(st.orelse, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                    if d2 > best_nesting:
                        best_nesting = d2
            elif cls is _AST_FUNC or cls is _AST_ASYNCFUNC:
                py3_hits += _collect_mutable_default_findings(st, rel, body_findings)
                child_qual = f"{qual_prefix}.{st.name}" if qual_prefix else st.name  # type: ignore[attr-defined]
                fn_comp: Optional[List[int]] = [1] if measure_py5 else None
                for dec in st.decorator_list:  # type: ignore[attr-defined]
                    _walk_expr_fast(dec, calls, dict_nodes, fn_comp, cur_scope, enclosing_fn_scope)
                _walk_fn_args_exprs(st.args, calls, dict_nodes, fn_comp, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                if st.returns is not None:  # type: ignore[attr-defined]
                    _walk_expr_fast(st.returns, calls, dict_nodes, fn_comp, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                for tp in getattr(st, "type_params", ()):
                    _walk_expr_fast(tp, calls, dict_nodes, fn_comp, cur_scope, enclosing_fn_scope)
                slot_idx = -1
                if measure_py5:
                    slot_idx = len(py5_slots)
                    py5_slots.append(None)
                fn_g, fn_nl = _collect_scope_decls(st.body)  # type: ignore[attr-defined]
                fn_scope: List[object] = [
                    enclosing_fn_scope,
                    None,
                    None,
                    fn_g or None,
                    fn_nl or None,
                    (st.body, st.args),  # type: ignore[attr-defined]
                    None,
                ]
                fn_nesting = _walk_stmts(
                    st.body,  # type: ignore[attr-defined]
                    True,
                    child_qual,
                    child_qual,
                    0 if measure_py5 else -1,
                    fn_comp,
                    sub_unreach,
                    fn_scope,
                    fn_scope,
                )
                if measure_py5 and fn_comp is not None:
                    ln = getattr(st, "lineno", 1)
                    end_ln = getattr(st, "end_lineno", ln) or ln
                    py5_slots[slot_idx] = (child_qual, ln, end_ln, fn_nesting, fn_comp[0])
            elif cls is _AST_CLASS:
                child_qual = f"{qual_prefix}.{st.name}" if qual_prefix else st.name  # type: ignore[attr-defined]
                for dec in st.decorator_list:  # type: ignore[attr-defined]
                    _walk_expr_fast(dec, calls, dict_nodes, None, cur_scope, enclosing_fn_scope)
                for base_expr in st.bases:  # type: ignore[attr-defined]
                    _walk_expr_fast(base_expr, calls, dict_nodes, None, cur_scope, enclosing_fn_scope)
                for kw in st.keywords:  # type: ignore[attr-defined]
                    _walk_expr_fast(kw.value, calls, dict_nodes, None, cur_scope, enclosing_fn_scope)
                for tp in getattr(st, "type_params", ()):
                    _walk_expr_fast(tp, calls, dict_nodes, None, cur_scope, enclosing_fn_scope)
                cls_g, cls_nl = _collect_scope_decls(st.body)  # type: ignore[attr-defined]
                # Nested classes in Python do NOT inherit an outer class's body scope; chain to enclosing_fn_scope.
                cls_scope: List[object] = [
                    enclosing_fn_scope,
                    None,
                    None,
                    cls_g or None,
                    cls_nl or None,
                    ("class", st.body, None),  # type: ignore[attr-defined]
                    None,
                ]
                _walk_stmts(st.body, False, child_qual, child_qual, -1, None, sub_unreach, cls_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            elif cls is _AST_AUGASSIGN:
                _walk_expr_fast(st.target, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                _walk_expr_fast(st.value, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            elif cls is _AST_ANNASSIGN:
                _walk_expr_fast(st.target, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                _walk_expr_fast(st.annotation, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                if st.value is not None:  # type: ignore[attr-defined]
                    _walk_expr_fast(st.value, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            elif cls is _AST_IMPORT:
                for alias in st.names:  # type: ignore[attr-defined]
                    if alias.asname:
                        target_scope = _target_scope_for_binding(alias.asname, cur_scope, module_scope)
                        _scope_bind_mod(target_scope, alias.asname, alias.name)
                    else:
                        top = alias.name.split(".")[0]
                        target_scope = _target_scope_for_binding(top, cur_scope, module_scope)
                        _scope_bind_mod(target_scope, top, top)
            elif cls is _AST_IMPORTFROM:
                if st.level == 0 and st.module:  # type: ignore[attr-defined]
                    for alias in st.names:  # type: ignore[attr-defined]
                        if alias.name != "*":
                            bound_name = alias.asname or alias.name
                            target_scope = _target_scope_for_binding(bound_name, cur_scope, module_scope)
                            _scope_bind_sym(target_scope, bound_name, st.module, alias.name)  # type: ignore[attr-defined]
                elif st.level > 0:  # type: ignore[attr-defined]
                    for missing_target in _resolve_relative_import(fp, st, ctx):  # type: ignore[arg-type]
                        py4_hits += 1
                        body_findings.append(
                            (
                                "PY-4",
                                "HIGH",
                                f"{rel}:{st.lineno}",
                                f"Broken relative import `{missing_target}`: target module does not exist relative to `{rel}`.",
                                "Fix the relative import path or ensure the target module/package exists.",
                            )
                        )
            elif cls is _AST_WITH or cls is _AST_ASYNCWITH:
                for item in st.items:  # type: ignore[attr-defined]
                    _walk_expr_fast(item.context_expr, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)
                    if item.optional_vars is not None:
                        _walk_expr_fast(item.optional_vars, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)
                sub_depth = nesting_depth + 1 if nesting_depth >= 0 else -1
                if sub_depth > best_nesting:
                    best_nesting = sub_depth
                d1 = _walk_stmts(st.body, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                if d1 > best_nesting:
                    best_nesting = d1
            elif cls is _AST_TRY or (_AST_TRYSTAR is not None and cls is _AST_TRYSTAR):
                sub_depth = nesting_depth + 1 if nesting_depth >= 0 else -1
                if sub_depth > best_nesting:
                    best_nesting = sub_depth
                d1 = _walk_stmts(st.body, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                if d1 > best_nesting:
                    best_nesting = d1
                for handler in st.handlers:  # type: ignore[attr-defined]
                    if comp_acc is not None:
                        comp_acc[0] += 1
                    if handler.type is None:
                        py3_hits += 1
                        body_findings.append(
                            (
                                "PY-3",
                                "HIGH",
                                f"{rel}:{handler.lineno}",
                                "Bare `except:` catches `KeyboardInterrupt` and `SystemExit`, masking control-flow exceptions.",
                                "Catch a specific exception type (or `except Exception:`).",
                            )
                        )
                    else:
                        _walk_expr_fast(handler.type, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)
                    dh = _walk_stmts(handler.body, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)
                    if dh > best_nesting:
                        best_nesting = dh
                if st.orelse:  # type: ignore[attr-defined]
                    d2 = _walk_stmts(st.orelse, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                    if d2 > best_nesting:
                        best_nesting = d2
                if st.finalbody:  # type: ignore[attr-defined]
                    d3 = _walk_stmts(st.finalbody, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                    if d3 > best_nesting:
                        best_nesting = d3
            elif cls is _AST_WHILE:
                if comp_acc is not None:
                    comp_acc[0] += 1
                _walk_expr_fast(st.test, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                sub_depth = nesting_depth + 1 if nesting_depth >= 0 else -1
                if sub_depth > best_nesting:
                    best_nesting = sub_depth
                d1 = _walk_stmts(st.body, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                if d1 > best_nesting:
                    best_nesting = d1
                if st.orelse:  # type: ignore[attr-defined]
                    d2 = _walk_stmts(st.orelse, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                    if d2 > best_nesting:
                        best_nesting = d2
            elif cls is _AST_ASSERT:
                test_node = st.test  # type: ignore[attr-defined]
                if test_node.__class__ is _AST_TUPLE and len(test_node.elts) > 0:
                    py3_hits += 1
                    body_findings.append(
                        (
                            "PY-3",
                            "HIGH",
                            f"{rel}:{st.lineno}",
                            "`assert (...)` tests a non-empty tuple, which is always truthy in Python.",
                            "Remove the outer parentheses: write `assert cond, \"message\"` instead of `assert (cond, \"message\")`.",
                        )
                    )
                _walk_expr_fast(test_node, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)
                if st.msg is not None:  # type: ignore[attr-defined]
                    _walk_expr_fast(st.msg, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            elif cls is _AST_RAISE:
                if st.exc is not None:  # type: ignore[attr-defined]
                    _walk_expr_fast(st.exc, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                if st.cause is not None:  # type: ignore[attr-defined]
                    _walk_expr_fast(st.cause, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
            elif cls is _AST_DELETE:
                for tgt in st.targets:  # type: ignore[attr-defined]
                    _walk_expr_fast(tgt, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)
            elif _AST_MATCH is not None and cls is _AST_MATCH:
                _walk_expr_fast(st.subject, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                sub_depth = nesting_depth + 1 if nesting_depth >= 0 else -1
                if sub_depth > best_nesting:
                    best_nesting = sub_depth
                for case in st.cases:  # type: ignore[attr-defined]
                    if comp_acc is not None:
                        comp_acc[0] += 1
                    _walk_expr_fast(case.pattern, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)
                    if case.guard is not None:
                        _walk_expr_fast(case.guard, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)
                    dc = _walk_stmts(case.body, in_function, None, qual_prefix, sub_depth, comp_acc, sub_unreach, cur_scope, enclosing_fn_scope)
                    if dc > best_nesting:
                        best_nesting = dc
            elif cls not in _SIMPLE_LEAF_STMTS:
                for child in ast.iter_child_nodes(st):
                    _walk_expr_fast(child, calls, dict_nodes, comp_acc, cur_scope, enclosing_fn_scope)

        return best_nesting

    _walk_stmts(tree.body, False, "", "", -1, None, True, module_scope, module_scope)

    for d_node in dict_nodes:
        py3_hits += _collect_dict_dup_findings(d_node, rel, body_findings)

    py2_hits = 0
    for call, call_scope in calls:
        p2, p4 = _collect_call_findings_scoped(call, rel, call_scope, module_scope, call_findings)
        py2_hits += p2
        py4_hits += p4

    py234_findings = dup_findings + unreach_findings + body_findings + call_findings

    py5_findings: List[FindingTuple] = []
    py5_funcs = 0
    if measure_py5:
        for slot in py5_slots:
            if slot is None:
                continue
            py5_funcs += 1
            qual, ln, end_ln, nesting, complexity = slot
            span = end_ln - ln + 1
            if span > max_fn_lines:
                py5_findings.append(
                    (
                        "PY-5",
                        "MEDIUM",
                        f"{rel}:{ln}",
                        f"Function `{qual}` is {span} lines long (threshold: {max_fn_lines}).",
                        "Decompose long functions into focused helper functions.",
                    )
                )
            if nesting > max_nesting:
                py5_findings.append(
                    (
                        "PY-5",
                        "MEDIUM",
                        f"{rel}:{ln}",
                        f"Function `{qual}` has nesting depth {nesting} (threshold: {max_nesting}).",
                        "Use guard clauses / early returns or extract nested loops into helpers.",
                    )
                )
            if complexity > max_complexity:
                py5_findings.append(
                    (
                        "PY-5",
                        "MEDIUM",
                        f"{rel}:{ln}",
                        f"Function `{qual}` has cyclomatic complexity {complexity} (threshold: {max_complexity}).",
                        "Simplify branching via lookup tables or cohesive helper functions.",
                    )
                )

    return py234_findings, py2_hits, py3_hits, py4_hits, py5_findings, len(py5_findings), py5_funcs


# ---------------------------------------------------------------------------
# Per-check evaluators (PY-1 .. PY-5)
# ---------------------------------------------------------------------------

def _eval_py1_syntax(
    repo: Path,
    py_files: Sequence[Path],
    report: GateReport,
    ctx: object,
    wf_py1_findings: Sequence[FindingTuple] = (),
    wf_py1_targets: int = 0,
    wf_py1_hits: int = 0,
) -> List[Tuple[Path, str, ast.Module]]:
    hits = 0
    parsed: List[Tuple[Path, str, ast.Module]] = []
    ctx_parse_fn = getattr(ctx, "python_ast_and_warnings", None) if ctx is not None else None

    for fp in py_files:
        rel = _rel_posix(fp, repo, ctx)
        tree: Optional[ast.Module] = None
        exc: Optional[SyntaxError] = None
        caught: List[Tuple[int, str]] = []

        if callable(ctx_parse_fn):
            tree, exc, caught = ctx_parse_fn(fp, compile_code=True)
        else:
            src = _ctx_read_text(fp, ctx)
            with _WARNINGS_LOCK:
                try:
                    with warnings.catch_warnings(record=True) as w_all:
                        warnings.simplefilter("always", SyntaxWarning)
                        tree = ast.parse(src, filename=rel)
                        compile(tree, rel, "exec", dont_inherit=True)
                    for w in w_all:
                        if issubclass(w.category, SyntaxWarning) and w.filename == rel:
                            caught.append((w.lineno or 1, str(w.message)))
                except SyntaxError as err:
                    tree = None
                    exc = err

        if exc is not None or tree is None:
            hits += 1
            msg = exc.msg if exc is not None else "unable to parse module"
            ln = (exc.lineno or 1) if exc is not None else 1
            report.add_finding(
                "PY-1",
                "CRITICAL",
                f"{rel}:{ln}",
                f"Python syntax error: {msg}.",
                "Fix the syntax error so the module parses cleanly under Python 3.12.",
            )
            continue

        seen: Set[Tuple[int, str]] = set()
        for w_ln, w_msg in caught:
            if (w_ln, w_msg) in seen:
                continue
            seen.add((w_ln, w_msg))
            hits += 1
            report.add_finding(
                "PY-1",
                "HIGH",
                f"{rel}:{w_ln}",
                f"Python SyntaxWarning: {w_msg}.",
                "Use raw strings (`r\"...\"`) for regex/Windows backslash patterns and `==` for literal comparisons.",
            )
        parsed.append((fp, rel, tree))

    for chk, sev, loc, msg, rem in wf_py1_findings:
        report.add_finding(chk, sev, loc, msg, rem)
    total_py1_targets = len(py_files) + wf_py1_targets
    total_py1_hits = hits + wf_py1_hits

    report.add_check(
        "PY-1",
        "Python syntax validity and Python 3.12 SyntaxWarning checks",
        "SKIP" if not total_py1_targets else ("PASS" if total_py1_hits == 0 else "FAIL"),
        f"Checked {total_py1_targets} Python target(s); {total_py1_hits} syntax error/warning(s)",
    )
    return parsed


def _eval_py2_py3_py4_file(
    fp: Path,
    rel: str,
    tree: ast.Module,
    report: GateReport,
    ctx: object,
) -> Tuple[int, int, int]:
    """Run PY-2, PY-3, and PY-4 on a single parsed module using one fast AST traversal."""
    py234, p2, p3, p4, _, _, _ = _analyze_module_single_pass(
        fp,
        rel,
        tree,
        ctx,
        measure_py5=False,
        max_fn_lines=120,
        max_nesting=6,
        max_complexity=25,
    )
    for chk, sev, loc, msg, rem in py234:
        report.add_finding(chk, sev, loc, msg, rem)
    return p2, p3, p4


def _eval_py5_metrics(
    parsed_files: Sequence[Tuple[Path, str, ast.Module]],
    max_fn_lines: int,
    max_nesting: int,
    max_complexity: int,
    report: GateReport,
) -> None:
    med = 0
    funcs_checked = 0
    for fp, rel, tree in parsed_files:
        if _is_python_test_file(rel):
            continue
        _, _, _, _, py5_findings, f_med, f_funcs = _analyze_module_single_pass(
            fp,
            rel,
            tree,
            None,
            measure_py5=True,
            max_fn_lines=max_fn_lines,
            max_nesting=max_nesting,
            max_complexity=max_complexity,
        )
        med += f_med
        funcs_checked += f_funcs
        for chk, sev, loc, msg, rem in py5_findings:
            report.add_finding(chk, sev, loc, msg, rem)

    report.add_check(
        "PY-5",
        f"Python function size (<= {max_fn_lines}L), nesting (<= {max_nesting}), and complexity (<= {max_complexity})",
        "SKIP" if funcs_checked == 0 else "PASS",
        f"Checked {funcs_checked} non-test function(s); medium={med}",
    )


# ---------------------------------------------------------------------------
# Multi-process parallel worker for large Python batches (bypasses CPython GIL)
# ---------------------------------------------------------------------------

def _analyze_one_file_standalone(
    fp: Path,
    rel: str,
    max_fn_lines: int,
    max_nesting: int,
    max_complexity: int,
) -> Dict[str, Any]:
    """Parse, compile, and analyze one Python file inside an isolated worker process."""
    raw = fp.read_bytes()
    if raw.isascii() and b"coding" not in raw[:256]:
        src_input: Union[bytes, str] = raw
    else:
        text = raw.decode("utf-8", errors="replace")
        if "\r" in text:
            text = text.replace("\r\n", "\n").replace("\r", "\n")
        src_input = text

    py1_findings: List[FindingTuple] = []
    tree: Optional[ast.Module] = None
    exc: Optional[SyntaxError] = None
    caught: List[Tuple[int, str]] = []
    filename_arg = str(fp)

    with warnings.catch_warnings(record=True) as w_all:
        warnings.simplefilter("always", SyntaxWarning)
        try:
            tree = ast.parse(src_input, filename=filename_arg)
            compile(tree, filename_arg, "exec", dont_inherit=True)
        except SyntaxError as err:
            tree = None
            exc = err
    for w in w_all:
        if issubclass(w.category, SyntaxWarning) and w.filename == filename_arg:
            caught.append((w.lineno or 1, str(w.message)))

    if exc is not None or tree is None:
        msg = exc.msg if exc is not None else "unable to parse module"
        ln = (exc.lineno or 1) if exc is not None else 1
        py1_findings.append(
            (
                "PY-1",
                "CRITICAL",
                f"{rel}:{ln}",
                f"Python syntax error: {msg}.",
                "Fix the syntax error so the module parses cleanly under Python 3.12.",
            )
        )
        return {
            "parsed": False,
            "py1": py1_findings,
            "py234": [],
            "p2": 0,
            "p3": 0,
            "p4": 0,
            "py5": [],
            "p5_funcs": 0,
        }

    seen: Set[Tuple[int, str]] = set()
    for w_ln, w_msg in caught:
        if (w_ln, w_msg) in seen:
            continue
        seen.add((w_ln, w_msg))
        py1_findings.append(
            (
                "PY-1",
                "HIGH",
                f"{rel}:{w_ln}",
                f"Python SyntaxWarning: {w_msg}.",
                "Use raw strings (`r\"...\"`) for regex/Windows backslash patterns and `==` for literal comparisons.",
            )
        )

    is_test = _is_python_test_file(rel)
    py234, p2, p3, p4, py5, _p5_med, p5_funcs = _analyze_module_single_pass(
        fp,
        rel,
        tree,
        None,
        measure_py5=not is_test,
        max_fn_lines=max_fn_lines,
        max_nesting=max_nesting,
        max_complexity=max_complexity,
    )
    return {
        "parsed": True,
        "py1": py1_findings,
        "py234": py234,
        "p2": p2,
        "p3": p3,
        "p4": p4,
        "py5": py5,
        "p5_funcs": p5_funcs,
    }


def _worker_main() -> int:
    payload = json.loads(sys.stdin.read())
    max_fn_lines = int(payload["max_fn_lines"])
    max_nesting = int(payload["max_nesting"])
    max_complexity = int(payload["max_complexity"])
    results: Dict[str, Any] = {}
    for idx, fp_str, rel in payload["items"]:
        results[str(idx)] = _analyze_one_file_standalone(
            Path(fp_str),
            rel,
            max_fn_lines,
            max_nesting,
            max_complexity,
        )
    sys.stdout.write(json.dumps(results))
    return 0


def _record_py2345_checks(
    report: GateReport,
    parsed_count: int,
    py2_hits: int,
    py3_hits: int,
    py4_hits: int,
    py5_funcs: int,
    py5_med: int,
    max_fn_lines: int,
    max_nesting: int,
    max_complexity: int,
    wf_parsed_count: int = 0,
) -> None:
    py2_checked = parsed_count + wf_parsed_count
    report.add_check(
        "PY-2",
        "No unsafe execution or deserialization sinks (AST-verified)",
        "SKIP" if not py2_checked else ("PASS" if py2_hits == 0 else "FAIL"),
        f"Checked {py2_checked} parsed Python target(s); {py2_hits} unsafe sink(s)",
    )
    report.add_check(
        "PY-3",
        "No high-confidence AST bug patterns (tuple assert, duplicate keys/defs, mutable defaults, bare except, unreachable code)",
        "SKIP" if not parsed_count else ("PASS" if py3_hits == 0 else "FAIL"),
        f"Checked {parsed_count} parsed Python file(s); {py3_hits} bug pattern(s)",
    )
    report.add_check(
        "PY-4",
        "No leftover debug breakpoints or broken relative imports",
        "SKIP" if not parsed_count else ("PASS" if py4_hits == 0 else "FAIL"),
        f"Checked {parsed_count} parsed Python file(s); {py4_hits} issue(s)",
    )
    report.add_check(
        "PY-5",
        f"Python function size (<= {max_fn_lines}L), nesting (<= {max_nesting}), and complexity (<= {max_complexity})",
        "SKIP" if py5_funcs == 0 else "PASS",
        f"Checked {py5_funcs} non-test function(s); medium={py5_med}",
    )


def _try_run_multiprocess(
    repo: Path,
    py_files: Sequence[Path],
    ctx: object,
    max_fn_lines: int,
    max_nesting: int,
    max_complexity: int,
    report: GateReport,
    wf_result: Optional[Tuple[List[FindingTuple], List[FindingTuple], int, int, int, int]] = None,
) -> bool:
    """Analyze large Python batches across isolated `python -B -S` workers (returns False to fall back)."""
    if len(py_files) < _MP_MIN_FILES:
        return False
    if ctx is not None and type(ctx) is not ScanContext:
        return False

    cached_compile = getattr(ctx, "_python_compile_cache", None) if isinstance(ctx, ScanContext) else None
    uncached_count = 0
    total_bytes = 0
    sized_items: List[Tuple[int, str, str, int]] = []
    for idx, fp in enumerate(py_files):
        rel = _rel_posix(fp, repo, ctx)
        try:
            sz = os.path.getsize(fp)
        except OSError:
            sz = 0
        if cached_compile is not None:
            _, key = ctx._resolve_path(fp)  # type: ignore[union-attr]
            if key not in cached_compile:
                uncached_count += 1
                total_bytes += sz
        else:
            uncached_count += 1
            total_bytes += sz
        sized_items.append((idx, str(fp), rel, sz))

    if uncached_count < _MP_MIN_FILES or total_bytes < _MP_MIN_BYTES:
        return False

    cpu_cnt = os.cpu_count() or 4
    n_workers = min(8, max(2, cpu_cnt // 2), max(2, len(py_files) // 4))

    # Longest-Processing-Time-First (LPT) byte-balanced sharding minimizes tail latency
    buckets: List[List[Tuple[int, str, str]]] = [[] for _ in range(n_workers)]
    bucket_loads = [0] * n_workers
    for idx, fp_str, rel, sz in sorted(sized_items, key=lambda x: -x[3]):
        min_b = min(range(n_workers), key=bucket_loads.__getitem__)
        buckets[min_b].append((idx, fp_str, rel))
        bucket_loads[min_b] += sz
    non_empty = [b for b in buckets if b]
    if len(non_empty) < 2:
        return False

    script_path = str(Path(__file__).resolve())
    cmd = [sys.executable, "-B", "-S", script_path, "--_worker"]

    def _run_bucket(items: List[Tuple[int, str, str]]) -> Optional[Dict[str, Any]]:
        body = json.dumps(
            {
                "items": items,
                "max_fn_lines": max_fn_lines,
                "max_nesting": max_nesting,
                "max_complexity": max_complexity,
            }
        ).encode("utf-8")
        proc: Optional[subprocess.Popen[bytes]] = None
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
            )
            out_b, _err_b = proc.communicate(body, timeout=_MP_WORKER_TIMEOUT_SEC)
        except subprocess.TimeoutExpired:
            if proc is not None:
                try:
                    proc.kill()
                except OSError:
                    pass
                try:
                    proc.communicate(timeout=5)
                except (subprocess.TimeoutExpired, OSError):
                    try:
                        proc.wait(timeout=5)
                    except (subprocess.TimeoutExpired, OSError):
                        pass
            return None
        except OSError:
            if proc is not None and proc.poll() is None:
                try:
                    proc.kill()
                    proc.wait(timeout=5)
                except (subprocess.TimeoutExpired, OSError):
                    pass
            return None
        if proc.returncode != 0:
            return None
        try:
            return json.loads(out_b.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    merged: Dict[int, Dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=len(non_empty)) as pool:
        futs = [pool.submit(_run_bucket, b) for b in non_empty]
        for fut in futs:
            res = fut.result()
            if res is None:
                return False
            for k, v in res.items():
                merged[int(k)] = v

    if len(merged) != len(py_files):
        return False

    ordered = [merged[i] for i in range(len(py_files))]
    wf_py1_findings, wf_py2_findings, wf_py1_targets, wf_parsed_blocks, wf_py1_hits, wf_py2_hits = (
        wf_result if wf_result is not None else ([], [], 0, 0, 0, 0)
    )

    # Emit findings and checks in the EXACT deterministic order of in-process execution
    py1_hits = 0
    parsed_count = 0
    for item in ordered:
        for chk, sev, loc, msg, rem in item["py1"]:
            py1_hits += 1
            report.add_finding(chk, sev, loc, msg, rem)
        if item["parsed"]:
            parsed_count += 1
    for chk, sev, loc, msg, rem in wf_py1_findings:
        report.add_finding(chk, sev, loc, msg, rem)

    total_py1_targets = len(py_files) + wf_py1_targets
    total_py1_hits = py1_hits + wf_py1_hits
    report.add_check(
        "PY-1",
        "Python syntax validity and Python 3.12 SyntaxWarning checks",
        "SKIP" if not total_py1_targets else ("PASS" if total_py1_hits == 0 else "FAIL"),
        f"Checked {total_py1_targets} Python target(s); {total_py1_hits} syntax error/warning(s)",
    )

    py2_hits = wf_py2_hits
    py3_hits = 0
    py4_hits = 0
    for item in ordered:
        if not item["parsed"]:
            continue
        for chk, sev, loc, msg, rem in item["py234"]:
            report.add_finding(chk, sev, loc, msg, rem)
        py2_hits += int(item["p2"])
        py3_hits += int(item["p3"])
        py4_hits += int(item["p4"])
    for chk, sev, loc, msg, rem in wf_py2_findings:
        report.add_finding(chk, sev, loc, msg, rem)

    py5_med = 0
    py5_funcs = 0
    for item in ordered:
        if not item["parsed"]:
            continue
        py5_funcs += int(item["p5_funcs"])
        for chk, sev, loc, msg, rem in item["py5"]:
            py5_med += 1
            report.add_finding(chk, sev, loc, msg, rem)

    _record_py2345_checks(
        report,
        parsed_count,
        py2_hits,
        py3_hits,
        py4_hits,
        py5_funcs,
        py5_med,
        max_fn_lines,
        max_nesting,
        max_complexity,
        wf_parsed_count=wf_parsed_blocks,
    )
    return True


# ---------------------------------------------------------------------------
# Main Gate Entrypoint
# ---------------------------------------------------------------------------

def run_python_quality_gate(
    repo: Path,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    decisions_path: Optional[Path] = None,
    max_fn_lines: int = 120,
    max_nesting: int = 6,
    max_complexity: int = 25,
    ctx: object = None,
) -> GateReport:
    target_desc = f"{base}...{head}" if base and head else (", ".join(paths) if paths else str(repo))
    report = GateReport(
        gate="Python Quality & Static Safety",
        target=target_desc,
        _finding_prefix="PY",
    )

    waivers = ctx_load_waivers(repo, decisions_path, ctx)

    py_files = _collect_python_files(repo, base, head, paths, report, ctx)
    if report.blocked_reasons:
        report.add_check("PY-1", "Python syntax validity and SyntaxWarning checks", "BLOCKED", "; ".join(report.blocked_reasons))
        return report

    wf_files = _collect_workflow_yaml_files(repo, base, head, paths, ctx)
    wf_result = _analyze_workflow_yaml_files(repo, wf_files, ctx)

    if _try_run_multiprocess(
        repo, py_files, ctx, max_fn_lines, max_nesting, max_complexity, report, wf_result=wf_result
    ):
        report.apply_waivers(waivers)
        return report

    wf_py1_findings, wf_py2_findings, wf_py1_targets, wf_parsed_blocks, wf_py1_hits, wf_py2_hits = wf_result
    parsed_files = _eval_py1_syntax(
        repo,
        py_files,
        report,
        ctx,
        wf_py1_findings=wf_py1_findings,
        wf_py1_targets=wf_py1_targets,
        wf_py1_hits=wf_py1_hits,
    )

    py2_hits = wf_py2_hits
    py3_hits = 0
    py4_hits = 0
    py5_buffered: List[FindingTuple] = []
    py5_funcs = 0
    for fp, rel, tree in parsed_files:
        is_test = _is_python_test_file(rel)
        py234, p2, p3, p4, py5_f, _p5_med, f_funcs = _analyze_module_single_pass(
            fp,
            rel,
            tree,
            ctx,
            measure_py5=not is_test,
            max_fn_lines=max_fn_lines,
            max_nesting=max_nesting,
            max_complexity=max_complexity,
        )
        for chk, sev, loc, msg, rem in py234:
            report.add_finding(chk, sev, loc, msg, rem)
        py2_hits += p2
        py3_hits += p3
        py4_hits += p4
        py5_buffered.extend(py5_f)
        py5_funcs += f_funcs

    for chk, sev, loc, msg, rem in wf_py2_findings:
        report.add_finding(chk, sev, loc, msg, rem)

    for chk, sev, loc, msg, rem in py5_buffered:
        report.add_finding(chk, sev, loc, msg, rem)
    _record_py2345_checks(
        report,
        len(parsed_files),
        py2_hits,
        py3_hits,
        py4_hits,
        py5_funcs,
        len(py5_buffered),
        max_fn_lines,
        max_nesting,
        max_complexity,
        wf_parsed_count=wf_parsed_blocks,
    )

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    if argv is None and "--_worker" in sys.argv[1:]:
        return _worker_main()
    parser = argparse.ArgumentParser(description="Deterministic Python Quality & Static Safety Gate")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--base", default=None, help="Base git revision for diff scan")
    parser.add_argument("--head", default=None, help="Head git revision for diff scan")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit file/directory paths to scan")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--max-fn-lines", type=int, default=120)
    parser.add_argument("--max-nesting", type=int, default=6)
    parser.add_argument("--max-complexity", type=int, default=25)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--_worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args._worker:
        return _worker_main()

    report = run_python_quality_gate(
        repo=args.repo.resolve(),
        base=args.base,
        head=args.head,
        paths=args.paths,
        decisions_path=args.decisions,
        max_fn_lines=args.max_fn_lines,
        max_nesting=args.max_nesting,
        max_complexity=args.max_complexity,
    )
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.to_markdown())
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
