"""Targeted unit and integration coverage tests for static analysis quality gates.

Exercises uncovered AST, regex, scoping, workflow-heredoc, multiprocess worker,
error-handling, CLI, and waiver edge cases across:
  - quality-gates/gates/ue5_cpp_safety_gate.py
  - quality-gates/gates/code_quality_gate.py
  - quality-gates/gates/security_privacy_gate.py
  - quality-gates/gates/python_quality_gate.py
"""

from __future__ import annotations

import ast
import io
import json
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_ROOT = REPO_ROOT / "quality-gates"
if str(GATES_ROOT) not in sys.path:
    sys.path.insert(0, str(GATES_ROOT))

from gates import code_quality_gate as cq_gate
from gates import python_quality_gate as py_gate
from gates import security_privacy_gate as sp_gate
from gates import ue5_cpp_safety_gate as ue_gate
from gates.common import EXIT_BLOCKED, EXIT_FAIL, EXIT_PASS, GateReport
from gates.scan_context import ScanContext


def _write(repo: Path, rel: str, text: str) -> Path:
    fp = repo / rel
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(text, encoding="utf-8")
    return fp


def _write_bytes(repo: Path, rel: str, data: bytes) -> Path:
    fp = repo / rel
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_bytes(data)
    return fp


class _FakeGitCtx:
    """Minimal duck-typed context to exercise git-diff error branches deterministically."""

    def __init__(
        self,
        *,
        is_git: bool = True,
        rev_map: Optional[Dict[str, Optional[str]]] = None,
        changed: Optional[List[str]] = None,
    ) -> None:
        self._is_git = is_git
        self._rev_map = rev_map if rev_map is not None else {}
        self._changed = changed

    def is_git_repo(self) -> bool:
        return self._is_git

    def rev_parse(self, ref: str) -> Optional[str]:
        return self._rev_map.get(ref)

    def changed_files(self, _base: str, _head: str) -> Optional[List[str]]:
        return self._changed


def _make_dup_lines(prefix: str, count: int) -> List[str]:
    return [
        f"const int32 {prefix}_Item_{i} = ComputeNormalizedScore({i}, {i + 7}, {i + 13});"
        for i in range(count)
    ]


# ===========================================================================
# 1. UE5 C++ Safety Gate Coverage
# ===========================================================================

class TestUe5CppSafetyGateCoverage(unittest.TestCase):
    """Covers remaining parser, git-diff error, IWYU, and helper edge cases in ue5_cpp_safety_gate."""

    def test_rel_posix_outside_repo_and_skip_balanced_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            repo.mkdir()
            outside = root / "external" / "Helper.h"
            outside.parent.mkdir(parents=True)
            outside.write_text("#pragma once\n", encoding="utf-8")

            self.assertEqual(ue_gate._rel_posix(outside, repo), outside.as_posix())
            self.assertEqual(ue_gate._skip_balanced("abc", 0, "(", ")"), 0)
            self.assertEqual(ue_gate._skip_balanced("abc", 10, "(", ")"), 10)
            self.assertEqual(ue_gate._skip_balanced("(unclosed", 0, "(", ")"), len("(unclosed"))

    def test_uht_forward_decl_truncated_class_and_field_filters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Public/EdgeHeader.h",
                """#pragma once
#include "CoreMinimal.h"
#include "EdgeHeader.generated.h"

UCLASS()
class AForwardOnly;

UCLASS()
class MURIMGAME_API AEdgeActor : public AActor
{
    GENERATED_BODY()
public:
    DECLARE_DELEGATE(FEdgeDelegate);
    = 0;
    const static UWorld* StaticWorldPtr = nullptr;
};

UCLASS()
class MURIMGAME_API ATruncatedActor : public AActor
{
    GENERATED_BODY()
    AActor* DanglingAtEof
""",
            )
            report = ue_gate.run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            ue2 = [f for f in report.findings if f.check_id == "UE-2"]
            self.assertEqual(len(ue2), 1)
            self.assertIn("DanglingAtEof", ue2[0].message)

    def test_unchecked_cast_whitespace_and_non_call_reference(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Private/CastEdges.cpp",
                """void CheckCasts(UObject* Obj)
{
    auto PtrRef = &Cast<AActor>;
    (void)PtrRef;
    Cast<AActor> (Obj)->Destroy();
}
""",
            )
            report = ue_gate.run_ue5_cpp_safety_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            ue3 = [f for f in report.findings if f.check_id == "UE-3"]
            self.assertEqual(len(ue3), 1)

    def test_git_diff_blocked_reasons_and_empty_default_roots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            empty_rep = ue_gate.run_ue5_cpp_safety_gate(repo)
            self.assertEqual(empty_rep.exit_code, EXIT_PASS)
            self.assertTrue(all(c.status == "SKIP" for c in empty_rep.checks))

            cases = [
                (_FakeGitCtx(is_git=False, changed=None), "Not a git repository"),
                (_FakeGitCtx(is_git=True, rev_map={"a": "111", "b": None}, changed=None), "Invalid git revision"),
                (_FakeGitCtx(is_git=True, rev_map={"a": "111", "b": "222"}, changed=None), "Failed to compute git diff"),
            ]
            for ctx, expected_msg in cases:
                rep = ue_gate.run_ue5_cpp_safety_gate(repo, base="a", head="b", ctx=ctx)
                self.assertEqual(rep.exit_code, EXIT_BLOCKED)
                self.assertIn(expected_msg, " ".join(rep.blocked_reasons))

    def test_iwyu_no_source_roots_non_module_cpp_and_dedup_missing_type(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(repo, "Misc/Standalone.cpp", "void Standalone() {}\n")
            rep_standalone = ue_gate.run_ue5_cpp_safety_gate(repo, paths=["Misc/Standalone.cpp"])
            self.assertEqual(rep_standalone.exit_code, EXIT_PASS)

            _write(
                repo,
                "Source/MurimGame/Public/WidgetHelper.h",
                """#pragma once
#include "CoreMinimal.h"
#include "WidgetHelper.generated.h"

UCLASS()
class MURIMGAME_API UWidgetHelper : public UObject
{
    GENERATED_BODY()
};
""",
            )
            _write(
                repo,
                "Source/MurimGame/Private/UseHelperTwice.cpp",
                """#include "CoreMinimal.h"

void MakeTwo()
{
    auto* A = NewObject<UWidgetHelper>();
    auto* B = NewObject<UWidgetHelper>();
    (void)A;
    (void)B;
}
""",
            )
            rep = ue_gate.run_ue5_cpp_safety_gate(repo, paths=["Source/MurimGame/Private/UseHelperTwice.cpp"])
            self.assertEqual(rep.exit_code, EXIT_FAIL)
            ue5 = [f for f in rep.findings if f.check_id == "UE-5"]
            self.assertEqual(len(ue5), 1)
            self.assertIn("UWidgetHelper", ue5[0].message)


# ===========================================================================
# 2. Code Quality Gate Coverage
# ===========================================================================

class TestCodeQualityGateCoverage(unittest.TestCase):
    """Covers remaining CQ-1..CQ-9 branches, duplicate merging, clang-format, and CLI."""

    def test_rel_posix_outside_repo_and_blocked_diff_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            repo.mkdir()
            outside = root / "other.cpp"
            outside.write_text("int x = 1;\n", encoding="utf-8")
            self.assertEqual(cq_gate._rel_posix(outside, repo), outside.as_posix())

            blocked = cq_gate.run_code_quality_gate(repo, base="HEAD~1", head=None)
            self.assertEqual(blocked.exit_code, EXIT_BLOCKED)
            self.assertEqual(blocked.checks[0].status, "BLOCKED")

    def test_cq1_core_uobject_reflection_and_game_else_editor_include(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimCore/Public/BadReflect.h",
                """#pragma once
USTRUCT()
struct FCoreBadReflect
{
    GENERATED_BODY()
    int32 Value = 0;
};
""",
            )
            _write(
                repo,
                "Source/MurimGame/Private/EditorLeakElse.cpp",
                """#if WITH_EDITOR
#include "Editor.h"
#else
#include "UnrealEd.h"
#endif
""",
            )
            report = cq_gate.run_code_quality_gate(repo)
            self.assertEqual(report.exit_code, EXIT_FAIL)
            cq1 = [f for f in report.findings if f.check_id == "CQ-1"]
            self.assertEqual(len(cq1), 2)
            joined = "\n".join(f.message for f in cq1)
            self.assertIn("UObject reflection macros", joined)
            self.assertIn("outside `#if WITH_EDITOR`", joined)

    def test_cq3_cq4_cq6_high_and_medium_thresholds_and_cq8_markers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            todo_comment = "/" + "/ TO" + "DO: replace placeholder branch"
            fixme_comment = "#" + " FIX" + "ME: audit helper"
            _write(
                repo,
                "Source/MurimCore/Private/DenseLogic.cpp",
                f"""{todo_comment}
int32 ComputeHeavy(int32 A, int32 B, int32 C, int32 D)
{{
    int32 Acc = 0;
    if (A > 0)
    {{
        if (B > 0)
        {{
            if (C > 0)
            {{
                if (D > 0)
                {{
                    Acc += 1;
                }}
            }}
        }}
    }}
    if (A == 1 || A == 2 || A == 3 || B == 1 || B == 2 || C == 1 || C == 2 || D == 1 || D == 2)
    {{
        Acc += 2;
    }}
    return Acc;
}}

int32 MediumNested(int32 A, int32 B)
{{
    if (A > 0)
    {{
        if (B > 0)
        {{
            return A + B;
        }}
    }}
    return 0;
}}
""",
            )
            _write(repo, "tools/note.py", f"{fixme_comment}\nVALUE = 1\n")

            report = cq_gate.run_code_quality_gate(
                repo,
                max_fn_lines=6,
                max_nesting=1,
                max_complexity=2,
            )
            self.assertEqual(report.exit_code, EXIT_FAIL)
            by_check_sev = {(f.check_id, f.severity) for f in report.findings}
            self.assertIn(("CQ-3", "HIGH"), by_check_sev)
            self.assertIn(("CQ-4", "HIGH"), by_check_sev)
            self.assertIn(("CQ-4", "MEDIUM"), by_check_sev)
            self.assertIn(("CQ-6", "HIGH"), by_check_sev)
            self.assertIn(("CQ-8", "LOW"), by_check_sev)

    def test_cq7_self_overlap_skip_disjoint_blocks_and_periodic_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Single file repeating identical lines within window (< window overlap skips distinct)
            same_line = "const int32 RepeatedLineValue = ComputeSharedConstant(12345, 67890);"
            _write(repo, "tools/self_overlap.cpp", "\n".join([same_line] * 14) + "\n")

            # Two files sharing two disjoint 10-line blocks at identical relative offsets
            blk1 = _make_dup_lines("FirstBlock", 10)
            blk2 = _make_dup_lines("SecondBlock", 10)
            _write(
                repo,
                "tools/pair_a.cpp",
                "\n".join(blk1 + ["int32 UniqueA1 = 1;", "int32 UniqueA2 = 2;"] + blk2) + "\n",
            )
            _write(
                repo,
                "tools/pair_b.cpp",
                "\n".join(blk1 + ["int32 UniqueB1 = 3;", "int32 UniqueB2 = 4;"] + blk2) + "\n",
            )

            report = cq_gate.run_code_quality_gate(repo, paths=["tools"], dup_lines=10)
            self.assertEqual(report.exit_code, EXIT_PASS)
            cq7 = [f for f in report.findings if f.check_id == "CQ-7"]
            self.assertEqual(len(cq7), 2)
            self.assertTrue(all(f.severity == "MEDIUM" for f in cq7))

            # Exercise multi-candidate overlap filtering in _detect_duplicates directly
            p1 = _write(
                repo,
                "tools/per_a.cpp",
                "\n".join(_make_dup_lines("Per", 5) * 3) + "\n",
            )
            p2 = _write(
                repo,
                "tools/per_b.cpp",
                "\n".join(_make_dup_lines("Per", 5) * 2) + "\n",
            )
            blocks = cq_gate._detect_duplicates([p1, p2], repo, window=4, ctx=ScanContext(repo))
            self.assertTrue(len(blocks) >= 1)

    def test_cq9_clang_format_branches_and_cli_main(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(repo, ".clang-format", "BasedOnStyle: LLVM\n")
            _write(
                repo,
                "Source/MurimCore/MurimCore.Build.cs",
                "public class MurimCore { bool bWarningsAsErrors = true; }\n",
            )
            _write(repo, "Source/MurimCore/Private/Clean.cpp", "int32 Add(int32 A, int32 B) { return A + B; }\n")

            with mock.patch.object(cq_gate, "run_cmd", return_value=(127, "", "clang-format: not found")):
                rep_blocked = cq_gate.run_code_quality_gate(repo, run_tools=True)
            self.assertEqual(rep_blocked.exit_code, EXIT_BLOCKED)

            with mock.patch.object(cq_gate, "run_cmd", return_value=(1, "", "Clean.cpp:1:1: warning: format")):
                rep_fail = cq_gate.run_code_quality_gate(repo, run_tools=True)
            self.assertEqual(rep_fail.exit_code, EXIT_FAIL)
            self.assertTrue(any(f.check_id == "CQ-9" for f in rep_fail.findings))

            with mock.patch.object(cq_gate, "run_cmd", return_value=(0, "", "")):
                rep_pass = cq_gate.run_code_quality_gate(repo, run_tools=True)
            self.assertEqual(rep_pass.exit_code, EXIT_PASS)
            cq9_chk = [c for c in rep_pass.checks if c.check_id == "CQ-9"][0]
            self.assertIn("clang-format passed", cq9_chk.evidence)

            buf_json = io.StringIO()
            with redirect_stdout(buf_json):
                rc_json = cq_gate.main(["--repo", str(repo), "--format", "json"])
            self.assertEqual(rc_json, EXIT_PASS)
            self.assertEqual(json.loads(buf_json.getvalue())["decision"], "PASS")

            buf_md = io.StringIO()
            with redirect_stdout(buf_md):
                rc_md = cq_gate.main(["--repo", str(repo), "--format", "markdown"])
            self.assertEqual(rc_md, EXIT_PASS)
            self.assertIn("## Gate: Code Quality & Design", buf_md.getvalue())


# ===========================================================================
# 3. Security & Privacy Gate Coverage
# ===========================================================================

class TestSecurityPrivacyGateCoverage(unittest.TestCase):
    """Covers secret triggers, AST lexical edge cases, SP-4..SP-8 branches, and CLI."""

    def test_prefilter_and_secret_trigger_helpers(self) -> None:
        pref = sp_gate._build_prefilter([re.compile(r"(?i)custom_token"), re.compile(r"exact")])
        self.assertIsNotNone(pref.search("CUSTOM_TOKEN"))
        self.assertIsNotNone(pref.search("exact"))

        self.assertTrue(sp_gate._has_secret_candidate("AK" + "IA1234"))
        self.assertTrue(sp_gate._has_secret_candidate("API_" + "KEY=1"))
        self.assertFalse(sp_gate._has_secret_candidate("clean content only"))

        samples = [
            "-" * 5 + "BEGIN RSA " + "PRIVATE KEY" + "-" * 5,
            "AK" + "IA" + "A1B2C3D4E5F6G7H8",
            "github_" + "pat_" + "AbCdEf1234567890_xyz123",
            "s" + "k-" + "AbCdEf1234567890123456",
            "AI" + "za" + "SyAbCdEfGhIjKlMnOpQrStUvWxYz1234567",
            "xo" + "xb-" + "1234567890-abcdefgh",
            "api_" + 'key = "prod_secret_val_987654"',
        ]
        indices = sp_gate._sp1_triggered_indices("\n".join(samples).encode("utf-8"))
        self.assertEqual(sorted(indices), [0, 1, 3, 4, 5, 6, 7])

    def test_sp1_false_trigger_dummy_skip_and_blocked_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Trigger bytes without full regex match, plus dummy placeholder match skipped
            _write(repo, "tools/not_secret.txt", "prefix AK" + "IA short\n")
            _write(repo, "tools/dummy.txt", "api_" + 'key = "your_placeholder_key"\n')
            _write(repo, "tools/real.txt", "s" + "k-" + "AbCdEf1234567890123456\n")

            rep = sp_gate.run_security_privacy_gate(repo)
            self.assertEqual(rep.exit_code, EXIT_FAIL)
            sp1 = [f for f in rep.findings if f.check_id == "SP-1"]
            self.assertEqual(len(sp1), 1)

            rep_missing_spec = sp_gate.run_security_privacy_gate(repo, spec_path=repo / "missing.md")
            self.assertEqual(rep_missing_spec.exit_code, EXIT_BLOCKED)

            rep_bad_diff = sp_gate.run_security_privacy_gate(repo, base="HEAD~1", head=None)
            self.assertEqual(rep_bad_diff.exit_code, EXIT_BLOCKED)

    def test_sp3_python_ast_scoping_constructs_and_shell_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # File exercising os.system byte/regex prefilter only (lines 204 & 219)
            _write(repo, "tools/os_only.py", "import os\nos.system('echo hi')\n")
            # Syntax error in file matching sink prefilter (tree is None -> line 781)
            _write(repo, "tools/broken_sink.py", "def broken(:\n    eval('1')\n")

            # Complex lexical scoping, comprehensions, lambdas, annotations, with/try/match, yaml positional loader
            _write(
                repo,
                "tools/scoped_constructs.py",
                """import os as o
import yaml
from os import system as run_cmd
from yaml import SafeLoader

def use_globals():
    global run_cmd, o
    run_cmd("echo g1")
    o.system("echo g2")

def shadow_mod_call():
    import os as call_mod
    call_mod()

def outer_class_deref():
    from os import system as local_run
    class Inner:
        res = local_run("echo deref")

def indirect_and_lambdas():
    get_fn = lambda *, k=eval("1"): eval("2")
    get_fn()()
    nums = [eval("3") for x in [1]]
    return nums

class GenericHost[T: eval("int")](metaclass=eval("type")):
    vals = [eval("4") for x in [1] if eval("5") for y in [x] if eval("6")]

@deco(eval("7"))
class DecoratedClass:
    pass

def fn_annotations[T: eval("int")](*args: eval("int"), k=eval("8"), **kwargs: eval("str")):
    with ctx(eval("9")) as target:
        pass
    try:
        x = 1
    except ValueError:
        x = 2
    else:
        eval("10")
    finally:
        eval("11")
    match x:
        case v if eval("12"):
            pass
    yaml.load("a: 1", SafeLoader)
    yaml.load("a: 1", UnsafeLoader)
""",
            )
            # Shell script false prefilter and commented eval line
            _write(repo, "tools/helper_only.sh", "set -euo pipefail\neval_helper() { echo ok; }\n")
            _write(repo, "tools/commented.sh", "set -euo pipefail\n# eval echo ignored\neval echo live\n")

            rep = sp_gate.run_security_privacy_gate(repo)
            self.assertEqual(rep.exit_code, EXIT_FAIL)
            sp3 = [f for f in rep.findings if f.check_id == "SP-3"]
            self.assertGreaterEqual(len(sp3), 16)
            # Confirm SafeLoader positional arg was NOT flagged, while UnsafeLoader was
            yaml_hits = [f for f in sp3 if "yaml.load" in f.message]
            self.assertEqual(len(yaml_hits), 1)

            # Non-Module AST root passed directly to _collect_scoped_py_calls
            expr_tree = ast.parse("eval('1')", mode="eval")
            calls, _ = sp_gate._collect_scoped_py_calls(expr_tree)
            self.assertEqual(len(calls), 1)

    def test_sp4_sp5_sp6_sp7_sp8_findings_and_cli_main(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = _write(
                repo,
                "docs/specs/v0.3.0-technical-spec.md",
                """# Sample Tech Spec
Includes a dev console for testing.
Loads Content/Data/config.json at startup.
""",
            )
            _write(repo, "Content/Data/malformed.json", "{ not valid json")
            _write(repo, "Broken.uproject", "{ bad uproject")
            _write(repo, "Plugins/BadJson/Bad.uplugin", "{ bad uplugin")
            _write(
                repo,
                "Plugins/Unpinned/Market.uplugin",
                json.dumps({"MarketplaceURL": "https://example.invalid/p", "VersionName": ""}),
            )
            _write(repo, "vcpkg.json", "{ bad vcpkg")
            _write(repo, "sub/vcpkg.json", json.dumps({"name": "demo"}))
            _write(repo, "package.json", "{ bad package")
            _write(
                repo,
                "requirements.txt",
                "# comment\n-r base.txt\npinned==1.2.3\nunpinned>=2.0\n",
            )
            _write(repo, "tools/bad_script.ps1", "Write-Host 'missing strict mode'\n")

            rep = sp_gate.run_security_privacy_gate(repo, spec_path=spec, paths=["."])
            self.assertEqual(rep.exit_code, EXIT_FAIL)
            checks_hit = {f.check_id for f in rep.findings}
            for expected_chk in ("SP-4", "SP-5", "SP-6", "SP-7", "SP-8"):
                self.assertIn(expected_chk, checks_hit, f"Expected finding for {expected_chk}")

            # Also verify spec-only invocation (paths=None) checks spec without scanning repo
            rep_spec_only = sp_gate.run_security_privacy_gate(repo, spec_path=spec)
            self.assertEqual(rep_spec_only.exit_code, EXIT_FAIL)
            self.assertIn("SP-8", {f.check_id for f in rep_spec_only.findings})

            # CLI main() in both JSON and Markdown formats
            clean_repo = Path(tmp) / "clean"
            _write(clean_repo, "notes.txt", "clean text\n")
            buf_json = io.StringIO()
            with redirect_stdout(buf_json):
                rc_json = sp_gate.main(["--repo", str(clean_repo), "--format", "json"])
            self.assertEqual(rc_json, EXIT_PASS)
            self.assertEqual(json.loads(buf_json.getvalue())["decision"], "PASS")

            buf_md = io.StringIO()
            with redirect_stdout(buf_md):
                rc_md = sp_gate.main(["--repo", str(clean_repo), "--format", "markdown"])
            self.assertEqual(rc_md, EXIT_PASS)
            self.assertIn("## Gate: Security & Privacy", buf_md.getvalue())


# ===========================================================================
# 4. Python Quality Gate Coverage
# ===========================================================================

class TestPythonQualityGateCoverage(unittest.TestCase):
    """Covers standalone helpers, AST scoping, workflow warnings, workers, and CLI in python_quality_gate."""

    def test_script_direct_import_fallback_path(self) -> None:
        script_path = GATES_ROOT / "gates" / "python_quality_gate.py"
        ns = runpy.run_path(str(script_path), run_name="_test_direct_py_gate_import")
        self.assertIn("run_python_quality_gate", ns)

    def test_standalone_ast_helper_functions(self) -> None:
        # _resolve_call_target
        t_calls = ast.parse("run('x')\nbare()\no.system('x')\nget()()\n")
        calls = [st.value for st in t_calls.body if isinstance(st, ast.Expr) and isinstance(st.value, ast.Call)]
        self.assertEqual(
            py_gate._resolve_call_target(calls[0], {}, {"run": ("os", "system")}),
            ("os", "system"),
        )
        self.assertEqual(py_gate._resolve_call_target(calls[1], {}, {}), (None, "bare"))
        self.assertEqual(py_gate._resolve_call_target(calls[2], {"o": "os"}, {}), ("os", "system"))
        self.assertEqual(py_gate._resolve_call_target(calls[3], {}, {}), (None, None))

        # _check_duplicate_defs
        t_dup = ast.parse(
            "def f(): pass\ndef f(): pass\n"
            "class C:\n    def m(self): pass\n    def m(self): pass\n"
            "def _(): pass\ndef _(): pass\n"
        )
        dup_hits: List[Any] = []
        py_gate._check_duplicate_defs(t_dup.body, "", dup_hits)
        self.assertEqual(len(dup_hits), 2)

        # _check_unreachable_statements across return/yield/raise/try/match/class
        t_unreach = ast.parse(
            """def gen_ok():
    return
    yield 1

def bad_ret():
    return 1
    x = 2

def bad_controls(v):
    for i in [1]:
        break
        y = 1
    try:
        raise ValueError()
        z = 1
    except ValueError:
        pass
    match v:
        case 1:
            return 1
            w = 1
    class Inner:
        def inner_m(self):
            return 1
            q = 1
"""
        )
        unreach_hits: List[Any] = []
        py_gate._check_unreachable_statements(t_unreach.body, unreach_hits)
        self.assertEqual(len(unreach_hits), 5)

        # _measure_nesting, _measure_complexity, _iter_functions_with_qualname
        t_metrics = ast.parse(
            """def complex_fn(items, v):
    def ignored_inner():
        if True:
            if True:
                pass
    if v == 1:
        x = [i for i in items if i > 0]
    elif v == 2:
        x = 1 if items else 0
    else:
        try:
            for i in items:
                if i and v:
                    pass
        except ValueError:
            pass
        finally:
            if v:
                pass
    match v:
        case 1:
            pass
        case _:
            pass
    return x

class Holder:
    def method(self):
        return 1

if True:
    try:
        def in_try():
            return 1
    except Exception:
        def in_except():
            return 2
    match 1:
        case 1:
            def in_match():
                return 3
"""
        )
        fn_node = t_metrics.body[0]
        self.assertEqual(py_gate._measure_nesting(fn_node), 4)
        self.assertEqual(py_gate._measure_nesting(ast.Pass()), 0)
        self.assertGreaterEqual(py_gate._measure_complexity(fn_node), 12)
        quals = [q for q, _ in py_gate._iter_functions_with_qualname(t_metrics.body)]
        self.assertIn("complex_fn.ignored_inner", quals)
        self.assertIn("Holder.method", quals)
        self.assertIn("in_try", quals)
        self.assertIn("in_except", quals)
        self.assertIn("in_match", quals)

        # _inspect_call_node, _check_dict_duplicate_keys, _check_mutable_defaults, _eval_py2_py3_py4_file, _eval_py5_metrics
        rep = GateReport(gate="Python", target="unit", _finding_prefix="PY")
        call_eval = ast.parse("eval('1')").body[0].value  # type: ignore[attr-defined]
        call_bp = ast.parse("breakpoint()").body[0].value  # type: ignore[attr-defined]
        self.assertEqual(py_gate._inspect_call_node(call_eval, "a.py", {}, {}, rep), (1, 0))
        self.assertEqual(py_gate._inspect_call_node(call_bp, "a.py", {}, {}, rep), (0, 1))
        dict_node = ast.parse("{'a': 1, 'a': 2}").body[0].value  # type: ignore[attr-defined]
        self.assertEqual(py_gate._check_dict_duplicate_keys(dict_node, "a.py", rep), 1)
        fn_mut = ast.parse("def f(x=[]): return x").body[0]
        self.assertEqual(py_gate._check_mutable_defaults(fn_mut, "a.py", rep), 1)

        with tempfile.TemporaryDirectory() as tmp:
            fp = _write(Path(tmp), "tools/sample.py", "def f(a=[]):\n    return eval('1')\n")
            tree = ast.parse(fp.read_text(encoding="utf-8"))
            p2, p3, p4 = py_gate._eval_py2_py3_py4_file(fp, "tools/sample.py", tree, rep, None)
            self.assertEqual((p2, p3, p4), (1, 1, 0))

            rep_py5 = GateReport(gate="Python", target="unit", _finding_prefix="PY")
            test_fp = _write(Path(tmp), "tools/test_skip.py", "def t():\n    return 1\n")
            test_tree = ast.parse(test_fp.read_text(encoding="utf-8"))
            py_gate._eval_py5_metrics(
                [(test_fp, "tools/test_skip.py", test_tree), (fp, "tools/sample.py", tree)],
                max_fn_lines=1,
                max_nesting=0,
                max_complexity=0,
                report=rep_py5,
            )
            self.assertTrue(any(f.check_id == "PY-5" for f in rep_py5.findings))

    def test_git_errors_empty_repo_workflow_diff_and_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Empty repo without default roots
            empty_rep = py_gate.run_python_quality_gate(repo)
            self.assertEqual(empty_rep.exit_code, EXIT_PASS)
            self.assertTrue(all(c.status == "SKIP" for c in empty_rep.checks))

            # is_test_file path match (directory-based test file not named test_*)
            self.assertTrue(py_gate._is_python_test_file("Source/MurimCore/Private/Tests/helper.py"))

            # Git diff failure branches
            for ctx, expected_msg in (
                (_FakeGitCtx(is_git=False, changed=None), "Not a git repository"),
                (_FakeGitCtx(is_git=True, rev_map={"a": "1", "b": None}, changed=None), "Invalid git revision"),
                (_FakeGitCtx(is_git=True, rev_map={"a": "1", "b": "2"}, changed=None), "Failed to compute git diff"),
            ):
                rep = py_gate.run_python_quality_gate(repo, base="a", head="b", ctx=ctx)
                self.assertEqual(rep.exit_code, EXIT_BLOCKED)
                self.assertIn(expected_msg, " ".join(rep.blocked_reasons))

            # Workflow YAML diff collection (empty changed list and valid changed workflow with duplicate SyntaxWarning)
            self.assertEqual(
                py_gate._collect_workflow_yaml_files(repo, "a", "b", None, _FakeGitCtx(changed=[])),
                [],
            )
            bs = chr(92)
            wf_yml = (
                "jobs:\n  t:\n    steps:\n      - run: |\n          python3 - <<'PY'\n"
                f'          s = "{bs}d" + "{bs}d"\n'
                "          PY\n"
            )
            _write(repo, ".github/workflows/warn_wf.yml", wf_yml)
            wf_ctx = _FakeGitCtx(is_git=True, rev_map={"a": "1", "b": "2"}, changed=[".github/workflows/warn_wf.yml"])
            rep_wf = py_gate.run_python_quality_gate(repo, base="a", head="b", ctx=wf_ctx)
            self.assertEqual(rep_wf.exit_code, EXIT_FAIL)
            py1_wf = [f for f in rep_wf.findings if f.check_id == "PY-1"]
            self.assertEqual(len(py1_wf), 1)
            self.assertIn("SyntaxWarning", py1_wf[0].message)

    def test_ast_scoping_relative_imports_nesting_and_dual_sink_break(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(repo, "tools/pkg/__init__.py", "")
            _write(repo, "tools/pkg/parent_mod.py", "VAL = 1\n")
            _write(repo, "tools/pkg/sub/__init__.py", "")

            bs = chr(92)
            _write(
                repo,
                "tools/pkg/sub/full_features.py",
                f"""from ..parent_mod import VAL
from . import *
import os as o
from os import system as run_cmd

WARN_DUP = "{bs}d" + "{bs}d"

def use_globals():
    global run_cmd, o
    run_cmd("echo a")
    o.system("echo b")

def shadow_mod_call():
    import os as call_mod
    call_mod()

def dual_sink_targets(flag):
    if flag:
        from os import system as dual
    else:
        from pdb import set_trace as dual
    dual()

def outer_deref():
    from os import system as outer_run
    class Inner:
        from os import system as cls_run
        a = cls_run("echo cls")
        b = outer_run("echo deref")

class RichClass[T: int](metaclass=type):
    @deco([x for x in [1] if x for y in [x] if y])
    @deco2({{k: v for k, v in [(1, 2)] if k for z in [k] if z}})
    def method[U: int](
        self,
        *args: int,
        k=lambda *, d=1: d,
        **kwargs: str,
    ) -> int:
        res = [1, 2, 3][0:3:1]
        dcomp = {{k: v for k, v in [(1, 2)] if k}}
        for i in res:
            pass
        else:
            if dcomp:
                pass
        with open("x") as fh:
            if fh:
                pass
        try:
            pass
        except ValueError:
            if res:
                pass
        else:
            if res:
                pass
        finally:
            if res:
                if dcomp:
                    pass
        while False:
            pass
        else:
            if res:
                pass
        match len(res):
            case n if n > 0:
                if n > 1:
                    pass
        return 0
""",
            )
            rep = py_gate.run_python_quality_gate(
                repo,
                paths=["tools/pkg/sub/full_features.py"],
                max_fn_lines=20,
                max_nesting=2,
                max_complexity=5,
            )
            self.assertEqual(rep.exit_code, EXIT_FAIL)
            checks = {f.check_id for f in rep.findings}
            self.assertTrue({"PY-1", "PY-2", "PY-4", "PY-5"}.issubset(checks))

    def test_standalone_worker_and_multiprocess_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            bs = chr(92)
            # Non-ASCII + CRLF + duplicate SyntaxWarning + PY-2/PY-5
            f_warn = _write_bytes(
                repo,
                "tools/utf8_warn.py",
                (
                    f'# café\r\nS = "{bs}d" + "{bs}d"\r\n'
                    "def big(x):\r\n    if x:\r\n        return eval('1')\r\n    return 0\r\n"
                ).encode("utf-8"),
            )
            f_err = _write(repo, "tools/syntax_err.py", "def broken(:\n    pass\n")
            f_ok = _write(repo, "tools/clean_ok.py", "def ok(x):\n    return x + 1\n")

            res_warn = py_gate._analyze_one_file_standalone(f_warn, "tools/utf8_warn.py", 2, 0, 1)
            self.assertTrue(res_warn["parsed"])
            self.assertEqual(len(res_warn["py1"]), 1)
            self.assertEqual(res_warn["p2"], 1)
            self.assertGreaterEqual(len(res_warn["py5"]), 1)

            res_err = py_gate._analyze_one_file_standalone(f_err, "tools/syntax_err.py", 120, 6, 25)
            self.assertFalse(res_err["parsed"])
            self.assertEqual(len(res_err["py1"]), 1)

            # _worker_main() via main(["--_worker"]) and sys.argv fast-path
            payload = json.dumps(
                {
                    "items": [[0, str(f_ok), "tools/clean_ok.py"], [1, str(f_err), "tools/syntax_err.py"]],
                    "max_fn_lines": 120,
                    "max_nesting": 6,
                    "max_complexity": 25,
                }
            )
            out1 = io.StringIO()
            with mock.patch.object(sys, "stdin", io.StringIO(payload)), redirect_stdout(out1):
                self.assertEqual(py_gate.main(["--_worker"]), 0)
            parsed_out1 = json.loads(out1.getvalue())
            self.assertTrue(parsed_out1["0"]["parsed"])
            self.assertFalse(parsed_out1["1"]["parsed"])

            out2 = io.StringIO()
            with (
                mock.patch.object(sys, "argv", ["python_quality_gate.py", "--_worker"]),
                mock.patch.object(sys, "stdin", io.StringIO(payload)),
                redirect_stdout(out2),
            ):
                self.assertEqual(py_gate.main(None), 0)
            self.assertIn("0", json.loads(out2.getvalue()))

            # Multiprocess success path (mocking Popen to execute worker in-process) + workflow findings
            wf_path = _write(
                repo,
                ".github/workflows/mp_wf.yml",
                "jobs:\n  t:\n    steps:\n      - run: |\n          python3 - <<'PY'\n          import os\n          os.system('x')\n          PY\n",
            )
            wf_bad = _write(
                repo,
                ".github/workflows/mp_bad.yml",
                "jobs:\n  t:\n    steps:\n      - run: |\n          python3 - <<'PY'\n          def bad(:\n          PY\n",
            )
            py_files = [f_warn, f_err, f_ok, _write(repo, "tools/clean_two.py", "X = 2\n")]
            wf_result = py_gate._analyze_workflow_yaml_files(repo, [wf_path, wf_bad], None)

            class _InProcessWorkerProc:
                returncode = 0

                def communicate(self, body: bytes, timeout: Optional[float] = None):
                    req = json.loads(body.decode("utf-8"))
                    res = {
                        str(idx): py_gate._analyze_one_file_standalone(
                            Path(fp_s),
                            rel,
                            int(req["max_fn_lines"]),
                            int(req["max_nesting"]),
                            int(req["max_complexity"]),
                        )
                        for idx, fp_s, rel in req["items"]
                    }
                    return json.dumps(res).encode("utf-8"), b""

            rep_mp = GateReport(gate="Python", target="mp", _finding_prefix="PY")
            with (
                mock.patch.object(py_gate, "_MP_MIN_FILES", 2),
                mock.patch.object(py_gate, "_MP_MIN_BYTES", 1),
                mock.patch.object(py_gate.subprocess, "Popen", return_value=_InProcessWorkerProc()),
            ):
                ran_mp = py_gate._try_run_multiprocess(repo, py_files, None, 2, 0, 1, rep_mp, wf_result=wf_result)
            self.assertTrue(ran_mp)
            self.assertEqual(rep_mp.exit_code, EXIT_FAIL)
            self.assertTrue({"PY-1", "PY-2", "PY-5"}.issubset({f.check_id for f in rep_mp.findings}))

            # Non-ScanContext ctx returns False (line 1807), and below-byte threshold returns False (line 1830)
            with mock.patch.object(py_gate, "_MP_MIN_FILES", 2):
                self.assertFalse(py_gate._try_run_multiprocess(repo, py_files, _FakeGitCtx(), 120, 6, 25, rep_mp))
                self.assertFalse(py_gate._try_run_multiprocess(repo, py_files, None, 120, 6, 25, rep_mp))

            # Fallback paths: OSError on getsize, OSError in Popen/communicate, non-zero exit, bad JSON, incomplete merge, double timeout
            missing_fp = repo / "tools" / "does_not_exist.py"

            class _FailProc:
                def __init__(self, mode: str) -> None:
                    self.mode = mode
                    self.returncode: Optional[int] = 1 if mode == "rc" else (0 if mode in ("badjson", "partial") else None)

                def communicate(self, body: Optional[bytes] = None, timeout: Optional[float] = None):
                    if self.mode == "oserror":
                        raise OSError("broken pipe")
                    if self.mode == "timeout_hard":
                        raise subprocess.TimeoutExpired(cmd=["py"], timeout=0.01)
                    if self.mode == "rc":
                        return b"", b"err"
                    if self.mode == "badjson":
                        return b"{not-json", b""
                    return b"{}", b""

                def kill(self) -> None:
                    if self.mode == "timeout_hard":
                        raise OSError("already dead")

                def poll(self) -> Optional[int]:
                    return None

                def wait(self, timeout: Optional[float] = None) -> int:
                    raise OSError("wait failed")

            for mode in ("oserror", "timeout_hard", "rc", "badjson", "partial"):
                with (
                    mock.patch.object(py_gate, "_MP_MIN_FILES", 2),
                    mock.patch.object(py_gate, "_MP_MIN_BYTES", 1),
                    mock.patch.object(py_gate.subprocess, "Popen", return_value=_FailProc(mode)),
                ):
                    ok = py_gate._try_run_multiprocess(repo, [missing_fp, f_ok, f_warn], None, 120, 6, 25, rep_mp)
                self.assertFalse(ok, f"Expected fallback for mode={mode}")

            # CLI markdown output (line 2104)
            buf_md = io.StringIO()
            with redirect_stdout(buf_md):
                rc_md = py_gate.main(["--repo", str(repo), "--paths", "tools/clean_ok.py", "--format", "markdown"])
            self.assertEqual(rc_md, EXIT_PASS)
            self.assertIn("## Gate: Python Quality & Static Safety", buf_md.getvalue())


if __name__ == "__main__":
    unittest.main()
