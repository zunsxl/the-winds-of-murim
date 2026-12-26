#!/usr/bin/env python3
"""Deterministic configurator and validator for .agents/orchestrator.json."""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Iterator

_QG_COMMON_PATH = Path(__file__).resolve().parents[4] / "quality-gates" / "gates" / "common.py"
_qg_common = sys.modules.get("_twom_qg_common")
if _qg_common is None:
    _qg_spec = importlib.util.spec_from_file_location("_twom_qg_common", str(_QG_COMMON_PATH))
    if _qg_spec is None or _qg_spec.loader is None:
        raise RuntimeError(f"Unable to load shared policy module: {_QG_COMMON_PATH}")
    _qg_common = importlib.util.module_from_spec(_qg_spec)
    sys.modules["_twom_qg_common"] = _qg_common
    _qg_spec.loader.exec_module(_qg_common)

WORKER_SLOTS = ("implementer", "technical-artist", "researcher")
KNOWN_GATES = frozenset(
    {
        "repo-hygiene",
        "config-integrity",
        "code-quality",
        "security-privacy",
        "correctness-maintainability",
        "ue5-cpp-safety",
        "python-quality",
        "data-integrity",
        "test-impact",
        "art-quality",
        "art-inventory",
        "product-spec",
        "requirements-architecture",
    }
)
KNOWN_ESCALATION_TRIGGERS = frozenset(
    {
        "merge_conflict",
        "remediation_budget_exhausted",
        "no_valid_fix_produced",
        "unauthorized_or_forbidden_edit",
        "pre_push_security_failed",
        "gate_blocked_exit_2",
        "council_seat_failed",
    }
)
KNOWN_MERGE_METHODS = frozenset({"merge", "squash", "rebase", "fast-forward"})
KNOWN_CLIENT_CONFIGS = frozenset({"Shipping", "Development", "Test"})
REPLACE_RETRIES = 12


def load_config(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def save_config(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".orchestrator-", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(data, indent=2) + "\n")
        for attempt in range(REPLACE_RETRIES):
            try:
                os.replace(tmp_path, path)
                return
            except PermissionError:
                if attempt + 1 >= REPLACE_RETRIES:
                    raise
                time.sleep(0.02 * (attempt + 1))
    except OSError:
        tmp_path.unlink(missing_ok=True)
        raise


def slot_row(slot: str, group: str, entry: dict[str, Any]) -> dict[str, Any]:
    row: dict[str, Any] = {
        "slot": slot,
        "group": group,
        "providerInstanceId": entry.get("providerInstanceId"),
        "model": entry.get("model"),
        "options": entry.get("options"),
    }
    if "countsAsCouncilSeat" in entry:
        row["countsAsCouncilSeat"] = bool(entry["countsAsCouncilSeat"])
    if "countsAsCouncilSeatMode" in entry:
        row["countsAsCouncilSeatMode"] = str(entry["countsAsCouncilSeatMode"])
    if "enabled" in entry:
        row["enabled"] = bool(entry["enabled"])
    if "fullAuthority" in entry:
        row["fullAuthority"] = bool(entry["fullAuthority"])
    if "maxRounds" in entry:
        row["maxRounds"] = entry["maxRounds"]
    if isinstance(entry.get("fallback"), dict):
        fb = entry["fallback"]
        row["fallback"] = {
            "providerInstanceId": fb.get("providerInstanceId"),
            "model": fb.get("model"),
            "options": fb.get("options"),
        }
    return row


def _pipeline_section(config: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    if "releasePipeline" in config:
        val = config.get("releasePipeline")
        return "releasePipeline", (val if isinstance(val, dict) else None)
    if "audit" in config:
        val = config.get("audit")
        return "audit", (val if isinstance(val, dict) else None)
    return "releasePipeline", None


def _pipeline_slots(config: dict[str, Any], *, for_update: bool = False) -> Iterator[tuple[str, str, dict[str, Any]]]:
    """Share the same live slot entries between show and set."""
    release_key, release = _pipeline_section(config)
    release_group = "release-pipeline" if release_key == "releasePipeline" else "pr-audit"
    for prefix, group, pipeline in (
        (release_key, release_group, release),
        ("issuesPipeline", "issues-pipeline", config.get("issuesPipeline")),
    ):
        if not isinstance(pipeline, dict):
            continue
        coord = pipeline.get("coordinator")
        if isinstance(coord, dict):
            yield f"{prefix}.coordinator", group, coord
        council = pipeline.get("council")
        if prefix == release_key and isinstance(council, list):
            for seat in council:
                if isinstance(seat, dict) and seat.get("id"):
                    yield f"{prefix}.council.{seat['id']}", f"{group}-council", seat
        remediation = pipeline.get("remediation")
        if isinstance(remediation, dict):
            for role_id, entry in remediation.items():
                if isinstance(entry, dict):
                    yield f"{prefix}.remediation.{role_id}", f"{group}-remediation", entry
        if prefix == release_key:
            for key in ("escalation", "documentation", "poller"):
                entry = pipeline.get(key)
                if not isinstance(entry, dict):
                    continue
                if key == "poller" and not (for_update or "providerInstanceId" in entry or "model" in entry):
                    continue
                yield f"{prefix}.{key}", group if key == "poller" else f"{group}-{key}", entry


def collect_slots(config: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    workers = config.get("workers")
    if isinstance(workers, dict):
        rows.extend(slot_row(role, "dev-worker", entry) for role, entry in workers.items() if isinstance(entry, dict))
    rows.extend(slot_row(*args) for args in _pipeline_slots(config))
    return rows


def format_slot_notes(row: dict[str, Any]) -> str:
    parts: list[str] = []
    if "countsAsCouncilSeat" in row:
        mode = row.get("countsAsCouncilSeatMode", "auto")
        val = "true" if row["countsAsCouncilSeat"] else "false"
        parts.append(f"countsAsCouncilSeat={val} ({mode})")
    if "enabled" in row:
        en = "true" if row["enabled"] else "false"
        parts.append(f"enabled={en}")
    if "fullAuthority" in row:
        auth = "true" if row["fullAuthority"] else "false"
        parts.append(f"fullAuthority={auth}")
    if "maxRounds" in row:
        parts.append(f"maxRounds={row['maxRounds']}")
    if isinstance(row.get("fallback"), dict):
        fb = row["fallback"]
        fb_opts = json.dumps(fb.get("options"), sort_keys=True) if isinstance(fb.get("options"), dict) else str(fb.get("options"))
        parts.append(f"fallback={fb.get('providerInstanceId')}/{fb.get('model')} {fb_opts}")
    return ", ".join(parts)


def format_table(rows: list[dict[str, Any]]) -> str:
    lines = [
        "| Slot | Group | Provider | Model | Options | Notes |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        opts = json.dumps(row["options"], sort_keys=True) if isinstance(row["options"], dict) else str(row["options"])
        notes = format_slot_notes(row)
        lines.append(
            f"| `{row['slot']}` | {row['group']} | `{row['providerInstanceId']}` "
            f"| `{row['model']}` | `{opts}` | {notes} |"
        )
    return "\n".join(lines)


def resolve_slot_entry(config: dict[str, Any], slot: str) -> dict[str, Any]:
    if slot.endswith(".fallback"):
        base_slot = slot[: -len(".fallback")]
        parent = resolve_slot_entry(config, base_slot)
        fb = parent.get("fallback")
        if not isinstance(fb, dict):
            fb = {}
            parent["fallback"] = fb
        return fb

    workers = config.get("workers")
    if isinstance(workers, dict) and slot in workers and isinstance(workers[slot], dict):
        return workers[slot]

    # The historical audit and releasePipeline spellings address the same slots.
    canonical = slot
    if slot.startswith(("releasePipeline.", "audit.")):
        canonical = _pipeline_section(config)[0] + "." + slot.split(".", 1)[1]
    for name, _, entry in _pipeline_slots(config, for_update=True):
        if name == canonical:
            return entry

    valid = [r["slot"] for r in collect_slots(config)]
    raise ValueError(f"Unknown slot '{slot}'. Valid slots: {', '.join(valid)}")


def matches_any_council_seat(config: dict[str, Any], coord: dict[str, Any]) -> bool:
    _, pipeline = _pipeline_section(config)
    council = pipeline.get("council", []) if isinstance(pipeline, dict) else []
    if not isinstance(council, list):
        return False
    for seat in council:
        if not isinstance(seat, dict):
            continue
        same_provider = seat.get("providerInstanceId") == coord.get("providerInstanceId")
        same_model = seat.get("model") == coord.get("model")
        same_opts = (seat.get("options") or {}) == (coord.get("options") or {})
        if same_provider and same_model and same_opts:
            return True
    return False


def sync_coordinator_seat(config: dict[str, Any]) -> None:
    _, pipeline = _pipeline_section(config)
    coord = pipeline.get("coordinator") if isinstance(pipeline, dict) else None
    if not isinstance(coord, dict):
        return
    mode = str(coord.get("countsAsCouncilSeatMode", "auto"))
    if mode == "auto":
        coord["countsAsCouncilSeat"] = matches_any_council_seat(config, coord)


def coerce_option_value(raw: str) -> Any:
    lowered = raw.strip().lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    if raw.strip().isdigit() or (raw.strip().startswith("-") and raw.strip()[1:].isdigit()):
        return int(raw.strip())
    return raw


def parse_options_args(args: argparse.Namespace, existing: Any) -> dict[str, Any]:
    sources = sum(
        [
            bool(args.clear_options),
            args.options_json is not None,
            args.options_file is not None,
            bool(args.option),
        ]
    )
    if sources > 1:
        raise ValueError("Use only one of --option, --options-json, --options-file, or --clear-options")
    if args.clear_options:
        return {}
    if args.options_file is not None:
        parsed = json.loads(Path(args.options_file).read_text(encoding="utf-8"))
        if not isinstance(parsed, dict):
            raise ValueError("--options-file must decode to a JSON object")
        return parsed
    if args.options_json is not None:
        raw = sys.stdin.read() if args.options_json == "-" else args.options_json
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("--options-json must decode to a JSON object")
        return parsed
    if args.option:
        result: dict[str, Any] = {}
        for pair in args.option:
            key, sep, val = pair.partition("=")
            if not sep or not key.strip():
                raise ValueError(f"Invalid --option '{pair}'; expected KEY=VALUE")
            result[key.strip()] = coerce_option_value(val)
        return result
    return dict(existing) if isinstance(existing, dict) else {}


def validate_model_entry(slot: str, entry: Any, errors: list[str], *, allow_fallback: bool = True) -> None:
    if not isinstance(entry, dict):
        errors.append(f"{slot}: must be a JSON object")
        return
    provider = entry.get("providerInstanceId")
    if not isinstance(provider, str) or not provider.strip():
        errors.append(f"{slot}: missing or non-string providerInstanceId")
    model = entry.get("model")
    if not isinstance(model, str) or not model.strip():
        errors.append(f"{slot}: missing or non-string model")
    opts = entry.get("options")
    if not isinstance(opts, dict):
        errors.append(f"{slot}: options must be a JSON object")
    if "fallback" in entry:
        if not allow_fallback:
            errors.append(f"{slot}.fallback: nested fallbacks are not supported")
        else:
            validate_model_entry(f"{slot}.fallback", entry.get("fallback"), errors, allow_fallback=False)


def is_contained_file(repo_root: Path, rel_path: Any) -> bool:
    if not isinstance(rel_path, str) or not rel_path.strip() or "\x00" in rel_path:
        return False
    p = Path(rel_path)
    if p.is_absolute():
        return False
    resolved = (repo_root / p).resolve()
    return repo_root in resolved.parents and resolved.is_file()


def validate_workers(config: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    workers = config.get("workers")
    if not isinstance(workers, dict) or not workers:
        errors.append("workers: must be a non-empty JSON object")
        return
    for role_id, entry in workers.items():
        validate_model_entry(f"workers.{role_id}", entry, errors)
        if isinstance(entry, dict) and not is_contained_file(repo_root, entry.get("rolePrompt")):
            errors.append(f"workers.{role_id}: rolePrompt must be an existing file inside repo root")


def validate_audit_council(audit: dict[str, Any], config: dict[str, Any], errors: list[str]) -> None:
    council = audit.get("council")
    if not isinstance(council, list) or not council:
        errors.append("audit.council: must be a non-empty list")
        return
    seen_ids: set[str] = set()
    for idx, seat in enumerate(council):
        seat_id = seat.get("id") if isinstance(seat, dict) else None
        if not isinstance(seat_id, str) or not seat_id.strip():
            errors.append(f"audit.council[{idx}]: missing non-empty string id")
        elif seat_id in seen_ids:
            errors.append(f"audit.council.{seat_id}: duplicate seat id")
        else:
            seen_ids.add(seat_id)
        validate_model_entry(f"audit.council[{idx}]", seat, errors)

    coord = audit.get("coordinator")
    if isinstance(coord, dict) and str(coord.get("countsAsCouncilSeatMode", "auto")) == "auto":
        expected = matches_any_council_seat(config, coord)
        if bool(coord.get("countsAsCouncilSeat")) != expected:
            errors.append(f"audit.coordinator.countsAsCouncilSeat is out of sync (expected {expected})")


def validate_remediation(
    pipeline: dict[str, Any], config: dict[str, Any], repo_root: Path, errors: list[str], prefix: str = "audit"
) -> None:
    remediation = pipeline.get("remediation")
    if remediation is not None or prefix == "issuesPipeline":
        if not isinstance(remediation, dict) or not remediation:
            errors.append(f"{prefix}.remediation: must be a non-empty JSON object")
        else:
            for role_id, entry in remediation.items():
                validate_model_entry(f"{prefix}.remediation.{role_id}", entry, errors)
                if isinstance(entry, dict) and not is_contained_file(repo_root, entry.get("rolePrompt")):
                    errors.append(f"{prefix}.remediation.{role_id}: rolePrompt must be an existing file inside repo root")

    routing = pipeline.get("remediationRouting")
    target_pool = remediation if isinstance(remediation, dict) else config.get("workers")
    pool = target_pool if isinstance(target_pool, dict) else {}
    if isinstance(routing, dict):
        for key in ("code", "art"):
            if not isinstance(routing.get(key), str) or routing[key] not in pool:
                errors.append(f"{prefix}.remediationRouting.{key}: references unknown worker '{routing.get(key)}'")


def validate_audit_escalation(audit: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    escalation = audit.get("escalation")
    if escalation is None:
        return
    validate_model_entry("audit.escalation", escalation, errors)
    if not isinstance(escalation, dict):
        return
    if not is_contained_file(repo_root, escalation.get("rolePrompt")):
        errors.append("audit.escalation: rolePrompt must be an existing file inside repo root")
    if "fullAuthority" in escalation and not isinstance(escalation.get("fullAuthority"), bool):
        errors.append("audit.escalation.fullAuthority: must be a boolean")
    max_rounds = escalation.get("maxRounds", 1)
    if isinstance(max_rounds, bool) or not isinstance(max_rounds, int) or max_rounds < 1:
        errors.append("audit.escalation.maxRounds: must be an integer >= 1")
    triggers = escalation.get("triggers")
    if triggers is not None:
        if not isinstance(triggers, list) or not triggers or any(t not in KNOWN_ESCALATION_TRIGGERS for t in triggers):
            errors.append("audit.escalation.triggers: must be a non-empty list of valid escalation trigger IDs")


def _is_safe_rel_filter_path(raw: Any) -> bool:
    if not isinstance(raw, str) or not raw.strip():
        return False
    norm = raw.replace("\\", "/")
    if norm.startswith("/") or ".." in norm.split("/"):
        return False
    return not Path(norm).is_absolute()


_FORBIDDEN_DOC_EXACT = _qg_common.FORBIDDEN_DOC_EXACT
_FORBIDDEN_DOC_PREFIXES = _qg_common.FORBIDDEN_DOC_PREFIXES
_canonicalize_rel_doc_path = _qg_common.canonicalize_doc_policy_path
_is_forbidden_doc_path = _qg_common.is_forbidden_doc_path


def validate_audit_documentation(audit: dict[str, Any], repo_root: Path, errors: list[str], prefix: str = "releasePipeline") -> None:
    doc = audit.get("documentation")
    if doc is None:
        return
    validate_model_entry(f"{prefix}.documentation", doc, errors)
    if not isinstance(doc, dict):
        return
    if not is_contained_file(repo_root, doc.get("rolePrompt")):
        errors.append(f"{prefix}.documentation: rolePrompt must be an existing file inside repo root")
    for bool_key in ("enabled", "readOnly", "allowNewDocs"):
        if bool_key in doc and not isinstance(doc.get(bool_key), bool):
            errors.append(f"{prefix}.documentation.{bool_key}: must be a boolean")
    max_rounds = doc.get("maxRounds", 1)
    if isinstance(max_rounds, bool) or not isinstance(max_rounds, int) or max_rounds < 1:
        errors.append(f"{prefix}.documentation.maxRounds: must be an integer >= 1")
    if "allowedDocPaths" in doc:
        allowed = doc.get("allowedDocPaths")
        if not isinstance(allowed, list) or not allowed:
            errors.append(f"{prefix}.documentation.allowedDocPaths: must be a non-empty list of relative repo paths")
        else:
            for item in allowed:
                norm = _canonicalize_rel_doc_path(item)
                if norm is None:
                    errors.append(
                        f"{prefix}.documentation.allowedDocPaths: invalid or non-canonical relative path '{item}'"
                    )
                elif _is_forbidden_doc_path(norm):
                    errors.append(
                        f"{prefix}.documentation.allowedDocPaths: forbidden protected path '{item}' is not allowed"
                    )
                elif not norm.endswith("/") and not norm.lower().endswith(".md"):
                    errors.append(
                        f"{prefix}.documentation.allowedDocPaths: '{item}' must be a .md file or directory prefix"
                    )
    if "immutableDocPaths" in doc:
        immut = doc.get("immutableDocPaths")
        if not isinstance(immut, list) or any(_canonicalize_rel_doc_path(p) is None for p in immut):
            errors.append(f"{prefix}.documentation.immutableDocPaths: must be a list of canonical relative repo paths")


def validate_audit_release(audit: dict[str, Any], errors: list[str]) -> None:
    release = audit.get("release")
    if release is None:
        return
    if not isinstance(release, dict):
        errors.append("audit.release: must be a JSON object")
        return

    bool_fields = (
        "enabled",
        "mergeOnPass",
        "buildAndReleaseOnGameChanges",
        "draft",
        "prerelease",
        "autoBumpPatch",
        "useWinMirror",
    )
    for key in bool_fields:
        if key in release and not isinstance(release.get(key), bool):
            errors.append(f"audit.release.{key}: must be a boolean")

    merge_method = release.get("mergeMethod", "merge")
    if merge_method not in KNOWN_MERGE_METHODS:
        errors.append("audit.release.mergeMethod: must be one of merge, squash, rebase, fast-forward")

    client_cfg = release.get("clientConfig", "Shipping")
    if client_cfg not in KNOWN_CLIENT_CONFIGS:
        errors.append("audit.release.clientConfig: must be one of Shipping, Development, Test")

    for str_key in ("platform", "artifactPrefix", "tagPrefix", "buildLockFile"):
        if str_key in release:
            val = release.get(str_key)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"audit.release.{str_key}: must be a non-empty string")

    for list_key in ("buildPathPrefixes", "buildExactPaths"):
        if list_key in release:
            items = release.get(list_key)
            if not isinstance(items, list) or not all(_is_safe_rel_filter_path(p) for p in items):
                errors.append(f"audit.release.{list_key}: must be a list of relative repo paths")


def validate_audit_gate_runner(audit: dict[str, Any], errors: list[str]) -> None:
    runner = audit.get("gateRunner")
    if runner is None:
        return
    if not isinstance(runner, dict):
        errors.append("audit.gateRunner: must be a JSON object")
        return
    for bool_key in (
        "parallel",
        "failFastBeforeCouncil",
        "failFastOnMergeConflict",
        "autoResolveMergeConflicts",
        "runImpactedTestsAfterStaticPass",
    ):
        if bool_key in runner and not isinstance(runner.get(bool_key), bool):
            errors.append(f"audit.gateRunner.{bool_key}: must be a boolean")
    for int_key in ("maxWorkers", "maxGateRemediationRounds"):
        if int_key in runner:
            val = runner.get(int_key)
            if isinstance(val, bool) or not isinstance(val, int) or val < 0:
                errors.append(f"audit.gateRunner.{int_key}: must be an integer >= 0")
    if "cacheDir" in runner:
        cache_dir = runner.get("cacheDir")
        if cache_dir is not None and (not isinstance(cache_dir, str) or not cache_dir.strip()):
            errors.append("audit.gateRunner.cacheDir: must be a non-empty string or null")


def validate_audit_trigger(audit: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    trigger = audit.get("trigger")
    if trigger is None:
        return
    if not isinstance(trigger, dict):
        errors.append("audit.trigger: must be a JSON object")
        return
    mode = trigger.get("mode")
    if mode not in ("github-webhook", "poller"):
        errors.append("audit.trigger.mode: must be 'github-webhook' or 'poller'")
    workflow = trigger.get("workflow")
    if workflow is not None:
        if not isinstance(workflow, str) or not workflow.strip() or Path(workflow).is_absolute():
            errors.append("audit.trigger.workflow: must be a relative path inside repo root")
        else:
            resolved = (repo_root / workflow).resolve()
            if repo_root not in resolved.parents or not resolved.is_file():
                errors.append(f"audit.trigger.workflow: file not found inside repo root: {workflow}")
    for str_key in ("webhookTaskId", "webhookTaskTitle", "signatureHeader"):
        if str_key in trigger:
            val = trigger.get(str_key)
            if not isinstance(val, str) or not val.strip():
                errors.append(f"audit.trigger.{str_key}: must be a non-empty string")
    if "signaturePrefix" in trigger and not isinstance(trigger.get("signaturePrefix"), str):
        errors.append("audit.trigger.signaturePrefix: must be a string")


def validate_audit(config: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    prefix, audit = _pipeline_section(config)
    if not isinstance(audit, dict):
        errors.append(f"{prefix}: must be a JSON object")
        return
    validate_model_entry(f"{prefix}.coordinator", audit.get("coordinator"), errors)
    if "poller" in audit:
        validate_model_entry(f"{prefix}.poller", audit.get("poller"), errors)
    validate_audit_council(audit, config, errors)
    validate_remediation(audit, config, repo_root, errors)
    validate_audit_escalation(audit, repo_root, errors)
    validate_audit_documentation(audit, repo_root, errors, prefix=prefix)
    validate_audit_release(audit, errors)
    validate_audit_gate_runner(audit, errors)
    validate_audit_trigger(audit, repo_root, errors)

    gates = audit.get("gates")
    if not isinstance(gates, list) or not gates or any(g not in KNOWN_GATES for g in gates):
        errors.append(f"{prefix}.gates: must be a non-empty list of valid gate names")
    else:
        if "test-impact" in gates:
            errors.append(
                f"{prefix}.gates: 'test-impact' is reserved for the runner-controlled Phase 2 "
                f"(enable via {prefix}.gateRunner.runImpactedTestsAfterStaticPass instead)"
            )
        gate_runner = audit.get("gateRunner")
        run_impacted = not (isinstance(gate_runner, dict) and gate_runner.get("runImpactedTestsAfterStaticPass") is False)
        if run_impacted:
            missing_safety = [g for g in ("security-privacy", "python-quality") if g not in gates]
            if missing_safety:
                errors.append(
                    f"{prefix}.gates: must include 'security-privacy' and 'python-quality' when "
                    f"{prefix}.gateRunner.runImpactedTestsAfterStaticPass is enabled (missing: {', '.join(missing_safety)})"
                )

    dispatch_key = "dispatch" if "dispatch" in audit else "poller"
    _validate_dispatch(audit.get(dispatch_key), f"{prefix}.{dispatch_key}", errors)

    debt_file = audit.get("techDebtFile")
    if not isinstance(debt_file, str) or not debt_file.strip() or Path(debt_file).is_absolute():
        errors.append(f"{prefix}.techDebtFile: must be a relative path inside repo root")
    else:
        resolved = (repo_root / debt_file).resolve()
        if repo_root not in resolved.parents:
            errors.append(f"{prefix}.techDebtFile: escapes repo root")


def _validate_dispatch(dispatch: Any, prefix: str, errors: list[str]) -> None:
    if not isinstance(dispatch, dict):
        errors.append(f"{prefix}: must be a JSON object")
        return
    issues = prefix == "issuesPipeline.dispatch"
    allowed = dispatch.get("allowedAuthors")
    valid_logins = all if issues else any
    if not isinstance(allowed, list) or not allowed or not valid_logins(isinstance(a, str) and a.strip() for a in allowed):
        errors.append(f"{prefix}.allowedAuthors: must be a non-empty list of GitHub logins")
    limits = (
        {"retryCooldownSeconds": 0, "maxDispatchAttempts": 1}
        if issues else {"retryCooldownSeconds": 0, "maxConcurrentAudits": 0}
    )
    for key, minimum in limits.items():
        if not issues and key not in dispatch:
            continue
        value = dispatch.get(key)
        if type(value) is not int or value < minimum:
            errors.append(f"{prefix}.{key}: must be an integer >= {minimum}")


def _validate_issue_trigger(trigger: Any, release: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    if not isinstance(trigger, dict):
        errors.append("issuesPipeline.trigger: must be a JSON object")
        return
    if trigger.get("mode") != "github-webhook":
        errors.append("issuesPipeline.trigger.mode: expected github-webhook")
    if str(trigger.get("signatureHeader")).lower() != "x-t3-signature" or trigger.get("signaturePrefix") != "sha256=":
        errors.append("issuesPipeline.trigger: expected X-T3-Signature with sha256= prefix")
    workflow = trigger.get("workflow")
    if workflow != ".github/workflows/issues-pipeline-trigger.yml" or not is_contained_file(repo_root, workflow):
        errors.append("issuesPipeline.trigger.workflow: expected the Issues Pipeline workflow inside repo root")
    task_id = trigger.get("webhookTaskId")
    if not isinstance(task_id, str) or not task_id.startswith("scheduled-task:") or not task_id.partition(":")[2].strip():
        errors.append("issuesPipeline.trigger.webhookTaskId: expected a T3 scheduled task ID")
    if not isinstance(trigger.get("webhookTaskTitle"), str) or not trigger["webhookTaskTitle"].strip():
        errors.append("issuesPipeline.trigger.webhookTaskTitle: expected a non-empty string")
    release_trigger = release.get("trigger")
    if isinstance(release_trigger, dict) and task_id == release_trigger.get("webhookTaskId"):
        errors.append("issuesPipeline.trigger.webhookTaskId: must differ from the release pipeline")


def _validate_issue_state(state: Any, release: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    dispatch = release.get("dispatch", release.get("poller", {}))
    release_state = dispatch.get("stateFile") if isinstance(dispatch, dict) else None
    try:
        if not isinstance(state, str) or not Path(state).expanduser().is_absolute():
            raise ValueError("stateFile must resolve independently of the worktree")
        path = Path(state).expanduser().resolve()
        if path.is_dir() or path.is_relative_to(repo_root):
            raise ValueError("stateFile must name a file outside the worktree")
        other = Path(release_state or "~/.t3/murim-release-pipeline-state.json").expanduser().resolve()
        if path == other:
            errors.append("issuesPipeline.dispatch.stateFile: must differ from the release pipeline")
    except (TypeError, ValueError, RuntimeError, OSError):
        errors.append("issuesPipeline.dispatch.stateFile: expected an absolute or home-relative file outside the worktree")


def _validate_created_since(value: Any, errors: list[str]) -> None:
    try:
        parsed = dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        if parsed.isoformat() + "Z" == value:
            return
    except (TypeError, ValueError):
        pass
    errors.append("issuesPipeline.dispatch.createdSince: expected a UTC timestamp in YYYY-MM-DDTHH:MM:SSZ format")


def validate_issues(config: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    if "issuesPipeline" not in config:
        return
    issues = config["issuesPipeline"]
    if not isinstance(issues, dict):
        errors.append("issuesPipeline: must be a JSON object")
        return
    validate_model_entry("issuesPipeline.coordinator", issues.get("coordinator"), errors)
    validate_remediation(issues, config, repo_root, errors, "issuesPipeline")
    routing = issues.get("remediationRouting")
    if not isinstance(routing, dict):
        errors.append("issuesPipeline.remediationRouting: must be a JSON object")
    else:
        if routing.get("code") != "implementer" or routing.get("art") != "technical-artist":
            errors.append("issuesPipeline.remediationRouting: route code to implementer and art to technical-artist")
        paths = routing.get("artPathPrefixes")
        if not isinstance(paths, list) or not paths or not all(_canonicalize_rel_doc_path(p) for p in paths):
            errors.append("issuesPipeline.remediationRouting.artPathPrefixes: expected relative repo paths")

    _, release = _pipeline_section(config)
    _validate_issue_trigger(issues.get("trigger"), release or {}, repo_root, errors)
    dispatch = issues.get("dispatch")
    _validate_dispatch(dispatch, "issuesPipeline.dispatch", errors)
    if isinstance(dispatch, dict):
        _validate_issue_state(dispatch.get("stateFile"), release or {}, repo_root, errors)
        _validate_created_since(dispatch.get("createdSince"), errors)
    rounds = issues.get("maxRemediationRounds")
    if type(rounds) is not int or rounds < 1:
        errors.append("issuesPipeline.maxRemediationRounds: must be an integer >= 1")


def validate_workspace(config: dict[str, Any], errors: list[str]) -> None:
    if "workspace" not in config:
        return
    workspace = config.get("workspace")
    if not isinstance(workspace, dict):
        errors.append("workspace: must be a JSON object")
        return
    if "toolConcurrency" not in workspace:
        return
    tc = workspace.get("toolConcurrency")
    if not isinstance(tc, dict):
        errors.append("workspace.toolConcurrency: must be a JSON object")
        return
    default = tc.get("default")
    if type(default) is not int or default < 1:
        errors.append("workspace.toolConcurrency.default: must be an integer >= 1")
    hosts = tc.get("hosts")
    if hosts is not None:
        if not isinstance(hosts, dict):
            errors.append("workspace.toolConcurrency.hosts: must be a JSON object")
        else:
            for host_key, limit in hosts.items():
                if not isinstance(host_key, str) or not host_key.strip():
                    errors.append("workspace.toolConcurrency.hosts: host names must be non-empty strings")
                elif type(limit) is not int or limit < 1:
                    errors.append(f"workspace.toolConcurrency.hosts.{host_key}: must be an integer >= 1")


def validate_config(config: dict[str, Any], repo_root: Path) -> list[str]:
    errors: list[str] = []
    root = repo_root.resolve()
    validate_workspace(config, errors)
    validate_workers(config, root, errors)
    validate_audit(config, root, errors)
    validate_issues(config, root, errors)
    return errors


def cmd_show(args: argparse.Namespace) -> int:
    config = load_config(Path(args.config))
    rows = collect_slots(config)
    if args.format == "json":
        print(json.dumps({"slots": rows}, indent=2))
    else:
        print(format_table(rows))
    return 0


def cmd_set(args: argparse.Namespace) -> int:
    cfg_path = Path(args.config).resolve()
    config = load_config(cfg_path)
    entry = resolve_slot_entry(config, args.slot)

    entry["providerInstanceId"] = args.provider
    entry["model"] = args.model
    entry["options"] = parse_options_args(args, entry.get("options"))

    if args.slot in ("releasePipeline.coordinator", "audit.coordinator"):
        if args.counts_as_seat == "auto":
            entry["countsAsCouncilSeatMode"] = "auto"
            sync_coordinator_seat(config)
        else:
            entry["countsAsCouncilSeatMode"] = "override"
            entry["countsAsCouncilSeat"] = args.counts_as_seat == "true"
    elif args.slot.startswith(("releasePipeline.council.", "audit.council.")):
        sync_coordinator_seat(config)

    repo_root = Path(args.repo).resolve() if args.repo else cfg_path.parent.parent
    errors = validate_config(config, repo_root)
    if errors:
        raise ValueError("Refusing to write invalid config: " + "; ".join(errors))

    save_config(cfg_path, config)
    updated = slot_row(args.slot, "updated", entry)
    print(json.dumps({"updated": updated, "config": str(cfg_path)}, indent=2))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    cfg_path = Path(args.config).resolve()
    repo_root = Path(args.repo).resolve() if args.repo else cfg_path.parent.parent
    config = load_config(cfg_path)
    errors = validate_config(config, repo_root)
    print(json.dumps({"valid": len(errors) == 0, "errors": errors}, indent=2))
    return 0 if not errors else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Inspect and update .agents/orchestrator.json model routing.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_show = sub.add_parser("show", help="Show configured model routing for all slots.")
    p_show.add_argument("--config", default=".agents/orchestrator.json")
    p_show.add_argument("--format", choices=["table", "json"], default="table")
    p_show.set_defaults(func=cmd_show)

    p_set = sub.add_parser("set", help="Update provider, model, and options for one slot.")
    p_set.add_argument("--config", default=".agents/orchestrator.json")
    p_set.add_argument("--repo", default=None)
    p_set.add_argument("--slot", required=True)
    p_set.add_argument("--provider", required=True)
    p_set.add_argument("--model", required=True)
    p_set.add_argument("--option", action="append", default=None, help="Repeatable KEY=VALUE (PowerShell-safe).")
    p_set.add_argument("--options-json", default=None, help="JSON object string or '-' for UTF-8 stdin.")
    p_set.add_argument("--options-file", default=None, help="Path to a UTF-8 JSON object file.")
    p_set.add_argument("--clear-options", action="store_true", help="Explicitly clear options to {}.")
    p_set.add_argument("--counts-as-seat", choices=["auto", "true", "false"], default="auto")
    p_set.set_defaults(func=cmd_set)

    p_val = sub.add_parser("validate", help="Validate orchestrator.json structure and paths.")
    p_val.add_argument("--config", default=".agents/orchestrator.json")
    p_val.add_argument("--repo", default=None)
    p_val.set_defaults(func=cmd_validate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
