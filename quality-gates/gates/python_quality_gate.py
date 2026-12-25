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
import json
import sys
import warnings
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from .common import GateReport, is_test_file
from .scan_context import (
    _WARNINGS_LOCK,
    ctx_changed_files as _ctx_git_changed_files,
    ctx_is_git_repo as _ctx_is_git_repo,
    ctx_iter_repo_files as _ctx_iter_repo_files,
    ctx_load_waivers,
    ctx_read_text as _ctx_read_text,
    ctx_rev_parse as _ctx_rev_parse,
)

PY_EXTS = {".py"}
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


# ---------------------------------------------------------------------------
# Optional shared-context (`ctx`) duck-typed cache helpers
# ---------------------------------------------------------------------------

def _rel_posix(fp: Path, repo: Path) -> str:
    try:
        return fp.relative_to(repo).as_posix()
    except ValueError:
        return fp.as_posix()


def _is_python_test_file(rel: str) -> bool:
    if is_test_file(rel):
        return True
    name = Path(rel).name.lower()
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
        return [repo / r for r in changed if (repo / r).is_file() and (repo / r).suffix.lower() in PY_EXTS]

    if paths:
        return _ctx_iter_repo_files(repo, paths=paths, exts=PY_EXTS, ctx=ctx)

    default_roots = [p for p in DEFAULT_PY_ROOTS if (repo / p).exists()]
    if not default_roots:
        return []
    return _ctx_iter_repo_files(repo, paths=default_roots, exts=PY_EXTS, ctx=ctx)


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
    if isinstance(fn, ast.Name):
        if fn.id in sym_aliases:
            return sym_aliases[fn.id]
        return None, fn.id
    if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
        mod = mod_aliases.get(fn.value.id, fn.value.id)
        return mod, fn.attr
    return None, None


def _has_safe_yaml_loader(call: ast.Call) -> bool:
    loader_node: Optional[ast.AST] = None
    for kw in call.keywords:
        if kw.arg == "Loader":
            loader_node = kw.value
            break
    if loader_node is None and len(call.args) >= 2:
        loader_node = call.args[1]
    if isinstance(loader_node, ast.Name) and loader_node.id in SAFE_YAML_LOADERS:
        return True
    if isinstance(loader_node, ast.Attribute) and loader_node.attr in SAFE_YAML_LOADERS:
        return True
    return False


def _has_shell_true(call: ast.Call) -> bool:
    return any(
        kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True
        for kw in call.keywords
    )


def _is_exempt_duplicate_def(node: ast.AST) -> bool:
    for dec in getattr(node, "decorator_list", ()):
        target = dec.func if isinstance(dec, ast.Call) else dec
        if isinstance(target, ast.Name) and target.id in ("overload", "singledispatch"):
            return True
        if isinstance(target, ast.Attribute) and target.attr in OVERLOAD_DECORATOR_ATTRS:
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
        if isinstance(cur, (ast.Yield, ast.YieldFrom)):
            return True
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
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
        if isinstance(st, ast.Try) or (hasattr(ast, "TryStar") and isinstance(st, ast.TryStar)):
            for handler in st.handlers:
                _check_unreachable_statements(handler.body, hits, in_function=child_in_fn)
        if hasattr(ast, "Match") and isinstance(st, ast.Match):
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
                # `elif` is represented as `orelse=[ast.If(...)]`; keep same depth for the `elif` chain.
                if isinstance(st, ast.If) and len(orelse) == 1 and isinstance(orelse[0], ast.If):
                    best = max(best, _measure_nesting_stmts(orelse, depth))
                else:
                    best = max(best, _measure_nesting_stmts(orelse, sub_depth))
            finalbody = getattr(st, "finalbody", None)
            if isinstance(finalbody, list) and finalbody:
                best = max(best, _measure_nesting_stmts(finalbody, sub_depth))
            if isinstance(st, ast.Try) or (hasattr(ast, "TryStar") and isinstance(st, ast.TryStar)):
                for handler in st.handlers:
                    best = max(best, _measure_nesting_stmts(handler.body, sub_depth))
            if hasattr(ast, "Match") and isinstance(st, ast.Match):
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
            if isinstance(st, ast.Try) or (hasattr(ast, "TryStar") and isinstance(st, ast.TryStar)):
                for h in st.handlers:
                    out.extend(_iter_functions_with_qualname(h.body, prefix))
            if hasattr(ast, "Match") and isinstance(st, ast.Match):
                for c in st.cases:
                    out.extend(_iter_functions_with_qualname(c.body, prefix))
    return out


# ---------------------------------------------------------------------------
# Per-check evaluators (PY-1 .. PY-5)
# ---------------------------------------------------------------------------

def _eval_py1_syntax(
    repo: Path,
    py_files: Sequence[Path],
    report: GateReport,
    ctx: object,
) -> List[Tuple[Path, str, ast.Module]]:
    hits = 0
    parsed: List[Tuple[Path, str, ast.Module]] = []
    ctx_parse_fn = getattr(ctx, "python_ast_and_warnings", None) if ctx is not None else None

    for fp in py_files:
        rel = _rel_posix(fp, repo)
        tree: Optional[ast.Module] = None
        exc: Optional[SyntaxError] = None
        caught: List[Tuple[int, str]] = []

        if callable(ctx_parse_fn):
            tree, exc, caught = ctx_parse_fn(fp, compile_code=True)
        else:
            src = _ctx_read_text(fp, ctx)
            with _WARNINGS_LOCK:
                try:
                    with warnings.catch_warnings(record=True) as w_parse:
                        warnings.simplefilter("always", SyntaxWarning)
                        tree = ast.parse(src, filename=rel)
                    for w in w_parse:
                        if issubclass(w.category, SyntaxWarning) and w.filename == rel:
                            caught.append((w.lineno or 1, str(w.message)))
                    with warnings.catch_warnings(record=True) as w_comp:
                        warnings.simplefilter("always", SyntaxWarning)
                        compile(tree, rel, "exec")
                    for w in w_comp:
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

    report.add_check(
        "PY-1",
        "Python syntax validity and Python 3.12 SyntaxWarning checks",
        "SKIP" if not py_files else ("PASS" if hits == 0 else "FAIL"),
        f"Checked {len(py_files)} Python file(s); {hits} syntax error/warning(s)",
    )
    return parsed


def _inspect_call_node(
    call: ast.Call,
    rel: str,
    mod_aliases: Dict[str, str],
    sym_aliases: Dict[str, Tuple[str, str]],
    report: GateReport,
) -> Tuple[int, int]:
    """Check one AST Call for PY-2 unsafe sinks and PY-4 debug breakpoints. Returns `(py2_inc, py4_inc)`."""
    mod, sym = _resolve_call_target(call, mod_aliases, sym_aliases)
    py2_inc = 0
    py4_inc = 0

    if (mod in (None, "builtins")) and sym in ("eval", "exec"):
        py2_inc += 1
        report.add_finding(
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            f"Unsafe dynamic code execution sink `{sym}(...)`.",
            "Replace `eval`/`exec` with `ast.literal_eval`, explicit dispatch tables, or structured data parsing.",
        )
    elif mod == "os" and sym in ("system", "popen"):
        py2_inc += 1
        report.add_finding(
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            f"Unsafe shell execution sink `os.{sym}(...)`.",
            "Use `subprocess.run([...], shell=False)` with an explicit argument list.",
        )
    elif mod == "subprocess" and sym is not None and _has_shell_true(call):
        py2_inc += 1
        report.add_finding(
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            f"Unsafe `subprocess.{sym}(..., shell=True)` invocation.",
            "Pass an argument array with `shell=False` to prevent shell injection.",
        )
    elif mod == "pickle" and sym in ("load", "loads"):
        py2_inc += 1
        report.add_finding(
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            f"Unsafe deserialization sink `pickle.{sym}(...)` allows arbitrary code execution on untrusted input.",
            "Use JSON or another data-only serialization format instead of `pickle`.",
        )
    elif mod == "yaml" and sym == "load" and not _has_safe_yaml_loader(call):
        py2_inc += 1
        report.add_finding(
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            "Unsafe `yaml.load(...)` without `Loader=yaml.SafeLoader` (or `CSafeLoader`).",
            "Use `yaml.safe_load(...)` or pass `Loader=yaml.SafeLoader`.",
        )
    elif mod == "tempfile" and sym == "mktemp":
        py2_inc += 1
        report.add_finding(
            "PY-2",
            "CRITICAL",
            f"{rel}:{call.lineno}",
            "Insecure temporary file creation `tempfile.mktemp(...)` (TOCTOU race vulnerability).",
            "Use `tempfile.NamedTemporaryFile` or `tempfile.mkstemp` instead.",
        )

    if (mod in (None, "builtins") and sym == "breakpoint") or (mod in ("pdb", "ipdb", "pudb") and sym == "set_trace"):
        call_label = f"{mod}.{sym}" if mod else str(sym)
        py4_inc += 1
        report.add_finding(
            "PY-4",
            "HIGH",
            f"{rel}:{call.lineno}",
            f"Leftover interactive debugger breakpoint `{call_label}()`.",
            "Remove the debugger breakpoint before committing.",
        )

    return py2_inc, py4_inc


def _check_dict_duplicate_keys(node: ast.Dict, rel: str, report: GateReport) -> int:
    hits = 0
    seen_keys: Set[Tuple[type, object]] = set()
    for k in node.keys:
        if isinstance(k, ast.Constant):
            key_sig = (type(k.value), k.value)
            if key_sig in seen_keys:
                hits += 1
                report.add_finding(
                    "PY-3",
                    "HIGH",
                    f"{rel}:{getattr(k, 'lineno', node.lineno)}",
                    f"Duplicate constant key {k.value!r} in dictionary literal.",
                    "Remove or merge the duplicate dictionary key.",
                )
            else:
                seen_keys.add(key_sig)
    return hits


def _check_mutable_defaults(node: ast.AST, rel: str, report: GateReport) -> int:
    hits = 0
    args = node.args  # type: ignore[attr-defined]
    defaults = list(args.defaults) + [d for d in args.kw_defaults if d is not None]
    for d in defaults:
        is_mutable = isinstance(d, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)) or (
            isinstance(d, ast.Call) and isinstance(d.func, ast.Name) and d.func.id in MUTABLE_DEFAULT_CALLS
        )
        if is_mutable:
            hits += 1
            report.add_finding(
                "PY-3",
                "HIGH",
                f"{rel}:{getattr(d, 'lineno', node.lineno)}",  # type: ignore[attr-defined]
                f"Mutable default argument in function `{node.name}` is shared across calls.",  # type: ignore[attr-defined]
                "Default the parameter to `None` and initialize the mutable container inside the function body.",
            )
    return hits


def _eval_py2_py3_py4_file(
    fp: Path,
    rel: str,
    tree: ast.Module,
    report: GateReport,
    ctx: object,
) -> Tuple[int, int, int]:
    """Run PY-2, PY-3, and PY-4 on a single parsed module using one AST walk."""
    py2_hits = 0
    py3_hits = 0
    py4_hits = 0

    dup_defs: List[Tuple[int, str, int]] = []
    _check_duplicate_defs(tree.body, "", dup_defs)
    for ln, qual, prev_ln in dup_defs:
        py3_hits += 1
        report.add_finding(
            "PY-3",
            "HIGH",
            f"{rel}:{ln}",
            f"Duplicate definition `{qual}` shadows earlier definition at line {prev_ln} in the same scope.",
            "Rename or remove the shadowed definition (or decorate typed overloads with `@overload`).",
        )

    unreach_hits: List[Tuple[int, str]] = []
    _check_unreachable_statements(tree.body, unreach_hits)
    for ln, term in unreach_hits:
        py3_hits += 1
        report.add_finding(
            "PY-3",
            "HIGH",
            f"{rel}:{ln}",
            f"Unreachable statement immediately following unconditional `{term}`.",
            "Remove dead code or fix the preceding control-flow branch.",
        )

    mod_aliases: Dict[str, str] = {}
    sym_aliases: Dict[str, Tuple[str, str]] = {}
    calls: List[ast.Call] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    mod_aliases[alias.asname] = alias.name
                else:
                    top = alias.name.split(".")[0]
                    mod_aliases[top] = top
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                for alias in node.names:
                    if alias.name != "*":
                        sym_aliases[alias.asname or alias.name] = (node.module, alias.name)
            elif node.level > 0:
                for missing_target in _resolve_relative_import(fp, node, ctx):
                    py4_hits += 1
                    report.add_finding(
                        "PY-4",
                        "HIGH",
                        f"{rel}:{node.lineno}",
                        f"Broken relative import `{missing_target}`: target module does not exist relative to `{rel}`.",
                        "Fix the relative import path or ensure the target module/package exists.",
                    )
        elif isinstance(node, ast.Call):
            calls.append(node)
        elif isinstance(node, ast.Assert) and isinstance(node.test, ast.Tuple) and len(node.test.elts) > 0:
            py3_hits += 1
            report.add_finding(
                "PY-3",
                "HIGH",
                f"{rel}:{node.lineno}",
                "`assert (...)` tests a non-empty tuple, which is always truthy in Python.",
                "Remove the outer parentheses: write `assert cond, \"message\"` instead of `assert (cond, \"message\")`.",
            )
        elif isinstance(node, ast.Dict):
            py3_hits += _check_dict_duplicate_keys(node, rel, report)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            py3_hits += _check_mutable_defaults(node, rel, report)
        elif isinstance(node, ast.ExceptHandler) and node.type is None:
            py3_hits += 1
            report.add_finding(
                "PY-3",
                "HIGH",
                f"{rel}:{node.lineno}",
                "Bare `except:` catches `KeyboardInterrupt` and `SystemExit`, masking control-flow exceptions.",
                "Catch a specific exception type (or `except Exception:`).",
            )

    for call in calls:
        p2, p4 = _inspect_call_node(call, rel, mod_aliases, sym_aliases, report)
        py2_hits += p2
        py4_hits += p4

    return py2_hits, py3_hits, py4_hits


def _eval_py5_metrics(
    parsed_files: Sequence[Tuple[Path, str, ast.Module]],
    max_fn_lines: int,
    max_nesting: int,
    max_complexity: int,
    report: GateReport,
) -> None:
    med = 0
    funcs_checked = 0
    for _fp, rel, tree in parsed_files:
        if _is_python_test_file(rel):
            continue
        for qual, fn_node in _iter_functions_with_qualname(tree.body):
            funcs_checked += 1
            ln = getattr(fn_node, "lineno", 1)
            end_ln = getattr(fn_node, "end_lineno", ln) or ln
            span = end_ln - ln + 1
            nesting = _measure_nesting(fn_node)
            complexity = _measure_complexity(fn_node)
            if span > max_fn_lines:
                med += 1
                report.add_finding(
                    "PY-5",
                    "MEDIUM",
                    f"{rel}:{ln}",
                    f"Function `{qual}` is {span} lines long (threshold: {max_fn_lines}).",
                    "Decompose long functions into focused helper functions.",
                )
            if nesting > max_nesting:
                med += 1
                report.add_finding(
                    "PY-5",
                    "MEDIUM",
                    f"{rel}:{ln}",
                    f"Function `{qual}` has nesting depth {nesting} (threshold: {max_nesting}).",
                    "Use guard clauses / early returns or extract nested loops into helpers.",
                )
            if complexity > max_complexity:
                med += 1
                report.add_finding(
                    "PY-5",
                    "MEDIUM",
                    f"{rel}:{ln}",
                    f"Function `{qual}` has cyclomatic complexity {complexity} (threshold: {max_complexity}).",
                    "Simplify branching via lookup tables or cohesive helper functions.",
                )

    report.add_check(
        "PY-5",
        f"Python function size (<= {max_fn_lines}L), nesting (<= {max_nesting}), and complexity (<= {max_complexity})",
        "SKIP" if funcs_checked == 0 else "PASS",
        f"Checked {funcs_checked} non-test function(s); medium={med}",
    )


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

    parsed_files = _eval_py1_syntax(repo, py_files, report, ctx)

    py2_hits = 0
    py3_hits = 0
    py4_hits = 0
    for fp, rel, tree in parsed_files:
        p2, p3, p4 = _eval_py2_py3_py4_file(fp, rel, tree, report, ctx)
        py2_hits += p2
        py3_hits += p3
        py4_hits += p4

    report.add_check(
        "PY-2",
        "No unsafe execution or deserialization sinks (AST-verified)",
        "SKIP" if not parsed_files else ("PASS" if py2_hits == 0 else "FAIL"),
        f"Checked {len(parsed_files)} parsed Python file(s); {py2_hits} unsafe sink(s)",
    )
    report.add_check(
        "PY-3",
        "No high-confidence AST bug patterns (tuple assert, duplicate keys/defs, mutable defaults, bare except, unreachable code)",
        "SKIP" if not parsed_files else ("PASS" if py3_hits == 0 else "FAIL"),
        f"Checked {len(parsed_files)} parsed Python file(s); {py3_hits} bug pattern(s)",
    )
    report.add_check(
        "PY-4",
        "No leftover debug breakpoints or broken relative imports",
        "SKIP" if not parsed_files else ("PASS" if py4_hits == 0 else "FAIL"),
        f"Checked {len(parsed_files)} parsed Python file(s); {py4_hits} issue(s)",
    )
    _eval_py5_metrics(parsed_files, max_fn_lines, max_nesting, max_complexity, report)

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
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
    args = parser.parse_args(argv)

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
