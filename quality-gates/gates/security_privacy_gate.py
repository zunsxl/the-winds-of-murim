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
    is_test_file,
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
_PY_OS_IMPORT_RE = re.compile(r"\b(?:import\s+os\b|from\s+os\b|os\.system\b)")
_PY_OS_SYSTEM_RE = re.compile(r"\bsystem\b")
_PY_SUBPROC_SHELL_RE = re.compile(r"\bshell\s*=")


def _needs_python_ast_sink_scan(raw: str) -> bool:
    if _PY_DIRECT_SINK_RE.search(raw):
        return True
    if "load" in raw and _PY_MOD_LOAD_RE.search(raw):
        return True
    if "subprocess" in raw and _PY_SUBPROC_SHELL_RE.search(raw):
        return True
    if "system" in raw and _PY_OS_SYSTEM_RE.search(raw) and _PY_OS_IMPORT_RE.search(raw):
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


def _find_unsafe_python_sinks(tree: ast.AST) -> List[Tuple[int, str, str]]:
    """Inspect a Python AST for unsafe execution, shell, and deserialization sinks."""
    mod_aliases: Dict[str, str] = {}
    sym_aliases: Dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    mod_aliases[alias.asname] = alias.name
                else:
                    top = alias.name.split(".")[0]
                    mod_aliases[top] = top
        elif isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                local_name = alias.asname or alias.name
                sym_aliases[local_name] = f"{node.module}.{alias.name}"

    hits: List[Tuple[int, int, str, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        target: Optional[str] = None
        if isinstance(fn, ast.Name):
            if fn.id in ("eval", "exec"):
                target = fn.id
            elif fn.id in sym_aliases:
                target = sym_aliases[fn.id]
        elif isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
            mod = mod_aliases.get(fn.value.id, fn.value.id)
            target = f"{mod}.{fn.attr}"

        if not target:
            continue

        lineno = getattr(node, "lineno", 1)
        col = getattr(node, "col_offset", 0)
        direct = _PY_DIRECT_SINKS.get(target)
        if direct is not None:
            hits.append((lineno, col, direct[0], direct[1]))
            continue

        if target.startswith("subprocess."):
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and bool(kw.value.value):
                    hits.append((lineno, col, "HIGH", f"shell command execution via `{target}(..., shell=True)`"))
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
                hits.append((lineno, col, "HIGH", "unsafe YAML deserialization via `yaml.load()` without SafeLoader"))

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

    # ------------------------------------------------------------------
    # SP-1: Secret scanning
    # ------------------------------------------------------------------
    sp1_hits = 0
    for fp in scan_files:
        text = scan_ctx.read_text(fp)
        if not _has_secret_candidate(text):
            continue
        active_pats = [(pat, desc) for pat, desc in SECRET_PATTERNS if pat.search(text)]
        if not active_pats:
            continue
        rel = str(fp.relative_to(repo)) if fp.is_relative_to(repo) else str(fp)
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
    for fp in scan_files:
        rel = str(fp.relative_to(repo)) if fp.is_relative_to(repo) else str(fp)
        text = scan_ctx.read_text(fp)
        check_pii = fp.suffix.lower() in CPP_EXTS and not is_test_file(rel)
        has_path = ("Users" in text or "/home/" in text) and bool(LOCAL_PATH_RE.search(text))
        has_pii = bool(check_pii and ("FPlatform" in text or "GetSessionOwner" in text) and PII_CODE_RE.search(text))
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
    code_files = [f for f in scan_files if f.suffix.lower() in CPP_EXTS | {".py", ".sh", ".ps1", ".bat", ".cmd"}]
    for fp in code_files:
        rel = str(fp.relative_to(repo)) if fp.is_relative_to(repo) else str(fp)
        ext = fp.suffix.lower()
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
        else:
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

    if code_files:
        report.add_check(
            "SP-3",
            "No unsafe deserialization or shell injection sinks in code/scripts",
            "PASS" if sp3_hits == 0 else "FAIL",
            f"Checked {len(code_files)} code/script file(s); {sp3_hits} issue(s)",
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
        f for f in scan_files
        if f.suffix.lower() == ".json" and "content/data" in str(f).lower().replace("\\", "/")
    ]
    for fp in data_jsons:
        sp5_checked = True
        rel = str(fp.relative_to(repo)) if fp.is_relative_to(repo) else str(fp)
        size = fp.stat().st_size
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
