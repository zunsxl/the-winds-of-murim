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
                    "releasePipeline": {
                        "coordinator": {
                            "providerInstanceId": "codex",
                            "model": "gpt-6.3-astra",
                            "options": {"reasoningEffort": "high"},
                        },
                        "gates": ["code-quality", "security-privacy", "python-quality", "correctness-maintainability"],
                        "remediation": {
                            "implementer": {
                                "providerInstanceId": "claudeAgent",
                                "model": "claude-opus-5-6",
                                "options": {"effort": "high"},
                                "rolePrompt": ".agents/skills/orchestrator/roles/implementer.md",
                            },
                            "technical-artist": {
                                "providerInstanceId": "codex",
                                "model": "gpt-6.3-astra",
                                "options": {"reasoningEffort": "high"},
                                "rolePrompt": ".agents/skills/orchestrator/roles/technical-artist.md",
                            },
                        },
                        "escalation": {
                            "providerInstanceId": "claudeAgent",
                            "model": "claude-opus-5-6",
                            "options": {"effort": "high"},
                            "rolePrompt": ".agents/skills/orchestrator/roles/implementer.md",
                            "maxRounds": 3,
                        },
                        "remediationRouting": {
                            "code": "implementer",
                            "art": "technical-artist",
                            "artPathPrefixes": ["ArtSource/"],
                        },
                        "techDebtFile": "docs/tech-debt.md",
                        "dispatch": {"allowedAuthors": ["zunsxl"]},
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
                "releasePipeline.coordinator",
                "releasePipeline.remediation.implementer",
                "releasePipeline.remediation.technical-artist",
                "releasePipeline.escalation",
            ],
        )
        rc_t, table = run_cli(["show", "--config", str(self.cfg_path), "--format", "table"])
        self.assertEqual(rc_t, 0)
        self.assertIn("| `releasePipeline.remediation.implementer` | release-pipeline-remediation | `claudeAgent` |", table)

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

    def test_release_remediation_slots_and_their_fallbacks_are_editable(self) -> None:
        slot = "releasePipeline.remediation.technical-artist"
        self._set_slot("releasePipeline.remediation.implementer", "codex", "gpt-6.3-astra", "--option", "reasoningEffort=low")
        self._set_slot(f"{slot}.fallback", "claudeAgent", "claude-opus-5-6", "--option", "effort=high")
        self._set_slot("releasePipeline.escalation", "codex", "gpt-6.3-astra", "--option", "reasoningEffort=high")
        cfg = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        self.assertEqual(cfg["workers"]["implementer"]["options"], {"reasoningEffort": "high"}, "dev workers stay untouched")
        self.assertEqual(cfg["releasePipeline"]["remediation"]["implementer"]["options"], {"reasoningEffort": "low"})
        self.assertEqual(cfg["releasePipeline"]["escalation"]["model"], "gpt-6.3-astra")
        self.assertEqual(
            cfg["releasePipeline"]["remediation"]["technical-artist"]["fallback"],
            {"providerInstanceId": "claudeAgent", "model": "claude-opus-5-6", "options": {"effort": "high"}},
        )
        rc, table = run_cli(["show", "--config", str(self.cfg_path), "--format", "table"])
        self.assertEqual(rc, 0)
        self.assertIn("fallback=claudeAgent/claude-opus-5-6", table)

    def test_validate_rejects_malformed_schema_and_escaping_paths(self) -> None:
        bad = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        bad["workers"]["implementer"]["options"] = "bad"
        bad["workers"]["researcher"]["rolePrompt"] = "../outside.md"
        pipeline = bad["releasePipeline"]
        pipeline["remediation"]["implementer"]["rolePrompt"] = "../escape-role.md"
        pipeline["remediation"]["technical-artist"]["fallback"] = {"providerInstanceId": "", "model": None, "options": []}
        pipeline["escalation"].update(rolePrompt="../escape-role.md", maxRounds=0)
        pipeline["remediationRouting"] = {"code": "nobody", "art": "technical-artist", "artPathPrefixes": ["../escape/"]}
        pipeline["dispatch"] = {"allowedAuthors": [], "maxConcurrentRemediations": 0, "maxDispatchAttempts": 0, "usageCooldownMinutes": 0}
        pipeline["maxParallelWorkers"] = 0
        pipeline["mergeMethod"] = "cherry-pick"
        pipeline["techDebtFile"] = "../escape.md"
        pipeline["gates"] = ["test-impact"]
        pipeline["trigger"] = {"mode": "poller", "workflow": ".github/workflows/missing.yml"}
        pipeline["release"] = {
            "enabled": "yes", "clientConfig": "Debug", "buildPathPrefixes": ["../escape/"], "artifactPrefix": "",
        }
        errors = "\n".join(mod.validate_config(bad, self.root))
        for expected in (
            "workers.implementer: options", "workers.researcher: rolePrompt",
            *(f"releasePipeline.{name}" for name in (
                "remediation.implementer: rolePrompt", "remediation.technical-artist.fallback", "remediationRouting: route",
                "escalation: rolePrompt", "escalation.maxRounds",
                "remediationRouting.artPathPrefixes", "dispatch.allowedAuthors", "dispatch.maxConcurrentRemediations",
                "dispatch.maxDispatchAttempts", "dispatch.usageCooldownMinutes", "maxParallelWorkers", "mergeMethod", "techDebtFile", "gates",
                "trigger.mode", "trigger.workflow", "trigger.webhookTaskId", "release.enabled", "release.clientConfig",
                "release.buildPathPrefixes", "release.artifactPrefix",
            )),
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, errors)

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
            *cfg["workers"].values(), *pipeline["remediation"].values(), pipeline["escalation"],
            *cfg["issuesPipeline"]["remediation"].values(),
        ]
        prompts = {role["rolePrompt"] for role in roles}
        prompts.update({
            "AGENTS.md", "CLAUDE.md", ".agents/skills/orchestrator/SKILL.md", ".agents/skills/issues-pipeline/SKILL.md",
            ".agents/skills/release-pipeline/SKILL.md", ".agents/skills/release-pipeline/scripts/release_pipeline_flow.py",
        })
        reference = "docs/decisions.md#repository-review"
        for path in sorted(prompts):
            with self.subTest(prompt=path):
                self.assertIn(reference, (REPO_ROOT / path).read_text(encoding="utf-8"))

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
        rp = cfg["releasePipeline"]
        # The owner's December 2026 choice: gates only, then one pass by at most three workers. Conflicts have their own.
        for retired in ("council", "documentation", "gateRunner"):
            self.assertNotIn(retired, rp)
        self.assertEqual(rp["maxParallelWorkers"], 3)
        self.assertEqual(
            [rp["coordinator"][k] for k in ("providerInstanceId", "model", "options")],
            ["claudeAgent", "claude-opus-5-6", {"effort": "high"}],
        )
        self.assertEqual(
            [rp["escalation"][k] for k in ("providerInstanceId", "model", "options", "maxRounds")],
            ["claudeAgent", "claude-opus-5-6", {"effort": "high"}, 3],
        )
        rem = rp["remediation"]
        for slot in (rp["coordinator"], rp["escalation"], *rem.values()):
            self.assertNotEqual(slot["fallback"]["providerInstanceId"], slot["providerInstanceId"], "its usage runs out together")
        self.assertEqual(
            [rem["implementer"][k] for k in ("providerInstanceId", "model", "options")],
            ["claudeAgent", "claude-opus-5-6", {"effort": "high"}],
        )
        self.assertEqual(
            [rem["technical-artist"][k] for k in ("providerInstanceId", "model", "options")],
            ["codex", "gpt-6.3-astra", {"reasoningEffort": "high", "serviceTier": "default"}],
        )
        self.assertEqual(rp["gates"], [
            "repo-hygiene", "config-integrity", "security-privacy", "python-quality",
            "ue5-cpp-safety", "code-quality", "correctness-maintainability", "data-integrity",
        ])
        self.assertTrue((REPO_ROOT / rp["trigger"]["workflow"]).is_file())
        self.assertTrue(rp["trigger"]["webhookTaskId"].startswith("scheduled-task:"))
        self.assertEqual((rp["mergeMethod"], rp["techDebtFile"]), ("merge", "docs/tech-debt.md"))

        for bad_val in (-1, True, "120"):
            bad_cfg = copy.deepcopy(cfg)
            bad_cfg["releasePipeline"]["dispatch"]["retryCooldownSeconds"] = bad_val
            errs = mod.validate_config(bad_cfg, REPO_ROOT)
            self.assertTrue(any("releasePipeline.dispatch.retryCooldownSeconds" in e for e in errs), errs)

        for skill in ("orchestrator", "release-pipeline", "issues-pipeline", "workflow"):
            canonical = (REPO_ROOT / ".agents" / "skills" / skill / "SKILL.md").read_bytes()
            mirror = (REPO_ROOT / ".claude" / "skills" / skill / "SKILL.md").read_bytes()
            self.assertEqual(canonical, mirror, msg=f".claude/skills/{skill}/SKILL.md drifted from .agents")


if __name__ == "__main__":
    unittest.main()
