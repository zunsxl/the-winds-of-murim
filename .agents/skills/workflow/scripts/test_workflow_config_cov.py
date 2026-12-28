"""Focused coverage tests for workflow_config.py validation, options parsing, persistence, and CLI branches."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parents[3]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import workflow_config as mod  # noqa: E402


def _run_cli(argv: list[str], stdin_text: str | None = None) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        if stdin_text is not None:
            with mock.patch.object(sys, "stdin", io.StringIO(stdin_text)):
                rc = mod.main(argv)
        else:
            rc = mod.main(argv)
    return rc, buf.getvalue()


def _minimal_valid_config(repo_root: Path) -> dict[str, Any]:
    roles_dir = repo_root / ".agents" / "skills" / "orchestrator" / "roles"
    roles_dir.mkdir(parents=True, exist_ok=True)
    for name in ("implementer.md", "technical-artist.md"):
        (roles_dir / name).write_text("# role\n", encoding="utf-8", newline="\n")
    wf_dir = repo_root / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    (wf_dir / "pr-quality-gates.yml").write_text("name: PR\n", encoding="utf-8", newline="\n")
    (wf_dir / "issues-pipeline-trigger.yml").write_text("name: Issues\n", encoding="utf-8", newline="\n")
    return {
        "schemaVersion": 1,
        "workers": {
            "implementer": {
                "providerInstanceId": "codex",
                "model": "gpt-6.3-astra",
                "options": {"reasoningEffort": "high"},
                "rolePrompt": ".agents/skills/orchestrator/roles/implementer.md",
            },
        },
        "releasePipeline": {
            "coordinator": {"providerInstanceId": "claudeAgent", "model": "claude-opus-5-6", "options": {}},
            "gates": ["python-quality", "code-quality"],
            "remediation": {
                "implementer": {
                    "providerInstanceId": "claudeAgent",
                    "model": "claude-opus-5-6",
                    "options": {},
                    "rolePrompt": ".agents/skills/orchestrator/roles/implementer.md",
                },
                "technical-artist": {
                    "providerInstanceId": "codex",
                    "model": "gpt-6.3-astra",
                    "options": {},
                    "rolePrompt": ".agents/skills/orchestrator/roles/technical-artist.md",
                },
            },
            "escalation": {
                "providerInstanceId": "claudeAgent",
                "model": "claude-opus-5-6",
                "options": {},
                "rolePrompt": ".agents/skills/orchestrator/roles/implementer.md",
                "maxRounds": 2,
            },
            "remediationRouting": {
                "code": "implementer",
                "art": "technical-artist",
                "artPathPrefixes": ["ArtSource/"],
            },
            "techDebtFile": "docs/tech-debt.md",
            "dispatch": {"allowedAuthors": ["zunsxl"]},
            "trigger": {
                "mode": "github-webhook",
                "workflow": ".github/workflows/pr-quality-gates.yml",
                "webhookTaskId": "scheduled-task:rel-1",
                "webhookTaskTitle": "Release",
                "signatureHeader": "X-T3-Signature",
                "signaturePrefix": "sha256=",
            },
        },
    }


class TestWorkflowConfigPersistenceAndFormatting(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_load_config_rejects_non_object_json(self) -> None:
        bad_path = self.tmp / "list.json"
        bad_path.write_text('["not", "an", "object"]\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Expected JSON object"):
            mod.load_config(bad_path)

    def test_save_config_permission_retry_succeeds_and_exhaustion_cleans_temp(self) -> None:
        target = self.tmp / "nested" / "orchestrator.json"
        real_replace = os.replace
        calls = {"n": 0}

        def flaky_replace(src: Any, dst: Any) -> None:
            calls["n"] += 1
            if calls["n"] < 3:
                raise PermissionError("locked by antivirus")
            real_replace(src, dst)

        with mock.patch.object(mod.os, "replace", side_effect=flaky_replace), mock.patch.object(mod.time, "sleep") as sleep_mock:
            mod.save_config(target, {"ok": True})
        self.assertEqual(mod.load_config(target), {"ok": True})
        self.assertEqual(sleep_mock.call_count, 2)

        with (
            mock.patch.object(mod.os, "replace", side_effect=PermissionError("permanently locked")),
            mock.patch.object(mod.time, "sleep") as sleep_mock2,
            self.assertRaises(PermissionError),
        ):
            mod.save_config(target, {"ok": False})
        self.assertEqual(sleep_mock2.call_count, mod.REPLACE_RETRIES - 1)
        leftover = list(target.parent.glob(".orchestrator-*.tmp"))
        self.assertEqual(leftover, [])

        with mock.patch.object(mod.os, "replace", side_effect=OSError("disk full")), self.assertRaises(OSError):
            mod.save_config(target, {"ok": False})
        self.assertEqual(list(target.parent.glob(".orchestrator-*.tmp")), [])

    def test_slot_formatting_and_collection_edge_cases(self) -> None:
        sparse = {
            "workers": "not-a-dict",
            "releasePipeline": "not-a-dict",
            "issuesPipeline": {"coordinator": "not-a-dict"},
            "verificationPipeline": {
                "coordinator": {"providerInstanceId": "codex", "model": "m1", "options": "raw-opts"},
                "artAudit": {"auditor": {"providerInstanceId": "codex", "model": "m2", "options": {}, "fallback": {
                    "providerInstanceId": "claudeAgent", "model": "m3", "options": None,
                }}},
            },
        }
        rows = mod.collect_slots(sparse)
        self.assertEqual([r["slot"] for r in rows], ["verificationPipeline.coordinator", "verificationPipeline.artAudit.auditor"])
        self.assertEqual(mod.format_slot_notes(rows[0]), "")
        self.assertIn("fallback=claudeAgent/m3 None", mod.format_slot_notes(rows[1]))
        table = mod.format_table(rows)
        self.assertIn("`raw-opts`", table)
        self.assertIn("fallback=claudeAgent/m3 None", table)

    def test_resolve_slot_creates_worker_fallback_when_absent(self) -> None:
        cfg = _minimal_valid_config(self.tmp)
        fb = mod.resolve_slot_entry(cfg, "implementer.fallback")
        self.assertEqual(fb, {})
        self.assertIs(cfg["workers"]["implementer"]["fallback"], fb)


class TestWorkflowConfigOptionsParsing(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.parser = mod.build_parser()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _parse_set(self, *extra: str) -> Any:
        return self.parser.parse_args(["set", "--slot", "implementer", "--provider", "codex", "--model", "m", *extra])

    def test_coerce_option_value_types(self) -> None:
        self.assertIs(mod.coerce_option_value("true"), True)
        self.assertIs(mod.coerce_option_value(" FALSE "), False)
        self.assertEqual(mod.coerce_option_value("42"), 42)
        self.assertEqual(mod.coerce_option_value("-15"), -15)
        self.assertEqual(mod.coerce_option_value("0"), 0)
        self.assertEqual(mod.coerce_option_value("-abc"), "-abc")
        self.assertEqual(mod.coerce_option_value("high"), "high")

    def test_parse_options_args_all_sources_and_errors(self) -> None:
        with self.assertRaisesRegex(ValueError, "Use only one of"):
            mod.parse_options_args(self._parse_set("--clear-options", "--option", "a=1"), {})

        opts_file = self.tmp / "opts.json"
        opts_file.write_text('{"effort": "medium", "retries": 2}\n', encoding="utf-8")
        self.assertEqual(
            mod.parse_options_args(self._parse_set("--options-file", str(opts_file)), {}),
            {"effort": "medium", "retries": 2},
        )
        bad_file = self.tmp / "bad.json"
        bad_file.write_text("[1, 2]\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "--options-file must decode to a JSON object"):
            mod.parse_options_args(self._parse_set("--options-file", str(bad_file)), {})

        self.assertEqual(
            mod.parse_options_args(self._parse_set("--options-json", '{"a": true, "n": -3}'), {}),
            {"a": True, "n": -3},
        )
        with self.assertRaisesRegex(ValueError, "--options-json must decode to a JSON object"):
            mod.parse_options_args(self._parse_set("--options-json", '"scalar"'), {})

        for bad_pair in ("missing_equals", "=no_key", "   =blank_key"):
            with self.subTest(bad_pair=bad_pair), self.assertRaisesRegex(ValueError, "Invalid --option"):
                mod.parse_options_args(self._parse_set("--option", bad_pair), {})

        self.assertEqual(
            mod.parse_options_args(self._parse_set("--option", "flag=false", "--option", "count=-2"), {}),
            {"flag": False, "count": -2},
        )
        self.assertEqual(mod.parse_options_args(self._parse_set(), "not-a-dict"), {})


class TestWorkflowConfigValidationBranches(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.outside = self.tmp / "outside"
        self.outside.mkdir()
        self.cfg = _minimal_valid_config(self.repo)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_helper_path_guards(self) -> None:
        existing = self.repo / "ok.txt"
        existing.write_text("hi\n", encoding="utf-8")
        self.assertTrue(mod.is_contained_file(self.repo, "ok.txt"))
        for bad in (None, "", "  ", "ok.txt\x00x", str(existing), "../outside", "missing.txt"):
            with self.subTest(bad=bad):
                self.assertFalse(mod.is_contained_file(self.repo, bad))

        self.assertTrue(mod._is_safe_rel_filter_path("Source/MurimCore/"))
        for bad in (None, "", "   ", "/abs/path", "a/../b", str(self.repo / "a")):
            with self.subTest(rel_bad=bad):
                self.assertFalse(mod._is_safe_rel_filter_path(bad))

        self.assertIsNone(mod._outside_worktree(None, self.repo))
        self.assertIsNone(mod._outside_worktree("relative/file.json", self.repo))
        self.assertIsNone(mod._outside_worktree(str(self.repo / "in.json"), self.repo))
        self.assertIsNone(mod._outside_worktree(str(self.repo.parent), self.repo))
        self.assertEqual(mod._outside_worktree(str(self.outside / "s.json"), self.repo), (self.outside / "s.json").resolve())

    def test_nested_fallback_and_non_object_sections_rejected(self) -> None:
        errors: list[str] = []
        mod.validate_model_entry(
            "slot",
            {
                "providerInstanceId": "codex",
                "model": "m1",
                "options": {},
                "fallback": {
                    "providerInstanceId": "claudeAgent",
                    "model": "m2",
                    "options": {},
                    "fallback": {"providerInstanceId": "antigravity", "model": "m3", "options": {}},
                },
            },
            errors,
        )
        self.assertTrue(any("nested fallbacks are not supported" in e for e in errors), errors)

        bad_top = {
            "workspace": "invalid",
            "workers": {},
            "releasePipeline": "invalid",
            "issuesPipeline": "invalid",
        }
        errs = mod.validate_config(bad_top, self.repo)
        for prefix in ("workspace:", "workers:", "releasePipeline:", "issuesPipeline:"):
            self.assertTrue(any(e.startswith(prefix) for e in errs), (prefix, errs))

    def test_workspace_without_tool_concurrency_and_hosts_none(self) -> None:
        cfg = copy.deepcopy(self.cfg)
        cfg["workspace"] = {}
        self.assertEqual(mod.validate_config(cfg, self.repo), [])
        cfg["workspace"] = {"toolConcurrency": {"default": 2}}
        self.assertEqual(mod.validate_config(cfg, self.repo), [])

    def test_release_pipeline_structural_error_branches(self) -> None:
        cfg = copy.deepcopy(self.cfg)
        rp = cfg["releasePipeline"]
        rp["remediation"] = []
        rp["remediationRouting"] = "bad"
        rp["release"] = "not-a-dict"
        rp["trigger"] = "not-a-dict"
        rp["dispatch"] = "not-a-dict"
        rp["gates"] = ["unknown-gate"]
        rp["techDebtFile"] = str(self.outside / "debt.md")
        errs = "\n".join(mod.validate_config(cfg, self.repo))
        for expected in (
            "releasePipeline.remediation: must be a non-empty JSON object",
            "releasePipeline.remediationRouting: must be a JSON object",
            "releasePipeline.release: must be a JSON object",
            "releasePipeline.trigger: must be a JSON object",
            "releasePipeline.dispatch: must be a JSON object",
            "releasePipeline.gates: must be a non-empty list",
            "releasePipeline.techDebtFile: must be a relative path",
        ):
            self.assertIn(expected, errs)

    def test_release_build_exact_paths_and_string_fields(self) -> None:
        errors: list[str] = []
        mod.validate_release_build(
            {
                "enabled": True,
                "platform": " ",
                "tagPrefix": 123,
                "buildLockFile": "",
                "buildExactPaths": "not-a-list",
            },
            errors,
        )
        for key in ("platform", "tagPrefix", "buildLockFile", "buildExactPaths"):
            self.assertTrue(any(f"releasePipeline.release.{key}" in e for e in errors), (key, errors))

    def test_issues_pipeline_trigger_and_state_error_branches(self) -> None:
        cfg = copy.deepcopy(self.cfg)
        cfg["issuesPipeline"] = {
            "coordinator": {"providerInstanceId": "codex", "model": "m", "options": {}},
            "remediation": cfg["releasePipeline"]["remediation"],
            "remediationRouting": cfg["releasePipeline"]["remediationRouting"],
            "trigger": "not-a-dict",
            "dispatch": {
                "allowedAuthors": ["zunsxl", " "],
                "retryCooldownSeconds": 0,
                "maxDispatchAttempts": 1,
                "stateFile": str(self.outside),  # directory -> rejected
                "createdSince": None,
            },
            "maxRemediationRounds": 1,
        }
        errs = "\n".join(mod.validate_config(cfg, self.repo))
        for expected in (
            "issuesPipeline.trigger: must be a JSON object",
            "issuesPipeline.dispatch.allowedAuthors",
            "issuesPipeline.dispatch.stateFile",
            "issuesPipeline.dispatch.createdSince",
        ):
            self.assertIn(expected, errs)

        cfg2 = copy.deepcopy(self.cfg)
        cfg2["issuesPipeline"] = {
            "coordinator": {"providerInstanceId": "codex", "model": "m", "options": {}},
            "remediation": cfg2["releasePipeline"]["remediation"],
            "remediationRouting": cfg2["releasePipeline"]["remediationRouting"],
            "trigger": {
                "mode": "github-webhook",
                "workflow": ".github/workflows/issues-pipeline-trigger.yml",
                "webhookTaskId": "scheduled-task:iss-1",
                "webhookTaskTitle": "   ",
                "signatureHeader": "X-T3-Signature",
                "signaturePrefix": "sha256=",
            },
            "dispatch": {
                "allowedAuthors": ["zunsxl"],
                "retryCooldownSeconds": 0,
                "maxDispatchAttempts": 1,
                "stateFile": mod.DEFAULT_RELEASE_STATE,
                "createdSince": "2026-12-26T00:00:00Z",
            },
            "maxRemediationRounds": 1,
        }
        errs2 = "\n".join(mod.validate_config(cfg2, self.repo))
        self.assertIn("issuesPipeline.trigger.webhookTaskTitle", errs2)
        self.assertIn("issuesPipeline.dispatch.stateFile: must differ from the release pipeline", errs2)

    def test_verification_cache_optional_and_file_rejection(self) -> None:
        real_cfg = mod.load_config(REPO_ROOT / ".agents" / "orchestrator.json")
        cfg = copy.deepcopy(real_cfg)
        cfg["verificationPipeline"]["cache"] = {"warmBuildSeed": False}
        self.assertEqual(mod.validate_config(cfg, REPO_ROOT), [])

        bad_file = self.outside / "not_a_dir.txt"
        bad_file.write_text("file\n", encoding="utf-8")
        cfg2 = copy.deepcopy(real_cfg)
        cfg2["verificationPipeline"]["cache"]["gateCacheDir"] = str(bad_file)
        errs = mod.validate_config(cfg2, REPO_ROOT)
        self.assertTrue(any("verificationPipeline.cache.gateCacheDir" in e for e in errs), errs)


class TestWorkflowConfigCliBranches(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name).resolve() / "repo"
        self.repo.mkdir()
        self.cfg_path = self.repo / ".agents" / "orchestrator.json"
        mod.save_config(self.cfg_path, _minimal_valid_config(self.repo))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_validate_cli_exit_codes_with_default_repo_inference(self) -> None:
        rc, out = _run_cli(["validate", "--config", str(self.cfg_path)])
        self.assertEqual(rc, 0, out)
        self.assertTrue(json.loads(out)["valid"])

        broken = mod.load_config(self.cfg_path)
        broken["releasePipeline"]["gates"] = []
        mod.save_config(self.cfg_path, broken)
        rc_bad, out_bad = _run_cli(["validate", "--config", str(self.cfg_path)])
        self.assertEqual(rc_bad, 1, out_bad)
        payload = json.loads(out_bad)
        self.assertFalse(payload["valid"])
        self.assertTrue(any("releasePipeline.gates" in e for e in payload["errors"]))

    def test_set_cli_options_file_and_inline_json(self) -> None:
        opts_file = self.repo / "opts.json"
        opts_file.write_text('{"reasoningEffort": "low", "budget": 4}\n', encoding="utf-8")
        rc, out = _run_cli([
            "set", "--config", str(self.cfg_path),
            "--slot", "implementer", "--provider", "codex", "--model", "gpt-6.3-astra",
            "--options-file", str(opts_file),
        ])
        self.assertEqual(rc, 0, out)
        self.assertEqual(json.loads(out)["updated"]["options"], {"reasoningEffort": "low", "budget": 4})

        rc2, out2 = _run_cli([
            "set", "--config", str(self.cfg_path),
            "--slot", "implementer.fallback", "--provider", "claudeAgent", "--model", "claude-opus-5-6",
            "--options-json", '{"effort": "medium"}',
        ])
        self.assertEqual(rc2, 0, out2)
        self.assertEqual(json.loads(out2)["updated"]["options"], {"effort": "medium"})


if __name__ == "__main__":
    unittest.main()
