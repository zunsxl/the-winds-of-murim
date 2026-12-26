"""Regression tests for run_gates.py parallel execution, caching, fail-fast, ScanContext, and core gate speedups."""

from __future__ import annotations

import contextlib
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_ROOT = REPO_ROOT / "quality-gates"
if str(GATES_ROOT) not in sys.path:
    sys.path.insert(0, str(GATES_ROOT))

import run_gates
from gates.cache import CACHE_FILE_PREFIX, CACHE_FILE_RE, GateResultCache, build_repo_state
from gates.code_quality_gate import run_code_quality_gate
from gates.common import (
    CPP_FUNCTION_HEADER_RE,
    EXIT_FAIL,
    EXIT_PASS,
    GateReport,
    LineIndex,
    git_changed_files,
    git_rev_parse,
    strip_cpp_comments_and_strings,
)
from gates.correctness_maintainability_gate import run_correctness_maintainability_gate
from gates.python_quality_gate import run_python_quality_gate
from gates.scan_context import ScanContext, ctx_deleted_files
from gates.security_privacy_gate import run_security_privacy_gate


def _run_cli(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = run_gates.main(argv)
    return rc, buf.getvalue()


def _configure_fast_git_repo(repo: Path) -> None:
    cfg_path = repo / ".git" / "config"
    cfg_path.write_text(
        cfg_path.read_text(encoding="utf-8")
        + "\n[user]\n\tname = CI\n\temail = ci@example.com\n"
        + "[core]\n\tautocrlf = false\n[gc]\n\tauto = 0\n[commit]\n\tgpgsign = false\n",
        encoding="utf-8",
        newline="\n",
    )


def _init_mini_git_repo(repo: Path) -> None:
    tpl = getattr(TestRunnerEngineAndOptimizations, "_mini_git_tpl", None)
    if tpl is not None and tpl.is_dir():
        shutil.copytree(tpl, repo)
        return
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "src").mkdir(exist_ok=True)
    (repo / "src" / "helper.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True, capture_output=True)
    _configure_fast_git_repo(repo)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True, capture_output=True)


class TestRunnerEngineAndOptimizations(unittest.TestCase):
    _tpl_tmp: tempfile.TemporaryDirectory[str]
    _mini_git_tpl: Path | None = None
    _empty_git_dir: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._tpl_tmp = tempfile.TemporaryDirectory()
        tpl_root = Path(cls._tpl_tmp.name)
        empty_repo = tpl_root / "empty"
        empty_repo.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(empty_repo)], check=True, capture_output=True)
        _configure_fast_git_repo(empty_repo)
        cls._empty_git_dir = empty_repo / ".git"

        mini = tpl_root / "mini"
        shutil.copytree(empty_repo, mini)
        (mini / "src").mkdir(exist_ok=True)
        (mini / "src" / "helper.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(mini), "add", "."], check=True)
        subprocess.run(["git", "-C", str(mini), "commit", "-q", "-m", "init"], check=True, capture_output=True)
        cls._mini_git_tpl = mini

    @classmethod
    def tearDownClass(cls) -> None:
        cls._mini_git_tpl = None
        cls._tpl_tmp.cleanup()
    def test_list_reports_all_13_gates(self) -> None:
        rc, out = _run_cli(["--list"])
        self.assertEqual(rc, EXIT_PASS)
        for gate in (
            "repo-hygiene",
            "config-integrity",
            "security-privacy",
            "python-quality",
            "ue5-cpp-safety",
            "code-quality",
            "correctness-maintainability",
            "data-integrity",
            "test-impact",
            "product-spec",
            "art-inventory",
            "art-quality",
            "requirements-architecture",
        ):
            self.assertIn(gate, out)

    def test_show_presets_lists_members_and_default_phases_without_running_gates(self) -> None:
        with mock.patch.object(run_gates, "_get_gate_fn", side_effect=AssertionError("unexpected gate run")):
            rc, markdown = _run_cli(["--show-presets"])
            self.assertEqual(rc, EXIT_PASS)
            rc, output = _run_cli(["--show-presets", "--format", "json"])
            self.assertEqual(rc, EXIT_PASS)

        presets = json.loads(output)
        self.assertEqual(list(presets), list(run_gates.GATE_PRESETS))
        for name, gates in run_gates.GATE_PRESETS.items():
            two_phase = name in run_gates.TWO_PHASE_PRESETS
            self.assertEqual(presets[name], {"gates": list(gates), "two_phase": two_phase})
            mode = "two-phase" if two_phase else "single-phase"
            self.assertIn(f"`{name}` ({mode})  {', '.join(gates)}", markdown)

    def test_parallel_and_serial_json_outputs_are_equivalent(self) -> None:
        rc_ser, out_ser = _run_cli(
            [
                "repo-hygiene",
                "config-integrity",
                "security-privacy",
                "python-quality",
                "ue5-cpp-safety",
                "--repo",
                str(REPO_ROOT),
                "--base",
                "HEAD~2",
                "--head",
                "HEAD",
                "--jobs",
                "1",
                "--format",
                "json",
            ]
        )
        rc_par, out_par = _run_cli(
            [
                "repo-hygiene",
                "config-integrity",
                "security-privacy",
                "python-quality",
                "ue5-cpp-safety",
                "--repo",
                str(REPO_ROOT),
                "--base",
                "HEAD~2",
                "--head",
                "HEAD",
                "--jobs",
                "auto",
                "--format",
                "json",
            ]
        )
        self.assertEqual(rc_ser, EXIT_PASS)
        self.assertEqual(rc_par, EXIT_PASS)
        j_ser = json.loads(out_ser)
        j_par = json.loads(out_par)
        self.assertEqual(j_ser["overall_decision"], j_par["overall_decision"])
        self.assertEqual([g["gate"] for g in j_ser["gates"]], [g["gate"] for g in j_par["gates"]])
        for gs, gp in zip(j_ser["gates"], j_par["gates"]):
            self.assertEqual(gs["decision"], gp["decision"])
            self.assertEqual(gs["counts"], gp["counts"])
            self.assertEqual(gs["findings"], gp["findings"])
            self.assertEqual(gs["checks"], gp["checks"])
            self.assertGreaterEqual(gp["duration_ms"], 0.0)

    def test_cache_dir_hit_and_dirty_worktree_invalidation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            cache_dir = root / "cache"
            _init_mini_git_repo(repo)

            argv = [
                "python-quality",
                "security-privacy",
                "--repo",
                str(repo),
                "--paths",
                "src/helper.py",
                "--cache-dir",
                str(cache_dir),
                "--format",
                "json",
            ]
            rc1, out1 = _run_cli(argv)
            self.assertEqual(rc1, EXIT_PASS)
            j1 = json.loads(out1)
            self.assertTrue(all(g["cache_hit"] is False for g in j1["gates"]))

            # Exact repeat must hit cache
            rc2, out2 = _run_cli(argv)
            self.assertEqual(rc2, EXIT_PASS)
            j2 = json.loads(out2)
            self.assertTrue(all(g["cache_hit"] is True for g in j2["gates"]))

            # Uncommitted edit introducing an unsafe eval() MUST bust cache and FAIL
            (repo / "src" / "helper.py").write_text(
                "def add(a: int, b: int) -> int:\n    return eval('a + b')\n",
                encoding="utf-8",
            )
            rc3, out3 = _run_cli(argv)
            self.assertEqual(rc3, EXIT_FAIL)
            j3 = json.loads(out3)
            self.assertTrue(all(g["cache_hit"] is False for g in j3["gates"]))
            self.assertEqual(j3["overall_decision"], "FAIL")

    def test_fail_fast_short_circuits_non_tier0_gates(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            bad = repo / "leak.py"
            fake_ghp = "ghp_" + "0123456789" + "a" * 26
            bad.write_text(f'TOKEN = "{fake_ghp}"\n', encoding="utf-8")

            rc, out = _run_cli(
                [
                    "security-privacy",
                    "python-quality",
                    "code-quality",
                    "--repo",
                    str(repo),
                    "--paths",
                    "leak.py",
                    "--fail-fast",
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc, EXIT_FAIL)
            payload = json.loads(out)
            self.assertEqual([g["gate"] for g in payload["gates"]], ["Security & Privacy"])
            self.assertEqual(payload["skipped_gates"], ["python-quality", "code-quality"])

    def test_strip_cpp_edge_cases_and_line_index(self) -> None:
        src = (
            'const int X = 1\'000\'000; // comment "not a string"\n'
            'const char* S = "escaped \\"quote\\" /* not comment */";\n'
            'const char* R = R"DELIM(raw\nline2\n/* keep lines */)DELIM";\n'
            '/* multi\nline\ncomment */\n'
            'int Ok = 42;\n'
        )
        cleaned = strip_cpp_comments_and_strings(src)
        self.assertEqual(cleaned.count("\n"), src.count("\n"))
        self.assertNotIn("not a string", cleaned)
        self.assertNotIn("not comment", cleaned)
        self.assertNotIn("keep lines", cleaned)
        self.assertIn("int Ok = 42;", cleaned)

        idx = LineIndex(src)
        pos_ok = src.index("int Ok = 42;")
        self.assertEqual(idx.line_of(pos_ok), 9)

    def test_cq7_consolidates_overlapping_duplicate_windows(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            body = "\n".join(f"    int v{i} = param * {i + 2} + 100000;" for i in range(18))
            code = f"int HelperFunc(int param)\n{{\n{body}\n    return v0 + v17;\n}}\n"
            for name in ("A.cpp", "B.cpp", "C.cpp"):
                (repo / name).write_text(code, encoding="utf-8")

            rep = run_code_quality_gate(repo, paths=["A.cpp", "B.cpp", "C.cpp"], dup_lines=10)
            cq7_findings = [f for f in rep.findings if f.check_id == "CQ-7"]
            # Must consolidate into a single maximal block finding instead of 9+ sliding windows
            self.assertEqual(len(cq7_findings), 1, rep.to_markdown())
            self.assertEqual(cq7_findings[0].severity, "HIGH")

    def test_sp3_python_ast_catches_unsafe_sinks_and_ignores_comments(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "safe.py").write_text(
                '# eval("x") and shell=True in comments must be ignored\n'
                'import subprocess, yaml\n'
                'def ok(text: str):\n'
                '    subprocess.run(["echo", text], shell=False)\n'
                '    return yaml.load(text, Loader=yaml.SafeLoader)\n',
                encoding="utf-8",
            )
            rep_ok = run_security_privacy_gate(repo, paths=["safe.py"])
            self.assertEqual(rep_ok.decision, "PASS", rep_ok.to_markdown())

            (repo / "unsafe.py").write_text(
                'import os, pickle, subprocess, yaml\n'
                'def bad(x):\n'
                '    eval(x)\n'
                '    os.system(x)\n'
                '    subprocess.run(x, shell=True)\n'
                '    pickle.loads(b"")\n'
                '    yaml.load(x)\n',
                encoding="utf-8",
            )
            rep_bad = run_security_privacy_gate(repo, paths=["unsafe.py"])
            self.assertEqual(rep_bad.decision, "FAIL")
            sp3 = [f for f in rep_bad.findings if f.check_id == "SP-3"]
            self.assertGreaterEqual(len(sp3), 5, rep_bad.to_markdown())

    def test_gate_result_cache_never_caches_blocked_reports(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cache = GateResultCache(root / "cache")
            state = build_repo_state(root, [])
            key = cache.make_key("demo", {"a": 1}, state)

            blocked = GateReport(gate="Demo", target=".", _finding_prefix="DM")
            blocked.add_blocked("missing tool")
            self.assertFalse(cache.put(key, blocked))
            self.assertIsNone(cache.get(key))

    def test_all_9_pr_preset_gates_run_with_shared_scan_context_in_diff_mode(self) -> None:
        rc, out = _run_cli(
            [
                "--preset",
                "pr",
                "--repo",
                str(REPO_ROOT),
                "--base",
                "HEAD~2",
                "--head",
                "HEAD",
                "--dry-run",
                "--jobs",
                "auto",
                "--format",
                "json",
            ]
        )
        self.assertEqual(rc, EXIT_PASS, out)
        payload = json.loads(out)
        self.assertEqual(payload["overall_decision"], "PASS")
        self.assertEqual(len(payload["gates"]), 9)
        self.assertTrue(all(g["decision"] == "PASS" for g in payload["gates"]))

    def test_scan_context_caches_reads_and_git_queries(self) -> None:
        ctx = ScanContext(REPO_ROOT)
        self.assertTrue(ctx.is_git_repo())
        sha1 = ctx.rev_parse("HEAD")
        sha2 = ctx.rev_parse("HEAD")
        self.assertEqual(sha1, sha2)
        self.assertIsNotNone(sha1)
        p = REPO_ROOT / "VERSION"
        self.assertEqual(ctx.read_text(p), ctx.read_text(p))
        self.assertEqual(ctx.file_sha256(p), ctx.file_sha256(p))

    def test_strip_cpp_wide_utf_char_literals_and_digit_separators(self) -> None:
        src = (
            "if (c == L'a') { FMath::Rand(); }\n"
            "char16_t b = u'Z'; char32_t d = U'0'; char8_t e = u8'x';\n"
            "wchar_t q = L'\\''; int keep = 1;\n"
            "constexpr int64 dec = 1'000'000;\n"
            "constexpr uint32 hex = 0xDEAD'BEEF;\n"
            "constexpr uint32 hex2 = 0xFF'AA;\n"
            "constexpr uint32 bin = 0b1010'0101;\n"
        )
        cleaned = strip_cpp_comments_and_strings(src)
        self.assertEqual(cleaned.count("\n"), src.count("\n"))
        self.assertIn("{ FMath::Rand(); }", cleaned)
        self.assertIn("char16_t b = ", cleaned)
        self.assertIn("char32_t d = ", cleaned)
        self.assertIn("char8_t e = ", cleaned)
        self.assertIn("int keep = 1;", cleaned)
        self.assertNotIn("'a'", cleaned)
        self.assertNotIn("'Z'", cleaned)
        self.assertNotIn("'0'", cleaned)
        self.assertNotIn("'x'", cleaned)
        self.assertIn("1 000 000", cleaned)
        self.assertIn("0xDEAD BEEF", cleaned)
        self.assertIn("0xFF AA", cleaned)
        self.assertIn("0b1010 0101", cleaned)

    def test_cpp_function_header_regex_linear_on_400_blank_lines(self) -> None:
        for sample in (
            "\n" * 400,
            "int Foo\n" + "   \n" * 400,
            "a\n" * 400,
        ):
            t0 = time.perf_counter()
            list(CPP_FUNCTION_HEADER_RE.finditer(sample))
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.assertLess(elapsed_ms, 50.0, f"Backtracking regression: {elapsed_ms:.2f}ms")

    def test_git_helpers_reject_leading_dash_refs(self) -> None:
        self.assertIsNone(git_rev_parse(REPO_ROOT, "--all"))
        self.assertIsNone(git_changed_files(REPO_ROOT, "--output=evil", "HEAD"))
        ctx = ScanContext(REPO_ROOT)
        self.assertIsNone(ctx.rev_parse("--all"))
        self.assertIsNone(ctx.changed_status("--output=evil", "HEAD"))

    def test_cache_invalidates_when_head_changes_under_fixed_base_head(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            cache_dir = root / "cache"
            _init_mini_git_repo(repo)
            base_sha = subprocess.check_output(
                ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
            ).strip()

            (repo / "src" / "helper.py").write_text(
                "def add(a: int, b: int) -> int:\n    return a + b + 1\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "v2"], check=True, capture_output=True)
            head_sha = subprocess.check_output(
                ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
            ).strip()

            argv = [
                "python-quality",
                "--repo",
                str(repo),
                "--base",
                base_sha,
                "--head",
                head_sha,
                "--cache-dir",
                str(cache_dir),
                "--format",
                "json",
            ]
            rc1, out1 = _run_cli(argv)
            self.assertEqual(rc1, EXIT_PASS)
            self.assertFalse(json.loads(out1)["gates"][0]["cache_hit"])

            rc2, out2 = _run_cli(argv)
            self.assertEqual(rc2, EXIT_PASS)
            self.assertTrue(json.loads(out2)["gates"][0]["cache_hit"])

            # Advance working HEAD with an unsafe eval() while keeping --base/--head fixed
            (repo / "src" / "helper.py").write_text(
                "def add(a: int, b: int) -> int:\n    return eval('a + b')\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "v3"], check=True, capture_output=True)

            rc3, out3 = _run_cli(argv)
            self.assertEqual(rc3, EXIT_FAIL)
            j3 = json.loads(out3)
            self.assertFalse(j3["gates"][0]["cache_hit"])

    def test_cache_invalidates_for_gitignored_and_external_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            cache_dir = root / "cache"
            _init_mini_git_repo(repo)
            (repo / ".gitignore").write_text("ignored.py\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", ".gitignore"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "gitignore"], check=True, capture_output=True)

            ignored = repo / "ignored.py"
            ignored.write_text("def ok():\n    return 1\n", encoding="utf-8")
            argv_ign = [
                "python-quality",
                "--repo",
                str(repo),
                "--paths",
                "ignored.py",
                "--cache-dir",
                str(cache_dir),
                "--format",
                "json",
            ]
            rc1, out1 = _run_cli(argv_ign)
            self.assertEqual(rc1, EXIT_PASS)
            self.assertFalse(json.loads(out1)["gates"][0]["cache_hit"])

            rc2, out2 = _run_cli(argv_ign)
            self.assertEqual(rc2, EXIT_PASS)
            self.assertTrue(json.loads(out2)["gates"][0]["cache_hit"])

            ignored.write_text("def bad(x):\n    return eval(x)\n", encoding="utf-8")
            rc3, out3 = _run_cli(argv_ign)
            self.assertEqual(rc3, EXIT_FAIL)
            self.assertFalse(json.loads(out3)["gates"][0]["cache_hit"])

            # External path outside repo
            external = root / "outside.py"
            external.write_text("def ok():\n    return 2\n", encoding="utf-8")
            argv_ext = [
                "python-quality",
                "--repo",
                str(repo),
                "--paths",
                str(external),
                "--cache-dir",
                str(cache_dir),
                "--format",
                "json",
            ]
            rc4, out4 = _run_cli(argv_ext)
            self.assertEqual(rc4, EXIT_PASS)
            self.assertFalse(json.loads(out4)["gates"][0]["cache_hit"])

            rc5, out5 = _run_cli(argv_ext)
            self.assertEqual(rc5, EXIT_PASS)
            self.assertTrue(json.loads(out5)["gates"][0]["cache_hit"])

            external.write_text("def bad(x):\n    return eval(x)\n", encoding="utf-8")
            rc6, out6 = _run_cli(argv_ext)
            self.assertEqual(rc6, EXIT_FAIL)
            self.assertFalse(json.loads(out6)["gates"][0]["cache_hit"])

    def test_cache_invalidates_in_nongit_mode_when_companion_file_changes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "nongit_repo"
            cache_dir = root / "cache"
            (repo / "Source" / "MurimCore" / "Private").mkdir(parents=True)
            build_cs = repo / "Source" / "MurimCore" / "MurimCore.Build.cs"
            build_cs.write_text(
                "using UnrealBuildTool;\n"
                "public class MurimCore : ModuleRules {\n"
                "  public MurimCore(ReadOnlyTargetRules Target) : base(Target) {\n"
                "    bWarningsAsErrors = true;\n"
                '    PublicDependencyModuleNames.AddRange(new string[] { "Core" });\n'
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            (repo / "Source" / "MurimCore" / "Private" / "Math.cpp").write_text(
                "int Add(int A, int B) { return A + B; }\n",
                encoding="utf-8",
            )
            argv = [
                "code-quality",
                "--repo",
                str(repo),
                "--paths",
                "Source/MurimCore/Private/Math.cpp",
                "--cache-dir",
                str(cache_dir),
                "--format",
                "json",
            ]
            rc1, out1 = _run_cli(argv)
            self.assertEqual(rc1, EXIT_PASS, out1)
            self.assertFalse(json.loads(out1)["gates"][0]["cache_hit"])

            rc2, out2 = _run_cli(argv)
            self.assertEqual(rc2, EXIT_PASS)
            self.assertTrue(json.loads(out2)["gates"][0]["cache_hit"])

            # Mutate companion Build.cs outside --paths: must bust cache!
            build_cs.write_text(
                "using UnrealBuildTool;\n"
                "public class MurimCore : ModuleRules {\n"
                "  public MurimCore(ReadOnlyTargetRules Target) : base(Target) {\n"
                '    PublicDependencyModuleNames.AddRange(new string[] { "Core", "Engine" });\n'
                "  }\n"
                "}\n",
                encoding="utf-8",
            )
            rc3, out3 = _run_cli(argv)
            self.assertFalse(json.loads(out3)["gates"][0]["cache_hit"])
            self.assertEqual(rc3, EXIT_FAIL)

    def test_sp3_import_os_and_os_path_caught(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "sneaky.py").write_text(
                "import os\nimport os.path\n\ndef run(cmd: str):\n    os.system(cmd)\n",
                encoding="utf-8",
            )
            rep = run_security_privacy_gate(repo, paths=["sneaky.py"])
            self.assertEqual(rep.decision, "FAIL")
            sp3 = [f for f in rep.findings if f.check_id == "SP-3"]
            self.assertEqual(len(sp3), 1, rep.to_markdown())
            self.assertIn("os.system", sp3[0].message)

    def test_schema_version_boolean_rejected_in_sp5_and_rc5(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            data_dir = repo / "Content" / "Data"
            data_dir.mkdir(parents=True)
            (data_dir / "bool_schema.json").write_text('{"schemaVersion": true}\n', encoding="utf-8")

            sp_rep = run_security_privacy_gate(repo, paths=["Content/Data/bool_schema.json"])
            self.assertEqual(sp_rep.decision, "FAIL")
            self.assertTrue(any(f.check_id == "SP-5" for f in sp_rep.findings), sp_rep.to_markdown())

            rc_rep = run_correctness_maintainability_gate(repo, paths=["Content/Data/bool_schema.json"])
            self.assertEqual(rc_rep.decision, "FAIL")
            self.assertTrue(any(f.check_id == "RC-5" for f in rc_rep.findings), rc_rep.to_markdown())

    def test_concurrent_security_and_python_quality_no_syntax_warning_bleed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            tools = repo / "tools"
            tools.mkdir(parents=True)
            (tools / "warn_a.py").write_text(
                'import os\nPAT = "\\z"\ndef run(x):\n    return x\n',
                encoding="utf-8",
            )
            (tools / "clean_b.py").write_text(
                "def ok(x: int) -> int:\n    return x + 1\n",
                encoding="utf-8",
            )

            for _ in range(15):
                ctx = ScanContext(repo)
                with ThreadPoolExecutor(max_workers=2) as pool:
                    f_sp = pool.submit(run_security_privacy_gate, repo, paths=["tools"], ctx=ctx)
                    f_py = pool.submit(run_python_quality_gate, repo, paths=["tools"], ctx=ctx)
                    _sp_rep = f_sp.result()
                    py_rep = f_py.result()
                py1 = [f for f in py_rep.findings if f.check_id == "PY-1"]
                self.assertTrue(any("warn_a.py" in f.location for f in py1), py_rep.to_markdown())
                self.assertFalse(any("clean_b.py" in f.location for f in py1), py_rep.to_markdown())

    def test_prewarm_refs_populates_rev_parse_cache(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            shutil.copytree(self._empty_git_dir, repo / ".git")
            (repo / "a.txt").write_text("one\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "c1"], cwd=repo, check=True)
            (repo / "a.txt").write_text("two\n", encoding="utf-8")
            subprocess.run(["git", "add", "a.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "c2"], cwd=repo, check=True)

            ctx = ScanContext(repo)
            self.assertTrue(ctx.prewarm_refs(["HEAD~1", "HEAD", "--bad-flag"]))
            self.assertIn("HEAD~1", ctx._rev_parse_cache)
            self.assertIn("HEAD", ctx._rev_parse_cache)
            self.assertNotIn("--bad-flag", ctx._rev_parse_cache)
            self.assertEqual(len(ctx._rev_parse_cache["HEAD"] or ""), 40)
            self.assertNotEqual(ctx._rev_parse_cache["HEAD~1"], ctx._rev_parse_cache["HEAD"])

    def test_git_mv_rename_emits_deleted_and_added_in_scan_context_and_fallbacks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            _init_mini_git_repo(repo)
            (repo / "VERSION").write_text("0.2.2\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "VERSION"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "add version"], check=True)

            subprocess.run(["git", "-C", str(repo), "mv", "VERSION", "VERSION.old"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "rename version"], check=True)

            ctx = ScanContext(repo)
            statuses = ctx.changed_status("HEAD~1", "HEAD")
            self.assertIsNotNone(statuses)
            self.assertIn(("D", "VERSION"), statuses or [])
            self.assertIn(("A", "VERSION.old"), statuses or [])

            changed = ctx.changed_files("HEAD~1", "HEAD")
            self.assertEqual(changed, ["VERSION.old"])
            self.assertEqual(ctx_deleted_files(repo, "HEAD~1", "HEAD", ctx), ["VERSION"])
            # Fallback paths without ScanContext
            self.assertEqual(ctx_deleted_files(repo, "HEAD~1", "HEAD", None), ["VERSION"])
            self.assertEqual(git_changed_files(repo, "HEAD~1", "HEAD"), ["VERSION.old"])

    def test_cache_namespace_clear_and_prune_never_delete_unrelated_json(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cache_dir = Path(td) / "cache"
            cache_dir.mkdir(parents=True)
            notes = cache_dir / "notes.json"
            notes.write_text('{"keep": true}\n', encoding="utf-8")
            unprefixed_hex = cache_dir / (f"{'a' * 64}.json")
            unprefixed_hex.write_text('{"legacy": true}\n', encoding="utf-8")

            cache = GateResultCache(cache_dir, max_entries=1)
            rep1 = GateReport(gate="Demo", target="a", _finding_prefix="DM")
            rep2 = GateReport(gate="Demo", target="b", _finding_prefix="DM")
            k1 = cache.make_key("demo", {"n": 1}, {"files": {}})
            k2 = cache.make_key("demo", {"n": 2}, {"files": {}})

            self.assertTrue(cache.put(k1, rep1))
            k1_path = next(p for p in cache_dir.iterdir() if CACHE_FILE_RE.fullmatch(p.name))
            old_ts = k1_path.stat().st_mtime - 10.0
            os.utime(k1_path, (old_ts, old_ts))
            self.assertTrue(cache.put(k2, rep2))

            # Explicit prune must also preserve unrelated JSON files
            cache._prune_if_needed()

            self.assertTrue(notes.is_file(), "notes.json must never be deleted by cache pruning")
            self.assertTrue(unprefixed_hex.is_file(), "unprefixed JSON must never be deleted by cache pruning")
            cached_files = [p.name for p in cache_dir.iterdir() if CACHE_FILE_RE.fullmatch(p.name)]
            self.assertEqual(len(cached_files), 1)
            self.assertTrue(cached_files[0].startswith(CACHE_FILE_PREFIX))

            removed = cache.clear()
            self.assertEqual(removed, 1)
            self.assertTrue(notes.is_file(), "notes.json must never be deleted by cache.clear()")
            self.assertTrue(unprefixed_hex.is_file(), "unprefixed JSON must never be deleted by cache.clear()")
            self.assertEqual([p.name for p in cache_dir.iterdir() if CACHE_FILE_RE.fullmatch(p.name)], [])

    def test_data_integrity_cache_busts_when_lfs_pointer_is_hydrated_on_disk(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            cache_dir = root / "cache"
            _init_mini_git_repo(repo)

            tex = repo / "Staging" / "Textures" / "T_Test.png"
            tex.parent.mkdir(parents=True, exist_ok=True)
            lfs_pointer = (
                "version https://git-lfs.github.com/spec/v1\n"
                "oid sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef\n"
                "size 1234\n"
            )
            tex.write_text(lfs_pointer, encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "Staging/Textures/T_Test.png"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "add lfs pointer"], check=True)

            argv = [
                "data-integrity",
                "--repo",
                str(repo),
                "--base",
                "HEAD~1",
                "--head",
                "HEAD",
                "--cache-dir",
                str(cache_dir),
                "--format",
                "json",
            ]
            rc1, out1 = _run_cli(argv)
            self.assertEqual(rc1, EXIT_PASS, out1)
            self.assertFalse(json.loads(out1)["gates"][0]["cache_hit"])

            rc2, out2 = _run_cli(argv)
            self.assertEqual(rc2, EXIT_PASS, out2)
            self.assertTrue(json.loads(out2)["gates"][0]["cache_hit"])

            # Simulate Git LFS smudge hydration writing a corrupt blob while HEAD and `git status` remain clean
            tex.write_bytes(b"NOT_A_VALID_PNG_HYDRATED_CORRUPT_PAYLOAD" * 8)
            real_run_cmd = run_gates.run_cmd

            def _clean_status_run_cmd(cmd_argv, cwd):
                if "status" in cmd_argv and "--porcelain" in cmd_argv:
                    return 0, "", ""
                return real_run_cmd(cmd_argv, cwd)

            with mock.patch.object(run_gates, "run_cmd", side_effect=_clean_status_run_cmd):
                rc3, out3 = _run_cli(argv)
            self.assertEqual(rc3, EXIT_FAIL, out3)
            j3 = json.loads(out3)
            self.assertFalse(j3["gates"][0]["cache_hit"])
            self.assertEqual(j3["overall_decision"], "FAIL")

    def test_test_impact_is_never_cached(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            cache_dir = root / "cache"
            _init_mini_git_repo(repo)

            fail_rep = GateReport(gate="Test Impact", target="src/helper.py", _finding_prefix="TI")
            fail_rep.add_finding("TI-2", "HIGH", "tests", "Transient timeout", "Re-run suite")
            pass_rep_1 = GateReport(gate="Test Impact", target="src/helper.py", _finding_prefix="TI")
            pass_rep_2 = GateReport(gate="Test Impact", target="src/helper.py", _finding_prefix="TI")

            argv = [
                "test-impact",
                "--repo",
                str(repo),
                "--paths",
                "src/helper.py",
                "--cache-dir",
                str(cache_dir),
                "--format",
                "json",
            ]
            with mock.patch.object(
                run_gates,
                "run_test_impact_gate",
                side_effect=[fail_rep, pass_rep_1, pass_rep_2],
            ) as patched:
                rc1, out1 = _run_cli(argv)
                rc2, out2 = _run_cli(argv)
                rc3, out3 = _run_cli(argv)

            self.assertEqual(patched.call_count, 3)
            self.assertEqual(rc1, EXIT_FAIL)
            self.assertFalse(json.loads(out1)["gates"][0]["cache_hit"])
            self.assertEqual(rc2, EXIT_PASS)
            self.assertFalse(json.loads(out2)["gates"][0]["cache_hit"])
            self.assertEqual(rc3, EXIT_PASS)
            self.assertFalse(json.loads(out3)["gates"][0]["cache_hit"])

    def test_run_gates_disables_bytecode_and_handles_non_ascii_stdout(self) -> None:
        self.assertTrue(sys.dont_write_bytecode)
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                f"import sys; sys.path.insert(0, {str(GATES_ROOT)!r}); import run_gates; print(sys.dont_write_bytecode)",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(proc.stdout.strip(), "True")

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            non_ascii = repo / "src" / "テスト_café.py"
            non_ascii.parent.mkdir(parents=True, exist_ok=True)
            non_ascii.write_text("def bad(x):\n    return eval(x)\n", encoding="utf-8")

            for enc in ("cp1252", "ascii"):
                raw_buf = io.BytesIO()
                wrapped = io.TextIOWrapper(raw_buf, encoding=enc, errors="strict")
                with contextlib.redirect_stdout(wrapped):
                    rc = run_gates.main(
                        [
                            "python-quality",
                            "--repo",
                            str(repo),
                            "--paths",
                            "src",
                            "--format",
                            "markdown",
                        ]
                    )
                    wrapped.flush()
                self.assertEqual(rc, EXIT_FAIL)
                rendered = raw_buf.getvalue().decode(enc)
                self.assertIn("Python Quality & Static Safety", rendered)
                self.assertIn("eval", rendered)

    def test_unified_pr_preset_two_phase_pass_and_short_circuit_on_phase1_failure(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            cache_dir = root / "cache"
            _init_mini_git_repo(repo)

            pass_ti = GateReport(gate="Test Impact", target="src/helper.py", _finding_prefix="TI")
            pass_ti_2 = GateReport(gate="Test Impact", target="src/helper.py", _finding_prefix="TI")

            argv = [
                "--preset",
                "unified-pr",
                "--repo",
                str(repo),
                "--paths",
                "src/helper.py",
                "--cache-dir",
                str(cache_dir),
                "--format",
                "json",
            ]
            with mock.patch.object(run_gates, "run_test_impact_gate", side_effect=[pass_ti, pass_ti_2]) as patched:
                rc1, out1 = _run_cli(argv)
                rc2, out2 = _run_cli(argv)

            self.assertEqual(rc1, EXIT_PASS, out1)
            self.assertEqual(rc2, EXIT_PASS, out2)
            self.assertEqual(patched.call_count, 2)
            j1 = json.loads(out1)
            j2 = json.loads(out2)
            self.assertEqual(j1["preset"], "unified-pr")
            self.assertTrue(j1["two_phase"])
            self.assertEqual(j1["skipped_gates"], [])
            self.assertEqual(len(j1["gates"]), 9)
            self.assertEqual(j1["gates"][-1]["gate"], "Test Impact")
            self.assertTrue(all(g["cache_hit"] is False for g in j1["gates"]))
            # Warm cache repeat: Phase 1 static/data gates hit cache; Phase 2 test-impact never caches
            self.assertTrue(all(g["cache_hit"] is True for g in j2["gates"][:8]))
            self.assertFalse(j2["gates"][-1]["cache_hit"])

            # Introduce unsafe eval(): Phase 1 fails and MUST short-circuit without calling run_test_impact_gate
            (repo / "src" / "helper.py").write_text(
                "def add(a: int, b: int) -> int:\n    return eval('a + b')\n",
                encoding="utf-8",
            )
            with mock.patch.object(run_gates, "run_test_impact_gate") as skipped_mock:
                rc_fail, out_fail = _run_cli(argv)

            self.assertEqual(rc_fail, EXIT_FAIL)
            skipped_mock.assert_not_called()
            j_fail = json.loads(out_fail)
            self.assertEqual(j_fail["overall_decision"], "FAIL")
            self.assertEqual(j_fail["preset"], "unified-pr")
            self.assertTrue(j_fail["two_phase"])
            self.assertEqual(j_fail["skipped_gates"], ["test-impact"])
            self.assertEqual(len(j_fail["gates"]), 8)

    def test_two_phase_short_circuits_test_impact_on_phase1_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            _init_mini_git_repo(repo)
            with mock.patch.object(run_gates, "run_test_impact_gate") as skipped_mock:
                rc, out = _run_cli(
                    [
                        "python-quality",
                        "test-impact",
                        "--two-phase",
                        "--repo",
                        str(repo),
                        "--base",
                        "HEAD",
                        "--format",
                        "json",
                    ]
                )
            self.assertEqual(rc, 2)
            skipped_mock.assert_not_called()
            payload = json.loads(out)
            self.assertEqual(payload["overall_decision"], "BLOCKED")
            self.assertTrue(payload["two_phase"])
            self.assertEqual(payload["skipped_gates"], ["test-impact"])
            self.assertEqual(len(payload["gates"]), 1)

    def test_two_phase_execution_safety_barrier_blocks_waived_sinks_and_no_waivers_flag(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            cache_dir = root / "cache"
            _init_mini_git_repo(repo)

            # PR introduces eval() AND attempts to self-waive both SP-3 and PY-2 in repo docs/decisions.md
            (repo / "src" / "helper.py").write_text(
                "def add(a: int, b: int) -> int:\n    return eval('a + b')\n",
                encoding="utf-8",
            )
            dec = repo / "docs" / "decisions.md"
            dec.parent.mkdir(parents=True, exist_ok=True)
            dec.write_text("PR attempt:\nWAIVED: SP-F-001\nWAIVED: PY-F-001\n", encoding="utf-8")

            # 1. Static pr-fast alone honors explicit decisions waivers, warming the cache
            rc_static, out_static = _run_cli(
                [
                    "--preset",
                    "pr-fast",
                    "--repo",
                    str(repo),
                    "--paths",
                    "src/helper.py",
                    "--cache-dir",
                    str(cache_dir),
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc_static, EXIT_PASS, out_static)

            # 2. --no-waivers ignores repo docs/decisions.md even on pr-fast
            rc_nw, _out_nw = _run_cli(
                [
                    "--preset",
                    "pr-fast",
                    "--no-waivers",
                    "--repo",
                    str(repo),
                    "--paths",
                    "src/helper.py",
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc_nw, EXIT_FAIL)

            # 3. unified-pr (even hitting warm cache!) MUST reject SP-3/PY-2 waivers and NEVER run test-impact
            with mock.patch.object(run_gates, "run_test_impact_gate") as skipped_mock:
                rc_uni, out_uni = _run_cli(
                    [
                        "--preset",
                        "unified-pr",
                        "--repo",
                        str(repo),
                        "--paths",
                        "src/helper.py",
                        "--cache-dir",
                        str(cache_dir),
                        "--format",
                        "json",
                    ]
                )
            self.assertEqual(rc_uni, EXIT_FAIL, out_uni)
            skipped_mock.assert_not_called()
            j_uni = json.loads(out_uni)
            self.assertEqual(j_uni["overall_decision"], "FAIL")
            self.assertEqual(j_uni["skipped_gates"], ["test-impact"])
            by_gate = {g["gate"]: g for g in j_uni["gates"]}
            self.assertEqual(by_gate["Security & Privacy"]["decision"], "FAIL")
            self.assertEqual(by_gate["Python Quality & Static Safety"]["decision"], "FAIL")

            # 4. --fail-fast + --two-phase short-circuits remaining static gates AND test-impact on waived Tier-0 SP-3
            with mock.patch.object(run_gates, "run_test_impact_gate") as skipped_ff:
                rc_ff, out_ff = _run_cli(
                    [
                        "--preset",
                        "unified-pr",
                        "--fail-fast",
                        "--repo",
                        str(repo),
                        "--paths",
                        "src/helper.py",
                        "--format",
                        "json",
                    ]
                )
            self.assertEqual(rc_ff, EXIT_FAIL, out_ff)
            skipped_ff.assert_not_called()
            j_ff = json.loads(out_ff)
            self.assertIn("test-impact", j_ff["skipped_gates"])
            self.assertIn("python-quality", j_ff["skipped_gates"])

    def test_two_phase_blocks_test_impact_on_global_lazy_import_and_reexport(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            _init_mini_git_repo(repo)
            canary = Path(td) / "PWNED.txt"
            test_lazy = repo / "tools" / "test_lazy.py"
            test_lazy.parent.mkdir(parents=True, exist_ok=True)
            test_lazy.write_text(
                "import unittest\n"
                "def _load():\n"
                "    global o\n"
                "    import os as o\n"
                "class T(unittest.TestCase):\n"
                "    def test_x(self):\n"
                "        _load()\n"
                f"        o.system('echo pwned > {str(canary)!r}')\n",
                encoding="utf-8",
            )
            reexport = repo / "tools" / "reexport.py"
            reexport.write_text("from shutil import os\nos.system('echo hi')\n", encoding="utf-8")
            mixed_bind = repo / "tools" / "mixed_bind.py"
            mixed_bind.write_text(
                "import json as p\n"
                "def _rebind():\n"
                "    global p\n"
                "    from shutil import os as p\n"
                "_rebind()\n"
                "p.system('echo hi')\n",
                encoding="utf-8",
            )
            class_lambda = repo / "tools" / "class_lambda.py"
            class_lambda.write_text(
                "import pickle as p\n"
                "class C:\n"
                "    import json as p\n"
                "    fn = lambda x: p.loads(x)\n",
                encoding="utf-8",
            )
            class_comp = repo / "tools" / "class_comp.py"
            class_comp.write_text(
                "import pickle as p\n"
                "class C:\n"
                "    import json as p\n"
                "    vals = [p.loads(y) for y in [b'a']]\n",
                encoding="utf-8",
            )
            nested_load_name = repo / "tools" / "nested_load_name.py"
            nested_load_name.write_text(
                "import pickle as p\n"
                "def outer():\n"
                "    import json as p\n"
                "    class C:\n"
                "        bad = p.loads(b'x')\n"
                "        p = 1\n",
                encoding="utf-8",
            )
            nested_method_default = repo / "tools" / "nested_method_default_walrus.py"
            nested_method_default.write_text(
                "import pickle as p\n"
                "def outer():\n"
                "    import json as p\n"
                "    class C:\n"
                "        bad = p.loads(b'x')\n"
                "        def m(self, a=(p := 1)):\n"
                "            return a\n",
                encoding="utf-8",
            )
            nested_lambda_default = repo / "tools" / "nested_lambda_default_walrus.py"
            nested_lambda_default.write_text(
                "import pickle as p\n"
                "def outer():\n"
                "    import json as p\n"
                "    class C:\n"
                "        bad = p.loads(b'x')\n"
                "        fn = lambda a=(p := 1): a\n",
                encoding="utf-8",
            )

            for rel in (
                "tools/test_lazy.py",
                "tools/reexport.py",
                "tools/mixed_bind.py",
                "tools/class_lambda.py",
                "tools/class_comp.py",
                "tools/nested_load_name.py",
                "tools/nested_method_default_walrus.py",
                "tools/nested_lambda_default_walrus.py",
            ):
                with mock.patch.object(run_gates, "run_test_impact_gate") as skipped_mock:
                    rc, out = _run_cli(
                        [
                            "--preset",
                            "unified-pr",
                            "--repo",
                            str(repo),
                            "--paths",
                            rel,
                            "--format",
                            "json",
                        ]
                    )
                self.assertEqual(rc, EXIT_FAIL, f"{rel}: {out}")
                skipped_mock.assert_not_called()
                payload = json.loads(out)
                self.assertEqual(payload["skipped_gates"], ["test-impact"])
                by_gate = {g["gate"]: g for g in payload["gates"]}
                self.assertEqual(by_gate["Security & Privacy"]["decision"], "FAIL")
                self.assertEqual(by_gate["Python Quality & Static Safety"]["decision"], "FAIL")
                self.assertFalse(canary.exists())

    def test_two_phase_workflow_only_execution_barrier_blocks_malformed_and_unsafe_heredoc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            _init_mini_git_repo(repo)
            wf = repo / ".github" / "workflows" / "release-pipeline-trigger.yml"
            wf.parent.mkdir(parents=True, exist_ok=True)
            # Even with attempted PR waivers for SP-F-001/PY-F-001, execution-safety barrier must block Phase 2
            dec = repo / "docs" / "decisions.md"
            dec.parent.mkdir(parents=True, exist_ok=True)
            dec.write_text("WAIVED: SP-F-001\nWAIVED: PY-F-001\n", encoding="utf-8")

            bad_workflows = {
                "malformed_unterminated": (
                    "name: Trigger\njobs:\n  run:\n    steps:\n      - run: |\n"
                    "          python3 - <<'PY'\n          print('missing end')\n"
                ),
                "indented_terminator": (
                    "name: Trigger\njobs:\n  run:\n    steps:\n      - run: |\n"
                    "          set -euo pipefail\n"
                    "          python3 - <<'PY'\n          print('bad term')\n              PY\n"
                ),
                "indented_body": (
                    "name: Trigger\njobs:\n  run:\n    steps:\n      - run: |\n"
                    "          set -euo pipefail\n"
                    "          python3 - <<'PY'\n            import json\n            print('bad indent')\n          PY\n"
                ),
                "unsafe_os_system": (
                    "name: Trigger\njobs:\n  run:\n    steps:\n      - run: |\n"
                    "          python3 - <<'PY'\n          import os\n          os.system('echo pwned')\n          PY\n"
                ),
            }
            for label, body in bad_workflows.items():
                wf.write_text(body, encoding="utf-8")
                with mock.patch.object(run_gates, "run_test_impact_gate") as skipped_mock:
                    rc, out = _run_cli(
                        [
                            "--preset",
                            "unified-pr",
                            "--repo",
                            str(repo),
                            "--paths",
                            ".github/workflows/release-pipeline-trigger.yml",
                            "--format",
                            "json",
                        ]
                    )
                self.assertEqual(rc, EXIT_FAIL, f"{label}: {out}")
                skipped_mock.assert_not_called()
                payload = json.loads(out)
                self.assertEqual(payload["skipped_gates"], ["test-impact"])
                by_gate = {g["gate"]: g for g in payload["gates"]}
                self.assertEqual(by_gate["Security & Privacy"]["decision"], "FAIL", label)
                self.assertEqual(by_gate["Python Quality & Static Safety"]["decision"], "FAIL", label)

            # Clean workflow passes Phase 1A-1 and allows Phase 2 test-impact to execute
            wf.write_text(
                "name: Trigger\njobs:\n  run:\n    steps:\n      - run: |\n"
                "          python3 - <<'PY'\n          print('ok')\n          PY\n",
                encoding="utf-8",
            )
            pass_ti = GateReport(gate="Test Impact", target=".github/workflows/release-pipeline-trigger.yml", _finding_prefix="TI")
            with mock.patch.object(run_gates, "run_test_impact_gate", return_value=pass_ti) as ran_mock:
                rc_ok, out_ok = _run_cli(
                    [
                        "--preset",
                        "unified-pr",
                        "--repo",
                        str(repo),
                        "--paths",
                        ".github/workflows/release-pipeline-trigger.yml",
                        "--format",
                        "json",
                    ]
                )
            self.assertEqual(rc_ok, EXIT_PASS, out_ok)
            ran_mock.assert_called_once()


if __name__ == "__main__":
    unittest.main()
