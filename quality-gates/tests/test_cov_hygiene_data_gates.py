"""Targeted coverage tests for repo-hygiene, config-integrity, data-integrity, correctness-maintainability, and test-impact gates."""

from __future__ import annotations

import hashlib
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

QG_ROOT = Path(__file__).resolve().parents[1]
if str(QG_ROOT) not in sys.path:
    sys.path.insert(0, str(QG_ROOT))

from gates import (  # noqa: E402
    config_integrity_gate as cf_mod,
    correctness_maintainability_gate as rc_mod,
    data_integrity_gate as di_mod,
    repo_hygiene_gate as rh_mod,
    test_impact_gate as ti_mod,
)
from gates.common import EXIT_BLOCKED, EXIT_FAIL, EXIT_PASS, GateReport  # noqa: E402
from gates.scan_context import ScanContext  # noqa: E402


# ---------------------------------------------------------------------------
# Shared fixture helpers
# ---------------------------------------------------------------------------

def _write(path: Path, content: str | bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8", newline="\n")
    return path


def _png_chunk(ctype: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)


def _make_png(
    width: int = 64,
    height: int = 64,
    text_chunks: Optional[List[Tuple[bytes, bytes]]] = None,
    include_iend: bool = True,
) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(b"\x00" + b"\x00" * 4)
    parts = [b"\x89PNG\r\n\x1a\n", _png_chunk(b"IHDR", ihdr)]
    for ctype, payload in text_chunks or []:
        parts.append(_png_chunk(ctype, payload))
    parts.append(_png_chunk(b"IDAT", idat))
    if include_iend:
        parts.append(_png_chunk(b"IEND", b""))
    return b"".join(parts)


def _ofl_text(header: str) -> str:
    return (
        f"{header}\n\n"
        "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007\n"
        "PREAMBLE\n"
        "PERMISSION & CONDITIONS\n"
        "Neither the Font Software nor any of its individual components\n"
        "TERMINATION\n"
        'THE FONT SOFTWARE IS PROVIDED "AS IS"\n'
    )


def _make_valid_ue5_repo(repo: Path) -> None:
    _write(repo / "VERSION", "0.3.0\n")
    _write(
        repo / "TheWindsOfMurim.uproject",
        json.dumps(
            {
                "FileVersion": 3,
                "EngineAssociation": "5.8",
                "Modules": [
                    {"Name": "MurimCore", "Type": "Runtime", "LoadingPhase": "Default"},
                    {"Name": "MurimGame", "Type": "Runtime", "LoadingPhase": "Default"},
                ],
            }
        ),
    )
    _write(repo / "Source" / "MurimCore" / "MurimCore.Build.cs", "public class MurimCore {}\n")
    _write(repo / "Source" / "MurimGame" / "MurimGame.Build.cs", "public class MurimGame {}\n")
    _write(
        repo / "Config" / "DefaultGame.ini",
        "[/Script/EngineSettings.GeneralProjectSettings]\n"
        "ProjectVersion=0.3.0\n\n"
        "[/Script/UnrealEd.ProjectPackagingSettings]\n"
        '+MapsToCook=(FilePath="/Game/Maps/L_Shuangjin")\n'
        '+DirectoriesToAlwaysStageAsNonUFS=(Path="Data")\n'
        '+DirectoriesToAlwaysStageAsNonUFS=(Path="../Build/Notices")\n',
    )
    _write(
        repo / "Config" / "DefaultEngine.ini",
        "[/Script/EngineSettings.GameMapsSettings]\n"
        "GameDefaultMap=/Game/Maps/L_Shuangjin\n"
        "EditorStartupMap=/Game/Maps/L_Shuangjin\n"
        "GlobalDefaultGameMode=/Script/MurimGame.MurimGameMode\n\n"
        "[/Script/Engine.CollisionProfile]\n"
        '+DefaultChannelResponses=(Channel=ECC_GameTraceChannel1,Name="MurimTerrain")\n'
        '+Profiles=(Name="MurimTerrain")\n\n'
        "[/Script/Engine.RendererSettings]\n"
        "r.AllowStaticLighting=False\n\n"
        "[/Script/WindowsTargetPlatform.WindowsTargetSettings]\n"
        "DefaultGraphicsRHI=DefaultGraphicsRHI_DX12\n"
        "+D3D12TargetedShaderFormats=PCD3D_SM6\n",
    )
    _write(
        repo / "Source" / "MurimGame" / "Public" / "MurimCollisionChannels.h",
        "#pragma once\n"
        "constexpr ECollisionChannel ECC_MurimTerrain = ECC_GameTraceChannel1;\n"
        "namespace MurimCollisionProfiles\n{\n"
        '    inline constexpr const TCHAR* Terrain = TEXT("MurimTerrain");\n'
        "}\n",
    )
    body = _ofl_text("Source Sans 3 2023 Adobe")
    disp = _ofl_text("Kaisei Tokumin 2020 The Kaisei Project Authors")
    _write(repo / "Build" / "Notices" / "NOTICES.txt", f"FreeType\n{body}\n{disp}\n")
    _write(repo / "Build" / "Notices" / "ThirdPartyNotices" / "MurimBody-OFL-1.1.txt", body)
    _write(repo / "Build" / "Notices" / "ThirdPartyNotices" / "MurimDisplay-OFL-1.1.txt", disp)


def _make_shuangjin_data(
    repo: Path,
    lots: Optional[List[Dict[str, Any]]] = None,
    spaces: Optional[List[Dict[str, Any]]] = None,
    links: Optional[List[Dict[str, Any]]] = None,
    doors: Optional[List[Dict[str, Any]]] = None,
) -> Path:
    data_dir = repo / "Content" / "Data"
    data_dir.mkdir(parents=True, exist_ok=True)
    lots_rows = lots if lots is not None else [
        {"id": "BLD_1", "kind": "Modular", "streetLinkId": "LNK_1"},
        {"id": "BLD_2", "kind": "Landmark", "streetLinkId": ""},
    ]
    spaces_rows = spaces if spaces is not None else [
        {"id": "SP_1", "buildingId": "BLD_1"},
        {"id": "SP_2", "buildingId": "BLD_2"},
    ]
    links_rows = links if links is not None else [
        {"id": "LNK_1", "kind": "street", "ownerId": "D1", "from": "PUB_A", "to": "PUB_B"},
        {"id": "LNK_AIR_1", "kind": "air", "ownerId": "BLD_1", "from": "SP_1", "to": "AIR_D1"},
        {"id": "LNK_AIR_D1", "kind": "air", "ownerId": "D1", "from": "AIR_D1", "to": "AIR_HOME"},
    ]
    doors_rows = doors if doors is not None else [
        {"doorId": "DR_1", "buildingId": "BLD_1", "from": "PUB_A", "to": "SP_1"},
    ]

    b_parts: List[Dict[str, Any]] = []
    d_parts: List[Dict[str, Any]] = []
    for kind, rows, target in (
        ("Lots", lots_rows, b_parts),
        ("Spaces", spaces_rows, b_parts),
        ("Links", links_rows, b_parts),
        ("Doors", doors_rows, d_parts),
    ):
        raw = json.dumps(
            {"schemaVersion": 3, "revision": 1, "kind": kind, "district": 1, "page": 1, "rows": rows},
            separators=(",", ":"),
        ).encode("utf-8")
        (data_dir / f"SJ_{kind}_D1_01.json").write_bytes(raw)
        target.append(
            {
                "kind": kind,
                "district": 1,
                "page": 1,
                "count": len(rows),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )
    _write(data_dir / "ShuangjinBuildings.json", json.dumps({"schemaVersion": 3, "revision": 1, "parts": b_parts}))
    _write(data_dir / "ShuangjinDoors.json", json.dumps({"schemaVersion": 3, "revision": 1, "parts": d_parts}))
    return data_dir


class _StubGitCtx:
    """Minimal duck-typed git context for exercising blocked/error branches without spawning git."""

    def __init__(
        self,
        *,
        is_git: bool = True,
        shas: Optional[Dict[str, Optional[str]]] = None,
        changed: Optional[List[str]] = None,
        deleted: Optional[List[str]] = None,
        tracked: Optional[List[str]] = None,
    ) -> None:
        self.is_git_repo = is_git
        self._shas = shas if shas is not None else {"a": "1111111", "b": "2222222"}
        self._changed = changed
        self._deleted = deleted if deleted is not None else []
        self._tracked = tracked

    def rev_parse(self, ref: str) -> Optional[str]:
        return self._shas.get(ref)

    def changed_files(self, _base: str, _head: str) -> Optional[List[str]]:
        return self._changed

    def deleted_files(self, _base: str, _head: str) -> List[str]:
        return list(self._deleted)

    def ls_files(self) -> Optional[List[str]]:
        return self._tracked


def _base_orchestrator_cfg() -> Dict[str, Any]:
    slot = {"providerInstanceId": "codex", "model": "gpt-6.3-astra", "options": {}}
    role = {**slot, "rolePrompt": ".agents/roles/impl.md"}
    return {
        "schemaVersion": 1,
        "project": {"name": "Murim", "repository": "owner/repo", "defaultBase": "main"},
        "workers": {"impl": dict(role)},
        "releasePipeline": {
            "coordinator": dict(slot),
            "gates": ["repo-hygiene"],
            "remediation": {"impl": dict(role)},
            "techDebtFile": "docs/tech-debt.md",
            "dispatch": {"allowedAuthors": ["owner"]},
        },
    }


# ---------------------------------------------------------------------------
# 1. repo_hygiene_gate.py coverage tests
# ---------------------------------------------------------------------------

class RepoHygieneCoverageTests(unittest.TestCase):
    def test_low_level_helpers_env_suffix_and_rel_posix(self) -> None:
        with mock.patch.dict(os.environ, {"GIT_DIR": "fake_git_dir"}, clear=False):
            cleaned = rh_mod._git_clean_env()
            self.assertIsNotNone(cleaned)
            assert cleaned is not None
            self.assertNotIn("GIT_DIR", cleaned)

        env_no_git = {k: v for k, v in os.environ.items() if k not in rh_mod._GIT_CONTEXT_ENV_KEYS}
        with mock.patch.dict(os.environ, env_no_git, clear=True):
            self.assertIsNone(rh_mod._git_clean_env())

        self.assertEqual(rh_mod._suffix_lower_str("weird..TXT"), ".txt")
        self.assertEqual(rh_mod._suffix_lower_str(".dotonly"), "")

        with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
            outside = Path(td2) / "note.txt"
            self.assertEqual(rh_mod._rel_posix(outside, Path(td1)), outside.as_posix())

    def test_collect_targets_diff_errors_dir_walk_and_oserror(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write(repo / "sub" / "a.txt", "ok\n")

            # ScanContext prewarm_refs + non-git repo blocked
            rep_non_git = rh_mod.run_repo_hygiene_gate(repo, base="a", head="b", ctx=ScanContext(repo))
            self.assertEqual(rep_non_git.decision, "BLOCKED")
            self.assertTrue(any("Not a git repository" in r for r in rep_non_git.blocked_reasons))

            # Invalid git revision blocked
            rep_bad_rev = rh_mod.run_repo_hygiene_gate(
                repo, base="a", head="b", ctx=_StubGitCtx(shas={"a": None, "b": "2222222"})
            )
            self.assertEqual(rep_bad_rev.decision, "BLOCKED")
            self.assertTrue(any("Invalid git revision" in r for r in rep_bad_rev.blocked_reasons))

            # Failed git diff blocked
            rep_no_diff = rh_mod.run_repo_hygiene_gate(repo, base="a", head="b", ctx=_StubGitCtx(changed=None))
            self.assertEqual(rep_no_diff.decision, "BLOCKED")
            self.assertTrue(any("Failed to compute git diff" in r for r in rep_no_diff.blocked_reasons))

            # Directory target walks recursively
            rep_dir = GateReport(gate="Repo Hygiene", target="sub", _finding_prefix="RH")
            rels, is_diff, is_full, _, _ = rh_mod._collect_targets(repo, None, None, ["sub"], None, rep_dir)
            self.assertEqual(rels, ["sub/a.txt"])
            self.assertFalse(is_diff)
            self.assertFalse(is_full)

            # OSError from Path.is_file falls back to raw relative string
            with mock.patch.object(Path, "is_file", side_effect=OSError("bad path")):
                rels_err, _, _, _, _ = rh_mod._collect_targets(repo, None, None, ["./sub/x.txt"], None, rep_dir)
            self.assertEqual(rels_err, ["sub/x.txt"])

    def test_gitattributes_quoted_patterns_and_tail_lfs_matcher(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ga = _write(
                Path(td) / ".gitattributes",
                "# comment\n\n"
                "only_one_token\n"
                '"unclosed_quote filter=lfs\n'
                '"assets/with space.png" filter=lfs\n'
                "*.psd filter=lfs\n"
                "docs/*.psd !filter\n"
                "*.bin filter=lfs\n"
                "raw_*.dat filter=lfs\n"
                "custom.raw filter=other\n",
            )
            rules = rh_mod.parse_gitattributes_lfs_rules(ga)
            matcher = rh_mod._LfsMatcher(rules)
            self.assertTrue(matcher.is_lfs("assets/with space.png"))
            self.assertTrue(matcher.is_lfs("art/hero.psd"))
            self.assertFalse(matcher.is_lfs("docs/preview.psd"))
            self.assertTrue(matcher.is_lfs("Content/blob.bin"))
            self.assertTrue(matcher.is_lfs("dir/raw_01.dat"))
            self.assertFalse(matcher.is_lfs("dir/other.dat"))
            self.assertFalse(matcher.is_lfs("custom.raw"))

    def test_query_and_batch_git_blobs_error_and_truncation_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            matcher = rh_mod._LfsMatcher([("*.png", True)])

            # Empty rels short-circuits
            self.assertEqual(rh_mod._query_git_blobs(repo, "HEAD", [], matcher, 100), ([], []))

            # batch-check nonzero exit
            fail_proc = subprocess.CompletedProcess(args=[], returncode=1, stdout=b"", stderr=b"err")
            with mock.patch.object(rh_mod.subprocess, "run", return_value=fail_proc):
                f1, n1 = rh_mod._query_git_blobs(repo, "HEAD", ["a.txt"], matcher, 100)
            self.assertEqual(f1, [])
            self.assertTrue(any("batch-check exited" in n for n in n1))

            # Non-blob, non-integer size, and failing --batch pointer inspection
            chk_ok = subprocess.CompletedProcess(
                args=[],
                returncode=0,
                stdout=b"abc missing\nblob badsize\nblob 42\n",
                stderr=b"",
            )
            batch_fail = subprocess.CompletedProcess(args=[], returncode=2, stdout=b"", stderr=b"err")
            with mock.patch.object(rh_mod.subprocess, "run", side_effect=[chk_ok, batch_fail]):
                f2, n2 = rh_mod._query_git_blobs(repo, "HEAD", ["m.txt", "n.txt", "img.png"], matcher, 100)
            self.assertEqual(f2, [])
            self.assertTrue(any("cat-file --batch exited" in n for n in n2))

            # Truncated --batch output without newline breaks cleanly
            chk_ptr = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"blob 10\n", stderr=b"")
            batch_trunc = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"no-newline-here", stderr=b"")
            with mock.patch.object(rh_mod.subprocess, "run", side_effect=[chk_ptr, batch_trunc]):
                f3, n3 = rh_mod._query_git_blobs(repo, "HEAD", ["img.png"], matcher, 100)
            self.assertEqual((f3, n3), ([], []))

            # _batch_inspect_git_blobs records findings into GateReport
            chk_big = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"blob 500\n", stderr=b"")
            rep = GateReport(gate="Repo Hygiene", target="t", _finding_prefix="RH")
            with mock.patch.object(rh_mod.subprocess, "run", return_value=chk_big):
                cnt = rh_mod._batch_inspect_git_blobs(repo, "HEAD", ["big.txt"], matcher, 100, rep)
            self.assertEqual(cnt, 1)
            self.assertEqual(len(rep.findings), 1)

    def test_mergeability_helpers_and_conflict_summary_truncation(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            res, err_note = rh_mod._query_git_mergeability(repo, "-bad", "HEAD")
            self.assertIsNone(res)
            self.assertIsNotNone(err_note)

            rep = GateReport(gate="Repo Hygiene", target="t", _finding_prefix="RH")
            self.assertEqual(rh_mod._apply_git_mergeability("main", "feat", None, err_note, rep), (0, "skipped"))

            # 12 CONFLICT lines exercise MERGE_TREE_CONFLICT_RE and (+2 more) summary
            out_lines = "\n".join(f"CONFLICT (content): Merge conflict in dir/file_{i}.txt" for i in range(12))
            hits, status = rh_mod._apply_git_mergeability("main", "feat", (1, out_lines, ""), None, rep)
            self.assertEqual((hits, status), (1, "conflict"))
            self.assertIn("(+2 more)", rep.findings[-1].message)

            # Unexpected exit code 2 records skipped note
            self.assertEqual(rh_mod._apply_git_mergeability("main", "feat", (2, "", "fatal"), None, rep), (0, "skipped"))
            self.assertTrue(any("exit code 2" in n for n in rep.notes))

            # Wrapper _check_git_mergeability clean path
            with mock.patch.object(rh_mod, "run_cmd", return_value=(0, "treehash\n", "")):
                self.assertEqual(rh_mod._check_git_mergeability(repo, "main", "feat", rep), (0, "clean"))

    def test_rh5_orchestrator_schema_error_branches(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write(repo / ".agents" / "roles" / "impl.md", "# Impl\n")
            orch = repo / ".agents" / "orchestrator.json"

            # 1. Invalid JSON
            _write(orch, "{invalid json")
            rep_bad_json = rh_mod.run_repo_hygiene_gate(repo, paths=[".agents/orchestrator.json"])
            self.assertEqual(rep_bad_json.decision, "FAIL")
            self.assertTrue(any("Invalid JSON/UTF-8" in f.message for f in rep_bad_json.findings))

            # 2. Non-object root
            _write(orch, "[]")
            rep_list = rh_mod.run_repo_hygiene_gate(repo, paths=[".agents/orchestrator.json"])
            self.assertTrue(any("root must be a JSON object" in f.message for f in rep_list.findings))

            # 3. Missing/invalid project, workspace, workers, releasePipeline
            _write(orch, json.dumps({"project": "bad", "workspace": "bad", "workers": {}, "releasePipeline": "bad"}))
            rep_struct = rh_mod.run_repo_hygiene_gate(repo, paths=[".agents/orchestrator.json"])
            msgs = " ".join(f.message for f in rep_struct.findings)
            for token in ("`project`", "`workspace`", "`workers`", "`releasePipeline`"):
                self.assertIn(token, msgs)

            # 4. Workspace toolConcurrency type & value checks + worker fallback + rolePrompt/techDebtFile edge cases
            cfg = _base_orchestrator_cfg()
            cfg["workspace"] = {"toolConcurrency": "bad"}
            _write(orch, json.dumps(cfg))
            self.assertTrue(any("toolConcurrency" in f.message for f in rh_mod.run_repo_hygiene_gate(repo).findings))

            cfg["workspace"] = {"toolConcurrency": {"default": True, "hosts": "bad"}}
            _write(orch, json.dumps(cfg))
            msgs_tc1 = " ".join(f.message for f in rh_mod.run_repo_hygiene_gate(repo).findings)
            self.assertIn("toolConcurrency.default", msgs_tc1)
            self.assertIn("toolConcurrency.hosts", msgs_tc1)

            cfg["workspace"] = {"toolConcurrency": {"default": 2, "hosts": {"": 1, "win": 0}}}
            cfg["workers"]["impl"]["fallback"] = {"providerInstanceId": "", "model": "", "options": []}
            cfg["workers"]["impl"]["rolePrompt"] = ""
            cfg["workers"]["abs_role"] = {
                "providerInstanceId": "codex",
                "model": "m",
                "options": {},
                "rolePrompt": str((repo / ".agents" / "roles" / "impl.md").resolve()),
            }
            cfg["releasePipeline"]["techDebtFile"] = ""
            cfg["releasePipeline"]["remediation"] = {}
            _write(orch, json.dumps(cfg))
            msgs_tc2 = " ".join(f.message for f in rh_mod.run_repo_hygiene_gate(repo).findings)
            for expected in ("keys must be non-empty", "hosts.win", "impl.fallback", "techDebtFile", "remediation"):
                self.assertIn(expected, msgs_tc2)

            # 5. Absolute techDebtFile and non-dict remediation role slot
            cfg2 = _base_orchestrator_cfg()
            cfg2["releasePipeline"]["techDebtFile"] = str((repo / "docs" / "tech-debt.md").resolve())
            cfg2["releasePipeline"]["remediation"] = {"impl": "not-an-object"}
            _write(orch, json.dumps(cfg2))
            msgs_r = " ".join(f.message for f in rh_mod.run_repo_hygiene_gate(repo).findings)
            self.assertIn("techDebtFile", msgs_r)
            self.assertIn("must be a JSON object", msgs_r)

    def test_ls_tree_fallback_collision_empty_parts_and_cli_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write(repo / "Docs" / "A.md", "hi\n")
            _write(repo / "docs" / "b.md", "ok\n")
            ctx = _StubGitCtx(
                changed=["/", "Docs/A.md", "docs//b.md"],
                tracked=["docs/a.md", "docs/b.md"],
            )

            def fake_run_cmd(cmd: List[str], cwd: Optional[Path] = None) -> Tuple[int, str, str]:
                _ = cwd
                if "ls-tree" in cmd:
                    return 1, "", "ls-tree failed"
                return 0, "", ""

            ok_blobs = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"blob 3\nblob 3\nblob 3\n", stderr=b"")
            with (
                mock.patch.object(rh_mod, "run_cmd", side_effect=fake_run_cmd),
                mock.patch.object(rh_mod.subprocess, "run", return_value=ok_blobs),
            ):
                rep = rh_mod.run_repo_hygiene_gate(repo, base="a", head="b", ctx=ctx)
            self.assertEqual(rep.decision, "FAIL")
            self.assertTrue(any(f.check_id == "RH-4" and "collision" in f.message.lower() for f in rep.findings))

            # CLI default markdown format
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = rh_mod.main(["--repo", str(repo), "--paths", "docs/b.md"])
            self.assertEqual(rc, EXIT_PASS)
            self.assertIn("## Gate: Repo Hygiene", buf.getvalue())


# ---------------------------------------------------------------------------
# 2. config_integrity_gate.py coverage tests
# ---------------------------------------------------------------------------

class ConfigIntegrityCoverageTests(unittest.TestCase):
    def test_helpers_rel_posix_and_cpp_comment_stripping(self) -> None:
        with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
            outside = Path(td2) / "x.ini"
            self.assertEqual(cf_mod._rel_posix(outside, Path(td1)), outside.as_posix())

        src = (
            'const char* S = "a\\"b // not comment";\n'
            "char C = '\\''; // line comment\n"
            "/* block\ncomment */ int X = 1;\n"
        )
        cleaned = cf_mod._strip_cpp_comments_keep_strings(src)
        self.assertEqual(cleaned.count("\n"), src.count("\n"))
        self.assertIn('"a\\"b // not comment"', cleaned)
        self.assertIn("'\\''", cleaned)
        self.assertNotIn("line comment", cleaned)
        self.assertNotIn("block", cleaned)

    def test_collect_scoped_rels_blocked_and_oserror(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            for kwargs, expected in (
                ({"base": "HEAD"}, "Both --base and --head"),
                ({"base": "--all", "head": "HEAD"}, "starting with '-'"),
                ({"base": "a", "head": "b"}, "Not a git repository"),
                ({"base": "a", "head": "b", "ctx": _StubGitCtx(shas={"a": None, "b": "2"})}, "Invalid git revision"),
                ({"base": "a", "head": "b", "ctx": _StubGitCtx(changed=None)}, "Failed to compute git diff"),
            ):
                rep = cf_mod.run_config_integrity_gate(repo, **kwargs)
                self.assertEqual(rep.decision, "BLOCKED")
                self.assertTrue(any(expected in r for r in rep.blocked_reasons), (expected, rep.blocked_reasons))

            rep_os = GateReport(gate="Config Integrity", target="t", _finding_prefix="CF")
            with mock.patch.object(Path, "is_file", side_effect=OSError("bad")):
                rels, blocked = cf_mod._collect_scoped_rels(repo, None, None, ["./VERSION"], None, rep_os)
            self.assertFalse(blocked)
            self.assertEqual(rels, ["VERSION"])

    def test_cf1_missing_ini_missing_key_and_invalid_project_version(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write(repo / "VERSION", "0.3.0\n")

            rep_no_ini = cf_mod.run_config_integrity_gate(repo, paths=["VERSION"])
            self.assertEqual(rep_no_ini.decision, "FAIL")
            self.assertTrue(any("Missing required `Config/DefaultGame.ini`" in f.message for f in rep_no_ini.findings))

            _write(repo / "Config" / "DefaultGame.ini", "[/Script/EngineSettings.GeneralProjectSettings]\nName=X\n")
            rep_no_key = cf_mod.run_config_integrity_gate(repo, paths=["VERSION"])
            self.assertTrue(any("Missing `ProjectVersion=`" in f.message for f in rep_no_key.findings))

            _write(
                repo / "Config" / "DefaultGame.ini",
                "[/Script/EngineSettings.GeneralProjectSettings]\nProjectVersion=not-semver\n",
            )
            rep_bad = cf_mod.run_config_integrity_gate(repo, paths=["VERSION"])
            self.assertTrue(any("not valid SemVer" in f.message for f in rep_bad.findings))

    def test_cf2_missing_files_reverse_order_duplicates_and_parity_gaps(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            # Missing both Source/ and Config/DefaultEngine.ini
            rep_miss = cf_mod.run_config_integrity_gate(repo, paths=["Config/DefaultEngine.ini"])
            self.assertEqual(rep_miss.decision, "FAIL")
            msgs_miss = " ".join(f.message for f in rep_miss.findings if f.check_id == "CF-2")
            self.assertIn("Missing `Config/DefaultEngine.ini`", msgs_miss)
            self.assertIn("Missing `MurimCollisionChannels.h`", msgs_miss)

            # Reverse Name/Channel order + duplicates + INI-only and Header-only items
            _make_valid_ue5_repo(repo)
            _write(
                repo / "Config" / "DefaultEngine.ini",
                "[/Script/Engine.CollisionProfile]\n"
                '+DefaultChannelResponses=(Channel=ECC_GameTraceChannel1,Name="MurimTerrain")\n'
                '+DefaultChannelResponses=(Name="MurimRev",Channel=ECC_GameTraceChannel2)\n'
                '+DefaultChannelResponses=(Channel=ECC_GameTraceChannel1,Name="MurimDupSlot")\n'
                '+DefaultChannelResponses=(Channel=ECC_GameTraceChannel4,Name="MurimTerrain")\n'
                '+DefaultChannelResponses=(Channel=ECC_GameTraceChannel5,Name="IniOnly")\n'
                '+Profiles=(Name="MurimTerrain")\n'
                '+Profiles=(Name="MurimTerrain")\n'
                '+Profiles=(Name="IniOnlyProfile")\n',
            )
            _write(
                repo / "Source" / "MurimGame" / "Public" / "MurimCollisionChannels.h",
                "constexpr ECollisionChannel ECC_MurimTerrain = ECC_GameTraceChannel1;\n"
                "constexpr ECollisionChannel ECC_MurimRev = ECC_GameTraceChannel2;\n"
                "constexpr ECollisionChannel ECC_HdrDupSlot = ECC_GameTraceChannel1;\n"
                "constexpr ECollisionChannel ECC_MurimTerrain = ECC_GameTraceChannel6;\n"
                "constexpr ECollisionChannel ECC_HdrOnly = ECC_GameTraceChannel7;\n"
                "namespace MurimCollisionProfiles {\n"
                '    inline constexpr const TCHAR* Terrain = TEXT("MurimTerrain");\n'
                "}\n",
            )
            rep_cf2 = cf_mod.run_config_integrity_gate(repo, paths=["Config/DefaultEngine.ini"])
            self.assertEqual(rep_cf2.decision, "FAIL")
            cf2_msgs = "\n".join(f.message for f in rep_cf2.findings if f.check_id == "CF-2")
            for needle in (
                "Duplicate collision slot `ECC_GameTraceChannel1` for `MurimDupSlot`",
                "Duplicate collision channel name `MurimTerrain`",
                'Duplicate collision profile `+Profiles=(Name="MurimTerrain"',
                "Duplicate collision slot `ECC_GameTraceChannel1` in header",
                "Duplicate collision channel constant `ECC_MurimTerrain`",
                "INI collision channel `IniOnly`",
                "Header collision channel `ECC_HdrOnly`",
                'INI collision profile `"IniOnlyProfile"`',
            ):
                self.assertIn(needle, cf2_msgs)

    def test_cf3_uproject_build_cs_ini_invariants_and_encoding_errors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            # Missing .uproject, DefaultEngine.ini, DefaultGame.ini
            _write(repo / "Source" / "Alpha" / "Beta.Build.cs", "public class Beta {}\n")
            rep_empty = cf_mod.run_config_integrity_gate(repo, paths=["Source/Alpha/Beta.Build.cs"])
            msgs_e = "\n".join(f.message for f in rep_empty.findings if f.check_id == "CF-3")
            for needle in (
                "No `.uproject` file found",
                "does not match parent module directory",
                "Missing required `Config/DefaultEngine.ini`",
                "Missing required `Config/DefaultGame.ini`",
            ):
                self.assertIn(needle, msgs_e)

            # Invalid JSON in .uproject
            _make_valid_ue5_repo(repo)
            _write(repo / "TheWindsOfMurim.uproject", "{broken")
            rep_json = cf_mod.run_config_integrity_gate(repo, paths=["TheWindsOfMurim.uproject"])
            self.assertTrue(any("Invalid UTF-8/JSON" in f.message for f in rep_json.findings))

            # Empty Modules list
            _write(repo / "TheWindsOfMurim.uproject", json.dumps({"Modules": []}))
            rep_nomod = cf_mod.run_config_integrity_gate(repo, paths=["TheWindsOfMurim.uproject"])
            self.assertTrue(any("has no `Modules` list" in f.message for f in rep_nomod.findings))

            # Missing Name and duplicate module entry
            _write(
                repo / "TheWindsOfMurim.uproject",
                json.dumps({"Modules": [{}, {"Name": "MurimCore"}, {"Name": "MurimCore"}]}),
            )
            rep_dup = cf_mod.run_config_integrity_gate(repo, paths=["TheWindsOfMurim.uproject"])
            dup_msgs = " ".join(f.message for f in rep_dup.findings if f.check_id == "CF-3")
            self.assertIn("missing a non-empty `Name`", dup_msgs)
            self.assertIn("Duplicate module `MurimCore`", dup_msgs)

            # Missing GameMapsSettings keys, DX12/SM6 invariants, MapsToCook, plus NUL and invalid UTF-8 INIs
            _make_valid_ue5_repo(repo)
            _write(repo / "Config" / "DefaultEngine.ini", "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\n")
            _write(repo / "Config" / "DefaultGame.ini", "[/Script/UnrealEd.ProjectPackagingSettings]\n")
            _write(repo / "Config" / "Nul.ini", b"[Section]\nKey=\x00Val\n")
            _write(repo / "Config" / "BadUtf8.ini", b"[Section]\nKey=\xff\xfe\n")
            rep_ini = cf_mod.run_config_integrity_gate(repo)
            ini_msgs = "\n".join(f.message for f in rep_ini.findings if f.check_id == "CF-3")
            for needle in (
                "GameDefaultMap",
                "DefaultGraphicsRHI=DefaultGraphicsRHI_DX12",
                "+D3D12TargetedShaderFormats=PCD3D_SM6",
                "+MapsToCook=",
                "contains NUL",
                "not valid UTF-8",
            ):
                self.assertIn(needle, ini_msgs)

    def test_cf4_empty_and_invalid_utf8_notices_and_cli_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _make_valid_ue5_repo(repo)
            _write(repo / "Build" / "Notices" / "NOTICES.txt", "   \n")
            _write(repo / "Build" / "Notices" / "ThirdPartyNotices" / "MurimBody-OFL-1.1.txt", b"\xff\xfe")
            rep = cf_mod.run_config_integrity_gate(repo, paths=["Build/Notices"])
            cf4_msgs = "\n".join(f.message for f in rep.findings if f.check_id == "CF-4")
            self.assertIn("is empty", cf4_msgs)
            self.assertIn("not valid UTF-8", cf4_msgs)

            # CLI default markdown output
            _make_valid_ue5_repo(repo)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cf_mod.main(["--repo", str(repo)])
            self.assertEqual(rc, EXIT_PASS)
            self.assertIn("## Gate: Config Integrity", buf.getvalue())


# ---------------------------------------------------------------------------
# 3. data_integrity_gate.py coverage tests
# ---------------------------------------------------------------------------

class DataIntegrityCoverageTests(unittest.TestCase):
    def test_finite_json_and_ctx_adapters(self) -> None:
        # Overflow float -> non-finite
        data, err = di_mod._parse_finite_json_bytes(b'{"big": 1e500}')
        self.assertIsNone(data)
        self.assertIn("Non-finite number", err or "")

        # Invalid UTF-8
        data_u, err_u = di_mod._parse_finite_json_bytes(b"\xff\xfe")
        self.assertIsNone(data_u)
        self.assertIn("Invalid UTF-8", err_u or "")

        # _check_finite_tree across root, dict, and list
        self.assertIsNone(di_mod._check_finite_tree({"a": [1, 2.5]}))
        self.assertIn("<root>", di_mod._check_finite_tree(float("nan")) or "")
        self.assertIn("x.y", di_mod._check_finite_tree({"x": {"y": float("inf")}}) or "")
        self.assertIn("arr[1]", di_mod._check_finite_tree({"arr": [0.0, float("-inf")]}) or "")

        # _ctx_parsed_finite_json with custom ctx returning ok, UnicodeDecodeError, ValueError
        fp = Path("dummy.json")
        for ret, expect_err in (
            (({"ok": 1}, None), None),
            ((None, UnicodeDecodeError("utf-8", b"\xff", 0, 1, "bad")), "Invalid UTF-8"),
            ((None, ValueError("boom")), "Invalid JSON"),
        ):
            ctx = mock.Mock()
            ctx.parsed_json.return_value = ret
            _, msg = di_mod._ctx_parsed_finite_json(fp, b"{}", ctx)
            if expect_err is None:
                self.assertIsNone(msg)
            else:
                self.assertIn(expect_err, msg or "")

        self.assertFalse(di_mod._is_shuangjin_data_rel("docs/readme.md"))

    def test_diff_scope_blocked_deleted_and_art_assets(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            for ctx, needle in (
                (None, "Not a git repository"),
                (_StubGitCtx(shas={"a": None, "b": "2"}), "Invalid git revision"),
                (_StubGitCtx(changed=None), "Failed to compute git diff"),
            ):
                rep = di_mod.run_data_integrity_gate(repo, base="a", head="b", ctx=ctx)
                self.assertEqual(rep.decision, "BLOCKED")
                self.assertTrue(any(needle in r for r in rep.blocked_reasons))

            # Diff with one non-existent file (skipped) and one existing PNG art file (checked in DI-3)
            _write(repo / "ArtSource" / "Textures" / "T_Ok.png", _make_png(64, 64))
            ctx_art = _StubGitCtx(changed=["Content/Data/Deleted.json", "ArtSource/Textures/T_Ok.png"])
            rep_art = di_mod.run_data_integrity_gate(repo, base="a", head="b", ctx=ctx_art)
            self.assertEqual(rep_art.decision, "PASS", rep_art.to_markdown())
            di3 = next(c for c in rep_art.checks if c.check_id == "DI-3")
            self.assertEqual(di3.status, "PASS")

    def test_single_json_oserror_and_shuangjin_manifest_page_errors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write(repo / "Content" / "Data" / "Broken.json", "{}")
            bad_ctx = mock.Mock()
            bad_ctx.read_bytes.side_effect = OSError("disk error")
            bad_ctx.waivers.return_value = {}
            rep_os = di_mod.run_data_integrity_gate(repo, paths=["Content/Data/Broken.json"], ctx=bad_ctx)
            self.assertEqual(rep_os.decision, "FAIL")
            self.assertTrue(any("Cannot read JSON file" in f.message for f in rep_os.findings))

            # Scoped path to ShuangjinBuildings.json with ScanContext exercises lazy load(), parsed_json(), file_sha256()
            data_dir = _make_shuangjin_data(repo)
            rep_lazy = di_mod.run_data_integrity_gate(
                repo, paths=["Content/Data/ShuangjinBuildings.json"], ctx=ScanContext(repo)
            )
            self.assertEqual(rep_lazy.decision, "PASS", rep_lazy.to_markdown())

            # Missing ShuangjinDoors.json root manifest
            (data_dir / "ShuangjinDoors.json").unlink()
            rep_no_doors = di_mod.run_data_integrity_gate(repo)
            self.assertEqual(rep_no_doors.decision, "FAIL")
            self.assertTrue(any("Missing Shuangjin root manifest `ShuangjinDoors.json`" in f.message for f in rep_no_doors.findings))

            # Non-integer revision + non-list parts
            _make_shuangjin_data(repo)
            _write(data_dir / "ShuangjinBuildings.json", json.dumps({"schemaVersion": 3, "revision": "bad", "parts": {}}))
            rep_rev1 = di_mod.run_data_integrity_gate(repo)
            msgs_rev1 = "\n".join(f.message for f in rep_rev1.findings)
            self.assertIn("integer `revision`", msgs_rev1)
            self.assertIn("`parts` must be a list", msgs_rev1)

            # Root manifest revision mismatch + bad/duplicate/missing part descriptors + bad page metadata/rows/invalid JSON
            _make_shuangjin_data(repo)
            b_obj = json.loads((data_dir / "ShuangjinBuildings.json").read_text(encoding="utf-8"))
            b_obj["revision"] = 2
            b_obj["parts"].extend(
                [
                    "not-a-dict",
                    {"kind": "Lots"},
                    dict(b_obj["parts"][0]),
                    {"kind": "Ghost", "district": 9, "page": 1, "count": 0, "sha256": "0" * 64},
                ]
            )
            _write(data_dir / "ShuangjinBuildings.json", json.dumps(b_obj))
            # Corrupt one page's rows/revision and make another page invalid JSON
            bad_page = {"schemaVersion": 3, "revision": 99, "rows": {}}
            _write(data_dir / "SJ_Spaces_D1_01.json", json.dumps(bad_page))
            _write(data_dir / "SJ_Links_D1_01.json", "{broken-json")
            rep_parts = di_mod.run_data_integrity_gate(repo)
            msgs_p = "\n".join(f.message for f in rep_parts.findings)
            for needle in (
                "Root manifest mismatch",
                "is not an object",
                "missing required fields",
                "Duplicate manifest part entry",
                "references missing page",
                "Page metadata mismatch",
                "missing `rows` list",
            ):
                self.assertIn(needle, msgs_p)

    def test_shuangjin_scandir_locate_and_referential_errors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            data_dir = _make_shuangjin_data(
                repo,
                lots=[
                    {"id": "", "kind": "Modular", "streetLinkId": "LNK_1"},
                    {"id": "BLD_1", "kind": "Modular", "streetLinkId": "LNK_1"},
                    {"id": "BLD_LM", "kind": "Landmark", "streetLinkId": "LNK_MISSING"},
                ],
                spaces=[
                    {"id": "SP_1", "buildingId": "BLD_1"},
                    {"id": "SP_OTHER", "buildingId": "BLD_LM"},
                ],
                links=[
                    {"id": "LNK_1", "kind": "street", "ownerId": "D1", "from": "PUB_A", "to": "PUB_B"},
                    {"id": "LNK_AIR_BAD_DIST", "kind": "air", "ownerId": "D1", "from": "WRONG_PREFIX", "to": "AIR_HOME"},
                    {"id": "LNK_AIR_NO_OWNER", "kind": "air", "ownerId": "BLD_GHOST", "from": "SP_1", "to": "AIR_D1"},
                ],
                doors=[
                    {"doorId": "DR_BAD_FROM", "buildingId": "BLD_1", "from": "SP_OTHER", "to": "SP_1"},
                ],
            )
            rep_ref = di_mod.run_data_integrity_gate(repo)
            msgs = "\n".join(f.message for f in rep_ref.findings)
            for needle in (
                "missing non-empty string `id`",
                "source `from=SP_OTHER` must be `PUB_*`",
                "Lot `BLD_LM` references unknown `streetLinkId`",
                "District air link `LNK_AIR_BAD_DIST`",
                "references unknown `ownerId` `BLD_GHOST`",
            ):
                self.assertIn(needle, msgs)

            # scan_data_dir OSError fallback (fail first scandir call, let Path.glob succeed) and per-entry OSError
            rep_sc = GateReport(gate="Data Integrity", target="t", _finding_prefix="DI")
            chk = di_mod._ShuangjinCheck(repo, rep_sc, {}, None)
            real_scandir = di_mod.os.scandir
            scandir_calls = 0

            def fail_once_scandir(path: Any) -> Any:
                nonlocal scandir_calls
                scandir_calls += 1
                if scandir_calls == 1:
                    raise OSError("no scandir")
                return real_scandir(path)

            with mock.patch.object(di_mod.os, "scandir", side_effect=fail_once_scandir):
                pages = chk.scan_data_dir()
            self.assertIn("SJ_Lots_D1_01.json", pages)

            bad_entry = mock.Mock()
            bad_entry.is_symlink.side_effect = OSError("stat fail")
            cm = mock.MagicMock()
            cm.__enter__.return_value = [bad_entry]
            with mock.patch.object(di_mod.os, "scandir", return_value=cm):
                self.assertEqual(chk.scan_data_dir(), [])

            # locate() OSError handling and check_part() containment rejection
            chk.data_dir_resolved = data_dir.resolve()
            with mock.patch.object(Path, "resolve", side_effect=OSError("bad symlink")):
                contained, _ = chk.locate("SJ_Missing_D1_01.json")
            self.assertFalse(contained)

            with mock.patch.object(chk, "locate", return_value=(False, True)):
                chk.check_part(
                    "ShuangjinBuildings.json",
                    {"schemaVersion": 3, "revision": 1},
                    0,
                    {"kind": "Lots", "district": 1, "page": 1, "count": 0, "sha256": "0" * 64},
                )
            self.assertTrue(any("resolves outside `Content/Data/`" in f.message for f in rep_sc.findings))
            self.assertTrue(data_dir.is_dir())

    def test_di3_pot_exemptions_png_fbx_font_errors_and_oserror(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            tex_dir = repo / "Staging" / "Textures"
            # POT-exempt textures outside UI/Terrain directories
            _write(tex_dir / "T_UI_Badge.png", _make_png(300, 120))
            _write(tex_dir / "T_Cliff_H16.png", _make_png(300, 300))
            _write(tex_dir / "T_Patch.png", _make_png(505, 505))
            # Unhydrated LFS font pointer
            lfs_ptr = (
                "version https://git-lfs.github.com/spec/v1\n"
                "oid sha256:" + ("a" * 64) + "\n"
                "size 4096\n"
            )
            _write(repo / "ArtSource" / "Fonts" / "Body.ttf", lfs_ptr)
            rep_ok = di_mod.run_data_integrity_gate(repo, paths=["Staging/Textures", "ArtSource/Fonts"])
            self.assertEqual(rep_ok.decision, "PASS", rep_ok.to_markdown())
            self.assertEqual(rep_ok.findings, [])

            # Corrupt PNG variants + empty FBX + iTXt watermark + zTXt without NUL
            bad_dir = repo / "ArtSource" / "Bad"
            _write(bad_dir / "short.png", b"notpng")
            _write(bad_dir / "bad_ihdr.png", b"\x89PNG\r\n\x1a\n" + _png_chunk(b"XXXX", b"0" * 20) + _png_chunk(b"IEND", b""))
            _write(bad_dir / "zero_dim.png", _make_png(0, 64))
            # Truncated chunk (claims 999 bytes after IHDR with >=12 remaining bytes so loop enters)
            _write(
                bad_dir / "trunc_chunk.png",
                _make_png(64, 64, include_iend=False) + struct.pack(">I4s", 999, b"IDAT") + b"abcdef",
            )
            _write(bad_dir / "no_iend.png", _make_png(64, 64, include_iend=False))
            _write(
                bad_dir / "itxt_wm.png",
                _make_png(64, 64, text_chunks=[(b"iTXt", b"Comment\x00\x00\x00\x00\x00Getty Images"), (b"zTXt", b"no_nul")]),
            )
            _write(bad_dir / "empty.fbx", b"")

            rep_bad = di_mod.run_data_integrity_gate(repo, paths=["ArtSource/Bad"])
            self.assertEqual(rep_bad.decision, "FAIL")
            msgs = "\n".join(f.message for f in rep_bad.findings)
            for needle in (
                "Invalid or corrupt PNG header",
                "first chunk is not a valid 13-byte IHDR",
                "Invalid PNG dimensions: 0x64",
                "Truncated PNG chunk",
                "missing `IEND`",
                "Getty Images",
                "FBX file is empty",
            ):
                self.assertIn(needle, msgs)

            # OSError read failures on PNG, FBX, and TTF
            err_ctx = mock.Mock()
            err_ctx.read_bytes.side_effect = OSError("unreadable")
            err_ctx.waivers.return_value = {}
            _write(repo / "ArtSource" / "Err" / "a.png", b"x")
            _write(repo / "ArtSource" / "Err" / "b.fbx", b"x")
            _write(repo / "ArtSource" / "Err" / "c.ttf", b"x")
            rep_err = di_mod.run_data_integrity_gate(repo, paths=["ArtSource/Err"], ctx=err_ctx)
            err_msgs = "\n".join(f.message for f in rep_err.findings)
            self.assertIn("Cannot read PNG file", err_msgs)
            self.assertIn("Cannot read FBX file", err_msgs)
            self.assertIn("Cannot read font file", err_msgs)


# ---------------------------------------------------------------------------
# 4. correctness_maintainability_gate.py coverage tests
# ---------------------------------------------------------------------------

class CorrectnessMaintainabilityCoverageTests(unittest.TestCase):
    def test_helpers_blocked_rc5_rc6_rc7_rc8_and_decisions_autodiscovery(self) -> None:
        with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
            repo = Path(td1)
            f_in = _write(repo / "Source" / "MurimGame" / "Private" / "NoSetup.cpp", "void AUnit::TickWork() {}\n")
            self.assertEqual(rc_mod._rel_posix(f_in, repo), "Source/MurimGame/Private/NoSetup.cpp")
            outside = Path(td2) / "out.cpp"
            self.assertEqual(rc_mod._rel_posix(outside, repo), outside.as_posix())

            # Auto-discover docs/decisions.md and blocked half-diff
            _write(repo / "docs" / "decisions.md", "# Decisions\n")
            rep_blk = rc_mod.run_correctness_maintainability_gate(repo, base="HEAD")
            self.assertEqual(rep_blk.decision, "BLOCKED")

            # RC-5 oversized and malformed JSON
            _write(repo / "Content" / "Data" / "Big.json", json.dumps({"schemaVersion": 1, "pad": "x" * 70000}))
            _write(repo / "Content" / "Data" / "Bad.json", "{broken")

            # RC-7 safe Disabled word (skipped) + AddExpectedError blanket regex (flagged)
            _write(
                repo / "Source" / "MurimCore" / "Private" / "Tests" / "SafeTests.cpp",
                "// T-CORE-01\nbool bDisabled = false;\n",
            )
            _write(
                repo / "Source" / "MurimCore" / "Private" / "Tests" / "WeakTests.cpp",
                'void Run() { AddExpectedError(TEXT(".*")); }\n',
            )
            spec = _write(
                repo / "docs" / "specs" / "v0.3.0.md",
                "## Test plan\n| ID | Setup | Expected |\n|---|---|---|\n| T-CORE-01 | Check | Pass |\n",
            )

            rep = rc_mod.run_correctness_maintainability_gate(repo, spec_path=spec)
            self.assertEqual(rep.decision, "FAIL")
            msgs = "\n".join(f.message for f in rep.findings)
            self.assertIn("exceeds 64 KiB", msgs)
            self.assertIn("Invalid JSON config", msgs)
            self.assertIn("AddExpectedError", msgs)
            rc8 = next(c for c in rep.checks if c.check_id == "RC-8")
            self.assertEqual(rc8.status, "PASS")
            self.assertIn("All 1 automated check ID(s) referenced", rc8.evidence)

    def test_rc9_run_tests_runners_and_cli_main(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            # 1. No runner available -> BLOCKED
            with mock.patch.dict(os.environ, {"UE_EDITOR_CMD": ""}, clear=False):
                rep_none = rc_mod.run_correctness_maintainability_gate(repo, run_tests=True)
            self.assertEqual(rep_none.decision, "BLOCKED")
            self.assertEqual(next(c for c in rep_none.checks if c.check_id == "RC-9").status, "BLOCKED")

            # 2. verify-all.sh with --suite and --filter -> PASS
            _write(repo / "tools" / "verify-all.sh", "#!/usr/bin/env bash\nexit 0\n")
            with mock.patch.object(rc_mod, "run_cmd", return_value=(0, "ok", "")) as m_cmd:
                rep_sh = rc_mod.run_correctness_maintainability_gate(
                    repo, run_tests=True, suite="core", test_filter="MySuite"
                )
            self.assertEqual(rep_sh.decision, "PASS")
            self.assertIn("--suite", m_cmd.call_args[0][0])
            self.assertIn("--filter", m_cmd.call_args[0][0])

            # 3. UE_EDITOR_CMD + .uproject returning exit 127 -> BLOCKED
            _write(repo / "TheWindsOfMurim.uproject", "{}")
            with (
                mock.patch.dict(os.environ, {"UE_EDITOR_CMD": "UnrealEditor-Cmd"}, clear=False),
                mock.patch.object(rc_mod, "run_cmd", return_value=(127, "", "binary not found")),
            ):
                rep_ue = rc_mod.run_correctness_maintainability_gate(repo, run_tests=True, test_filter="Murim.Core")
            self.assertEqual(rep_ue.decision, "BLOCKED")

            # 4. quality-gates/tests fallback returning exit 1 -> FAIL
            (repo / "quality-gates" / "tests").mkdir(parents=True)
            with (
                mock.patch.dict(os.environ, {"UE_EDITOR_CMD": ""}, clear=False),
                mock.patch.object(rc_mod, "run_cmd", return_value=(1, "", "AssertionError: boom")),
            ):
                rep_fail = rc_mod.run_correctness_maintainability_gate(repo, run_tests=True, test_filter="test_x")
            self.assertEqual(rep_fail.decision, "FAIL")
            self.assertTrue(any(f.check_id == "RC-9" and "boom" in f.message for f in rep_fail.findings))

            # 5. CLI main() both JSON and Markdown outputs
            spec = _write(repo / "spec.md", "## Test plan\n")
            buf_json = io.StringIO()
            with redirect_stdout(buf_json):
                rc_j = rc_mod.main(["--repo", str(repo), "--spec", str(spec), "--format", "json"])
            self.assertEqual(rc_j, EXIT_PASS)
            self.assertEqual(json.loads(buf_json.getvalue())["decision"], "PASS")

            buf_md = io.StringIO()
            with redirect_stdout(buf_md):
                rc_m = rc_mod.main(["--repo", str(repo), "--format", "markdown"])
            self.assertEqual(rc_m, EXIT_PASS)
            self.assertIn("## Gate: Code Correctness & Maintainability", buf_md.getvalue())


# ---------------------------------------------------------------------------
# 5. test_impact_gate.py coverage tests
# ---------------------------------------------------------------------------

class TestImpactCoverageTests(unittest.TestCase):
    def test_helpers_path_edges_invalid_tier_and_fallback_discovery(self) -> None:
        with tempfile.TemporaryDirectory() as td1, tempfile.TemporaryDirectory() as td2:
            repo = Path(td1)
            outside = Path(td2) / "ext.py"
            self.assertEqual(ti_mod._rel_posix(outside, repo), outside.as_posix())

            with self.assertRaises(ValueError):
                ti_mod.select_impacted_targets(repo, ["a.py"], tier="invalid")

            # Absolute in-repo path and relative ".." staying inside repo
            t1 = _write(repo / "scripts" / "test_in_repo.py", "import unittest\n")
            selected = ti_mod.select_impacted_targets(
                repo,
                [str(t1.resolve()), "sub/../scripts/test_in_repo.py"],
                exclude_active=False,
            )
            self.assertEqual(selected, ["scripts/test_in_repo.py"])

            # Fail-safe fallback for an unlisted Python file under quality-gates/
            _write(repo / "quality-gates" / "tests" / "test_extra.py", "import unittest\n")
            fb_targets = ti_mod.select_impacted_targets(
                repo, ["quality-gates/gates/unlisted_new_gate.py"], exclude_active=False
            )
            self.assertEqual(fb_targets, ["quality-gates/tests/test_extra.py"])

            # OSError during Path.resolve inside select_impacted_targets is handled gracefully
            _write(repo / ".agents" / "skills" / "issues-pipeline" / "scripts" / "test_boom.py", "import unittest\n")
            _write(repo / "quality-gates" / "tests" / "test_boom.py", "import unittest\n")
            _write(repo / "tools" / "terrain" / "test_terrain_spline.py", "import unittest\n")
            real_resolve = Path.resolve

            def flaky_resolve(self_path: Path, *args: Any, **kwargs: Any) -> Path:
                if "boom" in self_path.name or self_path.name == "test_terrain_spline.py":
                    raise OSError("bad resolve")
                return real_resolve(self_path, *args, **kwargs)

            with mock.patch.object(Path, "resolve", flaky_resolve):
                self.assertEqual(
                    ti_mod.select_impacted_targets(
                        repo,
                        [
                            str(repo / "boom_abs.py"),
                            "x/../boom_rel.py",
                            "scripts/test_boom.py",
                            "tools/terrain/mesh.py",
                            ".agents/skills/issues-pipeline/SKILL.md",
                            "quality-gates/gates/unlisted_new_gate.py",
                        ],
                        exclude_active=False,
                    ),
                    ["quality-gates/tests/test_extra.py"],
                )

            # _load_coverage_helper inserts quality-gates root when absent from sys.path
            stripped_path = [p for p in sys.path if Path(p).resolve() != QG_ROOT.resolve()]
            with mock.patch.object(sys, "path", stripped_path):
                cov_mod = ti_mod._load_coverage_helper()
                self.assertTrue(hasattr(cov_mod, "coverage_available"))

            # _extract_failure_tail empty & >600-char truncation, plus _safe_file_size missing file
            self.assertEqual(ti_mod._extract_failure_tail("", ""), "(no output)")
            long_tail = ti_mod._extract_failure_tail("A" * 800, "")
            self.assertEqual(len(long_tail), 600)
            self.assertTrue(long_tail.startswith("..."))
            self.assertEqual(ti_mod._safe_file_size(repo / "does_not_exist.py"), 0)

    def test_blocked_resolution_and_pr_vs_nightly_routing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            for kwargs, needle in (
                ({"tier": "bogus"}, "Unsupported --tier"),
                ({"base": "HEAD"}, "Both --base and --head"),
                ({"base": "--all", "head": "HEAD"}, "starting with '-'"),
                ({"base": "a", "head": "b"}, "Not a git repository"),
                ({"base": "a", "head": "b", "ctx": _StubGitCtx(shas={"a": None, "b": "2"})}, "Invalid git revision"),
                ({"base": "a", "head": "b", "ctx": _StubGitCtx(changed=None)}, "Failed to compute git diff"),
            ):
                rep = ti_mod.run_test_impact_gate(repo, **kwargs)
                self.assertEqual(rep.decision, "BLOCKED")
                self.assertEqual(rep.exit_code, EXIT_BLOCKED)
                self.assertTrue(any(needle in r for r in rep.blocked_reasons), (needle, rep.blocked_reasons))

            # Set up PR + Nightly target fixtures in temp repo
            for rel in (
                ".agents/skills/verification-pipeline/scripts/test_verification_scope.py",
                "tools/terrain/test_terrain_spline.py",
                "tools/terrain/test_shuangjin_terrain.py",
                "tools/perf/test_perf_profile.py",
                "tests/test_pipeline_git_fixture.py",
            ):
                _write(repo / rel, "import unittest\n")

            # Source/MurimCore routes ONLY in nightly tier
            self.assertEqual(
                ti_mod.select_impacted_targets(repo, ["Source/MurimCore/Sim.cpp"], exclude_active=False, tier="pr"),
                [],
            )
            self.assertEqual(
                ti_mod.select_impacted_targets(repo, ["Source/MurimCore/Sim.cpp"], exclude_active=False, tier="nightly"),
                [".agents/skills/verification-pipeline/scripts/test_verification_scope.py"],
            )

            # tools/terrain adds heavy test_shuangjin_terrain.py ONLY in nightly tier
            self.assertEqual(
                ti_mod.select_impacted_targets(repo, ["tools/terrain/mesh.py"], exclude_active=False, tier="pr"),
                ["tools/terrain/test_terrain_spline.py"],
            )
            self.assertEqual(
                ti_mod.select_impacted_targets(repo, ["tools/terrain/mesh.py"], exclude_active=False, tier="nightly"),
                ["tools/terrain/test_shuangjin_terrain.py", "tools/terrain/test_terrain_spline.py"],
            )

            # Full-repo dry-run: pr runs CORE_FAST_TARGETS only; nightly adds NIGHTLY_BULK_TARGETS
            rep_pr = ti_mod.run_test_impact_gate(repo, dry_run=True, tier="pr")
            self.assertEqual(rep_pr.decision, "PASS")
            self.assertIn("full-repo core fast suite", rep_pr.checks[0].evidence)
            self.assertNotIn("test_perf_profile.py", rep_pr.checks[0].evidence)

            rep_nightly = ti_mod.run_test_impact_gate(repo, dry_run=True, tier="nightly")
            self.assertEqual(rep_nightly.decision, "PASS")
            self.assertIn("full-repo nightly bulk suite", rep_nightly.checks[0].evidence)
            self.assertIn("test_perf_profile.py", rep_nightly.checks[0].evidence)

    def test_single_target_pythonpath_oserror_and_record_coverage_check(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write(repo / "scripts" / "test_err.py", "import unittest\n")
            rc_path = _write(repo / "temp.coveragerc", "[run]\nparallel = True\n")

            with (
                mock.patch.dict(os.environ, {"PYTHONPATH": str(repo)}, clear=False),
                mock.patch.object(ti_mod.subprocess, "run", side_effect=OSError("spawn failed")),
            ):
                res = ti_mod._run_single_target(repo, "scripts/test_err.py", 10, "")
            self.assertEqual(res.status, "ERROR")
            self.assertEqual(res.returncode, 127)
            self.assertIn("spawn failed", res.tail)

            # coverage_rc builds `-m coverage run --rcfile=...` and sets COVERAGE_PROCESS_START
            ok_proc = subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")
            with mock.patch.object(ti_mod.subprocess, "run", return_value=ok_proc) as m_sub:
                res_cov = ti_mod._run_single_target(repo, "scripts/test_err.py", 10, "", coverage_rc=rc_path)
            self.assertEqual(res_cov.status, "PASS")
            cmd_arg = m_sub.call_args[0][0]
            env_arg = m_sub.call_args[1]["env"]
            self.assertIn("coverage", cmd_arg)
            self.assertIn(f"--rcfile={rc_path}", cmd_arg)
            self.assertEqual(env_arg.get("COVERAGE_PROCESS_START"), str(rc_path))

            # _record_coverage_check unavailable vs available
            rep = GateReport(gate="Test Impact", target="t", _finding_prefix="TI")
            ti_mod._record_coverage_check(rep, {"available": False, "error": "no coverage"}, None)
            self.assertEqual(rep.checks[-1].check_id, "TI-3")
            self.assertEqual(rep.checks[-1].status, "SKIP")

            out_dir = repo / "cov_out"
            ti_mod._record_coverage_check(
                rep,
                {
                    "available": True,
                    "total": {"percent": 98.5, "covered": 197, "statements": 200, "files": 2},
                    "directories": [{"directory": "scripts", "percent": 98.5, "covered": 197, "statements": 200}],
                },
                out_dir,
            )
            self.assertEqual(rep.checks[-1].status, "PASS")
            self.assertIn("98.50%", rep.checks[-1].evidence)
            self.assertIn(out_dir.as_posix(), rep.checks[-1].evidence)
            self.assertTrue(any("COVERAGE `scripts`: 98.50%" in n for n in rep.notes))

    def test_coverage_mode_available_unavailable_and_cli_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write(repo / "pkg" / "calc.py", "def add(a: int, b: int) -> int:\n    return a + b\n")
            _write(
                repo / "pkg" / "test_calc.py",
                "import unittest\n"
                "from pkg.calc import add\n"
                "class CalcTest(unittest.TestCase):\n"
                "    def test_add(self) -> None:\n"
                "        self.assertEqual(add(2, 3), 5)\n",
            )
            rcfile = _write(
                repo / "custom.coveragerc",
                "[run]\nparallel = True\nsource =\n    pkg\nomit =\n    pkg/test_*.py\n",
            )
            cov_out = repo / "cov_artifacts"
            ok_proc = subprocess.CompletedProcess(args=[], returncode=0, stdout="OK\n", stderr="")
            fake_summary = {
                "available": True,
                "total": {"percent": 100.0, "covered": 2, "statements": 2, "files": 1},
                "directories": [{"directory": "pkg", "percent": 100.0, "covered": 2, "statements": 2}],
                "files": [],
            }

            # 1. Coverage available: exercises real temp rcfile creation, coverage_rc execution, and TI-3 PASS
            real_cov_mod = ti_mod._load_coverage_helper()
            with (
                mock.patch.object(ti_mod.subprocess, "run", return_value=ok_proc) as m_run,
                mock.patch.object(real_cov_mod, "coverage_available", return_value=True),
                mock.patch.object(real_cov_mod, "combine_and_summarize", return_value=fake_summary) as m_comb,
            ):
                rep_cov = ti_mod.run_test_impact_gate(
                    repo,
                    paths=["pkg/test_calc.py"],
                    coverage_enabled=True,
                    coverage_out=cov_out,
                    coverage_config=rcfile,
                )
            self.assertEqual(rep_cov.decision, "PASS", rep_cov.to_markdown())
            self.assertIn("coverage", m_run.call_args[0][0])
            self.assertEqual(m_comb.call_args[1]["out_dir"], cov_out)
            ti3 = next(c for c in rep_cov.checks if c.check_id == "TI-3")
            self.assertEqual(ti3.status, "PASS")
            self.assertIn("100.00%", ti3.evidence)
            self.assertIn(cov_out.as_posix(), ti3.evidence)

            # 2. Coverage unavailable: report-only TI-3 SKIP, overall gate still PASS
            fake_cov_mod = mock.Mock()
            fake_cov_mod.coverage_available.return_value = False
            with (
                mock.patch.object(ti_mod, "_load_coverage_helper", return_value=fake_cov_mod),
                mock.patch.object(ti_mod.subprocess, "run", return_value=ok_proc),
            ):
                rep_no_cov = ti_mod.run_test_impact_gate(
                    repo,
                    paths=["pkg/test_calc.py"],
                    coverage_enabled=True,
                )
            self.assertEqual(rep_no_cov.decision, "PASS", rep_no_cov.to_markdown())
            ti3_skip = next(c for c in rep_no_cov.checks if c.check_id == "TI-3")
            self.assertEqual(ti3_skip.status, "SKIP")
            self.assertIn("not installed", ti3_skip.evidence)

            # 3. CLI main() default markdown format with --tier nightly --dry-run
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = ti_mod.main(
                    [
                        "--repo",
                        str(repo),
                        "--paths",
                        "pkg/test_calc.py",
                        "--tier",
                        "nightly",
                        "--dry-run",
                        "--coverage",
                        "--coverage-out",
                        str(cov_out),
                        "--coverage-config",
                        str(rcfile),
                    ]
                )
            self.assertEqual(rc, EXIT_PASS)
            self.assertIn("## Gate: Test Impact", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
