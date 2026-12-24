"""Comprehensive regression tests for workflow_config.py and skill mirrors."""

from __future__ import annotations

import contextlib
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
                        "gates": ["code-quality", "security-privacy", "correctness-maintainability"],
                        "remediationRouting": {"code": "implementer", "art": "technical-artist"},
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
                "audit.poller",
            ],
        )
        rc_t, table = run_cli(["show", "--config", str(self.cfg_path), "--format", "table"])
        self.assertEqual(rc_t, 0)
        self.assertIn("countsAsCouncilSeat=true (auto)", table)

    def _set_slot(self, slot: str, provider: str, model: str, *extra: str, stdin_text: str | None = None) -> dict:
        argv = ["set", "--config", str(self.cfg_path), "--slot", slot, "--provider", provider, "--model", model, *extra]
        rc, out = run_cli(argv, stdin_text=stdin_text)
        self.assertEqual(rc, 0, msg=out)
        return json.loads(out)["updated"]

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

    def test_validate_rejects_malformed_schema_and_escaping_paths(self) -> None:
        bad = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        bad["workers"]["implementer"]["options"] = "bad"
        bad["workers"]["researcher"]["rolePrompt"] = "../outside.md"
        bad["audit"]["council"].append({"id": "codex", "providerInstanceId": None, "model": "", "options": []})
        bad["audit"]["poller"]["allowedAuthors"] = []
        bad["audit"]["gates"] = ["not-a-real-gate"]
        bad["audit"]["techDebtFile"] = "../escape.md"
        bad_path = self.root / ".agents" / "bad.json"
        bad_path.write_text(json.dumps(bad), encoding="utf-8", newline="\n")

        rc, out = run_cli(["validate", "--config", str(bad_path), "--repo", str(self.root)])
        self.assertEqual(rc, 1)
        payload = json.loads(out)
        self.assertFalse(payload["valid"])
        joined = "\n".join(payload["errors"])
        self.assertIn("options must be a JSON object", joined)
        self.assertIn("rolePrompt", joined)
        self.assertIn("duplicate seat id", joined)
        self.assertIn("allowedAuthors", joined)
        self.assertIn("audit.gates", joined)
        self.assertIn("audit.techDebtFile", joined)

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

    def test_real_repo_config_valid_and_claude_skill_mirrors_in_sync(self) -> None:
        real_cfg = REPO_ROOT / ".agents" / "orchestrator.json"
        rc, out = run_cli(["validate", "--config", str(real_cfg), "--repo", str(REPO_ROOT)])
        self.assertEqual(rc, 0, msg=out)
        self.assertTrue(json.loads(out)["valid"])

        for skill in ("orchestrator", "pr-audit", "workflow"):
            canonical = (REPO_ROOT / ".agents" / "skills" / skill / "SKILL.md").read_bytes()
            mirror = (REPO_ROOT / ".claude" / "skills" / skill / "SKILL.md").read_bytes()
            self.assertEqual(canonical, mirror, msg=f".claude/skills/{skill}/SKILL.md drifted from .agents")


if __name__ == "__main__":
    unittest.main()
