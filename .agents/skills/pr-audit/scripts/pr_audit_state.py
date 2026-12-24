#!/usr/bin/env python3
"""Deterministic state tracker, trusted exporter, and tech-debt helper for PR audits."""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any, Iterator

STALE_LOCK_MINUTES = 90
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_MAX_CONCURRENT_AUDITS = 1
SUBPROCESS_TIMEOUT_SEC = 30
LOCK_TIMEOUT_SEC = 10.0
REPLACE_RETRIES = 12
TERMINAL_STATUSES = frozenset({"completed", "skipped", "audit-commit", "abandoned"})
BLOCKERS_HEADING = "## Unresolved Blockers"
ADVISORY_HEADING = "## Advisory & Tech Debt"

SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
SAFE_REF_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
TRAILING_LINE_RE = re.compile(r":\d+(?:-\d+)?$")
WIN_USER_PATH_RE = re.compile(r"[A-Za-z]:[/\\](?:Users|Documents and Settings)[/\\][^/\\\s`'\"]+", re.IGNORECASE)
POSIX_USER_PATH_RE = re.compile(r"/(?:Users|home)/[^/\s`'\"]+")


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def utc_now_iso() -> str:
    return utc_now().replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso_utc(raw: Any) -> dt.datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = dt.datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def is_safe_ref_name(ref: Any) -> bool:
    if not isinstance(ref, str) or not ref or len(ref) > 200:
        return False
    if not SAFE_REF_RE.fullmatch(ref):
        return False
    if ref.startswith(("-", "/", ".")) or ref.endswith(("/", ".", ".lock")):
        return False
    return ".." not in ref and "//" not in ref and "@{" not in ref


def is_valid_sha(sha: Any) -> bool:
    return isinstance(sha, str) and bool(SHA40_RE.fullmatch(sha))


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return data


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}-", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
        replace_with_retry(tmp_path, path)
    except OSError:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def replace_with_retry(src: Path, dst: Path) -> None:
    last_err: OSError | None = None
    for attempt in range(REPLACE_RETRIES):
        try:
            os.replace(src, dst)
            return
        except PermissionError as exc:
            last_err = exc
            time.sleep(0.02 * (attempt + 1))
    if last_err is not None:
        raise last_err


def _lock_fd(fd: int) -> None:
    if os.name == "nt":
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock_fd(fd: int) -> None:
    if os.name == "nt":
        import msvcrt

        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(fd, fcntl.LOCK_UN)


@contextlib.contextmanager
def state_lock(state_path: Path) -> Iterator[None]:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = state_path.with_suffix(state_path.suffix + ".lock")
    handle = lock_path.open("a+b")
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        deadline = time.monotonic() + LOCK_TIMEOUT_SEC
        while True:
            try:
                _lock_fd(handle.fileno())
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Timed out waiting for lock {lock_path}") from exc
                time.sleep(0.03)
        try:
            yield
        finally:
            _unlock_fd(handle.fileno())
    finally:
        handle.close()


def resolve_state_path(config: dict[str, Any], override: str | None) -> Path:
    if override:
        return Path(override).expanduser()
    raw = config.get("audit", {}).get("poller", {}).get("stateFile", "~/.t3/murim-pr-audit-state.json")
    return Path(raw).expanduser()


def load_state(state_path: Path) -> dict[str, Any]:
    if not state_path.exists():
        return {"schemaVersion": 2, "prs": {}}
    data = load_json(state_path)
    if not isinstance(data.get("prs"), dict):
        data["prs"] = {}
    return data


def save_state(state_path: Path, state: dict[str, Any]) -> None:
    payload = json.dumps(state, indent=2, sort_keys=True) + "\n"
    atomic_write_text(state_path, payload)


def run_cmd(cmd: list[str], binary: bool = False) -> Any:
    kwargs: dict[str, Any] = {
        "capture_output": True,
        "check": False,
        "timeout": SUBPROCESS_TIMEOUT_SEC,
    }
    if not binary:
        kwargs["text"] = True
        kwargs["encoding"] = "utf-8"
        kwargs["errors"] = "replace"
    proc = subprocess.run(cmd, **kwargs)
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace") if binary else str(proc.stderr)
        raise RuntimeError(f"{' '.join(cmd)} failed ({proc.returncode}): {err.strip()}")
    return proc.stdout


def fetch_open_prs(repo: str, target_base: str) -> list[dict[str, Any]]:
    fields = "number,title,url,headRefName,headRefOid,baseRefName,isDraft,author,isCrossRepository,createdAt"
    args = ["gh", "pr", "list", "--repo", repo, "--state", "open", "--limit", "200", "--json", fields]
    if target_base and is_safe_ref_name(target_base):
        args.extend(["--base", target_base])
    parsed = json.loads(run_cmd(args))
    if not isinstance(parsed, list):
        raise ValueError("Expected JSON list from gh pr list")
    return parsed


def fetch_commit_message(repo: str, sha: str) -> str:
    if not is_valid_sha(sha):
        raise ValueError(f"Invalid commit SHA: {sha}")
    return str(run_cmd(["gh", "api", f"repos/{repo}/commits/{sha}", "--jq", ".commit.message"]))


def get_pr_record(state: dict[str, Any], pr_number: int) -> dict[str, Any]:
    prs = state.setdefault("prs", {})
    key = str(pr_number)
    rec = prs.get(key)
    if not isinstance(rec, dict):
        rec = {"seen_shas": {}, "attempts": {}}
        prs[key] = rec
    if not isinstance(rec.get("seen_shas"), dict):
        rec["seen_shas"] = {}
    if not isinstance(rec.get("attempts"), dict):
        rec["attempts"] = {}
    return rec


def is_active_lease_fresh(rec: dict[str, Any], now: dt.datetime) -> bool:
    lease = rec.get("active_lease")
    if not isinstance(lease, dict) or not lease.get("sha"):
        return False
    ts = parse_iso_utc(lease.get("updated_at"))
    if ts is None:
        return False
    return (now - ts) < dt.timedelta(minutes=STALE_LOCK_MINUTES)


def get_max_concurrent_audits(config: dict[str, Any]) -> int:
    raw = config.get("audit", {}).get("poller", {}).get("maxConcurrentAudits", DEFAULT_MAX_CONCURRENT_AUDITS)
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
        raise ValueError("audit.poller.maxConcurrentAudits must be an integer >= 1")
    return raw


def resolve_build_lock_path(config: dict[str, Any]) -> Path | None:
    raw = config.get("audit", {}).get("release", {}).get("buildLockFile")
    if isinstance(raw, str) and raw.strip():
        return Path(raw).expanduser()
    return None


def is_build_lock_held(lock_path: Path | None) -> bool:
    if lock_path is None or not lock_path.exists():
        return False
    try:
        handle = lock_path.open("r+b")
    except OSError:
        return False
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            return False
        try:
            _lock_fd(handle.fileno())
        except OSError:
            return True
        try:
            _unlock_fd(handle.fileno())
        except OSError:
            pass
        return False
    finally:
        handle.close()


def collect_active_audits(state: dict[str, Any], now: dt.datetime) -> list[dict[str, Any]]:
    active: list[dict[str, Any]] = []
    prs = state.get("prs", {})
    if not isinstance(prs, dict):
        return active
    for raw_key, rec in prs.items():
        if not isinstance(rec, dict) or not is_active_lease_fresh(rec, now):
            continue
        try:
            pr_num = int(raw_key)
        except (TypeError, ValueError):
            continue
        lease = rec["active_lease"]
        active.append(
            {
                "pr": pr_num,
                "sha": lease.get("sha"),
                "thread_id": lease.get("thread_id"),
                "lease_token": lease.get("token"),
                "updated_at": lease.get("updated_at"),
                "attempt": lease.get("attempt"),
            }
        )
    active.sort(key=lambda item: item["pr"])
    return active


def sort_prs_oldest_first(prs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    far_future = dt.datetime.max.replace(tzinfo=dt.timezone.utc)

    def _sort_key(pr: dict[str, Any]) -> tuple[dt.datetime, int]:
        created = parse_iso_utc(pr.get("createdAt")) or far_future
        try:
            pr_num = int(pr.get("number", 0))
        except (TypeError, ValueError):
            pr_num = 0
        return (created, pr_num)

    return sorted(prs, key=_sort_key)


def is_terminal_sha(rec: dict[str, Any], sha: str) -> bool:
    entry = rec.get("seen_shas", {}).get(sha)
    if not isinstance(entry, dict):
        return False
    return str(entry.get("status", "")) in TERMINAL_STATUSES


def has_exact_trailer(commit_msg: str, trailer: str) -> bool:
    if not trailer or not commit_msg:
        return False
    normalized = commit_msg.replace("\r\n", "\n").strip()
    if not normalized:
        return False
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", normalized) if p.strip()]
    if not paragraphs:
        return False
    key, sep, val = trailer.partition(":")
    if not sep:
        return any(line.strip() == trailer.strip() for line in paragraphs[-1].splitlines())
    target_key = key.strip().lower()
    target_val = val.strip()
    for line in paragraphs[-1].splitlines():
        lkey, lsep, lval = line.partition(":")
        if lsep and lkey.strip().lower() == target_key and lval.strip() == target_val:
            return True
    return False


def check_pr_eligibility(pr: dict[str, Any], config: dict[str, Any]) -> str | None:
    poller_cfg = config.get("audit", {}).get("poller", {})
    default_base = str(config.get("project", {}).get("defaultBase", "main"))
    target_base = str(poller_cfg.get("targetBase", default_base))
    if not is_safe_ref_name(target_base):
        return "invalid_target_base"

    allowed_raw = poller_cfg.get("allowedAuthors")
    if not isinstance(allowed_raw, list) or not [a for a in allowed_raw if isinstance(a, str) and a.strip()]:
        return "author_allowlist_empty"
    allowed = {a.strip().lower() for a in allowed_raw if isinstance(a, str) and a.strip()}

    if poller_cfg.get("skipDrafts", True) and pr.get("isDraft") is not False:
        return "draft"
    if poller_cfg.get("skipForks", True):
        if "isCrossRepository" not in pr or not isinstance(pr.get("isCrossRepository"), bool):
            return "fork_metadata_missing"
        if pr["isCrossRepository"]:
            return "fork"

    if str(pr.get("baseRefName", "")) != target_base:
        return "base_mismatch"
    head_ref = pr.get("headRefName")
    if not is_safe_ref_name(head_ref):
        return "unsafe_head_ref"
    if head_ref in (target_base, default_base):
        return "protected_head_branch"
    if not is_valid_sha(pr.get("headRefOid")):
        return "invalid_sha"

    author_obj = pr.get("author")
    login = author_obj.get("login", "") if isinstance(author_obj, dict) else ""
    if not isinstance(login, str) or login.strip().lower() not in allowed:
        return "author_not_allowed"
    return None


def read_prs_input(prs_json: str | None, config: dict[str, Any]) -> list[dict[str, Any]]:
    if not prs_json:
        repo = str(config.get("project", {}).get("repository", ""))
        target_base = str(config.get("audit", {}).get("poller", {}).get("targetBase", "main"))
        return fetch_open_prs(repo, target_base)
    raw = sys.stdin.read() if prs_json == "-" else Path(prs_json).read_text(encoding="utf-8")
    parsed = json.loads(raw)
    if not isinstance(parsed, list):
        raise ValueError("Expected JSON list of PR objects")
    return parsed


def fetch_trailer_messages(
    prs: list[dict[str, Any]],
    config: dict[str, Any],
    check_trailers: bool,
) -> tuple[dict[str, str], dict[str, str]]:
    messages: dict[str, str] = {}
    errors: dict[str, str] = {}
    if not check_trailers:
        return messages, errors
    repo = str(config.get("project", {}).get("repository", ""))
    for pr in prs:
        if check_pr_eligibility(pr, config) is not None:
            continue
        sha = str(pr.get("headRefOid", ""))
        if sha in messages or sha in errors:
            continue
        if isinstance(pr.get("commitMessage"), str):
            messages[sha] = pr["commitMessage"]
            continue
        try:
            messages[sha] = fetch_commit_message(repo, sha)
        except (RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
            errors[sha] = str(exc)
    return messages, errors


def evaluate_pr_under_lock(
    pr: dict[str, Any],
    config: dict[str, Any],
    state: dict[str, Any],
    commit_ctx: tuple[dict[str, str], dict[str, str]],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, bool]:
    pr_num = int(pr["number"])
    sha = str(pr.get("headRefOid", ""))
    reason = check_pr_eligibility(pr, config)
    if reason:
        return None, {"number": pr_num, "sha": sha, "reason": reason}, False

    rec = get_pr_record(state, pr_num)
    if is_terminal_sha(rec, sha):
        return None, {"number": pr_num, "sha": sha, "reason": "already_seen"}, False

    now = utc_now()
    if is_active_lease_fresh(rec, now):
        lease = rec["active_lease"]
        skip = {
            "number": pr_num,
            "sha": sha,
            "reason": "audit_in_progress",
            "active_sha": lease.get("sha"),
            "active_thread_id": lease.get("thread_id"),
            "lease_token": lease.get("token"),
        }
        return None, skip, False

    poller_cfg = config.get("audit", {}).get("poller", {})
    max_attempts = int(poller_cfg.get("maxDispatchAttempts", DEFAULT_MAX_ATTEMPTS))
    attempts = int(rec["attempts"].get(sha, 0))
    if attempts >= max_attempts:
        rec["seen_shas"][sha] = {"status": "abandoned", "updated_at": utc_now_iso(), "attempts": attempts}
        rec.pop("active_lease", None)
        return None, {"number": pr_num, "sha": sha, "reason": "max_attempts_exceeded"}, True

    messages, errors = commit_ctx
    if sha in errors:
        return None, {"number": pr_num, "sha": sha, "reason": "commit_fetch_error", "error": errors[sha]}, False

    trailer = str(config.get("audit", {}).get("commitTrailer", "Audit-Pipeline: pr-audit"))
    if sha in messages and has_exact_trailer(messages[sha], trailer):
        rec["seen_shas"][sha] = {"status": "audit-commit", "updated_at": utc_now_iso()}
        return None, {"number": pr_num, "sha": sha, "reason": "audit_commit"}, True

    item = {
        "number": pr_num,
        "title": str(pr.get("title", "")),
        "url": str(pr.get("url", "")),
        "headRefName": str(pr.get("headRefName", "")),
        "headRefOid": sha,
        "baseRefName": str(pr.get("baseRefName", "")),
        "nextAttempt": attempts + 1,
    }
    return item, None, False


def _apply_concurrency_gate(
    item: dict[str, Any],
    dispatch: list[dict[str, Any]],
    active_audits: list[dict[str, Any]],
    max_concurrent: int,
    build_lock_active: bool,
) -> dict[str, Any] | None:
    if build_lock_active:
        return {"number": item["number"], "sha": item["headRefOid"], "reason": "release_build_in_progress"}
    if len(active_audits) >= max_concurrent:
        active = active_audits[0]
        return {
            "number": item["number"],
            "sha": item["headRefOid"],
            "reason": "another_audit_in_progress",
            "active_pr": active["pr"],
            "active_sha": active.get("sha"),
            "active_thread_id": active.get("thread_id"),
        }
    remaining_slots = max(0, max_concurrent - len(active_audits))
    if len(dispatch) >= remaining_slots:
        return {
            "number": item["number"],
            "sha": item["headRefOid"],
            "reason": "queued_behind_older_pr",
            "queued_behind_pr": dispatch[0]["number"],
        }
    return None


def _filter_prs_under_lock(
    prs: list[dict[str, Any]],
    config: dict[str, Any],
    state: dict[str, Any],
    commit_ctx: tuple[dict[str, str], dict[str, str]],
    concurrency_ctx: tuple[list[dict[str, Any]], int, bool],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    active_audits, max_concurrent, build_lock_active = concurrency_ctx
    dispatch: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    dirty = False
    for pr in prs:
        item, skip, mutated = evaluate_pr_under_lock(pr, config, state, commit_ctx)
        dirty = dirty or mutated
        if item is None:
            if skip is not None:
                skipped.append(skip)
            continue
        gate_skip = _apply_concurrency_gate(item, dispatch, active_audits, max_concurrent, build_lock_active)
        if gate_skip is not None:
            skipped.append(gate_skip)
        else:
            dispatch.append(item)
    return dispatch, skipped, dirty


def _format_filter_payload(
    dispatch: list[dict[str, Any]],
    skipped: list[dict[str, Any]],
    state_path: Path,
    active_audits: list[dict[str, Any]],
    build_lock_active: bool,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "dispatch": dispatch,
        "skipped": skipped,
        "stateFile": str(state_path),
    }
    if active_audits:
        payload["activeAudit"] = active_audits[0]
        payload["activeAudits"] = active_audits
    if build_lock_active:
        payload["buildLockActive"] = True
    return payload


def cmd_filter_prs(args: argparse.Namespace) -> int:
    config = load_json(Path(args.config))
    state_path = resolve_state_path(config, args.state)
    max_concurrent = get_max_concurrent_audits(config)
    build_lock_path = resolve_build_lock_path(config)
    prs = sort_prs_oldest_first(read_prs_input(args.prs_json, config))

    with state_lock(state_path):
        pre_state = load_state(state_path)
        pre_active = collect_active_audits(pre_state, utc_now())
        pre_build_locked = is_build_lock_held(build_lock_path)
        if pre_build_locked or len(pre_active) >= max_concurrent:
            dispatch, skipped, dirty = _filter_prs_under_lock(
                prs, config, pre_state, ({}, {}), (pre_active, max_concurrent, pre_build_locked)
            )
            if dirty:
                save_state(state_path, pre_state)
            print(json.dumps(_format_filter_payload(dispatch, skipped, state_path, pre_active, pre_build_locked), indent=2))
            return 0

    commit_ctx = fetch_trailer_messages(prs, config, not args.no_trailer_check)
    with state_lock(state_path):
        state = load_state(state_path)
        active_audits = collect_active_audits(state, utc_now())
        build_lock_active = is_build_lock_held(build_lock_path)
        dispatch, skipped, dirty = _filter_prs_under_lock(
            prs, config, state, commit_ctx, (active_audits, max_concurrent, build_lock_active)
        )
        if dirty:
            save_state(state_path, state)

    print(json.dumps(_format_filter_payload(dispatch, skipped, state_path, active_audits, build_lock_active), indent=2))
    return 0


def _check_reserve_blockers(
    state: dict[str, Any],
    config: dict[str, Any],
    pr_number: int,
    sha: str,
    now: dt.datetime,
) -> dict[str, Any] | None:
    rec = get_pr_record(state, pr_number)
    if is_terminal_sha(rec, sha):
        return {"reserved": False, "reason": "already_seen"}
    if is_active_lease_fresh(rec, now):
        return {"reserved": False, "reason": "audit_in_progress", "activeLease": rec["active_lease"]}
    if is_build_lock_held(resolve_build_lock_path(config)):
        return {"reserved": False, "reason": "release_build_in_progress"}
    active_audits = collect_active_audits(state, now)
    if len(active_audits) >= get_max_concurrent_audits(config):
        other = next((a for a in active_audits if a["pr"] != pr_number), active_audits[0])
        return {
            "reserved": False,
            "reason": "another_audit_in_progress",
            "activeAudit": other,
            "activeAudits": active_audits,
        }
    return None


def cmd_reserve(args: argparse.Namespace) -> int:
    if not is_valid_sha(args.sha):
        raise ValueError(f"Invalid SHA: {args.sha}")
    config = load_json(Path(args.config))
    state_path = resolve_state_path(config, args.state)
    max_attempts = int(config.get("audit", {}).get("poller", {}).get("maxDispatchAttempts", DEFAULT_MAX_ATTEMPTS))

    with state_lock(state_path):
        state = load_state(state_path)
        rec = get_pr_record(state, args.pr)
        now = utc_now()
        blocked = _check_reserve_blockers(state, config, args.pr, args.sha, now)
        if blocked is not None:
            print(json.dumps(blocked))
            return 0
        attempts = int(rec["attempts"].get(args.sha, 0))
        if attempts >= max_attempts:
            rec["seen_shas"][args.sha] = {"status": "abandoned", "updated_at": utc_now_iso(), "attempts": attempts}
            rec.pop("active_lease", None)
            save_state(state_path, state)
            print(json.dumps({"reserved": False, "reason": "max_attempts_exceeded"}))
            return 0

        attempt = attempts + 1
        token = secrets.token_hex(8)
        now_iso = utc_now_iso()
        stamp = now.strftime("%H%M%S")
        audit_branch = f"audit/pr-{args.pr}-{args.sha[:8]}-a{attempt}-{stamp}"
        client_req_id = f"pr-audit-{args.pr}-{args.sha[:8]}-a{attempt}"

        rec["attempts"][args.sha] = attempt
        rec["seen_shas"][args.sha] = {"status": "dispatched", "updated_at": now_iso, "attempt": attempt, "lease_token": token}
        rec["active_lease"] = {
            "sha": args.sha,
            "token": token,
            "attempt": attempt,
            "updated_at": now_iso,
            "thread_id": None,
        }
        save_state(state_path, state)

    result = {
        "reserved": True,
        "pr": args.pr,
        "sha": args.sha,
        "attempt": attempt,
        "leaseToken": token,
        "auditBranch": audit_branch,
        "clientRequestId": client_req_id,
        "stateFile": str(state_path),
    }
    print(json.dumps(result, indent=2))
    return 0


def cmd_attach_thread(args: argparse.Namespace) -> int:
    config = load_json(Path(args.config))
    state_path = resolve_state_path(config, args.state)
    with state_lock(state_path):
        state = load_state(state_path)
        rec = get_pr_record(state, args.pr)
        lease = rec.get("active_lease")
        if not isinstance(lease, dict) or lease.get("token") != args.lease_token:
            print(json.dumps({"attached": False, "reason": "lease_mismatch"}))
            return 0
        lease["thread_id"] = args.thread_id
        lease["updated_at"] = utc_now_iso()
        sha = str(lease.get("sha", ""))
        if sha in rec["seen_shas"] and rec["seen_shas"][sha].get("status") == "dispatched":
            rec["seen_shas"][sha]["thread_id"] = args.thread_id
        save_state(state_path, state)
    print(json.dumps({"attached": True, "pr": args.pr, "threadId": args.thread_id}))
    return 0


def cmd_heartbeat(args: argparse.Namespace) -> int:
    config = load_json(Path(args.config))
    state_path = resolve_state_path(config, args.state)
    with state_lock(state_path):
        state = load_state(state_path)
        rec = get_pr_record(state, args.pr)
        lease = rec.get("active_lease")
        if not isinstance(lease, dict) or lease.get("token") != args.lease_token:
            print(json.dumps({"refreshed": False, "reason": "lease_mismatch"}))
            return 0
        lease["updated_at"] = utc_now_iso()
        save_state(state_path, state)
    print(json.dumps({"refreshed": True, "pr": args.pr, "updatedAt": lease["updated_at"]}))
    return 0


def _lease_owned(lease: Any, sha: str | None, lease_token: str | None, force: bool) -> bool:
    if not isinstance(lease, dict):
        return False
    if force:
        return True
    if lease_token:
        return lease.get("token") == lease_token
    return sha is not None and lease.get("sha") == sha


def cmd_mark(args: argparse.Namespace) -> int:
    if not is_valid_sha(args.sha):
        raise ValueError(f"Invalid SHA: {args.sha}")
    config = load_json(Path(args.config))
    state_path = resolve_state_path(config, args.state)
    released = False

    with state_lock(state_path):
        state = load_state(state_path)
        rec = get_pr_record(state, args.pr)
        now_iso = utc_now_iso()

        if args.status != "failed":
            entry: dict[str, Any] = {"status": args.status, "updated_at": now_iso}
            if args.thread_id:
                entry["thread_id"] = args.thread_id
            if args.lease_token:
                entry["lease_token"] = args.lease_token
            rec["seen_shas"][args.sha] = entry

        lease = rec.get("active_lease")
        if args.status == "audit-commit":
            if _lease_owned(lease, None, args.lease_token, False):
                lease["updated_at"] = now_iso
        elif args.status in ("completed", "skipped", "abandoned", "failed") or args.clear_active:
            if _lease_owned(lease, args.sha, args.lease_token, args.force):
                rec.pop("active_lease", None)
                released = True

        save_state(state_path, state)

    print(
        json.dumps(
            {
                "pr": args.pr,
                "sha": args.sha,
                "status": args.status,
                "leaseReleased": released,
                "stateFile": str(state_path),
            }
        )
    )
    return 0


def cmd_clear_active(args: argparse.Namespace) -> int:
    config = load_json(Path(args.config))
    state_path = resolve_state_path(config, args.state)
    cleared = False
    with state_lock(state_path):
        state = load_state(state_path)
        rec = get_pr_record(state, args.pr)
        if _lease_owned(rec.get("active_lease"), None, args.lease_token, args.force):
            rec.pop("active_lease", None)
            cleared = True
            save_state(state_path, state)
    print(json.dumps({"pr": args.pr, "cleared": cleared, "stateFile": str(state_path)}))
    return 0


def cmd_seed_open(args: argparse.Namespace) -> int:
    config = load_json(Path(args.config))
    state_path = resolve_state_path(config, args.state)
    prs = read_prs_input(args.prs_json, config)
    seeded: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    with state_lock(state_path):
        state = load_state(state_path)
        now_iso = utc_now_iso()
        for pr in prs:
            reason = check_pr_eligibility(pr, config)
            pr_num = int(pr["number"])
            sha = str(pr.get("headRefOid", ""))
            if reason is not None:
                skipped.append({"number": pr_num, "sha": sha, "reason": reason})
                continue
            rec = get_pr_record(state, pr_num)
            if not is_terminal_sha(rec, sha):
                rec["seen_shas"][sha] = {"status": "skipped", "updated_at": now_iso}
                seeded.append({"number": pr_num, "sha": sha})
        save_state(state_path, state)

    print(json.dumps({"seeded": seeded, "skipped": skipped, "stateFile": str(state_path)}, indent=2))
    return 0


def safe_extract_tar(archive_bytes: bytes, dest: Path) -> None:
    dest_resolved = dest.resolve()
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:") as tf:
        for member in tf.getmembers():
            if member.issym() or member.islnk():
                raise ValueError(f"Refusing link member in archive: {member.name}")
            target = (dest_resolved / member.name).resolve()
            if dest_resolved not in target.parents and target != dest_resolved:
                raise ValueError(f"Archive path escapes destination: {member.name}")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                extracted = tf.extractfile(member)
                if extracted is not None:
                    target.write_bytes(extracted.read())


def cmd_export_trusted(args: argparse.Namespace) -> int:
    repo_dir = Path(args.repo).resolve()
    ref = str(args.ref)
    if not is_safe_ref_name(ref):
        raise ValueError(f"Unsafe git ref: {ref}")
    sha = str(run_cmd(["git", "-C", str(repo_dir), "rev-parse", "--verify", f"{ref}^{{commit}}"])).strip()
    if not is_valid_sha(sha):
        raise ValueError(f"Could not resolve commit for {ref}")

    if args.dest:
        dest = Path(args.dest).expanduser().resolve()
    else:
        dest = Path("~/.t3/murim-trusted-audit").expanduser().resolve() / sha[:12]

    archive_bytes = run_cmd(
        ["git", "-C", str(repo_dir), "archive", "--format=tar", sha, "--", ".agents", "quality-gates"],
        binary=True,
    )
    stage_dir = dest.parent / f".{dest.name}-{secrets.token_hex(4)}.tmp"
    stage_dir.mkdir(parents=True, exist_ok=True)
    try:
        safe_extract_tar(archive_bytes, stage_dir)
        if dest.exists():
            shutil.rmtree(dest)
        stage_dir.rename(dest)
    except Exception:
        if stage_dir.exists():
            shutil.rmtree(stage_dir, ignore_errors=True)
        raise

    out = {
        "trustedRef": ref,
        "trustedSha": sha,
        "trustedRoot": str(dest),
        "config": str(dest / ".agents" / "orchestrator.json"),
        "skill": str(dest / ".agents" / "skills" / "pr-audit" / "SKILL.md"),
        "stateScript": str(dest / ".agents" / "skills" / "pr-audit" / "scripts" / "pr_audit_state.py"),
        "releaseScript": str(dest / ".agents" / "skills" / "pr-audit" / "scripts" / "pr_audit_release.py"),
        "gatesScript": str(dest / "quality-gates" / "run_gates.py"),
    }
    print(json.dumps(out, indent=2))
    return 0


def slugify(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return cleaned or "item"


def sanitize_inline_text(raw: Any) -> str:
    text = str(raw or "")
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", text)
    text = WIN_USER_PATH_RE.sub("<local-user-path>", text)
    text = POSIX_USER_PATH_RE.sub("<local-user-path>", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text.replace("<!--", "").replace("-->", "")


def normalize_key_path(raw_path: str) -> str:
    clean = sanitize_inline_text(raw_path).replace("\\", "/")
    return TRAILING_LINE_RE.sub("", clean).lower()


def format_tech_debt_line(pr_num: int, sha: str, item: dict[str, Any]) -> tuple[str, str]:
    path = sanitize_inline_text(item.get("path") or "repo")
    title = sanitize_inline_text(item.get("title") or "Follow-up")
    details = sanitize_inline_text(item.get("details") or "")
    source = sanitize_inline_text(item.get("source") or "pr-audit")
    rule = sanitize_inline_text(item.get("rule") or "")

    custom_slug = sanitize_inline_text(item.get("slug") or "")
    if custom_slug:
        canonical = custom_slug.lower()
        prefix = slugify(custom_slug)[:40]
    else:
        canonical = f"{normalize_key_path(path)}|{rule.lower()}|{title.lower()}"
        short_base = Path(normalize_key_path(path)).name or "repo"
        prefix = slugify(f"{short_base}-{title}")[:40]

    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:10]
    marker = f"<!-- td:pr-{pr_num}:{prefix}-{digest} -->"
    detail_part = f" — {details}" if details else ""
    line = f"- [ ] **[PR #{pr_num} | `{sha[:8]}`] `{path}` — {title}**{detail_part} *(source: {source})* {marker}"
    return marker, line


def insert_under_heading(content: str, heading: str, lines_to_add: list[str]) -> str:
    if not lines_to_add:
        return content
    lines = content.replace("\r\n", "\n").splitlines()
    try:
        idx = next(i for i, line in enumerate(lines) if line.strip() == heading)
    except StopIteration:
        if lines and lines[-1].strip() != "":
            lines.append("")
        lines.extend([heading, ""])
        idx = len(lines) - 2

    insert_at = idx + 1
    in_comment = False
    while insert_at < len(lines):
        stripped = lines[insert_at].strip()
        if in_comment:
            if "-->" in stripped:
                in_comment = False
            insert_at += 1
            continue
        if stripped.startswith("<!--"):
            if "-->" not in stripped:
                in_comment = True
            insert_at += 1
            continue
        if stripped == "":
            next_idx = insert_at + 1
            if next_idx < len(lines) and lines[next_idx].strip().startswith("## "):
                break
            insert_at += 1
            continue
        break

    prefix = lines[:insert_at]
    suffix = lines[insert_at:]
    if prefix and prefix[-1].strip() != "" and not prefix[-1].strip().startswith("- "):
        prefix.append("")
    if suffix and suffix[0].strip().startswith("## "):
        lines_to_add = [*lines_to_add, ""]

    return "\n".join(prefix + lines_to_add + suffix) + "\n"


def resolve_contained_file(repo_root: Path, rel_or_path: str) -> Path:
    root_resolved = repo_root.resolve()
    candidate = Path(rel_or_path)
    resolved = candidate.resolve() if candidate.is_absolute() else (root_resolved / candidate).resolve()
    if root_resolved not in resolved.parents:
        raise ValueError(f"Output path escapes repository root: {rel_or_path}")
    return resolved


def cmd_append_tech_debt(args: argparse.Namespace) -> int:
    debt_path = resolve_contained_file(Path(args.repo), args.file)
    raw_items = sys.stdin.read() if args.items_json == "-" else Path(args.items_json).read_text(encoding="utf-8")
    items = json.loads(raw_items)
    if not isinstance(items, list):
        raise ValueError("Expected JSON list of tech-debt items")

    if debt_path.exists():
        content = debt_path.read_text(encoding="utf-8")
    else:
        content = f"# Tech Debt & Audit Backlog\n\n{BLOCKERS_HEADING}\n\n{ADVISORY_HEADING}\n"

    blocker_lines: list[str] = []
    advisory_lines: list[str] = []
    seen_markers: set[str] = set()
    skipped = 0

    for item in items:
        marker, line = format_tech_debt_line(args.pr, args.sha, item)
        if marker in content or marker in seen_markers:
            skipped += 1
            continue
        seen_markers.add(marker)
        if str(item.get("section", "advisory")).lower() == "blockers":
            blocker_lines.append(line)
        else:
            advisory_lines.append(line)

    updated = insert_under_heading(content, BLOCKERS_HEADING, blocker_lines)
    updated = insert_under_heading(updated, ADVISORY_HEADING, advisory_lines)

    added = len(blocker_lines) + len(advisory_lines)
    if added > 0:
        atomic_write_text(debt_path, updated)

    print(json.dumps({"added": added, "skipped_duplicates": skipped, "file": str(debt_path)}))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PR audit state, trusted export, and tech-debt helper.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_filter = sub.add_parser("filter-prs", help="Filter open PRs eligible for audit dispatch.")
    p_filter.add_argument("--config", default=".agents/orchestrator.json")
    p_filter.add_argument("--state", default=None)
    p_filter.add_argument("--prs-json", default=None)
    p_filter.add_argument("--no-trailer-check", action="store_true")
    p_filter.set_defaults(func=cmd_filter_prs)

    p_reserve = sub.add_parser("reserve", help="Atomically reserve a PR/SHA lease before launching a thread.")
    p_reserve.add_argument("--config", default=".agents/orchestrator.json")
    p_reserve.add_argument("--state", default=None)
    p_reserve.add_argument("--pr", type=int, required=True)
    p_reserve.add_argument("--sha", required=True)
    p_reserve.set_defaults(func=cmd_reserve)

    p_attach = sub.add_parser("attach-thread", help="Attach a launched thread ID to an owned lease.")
    p_attach.add_argument("--config", default=".agents/orchestrator.json")
    p_attach.add_argument("--state", default=None)
    p_attach.add_argument("--pr", type=int, required=True)
    p_attach.add_argument("--lease-token", required=True)
    p_attach.add_argument("--thread-id", required=True)
    p_attach.set_defaults(func=cmd_attach_thread)

    p_hb = sub.add_parser("heartbeat", help="Refresh an owned active lease timestamp.")
    p_hb.add_argument("--config", default=".agents/orchestrator.json")
    p_hb.add_argument("--state", default=None)
    p_hb.add_argument("--pr", type=int, required=True)
    p_hb.add_argument("--lease-token", required=True)
    p_hb.set_defaults(func=cmd_heartbeat)

    p_mark = sub.add_parser("mark", help="Record an audited, audit-commit, skipped, abandoned, or failed SHA.")
    p_mark.add_argument("--config", default=".agents/orchestrator.json")
    p_mark.add_argument("--state", default=None)
    p_mark.add_argument("--pr", type=int, required=True)
    p_mark.add_argument("--sha", required=True)
    p_mark.add_argument("--status", choices=["completed", "audit-commit", "skipped", "failed", "abandoned"], required=True)
    p_mark.add_argument("--lease-token", default=None)
    p_mark.add_argument("--thread-id", default=None)
    p_mark.add_argument("--clear-active", action="store_true")
    p_mark.add_argument("--force", action="store_true")
    p_mark.set_defaults(func=cmd_mark)

    p_clear = sub.add_parser("clear-active", help="Release an owned (or forced) active audit lease.")
    p_clear.add_argument("--config", default=".agents/orchestrator.json")
    p_clear.add_argument("--state", default=None)
    p_clear.add_argument("--pr", type=int, required=True)
    p_clear.add_argument("--lease-token", default=None)
    p_clear.add_argument("--force", action="store_true")
    p_clear.set_defaults(func=cmd_clear_active)

    p_seed = sub.add_parser("seed-open", help="Mark currently eligible open PR SHAs as skipped.")
    p_seed.add_argument("--config", default=".agents/orchestrator.json")
    p_seed.add_argument("--state", default=None)
    p_seed.add_argument("--prs-json", default=None)
    p_seed.set_defaults(func=cmd_seed_open)

    p_export = sub.add_parser("export-trusted", help="Export trusted .agents and quality-gates snapshot from git ref.")
    p_export.add_argument("--repo", default=".")
    p_export.add_argument("--ref", default="origin/main")
    p_export.add_argument("--dest", default=None)
    p_export.set_defaults(func=cmd_export_trusted)

    p_debt = sub.add_parser("append-tech-debt", help="Append deduplicated items to docs/tech-debt.md.")
    p_debt.add_argument("--repo", default=".")
    p_debt.add_argument("--file", default="docs/tech-debt.md")
    p_debt.add_argument("--pr", type=int, required=True)
    p_debt.add_argument("--sha", required=True)
    p_debt.add_argument("--items-json", required=True)
    p_debt.set_defaults(func=cmd_append_tech_debt)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
