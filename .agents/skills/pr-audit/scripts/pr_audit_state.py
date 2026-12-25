#!/usr/bin/env python3
"""Deterministic state tracker, trusted exporter, and tech-debt helper for PR audits."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import concurrent.futures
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
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any, Iterator

STALE_LOCK_MINUTES = 90
DEFAULT_MAX_ATTEMPTS = 3
SUBPROCESS_TIMEOUT_SEC = 30
GIT_FETCH_TIMEOUT_SEC = 120
LOCK_TIMEOUT_SEC = 10.0
REPLACE_RETRIES = 12
MAX_TRAILER_FETCH_WORKERS = 8
TRUSTED_MANIFEST_NAME = ".trusted-manifest.json"
TERMINAL_STATUSES = frozenset({"completed", "skipped", "audit-commit", "abandoned"})
BLOCKERS_HEADING = "## Unresolved Blockers"
ADVISORY_HEADING = "## Advisory & Tech Debt"

SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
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


def run_cmd(cmd: list[str], binary: bool = False, timeout: int = SUBPROCESS_TIMEOUT_SEC) -> Any:
    kwargs: dict[str, Any] = {
        "capture_output": True,
        "check": False,
        "timeout": timeout,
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
    fields = "number,title,url,headRefName,headRefOid,baseRefName,isDraft,author,isCrossRepository"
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


def _is_retry_audit_commit_allowed(rec: dict[str, Any], sha: str) -> bool:
    seen = rec.get("seen_shas")
    if not isinstance(seen, dict):
        return False
    entry = seen.get(sha)
    if not isinstance(entry, dict):
        return False
    status = entry.get("status")
    if status == "retry-pending":
        return True
    return status in ("dispatched", "failed") and bool(entry.get("retryAuditCommit"))


def _pr_skipped_by_state_snapshot(
    pr: dict[str, Any],
    config: dict[str, Any],
    state_snapshot: dict[str, Any],
    now: dt.datetime,
) -> bool:
    prs_map = state_snapshot.get("prs")
    if not isinstance(prs_map, dict):
        return False
    rec = prs_map.get(str(int(pr["number"])))
    if not isinstance(rec, dict):
        return False
    sha = str(pr.get("headRefOid", ""))
    if is_terminal_sha(rec, sha):
        return True
    if is_active_lease_fresh(rec, now):
        return True
    poller_cfg = config.get("audit", {}).get("poller", {})
    max_attempts = int(poller_cfg.get("maxDispatchAttempts", DEFAULT_MAX_ATTEMPTS))
    attempts_map = rec.get("attempts")
    attempts = int(attempts_map.get(sha, 0)) if isinstance(attempts_map, dict) else 0
    if attempts >= max_attempts:
        return True
    if _is_retry_audit_commit_allowed(rec, sha):
        return True
    return False


def _fetch_shas_concurrent(repo: str, shas: list[str]) -> tuple[dict[str, str], dict[str, str]]:
    messages: dict[str, str] = {}
    errors: dict[str, str] = {}
    if not shas:
        return messages, errors
    max_workers = min(MAX_TRAILER_FETCH_WORKERS, len(shas))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_sha = {executor.submit(fetch_commit_message, repo, sha): sha for sha in shas}
        for future in concurrent.futures.as_completed(future_to_sha):
            sha = future_to_sha[future]
            try:
                messages[sha] = future.result()
            except (RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                errors[sha] = str(exc)
    return messages, errors


def fetch_trailer_messages(
    prs: list[dict[str, Any]],
    config: dict[str, Any],
    check_trailers: bool,
    state_snapshot: dict[str, Any] | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    messages: dict[str, str] = {}
    errors: dict[str, str] = {}
    if not check_trailers:
        return messages, errors
    repo = str(config.get("project", {}).get("repository", ""))
    now = utc_now()
    shas_to_fetch: list[str] = []
    seen_fetch: set[str] = set()
    for pr in prs:
        if check_pr_eligibility(pr, config) is not None:
            continue
        if state_snapshot is not None and _pr_skipped_by_state_snapshot(pr, config, state_snapshot, now):
            continue
        sha = str(pr.get("headRefOid", ""))
        if sha in messages or sha in seen_fetch:
            continue
        if isinstance(pr.get("commitMessage"), str):
            messages[sha] = pr["commitMessage"]
            continue
        seen_fetch.add(sha)
        shas_to_fetch.append(sha)

    fetched_msgs, fetched_errs = _fetch_shas_concurrent(repo, shas_to_fetch)
    messages.update(fetched_msgs)
    errors.update(fetched_errs)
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

    retry_audit_allowed = _is_retry_audit_commit_allowed(rec, sha)
    messages, errors = commit_ctx
    if not retry_audit_allowed:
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


def _find_unfetched_candidate_shas(
    prs: list[dict[str, Any]],
    config: dict[str, Any],
    state: dict[str, Any],
    messages: dict[str, str],
    errors: dict[str, str],
) -> list[str]:
    now = utc_now()
    missing: list[str] = []
    seen: set[str] = set()
    for pr in prs:
        if check_pr_eligibility(pr, config) is not None:
            continue
        if _pr_skipped_by_state_snapshot(pr, config, state, now):
            continue
        sha = str(pr.get("headRefOid", ""))
        if sha in messages or sha in errors or sha in seen:
            continue
        if isinstance(pr.get("commitMessage"), str):
            messages[sha] = pr["commitMessage"]
            continue
        seen.add(sha)
        missing.append(sha)
    return missing


def cmd_filter_prs(args: argparse.Namespace) -> int:
    config = load_json(Path(args.config))
    state_path = resolve_state_path(config, args.state)
    prs = read_prs_input(args.prs_json, config)
    check_trailers = not args.no_trailer_check

    state_snapshot: dict[str, Any] | None = None
    if check_trailers:
        with state_lock(state_path):
            state_snapshot = load_state(state_path)
    commit_ctx = fetch_trailer_messages(prs, config, check_trailers, state_snapshot=state_snapshot)

    dispatch: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    repo = str(config.get("project", {}).get("repository", ""))

    for attempt in range(2):
        missing_shas: list[str] = []
        with state_lock(state_path):
            state = load_state(state_path)
            if check_trailers:
                missing_shas = _find_unfetched_candidate_shas(prs, config, state, commit_ctx[0], commit_ctx[1])
                if missing_shas and attempt == 0:
                    pass
                else:
                    if missing_shas:
                        for sha in missing_shas:
                            commit_ctx[1][sha] = "commit message not fetched after state transition"
                    missing_shas = []
            if not missing_shas:
                dirty = False
                for pr in prs:
                    item, skip, mutated = evaluate_pr_under_lock(pr, config, state, commit_ctx)
                    dirty = dirty or mutated
                    if item is not None:
                        dispatch.append(item)
                    elif skip is not None:
                        skipped.append(skip)
                if dirty:
                    save_state(state_path, state)
                break
        extra_msgs, extra_errs = _fetch_shas_concurrent(repo, missing_shas)
        commit_ctx[0].update(extra_msgs)
        commit_ctx[1].update(extra_errs)

    print(json.dumps({"dispatch": dispatch, "skipped": skipped, "stateFile": str(state_path)}, indent=2))
    return 0


def cmd_reserve(args: argparse.Namespace) -> int:
    if not is_valid_sha(args.sha):
        raise ValueError(f"Invalid SHA: {args.sha}")
    config = load_json(Path(args.config))
    state_path = resolve_state_path(config, args.state)
    max_attempts = int(config.get("audit", {}).get("poller", {}).get("maxDispatchAttempts", DEFAULT_MAX_ATTEMPTS))

    with state_lock(state_path):
        state = load_state(state_path)
        rec = get_pr_record(state, args.pr)
        if is_terminal_sha(rec, args.sha):
            print(json.dumps({"reserved": False, "reason": "already_seen"}))
            return 0
        now = utc_now()
        if is_active_lease_fresh(rec, now):
            print(json.dumps({"reserved": False, "reason": "audit_in_progress", "activeLease": rec["active_lease"]}))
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

        prior_retry_audit = _is_retry_audit_commit_allowed(rec, args.sha)
        rec["attempts"][args.sha] = attempt
        seen_entry: dict[str, Any] = {
            "status": "dispatched",
            "updated_at": now_iso,
            "attempt": attempt,
            "lease_token": token,
            "leaseToken": token,
        }
        if prior_retry_audit:
            seen_entry["retryAuditCommit"] = True
        rec["seen_shas"][args.sha] = seen_entry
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
    if args.status == "retry-pending" and not args.lease_token and not args.force:
        raise ValueError("--status retry-pending requires --lease-token or --force")
    config = load_json(Path(args.config))
    state_path = resolve_state_path(config, args.state)
    released = False
    recorded = False
    stale_rejected = False

    with state_lock(state_path):
        state = load_state(state_path)
        rec = get_pr_record(state, args.pr)
        now = utc_now()
        now_iso = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")
        lease = rec.get("active_lease")

        idempotent_replay = False
        if args.lease_token and not args.force:
            owns_active_lease = isinstance(lease, dict) and lease.get("token") == args.lease_token
            if not owns_active_lease:
                existing = rec.get("seen_shas", {}).get(args.sha)
                existing_token = (
                    existing.get("leaseToken") or existing.get("lease_token")
                    if isinstance(existing, dict)
                    else None
                )
                if (
                    isinstance(existing, dict)
                    and existing_token == args.lease_token
                    and existing.get("status") == args.status
                ):
                    idempotent_replay = True
                    recorded = True
                else:
                    stale_rejected = True

        if not stale_rejected and not idempotent_replay:
            prior_retry_audit = _is_retry_audit_commit_allowed(rec, args.sha)
            entry: dict[str, Any] = {"status": args.status, "updated_at": now_iso}
            if args.thread_id:
                entry["thread_id"] = args.thread_id
            if args.lease_token:
                entry["leaseToken"] = args.lease_token
                entry["lease_token"] = args.lease_token
            if args.status == "retry-pending" or (args.status == "failed" and prior_retry_audit):
                entry["retryAuditCommit"] = True
            if args.status == "retry-pending" and isinstance(lease, dict) and _lease_owned(
                lease, None, args.lease_token, args.force
            ):
                prior_attempts = int(rec["attempts"].get(args.sha, 0))
                lease_attempt = int(lease.get("attempt", 1))
                rec["attempts"][args.sha] = max(prior_attempts, lease_attempt)
            rec["seen_shas"][args.sha] = entry
            recorded = True

            if args.status == "audit-commit":
                if _lease_owned(lease, None, args.lease_token, False):
                    lease["updated_at"] = now_iso
            elif args.status in ("completed", "skipped", "abandoned", "failed", "retry-pending") or args.clear_active:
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
                "recorded": recorded,
                "staleLeaseRejected": stale_rejected,
                "leaseReleased": released,
                "idempotentReplay": idempotent_replay,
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


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            return bool(isjunction(path))
        except OSError:
            return True
    return False


def _git_blob_sha1(path: Path) -> str:
    data = path.read_bytes()
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def _get_expected_trusted_blobs(repo_dir: Path, expected_sha: str) -> dict[str, str] | None:
    if not is_valid_sha(expected_sha):
        return None
    try:
        raw = run_cmd(
            [
                "git",
                "-C",
                str(repo_dir),
                "-c",
                "core.quotepath=false",
                "ls-tree",
                "-r",
                "-z",
                expected_sha,
                "--",
                ".agents",
                "quality-gates",
            ]
        )
    except (RuntimeError, subprocess.TimeoutExpired):
        return None

    expected: dict[str, str] = {}
    for entry in str(raw).split("\x00"):
        if not entry:
            continue
        meta, sep, rel_path = entry.partition("\t")
        if not sep or not rel_path:
            return None
        parts = meta.split(" ")
        if len(parts) != 3:
            return None
        mode, obj_type, blob_sha = parts
        if obj_type != "blob" or mode not in ("100644", "100755") or not is_valid_sha(blob_sha):
            return None
        if rel_path.startswith("/") or ".." in Path(rel_path).parts:
            return None
        expected[rel_path] = blob_sha.lower()
    return expected if expected else None


def _write_trusted_manifest(stage_dir: Path, sha: str) -> None:
    files: dict[str, str] = {}
    for entry in sorted(stage_dir.rglob("*")):
        if _is_link_or_junction(entry):
            raise ValueError(f"Unexpected symlink or junction in trusted export: {entry}")
        if entry.is_file():
            rel = entry.relative_to(stage_dir).as_posix()
            if rel == TRUSTED_MANIFEST_NAME:
                continue
            files[rel] = _sha256_file(entry)
    manifest = {
        "schemaVersion": 1,
        "trustedSha": sha,
        "files": files,
    }
    manifest_path = stage_dir / TRUSTED_MANIFEST_NAME
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def verify_trusted_cache(dest: Path, expected_sha: str, repo_dir: Path) -> bool:
    if _is_link_or_junction(dest) or not dest.is_dir():
        return False
    manifest_path = dest / TRUSTED_MANIFEST_NAME
    if _is_link_or_junction(manifest_path) or not manifest_path.is_file():
        return False
    try:
        manifest = load_json(manifest_path)
    except (OSError, ValueError, json.JSONDecodeError):
        return False
    if manifest.get("schemaVersion") != 1 or manifest.get("trustedSha") != expected_sha:
        return False
    files_map = manifest.get("files")
    if not isinstance(files_map, dict) or not files_map:
        return False

    expected_blobs = _get_expected_trusted_blobs(repo_dir, expected_sha)
    if not expected_blobs:
        return False

    actual_files: set[str] = set()
    try:
        for dirpath, dirnames, filenames in os.walk(dest, followlinks=False):
            dp = Path(dirpath)
            if _is_link_or_junction(dp):
                return False
            for dname in dirnames:
                if _is_link_or_junction(dp / dname):
                    return False
            for fname in filenames:
                fpath = dp / fname
                if _is_link_or_junction(fpath) or not fpath.is_file():
                    return False
                rel = fpath.relative_to(dest).as_posix()
                if rel == TRUSTED_MANIFEST_NAME:
                    continue
                actual_files.add(rel)
    except OSError:
        return False

    expected_keys = set(expected_blobs.keys())
    if actual_files != expected_keys:
        return False

    manifest_keys: set[str] = set()
    for rel, expected_hash in files_map.items():
        if not isinstance(rel, str) or not isinstance(expected_hash, str) or not SHA256_RE.fullmatch(expected_hash):
            return False
        if rel.startswith("/") or ".." in Path(rel).parts:
            return False
        manifest_keys.add(rel)
    if manifest_keys != expected_keys:
        return False

    dest_resolved = dest.resolve()
    for rel, expected_blob_sha in expected_blobs.items():
        target = (dest_resolved / rel).resolve()
        if dest_resolved not in target.parents or _is_link_or_junction(target) or not target.is_file():
            return False
        try:
            if _git_blob_sha1(target) != expected_blob_sha:
                return False
            if _sha256_file(target) != files_map[rel]:
                return False
        except OSError:
            return False
    return True


def _rename_dir_with_retry(src: Path, dst: Path) -> None:
    last_err: OSError | None = None
    for attempt in range(REPLACE_RETRIES):
        try:
            src.rename(dst)
            return
        except PermissionError as exc:
            last_err = exc
            time.sleep(0.02 * (attempt + 1))
    if last_err is not None:
        raise last_err


def _publish_staged_trusted_dir(stage_dir: Path, dest: Path) -> Path:
    """Atomically promote stage_dir to dest without rmtree on a live directory."""
    if _is_link_or_junction(dest):
        try:
            dest.unlink()
        except OSError:
            dest.rmdir()
        _rename_dir_with_retry(stage_dir, dest)
        return dest

    if dest.is_file():
        dest.unlink()
        _rename_dir_with_retry(stage_dir, dest)
        return dest

    if not dest.exists():
        _rename_dir_with_retry(stage_dir, dest)
        return dest

    retired = dest.parent / f".{dest.name}.retired-{secrets.token_hex(4)}"
    try:
        _rename_dir_with_retry(dest, retired)
    except OSError:
        alt_dest = dest.parent / f"{dest.name}-{secrets.token_hex(4)}"
        _rename_dir_with_retry(stage_dir, alt_dest)
        return alt_dest

    try:
        _rename_dir_with_retry(stage_dir, dest)
    except Exception:
        if not dest.exists() and retired.exists():
            try:
                _rename_dir_with_retry(retired, dest)
            except OSError:
                pass
        raise

    shutil.rmtree(retired, ignore_errors=True)
    return dest


def cmd_export_trusted(args: argparse.Namespace) -> int:
    repo_dir = Path(args.repo).resolve()
    ref = str(args.ref)
    if not is_safe_ref_name(ref):
        raise ValueError(f"Unsafe git ref: {ref}")
    sha = str(run_cmd(["git", "-C", str(repo_dir), "rev-parse", "--verify", f"{ref}^{{commit}}"])).strip()
    if not is_valid_sha(sha):
        raise ValueError(f"Could not resolve commit for {ref}")

    if args.dest:
        dest = Path(os.path.abspath(str(Path(args.dest).expanduser())))
    else:
        dest = Path(os.path.abspath(str(Path("~/.t3/murim-trusted-audit").expanduser() / sha[:12])))

    dest.parent.mkdir(parents=True, exist_ok=True)
    force = bool(getattr(args, "force", False))
    with state_lock(dest.parent / f".{dest.name}"):
        cache_hit = not force and verify_trusted_cache(dest, sha, repo_dir)
        if not cache_hit:
            archive_bytes = run_cmd(
                ["git", "-C", str(repo_dir), "archive", "--format=tar", sha, "--", ".agents", "quality-gates"],
                binary=True,
            )
            stage_dir = dest.parent / f".{dest.name}-{secrets.token_hex(4)}.tmp"
            stage_dir.mkdir(parents=True, exist_ok=True)
            try:
                safe_extract_tar(archive_bytes, stage_dir)
                _write_trusted_manifest(stage_dir, sha)
                dest = _publish_staged_trusted_dir(stage_dir, dest)
            except Exception:
                if stage_dir.exists():
                    shutil.rmtree(stage_dir, ignore_errors=True)
                raise

    out = {
        "trustedRef": ref,
        "trustedSha": sha,
        "trustedRoot": str(dest),
        "cacheHit": cache_hit,
        "config": str(dest / ".agents" / "orchestrator.json"),
        "skill": str(dest / ".agents" / "skills" / "pr-audit" / "SKILL.md"),
        "stateScript": str(dest / ".agents" / "skills" / "pr-audit" / "scripts" / "pr_audit_state.py"),
        "releaseScript": str(dest / ".agents" / "skills" / "pr-audit" / "scripts" / "pr_audit_release.py"),
        "gatesScript": str(dest / "quality-gates" / "run_gates.py"),
    }
    print(json.dumps(out, indent=2))
    return 0


CPP_EXTS = frozenset({".cpp", ".h", ".hpp", ".c", ".cc", ".cxx", ".inl", ".cs"})
PYTHON_EXTS = frozenset({".py", ".pyi"})
DATA_EXTS = frozenset({".json", ".csv", ".tsv", ".xml", ".sql"})
ART_EXTS = frozenset(
    {
        ".uasset",
        ".umap",
        ".fbx",
        ".glb",
        ".gltf",
        ".blend",
        ".png",
        ".jpg",
        ".jpeg",
        ".tga",
        ".exr",
        ".hdr",
        ".webp",
        ".psd",
        ".wav",
        ".ogg",
        ".mp3",
        ".mp4",
        ".ttf",
        ".otf",
        ".tor",
        ".raw",
        ".r16",
    }
)
CONFIG_EXTS = frozenset({".ini", ".uproject", ".uplugin", ".toml", ".yaml", ".yml"})
DOCS_EXTS = frozenset({".md", ".rst", ".txt"})
CI_EXACT = frozenset({".clang-format", ".gitattributes", ".gitignore", ".env.local.example"})
CONFIG_EXACT = frozenset({"version", "thewindsofmurim.uproject"})


def categorize_changed_files(changed_files: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {
        "cpp": 0,
        "python": 0,
        "data": 0,
        "art": 0,
        "config": 0,
        "docs": 0,
        "ci": 0,
    }
    for raw_path in changed_files:
        norm = raw_path.strip().replace("\\", "/").lstrip("/")
        if not norm:
            continue
        low = norm.lower()
        ext = Path(low).suffix
        if low.startswith((".agents/", ".claude/", ".github/", "quality-gates/")) or low in CI_EXACT:
            counts["ci"] += 1
        elif low.startswith("source/") or ext in CPP_EXTS:
            counts["cpp"] += 1
        elif ext in PYTHON_EXTS:
            counts["python"] += 1
        elif low.startswith("docs/"):
            counts["docs"] += 1
        elif low.startswith(("config/", "build/")) or low in CONFIG_EXACT or ext in CONFIG_EXTS:
            counts["config"] += 1
        elif ext in DATA_EXTS or "/data/" in f"/{low}":
            counts["data"] += 1
        elif low.startswith(("artsource/", "content/", "staging/")) or ext in ART_EXTS:
            counts["art"] += 1
        elif ext in DOCS_EXTS:
            counts["docs"] += 1
        else:
            counts["config"] += 1
    return counts


def _check_merge_tree(repo_dir: Path, base_ref: str, head_ref: str) -> tuple[bool | None, list[str]]:
    proc = subprocess.run(
        [
            "git",
            "-C",
            str(repo_dir),
            "-c",
            "core.quotepath=false",
            "merge-tree",
            "--write-tree",
            "--name-only",
            "--no-messages",
            "-z",
            base_ref,
            head_ref,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=60,
    )
    if proc.returncode == 0:
        return True, []
    if proc.returncode == 1:
        parts = proc.stdout.split("\x00")
        conflicting = sorted({p for p in parts[1:] if p})
        return False, conflicting
    return None, []


def cmd_preflight(args: argparse.Namespace) -> int:
    repo_dir = Path(args.repo).resolve()
    base_branch = str(args.base)
    head_branch = str(args.head_branch)
    expected_sha = str(args.expected_sha)

    if not is_safe_ref_name(base_branch):
        raise ValueError(f"Unsafe base branch: {base_branch}")
    if not is_safe_ref_name(head_branch):
        raise ValueError(f"Unsafe head branch: {head_branch}")
    if not is_valid_sha(expected_sha):
        raise ValueError(f"Invalid expected SHA: {expected_sha}")

    base_ref = str(args.base_ref) if args.base_ref else f"refs/remotes/origin/{base_branch}"
    head_ref = str(args.head_ref) if args.head_ref else f"refs/remotes/origin/{head_branch}"
    if not is_safe_ref_name(base_ref):
        raise ValueError(f"Unsafe base ref: {base_ref}")
    if not is_safe_ref_name(head_ref):
        raise ValueError(f"Unsafe head ref: {head_ref}")

    if not args.skip_fetch:
        run_cmd(
            ["git", "-C", str(repo_dir), "fetch", "--quiet", "origin", "--", base_branch, head_branch],
            timeout=GIT_FETCH_TIMEOUT_SEC,
        )

    remote_head = str(
        run_cmd(["git", "-C", str(repo_dir), "rev-parse", "--verify", f"{head_ref}^{{commit}}"])
    ).strip()
    local_head = str(run_cmd(["git", "-C", str(repo_dir), "rev-parse", "--verify", "HEAD^{commit}"])).strip()
    status_out = str(run_cmd(["git", "-C", str(repo_dir), "status", "--porcelain"]))
    working_tree_clean = not bool(status_out.strip())
    local_matches_expected = local_head.lower() == expected_sha.lower()

    if remote_head.lower() != expected_sha.lower():
        out = {
            "status": "stale_head",
            "baseRef": base_ref,
            "headRef": head_ref,
            "expectedSha": expected_sha,
            "remoteHead": remote_head,
            "localHead": local_head,
            "localMatchesExpected": local_matches_expected,
            "workingTreeClean": working_tree_clean,
            "mergeable": None,
            "conflictingFiles": [],
            "changedFiles": [],
            "changedFileCount": 0,
            "categories": categorize_changed_files([]),
        }
        print(json.dumps(out, indent=2))
        return 0

    base_sha = str(run_cmd(["git", "-C", str(repo_dir), "rev-parse", "--verify", f"{base_ref}^{{commit}}"])).strip()
    if not is_valid_sha(base_sha):
        raise ValueError(f"Could not resolve commit for {base_ref}")
    if not is_valid_sha(remote_head):
        raise ValueError(f"Could not resolve commit for {head_ref}")

    mergeable, conflicting_files = _check_merge_tree(repo_dir, base_sha, remote_head)
    diff_out = str(
        run_cmd(
            [
                "git",
                "-C",
                str(repo_dir),
                "-c",
                "core.quotepath=false",
                "diff",
                "--name-only",
                "--no-renames",
                "-z",
                f"{base_sha}...{remote_head}",
                "--",
            ]
        )
    )
    changed_files = [entry for entry in diff_out.split("\x00") if entry]
    categories = categorize_changed_files(changed_files)

    if mergeable is False:
        status = "merge_conflict"
    elif not local_matches_expected:
        status = "head_mismatch"
    elif not working_tree_clean:
        status = "dirty_worktree"
    else:
        status = "ok"

    out = {
        "status": status,
        "baseRef": base_ref,
        "headRef": head_ref,
        "expectedSha": expected_sha,
        "remoteHead": remote_head,
        "localHead": local_head,
        "localMatchesExpected": local_matches_expected,
        "workingTreeClean": working_tree_clean,
        "mergeable": mergeable,
        "conflictingFiles": conflicting_files,
        "changedFiles": changed_files,
        "changedFileCount": len(changed_files),
        "categories": categories,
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

    p_mark = sub.add_parser("mark", help="Record an audited, audit-commit, skipped, abandoned, failed, or retry-pending SHA.")
    p_mark.add_argument("--config", default=".agents/orchestrator.json")
    p_mark.add_argument("--state", default=None)
    p_mark.add_argument("--pr", type=int, required=True)
    p_mark.add_argument("--sha", required=True)
    p_mark.add_argument(
        "--status",
        choices=["completed", "audit-commit", "skipped", "failed", "abandoned", "retry-pending"],
        required=True,
    )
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
    p_export.add_argument("--force", action="store_true", help="Force clean re-export even when cache matches.")
    p_export.set_defaults(func=cmd_export_trusted)

    p_preflight = sub.add_parser(
        "preflight",
        help="Single-call fetch, SHA/cleanliness check, merge-tree conflict detection, and diff summary.",
    )
    p_preflight.add_argument("--repo", default=".")
    p_preflight.add_argument("--base", required=True)
    p_preflight.add_argument("--head-branch", required=True)
    p_preflight.add_argument("--expected-sha", required=True)
    p_preflight.add_argument("--base-ref", default=None)
    p_preflight.add_argument("--head-ref", default=None)
    p_preflight.add_argument("--skip-fetch", action="store_true")
    p_preflight.set_defaults(func=cmd_preflight)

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
