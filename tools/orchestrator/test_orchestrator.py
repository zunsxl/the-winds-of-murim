#!/usr/bin/env python3
"""Unit tests for tools/orchestrator/{common,watchdog,build_ticket_brief,dispatch,audit}.py."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import audit as orch_audit  # noqa: E402
import build_ticket_brief as btb  # noqa: E402
import common as orch_common  # noqa: E402
import dispatch as orch_dispatch  # noqa: E402
import pipeline as orch_pipeline  # noqa: E402
import watchdog as orch_wd  # noqa: E402


class TestCommonBoundaries(unittest.TestCase):
    def test_boundary_matching_and_braces(self) -> None:
        patterns = ["VERSION", "Source/MurimGame/{Public,Private}/Core/", "Content/Data/*.json"]
        self.assertTrue(orch_common.matches_boundary("VERSION", patterns))
        self.assertTrue(orch_common.matches_boundary("Source/MurimGame/Public/Core/Clock.h", patterns))
        self.assertTrue(orch_common.matches_boundary("Source/MurimGame/Private/Core/Clock.cpp", patterns))
        self.assertTrue(orch_common.matches_boundary("Content/Data/WeatherConfig.json", patterns))
        self.assertFalse(orch_common.matches_boundary("Content/Data/WeatherConfig.csv", patterns))
        self.assertFalse(orch_common.matches_boundary("Source/MurimGame/Private/UI/Hud.cpp", patterns))

    def test_overlap_detection(self) -> None:
        self.assertTrue(orch_common.find_boundary_overlaps(["Source/MurimGame/"], ["Source/MurimGame/Private/UI/"]))
        self.assertTrue(orch_common.find_boundary_overlaps(["Content/Data/*.json"], ["Content/Data/WeatherConfig.json"]))
        self.assertFalse(orch_common.find_boundary_overlaps(["Content/Data/*.json"], ["Content/Data/*.csv"]))
        self.assertFalse(orch_common.find_boundary_overlaps(["Source/MurimCore/"], ["Staging/Terrain/"]))
        # Disjoint filename-prefix globs and sibling directories must not false-overlap.
        self.assertFalse(orch_common.find_boundary_overlaps(["Staging/City/Catalog*"], ["Staging/City/Rooms/"]))
        self.assertFalse(orch_common.find_boundary_overlaps(["Content/Data/SJ_Buildings*.json"], ["Content/Data/SJ_Water*.json"]))
        self.assertFalse(orch_common.find_boundary_overlaps(["Staging/Meshes/*_D.png"], ["Staging/Meshes/*_H.png"]))
        self.assertFalse(orch_common.find_boundary_overlaps(["Staging/City/Cat"], ["Staging/City/Catalog*"]))
        # True overlapping globs remain conservatively detected.
        self.assertTrue(orch_common.find_boundary_overlaps(["Staging/City/Catalog*"], ["Staging/City/"]))
        self.assertTrue(orch_common.find_boundary_overlaps(["Staging/City/Catalog*"], ["Staging/City/Catalog/sub.json"]))
        self.assertTrue(orch_common.find_boundary_overlaps(["Staging/Meshes/*_D.png"], ["Staging/Meshes/Sub/"]))

    def test_role_route_defaults_match_pi_profiles(self) -> None:
        for role_key in ("designer", "technical-artist"):
            route = orch_common.ROLE_ROUTES[role_key]
            self.assertEqual(route.pi_provider, "openai-codex")
            self.assertEqual(route.pi_model, "gpt-6.3-astra")
            self.assertEqual(route.pi_thinking, "high")
            prof = json.loads((REPO_ROOT / ".pi" / "profiles" / f"{role_key}.json").read_text(encoding="utf-8"))
            self.assertEqual(prof["defaultProvider"], "openai-codex")
            self.assertEqual(prof["defaultModel"], "gpt-6.3-astra")
            self.assertEqual(prof["defaultThinkingLevel"], "high")
        impl = orch_common.ROLE_ROUTES["implementer"]
        self.assertEqual((impl.pi_provider, impl.pi_model, impl.pi_thinking), ("antigravity", "gemini-4-hydrogen", "high"))


class TestTicketBriefSlicer(unittest.TestCase):
    def test_parse_v016_spec_dag_and_ranges(self) -> None:
        spec = REPO_ROOT / "docs" / "specs" / "v0.1.6-technical-spec.md"
        tickets = {t.ticket_id: t for t in btb.parse_technical_spec_tickets(spec)}
        self.assertEqual(len(tickets), 7)
        self.assertEqual(tickets["ARCH-004"].depends_on, ["ARCH-002", "ARCH-003"])
        self.assertEqual(len(tickets["ARCH-001"].art_ids), 5)
        self.assertIn("T-CORE-14", tickets["ARCH-001"].checks)
        self.assertIn("tests/playtest/scripts/PT-22.json", tickets["ARCH-006"].owns)
        self.assertEqual(len(tickets["ARCH-006"].owns), 23)

    def test_brief_size_reduction_and_content(self) -> None:
        spec = REPO_ROOT / "docs" / "specs" / "v0.1.6-technical-spec.md"
        brief = btb.build_ticket_brief_markdown(REPO_ROOT, spec, "ARCH-002")
        raw_bytes = spec.stat().st_size + (REPO_ROOT / "docs" / "decisions.md").stat().st_size
        self.assertLess(len(brief.encode("utf-8")), raw_bytes * 0.25)
        self.assertIn("ARCH-002", brief)
        self.assertIn("ART-015", brief)
        self.assertIn("DEC-083", brief)
        self.assertIn("LINT-ART-01", brief)
        self.assertNotIn("### ART-001 —", brief)

    def test_cold_art_review_brief_marks_independence(self) -> None:
        spec = REPO_ROOT / "docs" / "specs" / "v0.1.6-technical-spec.md"
        brief = btb.build_review_brief_markdown(REPO_ROOT, spec, "art-review")
        self.assertIn("COLD INDEPENDENCE", brief)
        self.assertIn("visual-review.md", brief)


class TestDispatchDagAndWait(unittest.TestCase):
    def test_dag_unlocks_arch004_while_arch001_active(self) -> None:
        spec = REPO_ROOT / "docs" / "specs" / "v0.1.6-technical-spec.md"
        tickets = btb.parse_technical_spec_tickets(spec)
        tmap = {t.ticket_id: t for t in tickets}
        plan = orch_dispatch.compute_dag_plan(
            tickets,
            merged_ids={"ARCH-002", "ARCH-003"},
            active_ids={"ARCH-001"},
            active_boundaries={"ARCH-001": tmap["ARCH-001"].owns},
            active_hw_busy=True,
        )
        self.assertEqual(plan["spec_same_group_overlaps"], [])
        ready_ids = [r["ticket_id"] for r in plan["ready"]]
        self.assertEqual(ready_ids, ["ARCH-004"])
        self.assertEqual(plan["next_wave"][0]["recommended_hardware_flag"], "DEFERRED")

    def test_lfs_mode_auto_selection(self) -> None:
        self.assertEqual(orch_dispatch.decide_lfs_mode("auto", "code-reviewer", "HEADLESS_FAST", ["Source/"]), "selective")
        self.assertEqual(orch_dispatch.decide_lfs_mode("auto", "art-reviewer", "READ_ONLY_REVIEW", []), "selective")
        self.assertEqual(orch_dispatch.decide_lfs_mode("auto", "implementer", "HEADLESS_FAST", ["Source/MurimCore/"]), "selective")
        self.assertEqual(
            orch_dispatch.decide_lfs_mode("auto", "implementer", "HEADLESS_FAST", ["Source/MurimCore/", "Content/Data/ShuangjinBounds.json"]),
            "selective",
        )
        self.assertEqual(orch_dispatch.decide_lfs_mode("auto", "implementer", "HEADLESS_FAST", ["Content/Environment/Shuangjin/"]), "full")
        self.assertEqual(orch_dispatch.decide_lfs_mode("auto", "technical-artist", "ENGINE_BUILD_IMPORT", ["Content/Core/"]), "full")

    def test_dag_incomparable_overlaps_detect_cross_group_conflicts(self) -> None:
        t1 = btb.TicketSpec(
            ticket_id="ARCH-001",
            title="Seed",
            owner="Implementer",
            role_key="implementer",
            scope_text="",
            depends_on=[],
            owns=["Content/Data/Shuangjin.json", "quality-gates/tests/test_gates.py"],
            group="1",
        )
        t2 = btb.TicketSpec(
            ticket_id="ARCH-002",
            title="Designer",
            owner="Designer",
            role_key="designer",
            scope_text="",
            depends_on=[],
            owns=["ArtSource/Concepts_2D/Shuangjin/"],
            shared_edits=["quality-gates/tests/test_gates.py"],
            group="2",
        )
        t3 = btb.TicketSpec(
            ticket_id="ARCH-003",
            title="Ordered consumer",
            owner="Implementer",
            role_key="implementer",
            scope_text="",
            depends_on=["ARCH-001"],
            owns=["Source/MurimGame/Automation/"],
            shared_edits=["quality-gates/tests/test_gates.py"],
            group="3",
        )
        plan = orch_dispatch.compute_dag_plan([t1, t2, t3], set(), set(), {})
        self.assertEqual(plan["spec_same_group_overlaps"], [])
        pairs = [tuple(item["tickets"]) for item in plan["spec_dag_incomparable_overlaps"]]
        # ARCH-001 & ARCH-002 (and ARCH-002 & ARCH-003) are cross-group & incomparable -> flagged;
        # ARCH-001 & ARCH-003 are ordered via depends_on -> NOT flagged.
        self.assertIn(("ARCH-001", "ARCH-002"), pairs)
        self.assertIn(("ARCH-002", "ARCH-003"), pairs)
        self.assertNotIn(("ARCH-001", "ARCH-003"), pairs)

    def test_wait_any_returns_on_first_exit_marker(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            active = root / "Saved" / "Logs" / "orchestrator" / "active"
            active.mkdir(parents=True)
            orch_common.atomic_write_json(active / "ARCH-002.exit.json", {"run_id": "r2", "exit_code": 0})
            orch_common.atomic_write_json(active / "ARCH-001.json", {"ticket_id": "ARCH-001", "pid": 999999})
            with mock.patch.object(orch_dispatch, "pid_alive", return_value=True):
                with mock.patch("sys.stdout") as fake_out:
                    buf: list[str] = []
                    fake_out.write.side_effect = buf.append
                    rc = orch_dispatch.main(
                        ["wait", "--repo-root", str(root), "--tickets", "ARCH-001,ARCH-002", "--any", "--timeout", "2", "--poll-sec", "0.25"]
                    )
            self.assertEqual(rc, 0)
            parsed = json.loads("".join(buf))
            self.assertIn("ARCH-002", parsed["completed"])
            self.assertEqual(parsed["still_running"], ["ARCH-001"])


class TestWatchdogV51(unittest.TestCase):
    def test_harness_process_classification(self) -> None:
        self.assertTrue(orch_wd.is_agent_harness_proc("agy", "agy acp"))
        self.assertTrue(orch_wd.is_agent_harness_proc("pi", "pi -p"))
        self.assertTrue(orch_wd.is_agent_harness_proc("pi-profile", "pi-profile implementer -- -p"))
        self.assertTrue(orch_wd.is_agent_harness_proc("node", "node /usr/local/bin/pi-profile implementer -- -p"))
        self.assertTrue(orch_wd.is_agent_harness_proc("node", "node /opt/pi/dist/pi.js -p"))
        self.assertFalse(orch_wd.is_agent_harness_proc("python3", "python3 tools/art/lint_art.py"))
        self.assertFalse(orch_wd.is_agent_harness_proc("node", "node scripts/build_docs.js"))

    def test_quarantine_corrupt_meta_and_acp_patterns(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            wd = orch_wd.WatchdogDaemon(repo_root=root, interval_sec=5)
            wd.active_dir.mkdir(parents=True)
            (wd.active_dir / "BROKEN.json").write_text("{not valid json", encoding="utf-8")
            loaded = wd._load_active_tickets()
            self.assertEqual(loaded, [])
            self.assertTrue((wd.active_dir / "BROKEN.json.bad").is_file())

            log_file = root / "child.log"
            log_file.write_text("line1\nError: Official agy CLI not found\n", encoding="utf-8")
            alerts = wd._scan_log_tail("ARCH-001", log_file, {}, time.time())
            self.assertIn("ALERT_PATTERN:ACP_ENV_BLOCKER", alerts)

    def test_split_harness_excludes_pi_from_worker_cpu(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            wd = orch_wd.WatchdogDaemon(repo_root=Path(td), interval_sec=5)
            tree = {
                100: {"pid": 100, "comm": "python3", "state": "S", "ppid": 1, "pgid": 100, "utime": 5, "stime": 1, "starttime": 1},
                101: {"pid": 101, "comm": "node", "state": "S", "ppid": 100, "pgid": 100, "utime": 50, "stime": 5, "starttime": 2},
                102: {"pid": 102, "comm": "agy", "state": "S", "ppid": 101, "pgid": 100, "utime": 40, "stime": 4, "starttime": 3},
                103: {"pid": 103, "comm": "clang", "state": "R", "ppid": 101, "pgid": 100, "utime": 90, "stime": 10, "starttime": 4},
            }
            cmdlines = {101: "node /usr/bin/pi -p", 102: "agy acp", 103: "clang -c foo.cpp"}
            with mock.patch.object(orch_wd, "read_proc_cmdline", side_effect=lambda p: cmdlines.get(p, "")):
                harness, workers = wd._split_harness_and_workers(100, tree)
            self.assertEqual(sorted(harness), [100, 101, 102])
            self.assertEqual(list(workers.keys()), [103])


class TestAuditAndMerge(unittest.TestCase):
    def _init_temp_repo(self, root: Path) -> str:
        subprocess.run(["git", "init", "-b", "v0.2.0-impl", str(root)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
        (root / ".gitignore").write_text("Saved/\n.env.local\n", encoding="utf-8")
        (root / "Source").mkdir()
        (root / "Source" / "ok.cpp").write_text("// init\n", encoding="utf-8")
        (root / "Other").mkdir()
        (root / "Other" / "nope.txt").write_text("init\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(root), "add", "."], check=True)
        subprocess.run(["git", "-C", str(root), "commit", "-m", "init"], check=True, stdout=subprocess.DEVNULL)
        return subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()

    def test_audit_pass_fail_and_merge(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            repo = base / "repo"
            repo.mkdir()
            base_sha = self._init_temp_repo(repo)
            wt = base / "twom-ARCH-001"
            subprocess.run(["git", "-C", str(repo), "worktree", "add", "-b", "v0.2.0-impl-ARCH-001", str(wt), base_sha], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            (wt / "Source" / "ok.cpp").write_text("// updated\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(wt), "add", "Source/ok.cpp"], check=True)
            subprocess.run(["git", "-C", str(wt), "commit", "-m", "ARCH-001 edit"], check=True, stdout=subprocess.DEVNULL)

            log_file = repo / "Saved" / "Logs" / "orchestrator" / "v0.2.0" / "ARCH-001.log"
            orch_common.atomic_write_text(log_file, "## Completion Report\n- Verification Results: PASS\n")
            orch_common.atomic_write_json(
                repo / "Saved" / "Logs" / "orchestrator" / "active" / "ARCH-001.exit.json",
                {"run_id": "r1", "exit_code": 0, "log_file": str(log_file)},
            )

            pass_res = orch_audit.run_ticket_audit(
                orch_audit.AuditConfig(repo, wt, base_sha, "ARCH-001", "implementer", ["Source/"], [])
            )
            self.assertTrue(pass_res.passed, pass_res.failures)

            # Out-of-bounds edit fails audit
            (wt / "Other" / "nope.txt").write_text("bad\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(wt), "add", "Other/nope.txt"], check=True)
            subprocess.run(["git", "-C", str(wt), "commit", "-m", "bad edit"], check=True, stdout=subprocess.DEVNULL)
            fail_res = orch_audit.run_ticket_audit(
                orch_audit.AuditConfig(repo, wt, base_sha, "ARCH-001", "implementer", ["Source/"], [])
            )
            self.assertFalse(fail_res.passed)
            self.assertTrue(any("Out-of-bounds" in f for f in fail_res.failures))

            # Reset bad commit and test clean merge + prune
            subprocess.run(["git", "-C", str(wt), "reset", "--hard", "HEAD~1"], check=True, stdout=subprocess.DEVNULL)
            rc = orch_audit.main(
                [
                    "merge",
                    "--repo-root",
                    str(repo),
                    "--integration-branch",
                    "v0.2.0-impl",
                    "--ticket-branch",
                    "v0.2.0-impl-ARCH-001",
                    "--worktree",
                    str(wt),
                    "--ticket",
                    "ARCH-001",
                ]
            )
            self.assertEqual(rc, 0)
            self.assertFalse(wt.exists())

    def test_clean_code_reviewer_approved_without_commits_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            repo = base / "repo"
            repo.mkdir()
            base_sha = self._init_temp_repo(repo)
            log_file = repo / "Saved" / "Logs" / "orchestrator" / "v0.2.0" / "CODE-REVIEW.log"
            orch_common.atomic_write_text(log_file, "## Verdict & Scope\nAPPROVED — 0 findings.\n")
            orch_common.atomic_write_json(
                repo / "Saved" / "Logs" / "orchestrator" / "active" / "CODE-REVIEW.exit.json",
                {"run_id": "rcr", "exit_code": 0, "log_file": str(log_file)},
            )
            res = orch_audit.run_ticket_audit(
                orch_audit.AuditConfig(repo, repo, base_sha, "CODE-REVIEW", "code-reviewer", ["Source/"], [])
            )
            self.assertTrue(res.passed, res.failures)

    def test_premature_exit_and_baseline_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            repo = base / "repo"
            repo.mkdir()
            base_sha = self._init_temp_repo(repo)
            wt = base / "twom-ARCH-002"
            subprocess.run(["git", "-C", str(repo), "worktree", "add", "-b", "v0.2.0-impl-ARCH-002", str(wt), base_sha], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            (wt / "tests" / "playtest" / "baselines").mkdir(parents=True)
            (wt / "tests" / "playtest" / "baselines" / "PT-01.png").write_bytes(b"png")
            subprocess.run(["git", "-C", str(wt), "add", "tests/playtest/baselines/PT-01.png"], check=True)
            subprocess.run(["git", "-C", str(wt), "commit", "-m", "baseline touch"], check=True, stdout=subprocess.DEVNULL)

            log_file = repo / "Saved" / "Logs" / "orchestrator" / "v0.2.0" / "ARCH-002.log"
            orch_common.atomic_write_text(log_file, "root agent idle; waiting for input\n")
            orch_common.atomic_write_json(
                repo / "Saved" / "Logs" / "orchestrator" / "active" / "ARCH-002.exit.json",
                {"run_id": "r2", "exit_code": 0, "log_file": str(log_file)},
            )
            res = orch_audit.run_ticket_audit(
                orch_audit.AuditConfig(repo, wt, base_sha, "ARCH-002", "designer", ["tests/playtest/baselines/"], [])
            )
            self.assertFalse(res.passed)
            self.assertTrue(any("PREMATURE_EXIT_INCOMPLETE" in f for f in res.failures))
            self.assertTrue(any("Unauthorized baseline" in f for f in res.failures))

            orch_common.atomic_write_text(log_file, "## Completion Report\nBaseline promoted.\n")
            allowed_res = orch_audit.run_ticket_audit(
                orch_audit.AuditConfig(
                    repo, wt, base_sha, "ARCH-002", "designer", ["tests/playtest/baselines/"], [], allow_baselines=True
                )
            )
            self.assertTrue(allowed_res.passed, allowed_res.failures)


class TestPipelineAndSpecModelOverrides(unittest.TestCase):
    def test_parse_spec_model_overrides_and_precedence(self) -> None:
        spec_text = """
# v0.3.0 Spec
**Status:** Approved

## Workflow Model Overrides

| Role | Provider | Model | Thinking |
| :--- | :--- | :--- | :--- |
| Software Architect | openai-codex | gpt-6.3-astra | high |
| Orchestrator | antigravity | gemini-4-neon | default |
| Implementer | antigravity | claude-opus-5-5 | medium |
"""
        parsed = orch_common.parse_spec_model_overrides(spec_text)
        self.assertEqual(parsed["software-architect"], {"provider": "openai-codex", "model": "gpt-6.3-astra", "thinking": "high"})
        self.assertEqual(parsed["orchestrator"], {"provider": "antigravity", "model": "gemini-4-neon"})
        self.assertEqual(parsed["implementer"], {"provider": "antigravity", "model": "claude-opus-5-5", "thinking": "medium"})

        effective, _ = orch_pipeline.compute_effective_overrides(
            spec_text,
            ui_overrides={"orchestrator": {"provider": "openai-codex", "model": "gpt-6.3-astra", "thinking": "medium"}},
        )
        # UI override wins over spec
        self.assertEqual(effective["orchestrator"]["provider"], "openai-codex")
        self.assertEqual(effective["orchestrator"]["source"], "custom")
        # Spec override wins over default
        self.assertEqual(effective["software-architect"]["model"], "gpt-6.3-astra")
        self.assertEqual(effective["software-architect"]["source"], "spec")
        # Unspecified role reverts to default
        self.assertEqual(effective["technical-artist"]["provider"], "openai-codex")
        self.assertEqual(effective["technical-artist"]["model"], "gpt-6.3-astra")
        self.assertEqual(effective["technical-artist"]["source"], "default")

    def test_load_run_overrides_and_resolve_role_routing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ov_path = root / "Saved" / "Logs" / "orchestrator" / "v0.3.0" / "run-overrides.json"
            orch_common.atomic_write_json(
                ov_path,
                {"roles": {"implementer": {"provider": "antigravity", "model": "claude-opus-5-5", "thinking": "medium"}}},
            )
            loaded = orch_common.load_run_overrides(root, "v0.3.0")
            self.assertEqual(
                orch_common.resolve_role_routing("implementer", run_overrides=loaded),
                ("antigravity", "claude-opus-5-5", "medium"),
            )
            # Default precedence: run-overrides.json (UI/Spec) beats default CLI flags
            self.assertEqual(
                orch_common.resolve_role_routing("implementer", cli_model="gemini-4-hydrogen", run_overrides=loaded),
                ("antigravity", "claude-opus-5-5", "medium"),
            )
            # Explicit force_cli=True supersedes run-overrides.json
            self.assertEqual(
                orch_common.resolve_role_routing(
                    "implementer", cli_model="gemini-4-hydrogen", run_overrides=loaded, force_cli=True
                ),
                ("antigravity", "gemini-4-hydrogen", "medium"),
            )

    def test_verify_architect_handoff_requires_tickets_without_approval_gate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            wt = Path(td)
            spec = wt / "docs" / "specs" / "v0.3.0-technical-spec.md"
            spec.parent.mkdir(parents=True)
            spec.write_text("# v0.3.0 Technical Spec\nNo tickets yet.\n", encoding="utf-8")
            ok, msg = orch_pipeline.verify_architect_handoff(wt, "v0.3.0")
            self.assertFalse(ok)
            self.assertIn("Implementation Tickets", msg)

            # Passes directly without needing `Status: Approved` once tickets & gates are valid
            spec.write_text("# v0.3.0 Technical Spec\n\n## Implementation Tickets\n", encoding="utf-8")
            ok2, _ = orch_pipeline.verify_architect_handoff(wt, "v0.3.0")
            self.assertTrue(ok2)

    def test_architect_prompt_contains_delegated_decision_authority(self) -> None:
        prompt = orch_pipeline.build_architect_prompt(
            REPO_ROOT,
            "v0.3.0",
            "v0.3.0-spec",
            42,
            cold_review_cfg={"provider": "antigravity", "model": "gemini-4-neon", "thinking": "high"},
        )
        self.assertIn("DELEGATED PRODUCT / TRADEOFF AUTHORITY", prompt)
        self.assertIn("ARCHITECT-COLD-REVIEW", prompt)
        self.assertIn("dispatch.py plan", prompt)
        self.assertIn("antigravity/gemini-4-neon", prompt)
        self.assertIn("#42", prompt)

    def test_stage_stop_marks_exit_and_preserves_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            active = root / "Saved" / "Logs" / "orchestrator" / "active"
            active.mkdir(parents=True)
            log_p = root / "Saved" / "Logs" / "orchestrator" / "v0.3.0" / "ARCH-001.log"
            orch_common.atomic_write_text(log_p, "working...\n")
            orch_common.atomic_write_json(
                active / "ARCH-001.json",
                {"ticket_id": "ARCH-001", "run_id": "r1", "pid": 0, "pgid": 0, "log_file": str(log_p)},
            )
            with mock.patch.object(orch_pipeline, "_terminate_pgid"):
                rc = orch_pipeline.main(["stage-stop", "--repo-root", str(root), "--version", "v0.3.0", "--stage", "ARCH-001"])
            self.assertEqual(rc, 0)
            self.assertFalse((active / "ARCH-001.json").exists())
            exit_data = json.loads((active / "ARCH-001.exit.json").read_text(encoding="utf-8"))
            self.assertTrue(exit_data["stopped_by_user"])
            self.assertEqual(exit_data["exit_code"], -15)

    def test_stage_start_persists_override_and_dry_runs_architect(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            rc = orch_pipeline.main(
                [
                    "stage-start",
                    "--repo-root",
                    str(root),
                    "--version",
                    "v0.3.0",
                    "--stage",
                    "SOFTWARE-ARCHITECT",
                    "--mode",
                    "resume",
                    "--provider",
                    "openai-codex",
                    "--model",
                    "gpt-6.3-astra",
                    "--thinking",
                    "medium",
                    "--dry-run",
                ]
            )
            self.assertEqual(rc, 0)
            ov = orch_common.load_run_overrides(root, "v0.3.0")
            self.assertEqual(ov["software-architect"], {"provider": "openai-codex", "model": "gpt-6.3-astra", "thinking": "medium"})

    def test_executed_pi_profile_commands_match_configured_overrides_end_to_end(self) -> None:
        """Verify that user-configured per-role overrides are the exact flags executed by pi-profile."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "docs" / "specs").mkdir(parents=True)
            (root / "docs" / "specs" / "v0.9.0.md").write_text("# v0.9.0 Product Spec\n", encoding="utf-8")
            (root / "docs" / "specs" / "v0.9.0-technical-spec.md").write_text(
                "# v0.9.0 Technical Spec\n\n## Implementation Tickets\n", encoding="utf-8"
            )

            # Create an executable fake `pi-profile` shim that logs exact executed argv & ACP env vars
            shim_dir = root / "fake-bin"
            shim_dir.mkdir()
            exec_log = root / "pi-profile-execs.jsonl"
            shim = shim_dir / "pi-profile"
            shim.write_text(
                f"#!{sys.executable}\n"
                "import json, os, sys\n"
                "from pathlib import Path\n"
                f"log_p = Path({str(exec_log)!r})\n"
                "rec = {\n"
                "    'argv': sys.argv[1:],\n"
                "    'acp_auto': os.environ.get('ANTIGRAVITY_ACP_AUTO_APPROVE'),\n"
                "    'acp_mode': os.environ.get('ANTIGRAVITY_ACP_MODE'),\n"
                "    'ticket_env': os.environ.get('TWOM_WATCHDOG_TICKET'),\n"
                "}\n"
                "with log_p.open('a', encoding='utf-8') as fh:\n"
                "    fh.write(json.dumps(rec) + '\\n')\n"
                "print('[ARCHITECT-STEP] COLD-REVIEW: pass=1 status=PASS findings=0 summary=clean')\n",
                encoding="utf-8",
            )
            shim.chmod(0o755)

            # Default check: architect-cold-review defaults to antigravity / gemini-4-neon / high & read_only=True
            cr_route = orch_common.ROLE_ROUTES["architect-cold-review"]
            self.assertEqual((cr_route.pi_provider, cr_route.pi_model, cr_route.pi_thinking, cr_route.read_only), ("antigravity", "gemini-4-neon", "high", True))

            # Persist custom overrides for all pipeline roles
            custom_overrides = {
                "software-architect": {"provider": "openai-codex", "model": "gpt-6.3-astra", "thinking": "medium"},
                "architect-cold-review": {"provider": "antigravity", "model": "gemini-4-neon", "thinking": "high"},
                "orchestrator": {"provider": "google-ai-ultra", "model": "gemini-2.5-pro", "thinking": "low"},
                "implementer": {"provider": "openai-codex", "model": "gpt-6.3-astra", "thinking": "xhigh"},
                "technical-artist": {"provider": "antigravity", "model": "gemini-4-hydrogen", "thinking": "medium"},
                "character-artist": {"provider": "openai-codex", "model": "gpt-6.3-astra", "thinking": "low"},
                "designer": {"provider": "antigravity", "model": "gemini-4-neon", "thinking": "high"},
                "art-reviewer": {"provider": "openai-codex", "model": "gpt-6.3-astra", "thinking": "high"},
                "code-reviewer": {"provider": "antigravity", "model": "gemini-4-hydrogen", "thinking": "medium"},
            }
            orch_common.atomic_write_json(
                orch_pipeline.run_overrides_path(root, "v0.9.0"),
                {"version": "v0.9.0", "roles": custom_overrides, "sources": {k: "custom" for k in custom_overrides}},
            )

            patched_env = os.environ.copy()
            patched_env["PATH"] = f"{shim_dir}{os.pathsep}{patched_env.get('PATH', '')}"
            patched_env.pop("ANTIGRAVITY_ACP_AUTO_APPROVE", None)
            patched_env.pop("ANTIGRAVITY_ACP_MODE", None)

            with mock.patch.dict(os.environ, patched_env, clear=True):
                # 1. Execute ARCHITECT-COLD-REVIEW with default/configured antigravity/gemini-4-neon/high
                rc1 = orch_pipeline.main(
                    [
                        "stage-start",
                        "--repo-root",
                        str(root),
                        "--version",
                        "v0.9.0",
                        "--stage",
                        "ARCHITECT-COLD-REVIEW",
                        "--mode",
                        "start",
                    ]
                )
                self.assertEqual(rc1, 0)

                # 2. Switch ARCHITECT-COLD-REVIEW via CLI override to openai-codex/gpt-6.3-astra/low and resume
                rc2 = orch_pipeline.main(
                    [
                        "stage-start",
                        "--repo-root",
                        str(root),
                        "--version",
                        "v0.9.0",
                        "--stage",
                        "ARCHITECT-COLD-REVIEW",
                        "--mode",
                        "resume",
                        "--provider",
                        "openai-codex",
                        "--model",
                        "gpt-6.3-astra",
                        "--thinking",
                        "low",
                    ]
                )
                self.assertEqual(rc2, 0)

                # 3. Execute _run_stage_agent directly for SOFTWARE-ARCHITECT & ORCHESTRATOR using resolved overrides
                loaded = orch_common.load_run_overrides(root, "v0.9.0")
                for sid, rkey, allow_sub in [
                    ("SOFTWARE-ARCHITECT", "software-architect", True),
                    ("ORCHESTRATOR", "orchestrator", False),
                ]:
                    prov, mod, think = orch_common.resolve_role_routing(rkey, run_overrides=loaded)
                    rc, _ = orch_pipeline._run_stage_agent(
                        repo_root=root,
                        version="v0.9.0",
                        stage_id=sid,
                        role_key=rkey,
                        cwd=root,
                        branch="v0.9.0-spec",
                        base_sha="HEAD",
                        provider=prov,
                        model=mod,
                        thinking=think,
                        prompt_text="smoke test",
                        allow_subagent=allow_sub,
                    )
                    self.assertEqual(rc, 0)

            execs = [json.loads(ln) for ln in exec_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
            self.assertEqual(len(execs), 4)

            # Assert execution #1 (cold review on antigravity/gemini-4-neon/high, strictly read-only)
            a1 = execs[0]["argv"]
            self.assertEqual(a1[0], "software-architect")
            self.assertEqual(a1[a1.index("--provider") + 1], "antigravity")
            self.assertEqual(a1[a1.index("--model") + 1], "gemini-4-neon")
            self.assertEqual(a1[a1.index("--thinking") + 1], "high")
            self.assertEqual(a1[a1.index("--tools") + 1], "read,grep,find,ls")
            self.assertEqual(execs[0]["acp_auto"], "1")
            self.assertEqual(execs[0]["ticket_env"], "ARCHITECT-COLD-REVIEW")

            # Assert execution #2 (cold review switched to openai-codex/gpt-6.3-astra/low, NO ACP env leak)
            a2 = execs[1]["argv"]
            self.assertEqual(a2[a2.index("--provider") + 1], "openai-codex")
            self.assertEqual(a2[a2.index("--model") + 1], "gpt-6.3-astra")
            self.assertEqual(a2[a2.index("--thinking") + 1], "low")
            self.assertEqual(a2[a2.index("--tools") + 1], "read,grep,find,ls")
            self.assertIsNone(execs[1]["acp_auto"])

            # Assert execution #3 (SOFTWARE-ARCHITECT on openai-codex/gpt-6.3-astra/medium)
            a3 = execs[2]["argv"]
            self.assertEqual(a3[0], "software-architect")
            self.assertEqual(a3[a3.index("--provider") + 1], "openai-codex")
            self.assertEqual(a3[a3.index("--model") + 1], "gpt-6.3-astra")
            self.assertEqual(a3[a3.index("--thinking") + 1], "medium")
            self.assertNotIn("--tools", a3)

            # Assert execution #4 (ORCHESTRATOR on google-ai-ultra/gemini-2.5-pro/low, subagent excluded)
            a4 = execs[3]["argv"]
            self.assertEqual(a4[0], "orchestrator")
            self.assertEqual(a4[a4.index("--provider") + 1], "google-ai-ultra")
            self.assertEqual(a4[a4.index("--model") + 1], "gemini-2.5-pro")
            self.assertEqual(a4[a4.index("--thinking") + 1], "low")
            self.assertEqual(a4[a4.index("--exclude-tools") + 1], "subagent")

            # 4. Verify dispatch.py resolves and builds exact pi-profile commands for every ticket & review role
            loaded_after = orch_common.load_run_overrides(root, "v0.9.0")
            for role_key in ("implementer", "technical-artist", "character-artist", "designer", "art-reviewer", "code-reviewer"):
                expected = custom_overrides[role_key]
                # Even if CLI passes stale defaults without force_cli, run-overrides.json MUST win
                prov, mod, think = orch_common.resolve_role_routing(
                    role_key,
                    cli_provider="wrong-provider",
                    cli_model="wrong-model",
                    cli_thinking="off",
                    run_overrides=loaded_after,
                    force_cli=False,
                )
                self.assertEqual((prov, mod, think), (expected["provider"], expected["model"], expected["thinking"]))
                role_obj = orch_common.ROLE_ROUTES[role_key]
                ctx = orch_dispatch.LaunchContext(
                    repo_root=root,
                    ticket_id=f"T-{role_key}",
                    run_id=f"T-{role_key}-1",
                    version="v0.9.0",
                    role=role_obj,
                    mode="ticket",
                    base_sha="HEAD",
                    branch="v0.9.0-impl",
                    worktree=root,
                    profile_name="HEADLESS_FAST",
                    hardware_flag="DEFERRED",
                    owns=[],
                    shared_edits=[],
                    lfs_mode="none",
                    brief_path=root / "brief.md",
                    log_path=root / "run.log",
                    verify_cmd="",
                    gate_cmd="",
                    runtime="pi-profile",
                    provider=prov,
                    model=mod,
                    thinking=think,
                    mirror_dir="",
                    attempt=1,
                    release_tier="Tier 2: Production",
                    tech_spec_rel="docs/specs/v0.9.0-technical-spec.md",
                    prod_spec_rel="docs/specs/v0.9.0.md",
                    extra_instructions="",
                )
                cmd = orch_dispatch.build_dispatch_command(ctx, root / "prompt.txt")
                self.assertEqual(cmd[0], "pi-profile")
                self.assertEqual(cmd[1], role_obj.profile_name)
                self.assertEqual(cmd[cmd.index("--provider") + 1], expected["provider"])
                self.assertEqual(cmd[cmd.index("--model") + 1], expected["model"])
                self.assertEqual(cmd[cmd.index("--thinking") + 1], expected["thinking"])
                if role_obj.read_only:
                    self.assertEqual(cmd[cmd.index("--tools") + 1], "read,grep,find,ls")

    def test_worktree_resolves_primary_repo_runtime_dir_for_overrides(self) -> None:
        """Linked git worktrees must resolve Saved/Logs/orchestrator to the primary repo root."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            main_repo = root / "main-repo"
            main_repo.mkdir()
            subprocess.run(["git", "-C", str(main_repo), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(main_repo), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(main_repo), "config", "user.email", "test@example.com"], check=True)
            (main_repo / "README.md").write_text("hi\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(main_repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(main_repo), "commit", "-q", "-m", "init"], check=True)

            wt_dir = root / "wt-spec"
            subprocess.run(
                ["git", "-C", str(main_repo), "worktree", "add", "-q", "-b", "v0.9.9-spec", str(wt_dir)],
                check=True,
            )
            try:
                self.assertEqual(orch_common.resolve_primary_repo_root(wt_dir), main_repo.resolve())
                self.assertEqual(
                    orch_common.orchestrator_runtime_dir(wt_dir),
                    main_repo.resolve() / "Saved" / "Logs" / "orchestrator",
                )
            finally:
                subprocess.run(["git", "-C", str(main_repo), "worktree", "remove", "--force", str(wt_dir)], check=False)

    def test_pm_start_runs_cold_review_then_pm_gates_and_architect_handoff(self) -> None:
        """Starting PRODUCT-MANAGER runs read-only PM-COLD-REVIEW first, passes findings to PM, runs gates, then hands off to Software Architect."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "docs" / "specs").mkdir(parents=True)
            (repo / "agents").mkdir(parents=True)
            (repo / "docs" / "specs" / "v0.9.5.md").write_text("# v0.9.5 Product Spec\n", encoding="utf-8")
            (repo / "docs" / "specs" / "v0.9.5-technical-spec.md").write_text(
                "# v0.9.5 Tech Spec\n\n## Implementation Tickets\n", encoding="utf-8"
            )
            (repo / "agents" / "product-manager.md").write_text("# PM\n", encoding="utf-8")
            (repo / "agents" / "software-architect.md").write_text("# Architect\n", encoding="utf-8")
            (repo / "agents" / "orchestrator.md").write_text("# Orchestrator\n", encoding="utf-8")

            calls: list[dict[str, object]] = []
            ver_dir = repo / "Saved" / "Logs" / "orchestrator" / "v0.9.5"
            ver_dir.mkdir(parents=True)

            def fake_run_stage_agent(**kwargs):
                sid = kwargs["stage_id"]
                calls.append(dict(kwargs))
                log_p = ver_dir / f"{sid}-{len(calls)}.log"
                if sid == "PM-COLD-REVIEW":
                    log_p.write_text(
                        "=== ORCHESTRATOR CHILD DISPATCH ===\n"
                        "Ticket ID: PM-COLD-REVIEW\n"
                        "===================================\n"
                        "1. [P1] Add missing river dock edge case to docs/specs/v0.9.5.md.\n"
                        "[PM-STEP] COLD-REVIEW: pass=1 status=FINDINGS findings=1 summary=Missing dock edge case\n"
                        "=== ORCHESTRATOR CHILD EXIT code=0 utc=2026-12-13T18:00:00Z ===\n",
                        encoding="utf-8",
                    )
                elif sid == "ARCHITECT-COLD-REVIEW":
                    log_p.write_text(
                        "=== ORCHESTRATOR CHILD DISPATCH ===\n"
                        "Ticket ID: ARCHITECT-COLD-REVIEW\n"
                        "===================================\n"
                        "1. [P1] Clarify ARCH-002 file ownership boundary in docs/specs/v0.9.5-technical-spec.md.\n"
                        "[ARCHITECT-STEP] COLD-REVIEW: pass=1 status=FINDINGS findings=1 summary=Clarify ARCH-002 owns\n"
                        "=== ORCHESTRATOR CHILD EXIT code=0 utc=2026-12-13T18:02:00Z ===\n",
                        encoding="utf-8",
                    )
                else:
                    log_p.write_text(
                        "=== ORCHESTRATOR CHILD DISPATCH ===\n"
                        "===================================\n"
                        "OK\n"
                        "=== ORCHESTRATOR CHILD EXIT code=0 utc=2026-12-13T18:01:00Z ===\n",
                        encoding="utf-8",
                    )
                if kwargs.get("state_cb"):
                    kwargs["state_cb"](12345, 12345, str(log_p), f"{sid}-run-{len(calls)}")
                return 0, log_p

            args = orch_pipeline.argparse.Namespace(
                repo_root=repo,
                version="v0.9.5",
                stage="PRODUCT-MANAGER",
                mode="start",
                branch="v0.9.5-spec",
                pr=21,
                role="product-manager",
                provider="",
                model="",
                thinking="",
                dry_run=False,
            )

            with (
                mock.patch.object(orch_pipeline, "find_repo_root", return_value=repo),
                mock.patch.object(orch_pipeline, "_read_spec_text_from_ref", return_value="# v0.9.5\n"),
                mock.patch.object(orch_pipeline, "_ensure_watchdog"),
                mock.patch.object(orch_pipeline, "_prepare_spec_worktree", return_value=(repo, "abc123")),
                mock.patch.object(orch_pipeline, "_cleanup_spec_worktree"),
                mock.patch.object(orch_pipeline, "run_git"),
                mock.patch.object(orch_pipeline, "_run_stage_agent", side_effect=fake_run_stage_agent),
                mock.patch.object(orch_pipeline, "verify_pm_handoff", return_value=(True, "quality gates PASS")) as mock_pm_gate,
                mock.patch.object(orch_pipeline, "verify_architect_handoff", return_value=(True, "arch gates PASS")),
                mock.patch.object(orch_pipeline, "_sync_spec_worktree_to_pr", return_value=(True, "Synced")) as mock_sync_pr,
                mock.patch.object(
                    orch_pipeline,
                    "load_stage_auto_start",
                    return_value={"PRODUCT-MANAGER": True, "SOFTWARE-ARCHITECT": True, "ORCHESTRATOR": True},
                ),
            ):
                rc = orch_pipeline.cmd_stage_start(args)

            self.assertEqual(rc, 0)
            self.assertEqual(
                [c["stage_id"] for c in calls],
                [
                    "PM-COLD-REVIEW",
                    "PRODUCT-MANAGER",
                    "SOFTWARE-ARCHITECT",
                    "ARCHITECT-COLD-REVIEW",
                    "SOFTWARE-ARCHITECT",
                    "ORCHESTRATOR",
                ],
            )
            pm_cold_call, pm_call, arch_draft_call, arch_cold_call, arch_triage_call = calls[:5]
            self.assertEqual(pm_cold_call["role_key"], "pm-cold-review")
            self.assertTrue(orch_common.ROLE_ROUTES["pm-cold-review"].read_only)
            self.assertFalse(pm_cold_call["allow_subagent"])
            self.assertEqual(pm_call["role_key"], "product-manager")
            self.assertFalse(pm_call["allow_subagent"])
            self.assertIn("Add missing river dock edge case", str(pm_call["prompt_text"]))
            self.assertIn("quality-gates/run_gates.py product-spec art-inventory", str(pm_call["prompt_text"]))
            self.assertIn("do not spawn remediation tasks", str(pm_call["prompt_text"]).lower())

            self.assertEqual(arch_draft_call["role_key"], "software-architect")
            self.assertFalse(arch_draft_call["allow_subagent"])
            self.assertEqual(arch_cold_call["role_key"], "architect-cold-review")
            self.assertTrue(orch_common.ROLE_ROUTES["architect-cold-review"].read_only)
            self.assertFalse(arch_cold_call["allow_subagent"])
            self.assertEqual(arch_triage_call["role_key"], "software-architect")
            self.assertFalse(arch_triage_call["allow_subagent"])
            self.assertIn("Clarify ARCH-002 file ownership boundary", str(arch_triage_call["prompt_text"]))
            self.assertIn("triage & implement findings", str(arch_triage_call["prompt_text"]).lower())
            mock_pm_gate.assert_called_once_with(repo, "v0.9.5")
            # PR sync must run after PM updates, after SA draft, and after SA cold-review triage/gates
            self.assertEqual(mock_sync_pr.call_count, 3)

    def test_stage_stop_product_manager_also_stops_active_cold_review(self) -> None:
        """Stopping PRODUCT-MANAGER cleanly stops an in-flight PM-COLD-REVIEW too."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            ver_dir = repo / "Saved" / "Logs" / "orchestrator" / "v0.9.6"
            active_dir = repo / "Saved" / "Logs" / "orchestrator" / "active"
            ver_dir.mkdir(parents=True)
            active_dir.mkdir(parents=True)

            (ver_dir / "pipeline-state.json").write_text(
                json.dumps(
                    {
                        "version": "v0.9.6",
                        "status": "running",
                        "runner_pid": 999999,
                        "stages": {
                            "PRODUCT-MANAGER": {"status": "running", "pid": None, "pgid": None},
                            "PM-COLD-REVIEW": {"status": "running", "pid": 999998, "pgid": 999998},
                        },
                    }
                ),
                encoding="utf-8",
            )
            (active_dir / "PM-COLD-REVIEW.json").write_text(
                json.dumps({"ticket_id": "PM-COLD-REVIEW", "pid": 999998, "pgid": 999998, "run_id": "cold-1"}),
                encoding="utf-8",
            )

            args = orch_pipeline.argparse.Namespace(repo_root=repo, version="v0.9.6", stage="PRODUCT-MANAGER")
            with (
                mock.patch.object(orch_pipeline, "find_repo_root", return_value=repo),
                mock.patch.object(orch_pipeline, "_terminate_pgid") as mock_term,
            ):
                rc = orch_pipeline.cmd_stage_stop(args)

            self.assertEqual(rc, 0)
            self.assertGreaterEqual(mock_term.call_count, 1)
            self.assertFalse((active_dir / "PM-COLD-REVIEW.json").exists())
            self.assertTrue((active_dir / "PM-COLD-REVIEW.exit.json").is_file())
            updated = json.loads((ver_dir / "pipeline-state.json").read_text(encoding="utf-8"))
            self.assertEqual(updated["status"], "stopped")
            self.assertEqual(updated["stages"]["PRODUCT-MANAGER"]["status"], "stopped")
            self.assertEqual(updated["stages"]["PM-COLD-REVIEW"]["status"], "stopped")

    def test_stage_stop_software_architect_also_stops_active_cold_review(self) -> None:
        """Stopping SOFTWARE-ARCHITECT cleanly stops an in-flight ARCHITECT-COLD-REVIEW too."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            ver_dir = repo / "Saved" / "Logs" / "orchestrator" / "v0.9.7"
            active_dir = repo / "Saved" / "Logs" / "orchestrator" / "active"
            ver_dir.mkdir(parents=True)
            active_dir.mkdir(parents=True)

            (ver_dir / "pipeline-state.json").write_text(
                json.dumps(
                    {
                        "version": "v0.9.7",
                        "status": "running",
                        "runner_pid": 999999,
                        "stages": {
                            "SOFTWARE-ARCHITECT": {"status": "running", "pid": None, "pgid": None},
                            "ARCHITECT-COLD-REVIEW": {"status": "running", "pid": 999997, "pgid": 999997},
                        },
                    }
                ),
                encoding="utf-8",
            )
            (active_dir / "ARCHITECT-COLD-REVIEW.json").write_text(
                json.dumps({"ticket_id": "ARCHITECT-COLD-REVIEW", "pid": 999997, "pgid": 999997, "run_id": "arch-cold-1"}),
                encoding="utf-8",
            )

            args = orch_pipeline.argparse.Namespace(repo_root=repo, version="v0.9.7", stage="SOFTWARE-ARCHITECT")
            with (
                mock.patch.object(orch_pipeline, "find_repo_root", return_value=repo),
                mock.patch.object(orch_pipeline, "_terminate_pgid") as mock_term,
            ):
                rc = orch_pipeline.cmd_stage_stop(args)

            self.assertEqual(rc, 0)
            self.assertGreaterEqual(mock_term.call_count, 1)
            self.assertFalse((active_dir / "ARCHITECT-COLD-REVIEW.json").exists())
            self.assertTrue((active_dir / "ARCHITECT-COLD-REVIEW.exit.json").is_file())
            updated = json.loads((ver_dir / "pipeline-state.json").read_text(encoding="utf-8"))
            self.assertEqual(updated["status"], "stopped")
            self.assertEqual(updated["stages"]["SOFTWARE-ARCHITECT"]["status"], "stopped")
            self.assertEqual(updated["stages"]["ARCHITECT-COLD-REVIEW"]["status"], "stopped")

    def test_user_default_models_file_precedence_below_overrides_above_builtin(self) -> None:
        """Persisted default-models.json overrides built-in ROLE_ROUTES, while per-run overrides still win."""
        with tempfile.TemporaryDirectory() as td:
            defaults_path = Path(td) / "default-models.json"
            defaults_path.write_text(
                json.dumps(
                    {
                        "roles": {
                            "pm-cold-review": {
                                "provider": "openai-codex",
                                "model": "gpt-6.3-astra",
                                "thinking": "medium",
                            },
                            "implementer": {
                                "provider": "openai-codex",
                                "model": "gpt-6.3-astra",
                                "thinking": "low",
                            },
                        }
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"WORKFLOW_DEFAULT_MODELS_FILE": str(defaults_path)}):
                # Without per-run overrides, persisted defaults apply as source="default"
                eff, _ = orch_pipeline.compute_effective_overrides("# No table\n", {})
                self.assertEqual(eff["pm-cold-review"]["provider"], "openai-codex")
                self.assertEqual(eff["pm-cold-review"]["model"], "gpt-6.3-astra")
                self.assertEqual(eff["pm-cold-review"]["thinking"], "medium")
                self.assertEqual(eff["pm-cold-review"]["source"], "default")

                # Per-run override takes precedence over persisted default
                p, m, t = orch_common.resolve_role_routing(
                    "implementer",
                    run_overrides={"implementer": {"provider": "antigravity", "model": "gemini-4-neon", "thinking": "high"}},
                )
                self.assertEqual((p, m, t), ("antigravity", "gemini-4-neon", "high"))

    def test_stage_auto_start_gates_handoffs_when_disabled(self) -> None:
        """When SA or Orchestrator Auto-Start is disabled, pipeline.py stops cleanly after upstream handoff."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "docs" / "specs").mkdir(parents=True)
            (repo / "agents").mkdir(parents=True)
            (repo / "docs" / "specs" / "v0.9.8.md").write_text("# v0.9.8\n", encoding="utf-8")
            (repo / "agents" / "product-manager.md").write_text("# PM\n", encoding="utf-8")
            (repo / "agents" / "software-architect.md").write_text("# SA\n", encoding="utf-8")
            (repo / "agents" / "orchestrator.md").write_text("# Orch\n", encoding="utf-8")
            ver_dir = repo / "Saved" / "Logs" / "orchestrator" / "v0.9.8"
            ver_dir.mkdir(parents=True)

            auto_file = repo / "auto-start.json"
            auto_file.write_text(
                json.dumps({"stages": {"PRODUCT-MANAGER": False, "SOFTWARE-ARCHITECT": False, "ORCHESTRATOR": False}}),
                encoding="utf-8",
            )

            calls: list[str] = []

            def fake_run(**kwargs):
                sid = kwargs["stage_id"]
                calls.append(sid)
                lp = ver_dir / f"{sid}-{len(calls)}.log"
                lp.write_text("OK\n", encoding="utf-8")
                if kwargs.get("state_cb"):
                    kwargs["state_cb"](111, 111, str(lp), f"{sid}-{len(calls)}")
                return 0, lp

            pm_args = orch_pipeline.argparse.Namespace(
                repo_root=repo,
                version="v0.9.8",
                stage="PRODUCT-MANAGER",
                mode="start",
                branch="v0.9.8-spec",
                pr=21,
                role="product-manager",
                provider="",
                model="",
                thinking="",
                dry_run=False,
            )

            with (
                mock.patch.dict(os.environ, {"WORKFLOW_AUTO_START_FILE": str(auto_file)}),
                mock.patch.object(orch_pipeline, "find_repo_root", return_value=repo),
                mock.patch.object(orch_pipeline, "_read_spec_text_from_ref", return_value="# v0.9.8\n"),
                mock.patch.object(orch_pipeline, "_ensure_watchdog"),
                mock.patch.object(orch_pipeline, "_prepare_spec_worktree", return_value=(repo, "abc")),
                mock.patch.object(orch_pipeline, "_cleanup_spec_worktree"),
                mock.patch.object(orch_pipeline, "run_git"),
                mock.patch.object(orch_pipeline, "_run_stage_agent", side_effect=fake_run),
                mock.patch.object(orch_pipeline, "verify_pm_handoff", return_value=(True, "PASS")),
                mock.patch.object(orch_pipeline, "verify_architect_handoff", return_value=(True, "PASS")),
                mock.patch.object(orch_pipeline, "_sync_spec_worktree_to_pr", return_value=(True, "Synced")),
            ):
                rc1 = orch_pipeline.cmd_stage_start(pm_args)
                self.assertEqual(rc1, 0)
                self.assertEqual(calls, ["PM-COLD-REVIEW", "PRODUCT-MANAGER"])
                st1 = json.loads((ver_dir / "pipeline-state.json").read_text(encoding="utf-8"))
                self.assertEqual(st1["phase"], "awaiting-architect")
                self.assertEqual(st1["stages"]["PRODUCT-MANAGER"]["status"], "completed")
                self.assertEqual(st1["stages"]["SOFTWARE-ARCHITECT"]["status"], "pending")

                # Now manually start SOFTWARE-ARCHITECT with ORCHESTRATOR auto-start still OFF
                sa_args = orch_pipeline.argparse.Namespace(**{**vars(pm_args), "stage": "SOFTWARE-ARCHITECT", "role": "software-architect"})
                rc2 = orch_pipeline.cmd_stage_start(sa_args)
                self.assertEqual(rc2, 0)
                self.assertEqual(
                    calls,
                    ["PM-COLD-REVIEW", "PRODUCT-MANAGER", "SOFTWARE-ARCHITECT", "ARCHITECT-COLD-REVIEW", "SOFTWARE-ARCHITECT"],
                )
                st2 = json.loads((ver_dir / "pipeline-state.json").read_text(encoding="utf-8"))
                self.assertEqual(st2["phase"], "awaiting-orchestrator")
                # Completed PRODUCT-MANAGER must be preserved (not reset to skipped)
                self.assertEqual(st2["stages"]["PRODUCT-MANAGER"]["status"], "completed")
                self.assertEqual(st2["stages"]["SOFTWARE-ARCHITECT"]["status"], "completed")
                self.assertEqual(st2["stages"]["ORCHESTRATOR"]["status"], "pending")

    def test_sync_spec_worktree_to_pr_commits_and_pushes_updates(self) -> None:
        """_sync_spec_worktree_to_pr commits dirty changes and pushes ahead commits to origin/<branch>."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            remote = root / "origin.git"
            repo = root / "repo"
            subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
            subprocess.run(["git", "clone", "-q", str(remote), str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
            subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "v0.9.9-spec"], check=True)
            (repo / "docs").mkdir()
            (repo / "docs" / "spec.md").write_text("# v1\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "initial spec"], check=True)
            subprocess.run(["git", "-C", str(repo), "push", "-q", "-u", "origin", "v0.9.9-spec"], check=True)

            # 1. Dirty uncommitted edit -> auto-committed and pushed to origin/v0.9.9-spec
            (repo / "docs" / "spec.md").write_text("# v2 cold review fix\n", encoding="utf-8")
            ok1, note1 = orch_pipeline._sync_spec_worktree_to_pr(repo, repo, "v0.9.9-spec", "apply cold review fix")
            self.assertTrue(ok1, note1)
            local_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
            remote_sha = subprocess.check_output(["git", "-C", str(remote), "rev-parse", "refs/heads/v0.9.9-spec"], text=True).strip()
            self.assertEqual(local_sha, remote_sha)

            # 2. Already committed local commit (not yet pushed) -> pushed to origin/v0.9.9-spec
            (repo / "docs" / "spec.md").write_text("# v3 gate fix\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "gate fix"], check=True)
            ok2, note2 = orch_pipeline._sync_spec_worktree_to_pr(repo, repo, "v0.9.9-spec", "unused")
            self.assertTrue(ok2, note2)
            local_sha2 = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
            remote_sha2 = subprocess.check_output(["git", "-C", str(remote), "rev-parse", "refs/heads/v0.9.9-spec"], text=True).strip()
            self.assertEqual(local_sha2, remote_sha2)

            # 3. Clean and already pushed -> no-op success, HEAD unchanged
            ok3, note3 = orch_pipeline._sync_spec_worktree_to_pr(repo, repo, "v0.9.9-spec", "unused")
            self.assertTrue(ok3, note3)
            self.assertIn("already up to date", note3)
            self.assertEqual(
                subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip(),
                local_sha2,
            )

    def test_duplicate_stage_start_rejected_and_architect_prompt_enforces_chunked_writing(self) -> None:
        """Duplicate stage-start is rejected while a live run exists, and architect prompts enforce chunked writes."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo / "agents").mkdir(parents=True)
            (repo / "agents" / "software-architect.md").write_text("# SA\n", encoding="utf-8")
            active_dir = repo / "Saved" / "Logs" / "orchestrator" / "active"
            ver_dir = repo / "Saved" / "Logs" / "orchestrator" / "v0.9.9"
            active_dir.mkdir(parents=True)
            ver_dir.mkdir(parents=True)

            draft_prompt = orch_pipeline.build_architect_prompt(repo, "v0.9.9", "v0.9.9-spec", 21)
            self.assertIn("CHUNKED WRITING (ANTI-TRUNCATION)", draft_prompt)
            triage_prompt = orch_pipeline.build_architect_triage_prompt(
                repo, "v0.9.9", "v0.9.9-spec", 21, cold_review_findings="1. Minor fix"
            )
            self.assertIn("output token truncation", triage_prompt)

            # Active live process with PID != os.getpid() must block duplicate stage-start
            other_pid = os.getpid() + 100000
            (active_dir / "SOFTWARE-ARCHITECT.json").write_text(
                json.dumps({"ticket_id": "SOFTWARE-ARCHITECT", "pid": other_pid, "run_id": "live-1"}),
                encoding="utf-8",
            )
            args = orch_pipeline.argparse.Namespace(
                repo_root=repo,
                version="v0.9.9",
                stage="SOFTWARE-ARCHITECT",
                mode="start",
                branch="v0.9.9-spec",
                pr=21,
                role="software-architect",
                provider="",
                model="",
                thinking="",
                dry_run=False,
            )
            with (
                mock.patch.object(orch_pipeline, "find_repo_root", return_value=repo),
                mock.patch.object(orch_pipeline, "pid_alive", side_effect=lambda p: p == other_pid),
                mock.patch.object(orch_pipeline, "_run_stage_agent") as mock_run,
            ):
                rc = orch_pipeline.cmd_stage_start(args)
            self.assertEqual(rc, 2)
            mock_run.assert_not_called()

    def test_cmd_stop_terminates_active_ticket_workers_as_well_as_stages(self) -> None:
        """pipeline.py stop must stop active ticket workers (e.g. ARCH-001 Implementer) in addition to pipeline stages."""
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            ver_dir = repo / "Saved" / "Logs" / "orchestrator" / "v0.9.10"
            active_dir = repo / "Saved" / "Logs" / "orchestrator" / "active"
            ver_dir.mkdir(parents=True)
            active_dir.mkdir(parents=True)

            (ver_dir / "pipeline-state.json").write_text(
                json.dumps(
                    {
                        "version": "v0.9.10",
                        "status": "running",
                        "runner_pid": 999999,
                        "stages": {
                            "ORCHESTRATOR": {"status": "running", "pid": 999995, "pgid": 999995},
                        },
                    }
                ),
                encoding="utf-8",
            )
            (active_dir / "ORCHESTRATOR.json").write_text(
                json.dumps({"ticket_id": "ORCHESTRATOR", "pid": 999995, "pgid": 999995, "run_id": "orch-1"}),
                encoding="utf-8",
            )
            (active_dir / "ARCH-001.json").write_text(
                json.dumps({"ticket_id": "ARCH-001", "pid": 999994, "pgid": 999994, "run_id": "arch1-1"}),
                encoding="utf-8",
            )

            args = orch_pipeline.argparse.Namespace(repo_root=repo, version="v0.9.10")
            with (
                mock.patch.object(orch_pipeline, "find_repo_root", return_value=repo),
                mock.patch.object(orch_pipeline, "_terminate_pgid") as mock_term,
            ):
                rc = orch_pipeline.cmd_stop(args)

            self.assertEqual(rc, 0)
            self.assertGreaterEqual(mock_term.call_count, 2)
            self.assertFalse((active_dir / "ORCHESTRATOR.json").exists())
            self.assertFalse((active_dir / "ARCH-001.json").exists())
            self.assertTrue((active_dir / "ORCHESTRATOR.exit.json").is_file())
            self.assertTrue((active_dir / "ARCH-001.exit.json").is_file())
            arch_exit = json.loads((active_dir / "ARCH-001.exit.json").read_text(encoding="utf-8"))
            self.assertTrue(arch_exit["stopped_by_user"])

    def test_cmd_stage_reset_reverts_pre_stage_and_ticket_cleanly(self) -> None:
        """pipeline.py stage-reset clears stage/ticket logs, markers, pipeline-state entry, and isolated worktree."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
            (repo / "README.md").write_text("hi\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)

            wt_arch = root / "twom-ARCH-001"
            subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "-b", "v0.9.11-impl-ARCH-001", str(wt_arch)], check=True)

            ver_dir = repo / "Saved" / "Logs" / "orchestrator" / "v0.9.11"
            active_dir = repo / "Saved" / "Logs" / "orchestrator" / "active"
            (ver_dir / "prompts").mkdir(parents=True)
            (ver_dir / "briefs").mkdir(parents=True)
            active_dir.mkdir(parents=True)

            (ver_dir / "SOFTWARE-ARCHITECT-1.log").write_text("sa log", encoding="utf-8")
            (ver_dir / "ARCHITECT-COLD-REVIEW-1.log").write_text("cr log", encoding="utf-8")
            (active_dir / "SOFTWARE-ARCHITECT.exit.json").write_text("{}", encoding="utf-8")
            (active_dir / "ARCHITECT-COLD-REVIEW.exit.json").write_text("{}", encoding="utf-8")
            (ver_dir / "ARCH-001-1.log").write_text("t log", encoding="utf-8")
            (ver_dir / "briefs" / "ARCH-001.md").write_text("brief", encoding="utf-8")
            (active_dir / "ARCH-001.exit.json").write_text("{}", encoding="utf-8")

            (ver_dir / "pipeline-state.json").write_text(
                json.dumps(
                    {
                        "version": "v0.9.11",
                        "status": "failed",
                        "error": "sa failed",
                        "stages": {
                            "PRODUCT-MANAGER": {"status": "completed"},
                            "SOFTWARE-ARCHITECT": {"status": "failed", "exit_code": 1},
                            "ARCHITECT-COLD-REVIEW": {"status": "completed", "exit_code": 0},
                        },
                    }
                ),
                encoding="utf-8",
            )

            with mock.patch.object(orch_pipeline, "find_repo_root", return_value=repo):
                rc1 = orch_pipeline.cmd_stage_reset(
                    orch_pipeline.argparse.Namespace(repo_root=repo, version="v0.9.11", stage="SOFTWARE-ARCHITECT")
                )
                rc2 = orch_pipeline.cmd_stage_reset(
                    orch_pipeline.argparse.Namespace(repo_root=repo, version="v0.9.11", stage="ARCH-001")
                )

            self.assertEqual(rc1, 0)
            self.assertEqual(rc2, 0)
            self.assertFalse((ver_dir / "SOFTWARE-ARCHITECT-1.log").exists())
            self.assertFalse((ver_dir / "ARCHITECT-COLD-REVIEW-1.log").exists())
            self.assertFalse((ver_dir / "ARCH-001-1.log").exists())
            self.assertFalse((ver_dir / "briefs" / "ARCH-001.md").exists())
            self.assertFalse(wt_arch.exists())
            pstate = json.loads((ver_dir / "pipeline-state.json").read_text(encoding="utf-8"))
            self.assertEqual(pstate["stages"]["PRODUCT-MANAGER"]["status"], "completed")
            self.assertEqual(pstate["stages"]["SOFTWARE-ARCHITECT"]["status"], "pending")
            self.assertEqual(pstate["stages"]["ARCHITECT-COLD-REVIEW"]["status"], "pending")


class TestAntiTruncationAndRecovery(unittest.TestCase):
    def _init_git_repo(self, path: Path) -> str:
        path.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "-C", str(path), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(path), "config", "user.name", "Test"], check=True)
        subprocess.run(["git", "-C", str(path), "config", "user.email", "test@example.com"], check=True)
        (path / "README.md").write_text("base\n", encoding="utf-8")
        (path / ".gitignore").write_text("Saved/\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(path), "add", "."], check=True)
        subprocess.run(["git", "-C", str(path), "commit", "-q", "-m", "init"], check=True)
        return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()

    def test_child_prompt_includes_anti_truncation_and_resume_rules(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            (repo / ".pi" / "profiles").mkdir(parents=True)
            (repo / ".pi" / "profiles" / "technical-artist.json").write_text(
                json.dumps({"instructions": "Role instructions."}),
                encoding="utf-8",
            )
            role = orch_common.ROLE_ROUTES["technical-artist"]
            ctx1 = orch_dispatch.LaunchContext(
                repo_root=repo,
                version="v0.2.1",
                release_tier="Tier 2: Production",
                ticket_id="ARCH-012",
                role=role,
                mode="ticket",
                base_sha="abc1234",
                branch="v0.2.1-impl-ARCH-012",
                worktree=repo,
                tech_spec_rel="docs/specs/v0.2.1-technical-spec.md",
                prod_spec_rel="docs/specs/v0.2.1.md",
                brief_path=None,
                owns=["Staging/Meshes/Shuangjin/Props/"],
                shared_edits=[],
                verify_cmd="bash tools/verify-all.sh --suite art",
                gate_cmd="python3 quality-gates/run_gates.py",
                hardware_flag="DEFERRED",
                profile_name="DCC_TERRAIN",
                runtime="pi-profile",
                provider="openai-codex",
                model="gpt-6.3-astra",
                thinking="high",
                mirror_dir="",
                run_id="ARCH-012-1",
                log_path=repo / "log.txt",
                lfs_mode="auto",
                extra_instructions="",
                attempt=1,
            )
            p1 = orch_dispatch.build_child_prompt(ctx1)
            self.assertIn("ANTI-TRUNCATION OUTPUT BUDGETING", p1)
            self.assertIn("Saved/Previews/ARCH-012/", p1)
            self.assertNotIn("RESUME ATTEMPT", p1)

            ctx2 = orch_dispatch.LaunchContext(**{**ctx1.__dict__, "attempt": 2})
            p2 = orch_dispatch.build_child_prompt(ctx2)
            self.assertIn("RESUME ATTEMPT 2 PROTOCOL", p2)
            self.assertIn("WIP:", p2)

    def test_spawn_wrapper_records_output_truncated_in_exit_marker(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            repo.mkdir()
            active = repo / "Saved" / "Logs" / "orchestrator" / "active"
            ver = repo / "Saved" / "Logs" / "orchestrator" / "v0.2.1"
            active.mkdir(parents=True)
            ver.mkdir(parents=True)
            log_path = ver / "ARCH-012-1.log"
            ctx = orch_dispatch.LaunchContext(
                repo_root=repo,
                version="v0.2.1",
                release_tier="Tier 2: Production",
                ticket_id="ARCH-012",
                role=orch_common.ROLE_ROUTES["technical-artist"],
                mode="ticket",
                base_sha="abc1234",
                branch="v0.2.1-impl-ARCH-012",
                worktree=repo,
                tech_spec_rel="docs/specs/v0.2.1-technical-spec.md",
                prod_spec_rel="",
                brief_path=None,
                owns=["a.txt"],
                shared_edits=[],
                verify_cmd="",
                gate_cmd="",
                hardware_flag="DEFERRED",
                profile_name="HEADLESS_FAST",
                runtime="pi-profile",
                provider="openai-codex",
                model="gpt-6.3-astra",
                thinking="high",
                mirror_dir="",
                run_id="ARCH-012-trunc",
                log_path=log_path,
                lfs_mode="auto",
                extra_instructions="",
                attempt=1,
            )
            fake_cmd = [
                sys.executable,
                "-c",
                "import sys; print('Response was truncated: the model reached its output token limit.'); sys.exit(1)",
            ]
            with mock.patch.object(orch_dispatch, "build_dispatch_command", return_value=fake_cmd):
                orch_dispatch._spawn_detached_child(ctx, "hello")

            exit_marker = active / "ARCH-012.exit.json"
            deadline = time.monotonic() + 10.0
            while not exit_marker.is_file() and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertTrue(exit_marker.is_file(), "Exit marker should be written by wrapper")
            data = json.loads(exit_marker.read_text(encoding="utf-8"))
            self.assertEqual(data["exit_code"], 1)
            self.assertTrue(data["output_truncated"])
            self.assertEqual(data["exit_reason"], "output_token_limit")

    def test_audit_truncated_safeguards_pass_only_after_clean_non_wip_commit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "repo"
            base_sha = self._init_git_repo(repo)
            active = repo / "Saved" / "Logs" / "orchestrator" / "active"
            ver = repo / "Saved" / "Logs" / "orchestrator" / "v0.2.1"
            active.mkdir(parents=True)
            ver.mkdir(parents=True)

            # 1. Authoring ticket with clean non-WIP commit + report + strict Owns + truncated exit 1 -> PASS with warning
            (repo / "owned.txt").write_text("done\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "owned.txt"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "ARCH-012: complete work"], check=True)
            log_ok = ver / "ARCH-012.log"
            log_ok.write_text(
                "Response was truncated: the model reached its output token limit.\n"
                "## ARCH-012 Completion Report\nOwnership Audit: 1/1 in bounds.\n",
                encoding="utf-8",
            )
            orch_common.atomic_write_json(
                active / "ARCH-012.exit.json",
                {
                    "run_id": "r1",
                    "exit_code": 1,
                    "log_file": str(log_ok),
                    "output_truncated": True,
                    "exit_reason": "output_token_limit",
                },
            )
            res_ok = orch_audit.run_ticket_audit(
                orch_audit.AuditConfig(
                    repo_root=repo,
                    worktree=repo,
                    base_sha=base_sha,
                    ticket_id="ARCH-012",
                    role_key="technical-artist",
                    owns=["owned.txt"],
                    shared_edits=[],
                    log_file=log_ok,
                    run_gates=False,
                )
            )
            self.assertTrue(res_ok.passed, f"Expected pass with warning, got failures={res_ok.failures}")
            self.assertTrue(res_ok.checks["transcript"]["truncated_after_clean_commit"])
            self.assertTrue(any("Output token limit reached" in w for w in res_ok.warnings))

            # 2. Same commit, but read-only art-reviewer role -> MUST FAIL (never waive truncated review verdicts)
            res_review = orch_audit.run_ticket_audit(
                orch_audit.AuditConfig(
                    repo_root=repo,
                    worktree=repo,
                    base_sha=subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip(),
                    ticket_id="ARCH-012",
                    role_key="art-reviewer",
                    owns=[],
                    shared_edits=[],
                    log_file=log_ok,
                    run_gates=False,
                )
            )
            self.assertFalse(res_review.passed)
            self.assertTrue(any("OUTPUT_TOKEN_LIMIT_INCOMPLETE" in f for f in res_review.failures))

            # 3. Missing completion report on truncated exit -> MUST FAIL
            log_norep = ver / "ARCH-006.log"
            log_norep.write_text("Response was truncated: the model reached its output token limit.\n", encoding="utf-8")
            orch_common.atomic_write_json(
                active / "ARCH-006.exit.json",
                {"run_id": "r2", "exit_code": 1, "log_file": str(log_norep), "output_truncated": True},
            )
            res_norep = orch_audit.run_ticket_audit(
                orch_audit.AuditConfig(
                    repo_root=repo,
                    worktree=repo,
                    base_sha=base_sha,
                    ticket_id="ARCH-006",
                    role_key="technical-artist",
                    owns=["owned.txt"],
                    shared_edits=[],
                    log_file=log_norep,
                    run_gates=False,
                )
            )
            self.assertFalse(res_norep.passed)
            self.assertTrue(any("OUTPUT_TOKEN_LIMIT_INCOMPLETE" in f for f in res_norep.failures))

            # 4. Non-truncation exit_code=1 -> MUST STILL FAIL even with clean commit + report
            log_err = ver / "ARCH-099.log"
            log_err.write_text("## ARCH-099 Completion Report\nAssertionError: test failed\n", encoding="utf-8")
            orch_common.atomic_write_json(
                active / "ARCH-099.exit.json",
                {"run_id": "r3", "exit_code": 1, "log_file": str(log_err), "output_truncated": False},
            )
            res_err = orch_audit.run_ticket_audit(
                orch_audit.AuditConfig(
                    repo_root=repo,
                    worktree=repo,
                    base_sha=base_sha,
                    ticket_id="ARCH-099",
                    role_key="technical-artist",
                    owns=["owned.txt"],
                    shared_edits=[],
                    log_file=log_err,
                    run_gates=False,
                )
            )
            self.assertFalse(res_err.passed)
            self.assertTrue(any("Non-zero child exit code: 1" in f for f in res_err.failures))

            # 5. WIP checkpoint tip commit -> MUST FAIL audit even with exit_code=0 or truncated exit_code=1
            (repo / "owned.txt").write_text("partial\n", encoding="utf-8")
            rc_wip, wip_info = orch_dispatch.checkpoint_wip_worktree(
                repo, "ARCH-012", owns=["owned.txt"], reason="output token limit"
            )
            self.assertEqual(rc_wip, 0)
            self.assertTrue(wip_info["committed"])
            self.assertTrue(wip_info["message"].startswith("WIP: ARCH-012"))

            res_wip = orch_audit.run_ticket_audit(
                orch_audit.AuditConfig(
                    repo_root=repo,
                    worktree=repo,
                    base_sha=base_sha,
                    ticket_id="ARCH-012",
                    role_key="technical-artist",
                    owns=["owned.txt"],
                    shared_edits=[],
                    log_file=log_ok,
                    run_gates=False,
                )
            )
            self.assertFalse(res_wip.passed)
            self.assertTrue(any("WIP checkpoint commit" in f for f in res_wip.failures))

            # 6. checkpoint-wip MUST refuse out-of-bounds dirty files
            (repo / "unowned.txt").write_text("oops\n", encoding="utf-8")
            rc_oob, oob_info = orch_dispatch.checkpoint_wip_worktree(
                repo, "ARCH-012", owns=["owned.txt"]
            )
            self.assertEqual(rc_oob, 1)
            self.assertFalse(oob_info["committed"])
            self.assertIn("out_of_bounds:unowned.txt", oob_info["violations"])

    def test_pm_auto_handoff_to_sa_when_pr_has_only_technical_spec(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td) / "tech-debt-repo"
            specs_dir = repo / "docs" / "specs"
            specs_dir.mkdir(parents=True)
            # Only technical-spec exists (no v0.9.1.md product spec) -> technical-debt PR
            (specs_dir / "v0.9.1-technical-spec.md").write_text(
                "# Technical Spec v0.9.1\n\n## Implementation Tickets\n",
                encoding="utf-8",
            )
            called_stages: list[str] = []

            def fake_run_stage_agent(**kwargs):
                called_stages.append(str(kwargs["stage_id"]))
                log_p = repo / "Saved" / "Logs" / "orchestrator" / "v0.9.1" / f"{kwargs['stage_id']}.log"
                log_p.parent.mkdir(parents=True, exist_ok=True)
                log_p.write_text("ok\n", encoding="utf-8")
                return 0, log_p

            with (
                mock.patch.object(orch_pipeline, "find_repo_root", return_value=repo),
                mock.patch.object(orch_pipeline, "_ensure_watchdog"),
                mock.patch.object(orch_pipeline, "_prepare_spec_worktree", return_value=(repo, "abc123")),
                mock.patch.object(orch_pipeline, "_cleanup_spec_worktree"),
                mock.patch.object(orch_pipeline, "_run_stage_agent", side_effect=fake_run_stage_agent),
                mock.patch.object(orch_pipeline, "verify_architect_handoff", return_value=(True, "ok")),
                mock.patch.object(orch_pipeline, "_sync_spec_worktree_to_pr", return_value=(True, "pushed")),
                mock.patch.object(
                    orch_pipeline,
                    "load_stage_auto_start",
                    return_value={"SOFTWARE-ARCHITECT": False, "ORCHESTRATOR": False},
                ),
            ):
                rc = orch_pipeline.main(
                    [
                        "run",
                        "--repo-root",
                        str(repo),
                        "--version",
                        "v0.9.1",
                        "--branch",
                        "v0.9.1-spec",
                        "--pr",
                        "42",
                    ]
                )

            self.assertEqual(rc, 0)
            # PM-COLD-REVIEW and PRODUCT-MANAGER must NOT run; SA runs immediately even with SA auto-start False
            self.assertNotIn("PM-COLD-REVIEW", called_stages)
            self.assertNotIn("PRODUCT-MANAGER", called_stages)
            self.assertIn("SOFTWARE-ARCHITECT", called_stages)

            state = json.loads(orch_pipeline.pipeline_state_path(repo, "v0.9.1").read_text(encoding="utf-8"))
            self.assertEqual(state["stages"]["PRODUCT-MANAGER"]["status"], "completed")
            self.assertTrue(state["stages"]["PRODUCT-MANAGER"].get("skipped_tech_debt"))
            self.assertEqual(state["stages"]["PM-COLD-REVIEW"]["status"], "skipped")
            self.assertEqual(state["stages"]["SOFTWARE-ARCHITECT"]["status"], "completed")


if __name__ == "__main__":
    unittest.main()
