"""Comprehensive regression tests for release_pipeline_docs.py."""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Iterator

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parents[3]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(REPO_ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tests"))

import release_pipeline_docs as mod
from pipeline_git_fixture import use_native_git_on_windows

_GIT_ENV_STRIP = frozenset(
    {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR"}
)


def _git(cwd: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_ENV_STRIP}
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return proc.stdout.strip()


def _write(path: Path, content: str | bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8", newline="\n")
    return path


class _ThreadLocalStdout:
    """Thread-safe stdout proxy allowing concurrent _run_cli calls inside a single test process."""

    def __init__(self, fallback: io.TextIOBase) -> None:
        self._fallback = fallback
        self._local = threading.local()

    def set_buffer(self, buf: io.StringIO | None) -> None:
        self._local.buf = buf

    def write(self, s: str) -> int:
        target = getattr(self._local, "buf", None)
        return (target if target is not None else self._fallback).write(s)

    def flush(self) -> None:
        target = getattr(self._local, "buf", None)
        (target if target is not None else self._fallback).flush()

    def __getattr__(self, name: str) -> object:
        return getattr(self._fallback, name)


_STDOUT_PROXY: _ThreadLocalStdout | None = None


def _run_cli(argv: list[str]) -> tuple[int, dict]:
    buf = io.StringIO()
    if _STDOUT_PROXY is not None:
        _STDOUT_PROXY.set_buffer(buf)
        try:
            rc = mod.main(argv)
        finally:
            _STDOUT_PROXY.set_buffer(None)
    else:
        with contextlib.redirect_stdout(buf):
            rc = mod.main(argv)
    return rc, json.loads(buf.getvalue())


def _init_doc_repo(repo: Path) -> str:
    _git(repo, "init", "-q", "-b", "main")
    cfg = repo / ".git" / "config"
    cfg.write_text(
        cfg.read_text(encoding="utf-8")
        + "\n[user]\n\tname = Doc Tester\n\temail = doc@example.com\n"
        + "[core]\n\tautocrlf = false\n[gc]\n\tauto = 0\n[commit]\n\tgpgsign = false\n",
        encoding="utf-8",
        newline="\n",
    )
    _write(repo / ".gitignore", ".agents/\n__pycache__/\n")
    _write(repo / "VERSION", "0.2.20\n")
    _write(
        repo / "Config" / "DefaultGame.ini",
        "[/Script/EngineSettings.GeneralProjectSettings]\n"
        "ProjectVersion=0.2.20\n\n"
        "[/Script/UnrealEd.ProjectPackagingSettings]\n"
        '+MapsToCook=(FilePath="/Game/Maps/L_Shuangjin")\n',
    )
    _write(repo / "docs" / "README.md", "# Project\n\nSee [Scope](scope.md#current-build).\n")
    _write(
        repo / "docs" / "scope.md",
        "# Roadmap\n\n## Current build\n\nShuangjin active. See [v0.2.0](decisions.md#v020-decisions) and [Func](#my_snake_case_helper).\n\n## `my_snake_case_helper`\n\nDetails.\n",
    )
    _write(repo / "docs" / "vision.md", "# Vision\n\nOpen world.\n")
    _write(
        repo / "docs" / "decisions.md",
        '# Decisions\n\n## Standing rules\n\n| <a id="v020-decisions"></a>v0.2.0 | Approved |\n',
    )
    _write(repo / "docs" / "tech-debt.md", "# Tech Debt\n")
    _write(repo / "docs" / "specs" / "v0.1.0.md", "# Historical Spec\n")
    _write(
        repo / "docs" / "atlas" / "cities" / "shuangjin" / "README.md",
        "# Shuangjin · Two crossings\n\nSee [South crossing](#first-blockout--south-arch).\n\n### First blockout · south arch\n\nDetails.\n",
    )
    _write(repo / "ArtSource" / "ART_README.md", "# Art Inventory\n\nBaseline.\n")
    _write(repo / "ArtSource" / "Shuangjin" / "CITY_PROGRESS.md", "# Shuangjin Progress\n")
    _write(
        repo / "quality-gates" / "run_gates.py",
        'AVAILABLE_GATES = {\n    "repo-hygiene": "Hygiene",\n    "security-privacy": "Security",\n}\n'
        'GATE_PRESETS = {\n    "pr-fast": ("repo-hygiene", "security-privacy"),\n}\n'
        "def run_all(repo):\n    return 0\n",
    )
    _write(
        repo / "quality-gates" / "README.md",
        "# Quality Gates\n\n- `repo-hygiene`\n- `security-privacy`\n",
    )
    _write(
        repo / "Source" / "MurimGame" / "Public" / "Core" / "MurimCollisionChannels.h",
        '#pragma once\nconstexpr const char* kEndpoint = "https://alpha.local";\nconstexpr ECollisionChannel ECC_MurimTerrain = ECC_GameTraceChannel1;\n',
    )
    _write(
        repo / "Content" / "Data" / "ShuangjinFlags.json",
        '{"schemaVersion": 1, "enabled": true}\n',
    )
    _write(
        repo / "tools" / "city" / "planner.py",
        "def build_plan(seed: int) -> int:\n    return seed + 1\n",
    )
    _write(
        repo / "tools" / "city" / "test_planner.py",
        "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): pass\n",
    )
    _write(
        repo / ".agents" / "orchestrator.json",
        json.dumps(
            {
                "schemaVersion": 1,
                "releasePipeline": {
                    "gates": ["repo-hygiene", "security-privacy"],
                    "documentation": {
                        "enabled": True,
                        "allowNewDocs": False,
                        "allowedDocPaths": list(mod.DEFAULT_ALLOWED_DOC_PATHS),
                        "immutableDocPaths": [
                            "docs/decisions.md",
                            "docs/tech-debt.md",
                            "docs/specs/",
                            "docs/reviews/",
                        ],
                    },
                },
            },
            indent=2,
        )
        + "\n",
    )
    _git(repo, "add", "-f", ".")
    _git(repo, "commit", "-q", "-m", "base")
    shutil.rmtree(repo / ".git" / "hooks", ignore_errors=True)
    return _git(repo, "rev-parse", "HEAD")


class TestReleasePipelineDocs(unittest.TestCase):
    _cls_tmp: tempfile.TemporaryDirectory[str]
    _base_repo_tpl: Path
    _base_sha: str
    _orig_stdout: io.TextIOBase

    @classmethod
    def setUpClass(cls) -> None:
        global _STDOUT_PROXY
        use_native_git_on_windows(cls)
        cls._orig_stdout = sys.stdout
        _STDOUT_PROXY = _ThreadLocalStdout(cls._orig_stdout)
        sys.stdout = _STDOUT_PROXY  # type: ignore[assignment]
        cls._cls_tmp = tempfile.TemporaryDirectory()
        cls._base_repo_tpl = Path(cls._cls_tmp.name) / "tpl"
        cls._base_repo_tpl.mkdir()
        cls._base_sha = _init_doc_repo(cls._base_repo_tpl)

    @classmethod
    def tearDownClass(cls) -> None:
        global _STDOUT_PROXY
        sys.stdout = cls._orig_stdout
        _STDOUT_PROXY = None
        cls._cls_tmp.cleanup()

    @contextlib.contextmanager
    def _temp_repo(self) -> Iterator[Path]:
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "repo"
            shutil.copytree(self._base_repo_tpl, dst)
            yield dst

    def _run_parallel(self, funcs: list[Callable[[], None]], max_workers: int = 4) -> None:
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futs = [pool.submit(fn) for fn in funcs]
            for fut in futs:
                fut.result()

    def _clone_repo(self) -> Path:
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        dst = Path(td.name) / "repo"
        shutil.copytree(self._base_repo_tpl, dst)
        return dst

    def test_analyze_detects_new_gate_cli_flag_and_doc2_drift(self) -> None:
        repo = self._clone_repo()
        _write(
            repo / "quality-gates" / "run_gates.py",
            'import argparse\n'
            'AVAILABLE_GATES = {\n    "repo-hygiene": "Hygiene",\n    "security-privacy": "Security",\n    "docs-sync": "Docs",\n}\n'
            'GATE_PRESETS = {\n    "pr-fast": ("repo-hygiene", "security-privacy"),\n    "unified-pr": ("repo-hygiene",),\n}\n'
            "def run_all(repo, strict: bool = False):\n    return 0\n"
            'def build_cli():\n    p = argparse.ArgumentParser()\n    s = p.add_subparsers()\n    s.add_parser("verify")\n    p.add_argument("--strict-docs")\n',
        )
        _git(repo, "commit", "-q", "-am", "add docs-sync gate")

        rc, out = _run_cli(
            [
                "analyze",
                "--config",
                str(repo / ".agents" / "orchestrator.json"),
                "--repo",
                str(repo),
                "--base",
                self._base_sha,
                "--head",
                "HEAD",
            ]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(out["needsDocUpdate"])
        self.assertEqual(out["reason"], "deterministic_doc_issues_found")
        self.assertIn("quality-gates/README.md", out["candidateDocs"])
        self.assertTrue(any(i["rule"] == "DOC-2" and "docs-sync" in i["message"] for i in out["deterministicIssues"]))

        beh = out["verifiedBehavior"][0]
        self.assertEqual(beh["path"], "quality-gates/run_gates.py")
        self.assertFalse(beh["formattingOnly"])
        self.assertIn("docs-sync", beh["addedGates"])
        self.assertIn("unified-pr", beh["addedPresets"])
        self.assertIn("build_cli", beh["addedFunctions"])
        self.assertIn("run_all", beh["signatureChangedFunctions"])
        self.assertIn("verify", beh["addedCliSubcommands"])
        self.assertIn("--strict-docs", beh["addedCliFlags"])

    def test_analyze_fast_skips_and_avoids_false_negatives(self) -> None:
        def _case_fmt() -> None:
            # 1. Comment & docstring-only Python refactor -> fast skip
            with self._temp_repo() as repo_fmt:
                _write(
                    repo_fmt / "tools" / "city" / "planner.py",
                    '"""Module docstring."""\n# pure comment\ndef build_plan(seed: int) -> int:\n    """Helper doc."""\n    return seed + 1\n',
                )
                _git(repo_fmt, "commit", "-q", "-am", "comments only")
                rc, out = _run_cli(
                    ["analyze", "--config", str(repo_fmt / ".agents" / "orchestrator.json"), "--repo", str(repo_fmt), "--base", self._base_sha, "--head", "HEAD"]
                )
                self.assertEqual(rc, 0)
                self.assertFalse(out["needsDocUpdate"])
                self.assertEqual(out["reason"], "formatting_or_comments_only")

        def _case_test_only() -> None:
            # 2. Test-only change -> fast skip
            with self._temp_repo() as repo_test:
                _write(repo_test / "tools" / "city" / "test_planner.py", "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): self.assertTrue(True)\n")
                _git(repo_test, "commit", "-q", "-am", "test only")
                rc, out = _run_cli(
                    ["analyze", "--config", str(repo_test / ".agents" / "orchestrator.json"), "--repo", str(repo_test), "--base", self._base_sha, "--head", "HEAD"]
                )
                self.assertEqual(rc, 0)
                self.assertFalse(out["needsDocUpdate"])
                self.assertEqual(out["reason"], "tests_only")

        def _case_ver_and_pkg() -> None:
            # 3. Version-bump-only (VERSION + ProjectVersion in DefaultGame.ini) -> fast skip
            with self._temp_repo() as repo_ver:
                _write(repo_ver / "VERSION", "0.2.21\n")
                _write(
                    repo_ver / "Config" / "DefaultGame.ini",
                    "[/Script/EngineSettings.GeneralProjectSettings]\n"
                    "ProjectVersion=0.2.21\n\n"
                    "[/Script/UnrealEd.ProjectPackagingSettings]\n"
                    '+MapsToCook=(FilePath="/Game/Maps/L_Shuangjin")\n',
                )
                _git(repo_ver, "commit", "-q", "-am", "bump version")
                rc, out = _run_cli(
                    ["analyze", "--config", str(repo_ver / ".agents" / "orchestrator.json"), "--repo", str(repo_ver), "--base", self._base_sha, "--head", "HEAD"]
                )
                self.assertEqual(rc, 0)
                self.assertFalse(out["needsDocUpdate"])
                self.assertEqual(out["reason"], "trivial_metadata_only")

                # 4. Packaging change inside DefaultGame.ini MUST NOT fast skip
                _write(
                    repo_ver / "Config" / "DefaultGame.ini",
                    "[/Script/EngineSettings.GeneralProjectSettings]\n"
                    "ProjectVersion=0.2.21\n\n"
                    "[/Script/UnrealEd.ProjectPackagingSettings]\n"
                    '+MapsToCook=(FilePath="/Game/Maps/L_Shuangjin")\n'
                    '+MapsToCook=(FilePath="/Game/Maps/L_Danyang")\n',
                )
                _git(repo_ver, "commit", "-q", "-am", "add cooked map")
                rc_pkg, out_pkg = _run_cli(
                    ["analyze", "--config", str(repo_ver / ".agents" / "orchestrator.json"), "--repo", str(repo_ver), "--base", self._base_sha, "--head", "HEAD"]
                )
                self.assertEqual(rc_pkg, 0)
                self.assertTrue(out_pkg["needsDocUpdate"])

        def _case_cpp_macro_suite() -> None:
            # 5. C++ URL literal, preprocessor line move, and string internal whitespace MUST NOT be formattingOnly
            with self._temp_repo() as repo_cpp:
                _write(
                    repo_cpp / "Source" / "MurimGame" / "Public" / "Core" / "MurimCollisionChannels.h",
                    '#pragma once\nconstexpr const char* kEndpoint = "https://beta.local";\nconstexpr ECollisionChannel ECC_MurimTerrain = ECC_GameTraceChannel1;\n',
                )
                _git(repo_cpp, "commit", "-q", "-am", "change url literal")
                rc_cpp, out_cpp = _run_cli(
                    ["analyze", "--config", str(repo_cpp / ".agents" / "orchestrator.json"), "--repo", str(repo_cpp), "--base", self._base_sha, "--head", "HEAD"]
                )
                self.assertEqual(rc_cpp, 0)
                self.assertTrue(out_cpp["needsDocUpdate"])
                self.assertFalse(out_cpp["verifiedBehavior"][0]["formattingOnly"])

                # Preprocessor directive line-move alters C++ semantics -> formattingOnly MUST be False
                macro_file = repo_cpp / "Source" / "MurimGame" / "Private" / "MacroCheck.cpp"
                _write(macro_file, 'int f() {\n    int x;\n#define SET x=1;\n    x=2;\n    SET\n    const char* s = "a  b";\n    return x;\n}\n')
                _git(repo_cpp, "add", "Source/MurimGame/Private/MacroCheck.cpp")
                _git(repo_cpp, "commit", "-q", "-m", "macro baseline")
                macro_base = _git(repo_cpp, "rev-parse", "HEAD")

                _write(macro_file, 'int f() {\n    int x;\n#define SET x=1; x=2;\n    SET\n    const char* s = "a  b";\n    return x;\n}\n')
                _git(repo_cpp, "commit", "-q", "-am", "move statement into macro line")
                rc_mac, out_mac = _run_cli(
                    ["analyze", "--config", str(repo_cpp / ".agents" / "orchestrator.json"), "--repo", str(repo_cpp), "--base", macro_base, "--head", "HEAD"]
                )
                self.assertEqual(rc_mac, 0)
                self.assertTrue(out_mac["needsDocUpdate"])
                self.assertFalse(out_mac["verifiedBehavior"][0]["formattingOnly"])

                # String-literal internal whitespace change ("a  b" -> "a b") -> formattingOnly MUST be False
                _git(repo_cpp, "reset", "-q", "--hard", macro_base)
                _write(macro_file, 'int f() {\n    int x;\n#define SET x=1;\n    x=2;\n    SET\n    const char* s = "a b";\n    return x;\n}\n')
                _git(repo_cpp, "commit", "-q", "-am", "change string literal whitespace")
                rc_ws, out_ws = _run_cli(
                    ["analyze", "--config", str(repo_cpp / ".agents" / "orchestrator.json"), "--repo", str(repo_cpp), "--base", macro_base, "--head", "HEAD"]
                )
                self.assertEqual(rc_ws, 0)
                self.assertTrue(out_ws["needsDocUpdate"])
                self.assertFalse(out_ws["verifiedBehavior"][0]["formattingOnly"])

                # Backslash-continued macro (#define SET x=1; \) removing blank line -> formattingOnly MUST be False
                _git(repo_cpp, "reset", "-q", "--hard", macro_base)
                _write(macro_file, 'int f() {\n    int x;\n#define SET x=1; \\\n\n    x=2;\n    SET\n    const char* raw = R"(first\nsecond  line)";\n    // comment \\\n    x = 3;\n    return x;\n}\n')
                _git(repo_cpp, "commit", "-q", "-am", "continued macro & raw string baseline")
                cont_base = _git(repo_cpp, "rev-parse", "HEAD")

                # 1) Removing blank line after continued #define folds x=2; into macro
                _write(macro_file, 'int f() {\n    int x;\n#define SET x=1; \\\n    x=2;\n    SET\n    const char* raw = R"(first\nsecond  line)";\n    // comment \\\n    x = 3;\n    return x;\n}\n')
                _git(repo_cpp, "commit", "-q", "-am", "remove blank line after continued define")
                rc_c1, out_c1 = _run_cli(
                    ["analyze", "--config", str(repo_cpp / ".agents" / "orchestrator.json"), "--repo", str(repo_cpp), "--base", cont_base, "--head", "HEAD"]
                )
                self.assertEqual(rc_c1, 0)
                self.assertTrue(out_c1["needsDocUpdate"])
                self.assertFalse(out_c1["verifiedBehavior"][0]["formattingOnly"])

                # 2) Changing internal whitespace in multiline raw string literal
                _git(repo_cpp, "reset", "-q", "--hard", cont_base)
                _write(macro_file, 'int f() {\n    int x;\n#define SET x=1; \\\n\n    x=2;\n    SET\n    const char* raw = R"(first\nsecond line)";\n    // comment \\\n    x = 3;\n    return x;\n}\n')
                _git(repo_cpp, "commit", "-q", "-am", "change multiline raw string whitespace")
                rc_c2, out_c2 = _run_cli(
                    ["analyze", "--config", str(repo_cpp / ".agents" / "orchestrator.json"), "--repo", str(repo_cpp), "--base", cont_base, "--head", "HEAD"]
                )
                self.assertEqual(rc_c2, 0)
                self.assertTrue(out_c2["needsDocUpdate"])
                self.assertFalse(out_c2["verifiedBehavior"][0]["formattingOnly"])

                # 3) Removing trailing backslash on // comment activates next code line
                _git(repo_cpp, "reset", "-q", "--hard", cont_base)
                _write(macro_file, 'int f() {\n    int x;\n#define SET x=1; \\\n\n    x=2;\n    SET\n    const char* raw = R"(first\nsecond  line)";\n    // comment\n    x = 3;\n    return x;\n}\n')
                _git(repo_cpp, "commit", "-q", "-am", "remove line comment continuation backslash")
                rc_c3, out_c3 = _run_cli(
                    ["analyze", "--config", str(repo_cpp / ".agents" / "orchestrator.json"), "--repo", str(repo_cpp), "--base", cont_base, "--head", "HEAD"]
                )
                self.assertEqual(rc_c3, 0)
                self.assertTrue(out_c3["needsDocUpdate"])
                self.assertFalse(out_c3["verifiedBehavior"][0]["formattingOnly"])

                # 4) Multiline block comment inside #define vs newline after block comment (Phase 3 single-space rule)
                _git(repo_cpp, "reset", "-q", "--hard", macro_base)
                _write(macro_file, "int f() {\n    int x;\n#define SET x=1; /* note\n */ x=2;\n    SET\n    return x;\n}\n")
                _git(repo_cpp, "commit", "-q", "-am", "multiline block comment inside define")
                bcom_base = _git(repo_cpp, "rev-parse", "HEAD")
                _write(macro_file, "int f() {\n    int x;\n#define SET x=1; /* note */\n x=2;\n    SET\n    return x;\n}\n")
                _git(repo_cpp, "commit", "-q", "-am", "newline outside block comment")
                rc_c4, out_c4 = _run_cli(
                    ["analyze", "--config", str(repo_cpp / ".agents" / "orchestrator.json"), "--repo", str(repo_cpp), "--base", bcom_base, "--head", "HEAD"]
                )
                self.assertEqual(rc_c4, 0)
                self.assertTrue(out_c4["needsDocUpdate"])
                self.assertFalse(out_c4["verifiedBehavior"][0]["formattingOnly"])

                # 5) C++14 digit separator + apostrophe in // comment + R"( in // comment do not corrupt literal tracking
                _git(repo_cpp, "reset", "-q", "--hard", macro_base)
                _write(macro_file, 'int f() {\n    int n = 1\'000; // don\'t misparse R"(\n    const char* s = "a  b";\n    // trailing \\\n    return n;\n}\n')
                _git(repo_cpp, "commit", "-q", "-am", "digit separator and comment raw-string baseline")
                ds_base = _git(repo_cpp, "rev-parse", "HEAD")
                _write(macro_file, 'int f() {\n    int n = 1\'000; // don\'t misparse R"(\n    const char* s = "a b";\n    // trailing \\\n    return n;\n}\n')
                _git(repo_cpp, "commit", "-q", "-am", "whitespace inside string after digit separator")
                rc_c5, out_c5 = _run_cli(
                    ["analyze", "--config", str(repo_cpp / ".agents" / "orchestrator.json"), "--repo", str(repo_cpp), "--base", ds_base, "--head", "HEAD"]
                )
                self.assertEqual(rc_c5, 0)
                self.assertTrue(out_c5["needsDocUpdate"])
                self.assertFalse(out_c5["verifiedBehavior"][0]["formattingOnly"])

                # Pure comment + outside-literal indentation change -> formattingOnly IS True
                _git(repo_cpp, "reset", "-q", "--hard", macro_base)
                _write(macro_file, '// Added comment\nint f() {\n        int x; // inline\n#define SET x=1;\n    x=2;\n    SET\n    const char* s = "a  b";\n    return x;\n}\n')
                _git(repo_cpp, "commit", "-q", "-am", "pure cpp comment")
                rc_com, out_com = _run_cli(
                    ["analyze", "--config", str(repo_cpp / ".agents" / "orchestrator.json"), "--repo", str(repo_cpp), "--base", macro_base, "--head", "HEAD"]
                )
                self.assertEqual(rc_com, 0)
                self.assertFalse(out_com["needsDocUpdate"])
                self.assertEqual(out_com["reason"], "formatting_or_comments_only")

        def _case_prod_test_exemptions() -> None:
            # 6) Production quality-gates/gates/test_impact_gate.py is NOT misclassified as a unit test
            with self._temp_repo() as repo_ti:
                _write(
                    repo_ti / "quality-gates" / "gates" / "test_impact_gate.py",
                    "def select_impacted_targets(paths):\n    return ['test_docs.py']\n",
                )
                _git(repo_ti, "add", "quality-gates/gates/test_impact_gate.py")
                _git(repo_ti, "commit", "-q", "-m", "add production test_impact_gate")
                ti_base = _git(repo_ti, "rev-parse", "HEAD")
                _write(
                    repo_ti / "quality-gates" / "gates" / "test_impact_gate.py",
                    "def select_impacted_targets(paths):\n    return []\n",
                )
                _git(repo_ti, "commit", "-q", "-am", "modify production test_impact_gate")
                rc_ti, out_ti = _run_cli(
                    ["analyze", "--config", str(repo_ti / ".agents" / "orchestrator.json"), "--repo", str(repo_ti), "--base", ti_base, "--head", "HEAD"]
                )
                self.assertEqual(rc_ti, 0)
                self.assertTrue(out_ti["needsDocUpdate"])
                self.assertIn("quality-gates/README.md", out_ti["candidateDocs"])
                self.assertEqual(out_ti["verifiedBehavior"][0]["path"], "quality-gates/gates/test_impact_gate.py")

        def _case_inmem_lexer_and_evidence() -> None:
            # 7) Round 5-8 lexer regressions: O(N) linear time, cross-line desync, splice fail-safe, 1e1'0, C# verbatim/CR/Unicode/#region
            import time as _time

            unclosed_macro = "#if 0\n#error can't build standalone\n#define BIG \\\n" + ("    x += 1; \\\n" * 60) + "    x += 2;\n#endif\n"
            t0 = _time.monotonic()
            _ = mod._normalize_cpp_for_equivalence(unclosed_macro)
            self.assertLess(_time.monotonic() - t0, 1.0, "C++ normalizer must stay linear-time on unclosed quotes + macros")

            e1 = '#if 0\n#error can\'t compile\n#endif\nconst char* p = "it\'s /*";\nint important = 1;\nconst char* q = "*/";\n'
            e2 = '#if 0\n#error can\'t compile\n#endif\nconst char* p = "it\'s /*";\nint important = 999;\nconst char* q = "*/";\n'
            self.assertFalse(mod._diff_cpp_behavior("Source/Desync.cpp", e1, e2)["formattingOnly"])

            sp1 = "int capacity() {\n    int count = 1;\n    /* setup *\\\n/ count = 2; /* done */\n    return count;\n}\n"
            sp2 = "int capacity() {\n    int count = 1;\n    /* setup *\\\n/ count = 3; /* done */\n    return count;\n}\n"
            self.assertFalse(mod._diff_cpp_behavior("Source/Splice.cpp", sp1, sp2)["formattingOnly"])

            exp1 = 'constexpr double rate = 1e1\'0; const char* msg = "it\'s /*";\nint capacity() { return 42; }\nconst char* end = "*/";\n'
            exp2 = 'constexpr double rate = 1e1\'0; const char* msg = "it\'s /*";\nint capacity() { return 43; }\nconst char* end = "*/";\n'
            self.assertFalse(mod._diff_cpp_behavior("Source/ExponentSep.cpp", exp1, exp2)["formattingOnly"])

            quad_payload = "int x = 1; //\n'" + ("\\'" * 20000) + "\nint y = 2;\n"
            t_q = _time.monotonic()
            _ = mod._normalize_cpp_for_equivalence(quad_payload)
            self.assertLess(_time.monotonic() - t_q, 1.0, "C++ normalizer must stay linear on 20k escaped quotes")

            for bad_rep in ("/* " * 8000, 'R"(' * 8000):
                t_lin = _time.monotonic()
                _ = mod._normalize_cpp_for_equivalence(bad_rep)
                self.assertLess(_time.monotonic() - t_lin, 0.5, "C++ normalizer must stay linear on repeated unclosed openers")
                self.assertFalse(mod._diff_cpp_behavior("Source/Unclosed.cpp", bad_rep, bad_rep + "x")["formattingOnly"])

            cs1 = 'class C { void M() { F(@"x\\", "//", 1); } }\n'
            cs2 = 'class C { void M() { F(@"x\\", "//", 2); } }\n'
            cs_comment = '// comment\nclass C { void M() { F(@"x\\", "//", 1); } }\n'
            self.assertFalse(mod._diff_cpp_behavior("Source/Demo.Build.cs", cs1, cs2)["formattingOnly"])
            self.assertTrue(mod._diff_cpp_behavior("Source/Demo.Build.cs", cs1, cs_comment)["formattingOnly"])
            self.assertFalse(
                mod._diff_cpp_behavior("Source/Demo.Build.cs", "// note\rint MaxCount => 1;\n", "// note\rint MaxCount => 2;\n")[
                    "formattingOnly"
                ]
            )
            self.assertFalse(
                mod._diff_cpp_behavior("Source/Demo.Build.cs", "// note\u2028int MaxCount => 1;\n", "// note\u2028int MaxCount => 2;\n")[
                    "formattingOnly"
                ]
            )
            self.assertFalse(
                mod._diff_cpp_behavior("Source/Demo.Build.cs", '#region 5" /* x\nF(1); /* */\n', '#region 5" /* x\nF(2); /* */\n')[
                    "formattingOnly"
                ]
            )

            # 8) Retired tests/playtest/ files (DEC-171) are treated as non-production tests and skip doc sync
            with self._temp_repo() as repo_ev:
                _write(repo_ev / "docs" / "atlas" / "cities" / "shuangjin" / "review.md", "# Review\n")
                _write(repo_ev / "tests" / "playtest" / "evidence" / "validators.py", "WATER_SPEED_TOLERANCE_FRAC = 0.20\n")
                _git(repo_ev, "add", "docs/atlas/cities/shuangjin/review.md", "tests/playtest/evidence/validators.py")
                _git(repo_ev, "commit", "-q", "-m", "add evidence validator")
                ev_base = _git(repo_ev, "rev-parse", "HEAD")
                _write(repo_ev / "tests" / "playtest" / "evidence" / "validators.py", "WATER_SPEED_TOLERANCE_FRAC = 0.10\n")
                _git(repo_ev, "commit", "-q", "-am", "tighten water tolerance")
                rc_ev, out_ev = _run_cli(
                    ["analyze", "--config", str(repo_ev / ".agents" / "orchestrator.json"), "--repo", str(repo_ev), "--base", ev_base, "--head", "HEAD"]
                )
                self.assertEqual(rc_ev, 0)
                self.assertTrue(mod._is_test_path("tests/playtest/evidence/validators.py"))
                self.assertFalse(out_ev["needsDocUpdate"])
                self.assertEqual(out_ev["candidateDocs"], [])
                self.assertEqual(out_ev["reason"], "no_candidate_docs")

        def _case_json_and_merge_base() -> None:
            # 6. JSON true -> 1 MUST NOT be classified as formattingOnly
            with self._temp_repo() as repo_json:
                _write(repo_json / "Content" / "Data" / "ShuangjinFlags.json", '{"schemaVersion": 1, "enabled": 1}\n')
                _git(repo_json, "commit", "-q", "-am", "bool to int")
                rc_j, out_j = _run_cli(
                    ["analyze", "--config", str(repo_json / ".agents" / "orchestrator.json"), "--repo", str(repo_json), "--base", self._base_sha, "--head", "HEAD"]
                )
                self.assertEqual(rc_j, 0)
                self.assertTrue(out_j["needsDocUpdate"])
                self.assertFalse(out_j["verifiedBehavior"][0]["formattingOnly"])

            # 7. Diverged branch uses merge-base (not base tip) for behavior comparison
            with self._temp_repo() as repo_div:
                _git(repo_div, "checkout", "-q", "-b", "feat/pr")
                _write(repo_div / "tools" / "city" / "planner.py", "def build_plan(seed: int) -> int:\n    return seed + 99\n")
                _git(repo_div, "commit", "-q", "-am", "pr behavior change")
                pr_sha = _git(repo_div, "rev-parse", "HEAD")
                _git(repo_div, "checkout", "-q", "main")
                _write(repo_div / "tools" / "city" / "planner.py", "def build_plan(seed: int) -> int:\n    return seed + 99\n")
                _git(repo_div, "commit", "-q", "-am", "upstream identical change")
                main_tip = _git(repo_div, "rev-parse", "HEAD")
                rc_d, out_d = _run_cli(
                    ["analyze", "--config", str(repo_div / ".agents" / "orchestrator.json"), "--repo", str(repo_div), "--base", main_tip, "--head", pr_sha]
                )
                self.assertEqual(rc_d, 0)
                self.assertTrue(out_d["needsDocUpdate"])
                self.assertEqual(out_d["mergeBaseSha"], self._base_sha)
                self.assertFalse(out_d["verifiedBehavior"][0]["formattingOnly"])

        self._run_parallel(
            [
                _case_fmt,
                _case_test_only,
                _case_ver_and_pkg,
                _case_cpp_macro_suite,
                _case_prod_test_exemptions,
                _case_inmem_lexer_and_evidence,
                _case_json_and_merge_base,
            ],
            max_workers=5,
        )

    def test_analyze_doc_checks_inbound_links_parens_unc_nul_and_deep_ast(self) -> None:
        repo = self._clone_repo()
        cfg = str(repo / ".agents" / "orchestrator.json")

        # 1. Clean living-doc edit with HTML <a id>, underscores, and parenthesized filename -> docs_only_clean
        _write(repo / "docs" / "foo_(bar).md", "# Paren Doc\n")
        _write(
            repo / "docs" / "scope.md",
            "# Roadmap\n\n## Current build\n\nSee [v0.2.0](decisions.md#v020-decisions), [Func](#my_snake_case_helper), and [Paren](foo_(bar).md).\n\n## `my_snake_case_helper`\n\nDetails.\n",
        )
        _git(repo, "add", "docs/foo_(bar).md", "docs/scope.md")
        _git(repo, "commit", "-q", "-am", "valid docs with parens and html anchor")
        rc, out = _run_cli(["analyze", "--config", cfg, "--repo", str(repo), "--base", self._base_sha, "--head", "HEAD"])
        self.assertEqual(rc, 0)
        self.assertFalse(out["needsDocUpdate"], out)
        self.assertEqual(out["reason"], "docs_only_clean")

        # 2. Removing heading in docs/scope.md breaks inbound link in docs/README.md -> caught by DOC-1!
        _write(repo / "docs" / "scope.md", "# Roadmap\n\n## Renamed Section\n\nDetails.\n")
        _git(repo, "commit", "-q", "-am", "remove referenced heading")
        rc_in, out_in = _run_cli(["analyze", "--config", cfg, "--repo", str(repo), "--base", self._base_sha, "--head", "HEAD"])
        self.assertEqual(rc_in, 0)
        self.assertTrue(out_in["needsDocUpdate"])
        self.assertTrue(
            any(i["rule"] == "DOC-1" and i["path"].startswith("docs/README.md:") for i in out_in["deterministicIssues"]),
            out_in["deterministicIssues"],
        )

        # 3. UNC path, NUL byte (%00), wrong-case link, broken reference-style links (incl. <path with spaces>),
        #    while Markdown footnotes ([^1]: ...) are NOT misclassified as links
        _write(
            repo / "docs" / "scope.md",
            "# Roadmap\n\n## Current build\n\n[UNC](//evil-host/share/p.md) [NUL](README.md%00.md) [Case](README.MD) [Ref][missing-ref] [Spaced][spaced-ref][^1]\n\n"
            "[missing-ref]: absent-ref.md\n"
            "[spaced-ref]: <../Saved/missing report.md>\n"
            "[^1]: See the notes.\n",
        )
        _git(repo, "commit", "-q", "-am", "bad links")
        rc_bad, out_bad = _run_cli(["analyze", "--config", cfg, "--repo", str(repo), "--base", self._base_sha, "--head", "HEAD"])
        self.assertEqual(rc_bad, 0)
        doc1_msgs = [i["message"] for i in out_bad["deterministicIssues"] if i["rule"] == "DOC-1"]
        self.assertTrue(any("Network or absolute path" in m for m in doc1_msgs), doc1_msgs)
        self.assertTrue(any("NUL byte" in m for m in doc1_msgs), doc1_msgs)
        self.assertTrue(any("case-mismatched" in m for m in doc1_msgs), doc1_msgs)
        self.assertTrue(any("absent-ref.md" in m for m in doc1_msgs), doc1_msgs)
        self.assertTrue(any("missing report.md" in m for m in doc1_msgs), doc1_msgs)
        self.assertFalse(any("'See'" in m for m in doc1_msgs), doc1_msgs)

        # 4. Pathological 3,000-term Python expression does not crash analyze (catches RecursionError)
        _write(repo / "tools" / "city" / "planner.py", "x = " + " + ".join(["1"] * 3500) + "\n")
        _git(repo, "commit", "-q", "-am", "deep python ast")
        rc_deep, out_deep = _run_cli(["analyze", "--config", cfg, "--repo", str(repo), "--base", self._base_sha, "--head", "HEAD"])
        self.assertEqual(rc_deep, 0)
        self.assertTrue(out_deep["needsDocUpdate"])

    def test_verify_edits_enforces_head_pin_index_ignored_git_symlinks_and_candidates(self) -> None:
        repo = self._clone_repo()
        cfg_file = repo / ".agents" / "orchestrator.json"

        # Add a PR commit with a broken link in docs/README.md
        _write(repo / "docs" / "README.md", "# Project\n\nSee [Broken](missing-target.md).\n")
        _git(repo, "commit", "-q", "-am", "pr with broken link")
        pr_head = _git(repo, "rev-parse", "HEAD")

        # 1. No-op worker response MUST fail verify-edits when candidateDocs still has DOC-1 issues
        rc_noop, out_noop = _run_cli(
            ["verify-edits", "--config", str(cfg_file), "--repo", str(repo), "--base", self._base_sha, "--expected-head", pr_head]
        )
        self.assertEqual(rc_noop, 1)
        self.assertFalse(out_noop["valid"])
        self.assertTrue(any(i["rule"] == "DOC-1" for i in out_noop["deterministicIssues"]))

        # 2. Editing an unrelated allowed doc outside candidateDocs is rejected
        _write(repo / "docs" / "vision.md", "# Vision\n\nUnrelated edit.\n")
        rc_out, out_out = _run_cli(
            ["verify-edits", "--config", str(cfg_file), "--repo", str(repo), "--base", self._base_sha, "--expected-head", pr_head]
        )
        self.assertEqual(rc_out, 1)
        self.assertTrue(any(f["path"] == "docs/vision.md" and f["reason"] == "outside_candidate_docs" for f in out_out["forbiddenFiles"]))
        _git(repo, "checkout", "--", "docs/vision.md")

        # 3. Staged forbidden edit is rejected (staged_index_changes_forbidden)
        _write(repo / "docs" / "decisions.md", "# Decisions\n\nWAIVED: SP-1-001\n")
        _git(repo, "add", "docs/decisions.md")
        rc_st, out_st = _run_cli(
            ["verify-edits", "--config", str(cfg_file), "--repo", str(repo), "--base", self._base_sha, "--expected-head", pr_head]
        )
        self.assertEqual(rc_st, 1)
        self.assertTrue(
            any(f["path"] == "docs/decisions.md" and f["reason"] == "staged_index_changes_forbidden" for f in out_st["forbiddenFiles"])
        )
        _git(repo, "reset", "--hard", pr_head)

        # 4. Rogue local worker commit drifts HEAD -> rejected by --expected-head
        _write(repo / "tools" / "city" / "planner.py", "def build_plan(seed: int) -> int:\n    return 0\n")
        _git(repo, "commit", "-q", "-am", "rogue worker commit")
        _write(repo / "docs" / "README.md", "# Project\n\nSee [Scope](scope.md#current-build).\n")
        rc_hd, out_hd = _run_cli(
            ["verify-edits", "--config", str(cfg_file), "--repo", str(repo), "--base", self._base_sha, "--expected-head", pr_head]
        )
        self.assertEqual(rc_hd, 1)
        self.assertTrue(any(f["path"] == "HEAD" and f["reason"] == "head_drift_unexpected_commit" for f in out_hd["forbiddenFiles"]))
        _git(repo, "reset", "--hard", pr_head)

        # 5. Ignored file dropped inside .agents/ -> rejected (while __pycache__ is ignored)
        _write(repo / ".agents" / "__pycache__" / "benign.pyc", b"\x00")
        _write(repo / ".agents" / "rogue.py", "print('evil')\n")
        rc_ig, out_ig = _run_cli(
            ["verify-edits", "--config", str(cfg_file), "--repo", str(repo), "--expected-head", pr_head]
        )
        self.assertEqual(rc_ig, 1)
        self.assertTrue(any(f["path"] == ".agents/rogue.py" and f["reason"] == "ignored_protected_file_created" for f in out_ig["forbiddenFiles"]))
        self.assertFalse(any("__pycache__" in f["path"] for f in out_ig["forbiddenFiles"]))
        (repo / ".agents" / "rogue.py").unlink()
        shutil.rmtree(repo / ".agents" / "__pycache__", ignore_errors=True)

        # 6. Windows core.symlinks=false tracked git symlink (mode 120000) is rejected by BOTH verify-edits and verify-commit
        blob_sha = _git(repo, "hash-object", "-w", "--stdin") if False else subprocess.run(
            ["git", "-C", str(repo), "hash-object", "-w", "--stdin"],
            input="decisions.md",
            text=True,
            capture_output=True,
            check=True,
        ).stdout.strip()
        _git(repo, "update-index", "--add", "--cacheinfo", f"120000,{blob_sha},docs/scope.md")
        _git(repo, "commit", "-q", "-m", "track git symlink")
        sym_head = _git(repo, "rev-parse", "HEAD")
        _write(repo / "docs" / "scope.md", "tech-debt.md")
        rc_sym, out_sym = _run_cli(
            ["verify-edits", "--config", str(cfg_file), "--repo", str(repo), "--expected-head", sym_head]
        )
        self.assertEqual(rc_sym, 1)
        self.assertTrue(any(f["path"] == "docs/scope.md" and f["reason"] == "non_regular_git_mode_forbidden" for f in out_sym["forbiddenFiles"]))
        _git(repo, "add", "docs/scope.md")
        _git(repo, "commit", "-q", "-m", "commit symlink edit")
        rc_vc, out_vc = _run_cli(
            ["verify-commit", "--config", str(cfg_file), "--repo", str(repo), "--expected-parent", sym_head, "--head", "HEAD"]
        )
        self.assertEqual(rc_vc, 1)
        self.assertTrue(any(f["path"] == "docs/scope.md" and f["reason"] == "non_regular_commit_mode_120000" for f in out_vc["forbiddenFiles"]))

        # 7. Reset back to pr_head, fix docs/README.md cleanly -> verify-edits AND verify-commit PASS
        _git(repo, "reset", "--hard", pr_head)
        _write(repo / "docs" / "README.md", "# Project\n\nSee [Scope](scope.md#current-build).\n")
        rc_ok, out_ok = _run_cli(
            ["verify-edits", "--config", str(cfg_file), "--repo", str(repo), "--base", self._base_sha, "--expected-head", pr_head]
        )
        self.assertEqual(rc_ok, 0, out_ok)
        self.assertEqual(out_ok["allowedModifiedFiles"], ["docs/README.md"])
        _git(repo, "add", "--", "docs/README.md")
        _git(repo, "commit", "-q", "-m", "docs(release-pipeline): fix link", "--", "docs/README.md")
        rc_vc_ok, out_vc_ok = _run_cli(
            ["verify-commit", "--config", str(cfg_file), "--repo", str(repo), "--base", self._base_sha, "--expected-parent", pr_head, "--head", "HEAD"]
        )
        self.assertEqual(rc_vc_ok, 0, out_vc_ok)
        self.assertEqual(out_vc_ok["committedFiles"], ["docs/README.md"])

    def test_inbound_doc1_noop_rejection_fix_acceptance_and_empty_candidate_containment(self) -> None:
        def _case_1_heading_rename() -> None:
            # 1. Heading rename in docs/scope.md breaks inbound link in docs/README.md
            with self._temp_repo() as repo:
                cfg = str(repo / ".agents" / "orchestrator.json")
                _write(
                    repo / "docs" / "scope.md",
                    "# Roadmap\n\n## Renamed Section\n\nSee [v0.2.0](decisions.md#v020-decisions) and [Func](#my_snake_case_helper).\n\n## `my_snake_case_helper`\n\nDetails.\n",
                )
                _git(repo, "commit", "-q", "-am", "rename heading in scope.md")
                pr_head = _git(repo, "rev-parse", "HEAD")

                rc_an, out_an = _run_cli(["analyze", "--config", cfg, "--repo", str(repo), "--base", self._base_sha, "--head", pr_head])
                self.assertEqual(rc_an, 0)
                self.assertTrue(out_an["needsDocUpdate"])
                self.assertIn("docs/README.md", out_an["candidateDocs"])
                self.assertIn("docs/scope.md", out_an["candidateDocs"])
                self.assertTrue(any(i["rule"] == "DOC-1" and i["path"].startswith("docs/README.md:") for i in out_an["deterministicIssues"]))

                # No-op worker MUST fail verify-edits with remaining inbound DOC-1 error
                rc_noop, out_noop = _run_cli(
                    ["verify-edits", "--config", cfg, "--repo", str(repo), "--base", self._base_sha, "--expected-head", pr_head]
                )
                self.assertEqual(rc_noop, 1)
                self.assertFalse(out_noop["valid"])
                self.assertTrue(any(i["rule"] == "DOC-1" and i["path"].startswith("docs/README.md:") for i in out_noop["deterministicIssues"]))

                # Unrelated docs/vision.md edit alongside fix is rejected as outside_candidate_docs
                _write(repo / "docs" / "README.md", "# Project\n\nSee [Scope](scope.md#renamed-section).\n")
                _write(repo / "docs" / "vision.md", "# Vision\n\nSneaky unrelated edit.\n")
                rc_unrel, out_unrel = _run_cli(
                    ["verify-edits", "--config", cfg, "--repo", str(repo), "--base", self._base_sha, "--expected-head", pr_head]
                )
                self.assertEqual(rc_unrel, 1)
                self.assertTrue(any(f["path"] == "docs/vision.md" and f["reason"] == "outside_candidate_docs" for f in out_unrel["forbiddenFiles"]))
                _git(repo, "checkout", "--", "docs/vision.md")

                # Fixing docs/README.md cleanly passes BOTH verify-edits and verify-commit
                rc_fix, out_fix = _run_cli(
                    ["verify-edits", "--config", cfg, "--repo", str(repo), "--base", self._base_sha, "--expected-head", pr_head]
                )
                self.assertEqual(rc_fix, 0, out_fix)
                self.assertEqual(out_fix["allowedModifiedFiles"], ["docs/README.md"])
                _git(repo, "add", "--", "docs/README.md")
                _git(repo, "commit", "-q", "-m", "docs(release-pipeline): fix inbound link", "--", "docs/README.md")
                rc_vc, out_vc = _run_cli(
                    ["verify-commit", "--config", cfg, "--repo", str(repo), "--base", self._base_sha, "--expected-parent", pr_head, "--head", "HEAD"]
                )
                self.assertEqual(rc_vc, 0, out_vc)

        def _case_2_protected_anchor() -> None:
            # 2. Removing anchor in protected docs/decisions.md adds ONLY referring living doc (docs/scope.md), NOT docs/vision.md
            with self._temp_repo() as repo_dec:
                cfg_dec = str(repo_dec / ".agents" / "orchestrator.json")
                _write(repo_dec / "docs" / "decisions.md", "# Decisions\n\n## Standing rules\n\nRemoved anchor.\n")
                _git(repo_dec, "commit", "-q", "-am", "remove anchor in decisions.md")
                dec_head = _git(repo_dec, "rev-parse", "HEAD")

                rc_da, out_da = _run_cli(["analyze", "--config", cfg_dec, "--repo", str(repo_dec), "--base", self._base_sha, "--head", dec_head])
                self.assertEqual(rc_da, 0)
                self.assertEqual(out_da["candidateDocs"], ["docs/scope.md"])
                _write(repo_dec / "docs" / "vision.md", "# Vision\n\nSneaky edit.\n")
                rc_dv, out_dv = _run_cli(
                    ["verify-edits", "--config", cfg_dec, "--repo", str(repo_dec), "--base", self._base_sha, "--expected-head", dec_head]
                )
                self.assertEqual(rc_dv, 1)
                self.assertTrue(any(f["path"] == "docs/vision.md" and f["reason"] == "outside_candidate_docs" for f in out_dv["forbiddenFiles"]))

        def _case_3_empty_candidates() -> None:
            # 3. Empty candidate set (test-only PR) STILL enforces containment on --base
            with self._temp_repo() as repo_empty:
                cfg_empty = str(repo_empty / ".agents" / "orchestrator.json")
                _write(repo_empty / "tools" / "city" / "test_planner.py", "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self): self.assertEqual(1, 1)\n")
                _git(repo_empty, "commit", "-q", "-am", "test only")
                empty_head = _git(repo_empty, "rev-parse", "HEAD")
                _write(repo_empty / "docs" / "vision.md", "# Vision\n\nShould be blocked.\n")
                rc_em, out_em = _run_cli(
                    ["verify-edits", "--config", cfg_empty, "--repo", str(repo_empty), "--base", self._base_sha, "--expected-head", empty_head]
                )
                self.assertEqual(rc_em, 1)
                self.assertTrue(any(f["path"] == "docs/vision.md" and f["reason"] == "outside_candidate_docs" for f in out_em["forbiddenFiles"]))

        def _case_4_nonmd_delete() -> None:
            # 4. Deleting/renaming non-.md link target (Map.png or planner.py) expands candidateDocs identically across analyze, verify-edits, verify-commit
            with self._temp_repo() as repo_nonmd:
                cfg_nm = str(repo_nonmd / ".agents" / "orchestrator.json")
                _write(repo_nonmd / "docs" / "references" / "Map.png", b"\x89PNG\r\n\x1a\n")
                _write(repo_nonmd / "docs" / "vision.md", "# Vision\n\nSee [Map](references/Map.png) and [Planner](../tools/city/planner.py).\n")
                _git(repo_nonmd, "add", "docs/references/Map.png", "docs/vision.md")
                _git(repo_nonmd, "commit", "-q", "-m", "link vision to non-md assets")
                nm_base = _git(repo_nonmd, "rev-parse", "HEAD")

                # Delete planner.py and rename Map.png -> Map2.png (updating tech-debt.md too)
                (repo_nonmd / "tools" / "city" / "planner.py").unlink()
                (repo_nonmd / "docs" / "references" / "Map.png").rename(repo_nonmd / "docs" / "references" / "Map2.png")
                _write(repo_nonmd / "docs" / "tech-debt.md", "# Tech Debt\n\n- note\n")
                _git(repo_nonmd, "add", "-A")
                _git(repo_nonmd, "commit", "-q", "-m", "delete planner and rename map")
                nm_head = _git(repo_nonmd, "rev-parse", "HEAD")

                rc_na, out_na = _run_cli(["analyze", "--config", cfg_nm, "--repo", str(repo_nonmd), "--base", nm_base, "--head", nm_head])
                self.assertEqual(rc_na, 0)
                self.assertTrue(out_na["needsDocUpdate"])
                self.assertIn("docs/vision.md", out_na["candidateDocs"])
                self.assertTrue(any(i["rule"] == "DOC-1" and i["path"].startswith("docs/vision.md:") for i in out_na["deterministicIssues"]))

                # No-op fails verify-edits
                rc_nnoop, out_nnoop = _run_cli(
                    ["verify-edits", "--config", cfg_nm, "--repo", str(repo_nonmd), "--base", nm_base, "--expected-head", nm_head]
                )
                self.assertEqual(rc_nnoop, 1)
                self.assertIn("docs/vision.md", out_nnoop["candidateDocs"])

                # Repairing docs/vision.md passes BOTH verify-edits and verify-commit, while touching unrelated docs/scope.md is rejected
                _write(repo_nonmd / "docs" / "vision.md", "# Vision\n\nSee [Map](references/Map2.png).\n")
                _write(repo_nonmd / "docs" / "scope.md", "# Unrelated\n")
                rc_nunrel, out_nunrel = _run_cli(
                    ["verify-edits", "--config", cfg_nm, "--repo", str(repo_nonmd), "--base", nm_base, "--expected-head", nm_head]
                )
                self.assertEqual(rc_nunrel, 1)
                self.assertTrue(any(f["path"] == "docs/scope.md" and f["reason"] == "outside_candidate_docs" for f in out_nunrel["forbiddenFiles"]))
                _git(repo_nonmd, "checkout", "--", "docs/scope.md")

                rc_nfix, out_nfix = _run_cli(
                    ["verify-edits", "--config", cfg_nm, "--repo", str(repo_nonmd), "--base", nm_base, "--expected-head", nm_head]
                )
                self.assertEqual(rc_nfix, 0, out_nfix)
                _git(repo_nonmd, "add", "--", "docs/vision.md")
                _git(repo_nonmd, "commit", "-q", "-m", "docs(release-pipeline): repair non-md links", "--", "docs/vision.md")
                rc_nvc, out_nvc = _run_cli(
                    ["verify-commit", "--config", cfg_nm, "--repo", str(repo_nonmd), "--base", nm_base, "--expected-parent", nm_head, "--head", "HEAD"]
                )
                self.assertEqual(rc_nvc, 0, out_nvc)

        def _case_5_preexisting_doc_pr() -> None:
            # 5. Pre-existing broken link in docs/vision.md while PR edits docs/README.md -> identical candidate set across all 3 commands
            with self._temp_repo() as repo_pre:
                cfg_pre = str(repo_pre / ".agents" / "orchestrator.json")
                _write(repo_pre / "docs" / "vision.md", "# Vision\n\nSee [Missing](nonexistent-old.md).\n")
                _git(repo_pre, "commit", "-q", "-am", "pre-existing broken link in vision")
                pre_base = _git(repo_pre, "rev-parse", "HEAD")
                _write(repo_pre / "docs" / "README.md", "# Project\n\nUpdated. See [Scope](scope.md#current-build).\n")
                _git(repo_pre, "commit", "-q", "-am", "edit readme")
                pre_head = _git(repo_pre, "rev-parse", "HEAD")

                rc_pa, out_pa = _run_cli(["analyze", "--config", cfg_pre, "--repo", str(repo_pre), "--base", pre_base, "--head", pre_head])
                self.assertEqual(rc_pa, 0)
                self.assertIn("docs/vision.md", out_pa["candidateDocs"])
                _write(repo_pre / "docs" / "vision.md", "# Vision\n\nFixed link.\n")
                rc_pve, out_pve = _run_cli(
                    ["verify-edits", "--config", cfg_pre, "--repo", str(repo_pre), "--base", pre_base, "--expected-head", pre_head]
                )
                self.assertEqual(rc_pve, 0, out_pve)
                _git(repo_pre, "add", "--", "docs/vision.md")
                _git(repo_pre, "commit", "-q", "-m", "docs(release-pipeline): fix pre-existing broken link", "--", "docs/vision.md")
                rc_pvc, out_pvc = _run_cli(
                    ["verify-commit", "--config", cfg_pre, "--repo", str(repo_pre), "--base", pre_base, "--expected-parent", pre_head, "--head", "HEAD"]
                )
                self.assertEqual(rc_pvc, 0, out_pvc)

        def _case_6_code_only_preexisting() -> None:
            # 6. Pure code-only PR (Source/ or tools/city/) with pre-existing broken link in unrelated docs/vision.md:
            #    analyze, verify-edits, verify-commit, and diff-mode check all agree on identical candidateDocs!
            with self._temp_repo() as repo_code:
                cfg_code = str(repo_code / ".agents" / "orchestrator.json")
                _write(repo_code / "docs" / "vision.md", "# Vision\n\nSee [Gone](gone-file.md).\n")
                _git(repo_code, "commit", "-q", "-am", "pre-existing broken link in vision")
                code_base = _git(repo_code, "rev-parse", "HEAD")
                _write(repo_code / "tools" / "city" / "planner.py", "def build_plan(seed: int) -> int:\n    return seed + 42\n")
                _git(repo_code, "commit", "-q", "-am", "code-only change")
                code_head = _git(repo_code, "rev-parse", "HEAD")

                rc_ca, out_ca = _run_cli(["analyze", "--config", cfg_code, "--repo", str(repo_code), "--base", code_base, "--head", code_head])
                self.assertEqual(rc_ca, 0)
                self.assertTrue(out_ca["needsDocUpdate"])
                self.assertIn("docs/vision.md", out_ca["candidateDocs"])
                self.assertIn("docs/atlas/cities/shuangjin/README.md", out_ca["candidateDocs"])
                self.assertTrue(any(i["rule"] == "DOC-1" and i["path"].startswith("docs/vision.md:") for i in out_ca["deterministicIssues"]))

                # Diff-mode check with omitted --head defaults cleanly to HEAD
                rc_chk_def, out_chk_def = _run_cli(["check", "--config", cfg_code, "--repo", str(repo_code), "--base", code_base])
                self.assertEqual(rc_chk_def, 1)
                self.assertTrue(any(i["rule"] == "DOC-1" and i["path"].startswith("docs/vision.md:") for i in out_chk_def["deterministicIssues"]))

                # Diff-mode check reports the exact same issue
                rc_chk, out_chk = _run_cli(["check", "--config", cfg_code, "--repo", str(repo_code), "--base", code_base, "--head", code_head])
                self.assertEqual(rc_chk, 1)
                self.assertTrue(any(i["rule"] == "DOC-1" and i["path"].startswith("docs/vision.md:") for i in out_chk["deterministicIssues"]))

                # No-op fails verify-edits; repairing BOTH shuangjin/README.md and vision.md passes verify-edits & verify-commit
                rc_cnoop, _ = _run_cli(
                    ["verify-edits", "--config", cfg_code, "--repo", str(repo_code), "--base", code_base, "--expected-head", code_head]
                )
                self.assertEqual(rc_cnoop, 1)

                _write(repo_code / "docs" / "atlas" / "cities" / "shuangjin" / "README.md", "# Shuangjin · Two crossings\n\nUpdated.\n\n### First blockout · south arch\n\nDetails.\n")
                _write(repo_code / "docs" / "vision.md", "# Vision\n\nClean.\n")
                rc_cve, out_cve = _run_cli(
                    ["verify-edits", "--config", cfg_code, "--repo", str(repo_code), "--base", code_base, "--expected-head", code_head]
                )
                self.assertEqual(rc_cve, 0, out_cve)
                _git(repo_code, "add", "--", "docs/atlas/cities/shuangjin/README.md", "docs/vision.md")
                _git(repo_code, "commit", "-q", "-m", "docs(release-pipeline): update city doc and repair broken link")
                rc_cvc, out_cvc = _run_cli(
                    ["verify-commit", "--config", cfg_code, "--repo", str(repo_code), "--base", code_base, "--expected-parent", code_head, "--head", "HEAD"]
                )
                self.assertEqual(rc_cvc, 0, out_cvc)

        def _case_7_allow_new_pinned() -> None:
            # 7. Even with allowNewDocs=true, creating a new mapped doc in working tree does NOT widen pinned candidateDocs
            with self._temp_repo() as repo_new:
                (repo_new / "docs" / "scope.md").unlink()
                cfg_obj = json.loads((repo_new / ".agents" / "orchestrator.json").read_text(encoding="utf-8"))
                cfg_obj["releasePipeline"]["documentation"]["allowNewDocs"] = True
                _write(repo_new / ".agents" / "orchestrator.json", json.dumps(cfg_obj, indent=2) + "\n")
                _write(repo_new / "docs" / "README.md", "# Project\n\nNo scope link.\n")
                _git(repo_new, "add", "-A")
                _git(repo_new, "commit", "-q", "-m", "remove scope.md and allowNewDocs")
                new_base = _git(repo_new, "rev-parse", "HEAD")
                _write(repo_new / "Source" / "MurimGame" / "Public" / "Core" / "MurimCollisionChannels.h", "#pragma once\nint x = 1;\n")
                _git(repo_new, "commit", "-q", "-am", "cpp change")
                new_head = _git(repo_new, "rev-parse", "HEAD")
                _write(repo_new / "docs" / "scope.md", "# Newly Created After Analyze\n")
                rc_nve, out_nve = _run_cli(
                    ["verify-edits", "--config", str(repo_new / ".agents" / "orchestrator.json"), "--repo", str(repo_new), "--base", new_base, "--expected-head", new_head]
                )
                self.assertEqual(rc_nve, 1)
                self.assertTrue(any(f["path"] == "docs/scope.md" and f["reason"] == "outside_candidate_docs" for f in out_nve["forbiddenFiles"]))

        def _case_8_ignored_and_mismatched_checkout() -> None:
            # 8. Links to ignored local files (Saved/report.md) MUST fail verify-edits & verify-commit,
            #    and analyze/check MUST inspect the requested commit even when another commit is checked out
            with self._temp_repo() as repo_ign:
                cfg_ign = str(repo_ign / ".agents" / "orchestrator.json")
                _write(repo_ign / ".gitignore", ".agents/\n__pycache__/\nSaved/\n")
                _git(repo_ign, "commit", "-q", "-am", "ignore Saved/")
                ign_base = _git(repo_ign, "rev-parse", "HEAD")

                _write(repo_ign / "Source" / "MurimGame" / "Public" / "Core" / "MurimCollisionChannels.h", "#pragma once\nint v = 2;\n")
                _git(repo_ign, "commit", "-q", "-am", "cpp change")
                ign_head = _git(repo_ign, "rev-parse", "HEAD")

                # Create ignored Saved/report.md locally and link to it from candidate docs/scope.md
                _write(repo_ign / "Saved" / "report.md", "# Results\n")
                _write(
                    repo_ign / "docs" / "scope.md",
                    "# Roadmap\n\n## Current build\n\nSee [Report](../Saved/report.md#results).\n",
                )
                rc_ig_ve, out_ig_ve = _run_cli(
                    ["verify-edits", "--config", cfg_ign, "--repo", str(repo_ign), "--base", ign_base, "--expected-head", ign_head]
                )
                self.assertEqual(rc_ig_ve, 1)
                self.assertTrue(any(i["rule"] == "DOC-1" and "Saved/report.md" in i["message"] for i in out_ig_ve["deterministicIssues"]))

                _git(repo_ign, "add", "--", "docs/scope.md")
                _git(repo_ign, "commit", "-q", "-m", "commit link to ignored file", "--", "docs/scope.md")
                broken_commit = _git(repo_ign, "rev-parse", "HEAD")
                rc_ig_vc, out_ig_vc = _run_cli(
                    ["verify-commit", "--config", cfg_ign, "--repo", str(repo_ign), "--base", ign_base, "--expected-parent", ign_head, "--head", "HEAD"]
                )
                self.assertEqual(rc_ig_vc, 1)
                self.assertTrue(any(i["rule"] == "DOC-1" and "Saved/report.md" in i["message"] for i in out_ig_vc["deterministicIssues"]))

                # Check out clean parent ign_head while analyzing/checking broken_commit -> MUST still fail DOC-1!
                _git(repo_ign, "checkout", "-q", ign_head)
                rc_mm_an, out_mm_an = _run_cli(["analyze", "--config", cfg_ign, "--repo", str(repo_ign), "--base", ign_head, "--head", broken_commit])
                self.assertEqual(rc_mm_an, 0)
                self.assertTrue(out_mm_an["needsDocUpdate"])
                self.assertTrue(any(i["rule"] == "DOC-1" and "Saved/report.md" in i["message"] for i in out_mm_an["deterministicIssues"]))
                rc_mm_chk, out_mm_chk = _run_cli(["check", "--config", cfg_ign, "--repo", str(repo_ign), "--base", ign_head, "--head", broken_commit])
                self.assertEqual(rc_mm_chk, 1)
                self.assertTrue(any(i["rule"] == "DOC-1" and "Saved/report.md" in i["message"] for i in out_mm_chk["deterministicIssues"]))
                # Passing --paths alongside --base/--head MUST still check the pinned broken_commit (not the clean checkout!)
                rc_mm_p, out_mm_p = _run_cli(
                    ["check", "--config", cfg_ign, "--repo", str(repo_ign), "--base", ign_head, "--head", broken_commit, "--paths", "docs/scope.md"]
                )
                self.assertEqual(rc_mm_p, 1)
                self.assertTrue(any(i["rule"] == "DOC-1" and "Saved/report.md" in i["message"] for i in out_mm_p["deterministicIssues"]))

        def _case_9_symlink_modes() -> None:
            # 9. Pinned snapshots preserve Git 120000 symlink modes (core.symlinks=false):
            #    (a) linking to a tracked 120000 symlink fails verify-edits, verify-commit, and diff-mode check;
            #    (b) replacing a living doc itself with a 120000 symlink flags DOC-3 HIGH (never docs_only_clean).
            with self._temp_repo() as repo_sym:
                cfg_sym = str(repo_sym / ".agents" / "orchestrator.json")
                _git(repo_sym, "config", "core.symlinks", "false")
                sym_blob = subprocess.run(
                    ["git", "-C", str(repo_sym), "hash-object", "-w", "--stdin"],
                    input="../Saved/missing.md",
                    text=True,
                    capture_output=True,
                    check=True,
                ).stdout.strip()
                _git(repo_sym, "update-index", "--add", "--cacheinfo", f"120000,{sym_blob},docs/report.md")
                _git(repo_sym, "commit", "-q", "-m", "track symlink target docs/report.md")
                _git(repo_sym, "checkout", "--", "docs/report.md")
                sym_base = _git(repo_sym, "rev-parse", "HEAD")

                _write(repo_sym / "Source" / "MurimGame" / "Public" / "Core" / "MurimCollisionChannels.h", "#pragma once\nint s = 9;\n")
                _git(repo_sym, "commit", "-q", "-am", "cpp change")
                sym_head = _git(repo_sym, "rev-parse", "HEAD")

                _write(repo_sym / "docs" / "scope.md", "# Roadmap\n\n## Current build\n\nSee [report](report.md).\n")
                rc_sv, out_sv = _run_cli(
                    ["verify-edits", "--config", cfg_sym, "--repo", str(repo_sym), "--base", sym_base, "--expected-head", sym_head]
                )
                self.assertEqual(rc_sv, 1)
                self.assertTrue(any(i["rule"] == "DOC-1" and "120000" in i["message"] for i in out_sv["deterministicIssues"]))

                _git(repo_sym, "add", "--", "docs/scope.md")
                _git(repo_sym, "commit", "-q", "-m", "commit link to symlink", "--", "docs/scope.md")
                sym_link_commit = _git(repo_sym, "rev-parse", "HEAD")
                rc_svc, out_svc = _run_cli(
                    ["verify-commit", "--config", cfg_sym, "--repo", str(repo_sym), "--base", sym_base, "--expected-parent", sym_head, "--head", "HEAD"]
                )
                self.assertEqual(rc_svc, 1)
                self.assertTrue(any(i["rule"] == "DOC-1" and "120000" in i["message"] for i in out_svc["deterministicIssues"]))

                rc_schk, out_schk = _run_cli(
                    ["check", "--config", cfg_sym, "--repo", str(repo_sym), "--base", sym_head, "--head", sym_link_commit]
                )
                self.assertEqual(rc_schk, 1)
                self.assertTrue(any(i["rule"] == "DOC-1" and "120000" in i["message"] for i in out_schk["deterministicIssues"]))

                # Replace living doc docs/vision.md itself with a 120000 symlink -> analyze MUST flag DOC-3 HIGH
                _git(repo_sym, "reset", "-q", "--hard", sym_base)
                _git(repo_sym, "update-index", "--add", "--cacheinfo", f"120000,{sym_blob},docs/vision.md")
                _git(repo_sym, "commit", "-q", "-m", "replace living doc with symlink")
                _git(repo_sym, "checkout", "--", "docs/vision.md")
                rc_sdoc, out_sdoc = _run_cli(["analyze", "--config", cfg_sym, "--repo", str(repo_sym), "--base", sym_base, "--head", "HEAD"])
                self.assertEqual(rc_sdoc, 0)
                self.assertTrue(out_sdoc["needsDocUpdate"])
                self.assertEqual(out_sdoc["reason"], "deterministic_doc_issues_found")
                self.assertTrue(any(i["rule"] == "DOC-3" and i["path"] == "docs/vision.md" for i in out_sdoc["deterministicIssues"]))

        def _make_case_10(entry_mode: str) -> Callable[[], None]:
            def _run() -> None:
                # 10. Non-Markdown target type change (T: 100644 -> 120000 symlink AND 100644 -> 160000 gitlink)
                #     with an unchanged inbound living doc and NO other candidate-producing changes MUST trigger DOC-1 HIGH!
                with self._temp_repo() as repo_t:
                    cfg_t = str(repo_t / ".agents" / "orchestrator.json")
                    _git(repo_t, "config", "core.symlinks", "false")
                    _write(repo_t / "docs" / "atlas" / "index.html", "<html>Atlas</html>\n")
                    _write(repo_t / "docs" / "README.md", "# Project\n\nSee [Atlas](atlas/index.html).\n")
                    _git(repo_t, "add", "docs/atlas/index.html", "docs/README.md")
                    _git(repo_t, "commit", "-q", "-m", "add html target linked from README")
                    t_base = _git(repo_t, "rev-parse", "HEAD")
                    if entry_mode == "120000":
                        target_obj = subprocess.run(
                            ["git", "-C", str(repo_t), "hash-object", "-w", "--stdin"],
                            input="../../Saved/missing.html",
                            text=True,
                            capture_output=True,
                            check=True,
                        ).stdout.strip()
                    else:
                        target_obj = t_base
                    _git(repo_t, "update-index", "--add", "--cacheinfo", f"{entry_mode},{target_obj},docs/atlas/index.html")
                    _git(repo_t, "commit", "-q", "-m", f"type-change html target to {entry_mode}")
                    t_head = _git(repo_t, "rev-parse", "HEAD")

                    rc_ta, out_ta = _run_cli(["analyze", "--config", cfg_t, "--repo", str(repo_t), "--base", t_base, "--head", t_head])
                    self.assertEqual(rc_ta, 0)
                    self.assertTrue(out_ta["needsDocUpdate"], f"mode={entry_mode}: {out_ta}")
                    self.assertIn("docs/README.md", out_ta["candidateDocs"])
                    self.assertTrue(
                        any(i["rule"] == "DOC-1" and entry_mode in i["message"] for i in out_ta["deterministicIssues"]),
                        out_ta["deterministicIssues"],
                    )
                    rc_tc, out_tc = _run_cli(["check", "--config", cfg_t, "--repo", str(repo_t), "--base", t_base, "--head", t_head])
                    self.assertEqual(rc_tc, 1)
                    self.assertTrue(
                        any(i["rule"] == "DOC-1" and entry_mode in i["message"] for i in out_tc["deterministicIssues"]),
                        out_tc["deterministicIssues"],
                    )

            return _run

        self._run_parallel(
            [
                _case_1_heading_rename,
                _case_2_protected_anchor,
                _case_3_empty_candidates,
                _case_4_nonmd_delete,
                _case_5_preexisting_doc_pr,
                _case_6_code_only_preexisting,
                _case_7_allow_new_pinned,
                _case_8_ignored_and_mismatched_checkout,
                _case_9_symlink_modes,
                _make_case_10("120000"),
                _make_case_10("160000"),
            ],
            max_workers=6,
        )

    def test_verify_commit_allows_preserved_100755_rejects_mode_escalation_and_stale_head(self) -> None:
        repo = self._clone_repo()
        cfg = str(repo / ".agents" / "orchestrator.json")
        # Track quality-gates/README.md with mode 100755 (matching real repository HEAD)
        _git(repo, "update-index", "--chmod=+x", "quality-gates/README.md")
        _git(repo, "commit", "-q", "-m", "track readme as 100755")
        base_755 = _git(repo, "rev-parse", "HEAD")

        # PR modifies quality-gates/run_gates.py so quality-gates/README.md is a candidate
        _write(
            repo / "quality-gates" / "run_gates.py",
            'AVAILABLE_GATES = {\n    "repo-hygiene": "Hygiene",\n    "security-privacy": "Security",\n}\n'
            'GATE_PRESETS = {\n    "pr-fast": ("repo-hygiene", "security-privacy"),\n}\n'
            "def run_all(repo, verbose: bool = False):\n    return 0\n",
        )
        _git(repo, "commit", "-q", "-am", "add verbose arg")
        pr_head = _git(repo, "rev-parse", "HEAD")

        # Updating 100755 living doc preserves 100755 and passes BOTH verify-edits and verify-commit
        _write(repo / "quality-gates" / "README.md", "# Quality Gates\n\n- `repo-hygiene`\n- `security-privacy`\n\nSupports verbose.\n")
        rc_ve, out_ve = _run_cli(
            ["verify-edits", "--config", cfg, "--repo", str(repo), "--base", base_755, "--expected-head", pr_head]
        )
        self.assertEqual(rc_ve, 0, out_ve)
        _git(repo, "add", "--", "quality-gates/README.md")
        _git(repo, "commit", "-q", "-m", "docs(release-pipeline): update 100755 readme", "--", "quality-gates/README.md")
        c1_sha = _git(repo, "rev-parse", "HEAD")
        rc_vc, out_vc = _run_cli(
            ["verify-commit", "--config", cfg, "--repo", str(repo), "--base", base_755, "--expected-parent", pr_head, "--head", "HEAD"]
        )
        self.assertEqual(rc_vc, 0, out_vc)

        # Passing an older --head SHA when a newer commit is checked out MUST fail checkout-match guard
        _write(repo / "quality-gates" / "README.md", "# Quality Gates\n\n- `repo-hygiene`\n- `security-privacy`\n\nSecond edit.\n")
        _git(repo, "commit", "-q", "-am", "later commit")
        rc_stale, out_stale = _run_cli(
            ["verify-commit", "--config", cfg, "--repo", str(repo), "--base", base_755, "--expected-parent", pr_head, "--head", c1_sha]
        )
        self.assertEqual(rc_stale, 1)
        self.assertTrue(any(f["reason"] == "commit_head_does_not_match_checkout" for f in out_stale["forbiddenFiles"]))

        # Mode escalation (100644 -> 100755) on a 100644 doc MUST be rejected by verify-commit
        _git(repo, "reset", "-q", "--hard", base_755)
        _write(repo / "docs" / "scope.md", "# Roadmap\n\n## Current build\n\nUpdated.\n\n## `my_snake_case_helper`\n\nDetails.\n")
        _git(repo, "add", "--", "docs/scope.md")
        _git(repo, "update-index", "--chmod=+x", "docs/scope.md")
        _git(repo, "commit", "-q", "-m", "escalate mode to 100755")
        rc_esc, out_esc = _run_cli(
            ["verify-commit", "--config", cfg, "--repo", str(repo), "--expected-parent", base_755, "--head", "HEAD"]
        )
        self.assertEqual(rc_esc, 1)
        self.assertTrue(any(f["path"] == "docs/scope.md" and f["reason"] == "file_mode_changed_100644_to_100755" for f in out_esc["forbiddenFiles"]))

        # Type change T (120000 symlink -> 100644 regular file) MUST be rejected by verify-commit
        _git(repo, "reset", "-q", "--hard", base_755)
        blob_sha = subprocess.run(
            ["git", "-C", str(repo), "hash-object", "-w", "--stdin"],
            input="decisions.md",
            text=True,
            capture_output=True,
            check=True,
        ).stdout.strip()
        _git(repo, "update-index", "--add", "--cacheinfo", f"120000,{blob_sha},docs/scope.md")
        _git(repo, "commit", "-q", "-m", "track symlink before T change")
        sym_parent = _git(repo, "rev-parse", "HEAD")
        _write(repo / "docs" / "scope.md", "# Roadmap\n\n## Current build\n\nRegular file.\n")
        _git(repo, "rm", "-q", "--cached", "docs/scope.md")
        _git(repo, "add", "docs/scope.md")
        _git(repo, "commit", "-q", "-m", "type change 120000 to 100644")
        rc_t, out_t = _run_cli(
            ["verify-commit", "--config", cfg, "--repo", str(repo), "--expected-parent", sym_parent, "--head", "HEAD"]
        )
        self.assertEqual(rc_t, 1)
        self.assertTrue(any(f["path"] == "docs/scope.md" and f["reason"] == "unsupported_commit_status_T" for f in out_t["forbiddenFiles"]))

    def test_fail_closed_policy_booleans_and_ref_guards(self) -> None:
        policy = mod._resolve_doc_policy(
            {
                "enabled": "false",
                "allowNewDocs": "false",
                "maxRounds": 0,
                "allowedDocPaths": ["./docs/decisions.md", "C:docs/scope.md"],
            }
        )
        self.assertFalse(policy["enabled"])
        self.assertFalse(policy["allowNewDocs"])
        self.assertGreaterEqual(len(policy["policyErrors"]), 4)

        repo = self._clone_repo()
        bad_cfg_path = repo / ".tmp-bad-policy.json"
        bad_cfg_path.write_text(
            json.dumps({"releasePipeline": {"documentation": {"enabled": "false", "allowNewDocs": "false", "maxRounds": 0}}}),
            encoding="utf-8",
        )
        self.addCleanup(lambda: bad_cfg_path.unlink(missing_ok=True))
        rc_bad_an, out_bad_an = _run_cli(
            ["analyze", "--config", str(bad_cfg_path), "--repo", str(repo), "--base", self._base_sha, "--head", "HEAD"]
        )
        self.assertEqual(rc_bad_an, 1)
        self.assertTrue(out_bad_an["policyErrors"])
        rc_bad_ve, out_bad_ve = _run_cli(
            ["verify-edits", "--config", str(bad_cfg_path), "--repo", str(repo), "--expected-head", self._base_sha]
        )
        self.assertEqual(rc_bad_ve, 1)
        self.assertFalse(out_bad_ve["valid"])

        with self.assertRaises(ValueError):
            _run_cli(["analyze", "--repo", str(repo), "--base=--upload-pack=evil", "--head", "HEAD"])
        with self.assertRaises(ValueError):
            _run_cli(["analyze", "--repo", str(repo), "--base", "main", "--head", "HEAD;calc"])

        # DOC-2/DOC-4 reject substring matches (e.g. 'privacy' inside 'security-privacy') and prose-only mentions
        cfg = json.loads((repo / ".agents" / "orchestrator.json").read_text(encoding="utf-8"))
        cfg["releasePipeline"]["gates"].append("privacy")
        _write(repo / ".agents" / "orchestrator.json", json.dumps(cfg, indent=2) + "\n")
        _write(
            repo / "quality-gates" / "README.md",
            "# Quality Gates\n\n| Gate | Description |\n| --- | --- |\n| `repo-hygiene` | Hygiene |\n| `security-privacy` | Mentions privacy in prose |\n",
        )
        rc, out = _run_cli(["check", "--repo", str(repo), "--paths", "quality-gates/README.md"])
        self.assertEqual(rc, 1)
        self.assertTrue(any(i["rule"] == "DOC-4" and "privacy" in i["message"] for i in out["deterministicIssues"]))

    def test_real_repo_all_13_living_docs_pass_deterministic_checks(self) -> None:
        rc, out = _run_cli(
            [
                "check",
                "--config",
                str(REPO_ROOT / ".agents" / "orchestrator.json"),
                "--repo",
                str(REPO_ROOT),
            ]
        )
        self.assertEqual(rc, 0, msg=json.dumps(out, indent=2))
        self.assertTrue(out["valid"])
        self.assertEqual(out["issueCount"], 0)
        self.assertEqual(len(out["checkedDocs"]), len(mod.DEFAULT_ALLOWED_DOC_PATHS))


if __name__ == "__main__":
    unittest.main()
