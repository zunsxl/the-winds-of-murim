"""Focused coverage tests for core quality-gate engine modules.

Exercises edge cases, error paths, fallbacks, and CLI behavior across:
  - quality-gates/gates/common.py
  - quality-gates/gates/scan_context.py
  - quality-gates/gates/cache.py
  - quality-gates/run_gates.py
  - quality-gates/coverage_report.py
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_ROOT = REPO_ROOT / "quality-gates"
if str(GATES_ROOT) not in sys.path:
    sys.path.insert(0, str(GATES_ROOT))

import coverage_report as cr
import run_gates
from gates import cache as cache_mod
from gates import common as common_mod
from gates import scan_context as sc_mod
from gates.cache import GateResultCache, _atomic_write_json, _canonicalize, build_repo_state, compute_gate_code_hash, hash_target_files
from gates.common import (
    EXIT_BLOCKED,
    EXIT_FAIL,
    EXIT_PASS,
    GateReport,
    LineIndex,
    canonicalize_repo_path,
    expand_prefixed_ids,
    extract_cpp_methods,
    extract_workflow_python_heredocs,
    git_changed_files,
    git_commit_exists,
    git_show_file,
    is_editor_file,
    parse_sections,
    parse_tables,
    py_collect_scope_decls,
    py_scope_bind_sym,
    py_scope_owned_names,
    py_target_scope_for_binding,
    run_cmd,
    strip_fenced_code_blocks,
)
from gates.scan_context import (
    ScanContext,
    ctx_changed_files,
    ctx_cpp_methods,
    ctx_deleted_files,
    ctx_is_git_repo,
    ctx_iter_repo_files,
    ctx_load_waivers,
    ctx_ls_files,
    ctx_read_bytes,
    ctx_read_text,
    ctx_rel_posix,
    ctx_rev_parse,
    ctx_stripped_cpp,
    run_standard_gate_cli,
)


def _capture_run_gates(argv: list[str]) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
        rc = run_gates.main(argv)
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _capture_cov_cli(argv: list[str]) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
        rc = cr.main(argv)
    return rc, out_buf.getvalue(), err_buf.getvalue()


def _make_report(gate: str = "Demo", prefix: str = "DM", *, blocked: bool = False, fail: bool = False) -> GateReport:
    rep = GateReport(gate=gate, target=".", _finding_prefix=prefix)
    if blocked:
        rep.add_blocked("missing prerequisite")
    if fail:
        rep.add_finding(f"{prefix}-1", "HIGH", "a.py:1", "problem", "fix")
    return rep


def _sample_cov_json(repo: Path) -> dict[str, object]:
    abs_in = (repo / "quality-gates" / "gates" / "common.py").resolve()
    abs_out = (repo.parent / "outside_tool.py").resolve()
    return {
        "files": {
            "bad_entry": "not-a-dict",
            "empty.py": {"summary": {"num_statements": 0, "covered_lines": 0, "missing_lines": 0}},
            str(abs_in): {"summary": {"num_statements": 100, "covered_lines": 97, "missing_lines": 3}},
            str(abs_out): {"summary": {"num_statements": 10, "covered_lines": 10, "missing_lines": 0}},
            "././.agents/skills/workflow/scripts/workflow_config.py": {
                "summary": {"num_statements": 20, "covered_lines": 18, "missing_lines": 2}
            },
            "tests\\pipeline_git_fixture.py": {
                "summary": {"num_statements": 10, "covered_lines": 9, "missing_lines": 1}
            },
            "tools/shuangjin/common/geom.py": {
                "summary": {"num_statements": 10, "covered_lines": 10, "missing_lines": 0}
            },
            "tools/perf/bench.py": {
                "summary": {"num_statements": 10, "covered_lines": 8, "missing_lines": 2}
            },
            "/misc/helper.py": {
                "summary": {"num_statements": 5, "covered_lines": 5, "missing_lines": 0}
            },
            "top_level.py": {
                "summary": {"num_statements": 5, "covered_lines": 4, "missing_lines": 1}
            },
        }
    }


class TestCommonCoverage(unittest.TestCase):
    def test_gate_report_errors_waivers_from_dict_and_notes(self) -> None:
        rep = GateReport(gate="Demo", target="x", _finding_prefix="DM")
        with self.assertRaises(ValueError):
            rep.add_finding("DM-1", "BOGUS", "a.py:1", "m", "r")

        waived = rep.add_finding("DM-1", "HIGH", "a.py:1", "m", "r", waivers={"DM-F-001": "decisions.md:4"})
        self.assertTrue(waived.waived)
        self.assertEqual(waived.waiver_ref, "decisions.md:4")
        rep.notes.append("Important note")
        md = rep.to_markdown()
        self.assertIn("### Notes", md)
        self.assertIn("- Important note", md)

        raw = rep.to_dict()
        raw["findings"] = [
            {
                "id": "SP-F-007",
                "check_id": "SP-1",
                "severity": "MEDIUM",
                "location": "x.py:2",
                "message": "msg",
                "remediation": "rem",
            }
        ]
        rebuilt = GateReport.from_dict(raw)
        self.assertEqual(rebuilt._finding_prefix, "SP")
        self.assertEqual(rebuilt._finding_seq, 7)

    def test_markdown_fences_sections_and_tables(self) -> None:
        md = (
            "\ufeff# Root\n"
            "```python\n"
            "# Fake Heading Inside Fence\n"
            "| fake | col |\n"
            "|---|---|\n"
            "| 1 | 2 |\n"
            "```\n"
            "## Repeat\n"
            "Body one\n"
            "## Repeat\n"
            "| ID | Desc | Extra |\n"
            "|---|---|---|\n"
            "| A-1 | Short row |\n"
            "```\n"
            "ignored\n"
            "```\n"
        )
        stripped = strip_fenced_code_blocks(md)
        stripped_text = "\n".join(line for _, line in stripped)
        self.assertNotIn("Fake Heading Inside Fence", stripped_text)

        sections = parse_sections(md)
        slugs = [s.slug for s in sections]
        self.assertEqual(slugs, ["root", "repeat", "repeat-1"])

        tables = parse_tables(md)
        self.assertEqual(len(tables), 1)
        self.assertEqual(len(tables[0].rows), 1)
        self.assertEqual(tables[0].rows[0].by_header["extra"], "")

    def test_expand_prefixed_ids_and_module_cpp_edge_cases(self) -> None:
        ids = expand_prefixed_ids("CE-10-05 and CE-01, 03-05, 09", "CE")
        self.assertTrue({"CE-10", "CE-05", "CE-01", "CE-03", "CE-04", "CE-09"}.issubset(ids))
        self.assertTrue(is_editor_file("Source/MurimEditor/Private/Tool.cpp"))
        self.assertFalse(is_editor_file("Source/MurimGame/Private/Game.cpp"))

        idx = LineIndex("line1\nline2\n")
        self.assertEqual(idx.line_of(0), 1)
        self.assertEqual(idx.line_of(-5), 1)

        self.assertEqual(common_mod._measure_brace_body("abc", -1), (2, 0))
        self.assertEqual(common_mod._measure_brace_body("{ unclosed { inner", 0), (17, 1))

        methods = extract_cpp_methods("MACRO_BLOCK(a) { return; }\nif (ok) { Foo(); }\nvoid RealFn(int x) { }\n")
        self.assertEqual([m.name for m in methods], ["RealFn"])

    def test_git_and_filesystem_helpers_edge_cases(self) -> None:
        with mock.patch.dict(os.environ, {"GIT_DIR": "/nonexistent-git-dir"}, clear=False):
            code, out, _ = run_cmd(["git", "--version"], cwd=REPO_ROOT)
        self.assertEqual(code, 0)
        self.assertIn("git version", out.lower())

        miss_code, _, miss_err = run_cmd(["definitely_missing_binary_twom_xyz"], cwd=REPO_ROOT)
        self.assertEqual(miss_code, 127)
        self.assertIn("Command not found", miss_err)

        self.assertFalse(git_commit_exists(REPO_ROOT, "--bad-flag"))
        with mock.patch.object(common_mod, "run_cmd", side_effect=[(0, "", ""), (1, "", "missing")]):
            self.assertTrue(git_commit_exists(REPO_ROOT, "HEAD"))
            self.assertFalse(git_commit_exists(REPO_ROOT, "0" * 40))

        with mock.patch.object(common_mod, "git_rev_parse", side_effect=["a" * 40, None]):
            self.assertIsNone(git_changed_files(REPO_ROOT, "HEAD", "0" * 40))
        with mock.patch.object(common_mod, "git_rev_parse", return_value="a" * 40):
            with mock.patch.object(common_mod, "run_cmd", return_value=(1, "", "diff err")):
                self.assertIsNone(git_changed_files(REPO_ROOT, "HEAD~1", "HEAD"))

        self.assertIsNone(git_show_file(REPO_ROOT, "--bad", "VERSION"))
        with mock.patch.object(common_mod, "run_cmd", side_effect=[(0, "0.3.0\n", ""), (128, "", "not found")]):
            self.assertEqual(git_show_file(REPO_ROOT, "HEAD", "VERSION"), "0.3.0\n")
            self.assertIsNone(git_show_file(REPO_ROOT, "HEAD", "no_such_file_twom.txt"))

        self.assertEqual(common_mod._suffix_lower(".gitignore"), "")
        self.assertEqual(common_mod._suffix_lower("trailing."), "")
        self.assertEqual(common_mod._suffix_lower("weird..txt"), ".txt")

        class _BrokenEntry:
            def is_dir(self, follow_symlinks: bool = False) -> bool:
                raise OSError("boom")

        self.assertEqual(common_mod._scandir_entry_kind(_BrokenEntry()), (False, False))  # type: ignore[arg-type]
        self.assertEqual(common_mod._iter_dir_entries(str(REPO_ROOT / "no_such_dir_twom"), "missing"), [])

    def test_python_ast_scope_and_binding_helpers(self) -> None:
        src = (
            "def outer(*vargs, **kwargs):\n"
            "    def inner(*va: (va_t := int), k=(kw := 1), **kwa: (kwa_t := str)) -> (ret_t := int):\n"
            "        return 0\n"
            "    @(cls_dec := dec)\n"
            "    class InnerCls((cls_base := object), metaclass=(cls_meta := type)):\n"
            "        pass\n"
            "    a, *b = (assign_v := 1), 2\n"
            "    ann_var: (ann_t := int) = (ann_v := 3)\n"
            "    a += (aug_v := 4)\n"
            "    del a\n"
            "    type MyAlias = int\n"
            "    import os as os_mod\n"
            "    from sys import path as sys_path\n"
            "    for fi, *fj in (iter_v := []):\n"
            "        pass\n"
            "    else:\n"
            "        for_else = 1\n"
            "    with (cm_v := ctx()) as w_var:\n"
            "        pass\n"
            "    if (cond_v := True):\n"
            "        if_v = 1\n"
            "    else:\n"
            "        else_v = 2\n"
            "    try:\n"
            "        try_v = 1\n"
            "    except (exc_t := Exception) as exc_v:\n"
            "        pass\n"
            "    else:\n"
            "        try_else = 1\n"
            "    finally:\n"
            "        fin_v = 1\n"
            "    match (m_subj := {}):\n"
            "        case {'k': m_val, **m_rest} if (m_guard := True):\n"
            "            m_body = 1\n"
            "    return (ret_v := 1)\n"
        )
        fn_node = ast.parse(src).body[0]
        assert isinstance(fn_node, ast.FunctionDef)
        bound = common_mod._py_collect_scope_bound_names(fn_node.body, fn_node.args)
        expected = {
            "vargs", "kwargs", "inner", "va_t", "kw", "kwa_t", "ret_t",
            "InnerCls", "cls_dec", "cls_base", "cls_meta",
            "a", "b", "assign_v", "ann_var", "ann_t", "ann_v", "aug_v",
            "MyAlias", "os_mod", "sys_path", "fi", "fj", "iter_v", "for_else",
            "cm_v", "w_var", "cond_v", "if_v", "else_v", "try_v", "exc_t",
            "exc_v", "try_else", "fin_v", "m_subj", "m_val", "m_rest",
            "m_guard", "m_body", "ret_v",
        }
        self.assertTrue(expected.issubset(bound), expected - bound)

        walrus_out: set[str] = set()
        common_mod._py_collect_namedexpr_targets(ast.parse("def skip(): pass").body[0], walrus_out)
        lam_expr = ast.parse("lambda *, k=(lk := 1): k").body[0]
        assert isinstance(lam_expr, ast.Expr)
        common_mod._py_collect_namedexpr_targets(lam_expr.value, walrus_out)
        self.assertEqual(walrus_out, {"lk"})

        decls_mod = ast.parse("match x:\n    case 1:\n        global g1\n        nonlocal n1\n")
        g_set, nl_set = py_collect_scope_decls(decls_mod.body)
        self.assertEqual(g_set, {"g1"})
        self.assertEqual(nl_set, {"n1"})

        # py_scope_owned_names: None raw_info, class tuple, global/nonlocal subtraction
        empty_scope: list[object] = [None, None, None, set(), set(), None, None]
        self.assertEqual(py_scope_owned_names(empty_scope), set())
        cls_stmts = ast.parse("x = 1\ny = 2\nz = 3\n").body
        cls_scope: list[object] = [empty_scope, None, None, {"y"}, {"z"}, ("class", cls_stmts, None), None]
        self.assertEqual(py_scope_owned_names(cls_scope), {"x"})

        # py_target_scope_for_binding: nonlocal not found in any enclosing scope falls back to parent
        mod_scope: list[object] = [None, None, None, set(), set(), None, set()]
        mid_scope: list[object] = [mod_scope, None, None, set(), set(), None, set()]
        leaf_scope: list[object] = [mid_scope, None, None, set(), {"missing_nl"}, None, None]
        self.assertIs(py_target_scope_for_binding("missing_nl", leaf_scope, mod_scope), mid_scope)

        # py_scope_bind_sym deduplicates entries and appends distinct entries
        py_scope_bind_sym(mod_scope, "fn", ("m", "fn"))
        py_scope_bind_sym(mod_scope, "fn", ("m", "fn"))
        py_scope_bind_sym(mod_scope, "fn", ("m2", "fn"))
        self.assertEqual(mod_scope[2], {"fn": [("m", "fn"), ("m2", "fn")]})

    def test_workflow_heredoc_and_canonicalize_repo_path(self) -> None:
        empty_yml = "steps:\n  - run: |\n      python3 - <<'PY'\n\n      PY\n"
        blocks, errs = extract_workflow_python_heredocs(empty_yml)
        self.assertEqual(blocks, [])
        self.assertTrue(any("is empty" in msg for _, msg in errs))

        explicit_yml = (
            "steps:\n"
            "  - run: |2\n"
            "      python3 - <<'PY'\n"
            "      print(1)\n"
            "      PY\n"
            "  - name: after\n"
        )
        blocks2, errs2 = extract_workflow_python_heredocs(explicit_yml)
        self.assertEqual(errs2, [])
        self.assertEqual(len(blocks2), 1)

        bad_indent_yml = (
            "steps:\n"
            "  - run: |4\n"
            "        python3 - <<'PY'\n"
            "      shallow\n"
            "        PY\n"
        )
        _, errs3 = extract_workflow_python_heredocs(bad_indent_yml)
        self.assertTrue(any("less than block indentation" in msg for _, msg in errs3))

        folded_yml = "steps:\n  - run: >\n      python3 - <<'PY'\n      print(1)\n      PY\n"
        _, errs4 = extract_workflow_python_heredocs(folded_yml)
        self.assertTrue(any("Folded YAML scalar" in msg for _, msg in errs4))

        fallback_yml = "  python3 - <<'PY'\n  print(1)\n\n  PY\nnext: true\n"
        blocks5, errs5 = extract_workflow_python_heredocs(fallback_yml)
        self.assertEqual(errs5, [])
        self.assertEqual(len(blocks5), 1)

        _, errs_none = extract_workflow_python_heredocs("name: empty\n", require_heredoc=True)
        self.assertTrue(any("none was found" in msg for _, msg in errs_none))

        two_yml = (
            "steps:\n"
            "  - run: |\n"
            "      python3 - <<'PY'\n"
            "      print(1)\n"
            "      PY\n"
            "      python3 - <<'PY'\n"
            "      print(2)\n"
            "      PY\n"
        )
        _, errs_two = extract_workflow_python_heredocs(two_yml, require_heredoc=True)
        self.assertTrue(any("found 2" in msg for _, msg in errs_two))

        for bad in (123, "", "   ", "a\\b", "/abs/path", "a//b", "Z:rel", "a\x00b", "./a", "a/../b", ".."):
            self.assertIsNone(canonicalize_repo_path(bad), repr(bad))
        self.assertEqual(canonicalize_repo_path("docs/specs/"), "docs/specs/")
        self.assertEqual(canonicalize_repo_path("docs/specs/v1.md"), "docs/specs/v1.md")


class TestScanContextCoverage(unittest.TestCase):
    def test_json_nonfinite_single_flight_error_and_rel_native(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()
            (repo / "sub").mkdir()
            (repo / "sub" / "nan.json").write_text('{"v": NaN}\n', encoding="utf-8")
            (repo / "sub" / "overflow.json").write_text('{"v": 1e500}\n', encoding="utf-8")
            outside = root / "outside.txt"
            outside.write_text("hi", encoding="utf-8")

            ctx = ScanContext(repo)
            obj_nan, err_nan = ctx.parsed_json("sub/nan.json")
            self.assertIsNone(obj_nan)
            self.assertIsInstance(err_nan, ValueError)

            obj_ovf, err_ovf = ctx.parsed_json("sub/overflow.json")
            self.assertIsNone(obj_ovf)
            self.assertIsInstance(err_ovf, ValueError)

            with self.assertRaises(FileNotFoundError):
                ctx.read_bytes("missing_file.bin")

            # rel_native fast path + cache hit + fallback inside/outside repo
            target = repo / "sub" / "nan.json"
            rn1 = ctx.rel_native(target)
            rn2 = ctx.rel_native(target)
            self.assertEqual(rn1, rn2)
            rel_dotdot = Path(str(repo / "sub") + os.sep + ".." + os.sep + "sub" + os.sep + "nan.json")
            self.assertTrue(ctx.rel_native(rel_dotdot).endswith("nan.json"))
            self.assertEqual(ctx.rel_native(outside), str(outside))

            # non-git repo git-state fallbacks
            with mock.patch.object(sc_mod, "run_cmd", return_value=(128, "", "not a git repo")):
                with mock.patch.object(sc_mod, "_is_git_repo", return_value=False):
                    self.assertFalse(ctx.prewarm_refs([]))
                    self.assertFalse(ctx.prewarm_refs(["--bad"]))
                self.assertIsNone(ctx.ls_files())

    def test_changed_status_error_and_rename_truncation_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            ctx = ScanContext(repo)
            with mock.patch.object(ctx, "rev_parse", return_value=None):
                self.assertIsNone(ctx.changed_status("0" * 40, "1" * 40))
                self.assertIsNone(ctx.changed_files("0" * 40, "1" * 40))

            with mock.patch.object(ctx, "rev_parse", return_value="a" * 40):
                with mock.patch.object(sc_mod, "run_cmd", return_value=(1, "", "err")):
                    self.assertIsNone(ctx.changed_status("b1", "h1"))

                payload = "R100\x00old.py\x00new.py\x00M\x00ok.py\x00R100\x00trunc_only"
                with mock.patch.object(sc_mod, "run_cmd", return_value=(0, payload, "")):
                    entries = ctx.changed_status("b2", "h2")
                self.assertEqual(entries, [("D", "old.py"), ("A", "new.py"), ("M", "ok.py")])

                with mock.patch.object(sc_mod, "run_cmd", return_value=(0, "M", "")):
                    entries_trunc = ctx.changed_status("b3", "h3")
                self.assertEqual(entries_trunc, [])

    def test_python_ast_compile_warnings_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            f_comp_err = repo / "comp_err.py"
            f_comp_err.write_text("return 1\n", encoding="utf-8")
            f_comp_warn = repo / "comp_warn.py"
            f_comp_warn.write_text("def f():\n    return 1 is 1\n", encoding="utf-8")
            f_parse_warn = repo / "parse_warn.py"
            f_parse_warn.write_text('X = "\\z"\n', encoding="utf-8")
            f_parse_err = repo / "parse_err.py"
            f_parse_err.write_text("def broken(:\n", encoding="utf-8")

            # Direct combined parse + compile path
            ctx1 = ScanContext(repo)
            t1, e1, _ = ctx1.python_ast_and_warnings(f_comp_err, compile_code=True)
            self.assertIsNone(t1)
            self.assertIsInstance(e1, SyntaxError)

            t2, e2, w2 = ctx1.python_ast_and_warnings(f_comp_warn, compile_code=True)
            self.assertIsNotNone(t2)
            self.assertIsNone(e2)
            self.assertTrue(len(w2) >= 1)

            # Parse-only first, then compile-only path
            ctx2 = ScanContext(repo)
            tpw, epw, wpw = ctx2.python_ast_and_warnings(f_parse_warn, compile_code=False)
            self.assertIsNotNone(tpw)
            self.assertIsNone(epw)
            self.assertTrue(len(wpw) >= 1)

            tpe, epe, _ = ctx2.python_ast_and_warnings(f_parse_err, compile_code=False)
            self.assertIsNone(tpe)
            self.assertIsInstance(epe, SyntaxError)

            # Populate parse cache without compile, then trigger _compile_only()
            t_ok, e_ok, _ = ctx2.python_ast_and_warnings(f_comp_warn, compile_code=False)
            self.assertIsNotNone(t_ok)
            self.assertIsNone(e_ok)
            t_ok2, e_ok2, w_ok2 = ctx2.python_ast_and_warnings(f_comp_warn, compile_code=True)
            self.assertIsNotNone(t_ok2)
            self.assertIsNone(e_ok2)
            self.assertTrue(len(w_ok2) >= 1)

            t_ce, e_ce, _ = ctx2.python_ast_and_warnings(f_comp_err, compile_code=False)
            self.assertIsNotNone(t_ce)
            self.assertIsNone(e_ce)
            t_ce2, e_ce2, _ = ctx2.python_ast_and_warnings(f_comp_err, compile_code=True)
            self.assertIsNone(t_ce2)
            self.assertIsInstance(e_ce2, SyntaxError)

    def test_repo_files_and_collect_files_paths_and_blocked_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "a").mkdir()
            (repo / "b").mkdir()
            fa = repo / "a" / "one.py"
            fb = repo / "b" / "two.py"
            fa.write_text("x = 1\n", encoding="utf-8")
            fb.write_text("y = 2\n", encoding="utf-8")

            ctx = ScanContext(repo)
            # Single dir path, mixed file + dir paths, and scandir OSError fallback
            self.assertEqual(ctx.repo_files(paths=["a"], exts={".py"}), [fa])
            self.assertEqual(ctx.repo_files(paths=["a/one.py", "b"], exts={".py"}), [fa, fb])
            ctx_err = ScanContext(repo)
            with mock.patch.object(os, "scandir", side_effect=OSError("denied")):
                with mock.patch.object(sc_mod, "iter_repo_files", return_value=[fa]) as mock_iter:
                    self.assertEqual(ctx_err.repo_files(paths=None, exts={".py"}), [fa])
                    mock_iter.assert_called_once()

            # collect_files blocked branches and default_roots fallback
            rep1 = _make_report()
            self.assertEqual(ctx.collect_files(base="HEAD", head=None, report=rep1), [])
            self.assertEqual(rep1.decision, "BLOCKED")

            rep2 = _make_report()
            with mock.patch.object(sc_mod, "run_cmd", return_value=(128, "", "not a git repo")):
                with mock.patch.object(sc_mod, "_is_git_repo", return_value=False):
                    self.assertEqual(ctx.collect_files(base="HEAD~1", head="HEAD", report=rep2), [])
            self.assertTrue(any("Not a git repository" in r for r in rep2.blocked_reasons))

            ctx_git = ScanContext(REPO_ROOT)
            rep3 = _make_report()
            with mock.patch.object(ctx_git, "prewarm_refs", return_value=True):
                with mock.patch.object(ctx_git, "is_git_repo", return_value=True):
                    with mock.patch.object(ctx_git, "rev_parse", side_effect=lambda ref: "a" * 40 if ref == "HEAD" else None):
                        self.assertEqual(ctx_git.collect_files(base="HEAD", head="0" * 40, report=rep3), [])
            self.assertTrue(any("Invalid git revision" in r for r in rep3.blocked_reasons))

            rep4 = _make_report()
            with mock.patch.object(ctx_git, "is_git_repo", return_value=True):
                with mock.patch.object(ctx_git, "rev_parse", return_value="a" * 40):
                    with mock.patch.object(ctx_git, "changed_files", return_value=None):
                        self.assertEqual(ctx_git.collect_files(base="HEAD", head="HEAD", report=rep4), [])
            self.assertTrue(any("Failed to compute git diff" in r for r in rep4.blocked_reasons))

            self.assertEqual(ctx.collect_files(default_roots=["no_such_dir"]), [])
            self.assertEqual(ctx.collect_files(exts={".py"}), [fa, fb])

    def test_duck_typed_ctx_adapters_and_standard_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()
            fp = repo / "sample.cpp"
            fp.write_bytes(b"int Foo() { return 1; }\n")
            outside = root / "outside.cpp"
            outside.write_bytes(b"// outside\n")

            self.assertTrue(ctx_is_git_repo(repo, SimpleNamespace(is_git_repo=True)))
            self.assertTrue(ctx_is_git_repo(repo, SimpleNamespace(is_git_repo=lambda r: r == repo)))
            self.assertEqual(ctx_rev_parse(repo, "HEAD", SimpleNamespace(rev_parse=lambda r, ref: f"{r.name}:{ref}")), "repo:HEAD")

            self.assertEqual(ctx_changed_files(repo, "a", "b", SimpleNamespace(changed_files=["x.py"])), ["x.py"])
            self.assertEqual(
                ctx_changed_files(repo, "a", "b", SimpleNamespace(changed_files=lambda r, b, h: [b, h])),
                ["a", "b"],
            )

            self.assertEqual(ctx_deleted_files(repo, "--bad", "HEAD", None), [])
            bad_status_ctx = SimpleNamespace(
                changed_status=lambda r, b, h: [],
                deleted_files=["d1.py"],
            )
            self.assertEqual(ctx_deleted_files(repo, "a", "b", bad_status_ctx), ["d1.py"])
            self.assertEqual(ctx_deleted_files(repo, "a", "b", SimpleNamespace(deleted_files=lambda b, h: ["d2.py"])), ["d2.py"])
            self.assertEqual(
                ctx_deleted_files(repo, "a", "b", SimpleNamespace(deleted_files=lambda r, b, h: ["d3.py"])),
                ["d3.py"],
            )
            with mock.patch.object(sc_mod, "ctx_rev_parse", return_value=None):
                self.assertEqual(ctx_deleted_files(repo, "0" * 40, "1" * 40, None), [])
            with mock.patch.object(sc_mod, "ctx_rev_parse", return_value="a" * 40):
                with mock.patch.object(sc_mod, "run_cmd", return_value=(1, "", "err")):
                    self.assertEqual(ctx_deleted_files(repo, "a", "b", None), [])

            self.assertEqual(ctx_ls_files(repo, SimpleNamespace(ls_files=lambda r: ["a\\b.py"])), ["a/b.py"])
            with mock.patch.object(sc_mod, "run_cmd", return_value=(128, "", "not a git repo")):
                self.assertIsNone(ctx_ls_files(repo, None))

            self.assertEqual(ctx_read_bytes(fp, SimpleNamespace(read_bytes=lambda p: b"ok")), b"ok")
            self.assertEqual(ctx_read_bytes(fp, None), b"int Foo() { return 1; }\n")
            self.assertIn("Foo", ctx_read_text(fp, SimpleNamespace(read_text=lambda a, b: "")))
            self.assertIn("Foo", ctx_stripped_cpp(fp, "int Foo() {}", SimpleNamespace(stripped_cpp=lambda a, b: "")))
            self.assertEqual(len(ctx_cpp_methods(fp, "int Foo() { return 1; }", SimpleNamespace(cpp_methods=lambda a, b: []))), 1)

            self.assertEqual(ctx_load_waivers(repo, None, SimpleNamespace(waivers={"W": "ref"})), {"W": "ref"})
            self.assertEqual(ctx_load_waivers(repo, None, SimpleNamespace(waivers=lambda a, b: {})), {})

            self.assertEqual(ctx_rel_posix(fp, repo, SimpleNamespace(rel_posix=lambda a, b: "")), "sample.cpp")
            unnorm = root / "other" / ".." / "repo" / "sample.cpp"
            self.assertEqual(ctx_rel_posix(unnorm, repo, None), "sample.cpp")
            self.assertEqual(ctx_rel_posix(outside, repo, None), outside.as_posix())

            self.assertEqual(
                ctx_iter_repo_files(repo, None, {".cpp"}, SimpleNamespace(repo_files=lambda r, paths=None, exts=None: [fp])),
                [fp],
            )

            # run_standard_gate_cli in markdown and json formats
            for fmt in ("markdown", "json"):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = run_standard_gate_cli(
                        "Demo CLI",
                        lambda **kw: _make_report("DemoCLI", "DC"),
                        ["--repo", str(repo), "--format", fmt],
                    )
                self.assertEqual(rc, EXIT_PASS)
                self.assertTrue(buf.getvalue().strip())


class TestCacheCoverage(unittest.TestCase):
    def test_canonicalize_code_hash_and_hash_target_files(self) -> None:
        self.assertEqual(_canonicalize(Path("a/b/c.py")), "a/b/c.py")
        self.assertEqual(_canonicalize({3, 1, 2}), [1, 2, 3])

        class _Tag:
            def __str__(self) -> str:
                return "custom-tag"

        self.assertEqual(_canonicalize(_Tag()), "custom-tag")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            gates_dir = root / "gates"
            gates_dir.mkdir()
            (gates_dir / "mod.py").write_text("X = 1\n", encoding="utf-8")
            (root / "run_gates.py").write_text("Y = 2\n", encoding="utf-8")

            with mock.patch.object(Path, "read_bytes", side_effect=OSError("unreadable")):
                digest = compute_gate_code_hash(root)
            self.assertEqual(len(digest), 64)

            repo = root / "repo"
            repo.mkdir()
            existing = repo / "a.txt"
            existing.write_text("hello", encoding="utf-8")
            dec = repo / "decisions.md"
            dec.write_text("# decisions\n", encoding="utf-8")

            hashes = hash_target_files([Path("a.txt"), repo / "missing.txt"], repo=repo, ctx=None)
            self.assertEqual(hashes["missing.txt"], "MISSING")
            self.assertEqual(len(hashes["a.txt"]), 64)

            state = build_repo_state(repo, [existing], decisions_path=dec, ctx=None)
            self.assertEqual(len(state["decisions_hash"]), 64)

    def test_atomic_write_retries_and_cleanup_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "entry.json"
            real_replace = os.replace
            attempts = {"n": 0}

            def _flaky_replace(src: object, dst: object) -> None:
                attempts["n"] += 1
                if attempts["n"] == 1:
                    raise PermissionError("busy")
                real_replace(src, dst)

            with mock.patch.object(os, "replace", side_effect=_flaky_replace):
                with mock.patch.object(cache_mod.time, "sleep") as mock_sleep:
                    _atomic_write_json(target, {"ok": True})
            self.assertTrue(target.is_file())
            mock_sleep.assert_called_once()

            # Exhaust all 6 retries -> PermissionError + unlink error swallowed
            target2 = Path(td) / "entry2.json"
            with mock.patch.object(os, "replace", side_effect=PermissionError("locked")):
                with mock.patch.object(cache_mod.time, "sleep"):
                    with mock.patch.object(Path, "unlink", side_effect=OSError("unlink fail")):
                        with self.assertRaises(PermissionError):
                            _atomic_write_json(target2, {"ok": False})

            # Exhaust retries with normal unlink cleanup
            target3 = Path(td) / "entry3.json"
            with mock.patch.object(os, "replace", side_effect=PermissionError("locked")):
                with mock.patch.object(cache_mod.time, "sleep"):
                    with self.assertRaises(PermissionError):
                        _atomic_write_json(target3, {"ok": False})
            self.assertEqual([p.name for p in Path(td).glob("*.tmp") if "entry3" in p.name], [])

    def test_cache_corruption_validation_prune_and_clear_errors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            missing_dir = root / "does_not_exist"
            empty_cache = GateResultCache(missing_dir)
            empty_cache._prune_if_needed()
            self.assertEqual(empty_cache.clear(), 0)

            cdir = root / "cache"
            cache = GateResultCache(cdir, max_entries=1)
            self.assertIsNone(cache.get("invalid-key!"))
            self.assertFalse(cache.put("invalid-key!", _make_report()))

            k1 = "a" * 64
            k2 = "b" * 64
            cdir.mkdir(parents=True, exist_ok=True)
            entry_path = cdir / f"twom-gate-{k1}.json"

            # Corrupt bytes, non-dict JSON, wrong schema, mismatched key, non-dict report, bad report fields, blocked report
            bad_payloads = [
                b"\xff\xfe",
                b"[1, 2, 3]",
                json.dumps({"schema_version": 999, "key": k1, "report": {}}).encode(),
                json.dumps({"schema_version": 1, "key": k2, "report": {}}).encode(),
                json.dumps({"schema_version": 1, "key": k1, "report": "bad"}).encode(),
                json.dumps({"schema_version": 1, "key": k1, "report": {"missing_gate": True}}).encode(),
                json.dumps(
                    {
                        "schema_version": 1,
                        "key": k1,
                        "report": _make_report(blocked=True).to_dict(),
                    }
                ).encode(),
            ]
            for raw in bad_payloads:
                entry_path.write_bytes(raw)
                self.assertIsNone(cache.get(k1))

            # Valid put + utime OSError tolerated on get
            self.assertTrue(cache.put(k1, _make_report()))
            with mock.patch.object(os, "utime", side_effect=OSError("utime fail")):
                hit = cache.get(k1)
            self.assertIsNotNone(hit)
            assert hit is not None
            self.assertTrue(hit.cache_hit)

            # put() catches OSError from _atomic_write_json
            with mock.patch.object(cache_mod, "_atomic_write_json", side_effect=OSError("disk full")):
                self.assertFalse(cache.put(k2, _make_report()))

            # _prune_locked handles entry.stat OSError, unlink OSError, scandir OSError
            p2 = cdir / f"twom-gate-{k2}.json"
            p2.write_bytes(entry_path.read_bytes())

            class _BadStatEntry:
                name = f"twom-gate-{k1}.json"
                path = str(entry_path)

                def stat(self) -> object:
                    raise OSError("stat fail")

            class _FakeScandir:
                def __init__(self, items: list[object]) -> None:
                    self._items = items

                def __enter__(self) -> list[object]:
                    return self._items

                def __exit__(self, *exc: object) -> None:
                    return None

            with mock.patch.object(os, "scandir", return_value=_FakeScandir([_BadStatEntry()])):
                cache._prune_if_needed()

            with mock.patch.object(os, "scandir", side_effect=OSError("scan fail")):
                cache._prune_if_needed()
                self.assertEqual(cache.clear(), 0)

            with mock.patch.object(Path, "unlink", side_effect=OSError("unlink fail")):
                cache._prune_if_needed()

            with mock.patch.object(os, "unlink", side_effect=OSError("unlink fail")):
                self.assertEqual(cache.clear(), 0)


class TestRunGatesCoverage(unittest.TestCase):
    def test_lazy_getattr_parse_jobs_porcelain_and_cache_options(self) -> None:
        self.assertIs(run_gates.__getattr__("ScanContext"), ScanContext)
        self.assertIs(run_gates.__getattr__("GateResultCache"), GateResultCache)
        self.assertIs(run_gates.__getattr__("build_repo_state"), build_repo_state)
        with self.assertRaises(AttributeError):
            getattr(run_gates, "no_such_runner_attr_twom")

        with self.assertRaises(ValueError):
            run_gates._parse_jobs("not-a-number", 3)
        with self.assertRaises(ValueError):
            run_gates._parse_jobs("0", 3)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()
            explicit_dec = root / "custom_decisions.md"
            self.assertEqual(run_gates._resolve_effective_decisions(repo, explicit_dec), explicit_dec)

            dirty_paths, _, status_lines = run_gates._parse_porcelain_dirty_paths(
                repo,
                '\nR  old.py -> new.py\n?? "dir/with space.py"\n',
            )
            self.assertEqual(len(status_lines), 2)
            self.assertEqual(dirty_paths[0].name, "new.py")
            self.assertEqual(dirty_paths[1].name, "with space.py")

            ctx = ScanContext(repo)
            extras = run_gates._collect_untracked_or_external_paths(repo, ctx, ["nonexistent.py"], set())
            self.assertEqual(len(extras), 1)

            # _build_workspace_cache_state returns None when git status fails
            with mock.patch.object(ctx, "prewarm_refs", return_value=True):
                with mock.patch.object(ctx, "rev_parse", return_value="a" * 40):
                    with mock.patch.object(run_gates, "run_cmd", return_value=(1, "", "status err")):
                        self.assertIsNone(
                            run_gates._build_workspace_cache_state(repo, ctx, None, None, None, None, None, None)
                        )

            # _compute_art_hydration_digest: paths branch with ArtSource/ + external file + OSError + missing
            art_file = repo / "ArtSource" / "tex.png"
            art_file.parent.mkdir(parents=True)
            art_file.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
            ext_file = root / "external.png"
            ext_file.write_bytes(b"1234")
            digest1 = run_gates._compute_art_hydration_digest(repo, ctx, None, None, ["ArtSource/tex.png", str(ext_file)])
            self.assertEqual(len(digest1), 64)

            with mock.patch.object(ctx, "changed_files", return_value=["ArtSource/missing.png", "ArtSource/tex.png"]):
                with mock.patch.object(Path, "stat", side_effect=OSError("stat err")):
                    digest2 = run_gates._compute_art_hydration_digest(repo, ctx, "HEAD~1", "HEAD", None)
            self.assertEqual(len(digest2), 64)

            # _gate_cache_options non-cacheable gates + requirements-architecture
            args = run_gates.build_parser().parse_args(["code-quality", "--run-tools", "--run-tests", "--no-git"])
            self.assertIsNone(run_gates._gate_cache_options("correctness-maintainability", args, None, None, None))
            self.assertIsNone(run_gates._gate_cache_options("code-quality", args, None, None, None))
            self.assertIsNone(run_gates._gate_cache_options("art-quality", args, None, None, None))
            ra_opts = run_gates._gate_cache_options("requirements-architecture", args, None, None, None)
            self.assertIsNotNone(ra_opts)
            assert ra_opts is not None
            self.assertTrue(ra_opts["no_git"])

    def test_dispatch_spec_gates_test_impact_forwarding_and_cli_errors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            ctx = ScanContext(repo)
            base_args = run_gates.build_parser().parse_args([])

            # Spec gates without --spec return BLOCKED
            for gname in ("product-spec", "art-inventory", "art-quality", "requirements-architecture"):
                rep = run_gates._dispatch_gate(
                    gname, repo=repo, args=base_args, spec=None, product_spec=None, decisions=None, art_dir=None, ctx=ctx
                )
                self.assertEqual(rep.decision, "BLOCKED", gname)

            with self.assertRaises(ValueError):
                run_gates._dispatch_gate(
                    "unsupported-gate-name",
                    repo=repo,
                    args=base_args,
                    spec=None,
                    product_spec=None,
                    decisions=None,
                    art_dir=None,
                    ctx=ctx,
                )

            # test-impact forwarding for explicit_jobs, --tier nightly, --coverage, --coverage-out, --coverage-config
            cov_out = repo / "cov_out"
            cov_cfg = repo / "my.coveragerc"
            ti_args = run_gates.build_parser().parse_args(
                [
                    "test-impact",
                    "--tier",
                    "nightly",
                    "--coverage",
                    "--coverage-out",
                    str(cov_out),
                    "--coverage-config",
                    str(cov_cfg),
                ]
            )
            with mock.patch.object(run_gates, "run_test_impact_gate", return_value=_make_report("Test Impact", "TI")) as m_ti:
                rep_ti = run_gates._dispatch_gate(
                    "test-impact",
                    repo=repo,
                    args=ti_args,
                    spec=None,
                    product_spec=None,
                    decisions=None,
                    art_dir=None,
                    ctx=ctx,
                    explicit_jobs=3,
                )
            self.assertEqual(rep_ti.decision, "PASS")
            _, kwargs = m_ti.call_args
            self.assertEqual(kwargs["max_workers"], 3)
            self.assertEqual(kwargs["tier"], "nightly")
            self.assertTrue(kwargs["coverage_enabled"])
            self.assertEqual(kwargs["coverage_out"], cov_out.resolve())
            self.assertEqual(kwargs["coverage_config"], cov_cfg.resolve())

            # Fail-fast passes Tier-0 and proceeds to rest batch; markdown skipped footers
            reports, skipped, ff, tp = run_gates._execute_selected_gates(
                ["repo-hygiene", "python-quality"],
                lambda name: _make_report(name),
                jobs=1,
                fail_fast=True,
                two_phase=False,
            )
            self.assertEqual(len(reports), 2)
            self.assertEqual(skipped, [])
            self.assertFalse(ff)
            self.assertFalse(tp)

            md_args = run_gates.build_parser().parse_args(["python-quality", "--format", "markdown"])
            buf1 = io.StringIO()
            with contextlib.redirect_stdout(buf1):
                rc1 = run_gates._aggregate_and_emit(
                    [_make_report("Python", fail=True)],
                    ["test-impact"],
                    skipped_by_fail_fast=False,
                    skipped_by_two_phase=True,
                    args=md_args,
                    jobs=1,
                    two_phase=True,
                    total_duration_ms=1.0,
                )
            self.assertEqual(rc1, EXIT_FAIL)
            self.assertIn("Two-phase barrier skipped", buf1.getvalue())

            buf2 = io.StringIO()
            with contextlib.redirect_stdout(buf2):
                rc2 = run_gates._aggregate_and_emit(
                    [_make_report("Repo", fail=True)],
                    ["python-quality"],
                    skipped_by_fail_fast=True,
                    skipped_by_two_phase=False,
                    args=md_args,
                    jobs=1,
                    two_phase=False,
                    total_duration_ms=1.0,
                )
            self.assertEqual(rc2, EXIT_FAIL)
            self.assertIn("Fail-fast skipped", buf2.getvalue())

            # _tolerate_console_encoding ignores reconfigure errors
            class _BadStream:
                def reconfigure(self, **kwargs: object) -> None:
                    raise ValueError("unsupported")

            with mock.patch.object(sys, "stdout", _BadStream()):
                run_gates._tolerate_console_encoding()

            # CLI error exits: empty gates, unknown gate, invalid --jobs
            rc_empty, _, _ = _capture_run_gates([])
            self.assertEqual(rc_empty, EXIT_BLOCKED)

            rc_unk, _, err_unk = _capture_run_gates(["no-such-gate"])
            self.assertEqual(rc_unk, EXIT_BLOCKED)
            self.assertIn("unknown gate", err_unk)

            rc_jobs, _, err_jobs = _capture_run_gates(["python-quality", "--jobs", "0"])
            self.assertEqual(rc_jobs, EXIT_BLOCKED)
            self.assertIn("Invalid --jobs", err_jobs)


class TestCoverageReportCoverage(unittest.TestCase):
    def test_discovery_rcfile_normalization_and_formatting(self) -> None:
        with mock.patch.object(cr.importlib.util, "find_spec", return_value=object()):
            self.assertTrue(cr.coverage_available())
        with mock.patch.object(cr.importlib.util, "find_spec", return_value=None):
            self.assertFalse(cr.coverage_available())

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()

            explicit_rc = root / "custom.rc"
            self.assertEqual(cr.resolve_rcfile(repo, explicit_rc), explicit_rc.resolve())
            # Without repo/.coveragerc, falls back to repository's real .coveragerc
            self.assertEqual(cr.resolve_rcfile(repo), (REPO_ROOT / ".coveragerc").resolve())
            # When neither exists, returns repo/.coveragerc candidate
            with mock.patch.object(Path, "is_file", return_value=False):
                self.assertEqual(cr.resolve_rcfile(repo), (repo / ".coveragerc").resolve())

            (repo / ".coveragerc").write_text("[run]\ndata_file = old\nparallel = True\n", encoding="utf-8")
            self.assertEqual(cr.resolve_rcfile(repo), (repo / ".coveragerc").resolve())

            # _build_temp_rcfile: existing [run], missing [run], and missing file
            rc_out1 = root / "out1.rc"
            cr._build_temp_rcfile(repo / ".coveragerc", root / ".cov", rc_out1)
            rc1_text = rc_out1.read_text(encoding="utf-8")
            self.assertNotIn("data_file = old", rc1_text)
            self.assertIn("data_file = ", rc1_text)

            no_run_rc = root / "norun.rc"
            no_run_rc.write_text("[report]\nskip_empty = True\n", encoding="utf-8")
            rc_out2 = root / "out2.rc"
            cr._build_temp_rcfile(no_run_rc, root / ".cov2", rc_out2)
            self.assertTrue(rc_out2.read_text(encoding="utf-8").startswith("[run]\ndata_file = "))

            rc_out3 = root / "out3.rc"
            cr._build_temp_rcfile(root / "missing.rc", root / ".cov3", rc_out3)
            self.assertIn("patch = subprocess", rc_out3.read_text(encoding="utf-8"))

            # Suite discovery across core, tools, and all with exclusions
            for rel in (
                "quality-gates/tests/test_alpha.py",
                "quality-gates/tests/helper.py",
                "tests/test_pipeline_git_fixture.py",
                "tools/perf/perf_test.py",
                "tools/terrain/test_shuangjin_terrain.py",
                "tools/terrain/test_mesh.py",
                "tools/art/test_shuangjin_old.py",
                "tools/art/test_palette.py",
                "tools/art/verify_release_notices.py",
                "tools/test_phase2_tooling.py",
            ):
                p = repo / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("# test\n", encoding="utf-8")

            core_suites = cr.discover_scoped_suites(repo, group="core")
            self.assertEqual(core_suites, ["quality-gates/tests/test_alpha.py", "tests/test_pipeline_git_fixture.py"])
            tools_suites = cr.discover_scoped_suites(repo, group="tools")
            self.assertIn("tools/perf/perf_test.py", tools_suites)
            self.assertIn("tools/terrain/test_mesh.py", tools_suites)
            self.assertIn("tools/art/test_palette.py", tools_suites)
            self.assertIn("tools/art/verify_release_notices.py", tools_suites)
            self.assertIn("tools/test_phase2_tooling.py", tools_suites)
            self.assertNotIn("tools/terrain/test_shuangjin_terrain.py", tools_suites)
            self.assertNotIn("tools/art/test_shuangjin_old.py", tools_suites)
            self.assertEqual(cr.discover_scoped_suites(repo, group="all"), sorted(set(core_suites + tools_suites)))

            # Aggregation and formatting
            empty_sum = cr.build_directory_summary({"files": "not-dict"}, repo)
            self.assertEqual(empty_sum["total"]["percent"], 0.0)
            self.assertEqual(cr._directory_bucket("tools/dcc/hero/animation/rig.py"), "tools/dcc/hero/animation")
            self.assertEqual(cr._directory_bucket("tools/dcc/shuangjin_r2/engine/cameras.py"), "tools/dcc/shuangjin_r2")
            with mock.patch.dict(os.environ, {"COVERAGE_FILE": "/ext/.cov", "COVERAGE_PROCESS_START": "/ext/.rc"}):
                san = cr._sanitized_cov_env()
            self.assertNotIn("COVERAGE_FILE", san)
            self.assertNotIn("COVERAGE_PROCESS_START", san)

            summary = cr.build_directory_summary(_sample_cov_json(repo), repo)
            self.assertEqual(summary["total"]["files"], 8)
            buckets = {d["directory"] for d in summary["directories"]}
            self.assertTrue(
                {
                    ".agents/skills/workflow/scripts",
                    "quality-gates",
                    "tests",
                    "tools/shuangjin/common",
                    "tools/perf",
                    "misc",
                    ".",
                }.issubset(buckets)
            )
            txt = cr.format_directory_table(summary, show_files=True)
            self.assertIn("TOTAL", txt)
            self.assertIn("quality-gates/gates/common.py", txt)
            md = cr.format_directory_markdown(summary)
            self.assertIn("| **TOTAL** |", md)

            # _extract_tail and _decode_stream
            self.assertEqual(cr._extract_tail("", ""), "(no output)")
            self.assertTrue(cr._extract_tail("x" * 600, "").startswith("..."))
            self.assertEqual(cr._decode_stream(b"abc\xff"), "abc\ufffd")
            self.assertEqual(cr._decode_stream(None), "")

    def test_real_subprocess_collection_and_error_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "mini_repo"
            pkg = repo / "pkg"
            pkg.mkdir(parents=True)
            (pkg / "math_mod.py").write_text(
                "def double(n: int) -> int:\n    return n * 2\n",
                encoding="utf-8",
            )
            (pkg / "test_math_mod.py").write_text(
                "import unittest\n"
                "from pkg.math_mod import double\n"
                "class T(unittest.TestCase):\n"
                "    def test_double(self):\n"
                "        self.assertEqual(double(3), 6)\n",
                encoding="utf-8",
            )
            rcfile = repo / ".coveragerc"
            rcfile.write_text(
                "[run]\nparallel = True\nsource = pkg\nomit = pkg/test_*.py\n[report]\nskip_empty = True\n",
                encoding="utf-8",
            )
            out_dir = root / "out"

            # Real end-to-end coverage collection + combine + JSON + out_dir artifacts when coverage is installed
            mock_summary = {
                "available": True,
                "total": {"files": 1, "statements": 2, "covered": 2, "missed": 0, "percent": 100.0},
                "directories": [],
                "files": [],
            }
            if cr.coverage_available():
                results, summary = cr.run_suites_with_coverage(
                    repo,
                    ["pkg/test_math_mod.py"],
                    rcfile=rcfile,
                    max_workers=1,
                    timeout_sec=30,
                    out_dir=out_dir,
                )
                self.assertEqual(len(results), 1)
                self.assertEqual(results[0].status, "PASS", results[0].tail)
                self.assertTrue(summary["available"])
                self.assertEqual(summary["total"]["percent"], 100.0)
                self.assertTrue((out_dir / "coverage-summary.json").is_file())
                self.assertTrue((out_dir / "coverage-report.txt").is_file())
            else:
                summary = mock_summary

            # _run_suite_under_coverage: FAIL, TIMEOUT, OSError
            fake_proc_fail = subprocess.CompletedProcess(["py"], 1, stdout="out", stderr="AssertionError: bad")
            with mock.patch.dict(os.environ, {"PYTHONPATH": str(root), "GIT_DIR": "/fake"}, clear=False):
                with mock.patch.object(cr.subprocess, "run", return_value=fake_proc_fail) as m_run:
                    res_fail = cr._run_suite_under_coverage(repo, "pkg/test_math_mod.py", rcfile, 10)
            self.assertEqual(res_fail.status, "FAIL")
            self.assertIn("AssertionError", res_fail.tail)
            sent_env = m_run.call_args.kwargs["env"]
            self.assertNotIn("GIT_DIR", sent_env)
            self.assertIn(str(root), sent_env["PYTHONPATH"])

            to_exc = subprocess.TimeoutExpired(["py"], 5, output=b"out", stderr=b"hung")
            with mock.patch.object(cr.subprocess, "run", side_effect=to_exc):
                res_to = cr._run_suite_under_coverage(repo, "pkg/test_math_mod.py", rcfile, 5)
            self.assertEqual(res_to.status, "TIMEOUT")
            self.assertIn("Timed out after 5s", res_to.tail)

            with mock.patch.object(cr.subprocess, "run", side_effect=OSError("spawn failed")):
                res_err = cr._run_suite_under_coverage(repo, "pkg/test_math_mod.py", rcfile, 5)
            self.assertEqual(res_err.status, "ERROR")
            self.assertEqual(res_err.returncode, 127)

            # preflight_rcfile PASS, config FAIL, and OSError
            with mock.patch.object(
                cr.subprocess, "run", return_value=subprocess.CompletedProcess(["py"], 0, stdout="", stderr="")
            ):
                self.assertEqual(cr.preflight_rcfile(repo, rcfile), (True, ""))
            with mock.patch.object(
                cr.subprocess, "run", return_value=subprocess.CompletedProcess(["py"], 1, stdout="", stderr="bad patch")
            ):
                ok_pf, err_pf = cr.preflight_rcfile(repo, rcfile)
                self.assertFalse(ok_pf)
                self.assertIn("bad patch", err_pf)
            with mock.patch.object(cr.subprocess, "run", side_effect=OSError("no python")):
                ok_os, err_os = cr.preflight_rcfile(repo, rcfile)
                self.assertFalse(ok_os)
                self.assertIn("no python", err_os)

            # combine_and_summarize error paths: combine OSError, combine rc!=0, json rc!=0, bad JSON, non-dict, write OSError
            with mock.patch.object(cr.subprocess, "run", side_effect=OSError("combine spawn")):
                self.assertFalse(cr.combine_and_summarize(repo, rcfile)["available"])
            comb_fail = subprocess.CompletedProcess(["py"], 1, stdout="", stderr="No data to combine")
            with mock.patch.object(cr.subprocess, "run", return_value=comb_fail):
                comb_bad = cr.combine_and_summarize(repo, rcfile)
            self.assertFalse(comb_bad["available"])
            self.assertIn("No data to combine", comb_bad["error"])

            ok_comb = subprocess.CompletedProcess(["py"], 0, stdout="", stderr="")
            fail_json = subprocess.CompletedProcess(["py"], 1, stdout="", stderr="No data to report.")
            with mock.patch.object(cr.subprocess, "run", side_effect=[ok_comb, fail_json]):
                bad_sum = cr.combine_and_summarize(repo, rcfile)
            self.assertFalse(bad_sum["available"])
            self.assertIn("No data", bad_sum["error"])

            def _write_json_payload(payload_text: str):
                def _fake_run(cmd, **_kw):
                    if "json" in cmd:
                        Path(cmd[cmd.index("-o") + 1]).write_text(payload_text, encoding="utf-8")
                    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
                return _fake_run

            with mock.patch.object(cr.subprocess, "run", side_effect=_write_json_payload("{bad")):
                self.assertFalse(cr.combine_and_summarize(repo, rcfile)["available"])
            with mock.patch.object(cr.subprocess, "run", side_effect=_write_json_payload("[1, 2]")):
                self.assertFalse(cr.combine_and_summarize(repo, rcfile)["available"])
            occupied = root / "occupied_out"
            occupied.write_text("file", encoding="utf-8")
            with mock.patch.object(cr.subprocess, "run", side_effect=_write_json_payload('{"files": {}}')):
                occ_sum = cr.combine_and_summarize(repo, rcfile, out_dir=occupied)
            self.assertFalse(occ_sum["available"])
            self.assertIn("failed to write coverage artifacts", occ_sum["error"])

            # run_suites_with_coverage when coverage unavailable and parallel ThreadPoolExecutor path
            with mock.patch.object(cr, "coverage_available", return_value=False):
                unavail_res, unavail_sum = cr.run_suites_with_coverage(repo, ["pkg/test_math_mod.py"])
            self.assertEqual(unavail_res, [])
            self.assertFalse(unavail_sum["available"])

            with mock.patch.object(cr, "coverage_available", return_value=True):
                with mock.patch.object(
                    cr,
                    "_run_suite_under_coverage",
                    side_effect=lambda r, t, rc, to: cr.SuiteRunResult(t, "PASS", 5, 0),
                ):
                    with mock.patch.object(cr, "combine_and_summarize", return_value=summary):
                        par_res, par_sum = cr.run_suites_with_coverage(
                            repo,
                            ["pkg/a.py", "pkg/b.py"],
                            rcfile=rcfile,
                            max_workers=2,
                        )
            self.assertEqual([r.target for r in par_res], ["pkg/a.py", "pkg/b.py"])
            self.assertTrue(par_sum["available"])

    def test_cli_formats_json_out_fail_under_and_error_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ok_summary = {
                "available": True,
                "total": {"files": 1, "statements": 100, "covered": 90, "missed": 10, "percent": 90.0},
                "directories": [
                    {"directory": "quality-gates", "files": 1, "statements": 100, "covered": 90, "missed": 10, "percent": 90.0}
                ],
                "files": [{"file": "quality-gates/a.py", "statements": 100, "covered": 90, "missed": 10, "percent": 90.0}],
            }
            ok_results = [cr.SuiteRunResult("quality-gates/tests/test_a.py", "PASS", 12, 0)]

            # --format text + --show-files + --json-out + --fail-under passing
            json_out = root / "sub" / "sum.json"
            with mock.patch.object(cr, "discover_scoped_suites", return_value=["quality-gates/tests/test_a.py"]):
                with mock.patch.object(cr, "run_suites_with_coverage", return_value=(ok_results, ok_summary)):
                    rc, out, _ = _capture_cov_cli(
                        ["--repo", str(root), "--show-files", "--json-out", str(json_out), "--fail-under", "85"]
                    )
            self.assertEqual(rc, 0)
            self.assertIn("quality-gates/a.py", out)
            self.assertTrue(json_out.is_file())

            # --format markdown + --fail-under failing
            with mock.patch.object(cr, "run_suites_with_coverage", return_value=(ok_results, ok_summary)):
                rc_md, out_md, _ = _capture_cov_cli(
                    ["--repo", str(root), "--suites", "a.py", "--format", "markdown", "--fail-under", "95"]
                )
            self.assertEqual(rc_md, 1)
            self.assertIn("| `quality-gates` |", out_md)

            # --format json
            with mock.patch.object(cr, "run_suites_with_coverage", return_value=(ok_results, ok_summary)):
                rc_js, out_js, _ = _capture_cov_cli(["--repo", str(root), "--suites", "a.py", "--format", "json"])
            self.assertEqual(rc_js, 0)
            parsed = json.loads(out_js)
            self.assertEqual(parsed["coverage"]["total"]["percent"], 90.0)

            # Failing suite in text mode -> prints to stderr, exits 1
            fail_res = [cr.SuiteRunResult("a.py", "FAIL", 15, 1, "boom")]
            with mock.patch.object(cr, "run_suites_with_coverage", return_value=(fail_res, ok_summary)):
                rc_fail, _, err_fail = _capture_cov_cli(["--repo", str(root), "--suites", "a.py"])
            self.assertEqual(rc_fail, 1)
            self.assertIn("FAIL: a.py", err_fail)

            # Unavailable coverage -> exits 2
            unavail = {
                "available": False,
                "error": "missing coverage",
                "total": {"files": 0, "statements": 0, "covered": 0, "missed": 0, "percent": 0.0},
                "directories": [],
                "files": [],
            }
            with mock.patch.object(cr, "run_suites_with_coverage", return_value=([], unavail)):
                rc_unavail, _, err_unavail = _capture_cov_cli(["--repo", str(root), "--suites", "a.py"])
            self.assertEqual(rc_unavail, 2)
            self.assertIn("Coverage unavailable", err_unavail)

    def test_repo_coveragerc_stays_below_windows_env_limit_and_preflights(self) -> None:
        rc_path = REPO_ROOT / ".coveragerc"
        rc_text = rc_path.read_text(encoding="utf-8")

        # Guard against character-class letter-range globs (e.g. [a-mo-z]*.py) that silently hide new modules.
        in_omit = False
        explicit_omits: List[str] = []
        for raw_line in rc_text.splitlines():
            stripped = raw_line.strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                in_omit = False
                continue
            if not stripped or stripped.startswith(("#", ";")):
                continue
            if "=" in raw_line and raw_line[:1] not in (" ", "\t"):
                key, _, val = raw_line.partition("=")
                in_omit = key.strip().lower() == "omit"
                if in_omit and val.strip():
                    for item in val.split(","):
                        if item.strip():
                            explicit_omits.append(item.strip())
                continue
            if in_omit and raw_line[:1] in (" ", "\t"):
                explicit_omits.append(stripped)

        self.assertTrue(explicit_omits)
        for pat in explicit_omits:
            self.assertNotIn("[", pat, f"Unexpected character-class glob in .coveragerc omit: {pat}")
            if "*" not in pat and "?" not in pat:
                self.assertTrue(
                    (REPO_ROOT / pat).is_file(),
                    f"Explicit .coveragerc omit entry does not exist on disk: {pat}",
                )

        # Verify split run/report _build_temp_rcfile behavior (works even without coverage installed).
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            run_rc = cr._build_temp_rcfile(
                rc_path, tdp / ".cov", tdp / "run.rc", repo=REPO_ROOT, strip_report_omit=True
            )
            rep_rc = cr._build_temp_rcfile(
                rc_path, tdp / ".cov", tdp / "rep.rc", repo=REPO_ROOT, strip_report_omit=False
            )
            run_txt = run_rc.read_text(encoding="utf-8")
            rep_txt = rep_rc.read_text(encoding="utf-8")
            self.assertNotIn("tools/dcc/shuangjin_r2/core.py", run_txt)
            self.assertIn("tools/dcc/shuangjin_r2/core.py", rep_txt)

            if not cr.coverage_available():
                return
            from coverage.config import read_coverage_config

            deep_worktree = Path("C:/Users/example/.t3/worktrees/the-winds-of-murim/t3-0123456789abcdef-deep")
            temp_rc_deep = cr._build_temp_rcfile(
                rc_path, tdp / ".cov_deep", tdp / "deep.rc", repo=deep_worktree, strip_report_omit=True
            )
            cfg_deep = read_coverage_config(str(temp_rc_deep), warn=lambda *_a: None)
            self.assertLess(len(cfg_deep.serialize()), 10000)

            cfg_rep = read_coverage_config(str(rep_rc), warn=lambda *_a: None)
            self.assertTrue(cfg_rep.report_omit)

            ok, err = cr.preflight_rcfile(REPO_ROOT, run_rc)
            self.assertTrue(ok, err)


if __name__ == "__main__":
    unittest.main()
