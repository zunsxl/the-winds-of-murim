#!/usr/bin/env python3
"""Shared state, eligibility, trusted snapshot and tech-debt helpers for the release pipeline.

The Issues Pipeline also loads its trusted snapshot through `export-trusted`.
"""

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

STATE_SCHEMA_VERSION = 3
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_RETRY_COOLDOWN_SECONDS = 120
SUBPROCESS_TIMEOUT_SEC = 30
LOCK_TIMEOUT_SEC = 10.0
REPLACE_RETRIES = 12
TRUSTED_MANIFEST_NAME = ".trusted-manifest.json"
DEFAULT_COMMIT_TRAILER = "Release-Pipeline: release-pipeline"
LEGACY_COMMIT_TRAILERS = ("Audit-Pipeline: pr-audit",)
DEFAULT_STATE_FILE = "~/.t3/murim-release-pipeline.json"
DEFAULT_TRUSTED_ROOT_DIR = "~/.t3/murim-trusted-release-pipeline"
FINAL_STATUSES = frozenset({"merged", "resolved", "held"})
BLOCKERS_HEADING = "## Unresolved Blockers"
ADVISORY_HEADING = "## Advisory & Tech Debt"

SHA40_RE = re.compile(r"^[0-9a-fA-F]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SAFE_REF_RE = re.compile(r"^[A-Za-z0-9._/-]+$")
TRAILING_LINE_RE = re.compile(r":\d+(?:(?:-|\.\.)\d+)?$")
DEBT_COVERS_RE = re.compile(r" covers:([0-9a-f,]+) -->")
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


def _get_pipeline_cfg(config: dict[str, Any]) -> dict[str, Any]:
    pipeline = config.get("releasePipeline")
    return pipeline if isinstance(pipeline, dict) else {}


def _get_dispatch_cfg(config: dict[str, Any]) -> dict[str, Any]:
    dispatch = _get_pipeline_cfg(config).get("dispatch")
    return dispatch if isinstance(dispatch, dict) else {}


def resolve_state_path(config: dict[str, Any], override: str | None) -> Path:
    if override:
        return Path(override).expanduser()
    raw = _get_dispatch_cfg(config).get("stateFile", DEFAULT_STATE_FILE)
    return Path(raw).expanduser()


def load_state(state_path: Path) -> dict[str, Any]:
    empty: dict[str, Any] = {"schemaVersion": STATE_SCHEMA_VERSION, "prs": {}}
    if not state_path.exists():
        return empty
    data = load_json(state_path)
    if data.get("schemaVersion") != STATE_SCHEMA_VERSION or not isinstance(data.get("prs"), dict):
        return empty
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


# ---------------------------------------------------------------------------
# Per-PR leases and outcomes
#
# state["prs"][<number>] = {"lease": {...}, "shas": {<head sha>: {"status", "attempts", ...}}}
# Callers hold `state_lock` around every load, change and save.
# ---------------------------------------------------------------------------


def iso_after(now: dt.datetime, **delta: float) -> str:
    return (now + dt.timedelta(**delta)).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def pr_record(state: dict[str, Any], pr_number: int) -> dict[str, Any]:
    rec = state["prs"].setdefault(str(pr_number), {})
    rec.setdefault("shas", {})
    return rec


def lease_is_live(lease: Any, now: dt.datetime) -> bool:
    expires = parse_iso_utc(lease.get("expiresAt")) if isinstance(lease, dict) else None
    return expires is not None and now < expires


def live_leases(state: dict[str, Any], now: dt.datetime, kind: str) -> list[int]:
    """PR numbers whose live lease has this kind."""
    return sorted(
        int(number)
        for number, rec in state["prs"].items()
        if lease_is_live(rec.get("lease"), now) and rec["lease"].get("kind") == kind
    )


def take_lease(
    state: dict[str, Any], pr_number: int, sha: str, kind: str, now: dt.datetime, minutes: int
) -> dict[str, Any]:
    rec = pr_record(state, pr_number)
    entry = rec["shas"].setdefault(sha, {})
    entry.update(status="working", attempts=int(entry.get("attempts", 0)) + 1, updatedAt=iso_after(now))
    entry.pop("retryAfter", None)
    rec["lease"] = {
        "token": secrets.token_hex(8),
        "kind": kind,
        "sha": sha,
        "threadId": None,
        "expiresAt": iso_after(now, minutes=minutes),
    }
    return rec["lease"]


def owned_lease(state: dict[str, Any], pr_number: int, token: str) -> dict[str, Any] | None:
    """A token stays valid past its expiry until another worker takes the lease."""
    lease = state["prs"].get(str(pr_number), {}).get("lease")
    return lease if isinstance(lease, dict) and token and lease.get("token") == token else None


def record_outcome(
    state: dict[str, Any], pr_number: int, sha: str, status: str, now: dt.datetime, **details: Any
) -> dict[str, Any]:
    entry = pr_record(state, pr_number)["shas"].setdefault(sha, {})
    entry.update(status=status, updatedAt=iso_after(now), **details)
    return entry


def skip_reason(rec: dict[str, Any], sha: str, now: dt.datetime, max_attempts: int) -> str | None:
    """Why this head must not be picked up now, or None when it is free."""
    if lease_is_live(rec.get("lease"), now):
        return f"in_progress ({rec['lease'].get('kind')})"
    entry = rec.get("shas", {}).get(sha, {})
    if entry.get("status") in FINAL_STATUSES:
        return str(entry["status"])
    if int(entry.get("attempts", 0)) >= max_attempts:
        return "attempts_exhausted"
    retry_after = parse_iso_utc(entry.get("retryAfter"))
    if retry_after is not None and now < retry_after:
        return f"cooling_down until {entry['retryAfter']}"
    return None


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
    dispatch_cfg = _get_dispatch_cfg(config)
    default_base = str(config.get("project", {}).get("defaultBase", "main"))
    target_base = str(dispatch_cfg.get("targetBase", default_base))
    if not is_safe_ref_name(target_base):
        return "invalid_target_base"

    allowed_raw = dispatch_cfg.get("allowedAuthors")
    if not isinstance(allowed_raw, list) or not [a for a in allowed_raw if isinstance(a, str) and a.strip()]:
        return "author_allowlist_empty"
    allowed = {a.strip().lower() for a in allowed_raw if isinstance(a, str) and a.strip()}

    if dispatch_cfg.get("skipDrafts", True) and pr.get("isDraft") is not False:
        return "draft"
    if dispatch_cfg.get("skipForks", True):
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


def safe_extract_tar(
    archive_bytes: bytes,
    dest: Path,
    hashes_out: dict[str, str] | None = None,
) -> None:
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
                    data = extracted.read()
                    target.write_bytes(data)
                    if hashes_out is not None:
                        rel = target.relative_to(dest_resolved).as_posix()
                        if rel != TRUSTED_MANIFEST_NAME:
                            hashes_out[rel] = hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _is_junction_path(path: Path | str) -> bool:
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            return bool(isjunction(path))
        except OSError:
            return True
    return False


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    return _is_junction_path(path)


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
                "docs/decisions.md",
                ".coveragerc",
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


def _write_trusted_manifest(
    stage_dir: Path,
    sha: str,
    precomputed_hashes: dict[str, str] | None = None,
) -> None:
    if _is_link_or_junction(stage_dir):
        raise ValueError(f"Unexpected symlink or junction in trusted export: {stage_dir}")
    if precomputed_hashes is not None:
        files = {k: precomputed_hashes[k] for k in sorted(precomputed_hashes) if k != TRUSTED_MANIFEST_NAME}
    else:
        files = {}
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


def _scan_trusted_dir_and_hash(dest: Path, files_map: dict[str, str]) -> dict[str, str] | None:
    """Single-pass scandir walk checking symlinks/junctions and computing both SHA-256 and git blob SHA-1."""
    actual_blobs: dict[str, str] = {}
    stack: list[tuple[str, str]] = [(str(dest), "")]
    try:
        while stack:
            cur_dir, rel_prefix = stack.pop()
            if _is_junction_path(cur_dir):
                return None
            with os.scandir(cur_dir) as it:
                for entry in it:
                    entry_path = entry.path
                    if entry.is_symlink() or _is_junction_path(entry_path):
                        return None
                    rel = f"{rel_prefix}/{entry.name}" if rel_prefix else entry.name
                    if entry.is_dir(follow_symlinks=False):
                        stack.append((entry_path, rel))
                    elif entry.is_file(follow_symlinks=False):
                        if rel == TRUSTED_MANIFEST_NAME:
                            continue
                        expected_sha256 = files_map.get(rel)
                        if expected_sha256 is None:
                            return None
                        with open(entry_path, "rb") as fh:
                            data = fh.read()
                        if hashlib.sha256(data).hexdigest() != expected_sha256:
                            return None
                        header = f"blob {len(data)}\0".encode("ascii")
                        actual_blobs[rel] = hashlib.sha1(header + data).hexdigest()
                    else:
                        return None
    except OSError:
        return None
    if len(actual_blobs) != len(files_map):
        return None
    return actual_blobs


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

    validated_files: dict[str, str] = {}
    for rel, expected_hash in files_map.items():
        if not isinstance(rel, str) or not isinstance(expected_hash, str) or not SHA256_RE.fullmatch(expected_hash):
            return False
        if rel.startswith("/") or ".." in Path(rel).parts:
            return False
        validated_files[rel] = expected_hash

    # Overlap authoritative `git ls-tree` subprocess with single-pass disk walk + dual hash
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        fut_blobs = pool.submit(_get_expected_trusted_blobs, repo_dir, expected_sha)
        actual_blobs = _scan_trusted_dir_and_hash(dest, validated_files)
        expected_blobs = fut_blobs.result()

    if actual_blobs is None or not expected_blobs:
        return False
    return actual_blobs == expected_blobs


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
        dest = Path(os.path.abspath(str(Path(DEFAULT_TRUSTED_ROOT_DIR).expanduser() / sha[:12])))

    dest.parent.mkdir(parents=True, exist_ok=True)
    force = bool(getattr(args, "force", False))
    with state_lock(dest.parent / f".{dest.name}"):
        cache_hit = not force and verify_trusted_cache(dest, sha, repo_dir)
        if not cache_hit:
            archive_paths = [".agents", "quality-gates"]
            for optional_rel in ("docs/decisions.md", ".coveragerc"):
                optional_tree = str(
                    run_cmd(
                        [
                            "git",
                            "-C",
                            str(repo_dir),
                            "-c",
                            "core.quotepath=false",
                            "ls-tree",
                            "-z",
                            sha,
                            "--",
                            optional_rel,
                        ]
                    )
                )
                if optional_tree.strip():
                    archive_paths.append(optional_rel)
            archive_bytes = run_cmd(
                ["git", "-C", str(repo_dir), "archive", "--format=tar", sha, "--", *archive_paths],
                binary=True,
            )
            stage_dir = dest.parent / f".{dest.name}-{secrets.token_hex(4)}.tmp"
            stage_dir.mkdir(parents=True, exist_ok=True)
            try:
                extracted_hashes: dict[str, str] = {}
                safe_extract_tar(archive_bytes, stage_dir, hashes_out=extracted_hashes)
                _write_trusted_manifest(stage_dir, sha, precomputed_hashes=extracted_hashes)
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
        "skill": str(dest / ".agents" / "skills" / "release-pipeline" / "SKILL.md"),
        "stateScript": str(dest / ".agents" / "skills" / "release-pipeline" / "scripts" / "release_pipeline_state.py"),
        "flowScript": str(dest / ".agents" / "skills" / "release-pipeline" / "scripts" / "release_pipeline_flow.py"),
        "releaseScript": str(dest / ".agents" / "skills" / "release-pipeline" / "scripts" / "release_pipeline_release.py"),
        "gatesScript": str(dest / "quality-gates" / "run_gates.py"),
        "decisionsFile": str(dest / "docs" / "decisions.md"),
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
    source = sanitize_inline_text(item.get("source") or "release-pipeline")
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
    # `covers` names the exact findings, so the gates can tell a parked finding from a new one in the same file.
    covers = f" covers:{','.join(item['covers'])}" if item.get("covers") else ""
    marker = f"<!-- td:pr-{pr_num}:{prefix}-{digest}{covers} -->"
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


def append_tech_debt(repo: Path, file: str, pr_number: int, sha: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    debt_path = resolve_contained_file(repo, file)
    if debt_path.exists():
        content = debt_path.read_text(encoding="utf-8")
    else:
        content = f"# Tech Debt & Release Pipeline Backlog\n\n{BLOCKERS_HEADING}\n\n{ADVISORY_HEADING}\n"

    lines: dict[str, list[str]] = {BLOCKERS_HEADING: [], ADVISORY_HEADING: []}
    seen_markers: set[str] = set()
    skipped = 0
    for item in items:
        marker, line = format_tech_debt_line(pr_number, sha, item)
        if marker in content or marker in seen_markers:
            skipped += 1
            continue
        seen_markers.add(marker)
        is_blocker = str(item.get("section", "advisory")).lower() == "blockers"
        lines[BLOCKERS_HEADING if is_blocker else ADVISORY_HEADING].append(line)

    for heading, new_lines in lines.items():
        content = insert_under_heading(content, heading, new_lines)
    if seen_markers:
        atomic_write_text(debt_path, content)
    return {"added": len(seen_markers), "skipped_duplicates": skipped, "file": str(debt_path)}


def parked_findings(debt_text: str) -> set[str]:
    """Finding IDs that an open tech-debt entry already covers."""
    open_lines = [line for line in debt_text.splitlines() if line.startswith("- [ ]")]
    return {key for line in open_lines for match in DEBT_COVERS_RE.findall(line) for key in match.split(",")}


def cmd_append_tech_debt(args: argparse.Namespace) -> int:
    raw_items = sys.stdin.read() if args.items_json == "-" else Path(args.items_json).read_text(encoding="utf-8")
    items = json.loads(raw_items)
    if not isinstance(items, list):
        raise ValueError("Expected JSON list of tech-debt items")
    print(json.dumps(append_tech_debt(Path(args.repo), args.file, args.pr, args.sha, items)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_export = sub.add_parser("export-trusted", help="Export the trusted .agents and quality-gates snapshot from a ref.")
    p_export.add_argument("--repo", default=".")
    p_export.add_argument("--ref", default="origin/main")
    p_export.add_argument("--dest", default=None)
    p_export.add_argument("--force", action="store_true", help="Force clean re-export even when cache matches.")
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
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
