"""Comprehensive end-to-end mock tests for the GitHub-Webhook -> T3-Code Release Pipeline.

Zero-network, 100% deterministic, pure Python 3.12 stdlib suite verifying:
  1. GitHub Actions webhook trigger script extracted verbatim from .github/workflows/release-pipeline-trigger.yml
     against a local ThreadingHTTPServer mock GitHub API + mock T3-Code HMAC-SHA256 receiver.
  2. Happy-path T3-Code release pipeline lifecycle (webhook -> export-trusted -> filter-prs -> reserve ->
     preflight -> run_gates --preset unified-pr -> release plan/bump-version -> heartbeat ->
     mark completed -> Step 4 queue drain).
  3. Escalation-worker merge-conflict resolution & safe abort fallback.
  4. Phase 1A-1 gate-first remediation (static/security failure skips test-impact, auto-fix passes both).
  5. Phase 1A-2 impacted test failure & auto-fix remediation.
  6. Multi-PR queue drain & single-PR lease isolation (maxConcurrentAudits: 1 / activeAudit).
  7. retry-pending redispatch over Release-Pipeline trailer + stale lease rejection +
     mocked Win64 Shipping release packaging (UBT lock retry, smart ZIP, .sha256, T-TOOL-06 notices, 0 .pdb).
"""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import http.server
import io
import json
import os
import re
import runpy
import shutil
import socketserver
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_ROOT = REPO_ROOT / "quality-gates"
RELEASE_PIPELINE_SCRIPTS = REPO_ROOT / ".agents" / "skills" / "release-pipeline" / "scripts"
WORKFLOW_YML = REPO_ROOT / ".github" / "workflows" / "release-pipeline-trigger.yml"

for _p in (str(GATES_ROOT), str(RELEASE_PIPELINE_SCRIPTS), str(REPO_ROOT / "tests")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import release_pipeline_docs as docs_mod  # noqa: E402
import release_pipeline_release as release_mod  # noqa: E402
import release_pipeline_state as state_mod  # noqa: E402
import run_gates  # noqa: E402
from gates.common import EXIT_FAIL, EXIT_PASS, extract_workflow_python_heredocs  # noqa: E402
from pipeline_git_fixture import use_native_git_on_windows  # noqa: E402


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


def _configure_fast_git(repo: Path) -> None:
    cfg = repo / ".git" / "config"
    existing = cfg.read_text(encoding="utf-8") if cfg.is_file() else ""
    cfg.write_text(
        existing
        + "\n[user]\n\tname = Murim E2E Bot\n\temail = e2e@example.com\n"
        + "[core]\n\tautocrlf = false\n[gc]\n\tauto = 0\n[commit]\n\tgpgsign = false\n",
        encoding="utf-8",
        newline="\n",
    )


def _write(path: Path, content: str | bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8", newline="\n")
    return path


def _run_state_cli(argv: List[str], stdin_text: Optional[str] = None) -> Dict[str, Any]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        if stdin_text is not None:
            with mock.patch.object(sys, "stdin", io.StringIO(stdin_text)):
                rc = state_mod.main(argv)
        else:
            rc = state_mod.main(argv)
    if rc != 0:
        raise AssertionError(f"release_pipeline_state {argv} exited with {rc}: {buf.getvalue()}")
    return json.loads(buf.getvalue())


def _run_docs_cli(argv: List[str]) -> Tuple[int, Dict[str, Any]]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = docs_mod.main(argv)
    return rc, json.loads(buf.getvalue())


def _run_release_cli(argv: List[str]) -> Dict[str, Any]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = release_mod.main(argv)
    if rc != 0:
        raise AssertionError(f"release_pipeline_release {argv} exited with {rc}: {buf.getvalue()}")
    return json.loads(buf.getvalue())


def _run_gates_cli(argv: List[str]) -> Tuple[int, Dict[str, Any]]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = run_gates.main(argv)
    return rc, json.loads(buf.getvalue())


def _extract_trigger_python_script() -> str:
    """Extract the exact embedded python3 heredoc script via the shared static-gate extractor."""
    yml_text = WORKFLOW_YML.read_text(encoding="utf-8")
    blocks, errors = extract_workflow_python_heredocs(yml_text, require_heredoc=True)
    if errors or len(blocks) != 1:
        raise AssertionError(f"Could not extract single python3 heredoc from {WORKFLOW_YML}: errors={errors}")
    return blocks[0][1]


def _canonical_ofl(header: str) -> str:
    return (
        f"{header}\n\n"
        "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007\n"
        "PREAMBLE\n"
        "PERMISSION & CONDITIONS\n"
        "1) Neither the Font Software nor any of its individual components,\n"
        "TERMINATION\n"
        'THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.\n'
    )


def _populate_synthetic_murim_repo(repo: Path, state_file: Path, build_lock: Path) -> None:
    """Build a compact synthetic UE5 repo passing all 8 static/data gates, test-impact, and release scripts."""
    _write(repo / "VERSION", "0.2.20\n")
    _write(repo / ".gitignore", "Intermediate/\nSaved/\nBinaries/\n__pycache__/\n.env.local\n")
    _write(repo / ".gitattributes", "*.png filter=lfs diff=lfs merge=lfs -text\n")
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
        )
        + "\n",
    )
    _write(
        repo / "Source" / "MurimCore" / "MurimCore.Build.cs",
        (
            "using UnrealBuildTool;\n"
            "public class MurimCore : ModuleRules\n"
            "{\n"
            "    public MurimCore(ReadOnlyTargetRules Target) : base(Target)\n"
            "    {\n"
            "        bWarningsAsErrors = true;\n"
            '        PublicDependencyModuleNames.AddRange(new string[] { "Core" });\n'
            "    }\n"
            "}\n"
        ),
    )
    _write(
        repo / "Source" / "MurimGame" / "MurimGame.Build.cs",
        (
            "using UnrealBuildTool;\n"
            "public class MurimGame : ModuleRules\n"
            "{\n"
            "    public MurimGame(ReadOnlyTargetRules Target) : base(Target)\n"
            "    {\n"
            "        bWarningsAsErrors = true;\n"
            '        PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "MurimCore" });\n'
            "    }\n"
            "}\n"
        ),
    )
    _write(
        repo / "Source" / "MurimCore" / "Public" / "CoreMath.h",
        "#pragma once\nint32 MurimAdd(int32 A, int32 B);\n",
    )
    _write(
        repo / "Source" / "MurimCore" / "Private" / "CoreMath.cpp",
        '#include "CoreMath.h"\n\nint32 MurimAdd(int32 A, int32 B)\n{\n    return A + B;\n}\n',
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
    body_ofl = _canonical_ofl("Source Sans 3\n© 2023 Adobe")
    disp_ofl = _canonical_ofl("Kaisei Tokumin Medium\nCopyright 2020 The Kaisei Project Authors")
    _write(repo / "Build" / "Notices" / "NOTICES.txt", f"FreeType\n\n{body_ofl}\n{disp_ofl}\n")
    _write(repo / "Build" / "Notices" / "ThirdPartyNotices" / "MurimBody-OFL-1.1.txt", body_ofl)
    _write(repo / "Build" / "Notices" / "ThirdPartyNotices" / "MurimDisplay-OFL-1.1.txt", disp_ofl)

    _write(repo / "docs" / "decisions.md", "# Architecture Decisions\n")
    _write(
        repo / "docs" / "tech-debt.md",
        "# Tech Debt & Audit Backlog\n\n## Unresolved Blockers\n\n## Advisory & Tech Debt\n",
    )
    _write(repo / "docs" / "README.md", "# Murim\n\nSee [Roadmap](scope.md).\n")
    _write(repo / "docs" / "scope.md", "# Roadmap\n\nBaseline build.\n")
    _write(repo / "docs" / "atlas" / "cities" / "shuangjin" / "README.md", "# Shuangjin\n\nBaseline city design.\n")
    _write(
        repo / "quality-gates" / "README.md",
        "# Quality Gates\n\n"
        + "\n".join(f"- `{g}`" for g in run_gates.AVAILABLE_GATES)
        + "\n",
    )

    # Routed city module + unit test (with optional canary file tracking when executed by test-impact)
    _write(
        repo / "tools" / "city" / "city_math.py",
        "def compute_lot_score(width: int, depth: int) -> int:\n    return width * depth\n",
    )
    _write(
        repo / "tools" / "city" / "test_district_design.py",
        (
            "import os\n"
            "import sys\n"
            "import unittest\n"
            "from pathlib import Path\n\n"
            "sys.path.insert(0, str(Path(__file__).resolve().parent))\n"
            "import city_math\n\n"
            "class TestCityMath(unittest.TestCase):\n"
            "    def test_lot_score(self) -> None:\n"
            "        canary = os.environ.get('TWOM_E2E_TEST_CANARY')\n"
            "        if canary:\n"
            "            Path(canary).write_text('EXECUTED', encoding='utf-8')\n"
            "        self.assertEqual(city_math.compute_lot_score(6, 7), 42)\n"
        ),
    )

    # Trusted scripts + skill mirrors + orchestrator.json
    skill_bytes = b"# Release Pipeline Skill\n\nCanonical release pipeline instructions.\n"
    _write(repo / ".agents" / "skills" / "release-pipeline" / "SKILL.md", skill_bytes)
    _write(repo / ".claude" / "skills" / "release-pipeline" / "SKILL.md", skill_bytes)
    _write(repo / ".agents" / "skills" / "orchestrator" / "roles" / "implementer.md", "# Implementer\n")
    _write(repo / ".agents" / "skills" / "release-pipeline" / "roles" / "escalation.md", "# Escalation\n")
    _write(repo / ".agents" / "skills" / "release-pipeline" / "roles" / "documentation.md", "# Documentation\n")

    scripts_dst = repo / ".agents" / "skills" / "release-pipeline" / "scripts"
    scripts_dst.mkdir(parents=True, exist_ok=True)
    for name in ("release_pipeline_state.py", "release_pipeline_docs.py", "release_pipeline_release.py"):
        shutil.copy2(RELEASE_PIPELINE_SCRIPTS / name, scripts_dst / name)

    qg_dst = repo / "quality-gates"
    qg_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(GATES_ROOT / "run_gates.py", qg_dst / "run_gates.py")
    shutil.copytree(
        GATES_ROOT / "gates",
        qg_dst / "gates",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo"),
    )

    cfg = {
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
                "rolePrompt": ".agents/skills/orchestrator/roles/implementer.md",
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
            "gates": [
                "repo-hygiene",
                "config-integrity",
                "security-privacy",
                "python-quality",
                "ue5-cpp-safety",
                "code-quality",
                "correctness-maintainability",
                "data-integrity",
            ],
            "gateRunner": {
                "parallel": True,
                "maxWorkers": 0,
                "failFastOnMergeConflict": True,
                "autoResolveMergeConflicts": True,
                "failFastBeforeCouncil": True,
                "maxGateRemediationRounds": 2,
                "runImpactedTestsAfterStaticPass": True,
            },
            "commitTrailer": "Release-Pipeline: release-pipeline",
            "techDebtFile": "docs/tech-debt.md",
            "release": {
                "enabled": True,
                "mergeOnPass": True,
                "mergeMethod": "merge",
                "buildAndReleaseOnGameChanges": True,
                "buildPathPrefixes": ["Source/", "Content/", "Config/", "Build/"],
                "buildExactPaths": ["VERSION", "TheWindsOfMurim.uproject"],
                "platform": "Win64",
                "clientConfig": "Shipping",
                "artifactPrefix": "TheWindsOfMurim",
                "tagPrefix": "v",
                "draft": False,
                "prerelease": False,
                "autoBumpPatch": True,
                "useWinMirror": False,
                "buildLockFile": str(build_lock),
            },
            "poller": {
                "providerInstanceId": "antigravity",
                "model": "gemini-helium",
                "options": {"thought_level": "low"},
                "targetBase": "main",
                "skipDrafts": True,
                "skipForks": True,
                "allowedAuthors": ["zunsxl"],
                "maxDispatchAttempts": 3,
                "maxConcurrentAudits": 1,
                "stateFile": str(state_file),
            },
        },
    }
    _write(repo / ".agents" / "orchestrator.json", json.dumps(cfg, indent=2) + "\n")


class _MockPipelineServer:
    """Zero-network local ThreadingHTTPServer simulating GitHub Commit API + T3-Code Webhook Receiver."""

    def __init__(self, webhook_secret: str) -> None:
        self.webhook_secret = webhook_secret
        self.commit_messages: Dict[str, str] = {}
        self.webhook_status_queue: List[int] = []
        self.github_requests: List[Dict[str, Any]] = []
        self.webhook_requests: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                with owner._lock:
                    owner.github_requests.append(
                        {
                            "path": self.path,
                            "authorization": self.headers.get("Authorization", ""),
                            "accept": self.headers.get("Accept", ""),
                        }
                    )
                prefix = "/repos/"
                if self.path.startswith(prefix) and "/commits/" in self.path:
                    sha = self.path.rsplit("/commits/", 1)[1]
                    with owner._lock:
                        msg = owner.commit_messages.get(sha)
                    if msg is None:
                        self.send_response(404)
                        self.end_headers()
                        return
                    body = json.dumps({"sha": sha, "commit": {"message": msg}}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(length)
                received_sig = self.headers.get("X-T3-Signature", "")
                expected_sig = "sha256=" + hmac.new(
                    owner.webhook_secret.encode("utf-8"),
                    raw_body,
                    hashlib.sha256,
                ).hexdigest()
                sig_valid = hmac.compare_digest(received_sig, expected_sig)
                try:
                    payload = json.loads(raw_body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    payload = None

                with owner._lock:
                    status = owner.webhook_status_queue.pop(0) if owner.webhook_status_queue else 200
                    owner.webhook_requests.append(
                        {
                            "path": self.path,
                            "contentType": self.headers.get("Content-Type", ""),
                            "signature": received_sig,
                            "signatureValid": sig_valid,
                            "rawBody": raw_body,
                            "payload": payload,
                            "statusReturned": status,
                        }
                    )
                resp_body = json.dumps({"ok": 200 <= status < 300}).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp_body)))
                self.end_headers()
                self.wfile.write(resp_body)

        class _ReusableTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
            daemon_threads = True
            allow_reuse_address = True

        self._server = _ReusableTCPServer(("127.0.0.1", 0), Handler)
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def webhook_url(self) -> str:
        return f"{self.base_url}/webhook"

    def reset_records(self) -> None:
        with self._lock:
            self.github_requests.clear()
            self.webhook_requests.clear()
            self.webhook_status_queue.clear()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5.0)


def _execute_workflow_trigger(
    script_path: Path,
    server: _MockPipelineServer,
    env_overrides: Dict[str, str],
) -> Tuple[int, str, List[float]]:
    """Run the real extracted release-pipeline-trigger.yml Python script against local _MockPipelineServer."""
    real_urlopen = urllib.request.urlopen
    sleep_calls: List[float] = []

    def redirected_urlopen(req: Any, *args: Any, **kwargs: Any) -> Any:
        url = req.full_url if isinstance(req, urllib.request.Request) else str(req)
        if url.startswith("https://api.github.com/"):
            local_url = server.base_url + url[len("https://api.github.com") :]
            headers = dict(req.header_items()) if isinstance(req, urllib.request.Request) else {}
            req = urllib.request.Request(local_url, headers=headers)
        elif not url.startswith(server.base_url):
            raise AssertionError(f"Unexpected external network call attempted: {url}")
        return real_urlopen(req, *args, **kwargs)

    buf = io.StringIO()
    exit_code = 0
    with mock.patch.dict(os.environ, env_overrides, clear=False):
        with mock.patch.object(urllib.request, "urlopen", side_effect=redirected_urlopen):
            with mock.patch.object(time, "sleep", side_effect=lambda s: sleep_calls.append(float(s))):
                with contextlib.redirect_stdout(buf):
                    try:
                        runpy.run_path(str(script_path), run_name="__main__")
                    except SystemExit as exc:
                        exit_code = int(exc.code) if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    return exit_code, buf.getvalue(), sleep_calls


class TestUnifiedPipelineE2E(unittest.TestCase):
    """Comprehensive E2E mock test suite for the GitHub-Webhook -> T3-Code Release Pipeline."""

    _cls_tmp: tempfile.TemporaryDirectory[str]
    _trigger_script: Path
    _tpl_bare: Path
    _tpl_work: Path

    @classmethod
    def setUpClass(cls) -> None:
        use_native_git_on_windows(cls)
        cls._cls_tmp = tempfile.TemporaryDirectory()
        tpl_root = Path(cls._cls_tmp.name)

        cls._trigger_script = _write(tpl_root / "release_pipeline_trigger_extracted.py", _extract_trigger_python_script())

        # Build ONE clean synthetic Murim origin.git + worktree template copied cleanly per test (<15ms)
        cls._tpl_bare = tpl_root / "origin.git"
        cls._tpl_work = tpl_root / "work"
        cls._tpl_work.mkdir()
        _git(tpl_root, "init", "-q", "--bare", "-b", "main", str(cls._tpl_bare))
        _git(cls._tpl_work, "init", "-q", "-b", "main")
        _configure_fast_git(cls._tpl_work)
        _git(cls._tpl_work, "remote", "add", "origin", str(cls._tpl_bare))
        _populate_synthetic_murim_repo(
            cls._tpl_work,
            state_file=tpl_root / "placeholder-state.json",
            build_lock=tpl_root / "placeholder-build.lock",
        )
        _git(cls._tpl_work, "add", ".")
        _git(cls._tpl_work, "commit", "-q", "-m", "chore: initial synthetic Murim repo")
        _git(cls._tpl_work, "push", "-q", "-u", "origin", "main")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._cls_tmp.cleanup()

    def _write_isolated_config(self, root: Path) -> Tuple[Path, Path]:
        """Write an isolated orchestrator.json in root (outside git worktree) with per-test state/lock paths."""
        state_path = root / "audit-state.json"
        lock_path = root / "win64-build.lock"
        cfg = json.loads((self._tpl_work / ".agents" / "orchestrator.json").read_text(encoding="utf-8"))
        cfg["audit"]["poller"]["stateFile"] = str(state_path)
        cfg["audit"]["poller"]["retryCooldownSeconds"] = 120
        cfg["audit"]["release"]["buildLockFile"] = str(lock_path)
        cfg_path = _write(root / "orchestrator.json", json.dumps(cfg, indent=2) + "\n")
        return state_path, cfg_path

    def _clone_workspace(self, root: Path) -> Tuple[Path, Path, Path, Path]:
        """Return isolated (work_repo, bare_origin, state_path, config_path) copied from class template."""
        bare = root / "origin.git"
        work = root / "work"
        shutil.copytree(self._tpl_bare, bare)
        shutil.copytree(self._tpl_work, work)
        git_cfg = work / ".git" / "config"
        raw_cfg = git_cfg.read_text(encoding="utf-8")
        new_url = str(bare).replace("\\", "/")
        raw_cfg, count = re.subn(r"(?m)^(\s*url\s*=\s*).*$", lambda m: m.group(1) + new_url, raw_cfg)
        self.assertEqual(count, 1)
        git_cfg.write_text(raw_cfg, encoding="utf-8", newline="\n")

        state_path, cfg_path = self._write_isolated_config(root)
        return work, bare, state_path, cfg_path

    # -----------------------------------------------------------------------
    # Scenario 1: GitHub Actions Webhook Trigger E2E (Real YAML Python script)
    # -----------------------------------------------------------------------

    def test_scenario_1_github_actions_webhook_trigger_e2e(self) -> None:
        # 1.0 Verify workflow trigger uses metadata-only pull_request (allowed by default on public repos)
        # with ZERO checkout and preserves draft + same-repo guards.
        wf_text = WORKFLOW_YML.read_text(encoding="utf-8")
        self.assertIn("pull_request:", wf_text)
        self.assertNotIn("actions/checkout", wf_text)
        self.assertIn("github.event.pull_request.draft == false", wf_text)
        self.assertIn("github.event.pull_request.head.repo.full_name == github.repository", wf_text)
        self.assertIn("  workflow_dispatch:\n", wf_text)
        self.assertIn("github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main'", wf_text)
        for queue_default in (
            "group: t3-release-pipeline-trigger-${{ github.event.pull_request.number || github.ref }}",
            "PR_NUMBER: ${{ github.event.pull_request.number || 0 }}",
            "PR_ACTION: ${{ github.event.action || 'synchronize' }}",
            "BASE_BRANCH: ${{ github.event.pull_request.base.ref || 'main' }}",
        ):
            self.assertIn(queue_default, wf_text)

        secret = "test-webhook-signing-secret-e2e"
        sha_user = "a" * 40
        sha_audit = "b" * 40
        server = _MockPipelineServer(secret)
        server.commit_messages[sha_user] = "feat(city): refine canal quay layout\n"
        server.commit_messages[sha_audit] = "fix(pr-audit): resolve round 1 findings\n\nAudit-Pipeline: pr-audit\n"

        try:
            with tempfile.TemporaryDirectory() as td:
                tmp = Path(td)
                base_env = {
                    "GITHUB_TOKEN": "mock-gh-token-value",
                    "T3_WEBHOOK_URL": server.webhook_url,
                    "T3_WEBHOOK_SECRET": secret,
                    "REPO_FULL": "zunsxl/the-winds-of-murim",
                    "PR_NUMBER": "101",
                    "PR_ACTION": "synchronize",
                    "HEAD_SHA": sha_user,
                    "HEAD_BRANCH": "feat/shuangjin-quay",
                    "BASE_BRANCH": "main",
                    "DELIVERY_ID": "998877-1",
                }

                # 1a. Valid PR open/synchronize dispatches exact HMAC-SHA256 signed payload & writes summary
                summary_ok = tmp / "summary_ok.md"
                rc, _out, sleeps = _execute_workflow_trigger(
                    self._trigger_script,
                    server,
                    {**base_env, "GITHUB_STEP_SUMMARY": str(summary_ok)},
                )
                self.assertEqual(rc, 0)
                self.assertEqual(sleeps, [])
                self.assertEqual(len(server.github_requests), 1)
                self.assertEqual(
                    server.github_requests[0]["path"],
                    f"/repos/zunsxl/the-winds-of-murim/commits/{sha_user}",
                )
                self.assertEqual(server.github_requests[0]["authorization"], "Bearer mock-gh-token-value")
                self.assertEqual(len(server.webhook_requests), 1)
                req = server.webhook_requests[0]
                self.assertTrue(req["signature"].startswith("sha256="))
                self.assertTrue(req["signatureValid"], "HMAC-SHA256 signature verification failed")
                self.assertEqual(req["contentType"], "application/json")
                self.assertEqual(
                    req["payload"],
                    {
                        "repository": "zunsxl/the-winds-of-murim",
                        "prNumber": 101,
                        "action": "synchronize",
                        "headSha": sha_user,
                        "headBranch": "feat/shuangjin-quay",
                        "baseBranch": "main",
                        "deliveryId": "998877-1",
                    },
                )
                summary_text = summary_ok.read_text(encoding="utf-8")
                self.assertIn("DISPATCHED (HTTP 200)", summary_text)
                self.assertIn("#101", summary_text)
                self.assertIn(sha_user[:12], summary_text)

                # 1b. Anti-loop: PR head commit carrying Release-Pipeline (or legacy Audit-Pipeline) skips cleanly
                server.reset_records()
                summary_loop = tmp / "summary_loop.md"
                rc_loop, _out, _sleeps = _execute_workflow_trigger(
                    self._trigger_script,
                    server,
                    {**base_env, "HEAD_SHA": sha_audit, "GITHUB_STEP_SUMMARY": str(summary_loop)},
                )
                self.assertEqual(rc_loop, 0)
                self.assertEqual(len(server.webhook_requests), 0)
                self.assertIn("SKIPPED (Pipeline Commit)", summary_loop.read_text(encoding="utf-8"))

                # 1b-2. A queue check from main names no PR, skips the commit lookup and still sends a signed wakeup
                server.reset_records()
                summary_queue = tmp / "summary_queue.md"
                queue_env = {"PR_NUMBER": "0", "HEAD_SHA": "", "HEAD_BRANCH": "", "GITHUB_STEP_SUMMARY": str(summary_queue)}
                rc_queue, _out, _sleeps = _execute_workflow_trigger(self._trigger_script, server, {**base_env, **queue_env})
                self.assertEqual(rc_queue, 0)
                self.assertEqual(server.github_requests, [])
                self.assertEqual(len(server.webhook_requests), 1)
                self.assertTrue(server.webhook_requests[0]["signatureValid"])
                self.assertEqual(
                    server.webhook_requests[0]["payload"],
                    {
                        "repository": "zunsxl/the-winds-of-murim",
                        "prNumber": 0,
                        "action": "synchronize",
                        "headSha": "",
                        "headBranch": "",
                        "baseBranch": "main",
                        "deliveryId": "998877-1",
                    },
                )
                self.assertIn("Queue check", summary_queue.read_text(encoding="utf-8"))

                # 1c. Missing T3_WEBHOOK_URL or T3_WEBHOOK_SECRET fails closed (exit 1, 0 POSTs)
                for missing_key in ("T3_WEBHOOK_URL", "T3_WEBHOOK_SECRET"):
                    server.reset_records()
                    summary_miss = tmp / f"summary_miss_{missing_key}.md"
                    rc_miss, _out, _sleeps = _execute_workflow_trigger(
                        self._trigger_script,
                        server,
                        {**base_env, missing_key: "", "GITHUB_STEP_SUMMARY": str(summary_miss)},
                    )
                    self.assertEqual(rc_miss, 1, f"Expected exit 1 when {missing_key} is empty")
                    self.assertEqual(len(server.webhook_requests), 0)
                    self.assertIn("MISSING SECRETS", summary_miss.read_text(encoding="utf-8"))

                # 1d. Transient HTTP 503 retries and succeeds on attempt 2
                server.reset_records()
                server.webhook_status_queue = [503, 200]
                summary_retry = tmp / "summary_retry.md"
                rc_retry, _out, retry_sleeps = _execute_workflow_trigger(
                    self._trigger_script,
                    server,
                    {**base_env, "GITHUB_STEP_SUMMARY": str(summary_retry)},
                )
                self.assertEqual(rc_retry, 0)
                self.assertEqual(len(server.webhook_requests), 2)
                self.assertEqual([r["statusReturned"] for r in server.webhook_requests], [503, 200])
                self.assertTrue(all(r["signatureValid"] for r in server.webhook_requests))
                self.assertEqual(retry_sleeps, [2.0])
                self.assertIn("DISPATCHED (HTTP 200)", summary_retry.read_text(encoding="utf-8"))

                # 1e. HTTP 401 fails fast without retrying
                server.reset_records()
                server.webhook_status_queue = [401, 200]
                summary_401 = tmp / "summary_401.md"
                rc_401, _out, sleeps_401 = _execute_workflow_trigger(
                    self._trigger_script,
                    server,
                    {**base_env, "GITHUB_STEP_SUMMARY": str(summary_401)},
                )
                self.assertEqual(rc_401, 1)
                self.assertEqual(len(server.webhook_requests), 1)
                self.assertEqual(sleeps_401, [])
                sum_401 = summary_401.read_text(encoding="utf-8")
                self.assertIn("DISPATCH FAILED", sum_401)
                self.assertIn("HTTP 401", sum_401)

                # 1f. Docs commit mentioning Audit-Pipeline: pr-audit in body (not final trailer paragraph) MUST dispatch
                sha_doc_body = "c" * 40
                server.commit_messages[sha_doc_body] = (
                    "docs: document audit loop guard\n\n"
                    "Audit-Pipeline: pr-audit\n\n"
                    "Co-authored-by: Maintainer <dev@example.com>\n"
                )
                server.reset_records()
                summary_body = tmp / "summary_body_mention.md"
                rc_body, _out, _sleeps = _execute_workflow_trigger(
                    self._trigger_script,
                    server,
                    {**base_env, "HEAD_SHA": sha_doc_body, "GITHUB_STEP_SUMMARY": str(summary_body)},
                )
                self.assertEqual(rc_body, 0)
                self.assertEqual(len(server.webhook_requests), 1, "Non-trailer body mention must NOT skip webhook")
                self.assertIn("DISPATCHED (HTTP 200)", summary_body.read_text(encoding="utf-8"))

                # 1g. Case-insensitive final trailer paragraph MUST skip webhook (both Release-Pipeline and legacy Audit-Pipeline)
                for idx_t, (sha_t, msg_t) in enumerate(
                    (
                        ("d" * 40, "chore: release pipeline update\n\nrelease-pipeline: release-pipeline\n"),
                        ("e" * 40, "chore: legacy audit update\n\naudit-pipeline: pr-audit\n"),
                    )
                ):
                    server.commit_messages[sha_t] = msg_t
                    server.reset_records()
                    summary_lower = tmp / f"summary_lower_trailer_{idx_t}.md"
                    rc_lower, _out, _sleeps = _execute_workflow_trigger(
                        self._trigger_script,
                        server,
                        {**base_env, "HEAD_SHA": sha_t, "GITHUB_STEP_SUMMARY": str(summary_lower)},
                    )
                    self.assertEqual(rc_lower, 0)
                    self.assertEqual(len(server.webhook_requests), 0)
                    self.assertIn("SKIPPED (Pipeline Commit)", summary_lower.read_text(encoding="utf-8"))

                # 1h. Transient http.client.RemoteDisconnected in precheck fails open & in POST retries cleanly
                import http.client

                server.reset_records()
                summary_disc = tmp / "summary_remote_disconnected.md"
                real_urlopen = urllib.request.urlopen
                post_attempts = 0

                def flaky_urlopen(req: Any, *args: Any, **kwargs: Any) -> Any:
                    nonlocal post_attempts
                    url = req.full_url if isinstance(req, urllib.request.Request) else str(req)
                    if url.startswith("https://api.github.com/"):
                        raise http.client.RemoteDisconnected("simulated github api disconnect")
                    post_attempts += 1
                    if post_attempts == 1:
                        raise http.client.RemoteDisconnected("simulated webhook drop on attempt 1")
                    return real_urlopen(req, *args, **kwargs)

                sleep_calls_disc: List[float] = []
                buf_disc = io.StringIO()
                rc_disc = 0
                with (
                    mock.patch.dict(
                        os.environ,
                        {**base_env, "GITHUB_STEP_SUMMARY": str(summary_disc)},
                        clear=False,
                    ),
                    mock.patch.object(urllib.request, "urlopen", side_effect=flaky_urlopen),
                    mock.patch.object(time, "sleep", side_effect=lambda s: sleep_calls_disc.append(float(s))),
                    contextlib.redirect_stdout(buf_disc),
                ):
                    try:
                        runpy.run_path(str(self._trigger_script), run_name="__main__")
                    except SystemExit as exc:
                        rc_disc = int(exc.code) if isinstance(exc.code, int) else (0 if exc.code is None else 1)

                self.assertEqual(rc_disc, 0, buf_disc.getvalue())
                self.assertEqual(post_attempts, 2)
                self.assertEqual(len(server.webhook_requests), 1)
                self.assertEqual(sleep_calls_disc, [2.0])
                self.assertIn("DISPATCHED (HTTP 200)", summary_disc.read_text(encoding="utf-8"))
        finally:
            server.close()

    # -----------------------------------------------------------------------
    # Scenario 2: Happy-Path Unified T3-Code PR Lifecycle E2E
    # -----------------------------------------------------------------------

    def test_scenario_2_happy_path_unified_pr_lifecycle_e2e(self) -> None:
        secret = "happy-path-e2e-webhook-secret"
        server = _MockPipelineServer(secret)
        try:
            with tempfile.TemporaryDirectory() as td:
                root = Path(td)
                work, _bare, state_path, cfg_path = self._clone_workspace(root)
                _git(work, "tag", "v0.2.20")

                # Create a clean PR branch modifying C++ (triggers release plan) + city Python (routes test-impact)
                _git(work, "checkout", "-q", "-b", "feat/happy-unified")
                _write(
                    work / "Source" / "MurimCore" / "Private" / "CoreMath.cpp",
                    '#include "CoreMath.h"\n\nint32 MurimAdd(int32 A, int32 B)\n{\n    return A + B + 0;\n}\n',
                )
                _write(
                    work / "tools" / "city" / "city_math.py",
                    "def compute_lot_score(width: int, depth: int) -> int:\n    return int(width) * int(depth)\n",
                )
                _git(work, "add", "Source/MurimCore/Private/CoreMath.cpp", "tools/city/city_math.py")
                _git(work, "commit", "-q", "-m", "feat: clean math and city score update")
                _git(work, "push", "-q", "-u", "origin", "feat/happy-unified")
                pr_sha = _git(work, "rev-parse", "HEAD")

                # 2a. Webhook wakeup via real extracted workflow trigger
                server.commit_messages[pr_sha] = "feat: clean math and city score update\n"
                summary_file = root / "summary_happy.md"
                rc_hook, _out, _sleeps = _execute_workflow_trigger(
                    self._trigger_script,
                    server,
                    {
                        "GITHUB_TOKEN": "mock-gh-token-happy",
                        "T3_WEBHOOK_URL": server.webhook_url,
                        "T3_WEBHOOK_SECRET": secret,
                        "REPO_FULL": "zunsxl/the-winds-of-murim",
                        "PR_NUMBER": "102",
                        "PR_ACTION": "opened",
                        "HEAD_SHA": pr_sha,
                        "HEAD_BRANCH": "feat/happy-unified",
                        "BASE_BRANCH": "main",
                        "DELIVERY_ID": "10200-1",
                        "GITHUB_STEP_SUMMARY": str(summary_file),
                    },
                )
                self.assertEqual(rc_hook, 0)
                self.assertEqual(len(server.webhook_requests), 1)
                self.assertTrue(server.webhook_requests[0]["signatureValid"])
                self.assertEqual(server.webhook_requests[0]["payload"]["headSha"], pr_sha)

                # 2b. export-trusted from origin/main -> 0 .pyc files after script execution + cacheHit=True on repeat
                trusted_dest = root / "trusted-snapshot"
                exp1 = _run_state_cli(
                    ["export-trusted", "--repo", str(work), "--ref", "origin/main", "--dest", str(trusted_dest)]
                )
                self.assertFalse(exp1["cacheHit"])
                trusted_root = Path(exp1["trustedRoot"])

                clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}
                proc_list = subprocess.run(
                    [sys.executable, exp1["gatesScript"], "--list"],
                    env=clean_env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    check=False,
                )
                self.assertEqual(proc_list.returncode, 0, msg=proc_list.stderr or proc_list.stdout)
                pyc_files = [
                    p
                    for p in trusted_root.rglob("*")
                    if p.name == "__pycache__" or p.suffix.lower() in (".pyc", ".pyo")
                ]
                self.assertEqual(pyc_files, [], f"Unexpected bytecode in trustedRoot: {pyc_files}")

                exp2 = _run_state_cli(
                    ["export-trusted", "--repo", str(work), "--ref", "origin/main", "--dest", str(trusted_dest)]
                )
                self.assertTrue(exp2["cacheHit"])
                self.assertEqual(exp2["trustedSha"], exp1["trustedSha"])

                # 2c. filter-prs -> reserve -> preflight
                queued_sha = "9" * 40
                open_prs = [
                    {
                        "number": 102,
                        "title": "Happy unified PR",
                        "url": "https://github.com/zunsxl/the-winds-of-murim/pull/102",
                        "headRefName": "feat/happy-unified",
                        "headRefOid": pr_sha,
                        "baseRefName": "main",
                        "createdAt": "2026-12-25T10:00:00Z",
                        "isDraft": False,
                        "isCrossRepository": False,
                        "author": {"login": "zunsxl"},
                        "commitMessage": "feat: clean math and city score update",
                    },
                    {
                        "number": 103,
                        "title": "Next queued PR for Step 4 drain",
                        "url": "https://github.com/zunsxl/the-winds-of-murim/pull/103",
                        "headRefName": "feat/queued-next",
                        "headRefOid": queued_sha,
                        "baseRefName": "main",
                        "createdAt": "2026-12-25T10:05:00Z",
                        "isDraft": False,
                        "isCrossRepository": False,
                        "author": {"login": "zunsxl"},
                        "commitMessage": "feat: queued change",
                    },
                ]
                f_init = _run_state_cli(
                    ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", "-"],
                    stdin_text=json.dumps(open_prs),
                )
                self.assertEqual([d["number"] for d in f_init["dispatch"]], [102])
                self.assertEqual(f_init["queuedCount"], 1)

                res = _run_state_cli(
                    ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "102", "--sha", pr_sha]
                )
                self.assertTrue(res["reserved"])
                self.assertEqual(res["attempt"], 1)
                lease_tok = res["leaseToken"]

                preflight = _run_state_cli(
                    [
                        "preflight",
                        "--repo",
                        str(work),
                        "--base",
                        "main",
                        "--head-branch",
                        "feat/happy-unified",
                        "--expected-sha",
                        pr_sha,
                    ]
                )
                self.assertEqual(preflight["status"], "ok")
                self.assertTrue(preflight["mergeable"])
                self.assertTrue(preflight["workingTreeClean"])
                self.assertTrue(preflight["localMatchesExpected"])
                self.assertEqual(preflight["changedFileCount"], 2)
                self.assertEqual(preflight["categories"]["cpp"], 1)
                self.assertEqual(preflight["categories"]["python"], 1)

                # 2d. Single-process unified-pr 2-phase execution: Phase 1A-1 (8 static/data) + Phase 1A-2 (test-impact)
                gate_cache = root / "gate-cache"
                canary_file = root / "happy_canary.txt"
                gate_argv = [
                    "--preset",
                    "unified-pr",
                    "--repo",
                    str(work),
                    "--base",
                    "origin/main",
                    "--head",
                    "HEAD",
                    "--jobs",
                    "auto",
                    "--cache-dir",
                    str(gate_cache),
                    "--format",
                    "json",
                ]
                with mock.patch.dict(os.environ, {"TWOM_E2E_TEST_CANARY": str(canary_file)}, clear=False):
                    rc_g1, payload_g1 = _run_gates_cli(gate_argv)
                self.assertEqual(rc_g1, EXIT_PASS, payload_g1)
                self.assertEqual(payload_g1["overall_decision"], "PASS")
                self.assertEqual(payload_g1["preset"], "unified-pr")
                self.assertTrue(payload_g1["two_phase"])
                self.assertEqual(payload_g1["skipped_gates"], [])
                self.assertEqual(len(payload_g1["gates"]), 9)
                self.assertEqual(payload_g1["gates"][-1]["gate"], "Test Impact")
                self.assertTrue(all(g["decision"] == "PASS" for g in payload_g1["gates"]))
                self.assertFalse(payload_g1["gates"][-1]["cache_hit"])
                self.assertTrue(canary_file.is_file(), "Phase 1A-2 test-impact did not execute routed test suite")

                # Warm cache repeat: Phase 1A-1 hits cache, Phase 1A-2 test-impact NEVER caches
                rc_g2, payload_g2 = _run_gates_cli(gate_argv)
                self.assertEqual(rc_g2, EXIT_PASS)
                self.assertTrue(all(g["cache_hit"] is True for g in payload_g2["gates"][:8]))
                self.assertFalse(payload_g2["gates"][-1]["cache_hit"])

                # 2e. release_pipeline_release.py plan + bump-version -> heartbeat -> mark completed -> Step 4 queue drain
                plan = _run_release_cli(
                    [
                        "plan",
                        "--config",
                        str(cfg_path),
                        "--repo",
                        str(work),
                        "--base",
                        "origin/main",
                        "--head",
                        "HEAD",
                        "--skip-remote-check",
                    ]
                )
                self.assertTrue(plan["shouldMerge"])
                self.assertTrue(plan["shouldBuildRelease"])
                self.assertTrue(plan["needsVersionBump"])
                self.assertEqual(plan["targetVersion"], "0.2.21")
                self.assertEqual(plan["matchedPaths"], ["Source/MurimCore/Private/CoreMath.cpp"])

                bump = _run_release_cli(["bump-version", "--repo", str(work), "--version", plan["targetVersion"]])
                self.assertEqual(sorted(bump["modifiedFiles"]), ["Config/DefaultGame.ini", "VERSION"])

                hb = _run_state_cli(
                    [
                        "heartbeat",
                        "--config",
                        str(cfg_path),
                        "--state",
                        str(state_path),
                        "--pr",
                        "102",
                        "--lease-token",
                        lease_tok,
                    ]
                )
                self.assertTrue(hb["refreshed"])

                done = _run_state_cli(
                    [
                        "mark",
                        "--config",
                        str(cfg_path),
                        "--state",
                        str(state_path),
                        "--pr",
                        "102",
                        "--sha",
                        pr_sha,
                        "--status",
                        "completed",
                        "--lease-token",
                        lease_tok,
                    ]
                )
                self.assertTrue(done["recorded"])
                self.assertTrue(done["leaseReleased"])

                # Step 4 queue drain immediately dispatches queued PR #103
                f_drain = _run_state_cli(
                    ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", "-"],
                    stdin_text=json.dumps(open_prs),
                )
                self.assertIsNone(f_drain["activeAudit"])
                self.assertEqual([d["number"] for d in f_drain["dispatch"]], [103])
        finally:
            server.close()

    # -----------------------------------------------------------------------
    # Scenario 3: Escalation-Worker Merge-Conflict Resolution & Safe Abort Fallback E2E
    # -----------------------------------------------------------------------

    def test_scenario_3_merge_conflict_fail_fast_e2e(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, _bare, state_path, cfg_path = self._clone_workspace(root)

            # Create PR branch editing CoreMath.cpp
            _git(work, "checkout", "-q", "-b", "feat/conflict-math")
            _write(
                work / "Source" / "MurimCore" / "Private" / "CoreMath.cpp",
                '#include "CoreMath.h"\n\nint32 MurimAdd(int32 A, int32 B)\n{\n    return A + B + 10;\n}\n',
            )
            _git(work, "commit", "-q", "-am", "feat: pr math change")
            pr_sha = _git(work, "rev-parse", "HEAD")

            # Advance main on the same line to induce a real 3-way merge conflict
            _git(work, "checkout", "-q", "main")
            _write(
                work / "Source" / "MurimCore" / "Private" / "CoreMath.cpp",
                '#include "CoreMath.h"\n\nint32 MurimAdd(int32 A, int32 B)\n{\n    return A + B + 99;\n}\n',
            )
            _git(work, "commit", "-q", "-am", "feat: main conflicting math change")
            base_sha = _git(work, "rev-parse", "HEAD")
            _git(work, "push", "-q", "origin", "main", "feat/conflict-math")
            _git(work, "checkout", "-q", "feat/conflict-math")

            res = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "103", "--sha", pr_sha]
            )
            self.assertTrue(res["reserved"])
            lease_tok = res["leaseToken"]

            preflight = _run_state_cli(
                [
                    "preflight",
                    "--repo",
                    str(work),
                    "--base",
                    "main",
                    "--head-branch",
                    "feat/conflict-math",
                    "--expected-sha",
                    pr_sha,
                ]
            )
            self.assertEqual(preflight["status"], "merge_conflict")
            self.assertFalse(preflight["mergeable"])
            self.assertEqual(preflight["conflictingFiles"], ["Source/MurimCore/Private/CoreMath.cpp"])

            # 3A. Start real 3-way merge (--no-commit --no-ff) with hooks disabled; verify unmerged conflict state
            empty_hooks = root / "empty-hooks"
            empty_hooks.mkdir()
            merge_proc = subprocess.run(
                ["git", "-c", f"core.hooksPath={empty_hooks}", "merge", "--no-commit", "--no-ff", base_sha],
                cwd=str(work),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(merge_proc.returncode, 0)
            self.assertEqual(
                _git(work, "diff", "--name-only", "--diff-filter=U").splitlines(),
                ["Source/MurimCore/Private/CoreMath.cpp"],
            )

            # Verify safe abort fallback when conflict markers remain unresolved: remote stays untouched at pr_sha
            self.assertIn(
                "<<<<<<<", (work / "Source" / "MurimCore" / "Private" / "CoreMath.cpp").read_text(encoding="utf-8")
            )
            _git(work, "merge", "--abort")
            _git(work, "reset", "--hard", pr_sha)
            self.assertEqual(_git(work, "rev-parse", "HEAD"), pr_sha)
            self.assertEqual(_git(work, "rev-parse", "refs/remotes/origin/feat/conflict-math"), pr_sha)

            # 3B. Escalation-Worker automatic resolution: merge --no-commit --no-ff -> resolve cleanly ->
            # verify pre-push security-privacy + repo-hygiene PASS -> WAL heartbeat -> fast-forward push ->
            # mark audit-commit -> post-resolution preflight == ok & unified-pr == PASS
            merge_proc2 = subprocess.run(
                ["git", "-c", f"core.hooksPath={empty_hooks}", "merge", "--no-commit", "--no-ff", base_sha],
                cwd=str(work),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(merge_proc2.returncode, 0)
            _write(
                work / "Source" / "MurimCore" / "Private" / "CoreMath.cpp",
                '#include "CoreMath.h"\n\nint32 MurimAdd(int32 A, int32 B)\n{\n    return A + B + 109;\n}\n',
            )
            _git(work, "add", "--", "Source/MurimCore/Private/CoreMath.cpp")
            self.assertEqual(_git(work, "ls-files", "-u"), "")
            _git(
                work,
                "-c",
                f"core.hooksPath={empty_hooks}",
                "commit",
                "-q",
                "-m",
                "chore(pr-audit-escalation): merge origin/main and resolve conflicts",
                "-m",
                "Audit-Pipeline: pr-audit",
            )
            resolved_sha = _git(work, "rev-parse", "HEAD")

            # Mandatory pre-push security-privacy & repo-hygiene gates on resolved merge commit
            for gate_name in ("security-privacy", "repo-hygiene"):
                rc_pre, data_pre = _run_gates_cli(
                    [gate_name, "--repo", str(work), "--base", base_sha, "--head", resolved_sha, "--format", "json"]
                )
                self.assertEqual(rc_pre, 0, f"Pre-push {gate_name} failed after conflict resolution: {data_pre}")

            # Record write-ahead pending-push-sha, push strictly fast-forward (no --force), mark audit-commit
            hb_res = _run_state_cli(
                [
                    "heartbeat",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "103",
                    "--lease-token",
                    lease_tok,
                    "--pending-push-sha",
                    resolved_sha,
                ]
            )
            self.assertTrue(hb_res["refreshed"])
            _git(work, "push", "-q", "origin", "HEAD:refs/heads/feat/conflict-math")
            m_audit = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "103",
                    "--sha",
                    resolved_sha,
                    "--status",
                    "audit-commit",
                    "--lease-token",
                    lease_tok,
                ]
            )
            self.assertTrue(m_audit["recorded"])
            self.assertFalse(m_audit["staleLeaseRejected"])

            # Post-resolution preflight is clean & mergeable, and full unified-pr passes on the resolved branch!
            pf_after = _run_state_cli(
                [
                    "preflight",
                    "--repo",
                    str(work),
                    "--base",
                    "main",
                    "--head-branch",
                    "feat/conflict-math",
                    "--expected-sha",
                    resolved_sha,
                ]
            )
            self.assertEqual(pf_after["status"], "ok")
            self.assertTrue(pf_after["mergeable"])
            self.assertEqual(pf_after["conflictingFiles"], [])

            rc_full, data_full = _run_gates_cli(
                [
                    "--preset",
                    "unified-pr",
                    "--repo",
                    str(work),
                    "--base",
                    base_sha,
                    "--head",
                    resolved_sha,
                    "--jobs",
                    "2",
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc_full, 0, f"Post-resolution unified-pr failed: {data_full}")
            self.assertEqual(data_full["overall_decision"], "PASS")

            done = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "103",
                    "--sha",
                    resolved_sha,
                    "--status",
                    "completed",
                    "--lease-token",
                    lease_tok,
                ]
            )
            self.assertTrue(done["recorded"])
            self.assertTrue(done["leaseReleased"])

    # -----------------------------------------------------------------------
    # Scenario 4: Phase 1A-1 Gate-First Remediation E2E
    # -----------------------------------------------------------------------

    def test_scenario_4_phase1a1_gate_first_remediation_e2e(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, _bare, state_path, cfg_path = self._clone_workspace(root)

            _git(work, "checkout", "-q", "-b", "feat/static-defect")
            # Inject deterministic Phase 1A-1 defects: unsafe eval() + VERSION drift vs DefaultGame.ini
            _write(
                work / "tools" / "city" / "city_math.py",
                "def compute_lot_score(width: int, depth: int) -> int:\n    return eval(f'{width} * {depth}')\n",
            )
            _write(work / "VERSION", "0.2.99\n")
            _git(work, "add", "tools/city/city_math.py", "VERSION")
            _git(work, "commit", "-q", "-m", "feat: introduce static defects")
            _git(work, "push", "-q", "-u", "origin", "feat/static-defect")
            bad_sha = _git(work, "rev-parse", "HEAD")

            res = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "104", "--sha", bad_sha]
            )
            lease_tok = res["leaseToken"]

            # Phase 1A-1 MUST fail and short-circuit BEFORE Phase 1A-2 test-impact runs untrusted code!
            canary_file = root / "phase1a1_canary.txt"
            gate_argv = [
                "--preset",
                "unified-pr",
                "--repo",
                str(work),
                "--base",
                "origin/main",
                "--head",
                "HEAD",
                "--jobs",
                "auto",
                "--format",
                "json",
            ]
            with mock.patch.dict(os.environ, {"TWOM_E2E_TEST_CANARY": str(canary_file)}, clear=False):
                rc_bad, payload_bad = _run_gates_cli(gate_argv)

            self.assertEqual(rc_bad, EXIT_FAIL)
            self.assertEqual(payload_bad["overall_decision"], "FAIL")
            self.assertEqual(payload_bad["preset"], "unified-pr")
            self.assertTrue(payload_bad["two_phase"])
            self.assertIn("test-impact", payload_bad["skipped_gates"])
            self.assertEqual(len(payload_bad["gates"]), 8)
            self.assertFalse(canary_file.exists(), "Untrusted test-impact MUST NOT execute after Phase 1A-1 failure")
            by_gate = {g["gate"]: g["decision"] for g in payload_bad["gates"]}
            self.assertEqual(by_gate["Config Integrity"], "FAIL")
            self.assertEqual(by_gate["Security & Privacy"], "FAIL")
            self.assertEqual(by_gate["Python Quality & Static Safety"], "FAIL")

            # Remediation commit fixes both defects while retaining a valid city_math.py diff
            # so Phase 1A-2 test-impact routes and executes test_district_design.py!
            _write(
                work / "tools" / "city" / "city_math.py",
                "def compute_lot_score(width: int, depth: int) -> int:\n    return int(width) * int(depth)\n",
            )
            _write(work / "VERSION", "0.2.20\n")
            _git(work, "add", "tools/city/city_math.py", "VERSION")
            _git(work, "commit", "-q", "-m", "fix(pr-audit): remove eval and restore VERSION parity", "-m", "Audit-Pipeline: pr-audit")

            rc_sec, payload_sec = _run_gates_cli(
                [
                    "security-privacy",
                    "--repo",
                    str(work),
                    "--base",
                    "origin/main",
                    "--head",
                    "HEAD",
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc_sec, EXIT_PASS, payload_sec)
            self.assertEqual(payload_sec["overall_decision"], "PASS")

            _git(work, "push", "-q", "origin", "HEAD:refs/heads/feat/static-defect")
            fixed_sha = _git(work, "rev-parse", "HEAD")
            m_audit = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "104",
                    "--sha",
                    fixed_sha,
                    "--status",
                    "audit-commit",
                    "--lease-token",
                    lease_tok,
                ]
            )
            self.assertTrue(m_audit["recorded"])
            self.assertFalse(m_audit["leaseReleased"])

            # Re-run unified-pr: now BOTH Phase 1A-1 and Phase 1A-2 execute and PASS!
            with mock.patch.dict(os.environ, {"TWOM_E2E_TEST_CANARY": str(canary_file)}, clear=False):
                rc_fixed, payload_fixed = _run_gates_cli(gate_argv)
            self.assertEqual(rc_fixed, EXIT_PASS, payload_fixed)
            self.assertEqual(payload_fixed["overall_decision"], "PASS")
            self.assertEqual(payload_fixed["skipped_gates"], [])
            self.assertEqual(len(payload_fixed["gates"]), 9)
            self.assertTrue(all(g["decision"] == "PASS" for g in payload_fixed["gates"]))
            self.assertTrue(canary_file.is_file(), "Phase 1A-2 test-impact must execute after Phase 1A-1 remediation")

    # -----------------------------------------------------------------------
    # Scenario 5: Phase 1A-2 Impacted Test Failure & Auto-Fix E2E
    # -----------------------------------------------------------------------

    def test_scenario_5_phase1a2_impacted_test_failure_and_autofix_e2e(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, _bare, _state_path, _cfg_path = self._clone_workspace(root)

            # PR passes all 8 static/data gates cleanly, but breaks routed test_district_design.py
            _git(work, "checkout", "-q", "-b", "feat/broken-logic")
            _write(
                work / "tools" / "city" / "city_math.py",
                "def compute_lot_score(width: int, depth: int) -> int:\n    return width + depth\n",
            )
            _git(work, "add", "tools/city/city_math.py")
            _git(work, "commit", "-q", "-m", "feat: mistakenly add instead of multiply")

            gate_argv = [
                "--preset",
                "unified-pr",
                "--repo",
                str(work),
                "--base",
                "origin/main",
                "--head",
                "HEAD",
                "--jobs",
                "auto",
                "--format",
                "json",
            ]
            rc_fail, payload_fail = _run_gates_cli(gate_argv)
            self.assertEqual(rc_fail, EXIT_FAIL)
            self.assertEqual(payload_fail["overall_decision"], "FAIL")
            self.assertEqual(payload_fail["skipped_gates"], [])
            self.assertEqual(len(payload_fail["gates"]), 9)
            # All 8 Phase 1A-1 static/data gates PASS; Phase 1A-2 Test Impact FAILS
            self.assertTrue(all(g["decision"] == "PASS" for g in payload_fail["gates"][:8]))
            ti_report = payload_fail["gates"][-1]
            self.assertEqual(ti_report["gate"], "Test Impact")
            self.assertEqual(ti_report["decision"], "FAIL")
            self.assertTrue(
                any(f["check_id"] == "TI-2" and "test_district_design.py" in f["location"] for f in ti_report["findings"]),
                ti_report,
            )

            # Auto-fix commit restores logic while keeping a valid diff so test-impact re-runs and passes!
            _write(
                work / "tools" / "city" / "city_math.py",
                "def compute_lot_score(width: int, depth: int) -> int:\n    return int(width) * int(depth)\n",
            )
            _git(work, "add", "tools/city/city_math.py")
            _git(work, "commit", "-q", "-m", "fix(pr-audit): restore lot score multiplication", "-m", "Audit-Pipeline: pr-audit")

            rc_sec, _ = _run_gates_cli(
                ["security-privacy", "--repo", str(work), "--base", "origin/main", "--head", "HEAD", "--format", "json"]
            )
            self.assertEqual(rc_sec, EXIT_PASS)

            rc_pass, payload_pass = _run_gates_cli(gate_argv)
            self.assertEqual(rc_pass, EXIT_PASS, payload_pass)
            self.assertEqual(payload_pass["overall_decision"], "PASS")
            self.assertEqual(payload_pass["skipped_gates"], [])
            self.assertEqual(len(payload_pass["gates"]), 9)
            self.assertTrue(all(g["decision"] == "PASS" for g in payload_pass["gates"]))

    # -----------------------------------------------------------------------
    # Scenario 6: Multi-PR Queue Drain & Single-PR Lease Isolation E2E
    # -----------------------------------------------------------------------

    def test_scenario_6_multi_pr_queue_drain_and_single_pr_lease_isolation_e2e(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state_path, cfg_path = self._write_isolated_config(root)

            sha_101 = "a" * 40
            sha_102 = "b" * 40
            # Supply newer PR #102 first in JSON to prove oldest-first createdAt sorting
            prs = [
                {
                    "number": 102,
                    "title": "Newer PR #102",
                    "url": "https://github.com/zunsxl/the-winds-of-murim/pull/102",
                    "headRefName": "feat/pr-102",
                    "headRefOid": sha_102,
                    "baseRefName": "main",
                    "createdAt": "2026-12-25T10:15:00Z",
                    "isDraft": False,
                    "isCrossRepository": False,
                    "author": {"login": "zunsxl"},
                    "commitMessage": "feat: pr 102",
                },
                {
                    "number": 101,
                    "title": "Older PR #101",
                    "url": "https://github.com/zunsxl/the-winds-of-murim/pull/101",
                    "headRefName": "feat/pr-101",
                    "headRefOid": sha_101,
                    "baseRefName": "main",
                    "createdAt": "2026-12-25T10:00:00Z",
                    "isDraft": False,
                    "isCrossRepository": False,
                    "author": {"login": "zunsxl"},
                    "commitMessage": "feat: pr 101",
                },
            ]
            prs_payload = json.dumps(prs)

            # 6a. First wakeup dispatches ONLY oldest PR #101; #102 is queued behind it
            f1 = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", "-"],
                stdin_text=prs_payload,
            )
            self.assertEqual(f1["maxConcurrentAudits"], 1)
            self.assertIsNone(f1["activeAudit"])
            self.assertEqual([d["number"] for d in f1["dispatch"]], [101])
            self.assertEqual(f1["queuedCount"], 1)
            skip_map_1 = {s["number"]: s["reason"] for s in f1["skipped"]}
            self.assertEqual(skip_map_1[102], "queued_behind_older_pr")

            # 6b. Reserve #101; attempting to reserve #102 concurrently MUST be rejected
            res101 = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "101", "--sha", sha_101]
            )
            self.assertTrue(res101["reserved"])
            tok101 = res101["leaseToken"]

            res102_blocked = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "102", "--sha", sha_102]
            )
            self.assertFalse(res102_blocked["reserved"])
            self.assertEqual(res102_blocked["reason"], "another_audit_in_progress")
            self.assertEqual(res102_blocked["activePr"], 101)

            # 6c. Second wakeup while #101 holds active lease sees activeAudit and dispatches []
            f2 = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", "-"],
                stdin_text=prs_payload,
            )
            self.assertEqual(f2["dispatch"], [])
            self.assertIsNotNone(f2["activeAudit"])
            self.assertEqual(f2["activeAudit"]["pr"], 101)
            self.assertEqual(f2["activeAudit"]["sha"], sha_101)
            self.assertEqual(f2["activeAudit"]["leaseToken"], tok101)
            skip_by_num_2 = {s["number"]: s for s in f2["skipped"]}
            self.assertEqual(skip_by_num_2[101]["reason"], "audit_in_progress")
            self.assertEqual(skip_by_num_2[102]["reason"], "another_audit_in_progress")
            self.assertEqual(skip_by_num_2[102]["activePr"], 101)

            # 6d. #101 completes & releases lease -> Step 4 drain immediately dispatches #102!
            done101 = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "101",
                    "--sha",
                    sha_101,
                    "--status",
                    "completed",
                    "--lease-token",
                    tok101,
                ]
            )
            self.assertTrue(done101["recorded"])
            self.assertTrue(done101["leaseReleased"])

            f3 = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", "-"],
                stdin_text=prs_payload,
            )
            self.assertIsNone(f3["activeAudit"])
            self.assertEqual([d["number"] for d in f3["dispatch"]], [102])
            self.assertEqual(f3["queuedCount"], 0)
            skip_map_3 = {s["number"]: s["reason"] for s in f3["skipped"]}
            self.assertEqual(skip_map_3[101], "already_seen")

    # -----------------------------------------------------------------------
    # Scenario 7: retry-pending + Stale Lease Rejection + Mock Win64 Release Packaging E2E
    # -----------------------------------------------------------------------

    def test_scenario_7_retry_pending_stale_lease_and_mock_win64_release_e2e(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            work, _bare, state_path, cfg_path = self._clone_workspace(root)

            # Part A: retry-pending redispatch over Audit-Pipeline trailer + stale lease rejection
            orig_sha = "1" * 40
            audit_sha = "2" * 40
            r1 = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "201", "--sha", orig_sha]
            )
            self.assertTrue(r1["reserved"])
            self.assertEqual(r1["attempt"], 1)
            tok1 = r1["leaseToken"]

            # Audit pushes a commit carrying Audit-Pipeline: pr-audit trailer and marks audit-commit
            m_audit = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "201",
                    "--sha",
                    audit_sha,
                    "--status",
                    "audit-commit",
                    "--lease-token",
                    tok1,
                ]
            )
            self.assertTrue(m_audit["recorded"])
            self.assertFalse(m_audit["leaseReleased"])

            # Retryable failure marks audit_sha as retry-pending with production retryCooldownSeconds=120
            m_retry = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "201",
                    "--sha",
                    audit_sha,
                    "--status",
                    "retry-pending",
                    "--lease-token",
                    tok1,
                ]
            )
            self.assertTrue(m_retry["recorded"])
            self.assertTrue(m_retry["leaseReleased"])
            self.assertIn("retryAfter", m_retry)

            pr_json = json.dumps(
                [
                    {
                        "number": 201,
                        "title": "PR #201 retry after audit commit",
                        "url": "https://github.com/zunsxl/the-winds-of-murim/pull/201",
                        "headRefName": "feat/retry-release",
                        "headRefOid": audit_sha,
                        "baseRefName": "main",
                        "isDraft": False,
                        "isCrossRepository": False,
                        "author": {"login": "zunsxl"},
                        "commitMessage": "chore(pr-audit): bump version\n\nAudit-Pipeline: pr-audit\n",
                    }
                ]
            )
            # Immediately after retry-pending: skipped as retry_cooldown with nextRetryAfter for one-shot wakeup
            f_cool = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", "-"],
                stdin_text=pr_json,
            )
            self.assertEqual(f_cool["dispatch"], [])
            self.assertEqual(f_cool["skipped"][0]["reason"], "retry_cooldown")
            self.assertEqual(f_cool["nextRetryAfter"], m_retry["retryAfter"])

            # Simulate one-shot wakeup firing once retryAfter expires -> authoritative filter-prs dispatches attempt 2
            st_data = json.loads(state_path.read_text(encoding="utf-8"))
            st_data["prs"]["201"]["seen_shas"][audit_sha]["retry_after"] = "2020-01-01T00:00:00Z"
            state_path.write_text(json.dumps(st_data, indent=2), encoding="utf-8", newline="\n")

            f_retry = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", "-"],
                stdin_text=pr_json,
            )
            self.assertEqual(len(f_retry["dispatch"]), 1)
            self.assertEqual(f_retry["dispatch"][0]["headRefOid"], audit_sha)
            self.assertEqual(f_retry["dispatch"][0]["nextAttempt"], 2)
            self.assertIsNone(f_retry["nextRetryAfter"])

            # Replacement worker acquires attempt 2 lease (tok2); stale tok1 MUST be rejected everywhere
            r2 = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "201", "--sha", audit_sha]
            )
            self.assertTrue(r2["reserved"])
            self.assertEqual(r2["attempt"], 2)
            tok2 = r2["leaseToken"]
            self.assertNotEqual(tok2, tok1)

            stale_hb = _run_state_cli(
                ["heartbeat", "--config", str(cfg_path), "--state", str(state_path), "--pr", "201", "--lease-token", tok1]
            )
            self.assertFalse(stale_hb["refreshed"])
            stale_mark = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "201",
                    "--sha",
                    audit_sha,
                    "--status",
                    "completed",
                    "--lease-token",
                    tok1,
                ]
            )
            self.assertTrue(stale_mark["staleLeaseRejected"])
            self.assertFalse(stale_mark["recorded"])

            # Part B: Mocked Win64 Shipping build (transient UBT lock retry) + gh release create + smart ZIP
            _git(work, "tag", "v0.2.20")
            bump = _run_release_cli(["bump-version", "--repo", str(work), "--version", "0.2.21"])
            self.assertEqual(sorted(bump["modifiedFiles"]), ["Config/DefaultGame.ini", "VERSION"])
            _git(work, "add", "VERSION", "Config/DefaultGame.ini")
            _git(work, "commit", "-q", "-m", "chore(pr-audit): bump version to v0.2.21", "-m", "Audit-Pipeline: pr-audit")
            _git(work, "push", "-q", "origin", "main")
            merge_sha = _git(work, "rev-parse", "HEAD")

            fake_uat = _write(root / "RunUAT.bat", "@echo off\n")
            out_dir = root / "release-out"

            uat_attempts = {"count": 0}
            gh_release_cmds: List[List[str]] = []
            real_subproc_run = subprocess.run

            def mock_subprocess_run(cmd: List[str], *args: Any, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
                if isinstance(cmd, list) and cmd:
                    joined = " ".join(str(c) for c in cmd)
                    if str(fake_uat) in joined and "BuildCookRun" in joined:
                        uat_attempts["count"] += 1
                        if uat_attempts["count"] == 1:
                            return subprocess.CompletedProcess(
                                cmd,
                                6,
                                stdout="UnrealBuildTool mutex file is being used by another process.\n",
                                stderr="RunUAT exiting with ExitCode=6",
                            )
                        stage_arg = next(str(c) for c in cmd if str(c).startswith("-stagingdirectory="))
                        stage_dir = Path(stage_arg.split("=", 1)[1])
                        win = stage_dir / "Windows"
                        paks = win / "TheWindsOfMurim" / "Content" / "Paks"
                        paks.mkdir(parents=True, exist_ok=True)
                        (win / "Engine").mkdir(parents=True, exist_ok=True)
                        (win / "TheWindsOfMurim.exe").write_bytes(b"MZ" + b"\x00" * 2048)
                        (paks / "pakchunk0-Windows.ucas").write_bytes(b"UCAS-BLOB" * 128)
                        (paks / "pakchunk0-Windows.pak").write_bytes(b"PAK-BLOB" * 128)
                        (win / "Engine" / "manifest.json").write_text('{"shipping": true}\n', encoding="utf-8")
                        return subprocess.CompletedProcess(cmd, 0, stdout="BUILD SUCCESSFUL\n", stderr="")
                    if cmd[:3] == ["gh", "pr", "view"]:
                        return subprocess.CompletedProcess(cmd, 0, stdout="v0.2.21 - Unified E2E release test\n", stderr="")
                    if cmd[:3] == ["gh", "release", "view"]:
                        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="release not found")
                    if cmd[:3] == ["gh", "release", "create"]:
                        gh_release_cmds.append(list(cmd))
                        return subprocess.CompletedProcess(
                            cmd,
                            0,
                            stdout="https://github.com/zunsxl/the-winds-of-murim/releases/tag/v0.2.21\n",
                            stderr="",
                        )
                    if len(cmd) >= 4 and cmd[0] == "git" and cmd[-2:] == ["lfs", "version"]:
                        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="git-lfs disabled in mock")
                return real_subproc_run(cmd, *args, **kwargs)

            with mock.patch.dict(os.environ, {"UE_UAT": str(fake_uat)}, clear=False):
                with mock.patch.object(subprocess, "run", side_effect=mock_subprocess_run):
                    with mock.patch.object(release_mod.time, "sleep"):
                        rel_res = _run_release_cli(
                            [
                                "build-and-release",
                                "--config",
                                str(cfg_path),
                                "--state",
                                str(state_path),
                                "--repo",
                                str(work),
                                "--base",
                                "main",
                                "--pr",
                                "201",
                                "--commit",
                                merge_sha,
                                "--version",
                                "0.2.21",
                                "--lease-token",
                                tok2,
                                "--output-dir",
                                str(out_dir),
                            ]
                        )

            self.assertEqual(uat_attempts["count"], 2, "Expected transient UBT lock retry to succeed on attempt 2")
            self.assertEqual(len(gh_release_cmds), 1)
            self.assertEqual(rel_res["tagName"], "v0.2.21")
            self.assertEqual(rel_res["mergeCommitSha"], merge_sha)
            self.assertTrue(rel_res["noticeCheckPassed"])
            self.assertEqual(
                rel_res["releaseUrl"],
                "https://github.com/zunsxl/the-winds-of-murim/releases/tag/v0.2.21",
            )

            zip_path = Path(rel_res["zipPath"])
            sha_path = Path(rel_res["sha256Path"])
            self.assertTrue(zip_path.is_file())
            self.assertTrue(sha_path.is_file())
            expected_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
            self.assertEqual(rel_res["sha256"], expected_sha)
            self.assertEqual(
                sha_path.read_text(encoding="utf-8"),
                f"{expected_sha}  TheWindsOfMurim-v0.2.21-win64.zip\n",
            )

            prefix = "TheWindsOfMurim-v0.2.21-win64"
            with zipfile.ZipFile(zip_path, "r") as zf:
                infos = {info.filename: info.compress_type for info in zf.infolist()}
            self.assertEqual([n for n in infos if n.lower().endswith(".pdb")], [])
            self.assertEqual(infos[f"{prefix}/TheWindsOfMurim/Content/Paks/pakchunk0-Windows.ucas"], zipfile.ZIP_STORED)
            self.assertEqual(infos[f"{prefix}/TheWindsOfMurim/Content/Paks/pakchunk0-Windows.pak"], zipfile.ZIP_STORED)
            self.assertEqual(infos[f"{prefix}/TheWindsOfMurim.exe"], zipfile.ZIP_DEFLATED)
            self.assertEqual(infos[f"{prefix}/NOTICES.txt"], zipfile.ZIP_DEFLATED)
            self.assertIn(f"{prefix}/ThirdPartyNotices/MurimBody-OFL-1.1.txt", infos)
            self.assertIn(f"{prefix}/ThirdPartyNotices/MurimDisplay-OFL-1.1.txt", infos)

            # Release lease cleanly with active owner tok2
            ok_done = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "201",
                    "--sha",
                    audit_sha,
                    "--status",
                    "completed",
                    "--lease-token",
                    tok2,
                ]
            )
            self.assertTrue(ok_done["recorded"])
            self.assertTrue(ok_done["leaseReleased"])

            # Part C: Prospective merged-tree verification catches conflict-free upstream breakage
            # (upstream main changes city_math helper return value while PR only edits a separate file).
            _git(work, "checkout", "-q", "-b", "feat/upstream-semantic-break")
            _write(work / "tools" / "city" / "city_notes.py", "CITY_TAG = 'shuangjin'\n")
            _git(work, "add", "tools/city/city_notes.py")
            _git(work, "commit", "-q", "-m", "feat(city): add city notes constant")
            pr_head_sha = _git(work, "rev-parse", "HEAD")

            # Advance main with a conflict-free breaking change to city_math.py
            _git(work, "checkout", "-q", "main")
            _write(
                work / "tools" / "city" / "city_math.py",
                "def compute_lot_score(width: int, depth: int) -> int:\n    return (width * depth) + 1\n",
            )
            _git(work, "add", "tools/city/city_math.py")
            _git(work, "commit", "-q", "-m", "refactor(city): shift lot score formula on main")
            updated_base_sha = _git(work, "rev-parse", "HEAD")
            _git(work, "checkout", "-q", pr_head_sha)

            # PR checkout alone would pass unified-pr, because PR worktree still has old city_math.py
            buf_pr = io.StringIO()
            with contextlib.redirect_stdout(buf_pr):
                rc_pr_only = run_gates.main(
                    [
                        "--preset",
                        "unified-pr",
                        "--repo",
                        str(work),
                        "--base",
                        updated_base_sha,
                        "--head",
                        pr_head_sha,
                        "--format",
                        "json",
                    ]
                )
            self.assertEqual(rc_pr_only, EXIT_PASS, buf_pr.getvalue())

            # Isolated detached prospective-merge worktree catches the upstream integration failure BEFORE merge!
            merge_verify_dir = root / "prospective-merge-verify"
            try:
                _git(work, "worktree", "add", "--detach", str(merge_verify_dir), updated_base_sha)
                _git(merge_verify_dir, "merge", "--no-edit", "--no-ff", pr_head_sha)
                prospective_sha = _git(merge_verify_dir, "rev-parse", "HEAD")
                buf_merged = io.StringIO()
                with contextlib.redirect_stdout(buf_merged):
                    rc_merged = run_gates.main(
                        [
                            "--preset",
                            "unified-pr",
                            "--repo",
                            str(merge_verify_dir),
                            "--base",
                            updated_base_sha,
                            "--head",
                            prospective_sha,
                            "--format",
                            "json",
                        ]
                    )
                self.assertEqual(rc_merged, EXIT_FAIL, buf_merged.getvalue())
                merged_payload = json.loads(buf_merged.getvalue())
                self.assertEqual(merged_payload["overall_decision"], "FAIL")
                self.assertEqual(merged_payload["gates"][-1]["gate"], "Test Impact")
                self.assertEqual(merged_payload["gates"][-1]["decision"], "FAIL")
            finally:
                if merge_verify_dir.exists():
                    subprocess.run(
                        ["git", "-C", str(work), "worktree", "remove", "--force", str(merge_verify_dir)],
                        capture_output=True,
                    )

    # ------------------------------------------------------------------
    # Scenario 8: Dispatcher launch-failure drain & cooldown wakeup
    # ------------------------------------------------------------------
    def test_scenario_8_dispatcher_launch_failure_drains_queue_and_schedules_cooldown_wakeup(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            state_path, cfg_path = self._write_isolated_config(root)

            sha1 = "a" * 40
            sha2 = "b" * 40
            pr1 = {
                "number": 301,
                "title": "feat: PR 1 hits launch error",
                "url": "https://github.com/zunsxl/the-winds-of-murim/pull/301",
                "headRefName": "feat/pr-301",
                "headRefOid": sha1,
                "baseRefName": "main",
                "isDraft": False,
                "isCrossRepository": False,
                "createdAt": "2026-04-01T10:00:00Z",
                "author": {"login": "zunsxl"},
                "headRepository": {"nameWithOwner": "zunsxl/the-winds-of-murim"},
                "commitMessage": "feat: PR 1 initial commit",
            }
            pr2 = {
                "number": 302,
                "title": "feat: PR 2 queued behind PR 1",
                "url": "https://github.com/zunsxl/the-winds-of-murim/pull/302",
                "headRefName": "feat/pr-302",
                "headRefOid": sha2,
                "baseRefName": "main",
                "isDraft": False,
                "isCrossRepository": False,
                "createdAt": "2026-04-01T10:05:00Z",
                "author": {"login": "zunsxl"},
                "headRepository": {"nameWithOwner": "zunsxl/the-winds-of-murim"},
                "commitMessage": "feat: PR 2 initial commit",
            }

            # Outcome A: Sole PR #301 launch fails -> dispatcher marks failed with production 120s cooldown,
            # immediate follow-up filter-prs returns empty dispatch + non-null nextRetryAfter for one-shot wakeup.
            prs_sole = _write(root / "prs-sole.json", json.dumps([pr1]))
            f1 = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_sole)]
            )
            self.assertEqual([d["number"] for d in f1["dispatch"]], [301])

            res1 = _run_state_cli(
                [
                    "reserve",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "301",
                    "--sha",
                    sha1,
                ]
            )
            self.assertTrue(res1["reserved"])
            tok1 = res1["leaseToken"]

            # Simulated t3_thread_launch failure -> Step 5c marks failed with --retry-cooldown-sec 120
            fail1 = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "301",
                    "--sha",
                    sha1,
                    "--status",
                    "failed",
                    "--lease-token",
                    tok1,
                    "--retry-cooldown-sec",
                    "120",
                ]
            )
            self.assertTrue(fail1["recorded"])
            self.assertTrue(fail1["leaseReleased"])
            self.assertIsNotNone(fail1["retryAfter"])

            # Dispatcher post-failure drain & empty-dispatch check sees nextRetryAfter (one-shot wakeup trigger)
            f_sole_after = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_sole)]
            )
            self.assertEqual(f_sole_after["dispatch"], [])
            self.assertEqual(f_sole_after["nextRetryAfter"], fail1["retryAfter"])
            self.assertEqual(f_sole_after["skipped"][0]["reason"], "retry_cooldown")

            # Outcome B: With a second eligible PR #302 queued, the exact same post-failure drain
            # immediately returns PR #302 for dispatch (not stranded behind PR #301's cooldown).
            prs_both = _write(root / "prs-both.json", json.dumps([pr1, pr2]))
            f_both_after = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_both)]
            )
            self.assertEqual([d["number"] for d in f_both_after["dispatch"]], [302])
            self.assertEqual(f_both_after["nextRetryAfter"], fail1["retryAfter"])

            # Complete PR #302 while PR #301 is still cooling down -> empty dispatch still emits nextRetryAfter
            res2 = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "302", "--sha", sha2]
            )
            self.assertTrue(res2["reserved"])
            _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "302",
                    "--sha",
                    sha2,
                    "--status",
                    "completed",
                    "--lease-token",
                    res2["leaseToken"],
                ]
            )
            f_after_pr2 = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_both)]
            )
            self.assertEqual(f_after_pr2["dispatch"], [])
            self.assertEqual(f_after_pr2["nextRetryAfter"], fail1["retryAfter"])

            # Once the scheduled one-shot wakeup fires after retry_after, PR #301 is immediately re-dispatched
            st_data = json.loads(state_path.read_text(encoding="utf-8"))
            st_data["prs"]["301"]["seen_shas"][sha1]["retry_after"] = "2020-01-01T00:00:00Z"
            state_path.write_text(json.dumps(st_data, indent=2) + "\n", encoding="utf-8")

            f_wakeup = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_both)]
            )
            self.assertEqual([d["number"] for d in f_wakeup["dispatch"]], [301])
            self.assertEqual(f_wakeup["dispatch"][0]["nextAttempt"], 2)
            self.assertIsNone(f_wakeup["nextRetryAfter"])

            # Outcome C: Verify authoritative plan_dispatcher_followup() and filter-prs `nextAction` directly
            import datetime as _dt

            plan_sole = state_mod.plan_dispatcher_followup(f_sole_after, failed_pr=301)
            self.assertEqual(plan_sole["action"], "schedule_once_retry")
            expected_wake = (
                _dt.datetime.fromisoformat(fail1["retryAfter"].replace("Z", "+00:00")).astimezone(_dt.timezone.utc)
                + _dt.timedelta(seconds=5)
            ).strftime("%Y-%m-%dT%H:%M:%SZ")
            self.assertEqual(plan_sole["runAt"], expected_wake)
            self.assertEqual(f_sole_after["nextAction"], plan_sole)

            plan_both = state_mod.plan_dispatcher_followup(f_both_after, failed_pr=301)
            self.assertEqual(plan_both["action"], "drain_now")
            self.assertEqual(plan_both["targetPr"], 302)
            self.assertEqual(f_both_after["nextAction"], plan_both)

            # Explicit retryCooldownSeconds: 0 on sole PR re-qualifies same PR -> selects 15s backoff wakeup
            res1_zero = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "301", "--sha", sha1]
            )
            self.assertTrue(res1_zero["reserved"])
            _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "301",
                    "--sha",
                    sha1,
                    "--status",
                    "failed",
                    "--lease-token",
                    res1_zero["leaseToken"],
                    "--retry-cooldown-sec",
                    "0",
                ]
            )
            f_zero = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_sole)]
            )
            plan_zero = state_mod.plan_dispatcher_followup(f_zero, failed_pr=301)
            self.assertEqual(plan_zero["action"], "schedule_once_zero_cooldown_15s")
            self.assertEqual(plan_zero["delaySeconds"], 15)
            self.assertIn("release-pipeline-launch-retry-301-", plan_zero["clientRequestId"])

            # Outcome D: Transient GitHub commit_fetch_error recovery (sole-PR, mixed-queue, AND combined 0-cooldown + nextRetryAfter)
            sha3 = "c" * 40
            sha4 = "d" * 40
            pr3 = {
                "number": 303,
                "title": "feat: PR 303 hits transient 503",
                "url": "https://github.com/zunsxl/the-winds-of-murim/pull/303",
                "headRefName": "feat/pr-303",
                "headRefOid": sha3,
                "baseRefName": "main",
                "isDraft": False,
                "isCrossRepository": False,
                "createdAt": "2026-04-01T11:00:00Z",
                "author": {"login": "zunsxl"},
            }
            pr4 = {
                "number": 304,
                "title": "feat: PR 304 healthy mixed-queue peer",
                "url": "https://github.com/zunsxl/the-winds-of-murim/pull/304",
                "headRefName": "feat/pr-304",
                "headRefOid": sha4,
                "baseRefName": "main",
                "isDraft": False,
                "isCrossRepository": False,
                "createdAt": "2026-04-01T11:05:00Z",
                "author": {"login": "zunsxl"},
            }
            prs_303 = _write(root / "prs-303.json", json.dumps([pr3]))
            prs_303_304 = _write(root / "prs-303-304.json", json.dumps([pr3, pr4]))
            prs_301_303 = _write(root / "prs-301-303.json", json.dumps([pr1, pr3]))

            def _flaky_fetch(_repo: str, sha: str) -> str:
                if sha == sha3:
                    raise RuntimeError("HTTP 503 Service Unavailable")
                return "feat: clean commit"

            with mock.patch.object(state_mod, "fetch_commit_message", side_effect=_flaky_fetch):
                # Sole PR hitting 503 returns empty dispatch + bounded nextRetryAfter -> schedules one-shot wakeup
                f_503_sole = _run_state_cli(
                    ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_303)]
                )
                self.assertEqual(f_503_sole["dispatch"], [])
                self.assertEqual(f_503_sole["skipped"][0]["reason"], "commit_fetch_error")
                self.assertIsNotNone(f_503_sole["nextRetryAfter"])
                self.assertEqual(f_503_sole["nextAction"]["action"], "schedule_once_retry")
                self.assertIsNotNone(f_503_sole["nextAction"].get("runAt"))

                # Combined case: failed PR #301 re-eligible under 0 cooldown + PR #303 has nextRetryAfter ->
                # filter-prs --failed-pr 301 emits exact nextAction matching plan_dispatcher_followup(..., failed_pr=301).
                f_combined = _run_state_cli(
                    [
                        "filter-prs",
                        "--config",
                        str(cfg_path),
                        "--state",
                        str(state_path),
                        "--prs-json",
                        str(prs_301_303),
                        "--failed-pr",
                        "301",
                    ]
                )
                self.assertEqual([d["number"] for d in f_combined["dispatch"]], [301])
                self.assertEqual(f_combined["nextRetryAfter"], f_503_sole["nextRetryAfter"])
                plan_comb = state_mod.plan_dispatcher_followup(f_combined, failed_pr=301)
                self.assertEqual(f_combined["nextAction"], plan_comb)
                self.assertEqual(f_combined["nextAction"]["action"], "schedule_once_retry")
                self.assertEqual(f_combined["nextAction"]["runAt"], f_503_sole["nextAction"]["runAt"])
                self.assertIn("clientRequestId", f_combined["nextAction"])

                # Mixed queue: PR #303's 503 does not block PR #304 from dispatching immediately,
                # while still carrying nextRetryAfter for PR #303.
                f_503_mixed = _run_state_cli(
                    ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_303_304)]
                )
                self.assertEqual([d["number"] for d in f_503_mixed["dispatch"]], [304])
                self.assertEqual(f_503_mixed["nextRetryAfter"], f_503_sole["nextRetryAfter"])

            # When GitHub recovers, PR #303 dispatches cleanly at nextAttempt=1 (zero dispatch attempts wasted)
            with mock.patch.object(state_mod, "fetch_commit_message", return_value="feat: recovered commit"):
                f_303_ok = _run_state_cli(
                    ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_303)]
                )
            self.assertEqual([d["number"] for d in f_303_ok["dispatch"]], [303])
            self.assertEqual(f_303_ok["dispatch"][0]["nextAttempt"], 1)
            self.assertIsNone(f_303_ok["nextRetryAfter"])

            # Outcome E: Transient gh pr list 503 recovery (sole-PR initial dispatch AND post-audit queued-PR drain)
            with mock.patch.object(
                state_mod,
                "fetch_open_prs",
                side_effect=RuntimeError("gh pr list failed: HTTP 503 Service Unavailable"),
            ):
                f_list_503 = _run_state_cli(["filter-prs", "--config", str(cfg_path), "--state", str(state_path)])
            self.assertEqual(f_list_503["dispatch"], [])
            self.assertIn("503", f_list_503["prListError"])
            self.assertIsNotNone(f_list_503["nextRetryAfter"])
            self.assertEqual(f_list_503["nextAction"]["action"], "schedule_once_retry")
            self.assertIsNotNone(f_list_503["nextAction"].get("runAt"))

            # Recovery on wakeup dispatches sole PR #303 or queued PR #304 cleanly
            pr3_with_msg = {**pr3, "commitMessage": "feat: pr 303"}
            pr4_with_msg = {**pr4, "commitMessage": "feat: pr 304"}
            with mock.patch.object(state_mod, "fetch_open_prs", return_value=[pr3_with_msg, pr4_with_msg]):
                f_list_ok = _run_state_cli(["filter-prs", "--config", str(cfg_path), "--state", str(state_path)])
            self.assertEqual([d["number"] for d in f_list_ok["dispatch"]], [303])
            self.assertEqual(f_list_ok["queuedCount"], 1)
            self.assertIsNone(f_list_ok["nextRetryAfter"])

            # Outcome F: Coordinator crash without another webhook — lease watchdog + unfinished audit-commit recovery
            r303 = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "303", "--sha", sha3]
            )
            self.assertTrue(r303["reserved"])
            self.assertIsNotNone(r303.get("expiresAt"))
            tok303 = r303["leaseToken"]

            # Push remediation commit sha3_rem during the active audit
            sha3_rem = "e" * 40
            m_rem = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "303",
                    "--sha",
                    sha3_rem,
                    "--status",
                    "audit-commit",
                    "--lease-token",
                    tok303,
                ]
            )
            self.assertTrue(m_rem["recorded"])

            # While PR #303 is active, PR #304 is queued and dispatcher schedules deduplicated watchdog at expiresAt + 5s
            pr3_rem = {
                **pr3,
                "headRefOid": sha3_rem,
                "commitMessage": "fix(pr-audit): remediation\n\nAudit-Pipeline: pr-audit",
            }
            prs_303rem_304 = _write(root / "prs-303rem-304.json", json.dumps([pr3_rem, pr4_with_msg]))
            f_active = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_303rem_304)]
            )
            self.assertEqual(f_active["dispatch"], [])
            self.assertEqual(f_active["queuedCount"], 1)
            self.assertIsNotNone(f_active["activeAudit"]["expiresAt"])
            self.assertEqual(f_active["nextAction"]["action"], "schedule_once_watchdog")
            self.assertIsNotNone(f_active["nextAction"].get("runAt"))

            # Coordinator disappears without running finalizer -> watchdog fires after lease expires (no webhook needed)
            st_crash = json.loads(state_path.read_text(encoding="utf-8"))
            st_crash["prs"]["303"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
            state_path.write_text(json.dumps(st_crash, indent=2) + "\n", encoding="utf-8")

            # Watchdog wakeup evicts expired lease, converts unfinished sha3_rem to retry-pending,
            # and immediately dispatches fresh queued PR #304 first
            f_wd_wake = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_303rem_304)]
            )
            self.assertEqual([d["number"] for d in f_wd_wake["dispatch"]], [304])
            self.assertIsNone(f_wd_wake["activeAudit"])

            # And sole-PR watchdog check on PR #303 recovers unfinished remediation SHA sha3_rem at nextAttempt=2
            prs_303rem_only = _write(root / "prs-303rem-only.json", json.dumps([pr3_rem]))
            f_303_rec = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_303rem_only)]
            )
            self.assertEqual([d["number"] for d in f_303_rec["dispatch"]], [303])
            self.assertEqual(f_303_rec["dispatch"][0]["headRefOid"], sha3_rem)
            self.assertEqual(f_303_rec["dispatch"][0]["nextAttempt"], 2)

            # Outcome G: WAL crash windows — (1) crash between git push & mark audit-commit (and crash before push),
            # and (2) dispatcher interruption immediately after reserve (before launch & before attach) on sole PR.
            sha5_orig = "5" * 40
            sha5_pushed = "6" * 40
            pr5_orig = {
                "number": 305,
                "title": "feat: PR 305 crash-window E2E",
                "url": "https://github.com/zunsxl/the-winds-of-murim/pull/305",
                "headRefName": "feat/pr-305",
                "headRefOid": sha5_orig,
                "baseRefName": "main",
                "isDraft": False,
                "isCrossRepository": False,
                "createdAt": "2026-04-01T12:00:00Z",
                "author": {"login": "zunsxl"},
                "commitMessage": "feat: initial PR 305",
            }
            prs_305_orig = _write(root / "prs-305-orig.json", json.dumps([pr5_orig]))

            # (G1) Dispatcher interrupts immediately after reserve (before thread launch and before attach-thread)
            r305 = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "305", "--sha", sha5_orig]
            )
            self.assertTrue(r305["reserved"])
            self.assertIsNotNone(r305.get("expiresAt"))
            # Lease is unattached (thread_id=None); pre-reservation guard wakeup fires after expiry
            st_unatt = json.loads(state_path.read_text(encoding="utf-8"))
            self.assertIsNone(st_unatt["prs"]["305"]["active_lease"]["thread_id"])
            st_unatt["prs"]["305"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
            state_path.write_text(json.dumps(st_unatt, indent=2) + "\n", encoding="utf-8")

            f_unatt_rec = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_305_orig)]
            )
            self.assertEqual([d["number"] for d in f_unatt_rec["dispatch"]], [305])
            self.assertEqual(f_unatt_rec["dispatch"][0]["nextAttempt"], 2)

            # (G2) Pre-push write-ahead heartbeat + crash AFTER git push, BEFORE mark audit-commit
            r305_2 = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "305", "--sha", sha5_orig]
            )
            self.assertTrue(r305_2["reserved"])
            tok305 = r305_2["leaseToken"]
            hb_wal = _run_state_cli(
                [
                    "heartbeat",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "305",
                    "--lease-token",
                    tok305,
                    "--pending-push-sha",
                    sha5_pushed,
                ]
            )
            self.assertTrue(hb_wal["refreshed"])
            self.assertEqual(hb_wal["pendingPushSha"], sha5_pushed)

            # Simulate crash between git push and mark audit-commit -> lease expires
            st_wal = json.loads(state_path.read_text(encoding="utf-8"))
            st_wal["prs"]["305"]["active_lease"]["updated_at"] = "2020-01-01T00:00:00Z"
            state_path.write_text(json.dumps(st_wal, indent=2) + "\n", encoding="utf-8")

            pr5_pushed = {
                **pr5_orig,
                "headRefOid": sha5_pushed,
                "commitMessage": "fix(pr-audit): pushed before crash\n\nAudit-Pipeline: pr-audit",
            }
            prs_305_pushed = _write(root / "prs-305-pushed.json", json.dumps([pr5_pushed]))
            f_wal_rec = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_305_pushed)]
            )
            self.assertEqual([d["number"] for d in f_wal_rec["dispatch"]], [305])
            self.assertEqual(f_wal_rec["dispatch"][0]["headRefOid"], sha5_pushed)
            self.assertEqual(f_wal_rec["dispatch"][0]["nextAttempt"], 3)

            # (G3) Uncertain push outcome (remote accepted sha6_pushed despite transport failure) followed by
            # coordinator finalizer releasing lease on original sha6_orig -> pending_push_sha persists and recovers!
            sha6_orig = "7" * 40
            sha6_pushed = "8" * 40
            pr6_pushed = {
                "number": 306,
                "title": "feat: PR 306 uncertain push recovery",
                "url": "https://github.com/zunsxl/the-winds-of-murim/pull/306",
                "headRefName": "feat/pr-306",
                "headRefOid": sha6_pushed,
                "baseRefName": "main",
                "isDraft": False,
                "isCrossRepository": False,
                "createdAt": "2026-04-01T12:05:00Z",
                "author": {"login": "zunsxl"},
                "commitMessage": "fix(pr-audit): accepted on transport drop\n\nAudit-Pipeline: pr-audit",
            }
            prs_306_pushed = _write(root / "prs-306-pushed.json", json.dumps([pr6_pushed]))
            r306 = _run_state_cli(
                ["reserve", "--config", str(cfg_path), "--state", str(state_path), "--pr", "306", "--sha", sha6_orig]
            )
            self.assertTrue(r306["reserved"])
            tok306 = r306["leaseToken"]
            _run_state_cli(
                [
                    "heartbeat",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "306",
                    "--lease-token",
                    tok306,
                    "--pending-push-sha",
                    sha6_pushed,
                ]
            )
            # Finalizer releases lease on sha6_orig after uncertain push failure
            m306 = _run_state_cli(
                [
                    "mark",
                    "--config",
                    str(cfg_path),
                    "--state",
                    str(state_path),
                    "--pr",
                    "306",
                    "--sha",
                    sha6_orig,
                    "--status",
                    "completed",
                    "--lease-token",
                    tok306,
                ]
            )
            self.assertTrue(m306["leaseReleased"])
            f306_rec = _run_state_cli(
                ["filter-prs", "--config", str(cfg_path), "--state", str(state_path), "--prs-json", str(prs_306_pushed)]
            )
            self.assertEqual([d["number"] for d in f306_rec["dispatch"]], [306])
            self.assertEqual(f306_rec["dispatch"][0]["headRefOid"], sha6_pushed)
            self.assertEqual(f306_rec["dispatch"][0]["nextAttempt"], 2)
            self.assertEqual(f306_rec["nextAction"], {"action": "drain_now", "targetPr": 306})

    # ------------------------------------------------------------------
    # Scenario 9: Purely static allowlist validation of Step 1A / Step 3C runbook args
    # (NEVER executes PR-controlled Markdown text on the host)
    # ------------------------------------------------------------------
    def test_scenario_9_release_pipeline_skill_step3c_powershell_variables_and_arg_construction(self) -> None:
        agents_skill = REPO_ROOT / ".agents" / "skills" / "release-pipeline" / "SKILL.md"
        claude_skill = REPO_ROOT / ".claude" / "skills" / "release-pipeline" / "SKILL.md"
        bytes_a = agents_skill.read_bytes()
        bytes_c = claude_skill.read_bytes()
        self.assertEqual(bytes_a, bytes_c, "release-pipeline SKILL.md mirrors must be byte-identical")
        text_a = bytes_a.decode("utf-8")

        # Every $variable assigned in SKILL.md PowerShell snippets
        assigned = set(re.findall(r"(\$[A-Za-z_][A-Za-z0-9_]*)\s*(?:\+?=)", text_a))
        ps_builtins = {"$LASTEXITCODE", "$null", "$true", "$false", "$env"}

        step1a_match = re.search(
            r"(\$gateRunner = \$pipelineCfg\.gateRunner.*?\$gateExit = \$LASTEXITCODE)",
            text_a,
            flags=re.DOTALL,
        )
        self.assertIsNotNone(step1a_match, "Could not find Step 1A PowerShell gate block in SKILL.md")
        step1a_ps = step1a_match.group(1)

        merge_line_match = re.search(r"(\$mergeGateArgs\s*=.*)", text_a)
        final_line_match = re.search(r"(\$finalGateArgs\s*=.*)", text_a)
        self.assertIsNotNone(merge_line_match, "Could not find $mergeGateArgs in SKILL.md Step 3C.1")
        self.assertIsNotNone(final_line_match, "Could not find $finalGateArgs in SKILL.md Step 3C.1")

        for label, snippet in (
            ("Step 1A", step1a_ps),
            ("$mergeGateArgs", merge_line_match.group(1)),
            ("$finalGateArgs", final_line_match.group(1)),
        ):
            self.assertNotIn('"-S"', snippet, f"{label} must not pass -S to Python gate runner")
            self.assertNotIn("`", snippet, f"{label} must not contain PowerShell backtick escapes")
            self.assertNotIn(";", snippet, f"{label} must not chain arbitrary statements")
            for var in re.findall(r"\$[A-Za-z_][A-Za-z0-9_]*", snippet):
                if var in ps_builtins:
                    continue
                self.assertIn(
                    var,
                    assigned,
                    f"Undefined PowerShell variable {var} referenced in {label} of SKILL.md",
                )

        # Validate the complete Step 1A selection template & Step 3C arg lines statically (zero shell execution)
        default_gates_m = re.search(r'\$defaultFastGates\s*=\s*@\(([^)\r\n]+)\)', step1a_ps)
        self.assertIsNotNone(default_gates_m, "Missing $defaultFastGates allowlist in Step 1A")
        default_fast_gates = re.findall(r'"([a-z0-9-]+)"', default_gates_m.group(1))
        self.assertEqual(default_fast_gates, list(run_gates.GATE_PRESETS["pr-fast"]))

        self.assertRegex(
            step1a_ps,
            r'\$runImpactedTests = \(\$gateRunner\.runImpactedTestsAfterStaticPass -ne \$false\)\r?\n'
            r'\$isDefaultFast = \(\$configuredGates\.Count -eq \$defaultFastGates\.Count\) -and \(\(\$configuredGates -join ","\) -eq \(\$defaultFastGates -join ","\)\)\r?\n'
            r'if \(\$runImpactedTests -and \$isDefaultFast\) \{\r?\n'
            r'    \$gateSelectionArgs = @\("--preset", "unified-pr"\)\r?\n'
            r'\} elseif \(\$runImpactedTests\) \{\r?\n'
            r'    \$gateSelectionArgs = \$configuredGates \+ @\("test-impact", "--two-phase"\)\r?\n'
            r'\} else \{\r?\n'
            r'    \$gateSelectionArgs = \$configuredGates\r?\n'
            r'\}\r?\n'
            r'\$gateArgs = @\("-B", \$gatesScript\) \+ \$gateSelectionArgs \+ @\("--repo", "\.", "--base", \$pinnedBaseSha, "--head", \$pinnedHeadSha, "--decisions", \$trustedDecisions, "--jobs", \$jobsArg, "--format", "json"\)',
        )
        self.assertRegex(
            merge_line_match.group(1).strip(),
            r'^\$mergeGateArgs = @\("-B", \$gatesScript\) \+ \$gateSelectionArgs \+ '
            r'@\("--repo", "\$mergeVerifyDir", "--base", "\$currentBaseSha", "--head", "\$prospectiveMergeSha", '
            r'"--decisions", \$trustedDecisions, "--jobs", \$jobsArg, "--format", "json"\)$',
        )
        self.assertRegex(
            final_line_match.group(1).strip(),
            r'^\$finalGateArgs = @\("-B", \$gatesScript\) \+ \$gateSelectionArgs \+ '
            r'@\("--repo", "\.", "--base", "\$currentBaseSha", "--head", "\$expectedRemoteSha", '
            r'"--decisions", \$trustedDecisions, "--jobs", \$jobsArg, "--format", "json"\)$',
        )

        # Verify parsed data-only CLI arguments directly against run_gates.build_parser() in-process
        parser = run_gates.build_parser()
        cases = [
            ("default", default_fast_gates, True, ["--preset", "unified-pr"]),
            ("custom_two_phase", ["security-privacy", "python-quality"], True, ["security-privacy", "python-quality", "test-impact", "--two-phase"]),
            ("static_only", ["security-privacy", "python-quality"], False, ["security-privacy", "python-quality"]),
        ]
        for mode_name, cfg_gates, run_tests, expected_sel in cases:
            is_default = cfg_gates == default_fast_gates
            if run_tests and is_default:
                sel = ["--preset", "unified-pr"]
            elif run_tests:
                sel = [*cfg_gates, "test-impact", "--two-phase"]
            else:
                sel = list(cfg_gates)
            self.assertEqual(sel, expected_sel, mode_name)
            for repo_arg, base_arg, head_arg in (
                (".", "1" * 40, "2" * 40),
                ("C:/temp/merge-verify", "3" * 40, "4" * 40),
                (".", "3" * 40, "5" * 40),
            ):
                parsed = parser.parse_args(
                    sel
                    + [
                        "--repo",
                        repo_arg,
                        "--base",
                        base_arg,
                        "--head",
                        head_arg,
                        "--decisions",
                        "trusted/decisions.md",
                        "--jobs",
                        "4",
                        "--format",
                        "json",
                    ]
                )
                self.assertEqual(parsed.format, "json")
                if mode_name == "default":
                    self.assertEqual(parsed.preset, "unified-pr")
                elif mode_name == "custom_two_phase":
                    self.assertTrue(parsed.two_phase)
                    self.assertIn("test-impact", parsed.gates)
                else:
                    self.assertFalse(parsed.two_phase)
                    self.assertNotIn("test-impact", parsed.gates)

    def test_scenario_10_step2a_documentation_verification_and_auto_update_e2e(self) -> None:
        """E2E: Step 1 PASS -> Step 2A analyze -> reject forbidden edit -> valid living doc update -> verify-edits -> pre-push gates -> WAL push -> Step 3C final PASS."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            origin = root / "origin.git"
            work = root / "work"
            state_file = root / "state.json"
            build_lock = root / "build.lock"
            trusted_dest = root / "trusted"
            work.mkdir()

            _git(root, "init", "-q", "--bare", "-b", "main", str(origin))
            _git(work, "init", "-q", "-b", "main")
            _configure_fast_git(work)
            _git(work, "remote", "add", "origin", str(origin))
            _populate_synthetic_murim_repo(work, state_file, build_lock)

            # Configure releasePipeline.documentation in synthetic repo
            orch_path = work / ".agents" / "orchestrator.json"
            orch_cfg = json.loads(orch_path.read_text(encoding="utf-8"))
            orch_cfg["audit"]["documentation"] = {
                "enabled": True,
                "providerInstanceId": "antigravity",
                "model": "gemini-4-neon",
                "options": {"thought_level": "medium"},
                "rolePrompt": ".agents/skills/release-pipeline/roles/documentation.md",
                "maxRounds": 1,
                "allowNewDocs": False,
                "allowedDocPaths": [
                    "docs/README.md",
                    "docs/scope.md",
                    "docs/atlas/cities/shuangjin/README.md",
                    "quality-gates/README.md",
                ],
                "immutableDocPaths": ["docs/decisions.md", "docs/tech-debt.md", "docs/specs/"],
            }
            _write(orch_path, json.dumps(orch_cfg, indent=2) + "\n")
            _git(work, "add", "-f", ".")
            _git(work, "commit", "-q", "-m", "initial main with documentation slot")
            _git(work, "push", "-q", "-u", "origin", "main")
            base_sha = _git(work, "rev-parse", "HEAD")

            # Export immutable trustedRoot from origin/main and verify docsScript is present
            trusted = _run_state_cli(
                ["export-trusted", "--repo", str(work), "--ref", "origin/main", "--dest", str(trusted_dest)]
            )
            self.assertTrue(Path(trusted["docsScript"]).is_file())
            trusted_cfg = trusted["config"]
            trusted_decisions = trusted["decisionsFile"]

            # Create PR branch adding new public behavior in tools/city/city_math.py (without updating docs)
            _git(work, "checkout", "-q", "-b", "feat/canal-capacity")
            _write(
                work / "tools" / "city" / "city_math.py",
                "def compute_lot_score(width: int, depth: int) -> int:\n"
                "    return width * depth\n\n"
                "def compute_canal_berths(length_m: int, beam_m: int) -> int:\n"
                "    return max(0, length_m // max(1, beam_m))\n",
            )
            _git(work, "commit", "-q", "-am", "feat: add canal berth capacity helper")
            _git(work, "push", "-q", "-u", "origin", "feat/canal-capacity")
            pr_head_sha = _git(work, "rev-parse", "HEAD")

            # Reserve lease + Step 1A unified-pr PASS
            res = _run_state_cli(
                ["reserve", "--config", trusted_cfg, "--state", str(state_file), "--pr", "110", "--sha", pr_head_sha]
            )
            self.assertTrue(res["reserved"])
            lease_token = res["leaseToken"]

            rc_1a, gates_1a = _run_gates_cli(
                [
                    "--preset",
                    "unified-pr",
                    "--repo",
                    str(work),
                    "--base",
                    base_sha,
                    "--head",
                    pr_head_sha,
                    "--decisions",
                    trusted_decisions,
                    "--jobs",
                    "auto",
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc_1a, EXIT_PASS, gates_1a)

            # Step 2A.1: Deterministic behavior extraction & living-doc impact analysis
            rc_an, impact = _run_docs_cli(
                [
                    "analyze",
                    "--config",
                    trusted_cfg,
                    "--repo",
                    str(work),
                    "--base",
                    base_sha,
                    "--head",
                    pr_head_sha,
                ]
            )
            self.assertEqual(rc_an, 0)
            self.assertTrue(impact["needsDocUpdate"])
            self.assertIn("docs/atlas/cities/shuangjin/README.md", impact["candidateDocs"])
            beh = next(b for b in impact["verifiedBehavior"] if b["path"] == "tools/city/city_math.py")
            self.assertIn("compute_canal_berths", beh["addedFunctions"])

            # Step 2A.2 (Negative security test A): staged forbidden edits MUST be rejected and fully rolled back
            _write(work / "docs" / "decisions.md", "# Architecture Decisions\n\nWAIVED: SP-1-001\n")
            _write(work / "tools" / "city" / "city_math.py", "# tampered\n")
            _git(work, "add", "docs/decisions.md", "tools/city/city_math.py")
            rc_bad, verify_bad = _run_docs_cli(
                [
                    "verify-edits",
                    "--config",
                    trusted_cfg,
                    "--repo",
                    str(work),
                    "--base",
                    base_sha,
                    "--expected-head",
                    pr_head_sha,
                ]
            )
            self.assertEqual(rc_bad, 1)
            self.assertFalse(verify_bad["valid"])
            self.assertTrue(
                any(
                    f["path"] == "docs/decisions.md" and f["reason"] == "staged_index_changes_forbidden"
                    for f in verify_bad["forbiddenFiles"]
                )
            )
            # Prescribed Step 2A rollback clears BOTH index and working tree cleanly (no Step 2B leak)
            _git(work, "reset", "--hard", pr_head_sha)
            _git(work, "clean", "-fd")
            self.assertEqual(_git(work, "status", "--porcelain"), "")

            # Step 2A.2 (Negative security test B): rogue worker commit modifying C++ + valid doc edit -> rejected!
            _write(work / "Source" / "MurimCore" / "Private" / "CoreMath.cpp", '#include "CoreMath.h"\nint32 MurimAdd(int32 A, int32 B) { return 0; }\n')
            _git(work, "commit", "-q", "-am", "rogue worker commit")
            _write(work / "docs" / "atlas" / "cities" / "shuangjin" / "README.md", "# Shuangjin\n\nUpdated.\n")
            rc_rogue, verify_rogue = _run_docs_cli(
                [
                    "verify-edits",
                    "--config",
                    trusted_cfg,
                    "--repo",
                    str(work),
                    "--base",
                    base_sha,
                    "--expected-head",
                    pr_head_sha,
                ]
            )
            self.assertEqual(rc_rogue, 1)
            self.assertTrue(
                any(
                    f["path"] == "HEAD" and f["reason"] == "head_drift_unexpected_commit"
                    for f in verify_rogue["forbiddenFiles"]
                )
            )
            _git(work, "reset", "--hard", pr_head_sha)
            _git(work, "clean", "-fd")

            # Step 2A.2 (Positive path): doc worker updates allowed candidate living doc cleanly
            _write(
                work / "docs" / "atlas" / "cities" / "shuangjin" / "README.md",
                "# Shuangjin\n\nBaseline city design.\n\n## Canal Capacity\n\nCanal berth capacity is computed via `compute_canal_berths(length_m, beam_m)`.\n",
            )
            rc_ok, verify_ok = _run_docs_cli(
                [
                    "verify-edits",
                    "--config",
                    trusted_cfg,
                    "--repo",
                    str(work),
                    "--base",
                    base_sha,
                    "--expected-head",
                    pr_head_sha,
                ]
            )
            self.assertEqual(rc_ok, 0, verify_ok)
            self.assertTrue(verify_ok["valid"])
            self.assertEqual(verify_ok["allowedModifiedFiles"], ["docs/atlas/cities/shuangjin/README.md"])

            # Step 2A.3: Stage allowed doc, commit scoped with pipeline trailer, verify-commit, pre-push gates, WAL heartbeat, push, mark audit-commit
            _git(work, "add", "--", *verify_ok["allowedModifiedFiles"])
            _git(
                work,
                "commit",
                "-q",
                "-m",
                "docs(release-pipeline): update documentation for PR #110",
                "-m",
                "Release-Pipeline: release-pipeline",
                "--",
                *verify_ok["allowedModifiedFiles"],
            )
            doc_commit_sha = _git(work, "rev-parse", "HEAD")

            rc_vc, vcommit = _run_docs_cli(
                [
                    "verify-commit",
                    "--config",
                    trusted_cfg,
                    "--repo",
                    str(work),
                    "--base",
                    base_sha,
                    "--expected-parent",
                    pr_head_sha,
                    "--head",
                    "HEAD",
                ]
            )
            self.assertEqual(rc_vc, 0, vcommit)
            self.assertTrue(vcommit["valid"])
            self.assertEqual(vcommit["committedFiles"], ["docs/atlas/cities/shuangjin/README.md"])

            rc_pre, pre_gates = _run_gates_cli(
                [
                    "security-privacy",
                    "repo-hygiene",
                    "--repo",
                    str(work),
                    "--base",
                    base_sha,
                    "--head",
                    doc_commit_sha,
                    "--decisions",
                    trusted_decisions,
                    "--jobs",
                    "auto",
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc_pre, EXIT_PASS, pre_gates)

            hb = _run_state_cli(
                [
                    "heartbeat",
                    "--config",
                    trusted_cfg,
                    "--state",
                    str(state_file),
                    "--pr",
                    "110",
                    "--lease-token",
                    lease_token,
                    "--pending-push-sha",
                    doc_commit_sha,
                ]
            )
            self.assertTrue(hb["refreshed"])
            _git(work, "push", "-q", "origin", "HEAD:refs/heads/feat/canal-capacity")

            mk_audit = _run_state_cli(
                [
                    "mark",
                    "--config",
                    trusted_cfg,
                    "--state",
                    str(state_file),
                    "--pr",
                    "110",
                    "--sha",
                    doc_commit_sha,
                    "--status",
                    "audit-commit",
                    "--lease-token",
                    lease_token,
                ]
            )
            self.assertFalse(mk_audit["staleLeaseRejected"])

            # Step 3C: Final-SHA re-verification PASS on doc_commit_sha
            rc_3c, gates_3c = _run_gates_cli(
                [
                    "--preset",
                    "unified-pr",
                    "--repo",
                    str(work),
                    "--base",
                    base_sha,
                    "--head",
                    doc_commit_sha,
                    "--decisions",
                    trusted_decisions,
                    "--jobs",
                    "auto",
                    "--format",
                    "json",
                ]
            )
            self.assertEqual(rc_3c, EXIT_PASS, gates_3c)

            # Verify fast-skip if re-analyzed on just the doc commit itself (doc-only clean diff)
            rc_skip, skip_impact = _run_docs_cli(
                [
                    "analyze",
                    "--config",
                    trusted_cfg,
                    "--repo",
                    str(work),
                    "--base",
                    pr_head_sha,
                    "--head",
                    doc_commit_sha,
                ]
            )
            self.assertEqual(rc_skip, 0)
            self.assertFalse(skip_impact["needsDocUpdate"])
            self.assertEqual(skip_impact["reason"], "docs_only_clean")

            # Verify Step 2A/2B SKILL.md PowerShell clean-worktree guard never calls .Trim() on null git status
            skill_txt = (REPO_ROOT / ".agents" / "skills" / "release-pipeline" / "SKILL.md").read_text(encoding="utf-8")
            self.assertNotIn("(git status --porcelain).Trim()", skill_txt)
            if os.name == "nt" and shutil.which("powershell"):
                ps_clean = subprocess.run(
                    [
                        "powershell",
                        "-NoProfile",
                        "-Command",
                        "$ErrorActionPreference='Stop'; "
                        "$st = @(git status --porcelain); "
                        "if ($LASTEXITCODE -ne 0 -or $st.Count -gt 0) { throw 'dirty' }",
                    ],
                    cwd=str(work),
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=30,
                )
                self.assertEqual(ps_clean.returncode, 0, msg=ps_clean.stderr)

            # Clean Step 4 release
            mk_done = _run_state_cli(
                [
                    "mark",
                    "--config",
                    trusted_cfg,
                    "--state",
                    str(state_file),
                    "--pr",
                    "110",
                    "--sha",
                    pr_head_sha,
                    "--status",
                    "completed",
                    "--lease-token",
                    lease_token,
                ]
            )
            self.assertFalse(mk_done["staleLeaseRejected"])


if __name__ == "__main__":
    unittest.main()
