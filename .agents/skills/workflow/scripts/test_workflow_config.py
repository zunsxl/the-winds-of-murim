"""Comprehensive regression tests for workflow_config.py and skill mirrors."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parents[3]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import workflow_config as mod


def run_cli(argv: list[str], stdin_text: str | None = None) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        if stdin_text is not None:
            with mock.patch.object(sys, "stdin", io.StringIO(stdin_text)):
                rc = mod.main(argv)
        else:
            rc = mod.main(argv)
    return rc, buf.getvalue()


class TestWorkflowConfig(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        roles_dir = self.root / ".agents" / "skills" / "orchestrator" / "roles"
        roles_dir.mkdir(parents=True)
        for name in ("implementer.md", "technical-artist.md", "researcher.md"):
            (roles_dir / name).write_text("# role\n", encoding="utf-8", newline="\n")
        esc_dir = self.root / ".agents" / "skills" / "pr-audit" / "roles"
        esc_dir.mkdir(parents=True)
        (esc_dir / "escalation.md").write_text("# escalation\n", encoding="utf-8", newline="\n")
        (esc_dir / "documentation.md").write_text("# documentation\n", encoding="utf-8", newline="\n")

        self.cfg_path = self.root / ".agents" / "orchestrator.json"
        self.cfg_path.write_text(
            json.dumps(
                {
                    "schemaVersion": 1,
                    "workers": {
                        "implementer": {
                            "providerInstanceId": "codex",
                            "model": "gpt-6.3-astra",
                            "options": {"reasoningEffort": "high"},
                            "rolePrompt": ".agents/skills/orchestrator/roles/implementer.md",
                        },
                        "technical-artist": {
                            "providerInstanceId": "antigravity",
                            "model": "gemini-4-neon",
                            "options": {"thought_level": "high"},
                            "rolePrompt": ".agents/skills/orchestrator/roles/technical-artist.md",
                        },
                        "researcher": {
                            "providerInstanceId": "antigravity",
                            "model": "gemini-4-neon",
                            "options": {"thought_level": "medium"},
                            "rolePrompt": ".agents/skills/orchestrator/roles/researcher.md",
                        },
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
                            },
                            {
                                "id": "antigravity",
                                "providerInstanceId": "antigravity",
                                "model": "gemini-4-neon",
                                "options": {"thought_level": "high"},
                            },
                            {
                                "id": "claude",
                                "providerInstanceId": "claudeAgent",
                                "model": "claude-opus-5-6",
                                "options": {"effort": "high"},
                            },
                        ],
                        "gates": ["code-quality", "security-privacy", "python-quality", "correctness-maintainability"],
                        "remediation": {
                            "implementer": {
                                "providerInstanceId": "antigravity",
                                "model": "gemini-4-neon",
                                "options": {"thought_level": "high"},
                                "rolePrompt": ".agents/skills/orchestrator/roles/implementer.md",
                            },
                            "technical-artist": {
                                "providerInstanceId": "codex",
                                "model": "gpt-6.3-astra",
                                "options": {"reasoningEffort": "high"},
                                "rolePrompt": ".agents/skills/orchestrator/roles/technical-artist.md",
                            },
                        },
                        "remediationRouting": {"code": "implementer", "art": "technical-artist"},
                        "escalation": {
                            "providerInstanceId": "codex",
                            "model": "gpt-6.3-astra",
                            "options": {"reasoningEffort": "high"},
                            "rolePrompt": ".agents/skills/pr-audit/roles/escalation.md",
                            "fullAuthority": True,
                            "maxRounds": 1,
                            "triggers": [
                                "remediation_budget_exhausted",
                                "no_valid_fix_produced",
                                "unauthorized_or_forbidden_edit",
                                "pre_push_security_failed",
                                "gate_blocked_exit_2",
                                "council_seat_failed",
                            ],
                        },
                        "techDebtFile": "docs/tech-debt.md",
                        "poller": {
                            "providerInstanceId": "antigravity",
                            "model": "gemini-helium",
                            "options": {"thought_level": "low"},
                            "allowedAuthors": ["zunsxl"],
                        },
                    },
                }
            ),
            encoding="utf-8",
            newline="\n",
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_show_json_and_table(self) -> None:
        rc, out = run_cli(["show", "--config", str(self.cfg_path), "--format", "json"])
        self.assertEqual(rc, 0)
        slots = [s["slot"] for s in json.loads(out)["slots"]]
        self.assertEqual(
            slots,
            [
                "implementer",
                "technical-artist",
                "researcher",
                "audit.coordinator",
                "audit.council.codex",
                "audit.council.antigravity",
                "audit.council.claude",
                "audit.remediation.implementer",
                "audit.remediation.technical-artist",
                "audit.escalation",
                "audit.poller",
            ],
        )
        rc_t, table = run_cli(["show", "--config", str(self.cfg_path), "--format", "table"])
        self.assertEqual(rc_t, 0)
        self.assertIn("countsAsCouncilSeat=true (auto)", table)
        self.assertIn("fullAuthority=true, maxRounds=1", table)

    def _set_slot(self, slot: str, provider: str, model: str, *extra: str, stdin_text: str | None = None) -> dict:
        argv = ["set", "--config", str(self.cfg_path), "--slot", slot, "--provider", provider, "--model", model, *extra]
        rc, out = run_cli(argv, stdin_text=stdin_text)
        self.assertEqual(rc, 0, msg=out)
        return json.loads(out)["updated"]

    def test_issues_model_slots_are_independent(self) -> None:
        original = mod.load_config(REPO_ROOT / ".agents/orchestrator.json")
        mod.save_config(self.cfg_path, original)
        slots = [
            "issuesPipeline.coordinator",
            "issuesPipeline.remediation.implementer",
            "issuesPipeline.remediation.technical-artist",
        ]
        for name in slots:
            for suffix in ("", ".fallback"):
                self._set_slot(
                    name + suffix, "codex", "gpt-6.3-astra", "--repo", str(REPO_ROOT),
                    "--option", "reasoningEffort=medium" if not suffix else "reasoningEffort=low",
                )
        rc, result = run_cli(["show", "--config", str(self.cfg_path), "--format", "json"])
        self.assertEqual(rc, 0)
        rows = {row["slot"]: row for row in json.loads(result)["slots"]}
        for name in slots:
            self.assertEqual(rows[name]["options"], {"reasoningEffort": "medium"})
            self.assertEqual(rows[name]["fallback"]["options"], {"reasoningEffort": "low"})
            self.assertNotIn("countsAsCouncilSeat", rows[name])
        updated = mod.load_config(self.cfg_path)
        for key in ("workers", "releasePipeline"):
            self.assertEqual(updated[key], original[key])
        with self.assertRaisesRegex(ValueError, "Unknown slot"):
            self._set_slot("issuesPipeline.escalation", "codex", "gpt-6.3-astra", "--repo", str(REPO_ROOT))

    def test_invalid_issues_settings_are_rejected(self) -> None:
        original = mod.load_config(REPO_ROOT / ".agents/orchestrator.json")
        release = original["releasePipeline"]
        for key, value in (
            ("coordinator.options", None),
            ("remediation.implementer.rolePrompt", "../outside.md"),
            ("remediation.technical-artist.fallback", {"model": "incomplete"}),
            ("remediationRouting.code", "technical-artist"),
            ("remediationRouting.art", []),
            ("remediationRouting.artPathPrefixes", ["../escape/"]),
            ("trigger.mode", "poller"),
            ("trigger.workflow", release["trigger"]["workflow"]),
            ("trigger.webhookTaskId", release["trigger"]["webhookTaskId"]),
            ("trigger.webhookTaskId", "scheduled-task:"),
            ("trigger.signaturePrefix", ""),
            ("dispatch.stateFile", release["dispatch"]["stateFile"]),
            ("dispatch.stateFile", "transient.json"),
            ("dispatch.stateFile", str(REPO_ROOT / "queue.sqlite3")),
            ("dispatch.allowedAuthors", []),
            ("dispatch.createdSince", "2026-02-29T10:00:00Z"),
            ("dispatch.createdSince", "2026-12-26T10:00:00"),
            ("dispatch.maxDispatchAttempts", 0),
            ("dispatch.retryCooldownSeconds", -1),
            ("maxRemediationRounds", True),
        ):
            with self.subTest(key=key, value=value):
                cfg = copy.deepcopy(original)
                section = cfg["issuesPipeline"]
                *path, leaf = key.split(".")
                for part in path:
                    section = section[part]
                section[leaf] = value
                errors = mod.validate_config(cfg, REPO_ROOT)
                self.assertTrue(any(e.startswith("issuesPipeline." + key.split(".")[0]) for e in errors), errors)

    def test_issue_dispatcher_accepts_zero_cooldown_and_rejects_invalid_writes(self) -> None:
        cfg = mod.load_config(REPO_ROOT / ".agents/orchestrator.json")
        dispatch = cfg["issuesPipeline"]["dispatch"]
        dispatch["retryCooldownSeconds"] = 0
        self.assertEqual(mod.validate_config(cfg, REPO_ROOT), [])
        dispatch["stateFile"] = cfg["releasePipeline"]["dispatch"]["stateFile"]
        mod.save_config(self.cfg_path, cfg)
        with self.assertRaisesRegex(ValueError, "issuesPipeline.dispatch.stateFile"):
            self._set_slot("issuesPipeline.coordinator", "codex", "example", "--repo", str(REPO_ROOT))
        self.assertEqual(mod.load_config(self.cfg_path), cfg)

    def test_set_options_modes_preserve_clear_and_lf_output(self) -> None:
        u1 = self._set_slot("implementer", "claudeAgent", "claude-opus-5-6", "--option", "effort=xhigh", "--option", "ultracode=true")
        self.assertEqual(u1["options"], {"effort": "xhigh", "ultracode": True})
        self.assertNotIn(b"\r\n", self.cfg_path.read_bytes())

        # Omitting option flags preserves existing options instead of wiping to {}
        u2 = self._set_slot("implementer", "claudeAgent", "claude-sonnet-5-6")
        self.assertEqual(u2["options"], {"effort": "xhigh", "ultracode": True})

        # Explicit --clear-options clears to {}
        u3 = self._set_slot("implementer", "claudeAgent", "claude-sonnet-5-6", "--clear-options")
        self.assertEqual(u3["options"], {})

        # Stdin --options-json -
        u4 = self._set_slot(
            "researcher", "antigravity", "gemini-helium", "--options-json", "-", stdin_text='{"thought_level": "low"}'
        )
        self.assertEqual(u4["options"], {"thought_level": "low"})

    def test_council_edit_resyncs_coordinator_and_override_is_respected(self) -> None:
        # Changing audit.council.codex away from coordinator flips coordinator countsAsCouncilSeat -> False
        self._set_slot("audit.council.codex", "codex", "gpt-6.3-astra", "--option", "reasoningEffort=xhigh")
        cfg = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        self.assertFalse(cfg["audit"]["coordinator"]["countsAsCouncilSeat"])

        # Explicit override stays False even when coordinator matches a council seat
        self._set_slot(
            "audit.coordinator", "antigravity", "gemini-4-neon", "--option", "thought_level=high", "--counts-as-seat", "false"
        )
        cfg2 = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        self.assertEqual(cfg2["audit"]["coordinator"]["countsAsCouncilSeatMode"], "override")
        self.assertFalse(cfg2["audit"]["coordinator"]["countsAsCouncilSeat"])

    def test_set_audit_remediation_and_escalation_slots_independently(self) -> None:
        u_rem = self._set_slot(
            "audit.remediation.implementer", "claudeAgent", "claude-opus-5-6", "--option", "effort=medium"
        )
        self.assertEqual(u_rem["providerInstanceId"], "claudeAgent")
        u_fb = self._set_slot(
            "audit.remediation.technical-artist.fallback", "claudeAgent", "claude-opus-5-6", "--option", "effort=high"
        )
        self.assertEqual(u_fb["providerInstanceId"], "claudeAgent")
        self.assertEqual(u_fb["options"], {"effort": "high"})
        u_esc = self._set_slot("audit.escalation", "codex", "gpt-6.3-astra", "--option", "reasoningEffort=xhigh")
        self.assertEqual(u_esc["options"], {"reasoningEffort": "xhigh"})
        cfg = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        # Dev workers remain untouched when editing audit remediation slots
        self.assertEqual(cfg["workers"]["implementer"]["providerInstanceId"], "codex")
        self.assertEqual(cfg["audit"]["remediation"]["implementer"]["providerInstanceId"], "claudeAgent")
        self.assertEqual(
            cfg["audit"]["remediation"]["technical-artist"]["fallback"],
            {"providerInstanceId": "claudeAgent", "model": "claude-opus-5-6", "options": {"effort": "high"}},
        )
        self.assertEqual(cfg["audit"]["escalation"]["options"], {"reasoningEffort": "xhigh"})
        rc_t, table = run_cli(["show", "--config", str(self.cfg_path), "--format", "table"])
        self.assertEqual(rc_t, 0)
        self.assertIn("fallback=claudeAgent/claude-opus-5-6", table)

    def test_validate_rejects_malformed_schema_and_escaping_paths(self) -> None:
        bad = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        bad["workers"]["implementer"]["options"] = "bad"
        bad["workers"]["researcher"]["rolePrompt"] = "../outside.md"
        bad["audit"]["council"].append({"id": "codex", "providerInstanceId": None, "model": "", "options": []})
        bad["audit"]["remediation"]["implementer"]["rolePrompt"] = "../escape-role.md"
        bad["audit"]["remediation"]["technical-artist"]["fallback"] = {"providerInstanceId": "", "model": None, "options": []}
        bad["audit"]["escalation"]["maxRounds"] = 0
        bad["audit"]["escalation"]["fullAuthority"] = "yes"
        bad["audit"]["escalation"]["triggers"] = ["not_a_trigger"]
        bad["audit"]["poller"]["allowedAuthors"] = []
        bad["audit"]["poller"]["maxConcurrentAudits"] = -1
        bad["audit"]["gates"] = ["not-a-real-gate"]
        bad["audit"]["techDebtFile"] = "../escape.md"
        bad["audit"]["release"] = {
            "enabled": "yes",
            "mergeMethod": "cherry-pick",
            "clientConfig": "Debug",
            "buildPathPrefixes": ["../escape/"],
            "artifactPrefix": "",
        }
        bad["audit"]["gateRunner"] = {
            "parallel": "yes",
            "failFastBeforeCouncil": 1,
            "autoResolveMergeConflicts": "yes",
            "maxWorkers": -1,
            "maxGateRemediationRounds": True,
            "cacheDir": "",
        }
        bad_path = self.root / ".agents" / "bad.json"
        bad_path.write_text(json.dumps(bad), encoding="utf-8", newline="\n")

        rc, out = run_cli(["validate", "--config", str(bad_path), "--repo", str(self.root)])
        self.assertEqual(rc, 1)
        payload = json.loads(out)
        self.assertFalse(payload["valid"])
        joined = "\n".join(payload["errors"])
        self.assertIn("options must be a JSON object", joined)
        self.assertIn("rolePrompt", joined)
        self.assertIn("audit.remediation.implementer", joined)
        self.assertIn("audit.remediation.technical-artist.fallback", joined)
        self.assertIn("audit.escalation.maxRounds", joined)
        self.assertIn("audit.escalation.fullAuthority", joined)
        self.assertIn("audit.escalation.triggers", joined)
        self.assertIn("duplicate seat id", joined)
        self.assertIn("allowedAuthors", joined)
        self.assertIn("audit.poller.maxConcurrentAudits", joined)
        self.assertIn("audit.gates", joined)
        self.assertIn("audit.techDebtFile", joined)
        self.assertIn("audit.release.enabled", joined)
        self.assertIn("audit.release.mergeMethod", joined)
        self.assertIn("audit.release.clientConfig", joined)
        self.assertIn("audit.release.buildPathPrefixes", joined)
        self.assertIn("audit.release.artifactPrefix", joined)
        self.assertIn("audit.gateRunner.parallel", joined)
        self.assertIn("audit.gateRunner.failFastBeforeCouncil", joined)
        self.assertIn("audit.gateRunner.autoResolveMergeConflicts", joined)
        self.assertIn("audit.gateRunner.maxWorkers", joined)
        self.assertIn("audit.gateRunner.maxGateRemediationRounds", joined)
        self.assertIn("audit.gateRunner.cacheDir", joined)

    @unittest.skipUnless(os.name == "nt", "PowerShell 5.1 check runs on Windows")
    def test_real_powershell_option_invocation(self) -> None:
        script = str(SCRIPTS_DIR / "workflow_config.py")
        cmd = (
            f"& '{sys.executable}' '{script}' set --config '{self.cfg_path}' "
            f"--slot researcher --provider antigravity --model gemini-helium --option thought_level=low"
        )
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["updated"]["options"], {"thought_level": "low"})

    def test_repository_review_keeps_the_shared_reading_list(self) -> None:
        decisions = REPO_ROOT / "docs/decisions.md"
        _, heading, body = decisions.read_text(encoding="utf-8").partition("## Repository review\n")
        self.assertTrue(heading, "Missing repository review section in the decision index")
        review = body.partition("\n## ")[0]
        for source in (
            "../VERSION", "README.md", "vision.md", "scope.md", "art-direction.md",
            "visual-fidelity.md", "city-life-contract.md", "proposals/phantom-blade-zero.md",
        ):
            with self.subTest(source=source):
                self.assertIn(f"]({source})", review)
                self.assertTrue((decisions.parent / source).is_file())

    def test_repository_review_reaches_every_configured_role(self) -> None:
        cfg = json.loads((REPO_ROOT / ".agents/orchestrator.json").read_text(encoding="utf-8"))
        pipeline = cfg["releasePipeline"]
        roles = [
            *cfg["workers"].values(), *pipeline["remediation"].values(),
            *cfg["issuesPipeline"]["remediation"].values(),
            pipeline["escalation"], pipeline["documentation"],
        ]
        prompts = {role["rolePrompt"] for role in roles}
        prompts.update({
            "AGENTS.md", "CLAUDE.md", ".agents/skills/orchestrator/SKILL.md", ".agents/skills/issues-pipeline/SKILL.md",
        })
        release = (REPO_ROOT / ".agents/skills/release-pipeline/SKILL.md").read_text(encoding="utf-8")
        reference = "docs/decisions.md#repository-review"
        for path in sorted(prompts):
            with self.subTest(prompt=path):
                self.assertIn(reference, (REPO_ROOT / path).read_text(encoding="utf-8"))
        # Council seats receive an inline brief instead of a configured role file.
        self.assertIn(reference, release.partition("## Step 0")[0])
        council = release.partition("### 1B.")[2].partition("### 1C.")[0]
        self.assertIn(reference, council)

    def test_real_repo_config_valid_and_claude_skill_mirrors_in_sync(self) -> None:
        real_cfg = REPO_ROOT / ".agents" / "orchestrator.json"
        rc, out = run_cli(["validate", "--config", str(real_cfg), "--repo", str(REPO_ROOT)])
        self.assertEqual(rc, 0, msg=out)
        self.assertTrue(json.loads(out)["valid"])

        cfg = json.loads(real_cfg.read_text(encoding="utf-8"))
        tc = cfg["workspace"]["toolConcurrency"]
        self.assertEqual(tc["default"], 3)
        self.assertEqual(tc["hosts"]["DESKTOP-R78U3KH"], 4)
        self.assertEqual(tc["hosts"]["DESKTOP-17M6601"], 3)
        for bad_tc in (
            "invalid",
            {"default": 0, "hosts": {}},
            {"default": True, "hosts": {}},
            {"default": 3, "hosts": []},
            {"default": 3, "hosts": {"": 4}},
            {"default": 3, "hosts": {"DESKTOP-R78U3KH": 0}},
            {"default": 3, "hosts": {"DESKTOP-R78U3KH": True}},
        ):
            bad_tc_cfg = copy.deepcopy(cfg)
            bad_tc_cfg["workspace"]["toolConcurrency"] = bad_tc
            errs = mod.validate_config(bad_tc_cfg, REPO_ROOT)
            self.assertTrue(
                any("workspace.toolConcurrency" in e for e in errs),
                msg=f"Expected workspace.toolConcurrency error for {bad_tc!r}, got {errs}",
            )
        self.assertNotIn("implementer", cfg["workers"])
        self.assertEqual(sorted(cfg["workers"].keys()), ["researcher", "technical-artist"])
        self.assertNotIn("audit", cfg)
        self.assertIn("releasePipeline", cfg)
        rp = cfg["releasePipeline"]
        self.assertNotIn("poller", rp)
        self.assertIn("dispatch", rp)
        coord = rp["coordinator"]
        self.assertEqual(coord["options"], {"reasoningEffort": "high", "serviceTier": "default"})
        codex_seat = next(s for s in rp["council"] if s["id"] == "codex")
        self.assertEqual(codex_seat["options"], {"reasoningEffort": "high", "serviceTier": "default"})
        rem = rp["remediation"]
        self.assertEqual(rem["implementer"]["providerInstanceId"], "codex")
        self.assertEqual(rem["implementer"]["model"], "gpt-6.3-astra")
        self.assertEqual(rem["implementer"]["options"], {"reasoningEffort": "high", "serviceTier": "default"})
        self.assertEqual(rem["technical-artist"]["providerInstanceId"], "codex")
        self.assertEqual(rem["technical-artist"]["model"], "gpt-6.3-astra")
        self.assertEqual(rem["technical-artist"]["options"], {"reasoningEffort": "high", "serviceTier": "default"})
        self.assertEqual(
            rem["technical-artist"]["fallback"],
            {"providerInstanceId": "claudeAgent", "model": "claude-opus-5-6", "options": {"effort": "high"}},
        )
        esc = rp["escalation"]
        self.assertEqual(esc["providerInstanceId"], "codex")
        self.assertEqual(esc["model"], "gpt-6.3-astra")
        self.assertEqual(esc["options"], {"reasoningEffort": "high", "serviceTier": "default"})
        self.assertEqual(esc["rolePrompt"], ".agents/skills/release-pipeline/roles/escalation.md")
        self.assertTrue(esc["fullAuthority"])
        self.assertEqual(
            esc["triggers"],
            [
                "merge_conflict",
                "remediation_budget_exhausted",
                "no_valid_fix_produced",
                "unauthorized_or_forbidden_edit",
                "pre_push_security_failed",
                "gate_blocked_exit_2",
                "council_seat_failed",
            ],
        )
        doc_cfg = rp["documentation"]
        self.assertTrue(doc_cfg["enabled"])
        self.assertEqual(doc_cfg["providerInstanceId"], "antigravity")
        self.assertEqual(doc_cfg["model"], "gemini-4-neon")
        self.assertEqual(doc_cfg["options"], {"thought_level": "medium"})
        self.assertEqual(
            doc_cfg["fallback"],
            {"providerInstanceId": "claudeAgent", "model": "claude-opus-5-6", "options": {"effort": "medium"}},
        )
        self.assertEqual(doc_cfg["rolePrompt"], ".agents/skills/release-pipeline/roles/documentation.md")
        self.assertEqual(doc_cfg["maxRounds"], 1)
        self.assertFalse(doc_cfg["allowNewDocs"])
        self.assertIn("quality-gates/README.md", doc_cfg["allowedDocPaths"])
        self.assertIn("docs/decisions.md", doc_cfg["immutableDocPaths"])

        # Validate releasePipeline.documentation slot appears in show output
        rc_show, out_show = run_cli(["show", "--config", str(real_cfg), "--format", "json"])
        self.assertEqual(rc_show, 0)
        slot_names = [r["slot"] for r in json.loads(out_show)["slots"]]
        self.assertIn("releasePipeline.documentation", slot_names)

        # Reject protected, non-canonical, or non-Markdown paths inside releasePipeline.documentation.allowedDocPaths
        for bad_doc_path in (
            "docs/decisions.md",
            "./docs/decisions.md",
            "docs/./decisions.md",
            "docs//decisions.md",
            "docs/../.agents/orchestrator.json",
            "docs/tech-debt.md",
            ".agents/skills/release-pipeline/SKILL.md",
            "docs/specs/v0.1.0.md",
            "Source/Core.cpp",
            "quality-gates/run_gates.py",
            "C:docs/scope.md",
        ):
            bad_doc_cfg = copy.deepcopy(cfg)
            bad_doc_cfg["releasePipeline"]["documentation"]["allowedDocPaths"].append(bad_doc_path)
            errs = mod.validate_config(bad_doc_cfg, REPO_ROOT)
            self.assertTrue(
                any("documentation.allowedDocPaths" in e for e in errs),
                msg=f"Expected protected allowedDocPaths rejection for {bad_doc_path!r}, got {errs}",
            )

        # Reject invalid documentation.enabled / maxRounds
        bad_en = copy.deepcopy(cfg)
        bad_en["releasePipeline"]["documentation"]["enabled"] = "yes"
        self.assertTrue(any("documentation.enabled" in e for e in mod.validate_config(bad_en, REPO_ROOT)))
        bad_mr = copy.deepcopy(cfg)
        bad_mr["releasePipeline"]["documentation"]["maxRounds"] = 0
        self.assertTrue(any("documentation.maxRounds" in e for e in mod.validate_config(bad_mr, REPO_ROOT)))
        rel = rp["release"]
        self.assertTrue(rel["enabled"])
        self.assertTrue(rel["mergeOnPass"])
        self.assertEqual(rel["mergeMethod"], "merge")
        self.assertTrue(rel["buildAndReleaseOnGameChanges"])
        self.assertEqual(rel["platform"], "Win64")
        self.assertEqual(rel["clientConfig"], "Shipping")
        self.assertFalse(rel["draft"])
        self.assertFalse(rel["prerelease"])
        self.assertTrue(rel["autoBumpPatch"])
        self.assertEqual(
            rp["gates"],
            [
                "repo-hygiene",
                "config-integrity",
                "security-privacy",
                "python-quality",
                "ue5-cpp-safety",
                "code-quality",
                "correctness-maintainability",
                "data-integrity",
            ],
        )
        self.assertNotIn("test-impact", rp["gates"])
        self.assertIn("test-impact", mod.KNOWN_GATES)
        gr = rp["gateRunner"]
        self.assertTrue(gr["parallel"])
        self.assertEqual(gr["maxWorkers"], 0)
        self.assertTrue(gr["failFastOnMergeConflict"])
        self.assertTrue(gr["autoResolveMergeConflicts"])
        self.assertTrue(gr["failFastBeforeCouncil"])
        self.assertEqual(gr["maxGateRemediationRounds"], 2)
        self.assertTrue(gr["runImpactedTestsAfterStaticPass"])
        self.assertTrue(bool(gr["cacheDir"]))

        trig = rp["trigger"]
        self.assertEqual(trig["mode"], "github-webhook")
        self.assertEqual(trig["workflow"], ".github/workflows/release-pipeline-trigger.yml")
        self.assertTrue((REPO_ROOT / trig["workflow"]).is_file())
        self.assertTrue(trig["webhookTaskId"].startswith("scheduled-task:"))
        self.assertEqual(trig["signatureHeader"], "x-t3-signature")
        self.assertEqual(trig["signaturePrefix"], "sha256=")
        self.assertEqual(rp["dispatch"]["maxConcurrentAudits"], 1)
        self.assertEqual(rp["dispatch"]["retryCooldownSeconds"], 120)

        for bad_val in (-1, True, "120"):
            bad_cfg = copy.deepcopy(cfg)
            bad_cfg["releasePipeline"]["dispatch"]["retryCooldownSeconds"] = bad_val
            errs = mod.validate_config(bad_cfg, REPO_ROOT)
            self.assertTrue(
                any("releasePipeline.dispatch.retryCooldownSeconds" in e for e in errs),
                msg=f"Expected retryCooldownSeconds error for {bad_val!r}, got {errs}",
            )

        # test-impact is reserved for runner-controlled Phase 2 (rejected in releasePipeline.gates even when disabled)
        for run_imp in (True, False):
            bad_ti_cfg = copy.deepcopy(cfg)
            bad_ti_cfg["releasePipeline"]["gateRunner"]["runImpactedTestsAfterStaticPass"] = run_imp
            bad_ti_cfg["releasePipeline"]["gates"].append("test-impact")
            errs = mod.validate_config(bad_ti_cfg, REPO_ROOT)
            self.assertTrue(
                any("test-impact" in e and "releasePipeline.gates" in e for e in errs),
                msg=f"Expected releasePipeline.gates test-impact rejection for runImp={run_imp}, got {errs}",
            )

        # Phase 1A-1 security prerequisites required whenever runImpactedTestsAfterStaticPass is enabled
        for req_gate in ("security-privacy", "python-quality"):
            bad_sec_cfg = copy.deepcopy(cfg)
            bad_sec_cfg["releasePipeline"]["gates"] = [g for g in bad_sec_cfg["releasePipeline"]["gates"] if g != req_gate]
            bad_sec_cfg["releasePipeline"]["gateRunner"]["runImpactedTestsAfterStaticPass"] = True
            errs = mod.validate_config(bad_sec_cfg, REPO_ROOT)
            self.assertTrue(
                any(req_gate in e and "releasePipeline.gates" in e for e in errs),
                msg=f"Expected missing {req_gate} error, got {errs}",
            )
            bad_sec_cfg["releasePipeline"]["gateRunner"]["runImpactedTestsAfterStaticPass"] = False
            self.assertEqual(mod.validate_config(bad_sec_cfg, REPO_ROOT), [])

        for skill in ("orchestrator", "release-pipeline", "issues-pipeline", "workflow"):
            canonical = (REPO_ROOT / ".agents" / "skills" / skill / "SKILL.md").read_bytes()
            mirror = (REPO_ROOT / ".claude" / "skills" / skill / "SKILL.md").read_bytes()
            self.assertEqual(canonical, mirror, msg=f".claude/skills/{skill}/SKILL.md drifted from .agents")


if __name__ == "__main__":
    unittest.main()
