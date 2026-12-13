#!/usr/bin/env python3
"""Unit tests for tools/orchestrator/{common,watchdog,build_ticket_brief,dispatch,audit}.py."""

from __future__ import annotations

import json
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
        self.assertEqual(orch_dispatch.decide_lfs_mode("auto", "technical-artist", "ENGINE_BUILD_IMPORT", ["Content/Core/"]), "full")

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
        prompt = orch_pipeline.build_architect_prompt(REPO_ROOT, "v0.3.0", "v0.3.0-spec", 42)
        self.assertIn("DELEGATED PRODUCT / TRADEOFF AUTHORITY", prompt)
        self.assertIn("readOnly: true", prompt)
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


if __name__ == "__main__":
    unittest.main()
