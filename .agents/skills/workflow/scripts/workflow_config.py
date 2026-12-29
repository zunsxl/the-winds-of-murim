#!/usr/bin/env python3
"""Deterministic configurator and validator for .agents/orchestrator.json."""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import re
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
KNOWN_MERGE_METHODS = frozenset({"merge", "squash", "rebase", "fast-forward"})
KNOWN_CLIENT_CONFIGS = frozenset({"Shipping", "Development", "Test"})
DEFAULT_RELEASE_STATE = "~/.t3/murim-release-pipeline.json"
KNOWN_PLAYTEST_PRESETS = frozenset({"epic", "low"})
VERIFICATION_ROLES = ("implementer", "technical-artist")
COUNCIL_SEATS = 3
MAX_WINDOW_HOURS = 168
TIME_OF_DAY = re.compile(r"([01]\d|2[0-3]):[0-5]\d", re.ASCII)
# The name format only. Windows ships no zone database to look the name up in.
TIME_ZONE = re.compile(r"UTC|[A-Z][A-Za-z_]+(/[A-Z][A-Za-z0-9_+-]*){1,2}")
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
    if isinstance(entry.get("fallback"), dict):
        fb = entry["fallback"]
        row["fallback"] = {
            "providerInstanceId": fb.get("providerInstanceId"),
            "model": fb.get("model"),
            "options": fb.get("options"),
        }
    return row


def _child_entries(section: Any, key: str) -> list[tuple[str, Any]]:
    children = section.get(key) if isinstance(section, dict) else None
    return list(children.items()) if isinstance(children, dict) else []


def _model_entries(pipeline: dict[str, Any]) -> Iterator[tuple[str, str, Any]]:
    """Yield the slot name, the group suffix and the entry of every place that can hold a model."""
    yield "coordinator", "", pipeline.get("coordinator")
    for seat, entry in _child_entries(pipeline.get("council"), "seats"):
        yield f"council.{seat}", "-council", entry
    audit = pipeline.get("artAudit")
    if isinstance(audit, dict):
        yield "artAudit.auditor", "-art-audit", audit.get("auditor")
    for role_id, entry in _child_entries(pipeline, "remediation"):
        yield f"remediation.{role_id}", "-remediation", entry
    yield "escalation", "-escalation", pipeline.get("escalation")


def _pipeline_slots(config: dict[str, Any]) -> Iterator[tuple[str, str, dict[str, Any]]]:
    """Share the same live slot entries between show and set."""
    for prefix, group in (
        ("releasePipeline", "release-pipeline"),
        ("issuesPipeline", "issues-pipeline"),
        ("verificationPipeline", "verification-pipeline"),
    ):
        pipeline = config.get(prefix)
        if not isinstance(pipeline, dict):
            continue
        for name, suffix, entry in _model_entries(pipeline):
            if isinstance(entry, dict):
                yield f"{prefix}.{name}", group + suffix, entry


def collect_slots(config: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    workers = config.get("workers")
    if isinstance(workers, dict):
        rows.extend(slot_row(role, "dev-worker", entry) for role, entry in workers.items() if isinstance(entry, dict))
    rows.extend(slot_row(*args) for args in _pipeline_slots(config))
    return rows


def format_slot_notes(row: dict[str, Any]) -> str:
    fb = row.get("fallback")
    if not isinstance(fb, dict):
        return ""
    fb_opts = json.dumps(fb.get("options"), sort_keys=True) if isinstance(fb.get("options"), dict) else str(fb.get("options"))
    return f"fallback={fb.get('providerInstanceId')}/{fb.get('model')} {fb_opts}"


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

    for name, _, entry in _pipeline_slots(config):
        if name == slot:
            return entry

    valid = [r["slot"] for r in collect_slots(config)]
    raise ValueError(f"Unknown slot '{slot}'. Valid slots: {', '.join(valid)}")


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


def validate_role(slot: str, entry: Any, repo_root: Path, errors: list[str]) -> None:
    validate_model_entry(slot, entry, errors)
    if isinstance(entry, dict) and not is_contained_file(repo_root, entry.get("rolePrompt")):
        errors.append(f"{slot}: rolePrompt must be an existing file inside repo root")


def validate_workers(config: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    workers = config.get("workers")
    if not isinstance(workers, dict) or not workers:
        errors.append("workers: must be a non-empty JSON object")
        return
    for role_id, entry in workers.items():
        validate_role(f"workers.{role_id}", entry, repo_root, errors)


def validate_remediation(pipeline: dict[str, Any], repo_root: Path, errors: list[str], prefix: str) -> None:
    remediation = pipeline.get("remediation")
    if not isinstance(remediation, dict) or not remediation:
        errors.append(f"{prefix}.remediation: must be a non-empty JSON object")
        remediation = {}
    for role_id, entry in remediation.items():
        validate_role(f"{prefix}.remediation.{role_id}", entry, repo_root, errors)

    routing = pipeline.get("remediationRouting")
    if not isinstance(routing, dict):
        errors.append(f"{prefix}.remediationRouting: must be a JSON object")
        return
    if routing.get("code") != "implementer" or routing.get("art") != "technical-artist":
        errors.append(f"{prefix}.remediationRouting: route code to implementer and art to technical-artist")
    paths = routing.get("artPathPrefixes")
    if not isinstance(paths, list) or not paths or not all(_canonicalize_repo_path(p) for p in paths):
        errors.append(f"{prefix}.remediationRouting.artPathPrefixes: expected relative repo paths")


def _is_safe_rel_filter_path(raw: Any) -> bool:
    if not isinstance(raw, str) or not raw.strip():
        return False
    norm = raw.replace("\\", "/")
    if norm.startswith("/") or ".." in norm.split("/"):
        return False
    return not Path(norm).is_absolute()


_canonicalize_repo_path = _qg_common.canonicalize_repo_path


def validate_release_build(release: Any, errors: list[str]) -> None:
    if release is None:
        return
    if not isinstance(release, dict):
        errors.append("releasePipeline.release: must be a JSON object")
        return
    for key in ("enabled", "buildAndReleaseOnGameChanges", "draft", "prerelease", "autoBumpPatch", "useWinMirror"):
        if not isinstance(release.get(key, False), bool):
            errors.append(f"releasePipeline.release.{key}: must be a boolean")
    if release.get("clientConfig", "Shipping") not in KNOWN_CLIENT_CONFIGS:
        errors.append("releasePipeline.release.clientConfig: must be one of Shipping, Development, Test")
    for key in ("platform", "artifactPrefix", "tagPrefix", "buildLockFile"):
        if key in release and (not isinstance(release[key], str) or not release[key].strip()):
            errors.append(f"releasePipeline.release.{key}: must be a non-empty string")
    for key in ("buildPathPrefixes", "buildExactPaths"):
        items = release.get(key, [])
        if not isinstance(items, list) or not all(_is_safe_rel_filter_path(p) for p in items):
            errors.append(f"releasePipeline.release.{key}: must be a list of relative repo paths")


def validate_release_trigger(trigger: Any, repo_root: Path, errors: list[str]) -> None:
    if trigger is None:
        return
    if not isinstance(trigger, dict):
        errors.append("releasePipeline.trigger: must be a JSON object")
        return
    if trigger.get("mode") != "github-webhook":
        errors.append("releasePipeline.trigger.mode: expected github-webhook")
    if not is_contained_file(repo_root, trigger.get("workflow")):
        errors.append("releasePipeline.trigger.workflow: must be an existing file inside repo root")
    for key in ("webhookTaskId", "webhookTaskTitle", "signatureHeader", "signaturePrefix"):
        if not isinstance(trigger.get(key), str) or not trigger[key].strip():
            errors.append(f"releasePipeline.trigger.{key}: must be a non-empty string")


def _validate_escalation(slot: str, escalation: Any, repo_root: Path, errors: list[str]) -> None:
    validate_role(slot, escalation, repo_root, errors)
    rounds = escalation.get("maxRounds") if isinstance(escalation, dict) else None
    if type(rounds) is not int or rounds < 1:
        errors.append(f"{slot}.maxRounds: must be an integer >= 1")


def validate_release_pipeline(config: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    pipeline = config.get("releasePipeline")
    if not isinstance(pipeline, dict):
        errors.append("releasePipeline: must be a JSON object")
        return
    validate_model_entry("releasePipeline.coordinator", pipeline.get("coordinator"), errors)
    validate_remediation(pipeline, repo_root, errors, "releasePipeline")
    _validate_escalation("releasePipeline.escalation", pipeline.get("escalation"), repo_root, errors)
    validate_release_build(pipeline.get("release"), errors)
    validate_release_trigger(pipeline.get("trigger"), repo_root, errors)
    _validate_dispatch(pipeline.get("dispatch"), "releasePipeline.dispatch", errors)

    gates = pipeline.get("gates")
    if not isinstance(gates, list) or not gates or any(g not in KNOWN_GATES for g in gates):
        errors.append("releasePipeline.gates: must be a non-empty list of valid gate names")
    elif "test-impact" in gates:
        errors.append("releasePipeline.gates: leave out 'test-impact'. The pipeline always adds it")

    workers = pipeline.get("maxParallelWorkers", 3)
    if type(workers) is not int or workers < 1:
        errors.append("releasePipeline.maxParallelWorkers: must be an integer >= 1")
    if pipeline.get("mergeMethod", "merge") not in KNOWN_MERGE_METHODS:
        errors.append("releasePipeline.mergeMethod: must be one of merge, squash, rebase, fast-forward")

    debt_file = pipeline.get("techDebtFile")
    if not isinstance(debt_file, str) or not debt_file.strip() or Path(debt_file).is_absolute():
        errors.append("releasePipeline.techDebtFile: must be a relative path inside repo root")
    elif repo_root not in (repo_root / debt_file).resolve().parents:
        errors.append("releasePipeline.techDebtFile: escapes repo root")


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
        if issues else {"retryCooldownSeconds": 0, "maxDispatchAttempts": 1, "maxConcurrentRemediations": 1, "usageCooldownMinutes": 1}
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
    dispatch = release.get("dispatch", {})
    release_state = dispatch.get("stateFile") if isinstance(dispatch, dict) else None
    try:
        if not isinstance(state, str) or not Path(state).expanduser().is_absolute():
            raise ValueError("stateFile must resolve independently of the worktree")
        path = Path(state).expanduser().resolve()
        if path.is_dir() or path.is_relative_to(repo_root):
            raise ValueError("stateFile must name a file outside the worktree")
        other = Path(release_state or DEFAULT_RELEASE_STATE).expanduser().resolve()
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
    validate_remediation(issues, repo_root, errors, "issuesPipeline")

    release = config.get("releasePipeline")
    release = release if isinstance(release, dict) else {}
    _validate_issue_trigger(issues.get("trigger"), release, repo_root, errors)
    dispatch = issues.get("dispatch")
    _validate_dispatch(dispatch, "issuesPipeline.dispatch", errors)
    if isinstance(dispatch, dict):
        _validate_issue_state(dispatch.get("stateFile"), release, repo_root, errors)
        _validate_created_since(dispatch.get("createdSince"), errors)
    rounds = issues.get("maxRemediationRounds")
    if type(rounds) is not int or rounds < 1:
        errors.append("issuesPipeline.maxRemediationRounds: must be an integer >= 1")


def _object(parent: dict[str, Any], key: str, prefix: str, errors: list[str]) -> dict[str, Any]:
    """Return a nested section. A missing or malformed one is reported and read as empty."""
    value = parent.get(key)
    if isinstance(value, dict):
        return value
    errors.append(f"{prefix}.{key}: must be a JSON object")
    return {}


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_texts(section: dict[str, Any], prefix: str, keys: tuple[str, ...], errors: list[str]) -> None:
    errors.extend(f"{prefix}.{key}: must be a non-empty string" for key in keys if not _is_text(section.get(key)))


def _check_counts(section: dict[str, Any], prefix: str, keys: tuple[str, ...], errors: list[str]) -> None:
    for key in keys:
        value = section.get(key)
        if type(value) is not int or value < 1:
            errors.append(f"{prefix}.{key}: must be an integer >= 1")


def _outside_worktree(raw: Any, repo_root: Path) -> Path | None:
    """Resolve an absolute or home-relative path. None when it is neither, or when it overlaps the worktree."""
    try:
        path = Path(raw).expanduser()
        resolved = path.resolve()
    except (TypeError, ValueError, RuntimeError, OSError):
        return None
    if not path.is_absolute() or resolved.is_relative_to(repo_root) or repo_root.is_relative_to(resolved):
        return None
    return resolved


def _other_pipelines(config: dict[str, Any], section: str, key: str) -> set[Any]:
    """The text the release and issues pipelines hold under one setting."""
    found = set()
    for name in ("releasePipeline", "issuesPipeline"):
        pipeline = config.get(name)
        holder = pipeline.get(section) if isinstance(pipeline, dict) else None
        value = holder.get(key) if isinstance(holder, dict) else None
        if _is_text(value):
            found.add(value)
    return found


def _validate_schedule(schedule: dict[str, Any], config: dict[str, Any], errors: list[str]) -> None:
    prefix = "verificationPipeline.schedule"
    _check_texts(schedule, prefix, ("taskTitle",), errors)
    task_id = schedule.get("taskId")
    if not isinstance(task_id, str) or (task_id and not re.fullmatch(r"scheduled-task:\S+", task_id)):
        errors.append(f"{prefix}.taskId: expected a T3 scheduled task ID, or an empty string until the task exists")
    elif task_id in _other_pipelines(config, "trigger", "webhookTaskId"):
        errors.append(f"{prefix}.taskId: must differ from the other pipelines")
    time_of_day, zone = schedule.get("timeOfDay"), schedule.get("timeZone")
    if not isinstance(time_of_day, str) or not TIME_OF_DAY.fullmatch(time_of_day):
        errors.append(f"{prefix}.timeOfDay: expected HH:MM on a 24-hour clock")
    if not isinstance(zone, str) or not TIME_ZONE.fullmatch(zone):
        errors.append(f"{prefix}.timeZone: expected an IANA name such as America/New_York")
    hours = schedule.get("windowHours")
    if type(hours) is not int or not 1 <= hours <= MAX_WINDOW_HOURS:
        errors.append(f"{prefix}.windowHours: must be an integer from 1 to {MAX_WINDOW_HOURS}")


def _validate_council(council: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    prefix = "verificationPipeline.council"
    seats = _object(council, "seats", prefix, errors)
    for seat, entry in seats.items():
        validate_model_entry(f"{prefix}.{seat}", entry, errors)
        if isinstance(entry, dict) and "fallback" in entry:
            errors.append(f"{prefix}.{seat}.fallback: a seat has none, so that no provider can vote twice")
    providers = {str(entry.get("providerInstanceId")) for entry in seats.values() if isinstance(entry, dict)}
    if len(seats) != COUNCIL_SEATS or len(providers) != COUNCIL_SEATS:
        errors.append(f"{prefix}.seats: must be exactly {COUNCIL_SEATS} seats on {COUNCIL_SEATS} different providers")
    if not is_contained_file(repo_root, council.get("rolePrompt")):
        errors.append(f"{prefix}.rolePrompt: must be an existing file inside repo root")
    support = council.get("minimumSupport")
    if type(support) is not int or not 2 <= support <= COUNCIL_SEATS:
        errors.append(f"{prefix}.minimumSupport: must be an integer from 2 to {COUNCIL_SEATS}")
    _check_counts(council, prefix, ("maxFindingsPerSeat",), errors)


def _validate_art_audit(audit: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    prefix = "verificationPipeline.artAudit"
    validate_role(f"{prefix}.auditor", audit.get("auditor"), repo_root, errors)
    playtest = _object(audit, "playtest", prefix, errors)
    prefix += ".playtest"
    if _outside_worktree(playtest.get("checkout"), repo_root) is None:
        errors.append(f"{prefix}.checkout: expected an absolute or home-relative folder outside the worktree")
    if playtest.get("preset") not in tuple(KNOWN_PLAYTEST_PRESETS):
        errors.append(f"{prefix}.preset: must be one of epic, low")
    optional_lists = ("lightingViews", "lightingConditions", "rotatingConditions", "lowParityViews", "lowParityConditions")
    for key in ("conditions", "tourViews", *(key for key in optional_lists if key in playtest)):
        names = playtest.get(key)
        if not isinstance(names, list) or not names or not all(_is_text(name) for name in names):
            errors.append(f"{prefix}.{key}: must be a non-empty list of non-empty strings")
    optional = ("diffScopedMaxViews",) if "diffScopedMaxViews" in playtest else ()
    _check_counts(playtest, prefix, ("rotatingViews", "maxViews", "timeoutMinutes", "minFreeGb", *optional), errors)


def _validate_verification_remediation(pipeline: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    prefix = "verificationPipeline.remediation"
    remediation = _object(pipeline, "remediation", "verificationPipeline", errors)
    if set(remediation) != set(VERIFICATION_ROLES):
        errors.append(f"{prefix}: must hold exactly {' and '.join(VERIFICATION_ROLES)}")
    for role_id, entry in remediation.items():
        validate_role(f"{prefix}.{role_id}", entry, repo_root, errors)


def _validate_verification_dispatch(
    dispatch: dict[str, Any], config: dict[str, Any], repo_root: Path, errors: list[str]
) -> None:
    prefix = "verificationPipeline.dispatch"
    optional = tuple(key for key in ("usageCooldownMinutes",) if key in dispatch)
    _check_counts(dispatch, prefix, ("leaseMinutes", "maxAttempts", "keepRunsDays", *optional), errors)
    state = _outside_worktree(dispatch.get("stateFile"), repo_root)
    if state is None or state.is_dir():
        errors.append(f"{prefix}.stateFile: expected an absolute or home-relative file outside the worktree")
        return
    others = _other_pipelines(config, "dispatch", "stateFile") | {DEFAULT_RELEASE_STATE}
    if state in {_outside_worktree(other, repo_root) for other in others}:
        errors.append(f"{prefix}.stateFile: must differ from the other pipelines")


def _validate_verification_timeouts(pipeline: dict[str, Any], errors: list[str]) -> None:
    if "timeouts" not in pipeline:
        return
    prefix = "verificationPipeline.timeouts"
    timeouts = pipeline["timeouts"]
    if not isinstance(timeouts, dict):
        errors.append(f"{prefix}: must be a JSON object")
        return
    for key, value in timeouts.items():
        if not _is_text(key):
            errors.append(f"{prefix}: timeout keys must be non-empty strings")
        elif type(value) is not int or value < 1:
            errors.append(f"{prefix}.{key}: must be an integer >= 1")


def _validate_verification_cache(pipeline: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    if "cache" not in pipeline:
        return
    prefix = "verificationPipeline.cache"
    cache = pipeline["cache"]
    if not isinstance(cache, dict):
        errors.append(f"{prefix}: must be a JSON object")
        return
    for key in ("gateCacheDir", "ddcDir"):
        if key not in cache:
            continue
        raw = cache.get(key)
        resolved = _outside_worktree(raw, repo_root) if _is_text(raw) else None
        if resolved is None or resolved.is_file():
            errors.append(f"{prefix}.{key}: expected an absolute or home-relative folder outside the worktree")
    if "warmBuildSeed" in cache and not isinstance(cache["warmBuildSeed"], bool):
        errors.append(f"{prefix}.warmBuildSeed: must be a boolean")


def validate_verification(config: dict[str, Any], repo_root: Path, errors: list[str]) -> None:
    """Check the nightly pipeline. Snapshots from before it existed have no such section and stay valid."""
    if "verificationPipeline" not in config:
        return
    prefix = "verificationPipeline"
    pipeline = config[prefix]
    if not isinstance(pipeline, dict):
        errors.append(f"{prefix}: must be a JSON object")
        return
    validate_model_entry(f"{prefix}.coordinator", pipeline.get("coordinator"), errors)
    _validate_schedule(_object(pipeline, "schedule", prefix, errors), config, errors)
    _validate_council(_object(pipeline, "council", prefix, errors), repo_root, errors)
    _validate_art_audit(_object(pipeline, "artAudit", prefix, errors), repo_root, errors)
    _validate_verification_remediation(pipeline, repo_root, errors)
    _validate_escalation(f"{prefix}.escalation", pipeline.get("escalation"), repo_root, errors)
    _validate_verification_dispatch(_object(pipeline, "dispatch", prefix, errors), config, repo_root, errors)
    _validate_verification_timeouts(pipeline, errors)
    _validate_verification_cache(pipeline, repo_root, errors)
    pull_request = _object(pipeline, "pullRequest", prefix, errors)
    _check_texts(pull_request, f"{prefix}.pullRequest", ("label", "titlePrefix"), errors)
    _check_texts(pipeline, prefix, ("commitTrailer",), errors)
    _check_counts(pipeline, prefix, ("maxParallelWorkers", "maxRepairRounds"), errors)
    if pipeline.get("mergeMethod") not in tuple(KNOWN_MERGE_METHODS):
        errors.append(f"{prefix}.mergeMethod: must be one of merge, squash, rebase, fast-forward")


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
    validate_release_pipeline(config, root, errors)
    validate_issues(config, root, errors)
    validate_verification(config, root, errors)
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
