"""Deterministic Code Correctness & Maintainability Gate (RC-1 .. RC-9) for the Unreal Engine 5 C++ project."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from typing import List, Optional, Sequence, Set, Tuple

from .common import (
    CORE_MODULE,
    CPP_EXTS,
    GAME_MODULE,
    GateReport,
    LineIndex,
    clean_md_id,
    is_core_file,
    is_game_file,
    is_test_file,
    parse_sections,
    parse_tables,
    run_cmd,
)
from .scan_context import ScanContext

# Forbidden non-deterministic APIs in Source/MurimCore/
NONDET_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\bFMath::(?:Rand|RandRange|RandHelper|FRand|FRandRange|RandBool|VRand|VRandCone|RandPointInBox|RandPointInCircle|SRand|RandInit)\s*\("),
        "global unseeded FMath random",
    ),
    (re.compile(r"(?<![\w.>:])s?rand\s*\(|\bstd::random_device\b"), "C runtime / device random"),
    (re.compile(r"\bGenerateNewSeed\s*\("), "FRandomStream seeded from the clock"),
    (
        re.compile(r"\bstd::(?:uniform_int_distribution|uniform_real_distribution|normal_distribution|bernoulli_distribution|discrete_distribution)\b"),
        "std distribution (implementation-defined results across compilers)",
    ),
    (re.compile(r"\bFDateTime::(?:Now|UtcNow|Today)\s*\(|\bstd::chrono::|(?<![\w.>:])(?:time|clock)\s*\(\s*\w*\s*\)"), "wall-clock time"),
    (re.compile(r"\bFPlatformTime::(?:Seconds|Cycles|Cycles64|ToSeconds|ToMilliseconds)\s*\("), "non-deterministic platform clock"),
    (re.compile(r"\bFGuid::NewGuid\s*\("), "random GUID generation"),
    (re.compile(r"\bPointerHash\s*\(|\breinterpret_cast\s*<\s*U?INTPTR\s*>|\bUPTRINT\b"), "pointer-address-dependent value"),
    (
        re.compile(r"\b(?:AsyncTask|Async|ParallelFor|ParallelForTemplate)\s*\(|\bFRunnableThread::Create\b|\bstd::(?:thread|async|jthread)\b|\bUE::Tasks::Launch\b|\bTGraphTask\s*<|\bFFunctionGraphTask::"),
        "concurrency/threading inside Core",
    ),
    (
        re.compile(
            r"\bFMath::(?:Sin|Cos|Tan|Asin|Acos|Atan|Atan2|SinCos|Pow|Exp|Exp2|Loge|LogX|Log2|FastAsin)\s*\("
            r"|\bstd::(?:sin|cos|tan|asin|acos|atan|atan2|pow|exp|exp2|log|log10|log2)\s*\("
            r"|(?<![\w.>:])(?:sin|cos|tan|asin|acos|atan|atan2|pow|exp|exp2|log|log10|log2)f?\s*\("
        ),
        "CPU/compiler-dependent transcendental math in deterministic Core",
    ),
]
_NONDET_PREFILTER_RE = re.compile("|".join(f"(?:{pat.pattern})" for pat, _ in NONDET_PATTERNS))
_WS_RE = re.compile(r"\s+")

# Raw custom collision channels whose meaning depends on Config/DefaultEngine.ini ordering.
RAW_TRACE_CHANNEL_RE = re.compile(r"\bECC_GameTraceChannel\d+\b")
COLLISION_NAME_LITERAL_RE = re.compile(
    r"\b(?:SetCollisionProfileName|SetCollisionObjectType|SetCollisionResponseToChannel)\s*\(\s*(?:TEXT\s*\(\s*)?\""
    r"|\bUCollisionProfile::Get\s*\(\s*\)\s*->\s*\w+\s*\(\s*(?:TEXT\s*\(\s*)?\""
    r"|\bFName\s*\(\s*TEXT\s*\(\s*\"(?:BlockAll|OverlapAll|Pawn|NoCollision|WorldStatic|WorldDynamic)\""
)
CHANNEL_HEADER_RE = re.compile(r"CollisionChannels?\.h$", re.IGNORECASE)

# Unvalidated, C-locale-dependent numeric parsing (silently yields 0 on malformed input)
LOCALE_PARSE_RE = re.compile(
    r"\b(?:FCString(?:Ansi|Wide)?::(?:Atof|Atod|Atoi|Atoi64|Strtoi|Strtoi64)|std::sto(?:f|d|ld|i|l|ll|ul|ull))\s*\("
    r"|(?<![\w.>:])(?:atof|atoi|atol|atoll|strtod|strtof|strtol|sscanf)\s*\("
)

EMPTY_CATCH_RE = re.compile(r"\bcatch\b\s*\([^)]*\)\s*\{\s*\}")

DISABLED_TEST_RE = re.compile(
    r"\bEAutomationTestFlags::Disabled\b|\bx(?:It|Describe|BeforeEach|AfterEach|LatentIt|LatentBeforeEach)\s*\("
    r"|\bDISABLED_\w+|\bGTEST_SKIP\b|\bAddExpectedError\s*\(\s*TEXT\s*\(\s*\"\.\*\"|\bAddExpectedError\s*\([^,]*,[^,]*,\s*0\s*\)"
)

SETUP_METHODS = {"BeginPlay", "NativeConstruct", "NativeOnInitialized", "Initialize", "PostInitializeComponents", "OnRegister", "PostLoad"}
TEARDOWN_METHODS = {"EndPlay", "BeginDestroy", "NativeDestruct", "Deinitialize", "OnUnregister", "Destroyed"}
SUBSCRIBE_RE = re.compile(r"([\w.\->\[\]()]+?)\s*(?:\.|->)\s*(?:AddDynamic|AddUniqueDynamic|AddUObject|AddRaw|AddSP|AddLambda|AddWeakLambda|AddStatic)\s*\(")
UNSUBSCRIBE_RE = re.compile(r"([\w.\->\[\]()]+?)\s*(?:\.|->)\s*(?:RemoveDynamic|RemoveAll|Remove|Clear|RemoveAllDynamic)\s*\(")

ALL_SCAN_EXTS = CPP_EXTS | {".json", ".py", ".sh", ".ps1"}
DATA_JSON_DIR = "content/data"


def _rel_posix(fp: Path, repo: Path) -> str:
    try:
        return fp.relative_to(repo).as_posix()
    except ValueError:
        return fp.as_posix()


def _extract_automated_check_ids(spec_path: Path, ctx: ScanContext) -> Set[str]:
    text = ctx.read_text(spec_path)
    sections = parse_sections(text)
    ids: Set[str] = set()
    for sec in sections:
        if re.search(r"\btest\s+plan\b|\btest\s*(?:&|and)\s*pipeline\s+verification\b|\bcore\s+tests\b|\bengine\s+tests\b|\bart\s*(?:&|and)\s*staging\s+lint\b", sec.title, re.IGNORECASE):
            for tbl in parse_tables(sec.body, start_line_offset=sec.start_line + 1):
                if tbl.headers and tbl.headers[0].strip().lower() == "id":
                    for row in tbl.rows:
                        cid = clean_md_id(row.cells[0])
                        if re.fullmatch(r"(?:T-(?:CORE|ENG|ART|BAL)-\d+|LINT-ART-\d+)", cid):
                            ids.add(cid)
    return ids


def run_correctness_maintainability_gate(
    repo: Path,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    spec_path: Optional[Path] = None,
    decisions_path: Optional[Path] = None,
    run_tests: bool = False,
    suite: Optional[str] = None,
    test_filter: Optional[str] = None,
    ctx: Optional[ScanContext] = None,
) -> GateReport:
    t0 = time.perf_counter()
    scan_ctx = ctx if ctx is not None else ScanContext(repo)
    target_desc = f"{base}...{head}" if base and head else (", ".join(paths) if paths else str(repo))
    report = GateReport(
        gate="Code Correctness & Maintainability",
        target=target_desc,
        _finding_prefix="RC",
    )

    if decisions_path is None:
        candidate = repo / "docs" / "decisions.md"
        if candidate.is_file():
            decisions_path = candidate
    waivers = scan_ctx.waivers(decisions_path)

    files = scan_ctx.collect_files(
        base=base,
        head=head,
        paths=paths,
        exts=ALL_SCAN_EXTS,
        default_roots=("Source", "Plugins", "Content/Data", "tools"),
        report=report,
    )
    if report.blocked_reasons:
        report.add_check("RC-1", "Core determinism invariants", "BLOCKED", "; ".join(report.blocked_reasons))
        report.duration_ms = (time.perf_counter() - t0) * 1000.0
        return report

    rel_by_path = {fp: scan_ctx.rel_posix(fp) for fp in files}
    cpp_files = [f for f in files if f.suffix.lower() in CPP_EXTS]
    core_cpp = [f for f in cpp_files if is_core_file(rel_by_path[f]) and not is_test_file(rel_by_path[f])]
    game_cpp = [f for f in cpp_files if is_game_file(rel_by_path[f]) and not is_test_file(rel_by_path[f])]
    prod_cpp = [f for f in cpp_files if not is_test_file(rel_by_path[f])]
    test_cpp = [f for f in cpp_files if is_test_file(rel_by_path[f])]

    # ------------------------------------------------------------------
    # RC-1: Core determinism invariants
    # ------------------------------------------------------------------
    rc1_hits = 0
    for fp in core_cpp:
        cleaned = scan_ctx.stripped_cpp(fp)
        if not _NONDET_PREFILTER_RE.search(cleaned):
            continue
        rel = rel_by_path[fp]
        for ln, line in enumerate(scan_ctx.stripped_cpp_lines(fp), start=1):
            if line.lstrip().startswith("#") or not _NONDET_PREFILTER_RE.search(line):
                continue
            for pat, desc in NONDET_PATTERNS:
                if pat.search(line):
                    rc1_hits += 1
                    report.add_finding(
                        "RC-1",
                        "CRITICAL",
                        f"{rel}:{ln}",
                        f"Determinism violation in `{CORE_MODULE}`: {desc}.",
                        "Use an explicitly seeded `FRandomStream` (or the project's seeded hash RNG) passed in by the caller, "
                        "simulation ticks instead of clocks, and IEEE-exact arithmetic only.",
                    )

    report.add_check(
        "RC-1",
        "Core determinism invariants (no unseeded RNG, clocks, threads, pointer hashes, or CPU-dependent trig)",
        "SKIP" if not core_cpp else ("PASS" if rc1_hits == 0 else "FAIL"),
        f"Checked {len(core_cpp)} {CORE_MODULE} C++ file(s); {rc1_hits} violation(s)",
    )

    # ------------------------------------------------------------------
    # RC-2: Collision channel safety (named constants, not raw channels or profile-name literals)
    # ------------------------------------------------------------------
    rc2_hits = 0
    for fp in prod_cpp:
        if CHANNEL_HEADER_RE.search(fp.name):
            continue
        raw = scan_ctx.read_text(fp)
        cleaned = scan_ctx.stripped_cpp(fp)
        has_raw_channel = "ECC_GameTraceChannel" in cleaned and bool(RAW_TRACE_CHANNEL_RE.search(cleaned))
        has_profile_lit = (
            ("SetCollision" in raw or "UCollisionProfile" in raw or "FName" in raw)
            and bool(COLLISION_NAME_LITERAL_RE.search(raw))
        )
        if not (has_raw_channel or has_profile_lit):
            continue
        rel = rel_by_path[fp]
        raw_lines = scan_ctx.read_lines(fp)
        raw_len = len(raw_lines)
        for ln, line in enumerate(scan_ctx.stripped_cpp_lines(fp), start=1):
            if has_raw_channel:
                m = RAW_TRACE_CHANNEL_RE.search(line)
                if m:
                    rc2_hits += 1
                    report.add_finding(
                        "RC-2",
                        "HIGH",
                        f"{rel}:{ln}",
                        f"Raw custom collision channel `{m.group(0)}` depends on slot order in `Config/DefaultEngine.ini`.",
                        "Define a named alias once in a `*CollisionChannels.h` header (e.g. `constexpr ECollisionChannel ECC_MurimSelection = ECC_GameTraceChannel1;`) and use it.",
                    )
            if has_profile_lit and line.strip():
                src = raw_lines[ln - 1] if ln - 1 < raw_len else ""
                nm = COLLISION_NAME_LITERAL_RE.search(src)
                if nm and "//" not in src[: nm.start()]:
                    rc2_hits += 1
                    report.add_finding(
                        "RC-2",
                        "HIGH",
                        f"{rel}:{ln}",
                        "Collision profile/channel referenced by string literal; a typo silently falls back to default collision.",
                        "Reference collision profile names through constants declared once in a `*CollisionChannels.h` header.",
                    )

    report.add_check(
        "RC-2",
        "No fragile collision lookups (raw ECC_GameTraceChannelN or profile-name literals)",
        "SKIP" if not prod_cpp else ("PASS" if rc2_hits == 0 else "FAIL"),
        f"Checked {len(prod_cpp)} C++ file(s); {rc2_hits} violation(s)",
    )

    # ------------------------------------------------------------------
    # RC-3: Locale-independent, validated numeric parsing
    # ------------------------------------------------------------------
    rc3_hits = 0
    for fp in prod_cpp:
        cleaned = scan_ctx.stripped_cpp(fp)
        if not LOCALE_PARSE_RE.search(cleaned):
            continue
        rel = rel_by_path[fp]
        for ln, line in enumerate(scan_ctx.stripped_cpp_lines(fp), start=1):
            for m in LOCALE_PARSE_RE.finditer(line):
                rc3_hits += 1
                report.add_finding(
                    "RC-3",
                    "HIGH",
                    f"{rel}:{ln}",
                    f"Unvalidated, C-locale-dependent numeric parse: `{m.group(0).strip()}`.",
                    "Use `LexTryParseString(Value, *Text)` and handle a `false` result (fallback or reject), or read typed JSON numbers.",
                )

    report.add_check(
        "RC-3",
        "Locale-independent, validated numeric parsing",
        "SKIP" if not prod_cpp else ("PASS" if rc3_hits == 0 else "FAIL"),
        f"Checked {len(prod_cpp)} C++ file(s); {rc3_hits} unvalidated parse(s)",
    )

    # ------------------------------------------------------------------
    # RC-4: No silently swallowed exceptions
    # ------------------------------------------------------------------
    rc4_hits = 0
    for fp in prod_cpp:
        cleaned = scan_ctx.stripped_cpp(fp)
        if "catch" not in cleaned:
            continue
        matches = list(EMPTY_CATCH_RE.finditer(cleaned))
        if not matches:
            continue
        rel = rel_by_path[fp]
        line_index = LineIndex(cleaned)
        for m in matches:
            rc4_hits += 1
            report.add_finding(
                "RC-4",
                "HIGH",
                f"{rel}:{line_index.line_of(m.start())}",
                "Empty `catch` block silently swallows exceptions.",
                "Handle the error explicitly, log the specified warning/fallback, or rethrow.",
            )

    report.add_check(
        "RC-4",
        "No silently swallowed exceptions (empty catch blocks)",
        "SKIP" if not prod_cpp else ("PASS" if rc4_hits == 0 else "FAIL"),
        f"Checked {len(prod_cpp)} C++ file(s); {rc4_hits} empty catch block(s)",
    )

    # ------------------------------------------------------------------
    # RC-5: JSON configuration files valid, bounded, and schema-versioned
    # ------------------------------------------------------------------
    data_jsons = [
        f for f in files
        if f.suffix.lower() == ".json" and DATA_JSON_DIR in rel_by_path[f].lower()
    ]
    rc5_hits = 0
    for fp in data_jsons:
        rel = rel_by_path[fp]
        size = len(scan_ctx.read_bytes(fp))
        if size > 65536:
            rc5_hits += 1
            report.add_finding("RC-5", "HIGH", rel, f"Config JSON exceeds 64 KiB ({size} bytes).", "Reduce JSON config size to <= 65536 bytes.")
            continue
        data, exc = scan_ctx.parsed_json(fp)
        if exc is not None:
            rc5_hits += 1
            report.add_finding("RC-5", "HIGH", rel, f"Invalid JSON config: {exc}.", "Fix malformed JSON syntax/values.")
            continue
        sv = data.get("schemaVersion") if isinstance(data, dict) else None
        if not isinstance(data, dict) or not (isinstance(sv, int) and not isinstance(sv, bool)):
            rc5_hits += 1
            report.add_finding("RC-5", "HIGH", rel, "Config JSON missing integer `schemaVersion`.", "Add integer `schemaVersion` key.")

    report.add_check(
        "RC-5",
        "Content/Data JSON configs valid, finite, <= 64 KiB, with schemaVersion",
        "SKIP" if not data_jsons else ("PASS" if rc5_hits == 0 else "FAIL"),
        f"Checked {len(data_jsons)} JSON config(s); {rc5_hits} issue(s)",
    )

    # ------------------------------------------------------------------
    # RC-6: Delegate subscription symmetry (BeginPlay/NativeConstruct vs EndPlay/NativeDestruct)
    # ------------------------------------------------------------------
    rc6_med = 0
    rc6_files = 0
    for fp in game_cpp:
        rel = rel_by_path[fp]
        methods = scan_ctx.cpp_methods(fp)
        setup = [m for m in methods if m.name in SETUP_METHODS]
        if not setup:
            continue
        rc6_files += 1
        sub_events: Set[str] = set()
        for m in setup:
            for em in SUBSCRIBE_RE.finditer(m.body):
                sub_events.add(_WS_RE.sub("", em.group(1)))
        unsub_events: Set[str] = set()
        for m in methods:
            if m.name in TEARDOWN_METHODS:
                for em in UNSUBSCRIBE_RE.finditer(m.body):
                    unsub_events.add(_WS_RE.sub("", em.group(1)))
        leaked = sorted(sub_events - unsub_events)
        if leaked:
            rc6_med += 1
            report.add_finding(
                "RC-6",
                "MEDIUM",
                rel,
                f"Delegate(s) `{', '.join(leaked)}` bound during setup without a matching remove in `EndPlay`/`NativeDestruct`/`Deinitialize`.",
                "Unbind every delegate in the matching teardown (`RemoveDynamic`, `Remove(Handle)`, or `RemoveAll(this)`) to prevent stale callbacks.",
            )

    report.add_check(
        "RC-6",
        "Delegate subscriptions released on teardown",
        "SKIP" if not rc6_files else "PASS",
        f"Checked {rc6_files} {GAME_MODULE} file(s) with setup functions; potential leaks={rc6_med}",
    )

    # ------------------------------------------------------------------
    # RC-7: No disabled or weakened tests
    # ------------------------------------------------------------------
    rc7_hits = 0
    for fp in test_cpp:
        cleaned = scan_ctx.stripped_cpp(fp)
        if not (
            "Disabled" in cleaned
            or "DISABLED_" in cleaned
            or "GTEST_SKIP" in cleaned
            or "AddExpectedError" in cleaned
            or "xIt" in cleaned
            or "xDescribe" in cleaned
            or "xBeforeEach" in cleaned
            or "xAfterEach" in cleaned
            or "xLatent" in cleaned
        ):
            continue
        if not DISABLED_TEST_RE.search(cleaned) and "AddExpectedError" not in cleaned:
            continue
        rel = rel_by_path[fp]
        raw_lines = scan_ctx.read_lines(fp)
        raw_len = len(raw_lines)
        for ln, line in enumerate(scan_ctx.stripped_cpp_lines(fp), start=1):
            m = DISABLED_TEST_RE.search(line) or (
                DISABLED_TEST_RE.search(raw_lines[ln - 1]) if "AddExpectedError" in line and ln - 1 < raw_len else None
            )
            if m:
                rc7_hits += 1
                report.add_finding(
                    "RC-7",
                    "HIGH",
                    f"{rel}:{ln}",
                    f"Disabled or weakened test construct detected (`{m.group(0).strip()}`).",
                    "Do not disable (`EAutomationTestFlags::Disabled`, `xIt`/`xDescribe`) or blanket-expect errors in required tests.",
                )

    report.add_check(
        "RC-7",
        "No disabled, x-prefixed, or error-swallowing tests",
        "SKIP" if not test_cpp else ("PASS" if rc7_hits == 0 else "FAIL"),
        f"Checked {len(test_cpp)} test file(s); {rc7_hits} issue(s)",
    )

    # ------------------------------------------------------------------
    # RC-8: Test-plan check ID traceability in test files
    # ------------------------------------------------------------------
    if spec_path and spec_path.is_file():
        test_roots = [p for p in ("Source", "Plugins", "tests") if (repo / p).exists()]
        all_test_files = [
            f
            for f in (scan_ctx.repo_files(paths=test_roots, exts=CPP_EXTS) if test_roots else [])
            if is_test_file(scan_ctx.rel_posix(f))
        ]
    else:
        all_test_files = []
    if spec_path and spec_path.is_file() and all_test_files:
        expected_ids = _extract_automated_check_ids(spec_path, scan_ctx)
        corpus = "\n".join(scan_ctx.read_text(f) for f in all_test_files)
        missing_ids = sorted(
            cid
            for cid in expected_ids
            if not re.search(rf"(?<![A-Za-z0-9_-]){re.escape(cid)}(?![A-Za-z0-9_-])", corpus)
        )
        if missing_ids:
            report.add_finding(
                "RC-8",
                "MEDIUM",
                spec_path.name,
                f"Test-plan check ID(s) not referenced in test files: {', '.join(missing_ids)}.",
                "Reference each test-plan check ID (e.g. `T-CORE-01`) in its corresponding test name or comment.",
            )
            report.add_check(
                "RC-8",
                "Test-plan check IDs traceable in test source",
                "PASS",
                f"{len(expected_ids) - len(missing_ids)}/{len(expected_ids)} referenced (missing reported as Medium)",
            )
        else:
            report.add_check(
                "RC-8",
                "Test-plan check IDs traceable in test source",
                "PASS",
                f"All {len(expected_ids)} automated check ID(s) referenced",
            )
    else:
        reason = "No --spec provided" if not spec_path else "No test files found under Source/**/Tests/"
        report.add_check("RC-8", "Test-plan check IDs traceable in test source", "SKIP", reason)

    # ------------------------------------------------------------------
    # RC-9: Optional focused test execution
    # ------------------------------------------------------------------
    if not run_tests:
        report.add_check("RC-9", "Focused test execution", "SKIP", "Not requested (pass --run-tests to execute)")
    else:
        import shutil
        import sys

        verify_script = repo / "tools" / "verify-all.sh"
        uprojects = sorted(repo.glob("*.uproject"))
        editor_cmd = os.environ.get("UE_EDITOR_CMD", "")
        qg_tests_dir = repo / "quality-gates" / "tests"
        if suite and verify_script.is_file():
            bash_bin = "bash"
            if os.name == "nt":
                for cand in (
                    r"C:\Program Files\Git\bin\bash.exe",
                    r"C:\Program Files\Git\usr\bin\bash.exe",
                    shutil.which("bash") or "",
                ):
                    if cand and Path(cand).is_file() and "system32" not in cand.lower():
                        bash_bin = cand
                        break
            cmd = [bash_bin, str(verify_script), "--suite", suite]
            if test_filter:
                cmd.extend(["--filter", test_filter])
        elif editor_cmd and uprojects:
            automation_filter = test_filter or "Murim"
            cmd = [
                editor_cmd,
                str(uprojects[0]),
                f"-ExecCmds=Automation RunTests {automation_filter}; Quit",
                "-TestExit=Automation Test Queue Empty",
                "-unattended",
                "-nullrhi",
                "-nosound",
                "-nosplash",
                "-stdout",
            ]
        elif qg_tests_dir.is_dir():
            cmd = [sys.executable, "-m", "unittest", "discover", "-s", str(qg_tests_dir)]
            if test_filter:
                cmd.extend(["-k", test_filter])
        else:
            report.add_blocked(
                "No test runner for `--run-tests`: need `tools/verify-all.sh` with `--suite`, `UE_EDITOR_CMD` "
                "(path to UnrealEditor-Cmd) and a `*.uproject`, or `quality-gates/tests/`."
            )
            report.add_check("RC-9", "Focused test execution", "BLOCKED", "Test runner not found")
            report.apply_waivers(waivers)
            report.duration_ms = (time.perf_counter() - t0) * 1000.0
            return report

        code, out, err = run_cmd(cmd, cwd=repo)
        if code == 127:
            report.add_blocked(f"Test runner binary unavailable: {err.strip()}")
            report.add_check("RC-9", "Focused test execution", "BLOCKED", err.strip())
        elif code != 0:
            snippet = (out + "\n" + err).strip().splitlines()[-5:]
            report.add_finding(
                "RC-9",
                "HIGH",
                " ".join(cmd),
                f"Focused test command failed with exit code {code}: {' | '.join(snippet)}",
                "Fix the failing test(s) and re-run focused verification.",
            )
            report.add_check("RC-9", "Focused test execution", "FAIL", f"Exit code {code}: `{' '.join(cmd)}`")
        else:
            report.add_check("RC-9", "Focused test execution", "PASS", f"Exit code 0: `{' '.join(cmd)}`")

    report.apply_waivers(waivers)
    report.duration_ms = (time.perf_counter() - t0) * 1000.0
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Code Correctness & Maintainability Gate")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--base", default=None, help="Base git revision for diff scan")
    parser.add_argument("--head", default=None, help="Head git revision for diff scan")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit file/directory paths to scan")
    parser.add_argument("--spec", default=None, type=Path, help="Optional technical spec for test-plan check traceability")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--run-tests", action="store_true", help="Execute focused tests")
    parser.add_argument("--suite", default=None, help="Focused suite name for tools/verify-all.sh")
    parser.add_argument("--filter", dest="test_filter", default=None, help="Test filter (verify-all.sh filter or UE Automation test prefix)")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    report = run_correctness_maintainability_gate(
        repo=args.repo.resolve(),
        base=args.base,
        head=args.head,
        paths=args.paths,
        spec_path=args.spec.resolve() if args.spec else None,
        decisions_path=args.decisions,
        run_tests=args.run_tests,
        suite=args.suite,
        test_filter=args.test_filter,
    )
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.to_markdown())
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
