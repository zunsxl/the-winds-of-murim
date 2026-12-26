"""Comprehensive deterministic unit & real-repo tests for repo-hygiene (RH-1..RH-5) and config-integrity (CF-1..CF-4)."""

from __future__ import annotations

import atexit
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Dict, List, Optional
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_ROOT = REPO_ROOT / "quality-gates"
if str(GATES_ROOT) not in sys.path:
    sys.path.insert(0, str(GATES_ROOT))

from gates.common import EXIT_BLOCKED, EXIT_FAIL, EXIT_PASS, GateReport  # noqa: E402
from gates.config_integrity_gate import (  # noqa: E402
    _collect_scoped_rels,
    main as config_integrity_main,
    run_config_integrity_gate,
)
from gates.repo_hygiene_gate import (  # noqa: E402
    _collect_targets,
    is_lfs_tracked,
    main as repo_hygiene_main,
    parse_gitattributes_lfs_rules,
    run_repo_hygiene_gate,
)
from gates.scan_context import ScanContext  # noqa: E402

_GIT_CONTEXT_ENV_KEYS = frozenset(
    {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR"}
)


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_CONTEXT_ENV_KEYS}
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )


_EMPTY_GIT_TMP: Optional[tempfile.TemporaryDirectory[str]] = None
_EMPTY_GIT_DIR: Optional[Path] = None


def _get_empty_git_dir() -> Path:
    global _EMPTY_GIT_TMP, _EMPTY_GIT_DIR
    if _EMPTY_GIT_DIR is None:
        _EMPTY_GIT_TMP = tempfile.TemporaryDirectory()
        atexit.register(_EMPTY_GIT_TMP.cleanup)
        tpl = Path(_EMPTY_GIT_TMP.name) / "empty"
        tpl.mkdir()
        _git(tpl, "init", "-q", "-b", "main")
        cfg_path = tpl / ".git" / "config"
        cfg_path.write_text(
            cfg_path.read_text(encoding="utf-8")
            + "\n[user]\n\tname = Test Bot\n\temail = test@example.com\n"
            + "[core]\n\tautocrlf = false\n[gc]\n\tauto = 0\n[commit]\n\tgpgsign = false\n",
            encoding="utf-8",
            newline="\n",
        )
        _EMPTY_GIT_DIR = tpl / ".git"
    return _EMPTY_GIT_DIR


def _init_git_repo(repo: Path) -> None:
    shutil.copytree(_get_empty_git_dir(), repo / ".git")


def _write(path: Path, content: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8", newline="\n")


def _build_ofl_text(header: str) -> str:
    return (
        f"{header}\n\n"
        "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007\n"
        "PREAMBLE\n"
        "PERMISSION & CONDITIONS\n"
        "1) Neither the Font Software nor any of its individual components,\n"
        "TERMINATION\n"
        'THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.\n'
    )


def _create_valid_ue5_config_repo(repo: Path) -> None:
    """Populate a minimal synthetic UE5 repo passing all CF-1..CF-4 checks."""
    _write(repo / "VERSION", "0.2.20\n")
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
            },
            indent=2,
        ),
    )
    _write(repo / "Source" / "MurimCore" / "MurimCore.Build.cs", "public class MurimCore {}\n")
    _write(repo / "Source" / "MurimGame" / "MurimGame.Build.cs", "public class MurimGame {}\n")
    _write(
        repo / "Config" / "DefaultGame.ini",
        (
            "[/Script/EngineSettings.GeneralProjectSettings]\n"
            "ProjectName=The Winds of Murim\n"
            "ProjectVersion=0.2.20\n\n"
            "[/Script/UnrealEd.ProjectPackagingSettings]\n"
            '+MapsToCook=(FilePath="/Game/Maps/L_Shuangjin")\n'
            '+DirectoriesToAlwaysStageAsNonUFS=(Path="Data")\n'
            '+DirectoriesToAlwaysStageAsNonUFS=(Path="../Build/Notices")\n'
        ),
    )
    _write(
        repo / "Config" / "DefaultEngine.ini",
        (
            "[/Script/EngineSettings.GameMapsSettings]\n"
            "GameDefaultMap=/Game/Maps/L_Shuangjin\n"
            "EditorStartupMap=/Game/Maps/L_Shuangjin\n"
            "GlobalDefaultGameMode=/Script/MurimGame.MurimGameMode\n\n"
            "[/Script/Engine.CollisionProfile]\n"
            '+DefaultChannelResponses=(Channel=ECC_GameTraceChannel1,DefaultResponse=ECR_Ignore,bTraceType=True,bStaticObject=False,Name="MurimTerrain")\n'
            '+DefaultChannelResponses=(Channel=ECC_GameTraceChannel2,DefaultResponse=ECR_Block,bTraceType=False,bStaticObject=False,Name="MurimDoorLeaf")\n'
            '+Profiles=(Name="MurimTerrain",CollisionEnabled=QueryOnly,ObjectTypeName="WorldStatic")\n'
            '+Profiles=(Name="MurimDoorLeaf",CollisionEnabled=QueryAndPhysics,ObjectTypeName="MurimDoorLeaf")\n\n'
            "[/Script/Engine.RendererSettings]\n"
            "r.AllowStaticLighting=False\n\n"
            "[/Script/WindowsTargetPlatform.WindowsTargetSettings]\n"
            "DefaultGraphicsRHI=DefaultGraphicsRHI_DX12\n"
            "+D3D12TargetedShaderFormats=PCD3D_SM6\n"
        ),
    )
    _write(
        repo / "Source" / "MurimGame" / "Public" / "Core" / "MurimCollisionChannels.h",
        (
            "#pragma once\n"
            "constexpr ECollisionChannel ECC_MurimTerrain = ECC_GameTraceChannel1;\n"
            "constexpr ECollisionChannel ECC_MurimDoorLeaf = ECC_GameTraceChannel2;\n\n"
            "namespace MurimCollisionProfiles\n"
            "{\n"
            '\tinline constexpr const TCHAR* Terrain = TEXT("MurimTerrain");\n'
            '\tinline constexpr const TCHAR* DoorLeaf = TEXT("MurimDoorLeaf");\n'
            "}\n"
        ),
    )
    body_ofl = _build_ofl_text("Source Sans 3\n© 2023 Adobe")
    disp_ofl = _build_ofl_text("Kaisei Tokumin Medium\nCopyright 2020 The Kaisei Project Authors")
    _write(
        repo / "Build" / "Notices" / "NOTICES.txt",
        f"FreeType\n\n{body_ofl}\n{disp_ofl}\n",
    )
    _write(repo / "Build" / "Notices" / "ThirdPartyNotices" / "MurimBody-OFL-1.1.txt", body_ofl)
    _write(repo / "Build" / "Notices" / "ThirdPartyNotices" / "MurimDisplay-OFL-1.1.txt", disp_ofl)


def _create_valid_agent_config(repo: Path) -> Dict[str, object]:
    skill_bytes = b"# Skill\n\nCanonical skill instructions.\n"
    _write(repo / ".agents" / "skills" / "demo" / "SKILL.md", skill_bytes)
    _write(repo / ".claude" / "skills" / "demo" / "SKILL.md", skill_bytes)
    _write(repo / ".agents" / "skills" / "demo" / "roles" / "impl.md", "# Implementer\n")

    cfg: Dict[str, object] = {
        "schemaVersion": 1,
        "project": {
            "name": "The Winds of Murim",
            "repository": "zunsxl/the-winds-of-murim",
            "defaultBase": "main",
        },
        "workers": {
            "implementer": {
                "providerInstanceId": "codex",
                "model": "gpt-6.3-astra",
                "options": {"reasoningEffort": "high"},
                "rolePrompt": ".agents/skills/demo/roles/impl.md",
            }
        },
        "audit": {
            "coordinator": {
                "providerInstanceId": "codex",
                "model": "gpt-6.3-astra",
                "options": {"reasoningEffort": "high"},
                "countsAsCouncilSeat": True,
                "countsAsCouncilSeatMode": "auto",
            },
            "council": [
                {
                    "id": "codex",
                    "providerInstanceId": "codex",
                    "model": "gpt-6.3-astra",
                    "options": {"reasoningEffort": "high"},
                }
            ],
            "gates": ["repo-hygiene", "config-integrity"],
            "techDebtFile": "docs/tech-debt.md",
            "poller": {
                "providerInstanceId": "antigravity",
                "model": "gemini-helium",
                "options": {"thought_level": "low"},
                "allowedAuthors": ["zunsxl"],
            },
        },
    }
    _write(repo / ".agents" / "orchestrator.json", json.dumps(cfg, indent=2) + "\n")
    return cfg


class TestRepoHygieneGate(unittest.TestCase):
    """Tests for RH-1 .. RH-5."""

    _agent_tpl_tmp: tempfile.TemporaryDirectory[str]
    _agent_tpl_repo: Path
    _agent_base_sha: str

    @classmethod
    def setUpClass(cls) -> None:
        cls._agent_tpl_tmp = tempfile.TemporaryDirectory()
        cls._agent_tpl_repo = Path(cls._agent_tpl_tmp.name) / "agent_repo"
        cls._agent_tpl_repo.mkdir()
        _init_git_repo(cls._agent_tpl_repo)
        _create_valid_agent_config(cls._agent_tpl_repo)
        _write(cls._agent_tpl_repo / "README.md", "# Base\n")
        _git(cls._agent_tpl_repo, "add", ".")
        _git(cls._agent_tpl_repo, "commit", "-q", "-m", "base")
        cls._agent_base_sha = _git(cls._agent_tpl_repo, "rev-parse", "HEAD").stdout.strip()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._agent_tpl_tmp.cleanup()

    def test_rh1_conflict_markers_and_false_positive_immunity(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            # Markdown setext heading underline and code string literal should NOT trigger RH-1
            _write(repo / "docs" / "notes.md", "Heading\n=======\nSome text\n")
            _write(repo / "tools" / "helper.py", 'MARK = "<<<" "<<<< "\nSEP = "======="\n')
            clean = run_repo_hygiene_gate(repo)
            self.assertEqual(clean.decision, "PASS")
            self.assertEqual(clean.findings, [])

            # Full Git conflict block MUST trigger CRITICAL RH-1
            conflict_txt = (
                "int x = 1;\n"
                + ("<" * 7) + " HEAD\n"
                + "int y = 2;\n"
                + ("=" * 7) + "\n"
                + "int y = 3;\n"
                + (">" * 7) + " feature/branch\n"
            )
            _write(repo / "Source" / "bad.cpp", conflict_txt)
            bad = run_repo_hygiene_gate(repo, paths=["Source/bad.cpp"])
            self.assertEqual(bad.decision, "FAIL")
            self.assertTrue(any(f.check_id == "RH-1" and f.severity == "CRITICAL" for f in bad.findings))

            # Dangling opening marker without separator MUST also trigger CRITICAL RH-1
            _write(repo / "Source" / "dangling.cpp", ("<" * 7) + " main\nint z = 0;\n")
            dangling = run_repo_hygiene_gate(repo, paths=["Source/dangling.cpp"])
            self.assertEqual(dangling.decision, "FAIL")
            self.assertTrue(any(f.check_id == "RH-1" and f.severity == "CRITICAL" for f in dangling.findings))

    def test_rh1_real_git_merge_tree_conflict_and_clean_merge(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _init_git_repo(repo)
            _write(repo / "shared.txt", "line1\nline2\n")
            _write(repo / "other.txt", "alpha\n")
            _git(repo, "add", ".")
            _git(repo, "commit", "-m", "base")

            # Clean branch modifying other.txt
            _git(repo, "checkout", "-q", "-b", "clean-branch")
            _write(repo / "other.txt", "beta\n")
            _git(repo, "commit", "-q", "-am", "clean change")

            # Conflicting branch modifying shared.txt
            _git(repo, "checkout", "-q", "main")
            _write(repo / "shared.txt", "main-change\nline2\n")
            _git(repo, "commit", "-q", "-am", "main change")

            _git(repo, "checkout", "-q", "-b", "conflict-branch", "HEAD~1")
            _write(repo / "shared.txt", "feature-change\nline2\n")
            _git(repo, "commit", "-q", "-am", "feature change")

            # Clean branch merges cleanly against main
            clean_rep = run_repo_hygiene_gate(repo, base="main", head="clean-branch")
            self.assertEqual(clean_rep.decision, "PASS", clean_rep.to_markdown())

            # Conflicting branch fails with HIGH RH-1 naming shared.txt without mutating working tree
            status_before = _git(repo, "status", "--porcelain").stdout
            conflict_rep = run_repo_hygiene_gate(repo, base="main", head="conflict-branch")
            status_after = _git(repo, "status", "--porcelain").stdout
            self.assertEqual(status_before, status_after)
            self.assertEqual(conflict_rep.decision, "FAIL")
            rh1 = [f for f in conflict_rep.findings if f.check_id == "RH-1"]
            self.assertEqual(len(rh1), 1)
            self.assertEqual(rh1[0].severity, "HIGH")
            self.assertIn("shared.txt", rh1[0].message)

    def test_rh2_forbidden_artifacts_and_gitignored_exclusion(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _init_git_repo(repo)
            _write(repo / ".gitignore", "Intermediate/\nSaved/\n.venv/\n__pycache__/\n")
            _write(repo / "README.md", "# Clean\n")
            _git(repo, "add", ".gitignore", "README.md")
            _git(repo, "commit", "-m", "init")

            # Local ignored build/venv artifacts on disk must NOT cause false positives in full-repo git mode
            _write(repo / "Intermediate" / "obj.tmp", b"obj")
            _write(repo / ".venv" / "pyvenv.cfg", "home = /usr/bin\n")
            _write(repo / "__pycache__" / "mod.pyc", b"\x00\x01")
            clean = run_repo_hygiene_gate(repo)
            self.assertEqual(clean.decision, "PASS", clean.to_markdown())

            # Explicit --paths or tracked forbidden files MUST fail CRITICAL RH-2
            ctx = ScanContext(repo)
            for rel in (
                "Binaries/Win64/Game.dll",
                "Intermediate/Build/foo.obj",
                "Saved/Logs/run.log",
                "DerivedDataCache/cache.bin",
                ".venv/Scripts/python.exe",
                "tools/__pycache__/x.pyc",
                ".env.local",
                "debug.pdb",
                "mod.pyc",
                "mod.pyo",
                ".DS_Store",
                "Thumbs.db",
            ):
                _write(repo / rel, b"x")
                rep = run_repo_hygiene_gate(repo, paths=[rel], ctx=ctx)
                self.assertEqual(rep.decision, "FAIL", f"Expected FAIL for {rel}")
                self.assertTrue(
                    any(f.check_id == "RH-2" and f.severity == "CRITICAL" for f in rep.findings),
                    f"Missing RH-2 CRITICAL finding for {rel}",
                )

    def test_rh3_gitattributes_overrides_lfs_pointer_and_non_lfs_size_cap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _init_git_repo(repo)
            _write(
                repo / ".gitattributes",
                (
                    "*.png filter=lfs diff=lfs merge=lfs -text\n"
                    "*.uasset filter=lfs diff=lfs merge=lfs -text\n"
                    "docs/references/Yunchuan-Map.png -filter -diff -merge binary\n"
                ),
            )
            rules = parse_gitattributes_lfs_rules(repo / ".gitattributes")
            self.assertTrue(is_lfs_tracked("ArtSource/hero.png", rules))
            self.assertTrue(is_lfs_tracked("Content/A.uasset", rules))
            self.assertFalse(is_lfs_tracked("docs/references/Yunchuan-Map.png", rules))
            self.assertFalse(is_lfs_tracked("docs/readme.md", rules))

            _git(repo, "add", ".gitattributes")
            _git(repo, "commit", "-m", "base")

            # Valid LFS pointer blob + non-LFS override under size cap -> PASS
            # Disable any global git-lfs clean/process filter so we control exact blob bytes stored in git.
            no_lfs_cfg = (
                "-c", "filter.lfs.process=",
                "-c", "filter.lfs.clean=cat",
                "-c", "filter.lfs.smudge=cat",
                "-c", "filter.lfs.required=false",
            )
            valid_pointer = (
                "version https://git-lfs.github.com/spec/v1\n"
                "oid sha256:4d7a214614ab2935c943f9e0ff69d22eadbb8f32b1258daaa5e2ca24d17e2393\n"
                "size 12345\n"
            )
            _write(repo / "ArtSource" / "good.png", valid_pointer)
            _write(repo / "docs" / "references" / "Yunchuan-Map.png", b"\x89PNG" + b"\x00" * 2048)
            _git(repo, *no_lfs_cfg, "add", "ArtSource/good.png", "docs/references/Yunchuan-Map.png")
            _git(repo, *no_lfs_cfg, "commit", "-m", "valid lfs and override")

            rep_ok = run_repo_hygiene_gate(repo, base="HEAD~1", head="HEAD", max_non_lfs_bytes=4096)
            self.assertEqual(rep_ok.decision, "PASS", rep_ok.to_markdown())

            # Raw binary blob (>1024 B) committed to LFS-tracked *.png -> FAIL HIGH RH-3
            _write(repo / "ArtSource" / "raw_big.png", b"\x89PNG" + b"\x01" * 2048)
            # Small non-pointer blob (<=1024 B) committed to LFS-tracked *.uasset -> FAIL HIGH RH-3
            _write(repo / "Content" / "tiny_bad.uasset", b"not-a-pointer")
            # Oversized non-LFS file -> FAIL HIGH RH-3
            _write(repo / "docs" / "huge.bin", b"A" * 5000)
            _git(repo, *no_lfs_cfg, "add", "ArtSource/raw_big.png", "Content/tiny_bad.uasset", "docs/huge.bin")
            _git(repo, *no_lfs_cfg, "commit", "-m", "bad blobs")

            rep_bad = run_repo_hygiene_gate(repo, base="HEAD~1", head="HEAD", max_non_lfs_bytes=4096)
            self.assertEqual(rep_bad.decision, "FAIL")
            rh3_locs = {f.location for f in rep_bad.findings if f.check_id == "RH-3" and f.severity == "HIGH"}
            self.assertIn("ArtSource/raw_big.png", rh3_locs)
            self.assertIn("Content/tiny_bad.uasset", rh3_locs)
            self.assertIn("docs/huge.bin", rh3_locs)

            # Outside git diff mode (--paths on disk): size cap enforced, raw-blob skipped with note
            rep_disk = run_repo_hygiene_gate(repo, paths=["docs/huge.bin"], max_non_lfs_bytes=4096)
            self.assertEqual(rep_disk.decision, "FAIL")
            self.assertTrue(any("RH-3" in n for n in rep_disk.notes))
            self.assertTrue(any(f.check_id == "RH-3" and f.location == "docs/huge.bin" for f in rep_disk.findings))

    def test_rh4_windows_path_safety_collisions_utf8_nul_and_bom(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            ctx = ScanContext(repo)
            # Case-insensitive collision via explicit paths list
            rep_coll = run_repo_hygiene_gate(repo, paths=["Docs/Readme.md", "docs/readme.md"], ctx=ctx)
            self.assertEqual(rep_coll.decision, "FAIL")
            self.assertTrue(any(f.check_id == "RH-4" and "collision" in f.message.lower() for f in rep_coll.findings))

            # Windows reserved names, trailing dot/space, illegal chars
            for bad_path in ("Source/CON/file.h", "docs/NUL.txt", "docs/bad:file.md", "docs/trailing /a.txt", "docs/dot./a.md"):
                rep_win = run_repo_hygiene_gate(repo, paths=[bad_path], ctx=ctx)
                self.assertEqual(rep_win.decision, "FAIL", f"Expected FAIL for {bad_path}")
                self.assertTrue(any(f.check_id == "RH-4" and f.severity == "HIGH" for f in rep_win.findings))

            # Invalid UTF-8
            _write(repo / "Source" / "bad_utf8.cpp", b"int a = 1; // \xff\xfe\x80\n")
            rep_utf8 = run_repo_hygiene_gate(repo, paths=["Source/bad_utf8.cpp"], ctx=ctx)
            self.assertEqual(rep_utf8.decision, "FAIL")
            self.assertTrue(any(f.check_id == "RH-4" and "UTF-8" in f.message for f in rep_utf8.findings))

            # NUL byte in text file
            _write(repo / "tools" / "nul.py", b"x = 1\x00\n")
            rep_nul = run_repo_hygiene_gate(repo, paths=["tools/nul.py"], ctx=ctx)
            self.assertEqual(rep_nul.decision, "FAIL")
            self.assertTrue(any(f.check_id == "RH-4" and "NUL" in f.message for f in rep_nul.findings))

            # UTF-8 BOM in .json / .py / .sh / .yml / .yaml
            for ext in (".json", ".py", ".sh", ".yml", ".yaml"):
                rel = f"tools/bom_test{ext}"
                _write(repo / rel, b"\xef\xbb\xbf{}\n")
                rep_bom = run_repo_hygiene_gate(repo, paths=[rel], ctx=ctx)
                self.assertEqual(rep_bom.decision, "FAIL", f"Expected BOM FAIL for {rel}")
                self.assertTrue(any(f.check_id == "RH-4" and "BOM" in f.message for f in rep_bom.findings))

    def test_rh5_skill_mirror_parity_and_orchestrator_schema(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            cfg = _create_valid_agent_config(repo)

            # Valid baseline passes
            ok = run_repo_hygiene_gate(repo)
            self.assertEqual(ok.decision, "PASS", ok.to_markdown())
            self.assertEqual([c.status for c in ok.checks if c.check_id == "RH-5"], ["PASS"])

            # Unrelated path skips RH-5
            _write(repo / "README.md", "hello\n")
            skip_rep = run_repo_hygiene_gate(repo, paths=["README.md"])
            self.assertEqual([c.status for c in skip_rep.checks if c.check_id == "RH-5"], ["SKIP"])

            # Mirror content drift fails
            _write(repo / ".claude" / "skills" / "demo" / "SKILL.md", b"# Drifted\n")
            drift = run_repo_hygiene_gate(repo, paths=[".claude/skills/demo/SKILL.md"])
            self.assertEqual(drift.decision, "FAIL")
            self.assertTrue(any(f.check_id == "RH-5" and "differs" in f.message for f in drift.findings))
            # Restore parity
            _write(
                repo / ".claude" / "skills" / "demo" / "SKILL.md",
                (repo / ".agents" / "skills" / "demo" / "SKILL.md").read_bytes(),
            )

            # Orphan Claude mirror fails
            _write(repo / ".claude" / "skills" / "orphan" / "SKILL.md", b"# Orphan\n")
            orphan = run_repo_hygiene_gate(repo)
            self.assertEqual(orphan.decision, "FAIL")
            self.assertTrue(any(f.check_id == "RH-5" and "Orphan" in f.message for f in orphan.findings))
            (repo / ".claude" / "skills" / "orphan" / "SKILL.md").unlink()

            # Out-of-sync countsAsCouncilSeat, bad gate name, and missing rolePrompt fail
            broken = json.loads(json.dumps(cfg))
            broken["audit"]["coordinator"]["countsAsCouncilSeat"] = False  # out of sync with mode=auto
            broken["audit"]["gates"] = ["NotKebabCase"]
            broken["workers"]["implementer"]["rolePrompt"] = ".agents/skills/demo/roles/missing.md"
            _write(repo / ".agents" / "orchestrator.json", json.dumps(broken, indent=2))
            bad_orch = run_repo_hygiene_gate(repo, paths=[".agents/orchestrator.json"])
            self.assertEqual(bad_orch.decision, "FAIL")
            msgs = " ".join(f.message for f in bad_orch.findings if f.check_id == "RH-5")
            self.assertIn("countsAsCouncilSeat", msgs)
            self.assertIn("kebab-case", msgs)
            self.assertIn("rolePrompt", msgs)

    def test_waiver_support_and_ctx_duck_typing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _write(repo / "tools" / "bom.json", b"\xef\xbb\xbf{}\n")
            _write(repo / "docs" / "decisions.md", "DEC-999: WAIVED: RH-F-001 (temporary test waiver)\n")

            calls: List[str] = []

            class DummyCtx:
                def is_git_repo(self) -> bool:
                    calls.append("is_git_repo")
                    return False

                def read_bytes(self, fp: Path) -> bytes:
                    calls.append("read_bytes")
                    return fp.read_bytes()

            rep = run_repo_hygiene_gate(repo, paths=["tools/bom.json"], ctx=DummyCtx())
            self.assertEqual(rep.decision, "PASS")
            self.assertTrue(rep.findings[0].waived)
            self.assertIn("read_bytes", calls)

    def test_rh5_diff_mode_deletion_triggers_fail_not_skip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            shutil.copytree(self._agent_tpl_repo, repo)

            # Deleting .claude/skills/demo/SKILL.md in diff mode must trigger RH-5 FAIL (not SKIP)
            _git(repo, "rm", "-q", ".claude/skills/demo/SKILL.md")
            _git(repo, "commit", "-q", "-m", "delete claude skill mirror")
            rep_skill = run_repo_hygiene_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_skill.decision, "FAIL", rep_skill.to_markdown())
            rh5_skill = [c for c in rep_skill.checks if c.check_id == "RH-5"]
            self.assertEqual([c.status for c in rh5_skill], ["FAIL"])
            self.assertTrue(
                any(f.check_id == "RH-5" and f.severity == "HIGH" and "missing its mirror" in f.message for f in rep_skill.findings)
            )

            # Reset to clean base, then delete .agents/orchestrator.json -> must also trigger RH-5 FAIL
            _git(repo, "reset", "-q", "--hard", self._agent_base_sha)

            _git(repo, "rm", "-q", ".agents/orchestrator.json")
            _git(repo, "commit", "-q", "-m", "delete orchestrator config")
            rep_orch = run_repo_hygiene_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_orch.decision, "FAIL", rep_orch.to_markdown())
            rh5_orch = [c for c in rep_orch.checks if c.check_id == "RH-5"]
            self.assertEqual([c.status for c in rh5_orch], ["FAIL"])
            self.assertTrue(
                any(f.check_id == "RH-5" and f.severity == "HIGH" and "orchestrator.json" in f.message for f in rep_orch.findings)
            )

    def test_rh5_accepts_audit_dispatch_and_validates_remediation_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            cfg = _create_valid_agent_config(repo)
            cfg["audit"]["dispatch"] = {"allowedAuthors": ["zunsxl"]}
            del cfg["audit"]["poller"]
            cfg["audit"]["remediation"] = {
                "technical-artist": {
                    "providerInstanceId": "codex",
                    "model": "gpt-6.3-astra",
                    "options": {"reasoningEffort": "high"},
                    "fallback": {
                        "providerInstanceId": "claudeAgent",
                        "model": "claude-opus-5-6",
                        "options": {"effort": "high"},
                    },
                    "rolePrompt": ".agents/skills/demo/roles/impl.md",
                }
            }
            _write(repo / ".agents" / "orchestrator.json", json.dumps(cfg, indent=2) + "\n")
            rep_ok = run_repo_hygiene_gate(repo)
            self.assertEqual(rep_ok.decision, "PASS", rep_ok.to_markdown())

            cfg["audit"]["remediation"]["technical-artist"]["fallback"] = {
                "providerInstanceId": "",
                "model": "claude-opus-5-6",
                "options": "bad",
            }
            _write(repo / ".agents" / "orchestrator.json", json.dumps(cfg, indent=2) + "\n")
            rep_bad = run_repo_hygiene_gate(repo)
            self.assertEqual(rep_bad.decision, "FAIL")
            self.assertTrue(any("fallback" in f.message for f in rep_bad.findings))

    def test_rh3_zero_byte_lfs_tracked_file_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _init_git_repo(repo)
            _write(repo / ".gitattributes", "*.png filter=lfs diff=lfs merge=lfs -text\n")
            _git(repo, "add", ".gitattributes")
            _git(repo, "commit", "-m", "base")

            no_lfs_cfg = (
                "-c", "filter.lfs.process=",
                "-c", "filter.lfs.clean=cat",
                "-c", "filter.lfs.smudge=cat",
                "-c", "filter.lfs.required=false",
            )
            _write(repo / "ArtSource" / "empty.png", b"")
            _git(repo, *no_lfs_cfg, "add", "ArtSource/empty.png")
            _git(repo, *no_lfs_cfg, "commit", "-m", "add 0-byte lfs-tracked png")

            rep = run_repo_hygiene_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            rh3 = [c for c in rep.checks if c.check_id == "RH-3"]
            self.assertEqual([c.status for c in rh3], ["PASS"])
            self.assertEqual(rep.findings, [])

    def test_rh_rejects_flag_like_refs_and_uses_ctx_waivers(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _init_git_repo(repo)
            _write(repo / "README.md", "# Test\n")
            _git(repo, "add", "README.md")
            _git(repo, "commit", "-m", "init")

            blocked = run_repo_hygiene_gate(repo, base="--all", head="HEAD")
            self.assertEqual(blocked.decision, "BLOCKED")
            self.assertEqual(blocked.exit_code, EXIT_BLOCKED)

            _write(repo / "tools" / "bom.json", b"\xef\xbb\xbf{}\n")
            waiver_calls: List[Optional[Path]] = []

            class WaiverCtx:
                def waivers(self, decisions_path: Optional[Path]) -> Dict[str, str]:
                    waiver_calls.append(decisions_path)
                    return {"RH-F-001": "ctx:1"}

            rep = run_repo_hygiene_gate(repo, paths=["tools/bom.json"], ctx=WaiverCtx())
            self.assertEqual(rep.decision, "PASS")
            self.assertEqual(len(waiver_calls), 1)
            self.assertTrue(rep.findings[0].waived)

    def test_rh5_diff_mode_rename_triggers_fail_not_skip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            shutil.copytree(self._agent_tpl_repo, repo)

            # Renaming .claude/skills/demo/SKILL.md in diff mode must trigger RH-5 FAIL (not SKIP)
            _git(repo, "mv", ".claude/skills/demo/SKILL.md", ".claude/skills/demo/SKILL.bak")
            _git(repo, "commit", "-q", "-m", "rename claude skill mirror")
            rep_skill = run_repo_hygiene_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_skill.decision, "FAIL", rep_skill.to_markdown())
            rh5_skill = [c for c in rep_skill.checks if c.check_id == "RH-5"]
            self.assertEqual([c.status for c in rh5_skill], ["FAIL"])
            self.assertTrue(
                any(
                    f.check_id == "RH-5" and f.severity == "HIGH" and "missing its mirror" in f.message
                    for f in rep_skill.findings
                )
            )

            # Reset to clean base, then rename .agents/orchestrator.json outside .agents/ -> must still trigger RH-5 FAIL
            _git(repo, "reset", "-q", "--hard", self._agent_base_sha)

            _git(repo, "mv", ".agents/orchestrator.json", "orchestrator.bak")
            _git(repo, "commit", "-q", "-m", "rename orchestrator outside .agents")
            rep_orch = run_repo_hygiene_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_orch.decision, "FAIL", rep_orch.to_markdown())
            rh5_orch = [c for c in rep_orch.checks if c.check_id == "RH-5"]
            self.assertEqual([c.status for c in rh5_orch], ["FAIL"])
            self.assertTrue(
                any(
                    f.check_id == "RH-5" and f.severity == "HIGH" and "orchestrator.json" in f.message
                    for f in rep_orch.findings
                )
            )

    def test_rh_missing_dot_prefixed_path_preserves_leading_dot(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            report = GateReport(gate="Repo Hygiene", target="test", _finding_prefix="RH")
            rels, _, _, _, _ = _collect_targets(
                repo,
                base=None,
                head=None,
                paths=[".agents/nonexistent.json", "./.claude/nonexistent.md", "//.agents/other.json"],
                ctx=None,
                report=report,
            )
            self.assertEqual(
                rels,
                [".agents/nonexistent.json", ".agents/other.json", ".claude/nonexistent.md"],
            )

            # End-to-end: passing missing .agents/nonexistent.json still puts RH-5 in scope
            _create_valid_agent_config(repo)
            (repo / ".claude" / "skills" / "demo" / "SKILL.md").unlink()
            rep = run_repo_hygiene_gate(repo, paths=[".agents/nonexistent.json"])
            self.assertEqual(rep.decision, "FAIL", rep.to_markdown())
            self.assertEqual([c.status for c in rep.checks if c.check_id == "RH-5"], ["FAIL"])

    def test_rh5_rejects_protected_documentation_allowed_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _create_valid_agent_config(repo)
            _write(repo / ".agents" / "skills" / "demo" / "documentation.md", "# Docs\n")
            orch_path = repo / ".agents" / "orchestrator.json"
            cfg = json.loads(orch_path.read_text(encoding="utf-8"))
            cfg["audit"]["documentation"] = {
                "enabled": "false",
                "allowNewDocs": "false",
                "maxRounds": 0,
                "providerInstanceId": "antigravity",
                "model": "gemini-4-neon",
                "options": {"thought_level": "medium"},
                "rolePrompt": ".agents/skills/demo/documentation.md",
                "allowedDocPaths": [
                    "docs/scope.md",
                    "./docs/decisions.md",
                    "docs/../.agents/orchestrator.json",
                    "quality-gates/run_gates.py",
                    "C:docs/scope.md",
                ],
            }
            _write(orch_path, json.dumps(cfg, indent=2) + "\n")
            rep = run_repo_hygiene_gate(repo, paths=[".agents/orchestrator.json"])
            self.assertEqual(rep.decision, "FAIL", rep.to_markdown())
            rh5_msgs = [f.message for f in rep.findings if f.check_id == "RH-5"]
            self.assertTrue(any("documentation.enabled" in m for m in rh5_msgs), rh5_msgs)
            self.assertTrue(any("documentation.allowNewDocs" in m for m in rh5_msgs), rh5_msgs)
            self.assertTrue(any("documentation.maxRounds" in m for m in rh5_msgs), rh5_msgs)
            self.assertTrue(any("./docs/decisions.md" in m for m in rh5_msgs), rh5_msgs)
            self.assertTrue(any("docs/../.agents/orchestrator.json" in m for m in rh5_msgs), rh5_msgs)
            self.assertTrue(any("quality-gates/run_gates.py" in m for m in rh5_msgs), rh5_msgs)
            self.assertTrue(any("C:docs/scope.md" in m for m in rh5_msgs), rh5_msgs)

    def test_rh1_merge_tree_unsupported_reports_skipped_not_clean(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _init_git_repo(repo)
            _write(repo / "README.md", "# Base\n")
            _git(repo, "add", "README.md")
            _git(repo, "commit", "-q", "-m", "base")
            _write(repo / "README.md", "# Updated\n")
            _git(repo, "commit", "-q", "-am", "update")

            from gates import repo_hygiene_gate as rh_mod

            real_run_cmd = rh_mod.run_cmd

            def fake_run_cmd(cmd, cwd):
                if "merge-tree" in cmd:
                    return 129, "", "error: unknown option `write-tree'"
                return real_run_cmd(cmd, cwd)

            with mock.patch.object(rh_mod, "run_cmd", side_effect=fake_run_cmd):
                rep = run_repo_hygiene_gate(repo, base="HEAD~1", head="HEAD")

            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            rh1 = next(c for c in rep.checks if c.check_id == "RH-1")
            self.assertIn("merge-tree=skipped", rh1.evidence)
            self.assertNotIn("merge-tree=clean", rh1.evidence)
            self.assertTrue(any("skipped mergeability check" in n for n in rep.notes))


class TestConfigIntegrityGate(unittest.TestCase):
    """Tests for CF-1 .. CF-4."""

    _ue5_tpl_tmp: tempfile.TemporaryDirectory[str]
    _ue5_tpl_repo: Path
    _ue5_base_sha: str

    @classmethod
    def setUpClass(cls) -> None:
        cls._ue5_tpl_tmp = tempfile.TemporaryDirectory()
        cls._ue5_tpl_repo = Path(cls._ue5_tpl_tmp.name) / "ue5_repo"
        cls._ue5_tpl_repo.mkdir()
        _init_git_repo(cls._ue5_tpl_repo)
        _create_valid_ue5_config_repo(cls._ue5_tpl_repo)
        _git(cls._ue5_tpl_repo, "add", ".")
        _git(cls._ue5_tpl_repo, "commit", "-q", "-m", "base valid ue5 config")
        cls._ue5_base_sha = _git(cls._ue5_tpl_repo, "rev-parse", "HEAD").stdout.strip()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._ue5_tpl_tmp.cleanup()

    def test_valid_synthetic_repo_passes_all_four_checks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _create_valid_ue5_config_repo(repo)
            rep = run_config_integrity_gate(repo)
            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            self.assertEqual(rep.findings, [])
            self.assertEqual([c.status for c in rep.checks], ["PASS", "PASS", "PASS", "PASS"])

    def test_scope_intelligence_skips_untouched_checks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _create_valid_ue5_config_repo(repo)
            # Break notices intentionally, then run scoped to VERSION only -> CF-1 PASS, CF-4 SKIP
            (repo / "Build" / "Notices" / "NOTICES.txt").unlink()
            rep = run_config_integrity_gate(repo, paths=["VERSION"])
            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            status_map = {c.check_id: c.status for c in rep.checks}
            self.assertEqual(status_map, {"CF-1": "PASS", "CF-2": "SKIP", "CF-3": "SKIP", "CF-4": "SKIP"})

            # Now scope to Build/Notices -> CF-4 FAIL, CF-1..CF-3 SKIP
            rep_n = run_config_integrity_gate(repo, paths=["Build/Notices"])
            self.assertEqual(rep_n.decision, "FAIL")
            status_map_n = {c.check_id: c.status for c in rep_n.checks}
            self.assertEqual(status_map_n, {"CF-1": "SKIP", "CF-2": "SKIP", "CF-3": "SKIP", "CF-4": "FAIL"})

    def test_cf1_version_mismatch_and_invalid_semver(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _create_valid_ue5_config_repo(repo)
            _write(repo / "VERSION", "0.2.21\n")
            rep = run_config_integrity_gate(repo, paths=["VERSION"])
            self.assertEqual(rep.decision, "FAIL")
            self.assertTrue(any(f.check_id == "CF-1" and f.severity == "HIGH" for f in rep.findings))

            _write(repo / "VERSION", "v0.2\n")
            rep_bad = run_config_integrity_gate(repo, paths=["VERSION"])
            self.assertEqual(rep_bad.decision, "FAIL")
            self.assertTrue(any(f.check_id == "CF-1" and "SemVer" in f.message for f in rep_bad.findings))

    def test_cf2_collision_channel_drift_duplicate_and_missing_profile(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _create_valid_ue5_config_repo(repo)
            hdr = repo / "Source" / "MurimGame" / "Public" / "Core" / "MurimCollisionChannels.h"

            # Slot drift: MurimDoorLeaf points to channel 3 instead of 2
            _write(
                hdr,
                hdr.read_text(encoding="utf-8").replace(
                    "ECC_MurimDoorLeaf = ECC_GameTraceChannel2;",
                    "ECC_MurimDoorLeaf = ECC_GameTraceChannel3;",
                ),
            )
            rep_drift = run_config_integrity_gate(repo, paths=["Config/DefaultEngine.ini"])
            self.assertEqual(rep_drift.decision, "FAIL")
            self.assertTrue(
                any(f.check_id == "CF-2" and f.severity == "CRITICAL" and "slot drift" in f.message.lower() for f in rep_drift.findings)
            )

            # Missing profile in DefaultEngine.ini
            _create_valid_ue5_config_repo(repo)
            ini = repo / "Config" / "DefaultEngine.ini"
            _write(
                ini,
                "\n".join(
                    line for line in ini.read_text(encoding="utf-8").splitlines()
                    if 'Name="MurimDoorLeaf",CollisionEnabled' not in line
                ) + "\n",
            )
            rep_prof = run_config_integrity_gate(repo, paths=["Config/DefaultEngine.ini"])
            self.assertEqual(rep_prof.decision, "FAIL")
            self.assertTrue(
                any(f.check_id == "CF-2" and f.severity == "CRITICAL" and "MurimDoorLeaf" in f.message for f in rep_prof.findings)
            )

    def test_cf3_uproject_symmetry_ini_invariants_and_malformed_ini(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _create_valid_ue5_config_repo(repo)

            # Add orphan Build.cs not registered in .uproject
            _write(repo / "Source" / "MurimExtra" / "MurimExtra.Build.cs", "public class MurimExtra {}\n")
            rep_orphan = run_config_integrity_gate(repo, paths=["Source/MurimExtra/MurimExtra.Build.cs"])
            self.assertEqual(rep_orphan.decision, "FAIL")
            self.assertTrue(any(f.check_id == "CF-3" and "MurimExtra" in f.message for f in rep_orphan.findings))
            (repo / "Source" / "MurimExtra" / "MurimExtra.Build.cs").unlink()

            # Break DefaultEngine.ini invariant (r.AllowStaticLighting=True) and add malformed INI section
            eng = repo / "Config" / "DefaultEngine.ini"
            _write(eng, eng.read_text(encoding="utf-8").replace("r.AllowStaticLighting=False", "r.AllowStaticLighting=True"))
            _write(repo / "Config" / "DefaultCustom.ini", "[UnclosedSection\nKey=Val\n")
            rep_ini = run_config_integrity_gate(repo)
            self.assertEqual(rep_ini.decision, "FAIL")
            cf3_msgs = " ".join(f.message for f in rep_ini.findings if f.check_id == "CF-3")
            self.assertIn("r.AllowStaticLighting=False", cf3_msgs)
            self.assertIn("Malformed INI section header", cf3_msgs)

            # Break DefaultGame.ini staging invariant
            _create_valid_ue5_config_repo(repo)
            game = repo / "Config" / "DefaultGame.ini"
            _write(
                game,
                game.read_text(encoding="utf-8").replace('+DirectoriesToAlwaysStageAsNonUFS=(Path="../Build/Notices")\n', ""),
            )
            rep_game = run_config_integrity_gate(repo, paths=["Config/DefaultGame.ini"])
            self.assertEqual(rep_game.decision, "FAIL")
            self.assertTrue(any(f.check_id == "CF-3" and "../Build/Notices" in f.message for f in rep_game.findings))

    def test_cf4_notice_tampering_and_missing_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _create_valid_ue5_config_repo(repo)

            # Tamper with Adobe copyright in MurimBody-OFL-1.1.txt
            body = repo / "Build" / "Notices" / "ThirdPartyNotices" / "MurimBody-OFL-1.1.txt"
            _write(body, body.read_text(encoding="utf-8").replace("2023 Adobe", "2019 Other"))
            rep1 = run_config_integrity_gate(repo, paths=["Build/Notices"])
            self.assertEqual(rep1.decision, "FAIL")
            self.assertTrue(any(f.check_id == "CF-4" and "2023 Adobe" in f.message for f in rep1.findings))

            # Truncate OFL clauses in MurimDisplay-OFL-1.1.txt
            _create_valid_ue5_config_repo(repo)
            disp = repo / "Build" / "Notices" / "ThirdPartyNotices" / "MurimDisplay-OFL-1.1.txt"
            _write(disp, "Kaisei Tokumin 2020 The Kaisei Project Authors\n")
            rep2 = run_config_integrity_gate(repo, paths=["Build/Notices"])
            self.assertEqual(rep2.decision, "FAIL")
            self.assertTrue(any(f.check_id == "CF-4" and "SIL OFL 1.1" in f.message for f in rep2.findings))

            # Remove FreeType from NOTICES.txt
            _create_valid_ue5_config_repo(repo)
            notices = repo / "Build" / "Notices" / "NOTICES.txt"
            _write(notices, notices.read_text(encoding="utf-8").replace("FreeType", "Removed"))
            rep3 = run_config_integrity_gate(repo, paths=["Build/Notices"])
            self.assertEqual(rep3.decision, "FAIL")
            self.assertTrue(any(f.check_id == "CF-4" and "FreeType" in f.message for f in rep3.findings))

    def test_cli_entrypoints_and_blocked_usage(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _create_valid_ue5_config_repo(repo)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = config_integrity_main(["--repo", str(repo), "--format", "json"])
            self.assertEqual(rc, EXIT_PASS)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["decision"], "PASS")

            # Missing --head with --base returns EXIT_BLOCKED
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                rc2 = repo_hygiene_main(["--repo", str(repo), "--base", "main", "--format", "json"])
            self.assertEqual(rc2, EXIT_BLOCKED)

    def test_cf_diff_mode_deletions_trigger_fail_not_skip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            shutil.copytree(self._ue5_tpl_repo, repo)

            # Deleting VERSION must trigger CF-1 FAIL (not SKIP)
            _git(repo, "rm", "-q", "VERSION")
            _git(repo, "commit", "-q", "-m", "delete VERSION")
            rep_ver = run_config_integrity_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_ver.decision, "FAIL", rep_ver.to_markdown())
            st_ver = {c.check_id: c.status for c in rep_ver.checks}
            self.assertEqual(st_ver["CF-1"], "FAIL")
            self.assertTrue(any(f.check_id == "CF-1" and f.severity == "HIGH" for f in rep_ver.findings))

            # Reset to clean base, then delete Build/Notices/NOTICES.txt -> must trigger CF-4 FAIL (not SKIP)
            _git(repo, "reset", "-q", "--hard", self._ue5_base_sha)

            _git(repo, "rm", "-q", "Build/Notices/NOTICES.txt")
            _git(repo, "commit", "-q", "-m", "delete NOTICES.txt")
            rep_not = run_config_integrity_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_not.decision, "FAIL", rep_not.to_markdown())
            st_not = {c.check_id: c.status for c in rep_not.checks}
            self.assertEqual(st_not["CF-4"], "FAIL")
            self.assertTrue(any(f.check_id == "CF-4" and f.severity == "HIGH" for f in rep_not.findings))

            # Deleting MurimCore.Build.cs -> triggers CF-3 FAIL; deleting MurimCollisionChannels.h -> triggers CF-2 FAIL
            _git(repo, "rm", "-q", "Source/MurimCore/MurimCore.Build.cs", "Source/MurimGame/Public/Core/MurimCollisionChannels.h")
            _git(repo, "commit", "-q", "-m", "delete build.cs and collision header")
            rep_mod = run_config_integrity_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_mod.decision, "FAIL", rep_mod.to_markdown())
            st_mod = {c.check_id: c.status for c in rep_mod.checks}
            self.assertEqual(st_mod["CF-2"], "FAIL")
            self.assertEqual(st_mod["CF-3"], "FAIL")

    def test_cf_uses_ctx_waivers_cache(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            _create_valid_ue5_config_repo(repo)
            _write(repo / "VERSION", "9.9.9\n")
            calls: List[Optional[Path]] = []

            class WaiverCtx:
                def waivers(self, decisions_path: Optional[Path]) -> Dict[str, str]:
                    calls.append(decisions_path)
                    return {"CF-F-001": "ctx:1"}

            rep = run_config_integrity_gate(repo, paths=["VERSION"], ctx=WaiverCtx())
            self.assertEqual(rep.decision, "PASS")
            self.assertEqual(len(calls), 1)
            self.assertTrue(rep.findings[0].waived)

    def test_cf_diff_mode_renames_trigger_fail_not_skip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            shutil.copytree(self._ue5_tpl_repo, repo)

            # Renaming VERSION -> VERSION.old must trigger CF-1 FAIL (not SKIP)
            _git(repo, "mv", "VERSION", "VERSION.old")
            _git(repo, "commit", "-q", "-m", "rename VERSION")
            rep_ver = run_config_integrity_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_ver.decision, "FAIL", rep_ver.to_markdown())
            st_ver = {c.check_id: c.status for c in rep_ver.checks}
            self.assertEqual(st_ver["CF-1"], "FAIL")
            self.assertTrue(any(f.check_id == "CF-1" and f.severity == "HIGH" for f in rep_ver.findings))

            # Reset to clean base, then rename Build/Notices/NOTICES.txt -> Build/Notices/NOTICES.bak -> CF-4 FAIL
            _git(repo, "reset", "-q", "--hard", self._ue5_base_sha)

            _git(repo, "mv", "Build/Notices/NOTICES.txt", "Build/Notices/NOTICES.bak")
            _git(repo, "commit", "-q", "-m", "rename NOTICES.txt in place")
            rep_not_in = run_config_integrity_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_not_in.decision, "FAIL", rep_not_in.to_markdown())
            st_not_in = {c.check_id: c.status for c in rep_not_in.checks}
            self.assertEqual(st_not_in["CF-4"], "FAIL")
            self.assertTrue(any(f.check_id == "CF-4" and f.severity == "HIGH" for f in rep_not_in.findings))

            # Reset to clean base, then rename outside Build/Notices/ -> must still trigger CF-4 FAIL (not SKIP)
            _git(repo, "reset", "-q", "--hard", self._ue5_base_sha)

            _git(repo, "mv", "Build/Notices/NOTICES.txt", "NOTICES.bak")
            _git(repo, "commit", "-q", "-m", "rename NOTICES.txt outside Build/Notices")
            rep_not_out = run_config_integrity_gate(repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_not_out.decision, "FAIL", rep_not_out.to_markdown())
            st_not_out = {c.check_id: c.status for c in rep_not_out.checks}
            self.assertEqual(st_not_out["CF-4"], "FAIL")
            self.assertTrue(any(f.check_id == "CF-4" and f.severity == "HIGH" for f in rep_not_out.findings))

    def test_cf_missing_dot_prefixed_path_preserves_leading_dot(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            report = GateReport(gate="Config Integrity", target="test", _finding_prefix="CF")
            rels, blocked = _collect_scoped_rels(
                repo,
                base=None,
                head=None,
                paths=[".agents/nonexistent.json", "./.claude/nonexistent.md", "//.agents/other.json"],
                ctx=None,
                report=report,
            )
            self.assertFalse(blocked)
            self.assertEqual(
                rels,
                [".agents/nonexistent.json", ".agents/other.json", ".claude/nonexistent.md"],
            )


class TestRealRepositoryZeroFalsePositives(unittest.TestCase):
    """Real-repo integration tests confirming 0 false positives on The Winds of Murim."""

    ctx: ScanContext

    @classmethod
    def setUpClass(cls) -> None:
        cls.ctx = ScanContext(REPO_ROOT)

    def test_real_repo_hygiene_full_and_diff_pass(self) -> None:
        full = run_repo_hygiene_gate(REPO_ROOT, ctx=self.ctx)
        self.assertEqual(full.decision, "PASS", full.to_markdown())
        self.assertEqual(full.exit_code, EXIT_PASS)
        self.assertEqual(full.findings, [])

        diff = run_repo_hygiene_gate(REPO_ROOT, base="HEAD~5", head="HEAD", ctx=self.ctx)
        self.assertEqual(diff.decision, "PASS", diff.to_markdown())
        self.assertEqual(diff.exit_code, EXIT_PASS)
        self.assertEqual(diff.findings, [])

    def test_real_repo_config_integrity_full_and_diff_pass(self) -> None:
        full = run_config_integrity_gate(REPO_ROOT, ctx=self.ctx)
        self.assertEqual(full.decision, "PASS", full.to_markdown())
        self.assertEqual(full.exit_code, EXIT_PASS)
        self.assertEqual(full.findings, [])
        self.assertEqual([c.status for c in full.checks], ["PASS", "PASS", "PASS", "PASS"])

        diff = run_config_integrity_gate(REPO_ROOT, base="HEAD~5", head="HEAD", ctx=self.ctx)
        self.assertEqual(diff.decision, "PASS", diff.to_markdown())
        self.assertEqual(diff.exit_code, EXIT_PASS)
        self.assertEqual(diff.findings, [])


if __name__ == "__main__":
    unittest.main()
