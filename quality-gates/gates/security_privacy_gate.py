"""Deterministic Security & Privacy Gate (SP-1 .. SP-8) for the Unreal Engine 5 project."""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .common import (
    CPP_EXTS,
    GateReport,
    WORKFLOW_PYTHON_REQUIRED_PATHS,
    extract_workflow_python_heredocs,
    is_test_file,
    py_collect_scope_decls as _collect_scope_decls,
    py_is_class_scope as _is_class_scope,
    py_scope_bind_mod as _scope_bind_mod,
    py_scope_bind_sym as _scope_bind_sym,
    py_scope_owned_names as _scope_owned_names,
    py_target_scope_for_binding as _target_scope_for_binding,
)
from .scan_context import ScanContext

# High-confidence secret patterns (matched values are ALWAYS redacted to first 4 chars)
SECRET_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"), "private key block"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key ID"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b"), "GitHub token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "GitHub fine-grained PAT"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "API secret key"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b"), "Google API key"),
    (re.compile(r"\bxox[baprs]-[0-9A-Za-z\-]{10,}\b"), "Slack token"),
    (
        re.compile(
            r"""(?i)\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|password|passwd|client[_-]?secret)\s*[:=]\s*["']([^"'\s]{12,})["']"""
        ),
        "hardcoded secret literal",
    ),
]


def _build_prefilter(patterns: Sequence[re.Pattern[str]]) -> re.Pattern[str]:
    parts: List[str] = []
    for pat in patterns:
        raw = pat.pattern
        if raw.startswith("(?i)"):
            parts.append(f"(?i:{raw[4:]})")
        elif pat.flags & re.IGNORECASE:
            parts.append(f"(?i:{raw})")
        else:
            parts.append(f"(?:{raw})")
    return re.compile("|".join(parts))


_SP1_CASE_LITERALS = (
    "PRIVATE KEY-----",
    "AKIA",
    "ghp_",
    "gho_",
    "ghu_",
    "ghs_",
    "ghr_",
    "github_pat_",
    "sk-",
    "AIza",
    "xox",
)
_SP1_KV_LOWER_LITERALS = (
    "api_key",
    "api-key",
    "apikey",
    "secret_key",
    "secret-key",
    "secretkey",
    "access_token",
    "access-token",
    "accesstoken",
    "auth_token",
    "auth-token",
    "authtoken",
    "password",
    "passwd",
    "client_secret",
    "client-secret",
    "clientsecret",
)
_SP1_KV_BYTES_LITERALS = tuple(tok.encode("ascii") for tok in _SP1_KV_LOWER_LITERALS)
_DUMMY_SECRET_RE = re.compile(r"(?:example|dummy|placeholder|changeme|your[_-].+|xxx+|000+)", re.IGNORECASE)
_GENERIC_USER_PATH_RE = re.compile(r"[/\\](?:example|user|username|name|alice|bob|player)(?:[/\\]|$)", re.IGNORECASE)


def _has_secret_candidate(text: str) -> bool:
    for tok in _SP1_CASE_LITERALS:
        if tok in text:
            return True
    low = text.lower()
    for tok in _SP1_KV_LOWER_LITERALS:
        if tok in low:
            return True
    return False


def _sp1_triggered_indices(raw: bytes) -> List[int]:
    """Return exact indices into `SECRET_PATTERNS` whose lossless ASCII byte triggers match `raw`."""
    triggered: List[int] = []
    if b"PRIVATE KEY-----" in raw:
        triggered.append(0)
    if b"AKIA" in raw:
        triggered.append(1)
    if b"ghp_" in raw or b"gho_" in raw or b"ghu_" in raw or b"ghs_" in raw or b"ghr_" in raw:
        triggered.append(2)
    if b"github_pat_" in raw:
        triggered.append(3)
    if b"sk-" in raw:
        triggered.append(4)
    if b"AIza" in raw:
        triggered.append(5)
    if b"xox" in raw:
        triggered.append(6)
    if (b"=" in raw or b":" in raw) and (b'"' in raw or b"'" in raw):
        low = raw.lower()
        if b"api" in low or b"secret" in low or b"token" in low or b"passw" in low:
            for tok in _SP1_KV_BYTES_LITERALS:
                if tok in low:
                    triggered.append(7)
                    break
    return triggered

# Local user path / PII patterns (skip angle-bracket placeholders like C:\Users\<name>)
LOCAL_PATH_RE = re.compile(
    r"""(?:[A-Za-z]:\\{1,2}Users\\{1,2}(?![<\[])[^\s\\"'`<>]+|/(?:Users|home)/(?![<\[])[^\s/"'`<>]+)"""
)
PII_CODE_RE = re.compile(
    r"\bFPlatformProcess::(?:UserName|ComputerName|UserDir|UserHomeDir|UserSettingsDir)\s*\("
    r"|\bFPlatformMisc::(?:GetLoginId|GetDeviceId|GetUniqueAdvertisingId|GetMacAddress\w*|GetOperatingSystemId|GetEpicAccountId|GetHashedMacAddressString)\s*\("
    r"|\bFApp::GetSessionOwner\s*\("
)

# Unsafe deserialization, memory-unsafe C APIs, and command/shell injection sinks in C++
UNSAFE_CPP_PATTERNS: List[Tuple[re.Pattern[str], str, str]] = [
    (
        re.compile(r"\bFObjectAndNameAsStringProxyArchive\s*\w*\s*[({]\s*[\w.*]+\s*,\s*true\b"),
        "CRITICAL",
        "archive that loads arbitrary objects by path from serialized data (bLoadIfFindFails=true)",
    ),
    (re.compile(r"(?<![\w.>:])(?:system|popen|_popen|_wsystem)\s*\("), "HIGH", "shell command execution via C runtime"),
    (re.compile(r"\bShellExecute(?:A|W|Ex|ExA|ExW)?\s*\("), "HIGH", "shell command execution via ShellExecute"),
    (re.compile(r"(?<![\w.>:])(?:strcpy|strcat|sprintf|vsprintf|gets|wcscpy|wcscat)\s*\("), "HIGH", "memory-unsafe C string API"),
]
# Checked on raw lines (string literals matter): shell interpreters launched through UE process APIs,
# and console commands built from non-literal input.
UNSAFE_CPP_RAW_PATTERNS: List[Tuple[re.Pattern[str], str, str]] = [
    (
        re.compile(r"""\bFPlatformProcess::(?:CreateProc|ExecProcess|LaunchURL)\s*\(\s*TEXT\s*\(\s*"(?:cmd(?:\.exe)?|powershell(?:\.exe)?|pwsh|bash|sh)\b""", re.IGNORECASE),
        "HIGH",
        "shell interpreter launched via FPlatformProcess",
    ),
    (
        re.compile(r"""\b(?:GEngine\s*->\s*Exec|ConsoleCommand|ExecuteConsoleCommand)\s*\((?![^)]*TEXT\s*\(\s*")"""),
        "HIGH",
        "console command executed from non-literal input",
    ),
]

UNSAFE_SHELL_PATTERNS: List[Tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"(?:^|[;&|]\s*)eval\s+"), "CRITICAL", "shell eval execution"),
    (re.compile(r"\b(?:Invoke-Expression|iex)\s+"), "CRITICAL", "PowerShell dynamic code execution"),
    (re.compile(r"\b(?:curl|wget|Invoke-WebRequest|iwr)\b[^|\n]*\|\s*(?:ba)?sh\b"), "CRITICAL", "piping remote content to shell"),
]

_UNSAFE_CPP_PREFILTER_RE = _build_prefilter([p for p, _, _ in UNSAFE_CPP_PATTERNS])
_UNSAFE_CPP_RAW_PREFILTER_RE = _build_prefilter([p for p, _, _ in UNSAFE_CPP_RAW_PATTERNS])
_UNSAFE_SHELL_PREFILTER_RE = re.compile(
    r"(?:(?:^|[;&|]\s*)eval\s+|\b(?:Invoke-Expression|iex)\s+|\b(?:curl|wget|Invoke-WebRequest|iwr)\b[^|\n]*\|\s*(?:ba)?sh\b)",
    re.MULTILINE,
)

# Python AST sink detection constants (SP-3)
_PY_DIRECT_SINK_RE = re.compile(r"\b(?:eval|exec|popen|getoutput|getstatusoutput)\b")
_PY_MOD_LOAD_RE = re.compile(r"\b(?:pickle|cPickle|_pickle|yaml)\b")
_PY_OS_IMPORT_RE = re.compile(r"\bos\b")
_PY_OS_SYSTEM_RE = re.compile(r"\bsystem\b")
_PY_SUBPROC_SHELL_RE = re.compile(r"\bshell\s*=")


def _has_py_sink_bytes(raw: bytes) -> bool:
    """Lossless byte-level prefilter before decoding/regex-scanning Python files for SP-3 sinks."""
    if (
        b"eval" in raw
        or b"exec" in raw
        or b"popen" in raw
        or b"getoutput" in raw
        or b"getstatusoutput" in raw
    ):
        return True
    if b"load" in raw and (b"pickle" in raw or b"Pickle" in raw or b"yaml" in raw):
        return True
    if b"subprocess" in raw and b"shell" in raw:
        return True
    if b"system" in raw and b"os" in raw:
        return True
    return False


def _needs_python_ast_sink_scan(raw: str) -> bool:
    if (
        ("eval" in raw or "exec" in raw or "popen" in raw or "getoutput" in raw or "getstatusoutput" in raw)
        and _PY_DIRECT_SINK_RE.search(raw)
    ):
        return True
    if "load" in raw and ("pickle" in raw or "Pickle" in raw or "yaml" in raw) and _PY_MOD_LOAD_RE.search(raw):
        return True
    if "subprocess" in raw and "shell" in raw and _PY_SUBPROC_SHELL_RE.search(raw):
        return True
    if "system" in raw and "os" in raw and _PY_OS_SYSTEM_RE.search(raw) and _PY_OS_IMPORT_RE.search(raw):
        return True
    return False
_SAFE_YAML_LOADERS = frozenset({"SafeLoader", "CSafeLoader", "BaseLoader", "CBaseLoader"})
_PY_DIRECT_SINKS: Dict[str, Tuple[str, str]] = {
    "eval": ("CRITICAL", "Python dynamic code evaluation via eval()"),
    "exec": ("CRITICAL", "Python dynamic code execution via exec()"),
    "builtins.eval": ("CRITICAL", "Python dynamic code evaluation via builtins.eval()"),
    "builtins.exec": ("CRITICAL", "Python dynamic code execution via builtins.exec()"),
    "os.system": ("HIGH", "shell command execution via os.system()"),
    "os.popen": ("HIGH", "shell command execution via os.popen()"),
    "pickle.load": ("HIGH", "unsafe deserialization via pickle.load()"),
    "pickle.loads": ("HIGH", "unsafe deserialization via pickle.loads()"),
    "cPickle.load": ("HIGH", "unsafe deserialization via cPickle.load()"),
    "cPickle.loads": ("HIGH", "unsafe deserialization via cPickle.loads()"),
    "_pickle.load": ("HIGH", "unsafe deserialization via _pickle.load()"),
    "_pickle.loads": ("HIGH", "unsafe deserialization via _pickle.loads()"),
    "subprocess.getoutput": ("HIGH", "shell command execution via subprocess.getoutput()"),
    "subprocess.getstatusoutput": ("HIGH", "shell command execution via subprocess.getstatusoutput()"),
}

# Shipping-target settings and definitions that re-enable logging, checks, cheats, or the console.
SHIPPING_DEBUG_RE = re.compile(
    r"\b(?:bUseLoggingInShipping|bUseChecksInShipping|bBuildDeveloperTools|bWithPerfCounters|bAllowGeneratedIniWhenCooked)\s*=\s*true\b"
    r"|\b(?:ALLOW_CONSOLE_IN_SHIPPING|UE_WITH_CHEAT_MANAGER|WITH_CHEATS|ALLOW_DEBUG_FILES|UE_ALLOW_EXEC_COMMANDS_IN_SHIPPING)\s*=\s*1\b"
)

TEXT_SCAN_EXTS = {
    ".md", ".cs", ".json", ".xml", ".ini", ".uproject", ".uplugin",
    ".sh", ".ps1", ".bat", ".cmd", ".py", ".js", ".ts", ".yml", ".yaml",
    ".txt", ".cfg", ".usf", ".ush", ".hlsl",
} | CPP_EXTS


def _redact(secret: str) -> str:
    prefix = secret[:4] if len(secret) >= 4 else secret
    return f"{prefix}****"


def _resolve_sp_call_targets(node: ast.Call, scope: List[object], module_scope: List[object]) -> List[str]:
    """Resolve all candidate dotted sink targets for `node` using Python lexical scoping (LEGB + global/nonlocal)."""
    fn = node.func
    if isinstance(fn, ast.Name):
        fn_id = fn.id
        targets: List[str] = []
        if fn_id in ("eval", "exec"):
            targets.append(fn_id)
        cur: Optional[List[object]] = scope
        while cur is not None:
            g_names = cur[3]
            if g_names and fn_id in g_names:  # type: ignore[operator]
                cur = module_scope
            found_here = False
            syms = cur[2]
            if syms is not None and fn_id in syms:  # type: ignore[operator]
                found_here = True
                for t in syms[fn_id]:  # type: ignore[index]
                    if t not in targets:
                        targets.append(t)
            mods = cur[1]
            if mods is not None and fn_id in mods:  # type: ignore[operator]
                found_here = True
            if _is_class_scope(cur):
                # CPython compiles reads of a class-locally bound name to LOAD_NAME (class locals
                # then module globals, bypassing enclosing function shadows). Non-local names use
                # LOAD_CLASSDEREF and walk enclosing function scopes normally.
                if fn_id in _scope_owned_names(cur):
                    cur = module_scope if cur is not module_scope else None
                    continue
                cur = cur[0]  # type: ignore[assignment]
                continue
            if found_here:
                break
            cur = cur[0]  # type: ignore[assignment]
        return targets

    if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
        val_id = fn.value.id
        attr = fn.attr
        out: List[str] = []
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
                    cand = f"{m}.{attr}"
                    if cand not in out:
                        out.append(cand)
            syms = cur[2]
            if syms is not None and val_id in syms:  # type: ignore[operator]
                # Union re-exported module candidates (e.g. `from shutil import os [as o]; o.system(...)`)
                # with any same-scope module aliases and the literal alias name.
                found_here = True
                for sym_target in syms[val_id]:  # type: ignore[index]
                    orig_sym = sym_target.rsplit(".", 1)[-1]
                    cand = f"{orig_sym}.{attr}"
                    if cand not in out:
                        out.append(cand)
                lit = f"{val_id}.{attr}"
                if lit not in out:
                    out.append(lit)
            if _is_class_scope(cur):
                if found_here:
                    matched = True
                # Per CPython LOAD_NAME vs LOAD_CLASSDEREF: a name bound anywhere in the class body
                # (including later assignment/import/del) resolves earlier reads against module globals,
                # bypassing enclosing function bindings; otherwise fall through to enclosing functions.
                if val_id in _scope_owned_names(cur):
                    cur = module_scope if cur is not module_scope else None
                    continue
                cur = cur[0]  # type: ignore[assignment]
                continue
            if found_here:
                matched = True
                break
            cur = cur[0]  # type: ignore[assignment]
        return out if matched else [f"{val_id}.{attr}"]

    return []


def _collect_scoped_py_calls(tree: ast.AST) -> Tuple[List[Tuple[ast.Call, List[object]]], List[object]]:
    """Walk Python AST with exact lexical scopes, recording imports per scope and `(Call, scope)` pairs."""
    # Scope layout: [parent_scope, mod_aliases, sym_aliases, global_names, nonlocal_names, raw_info_or_class_tag, cached_owned_names]
    module_scope: List[object] = [None, None, None, None, None, None, None]
    calls: List[Tuple[ast.Call, List[object]]] = []

    def _walk_expr(expr: ast.AST, scope: List[object], enclosing_fn_scope: List[object]) -> None:
        stack: List[ast.AST] = [expr]
        pop = stack.pop
        append = stack.append
        extend = stack.extend
        iter_children = ast.iter_child_nodes
        while stack:
            cur = pop()
            if isinstance(cur, (ast.Name, ast.Constant)):
                continue
            if isinstance(cur, ast.Call):
                calls.append((cur, scope))
                append(cur.func)
                if cur.args:
                    extend(cur.args)
                for kw in cur.keywords:
                    append(kw.value)
                continue
            if isinstance(cur, ast.Lambda):
                # Lambda defaults evaluate in the enclosing scope; body skips ClassDef scopes per Python LEGB.
                largs = cur.args
                if largs.defaults:
                    extend(largs.defaults)
                for d in largs.kw_defaults:
                    if d is not None:
                        append(d)
                if scope is enclosing_fn_scope:
                    append(cur.body)
                else:
                    _walk_expr(cur.body, enclosing_fn_scope, enclosing_fn_scope)
                continue
            if isinstance(cur, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
                # Only outermost generator's `iter` evaluates in the enclosing (class) scope;
                # elt/key/value, filters, targets, and subsequent generators skip ClassDef scopes.
                gens = cur.generators
                if scope is enclosing_fn_scope:
                    extend(iter_children(cur))
                else:
                    if gens:
                        append(gens[0].iter)
                        _walk_expr(gens[0].target, enclosing_fn_scope, enclosing_fn_scope)
                        for cond in gens[0].ifs:
                            _walk_expr(cond, enclosing_fn_scope, enclosing_fn_scope)
                        for g in gens[1:]:
                            _walk_expr(g.target, enclosing_fn_scope, enclosing_fn_scope)
                            _walk_expr(g.iter, enclosing_fn_scope, enclosing_fn_scope)
                            for cond in g.ifs:
                                _walk_expr(cond, enclosing_fn_scope, enclosing_fn_scope)
                    if isinstance(cur, ast.DictComp):
                        _walk_expr(cur.key, enclosing_fn_scope, enclosing_fn_scope)
                        _walk_expr(cur.value, enclosing_fn_scope, enclosing_fn_scope)
                    else:
                        _walk_expr(cur.elt, enclosing_fn_scope, enclosing_fn_scope)
                continue
            extend(iter_children(cur))

    def _walk_fn_args(args: ast.arguments, scope: List[object], enclosing_fn_scope: List[object]) -> None:
        for d in args.defaults:
            _walk_expr(d, scope, enclosing_fn_scope)
        for d in args.kw_defaults:
            if d is not None:
                _walk_expr(d, scope, enclosing_fn_scope)
        for arg_list in (args.posonlyargs, args.args, args.kwonlyargs):
            for a in arg_list:
                if a.annotation is not None:
                    _walk_expr(a.annotation, scope, enclosing_fn_scope)
        if args.vararg is not None and args.vararg.annotation is not None:
            _walk_expr(args.vararg.annotation, scope, enclosing_fn_scope)
        if args.kwarg is not None and args.kwarg.annotation is not None:
            _walk_expr(args.kwarg.annotation, scope, enclosing_fn_scope)

    def _walk_stmts(stmts: Sequence[ast.stmt], cur_scope: List[object], enclosing_fn_scope: List[object]) -> None:
        for st in stmts:
            if isinstance(st, ast.Import):
                for alias in st.names:
                    if alias.asname:
                        target_scope = _target_scope_for_binding(alias.asname, cur_scope, module_scope)
                        _scope_bind_mod(target_scope, alias.asname, alias.name)
                    else:
                        top = alias.name.split(".")[0]
                        target_scope = _target_scope_for_binding(top, cur_scope, module_scope)
                        _scope_bind_mod(target_scope, top, top)
            elif isinstance(st, ast.ImportFrom):
                if st.level == 0 and st.module:
                    for alias in st.names:
                        if alias.name != "*":
                            bound_name = alias.asname or alias.name
                            target_scope = _target_scope_for_binding(bound_name, cur_scope, module_scope)
                            _scope_bind_sym(target_scope, bound_name, f"{st.module}.{alias.name}")
            elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in st.decorator_list:
                    _walk_expr(dec, cur_scope, enclosing_fn_scope)
                _walk_fn_args(st.args, cur_scope, enclosing_fn_scope)
                if st.returns is not None:
                    _walk_expr(st.returns, cur_scope, enclosing_fn_scope)
                for tp in getattr(st, "type_params", ()):
                    _walk_expr(tp, cur_scope, enclosing_fn_scope)
                fn_g, fn_nl = _collect_scope_decls(st.body)
                fn_scope: List[object] = [
                    enclosing_fn_scope,
                    None,
                    None,
                    fn_g or None,
                    fn_nl or None,
                    (st.body, st.args),
                    None,
                ]
                _walk_stmts(st.body, fn_scope, fn_scope)
            elif isinstance(st, ast.ClassDef):
                for dec in st.decorator_list:
                    _walk_expr(dec, cur_scope, enclosing_fn_scope)
                for base_expr in st.bases:
                    _walk_expr(base_expr, cur_scope, enclosing_fn_scope)
                for kw in st.keywords:
                    _walk_expr(kw.value, cur_scope, enclosing_fn_scope)
                for tp in getattr(st, "type_params", ()):
                    _walk_expr(tp, cur_scope, enclosing_fn_scope)
                cls_g, cls_nl = _collect_scope_decls(st.body)
                # Nested classes in Python do NOT inherit an outer class's body scope; chain to enclosing_fn_scope.
                cls_scope: List[object] = [
                    enclosing_fn_scope,
                    None,
                    None,
                    cls_g or None,
                    cls_nl or None,
                    ("class", st.body, None),
                    None,
                ]
                _walk_stmts(st.body, cls_scope, enclosing_fn_scope)
            elif isinstance(st, (ast.If, ast.While, ast.For, ast.AsyncFor)):
                for field in ("test", "target", "iter"):
                    sub_expr = getattr(st, field, None)
                    if sub_expr is not None:
                        _walk_expr(sub_expr, cur_scope, enclosing_fn_scope)
                _walk_stmts(st.body, cur_scope, enclosing_fn_scope)
                if st.orelse:
                    _walk_stmts(st.orelse, cur_scope, enclosing_fn_scope)
            elif isinstance(st, (ast.With, ast.AsyncWith)):
                for item in st.items:
                    _walk_expr(item.context_expr, cur_scope, enclosing_fn_scope)
                    if item.optional_vars is not None:
                        _walk_expr(item.optional_vars, cur_scope, enclosing_fn_scope)
                _walk_stmts(st.body, cur_scope, enclosing_fn_scope)
            elif isinstance(st, ast.Try) or (hasattr(ast, "TryStar") and isinstance(st, getattr(ast, "TryStar"))):
                _walk_stmts(st.body, cur_scope, enclosing_fn_scope)
                for handler in st.handlers:
                    if handler.type is not None:
                        _walk_expr(handler.type, cur_scope, enclosing_fn_scope)
                    _walk_stmts(handler.body, cur_scope, enclosing_fn_scope)
                if st.orelse:
                    _walk_stmts(st.orelse, cur_scope, enclosing_fn_scope)
                if st.finalbody:
                    _walk_stmts(st.finalbody, cur_scope, enclosing_fn_scope)
            elif hasattr(ast, "Match") and isinstance(st, getattr(ast, "Match")):
                _walk_expr(st.subject, cur_scope, enclosing_fn_scope)  # type: ignore[attr-defined]
                for case in st.cases:  # type: ignore[attr-defined]
                    _walk_expr(case.pattern, cur_scope, enclosing_fn_scope)
                    if case.guard is not None:
                        _walk_expr(case.guard, cur_scope, enclosing_fn_scope)
                    _walk_stmts(case.body, cur_scope, enclosing_fn_scope)
            else:
                for child in ast.iter_child_nodes(st):
                    _walk_expr(child, cur_scope, enclosing_fn_scope)

    if isinstance(tree, ast.Module):
        _walk_stmts(tree.body, module_scope, module_scope)
    else:
        _walk_expr(tree, module_scope, module_scope)

    return calls, module_scope


def _find_unsafe_python_sinks(tree: ast.AST) -> List[Tuple[int, str, str]]:
    """Inspect a Python AST for unsafe execution, shell, and deserialization sinks with lexical scoping."""
    scoped_calls, module_scope = _collect_scoped_py_calls(tree)

    hits: List[Tuple[int, int, str, str]] = []
    for node, scope in scoped_calls:
        targets = _resolve_sp_call_targets(node, scope, module_scope)
        if not targets:
            continue

        lineno = getattr(node, "lineno", 1)
        col = getattr(node, "col_offset", 0)
        matched_hit: Optional[Tuple[str, str]] = None

        for target in targets:
            direct = _PY_DIRECT_SINKS.get(target)
            if direct is not None:
                matched_hit = direct
                break

            if target.startswith("subprocess."):
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and bool(kw.value.value):
                        matched_hit = ("HIGH", f"shell command execution via `{target}(..., shell=True)`")
                        break
                if matched_hit is not None:
                    break
                continue

            if target == "yaml.load":
                loader_node: Optional[ast.AST] = None
                for kw in node.keywords:
                    if kw.arg == "Loader":
                        loader_node = kw.value
                        break
                if loader_node is None and len(node.args) >= 2:
                    loader_node = node.args[1]
                loader_name: Optional[str] = None
                if isinstance(loader_node, ast.Name):
                    loader_name = loader_node.id
                elif isinstance(loader_node, ast.Attribute):
                    loader_name = loader_node.attr
                if loader_name not in _SAFE_YAML_LOADERS:
                    matched_hit = ("HIGH", "unsafe YAML deserialization via `yaml.load()` without SafeLoader")
                    break

        if matched_hit is not None:
            hits.append((lineno, col, matched_hit[0], matched_hit[1]))

    hits.sort(key=lambda item: (item[0], item[1]))
    return [(ln, sev, desc) for ln, _, sev, desc in hits]


def run_security_privacy_gate(
    repo: Path,
    spec_path: Optional[Path] = None,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    decisions_path: Optional[Path] = None,
    ctx: Optional[ScanContext] = None,
) -> GateReport:
    t0 = time.perf_counter()
    scan_ctx = ctx if ctx is not None else ScanContext(repo)
    target_desc = str(spec_path) if spec_path else (f"{base}...{head}" if base and head else str(repo))
    report = GateReport(
        gate="Security & Privacy",
        target=target_desc,
        _finding_prefix="SP",
    )

    if spec_path is not None and not spec_path.is_file():
        report.add_blocked(f"Spec file not found: {spec_path}")
        report.add_check("SP-1", "Secret scan", "BLOCKED", f"Missing file: {spec_path}")
        report.duration_ms = (time.perf_counter() - t0) * 1000.0
        return report

    if decisions_path is None:
        candidate = repo / "docs" / "decisions.md"
        if candidate.is_file():
            decisions_path = candidate
    waivers = scan_ctx.waivers(decisions_path)

    if base or head or paths or spec_path is None:
        scan_files = scan_ctx.collect_files(
            base=base,
            head=head,
            paths=paths,
            exts=TEXT_SCAN_EXTS,
            default_roots=None,
            report=report,
        )
    else:
        scan_files = []
    if report.blocked_reasons:
        report.add_check("SP-1", "Secret scan", "BLOCKED", "; ".join(report.blocked_reasons))
        report.duration_ms = (time.perf_counter() - t0) * 1000.0
        return report

    if spec_path and spec_path.is_file() and spec_path not in scan_files:
        scan_files.insert(0, spec_path)

    file_meta: List[Tuple[Path, str, str, bytes]] = [
        (fp, scan_ctx.rel_native(fp), fp.suffix.lower(), scan_ctx.read_bytes(fp))
        for fp in scan_files
    ]

    # ------------------------------------------------------------------
    # SP-1: Secret scanning
    # ------------------------------------------------------------------
    sp1_hits = 0
    for fp, rel, _ext, raw_bytes in file_meta:
        cand_indices = _sp1_triggered_indices(raw_bytes)
        if not cand_indices:
            continue
        text = scan_ctx.read_text(fp)
        active_pats = [
            SECRET_PATTERNS[idx]
            for idx in cand_indices
            if SECRET_PATTERNS[idx][0].search(text)
        ]
        if not active_pats:
            continue
        for ln, line in enumerate(scan_ctx.read_lines(fp), start=1):
            for pat, desc in active_pats:
                m = pat.search(line)
                if m:
                    val = m.group(1) if m.lastindex else m.group(0)
                    # Ignore obvious dummy/example placeholders
                    if _DUMMY_SECRET_RE.fullmatch(val):
                        continue
                    sp1_hits += 1
                    report.add_finding(
                        "SP-1",
                        "CRITICAL",
                        f"{rel}:{ln}",
                        f"Potential {desc} detected (`{_redact(val)}`).",
                        "Remove the secret from tracked files, rotate it if live, and inject credentials outside the repo.",
                    )

    report.add_check(
        "SP-1",
        "No live secrets, tokens, or private keys in scanned files",
        "PASS" if sp1_hits == 0 else "FAIL",
        f"Scanned {len(scan_files)} file(s); {sp1_hits} match(es)",
    )

    # ------------------------------------------------------------------
    # SP-2: Local user paths & personal data leaks
    # ------------------------------------------------------------------
    sp2_hits = 0
    for fp, rel, ext, raw_bytes in file_meta:
        check_pii = ext in CPP_EXTS and not is_test_file(rel)
        has_path_bytes = b"Users" in raw_bytes or b"/home/" in raw_bytes
        has_pii_bytes = check_pii and (b"FPlatform" in raw_bytes or b"GetSessionOwner" in raw_bytes)
        if not (has_path_bytes or has_pii_bytes):
            continue
        text = scan_ctx.read_text(fp)
        has_path = has_path_bytes and bool(LOCAL_PATH_RE.search(text))
        has_pii = bool(has_pii_bytes and PII_CODE_RE.search(text))
        if not (has_path or has_pii):
            continue
        for ln, line in enumerate(scan_ctx.read_lines(fp), start=1):
            if has_path:
                pm = LOCAL_PATH_RE.search(line)
                if pm:
                    matched = pm.group(0)
                    # Ignore obvious generic documentation examples like /Users/alice or C:\Users\example
                    if not _GENERIC_USER_PATH_RE.search(matched):
                        sp2_hits += 1
                        report.add_finding(
                            "SP-2",
                            "HIGH",
                            f"{rel}:{ln}",
                            f"Hardcoded local user path `{matched}` leaks machine/user identity.",
                            "Replace local user paths with repository-relative paths or placeholders like `<user>`.",
                        )
            if has_pii:
                cm = PII_CODE_RE.search(line)
                if cm:
                    sp2_hits += 1
                    report.add_finding(
                        "SP-2",
                        "HIGH",
                        f"{rel}:{ln}",
                        f"Personal/device identifier API `{cm.group(0)}` referenced in runtime code.",
                        "Do not collect or log usernames, machine names, or device IDs.",
                    )

    report.add_check(
        "SP-2",
        "No hardcoded local machine/user paths or personal data collection",
        "PASS" if sp2_hits == 0 else "FAIL",
        f"Scanned {len(scan_files)} file(s); {sp2_hits} match(es)",
    )

    # ------------------------------------------------------------------
    # SP-3: Unsafe deserialization & command/shell injection sinks
    # ------------------------------------------------------------------
    sp3_hits = 0
    code_exts = CPP_EXTS | {".py", ".sh", ".ps1", ".bat", ".cmd"}
    workflow_exts = {".yml", ".yaml"}
    code_entries = [
        entry
        for entry in file_meta
        if entry[2] in code_exts
        or (entry[1].replace("\\", "/").lower().startswith(".github/workflows/") and entry[2] in workflow_exts)
    ]
    for fp, rel, ext, raw_bytes in code_entries:
        if ext in CPP_EXTS:
            raw = scan_ctx.read_text(fp)
            cleaned = scan_ctx.stripped_cpp(fp)
            has_clean_hit = bool(_UNSAFE_CPP_PREFILTER_RE.search(cleaned))
            has_raw_hit = bool(_UNSAFE_CPP_RAW_PREFILTER_RE.search(raw))
            if not (has_clean_hit or has_raw_hit):
                continue
            for ln, (raw_line, clean_line) in enumerate(
                zip(scan_ctx.read_lines(fp), scan_ctx.stripped_cpp_lines(fp)), start=1
            ):
                hits: List[Tuple[str, str]] = []
                if has_clean_hit:
                    hits.extend((sev, desc) for pat, sev, desc in UNSAFE_CPP_PATTERNS if pat.search(clean_line))
                if has_raw_hit and clean_line.strip():
                    hits.extend((sev, desc) for pat, sev, desc in UNSAFE_CPP_RAW_PATTERNS if pat.search(raw_line))
                for sev, desc in hits:
                    sp3_hits += 1
                    report.add_finding(
                        "SP-3",
                        sev,
                        f"{rel}:{ln}",
                        f"Detected {desc}.",
                        "Use typed `FJsonObjectConverter`/`USaveGame` serialization, bounded `FCString`/`FString` APIs, "
                        "argument-array `FPlatformProcess::CreateProc` without a shell, and whitelisted console commands.",
                    )
        elif ext == ".py":
            if not _has_py_sink_bytes(raw_bytes):
                continue
            raw = scan_ctx.read_text(fp)
            if not _needs_python_ast_sink_scan(raw):
                continue
            tree, _ = scan_ctx.python_ast(fp)
            if tree is None:
                continue
            for ln, sev, desc in _find_unsafe_python_sinks(tree):
                sp3_hits += 1
                report.add_finding(
                    "SP-3",
                    sev,
                    f"{rel}:{ln}",
                    f"Detected {desc}.",
                    "Avoid `eval`/`exec`/`pickle`/`yaml.load` without `SafeLoader`, and invoke subprocesses with argument arrays (`shell=False`).",
                )
        elif ext in workflow_exts:
            rel_posix_lower = rel.replace("\\", "/").lower()
            is_req = rel_posix_lower in WORKFLOW_PYTHON_REQUIRED_PATHS
            if not is_req and (b"python" not in raw_bytes.lower() or b"<<" not in raw_bytes):
                continue
            raw = scan_ctx.read_text(fp)
            blocks, ext_errors = extract_workflow_python_heredocs(raw, require_heredoc=is_req)
            for err_ln, err_msg in ext_errors:
                sp3_hits += 1
                report.add_finding(
                    "SP-3",
                    "HIGH",
                    f"{rel}:{err_ln}",
                    f"Workflow embedded Python extraction failed: {err_msg}.",
                    "Provide a single well-formed, terminated Python heredoc in the workflow file.",
                )
            for start_ln, py_src in blocks:
                padded_src = ("\n" * max(0, start_ln - 1)) + py_src
                try:
                    wf_tree = ast.parse(padded_src, filename=rel)
                except SyntaxError as err:
                    sp3_hits += 1
                    err_ln = err.lineno or start_ln
                    report.add_finding(
                        "SP-3",
                        "HIGH",
                        f"{rel}:{err_ln}",
                        f"Workflow embedded Python syntax error ({err.msg}); failing closed before execution.",
                        "Fix the syntax error in the embedded Python workflow heredoc.",
                    )
                    continue
                for ln, sev, desc in _find_unsafe_python_sinks(wf_tree):
                    sp3_hits += 1
                    report.add_finding(
                        "SP-3",
                        sev,
                        f"{rel}:{ln}",
                        f"Detected {desc} in workflow embedded Python.",
                        "Avoid `eval`/`exec`/`pickle`/`yaml.load` without `SafeLoader`, and invoke subprocesses with argument arrays (`shell=False`).",
                    )
        else:
            if not (
                b"eval" in raw_bytes
                or b"Invoke-Expression" in raw_bytes
                or b"iex" in raw_bytes
                or b"curl" in raw_bytes
                or b"wget" in raw_bytes
                or b"Invoke-WebRequest" in raw_bytes
                or b"iwr" in raw_bytes
            ):
                continue
            raw = scan_ctx.read_text(fp)
            if not _UNSAFE_SHELL_PREFILTER_RE.search(raw):
                continue
            for ln, line in enumerate(scan_ctx.read_lines(fp), start=1):
                stripped = line.lstrip()
                if stripped.startswith("#"):
                    continue
                for pat, sev, desc in UNSAFE_SHELL_PATTERNS:
                    if pat.search(line):
                        sp3_hits += 1
                        report.add_finding(
                            "SP-3",
                            sev,
                            f"{rel}:{ln}",
                            f"Detected {desc} in script.",
                            "Avoid `eval`/`Invoke-Expression` and invoke commands with explicit argument arrays.",
                        )

    if code_entries:
        report.add_check(
            "SP-3",
            "No unsafe deserialization or shell injection sinks in code/scripts",
            "PASS" if sp3_hits == 0 else "FAIL",
            f"Checked {len(code_entries)} code/script file(s); {sp3_hits} issue(s)",
        )
    else:
        report.add_check("SP-3", "No unsafe deserialization or shell injection sinks in code/scripts", "SKIP", "No code/script files in target")

    # ------------------------------------------------------------------
    # SP-4: Release build & debug feature gating
    # ------------------------------------------------------------------
    sp4_hits = 0
    sp4_checked = False
    if spec_path and spec_path.is_file():
        sp4_checked = True
        spec_text = scan_ctx.read_text(spec_path)
        mentions_dev = bool(re.search(r"\b(?:dev\s+console|seed\s+panel|-devlog|debug\s+command|cheat)\b", spec_text, re.IGNORECASE))
        if mentions_dev:
            has_gate = bool(
                re.search(
                    r"(?:non-development|gated|release\s+build|shipping|UE_BUILD_SHIPPING|WITH_EDITOR|-devlog|disabled\s+in\s+release|no\s+debugger)",
                    spec_text,
                    re.IGNORECASE,
                )
            )
            if not has_gate:
                sp4_hits += 1
                report.add_finding(
                    "SP-4",
                    "HIGH",
                    spec_path.name,
                    "Technical spec defines developer/debug controls without specifying release-build gating.",
                    "Document explicitly how debug/developer controls are gated or disabled in release builds.",
                )

    target_rules = [
        f for f in scan_files
        if f.name.lower().endswith(".target.cs") and "editor" not in f.name.lower()
    ]
    for fp in target_rules:
        sp4_checked = True
        rel = str(fp.relative_to(repo)) if fp.is_relative_to(repo) else str(fp)
        cleaned_lines = scan_ctx.stripped_cpp_lines(fp)
        raw_lines = scan_ctx.read_lines(fp)
        raw_len = len(raw_lines)
        for ln, line in enumerate(cleaned_lines, start=1):
            # Definitions live in string literals (GlobalDefinitions.Add("X=1")); check the raw line too.
            src = raw_lines[ln - 1] if ln - 1 < raw_len and line.strip() else line
            m = SHIPPING_DEBUG_RE.search(line) or SHIPPING_DEBUG_RE.search(src)
            if m:
                sp4_hits += 1
                report.add_finding(
                    "SP-4",
                    "HIGH",
                    f"{rel}:{ln}",
                    f"Game target re-enables a debug/developer feature in Shipping builds: `{m.group(0)}`.",
                    "Keep logging, checks, cheats, developer tools, and the console out of Shipping; gate them behind `!UE_BUILD_SHIPPING`.",
                )

    report.add_check(
        "SP-4",
        "Debug/developer features gated out of release builds",
        "SKIP" if not sp4_checked else ("PASS" if sp4_hits == 0 else "FAIL"),
        "No spec or game *.Target.cs in target" if not sp4_checked else f"{sp4_hits} gating issue(s)",
    )

    # ------------------------------------------------------------------
    # SP-5: Untrusted input / JSON configuration bounds
    # ------------------------------------------------------------------
    sp5_hits = 0
    sp5_checked = False
    if spec_path and spec_path.is_file():
        sp5_checked = True
        spec_text = scan_ctx.read_text(spec_path)
        mentions_json = bool(re.search(r"(?:\bContent/Data\b|\.json\b|\bsave\s+(?:file|game)\b|\bimport\s+file\b|\bmod\s+file\b)", spec_text, re.IGNORECASE))
        if mentions_json:
            has_limit = bool(re.search(r"\b\d+\s*(?:KiB|KB|MiB|MB|bytes?)\b", spec_text, re.IGNORECASE))
            has_schema = bool(re.search(r"\b(?:schemaVersion|schema\s+version|format\s+version)\b", spec_text, re.IGNORECASE))
            has_fallback = bool(re.search(r"\b(?:fall\s*back|default|reject|malformed)\b", spec_text, re.IGNORECASE))
            if not (has_limit and has_schema and has_fallback):
                sp5_hits += 1
                report.add_finding(
                    "SP-5",
                    "HIGH",
                    spec_path.name,
                    f"Spec loads external/JSON data but lacks complete bounds (size_limit={has_limit}, schema_version={has_schema}, fallback={has_fallback}).",
                    "Specify explicit file size limits, `schemaVersion` validation, and fail-safe fallback/rejection behavior.",
                )

    data_jsons = [
        (fp, rel, raw_bytes)
        for fp, rel, ext, raw_bytes in file_meta
        if ext == ".json" and "content/data" in str(fp).lower().replace("\\", "/")
    ]
    for fp, rel, raw_bytes in data_jsons:
        sp5_checked = True
        size = len(raw_bytes)
        if size > 65536:
            sp5_hits += 1
            report.add_finding(
                "SP-5",
                "HIGH",
                rel,
                f"Data JSON file exceeds 64 KiB cap ({size} bytes).",
                "Keep tunable JSON files at or below 65536 bytes.",
            )
        obj, exc = scan_ctx.parsed_json(fp)
        sv = obj.get("schemaVersion") if isinstance(obj, dict) else None
        if exc is not None:
            sp5_hits += 1
            report.add_finding(
                "SP-5",
                "HIGH",
                rel,
                f"Malformed JSON file: {exc}.",
                "Fix the JSON syntax error.",
            )
        elif not isinstance(obj, dict) or not (isinstance(sv, int) and not isinstance(sv, bool)):
            sp5_hits += 1
            report.add_finding(
                "SP-5",
                "HIGH",
                rel,
                "Data JSON file is missing an integer `schemaVersion` field.",
                "Include an integer `schemaVersion` key in every Content/Data JSON file.",
            )

    report.add_check(
        "SP-5",
        "Untrusted input & JSON config bounds (size cap, schemaVersion, fallback)",
        "SKIP" if not sp5_checked else ("PASS" if sp5_hits == 0 else "FAIL"),
        "No spec or data JSON in target" if not sp5_checked else f"{sp5_hits} bound/schema issue(s)",
    )

    # ------------------------------------------------------------------
    # SP-6: Dependency version pinning
    # ------------------------------------------------------------------
    sp6_hits = 0
    dep_files = [
        f for f in scan_files
        if f.name.lower() in {"package.json", "requirements.txt", "vcpkg.json"}
        or f.suffix.lower() in {".uproject", ".uplugin"}
    ]
    for fp in dep_files:
        rel = str(fp.relative_to(repo)) if fp.is_relative_to(repo) else str(fp)
        if fp.suffix.lower() == ".uproject":
            data, exc = scan_ctx.parsed_json(fp)
            if exc is not None or not isinstance(data, dict):
                sp6_hits += 1
                report.add_finding("SP-6", "HIGH", rel, "Malformed `.uproject` JSON.", "Fix JSON syntax.")
            else:
                assoc = str(data.get("EngineAssociation", "")).strip()
                if not re.fullmatch(r"5\.\d+|\{[0-9A-Fa-f-]{36}\}", assoc):
                    sp6_hits += 1
                    report.add_finding(
                        "SP-6",
                        "HIGH",
                        rel,
                        f"`EngineAssociation` is `{assoc or '(empty)'}`; the engine version is not pinned.",
                        "Pin `EngineAssociation` to an exact Unreal Engine 5 release (e.g. `\"5.6\"`) or a source-build GUID.",
                    )
        elif fp.suffix.lower() == ".uplugin":
            data, exc = scan_ctx.parsed_json(fp)
            if exc is not None or not isinstance(data, dict):
                sp6_hits += 1
                report.add_finding("SP-6", "HIGH", rel, "Malformed `.uplugin` JSON.", "Fix JSON syntax.")
            elif data.get("MarketplaceURL") or data.get("FabURL"):
                if not str(data.get("VersionName", "")).strip() or not str(data.get("EngineVersion", "")).strip():
                    sp6_hits += 1
                    report.add_finding(
                        "SP-6",
                        "HIGH",
                        rel,
                        "Third-party plugin does not record both `VersionName` and `EngineVersion`.",
                        "Record the exact plugin `VersionName` and `EngineVersion` that were vetted.",
                    )
        elif fp.name.lower() == "vcpkg.json":
            data, exc = scan_ctx.parsed_json(fp)
            if exc is not None or not isinstance(data, dict):
                sp6_hits += 1
                report.add_finding("SP-6", "HIGH", rel, "Malformed `vcpkg.json`.", "Fix JSON syntax.")
            elif not data.get("builtin-baseline"):
                sp6_hits += 1
                report.add_finding(
                    "SP-6",
                    "HIGH",
                    rel,
                    "`vcpkg.json` has no `builtin-baseline`, so dependency versions float.",
                    "Add a `builtin-baseline` commit to pin vcpkg dependency versions.",
                )
        elif fp.name.lower() == "package.json":
            data, exc = scan_ctx.parsed_json(fp)
            if exc is not None or not isinstance(data, dict):
                sp6_hits += 1
                report.add_finding("SP-6", "HIGH", rel, "Malformed `package.json`.", "Fix JSON syntax.")
            else:
                for sec_name in ("dependencies", "devDependencies"):
                    deps = data.get(sec_name)
                    if isinstance(deps, dict):
                        for pkg, ver in deps.items():
                            v_str = str(ver).strip()
                            if not v_str or re.search(r"^[~^*><xX]|^latest$", v_str, re.IGNORECASE):
                                sp6_hits += 1
                                report.add_finding(
                                    "SP-6",
                                    "HIGH",
                                    rel,
                                    f"Unpinned npm dependency `{pkg}: {v_str or '(empty)'}` in `{sec_name}`.",
                                    "Pin exact dependency versions without `^`, `~`, `*`, `>`, `<`, or `latest`.",
                                )
        elif fp.name.lower() == "requirements.txt":
            for ln, line in enumerate(scan_ctx.read_lines(fp), start=1):
                s = line.strip()
                if not s or s.startswith("#") or s.startswith("-"):
                    continue
                if "==" not in s:
                    sp6_hits += 1
                    report.add_finding(
                        "SP-6",
                        "HIGH",
                        f"{rel}:{ln}",
                        f"Unpinned Python requirement `{s}`.",
                        "Pin exact versions using `==`.",
                    )

    report.add_check(
        "SP-6",
        "Dependencies are pinned to exact versions",
        "SKIP" if not dep_files else ("PASS" if sp6_hits == 0 else "FAIL"),
        f"Checked {len(dep_files)} manifest(s); {sp6_hits} unpinned",
    )

    # ------------------------------------------------------------------
    # SP-7: Verification & tooling script integrity
    # ------------------------------------------------------------------
    sp7_hits = 0
    sh_scripts = [
        f for f in scan_files
        if f.suffix.lower() in {".sh", ".ps1"} and "tools" in str(f).lower().replace("\\", "/").split("/")
    ]
    for fp in sh_scripts:
        rel = str(fp.relative_to(repo)) if fp.is_relative_to(repo) else str(fp)
        text = scan_ctx.read_text(fp)
        if fp.suffix.lower() == ".sh" and not re.search(r"set\s+-[a-z]*e[a-z]*u[a-z]*o\s+pipefail|set\s+-euo\s+pipefail", text):
            sp7_hits += 1
            report.add_finding(
                "SP-7",
                "HIGH",
                f"{rel}:1",
                "Tooling shell script does not enable `set -euo pipefail`.",
                "Add `set -euo pipefail` near the top of the script so failures cannot be silently ignored.",
            )
        if fp.suffix.lower() == ".ps1" and not re.search(r"\$ErrorActionPreference\s*=\s*['\"]Stop['\"]", text, re.IGNORECASE):
            sp7_hits += 1
            report.add_finding(
                "SP-7",
                "HIGH",
                f"{rel}:1",
                "Tooling PowerShell script does not set `$ErrorActionPreference = 'Stop'`.",
                "Set `$ErrorActionPreference = 'Stop'` and check `$LASTEXITCODE` after native commands (UnrealEditor-Cmd, RunUAT).",
            )
        for ln, line in enumerate(scan_ctx.read_lines(fp), start=1):
            if re.search(r"\b(?:UnrealEditor(?:-Cmd)?|RunUAT|BuildCookRun|UnrealBuildTool|Build\.(?:bat|sh)|pytest|ctest)\b.*(?:\|\|\s*true\b|;\s*exit\s+0\b)", line, re.IGNORECASE):
                sp7_hits += 1
                report.add_finding(
                    "SP-7",
                    "CRITICAL",
                    f"{rel}:{ln}",
                    "Verification script masks a build/test failure (`|| true` or forced `exit 0`).",
                    "Propagate non-zero exit codes; never turn a failure into a pass.",
                )

    report.add_check(
        "SP-7",
        "Verification/tooling scripts enforce strict error propagation",
        "SKIP" if not sh_scripts else ("PASS" if sp7_hits == 0 else "FAIL"),
        f"Checked {len(sh_scripts)} tooling shell script(s); {sp7_hits} issue(s)",
    )

    # ------------------------------------------------------------------
    # SP-8: Spec trust-boundary & privacy coverage
    # ------------------------------------------------------------------
    if spec_path and spec_path.is_file():
        spec_text = scan_ctx.read_text(spec_path)
        has_surface_stmt = bool(
            re.search(r"\b(?:networking|save\s+data|save\s+game|mod\s+surface|trust\s+boundar|untrusted|Content/Data)\b", spec_text, re.IGNORECASE)
        )
        has_log_privacy = bool(
            re.search(r"\b(?:log|logs|Saved/Logs|personal\s+data|local\s+paths|user\s+or\s+machine\s+names)\b", spec_text, re.IGNORECASE)
        )
        if not (has_surface_stmt and has_log_privacy):
            report.add_finding(
                "SP-8",
                "MEDIUM",
                spec_path.name,
                f"Technical spec does not explicitly document both external surfaces ({has_surface_stmt}) and log/privacy rules ({has_log_privacy}).",
                "State external input surfaces and confirm logs/artifacts omit local paths and personal data.",
            )
            report.add_check("SP-8", "Spec documents trust boundaries and log privacy", "FAIL", "Missing surface or log-privacy statement")
        else:
            report.add_check("SP-8", "Spec documents trust boundaries and log privacy", "PASS", "External surfaces and log privacy documented")
    else:
        report.add_check("SP-8", "Spec documents trust boundaries and log privacy", "SKIP", "No technical spec provided")

    report.apply_waivers(waivers)
    report.duration_ms = (time.perf_counter() - t0) * 1000.0
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Security & Privacy Gate")
    parser.add_argument("--spec", default=None, type=Path, help="Optional path to technical spec")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--base", default=None, help="Base git revision for diff scan")
    parser.add_argument("--head", default=None, help="Head git revision for diff scan")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit file/directory paths to scan")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    report = run_security_privacy_gate(
        repo=args.repo.resolve(),
        spec_path=args.spec.resolve() if args.spec else None,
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


if __name__ == "__main__":
    sys.exit(main())
