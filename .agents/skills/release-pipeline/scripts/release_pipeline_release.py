#!/usr/bin/env python3
"""Deterministic post-PASS merge planning, version bump, Win64 Shipping build, and GitHub release helper."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import concurrent.futures
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Callable, Iterator

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import release_pipeline_state as state_mod

SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
INI_SECTION_RE = re.compile(r"^\s*\[(.+?)\]\s*$")
INI_VERSION_RE = re.compile(r"^(\s*ProjectVersion\s*=\s*)([^\s#;]+)(.*)$")
ENV_LINE_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$")
PR_TITLE_PREFIX_RE = re.compile(r"^v?\d+\.\d+\.\d+\s*[-—–:]\s*", re.IGNORECASE)

DEFAULT_BUILD_PREFIXES = ("Source/", "Content/", "Config/", "Build/")
DEFAULT_BUILD_EXACT = ("VERSION", "TheWindsOfMurim.uproject")
DEFAULT_BUILD_LOCK = "~/.t3/murim-win64-release-build.lock"
BUILD_TIMEOUT_SEC = 3600
MIRROR_TIMEOUT_SEC = 900
UPLOAD_TIMEOUT_SEC = 1800
BUILD_LOCK_TIMEOUT_SEC = 1800.0

INCOMPRESSIBLE_EXTS = frozenset(
    {
        ".ucas",
        ".pak",
        ".utoc",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".ogg",
        ".mp3",
        ".mp4",
        ".webm",
        ".zip",
        ".gz",
        ".7z",
        ".zst",
        ".bz2",
        ".xz",
    }
)

UBT_LOCK_MARKERS: tuple[str, ...] = (
    "a conflicting instance of unrealbuildtool is already running",
    "unable to obtain lock",
    "conflicting instance",
)
UBT_LOCK_CONTEXT_RE = re.compile(
    r"\b(?:unrealbuildtool|ubt|mutex|lock|parallel executor)\b",
    re.IGNORECASE,
)


class CommandError(RuntimeError):
    def __init__(self, message: str, *, full_output: str = "", returncode: int = 1) -> None:
        super().__init__(message)
        self.full_output = full_output
        self.returncode = returncode

OFL_REQUIRED_CLAUSES: tuple[str, ...] = (
    "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007",
    "PREAMBLE",
    "PERMISSION & CONDITIONS",
    "Neither the Font Software nor any of its individual components",
    "TERMINATION",
    'THE FONT SOFTWARE IS PROVIDED "AS IS"',
)


def parse_semver(raw: str) -> tuple[int, int, int]:
    match = SEMVER_RE.fullmatch(raw.strip())
    if not match:
        raise ValueError(f"Expected X.Y.Z semantic version, got: {raw!r}")
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def format_semver(ver: tuple[int, int, int]) -> str:
    return f"{ver[0]}.{ver[1]}.{ver[2]}"


def run_cmd(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 60,
    allowed_codes: frozenset[int] = frozenset({0}),
) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=timeout,
    )
    if proc.returncode not in allowed_codes:
        parts = [p for p in ((proc.stdout or "").strip(), (proc.stderr or "").strip()) if p]
        combined = "\n".join(parts)
        tail = combined[-1500:]
        raise CommandError(
            f"{cmd[0]} failed ({proc.returncode}): {tail}",
            full_output=combined,
            returncode=proc.returncode,
        )
    return proc


def get_release_config(config: dict[str, Any]) -> dict[str, Any]:
    raw = state_mod._get_pipeline_cfg(config).get("release", {})
    cfg = dict(raw) if isinstance(raw, dict) else {}
    return {
        "enabled": bool(cfg.get("enabled", True)),
        "mergeOnPass": bool(cfg.get("mergeOnPass", True)),
        "mergeMethod": str(cfg.get("mergeMethod", "merge")),
        "buildAndReleaseOnGameChanges": bool(cfg.get("buildAndReleaseOnGameChanges", True)),
        "buildPathPrefixes": list(cfg.get("buildPathPrefixes", DEFAULT_BUILD_PREFIXES)),
        "buildExactPaths": list(cfg.get("buildExactPaths", DEFAULT_BUILD_EXACT)),
        "platform": str(cfg.get("platform", "Win64")),
        "clientConfig": str(cfg.get("clientConfig", "Shipping")),
        "artifactPrefix": str(cfg.get("artifactPrefix", "TheWindsOfMurim")),
        "tagPrefix": str(cfg.get("tagPrefix", "v")),
        "draft": bool(cfg.get("draft", False)),
        "prerelease": bool(cfg.get("prerelease", False)),
        "autoBumpPatch": bool(cfg.get("autoBumpPatch", True)),
        "useWinMirror": bool(cfg.get("useWinMirror", True)),
        "buildLockFile": str(cfg.get("buildLockFile", DEFAULT_BUILD_LOCK)),
    }


def normalize_repo_rel_path(path_str: str) -> str:
    clean = path_str.strip().replace("\\", "/")
    while clean.startswith("./"):
        clean = clean[2:]
    return clean.lstrip("/")


def match_build_paths(changed_paths: list[str], release_cfg: dict[str, Any]) -> list[str]:
    prefixes = tuple(
        p if p.endswith("/") else f"{p}/"
        for p in (normalize_repo_rel_path(x) for x in release_cfg["buildPathPrefixes"])
        if p
    )
    exact = {normalize_repo_rel_path(x) for x in release_cfg["buildExactPaths"] if x}
    matched: list[str] = []
    for raw in changed_paths:
        norm = normalize_repo_rel_path(raw)
        if not norm:
            continue
        if norm in exact or any(norm.startswith(pref) for pref in prefixes):
            matched.append(norm)
    return sorted(set(matched))


def read_version_file(repo: Path) -> str:
    vpath = repo / "VERSION"
    if not vpath.is_file():
        raise FileNotFoundError(f"Missing VERSION file in {repo}")
    raw = vpath.read_text(encoding="utf-8").strip()
    return format_semver(parse_semver(raw))


def read_default_game_ini_version(repo: Path) -> str:
    ini_path = repo / "Config" / "DefaultGame.ini"
    if not ini_path.is_file():
        raise FileNotFoundError(f"Missing Config/DefaultGame.ini in {repo}")
    in_section = False
    for line in ini_path.read_text(encoding="utf-8").splitlines():
        sec = INI_SECTION_RE.match(line)
        if sec:
            in_section = sec.group(1).strip() == "/Script/EngineSettings.GeneralProjectSettings"
            continue
        if in_section:
            match = INI_VERSION_RE.match(line)
            if match:
                return format_semver(parse_semver(match.group(2)))
    raise ValueError("ProjectVersion not found under [/Script/EngineSettings.GeneralProjectSettings]")


def write_version_files(repo: Path, version: str) -> list[str]:
    normalized = format_semver(parse_semver(version))
    modified: list[str] = []

    vpath = repo / "VERSION"
    new_vtext = f"{normalized}\n"
    if not vpath.is_file() or vpath.read_text(encoding="utf-8") != new_vtext:
        state_mod.atomic_write_text(vpath, new_vtext)
        modified.append("VERSION")

    ini_path = repo / "Config" / "DefaultGame.ini"
    if not ini_path.is_file():
        raise FileNotFoundError(f"Missing Config/DefaultGame.ini in {repo}")
    original_ini = ini_path.read_text(encoding="utf-8")
    in_section = False
    replaced = False
    out_lines: list[str] = []
    for line in original_ini.splitlines():
        sec = INI_SECTION_RE.match(line)
        if sec:
            in_section = sec.group(1).strip() == "/Script/EngineSettings.GeneralProjectSettings"
            out_lines.append(line)
            continue
        if in_section and not replaced:
            match = INI_VERSION_RE.match(line)
            if match:
                out_lines.append(f"{match.group(1)}{normalized}{match.group(3)}")
                replaced = True
                continue
        out_lines.append(line)

    if not replaced:
        raise ValueError("Could not locate ProjectVersion under [/Script/EngineSettings.GeneralProjectSettings]")

    new_ini = "\n".join(out_lines) + ("\n" if original_ini.endswith("\n") or out_lines else "")
    if new_ini != original_ini:
        state_mod.atomic_write_text(ini_path, new_ini)
        modified.append("Config/DefaultGame.ini")

    return modified


def _extract_semver_tag(tag_name: str, tag_prefix: str) -> tuple[int, int, int] | None:
    if not tag_name.startswith(tag_prefix):
        return None
    suffix = tag_name[len(tag_prefix) :]
    match = SEMVER_RE.fullmatch(suffix)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def _collect_local_tag_versions(repo: Path, tag_prefix: str) -> set[tuple[int, int, int]]:
    versions: set[tuple[int, int, int]] = set()
    local_tags = run_cmd(["git", "-C", str(repo), "tag", "-l"]).stdout.splitlines()
    for tag in local_tags:
        ver = _extract_semver_tag(tag.strip(), tag_prefix)
        if ver is not None:
            versions.add(ver)
    return versions


def _collect_remote_tag_versions(repo: Path, tag_prefix: str) -> set[tuple[int, int, int]]:
    versions: set[tuple[int, int, int]] = set()
    remote_lines = run_cmd(["git", "-C", str(repo), "ls-remote", "--tags", "origin"]).stdout.splitlines()
    for line in remote_lines:
        parts = line.split("\t", 1)
        if len(parts) != 2 or not parts[1].startswith("refs/tags/"):
            continue
        tag_raw = parts[1][len("refs/tags/") :].removesuffix("^{}")
        ver = _extract_semver_tag(tag_raw, tag_prefix)
        if ver is not None:
            versions.add(ver)
    return versions


def _collect_gh_release_versions(repository: str, tag_prefix: str) -> set[tuple[int, int, int]]:
    versions: set[tuple[int, int, int]] = set()
    rel_out = run_cmd(["gh", "release", "list", "--repo", repository, "--limit", "200", "--json", "tagName"]).stdout
    parsed = json.loads(rel_out)
    if not isinstance(parsed, list):
        raise ValueError("Expected JSON list from gh release list")
    for entry in parsed:
        if isinstance(entry, dict) and isinstance(entry.get("tagName"), str):
            ver = _extract_semver_tag(entry["tagName"].strip(), tag_prefix)
            if ver is not None:
                versions.add(ver)
    return versions


def collect_existing_versions(
    repo: Path, repository: str, tag_prefix: str, include_remote: bool
) -> set[tuple[int, int, int]]:
    if not include_remote:
        return _collect_local_tag_versions(repo, tag_prefix)

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        f_local = executor.submit(_collect_local_tag_versions, repo, tag_prefix)
        f_remote = executor.submit(_collect_remote_tag_versions, repo, tag_prefix)
        f_gh = executor.submit(_collect_gh_release_versions, repository, tag_prefix)
        return f_local.result() | f_remote.result() | f_gh.result()


def select_target_version(
    current_version: str,
    ini_version: str,
    existing_versions: set[tuple[int, int, int]],
    auto_bump_patch: bool,
) -> tuple[bool, str, bool, str]:
    repo_ver = parse_semver(current_version)
    ini_ver = parse_semver(ini_version)
    if repo_ver not in existing_versions:
        return True, format_semver(repo_ver), (ini_ver != repo_ver), "untagged_version"
    if not auto_bump_patch:
        return False, format_semver(repo_ver), False, "tag_already_exists"

    major, minor, patch = repo_ver
    candidate = (major, minor, patch + 1)
    while candidate in existing_versions:
        candidate = (candidate[0], candidate[1], candidate[2] + 1)
    return True, format_semver(candidate), True, "auto_bumped_patch"


def get_changed_files(repo: Path, base_ref: str, head_ref: str) -> list[str]:
    if not state_mod.is_safe_ref_name(base_ref):
        raise ValueError(f"Unsafe base ref: {base_ref}")
    if not state_mod.is_safe_ref_name(head_ref):
        raise ValueError(f"Unsafe head ref: {head_ref}")
    out = run_cmd(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "core.quotepath=false",
            "diff",
            "--name-only",
            "--no-renames",
            "-z",
            f"{base_ref}...{head_ref}",
            "--",
        ]
    ).stdout
    return [entry for entry in out.split("\x00") if entry]


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = ENV_LINE_RE.match(line)
        if not match:
            continue
        key, val = match.group(1), match.group(2).strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        values[key] = val
    return values


def find_main_worktree_root(repo: Path) -> Path | None:
    try:
        common = run_cmd(["git", "-C", str(repo), "rev-parse", "--path-format=absolute", "--git-common-dir"]).stdout
    except (RuntimeError, subprocess.TimeoutExpired):
        return None
    common_path = Path(common.strip())
    if common_path.name == ".git":
        return common_path.parent
    return None


def load_machine_env(repo: Path) -> dict[str, str]:
    merged: dict[str, str] = {}
    main_root = find_main_worktree_root(repo)
    if main_root is not None and main_root.resolve() != repo.resolve():
        merged.update(parse_env_file(main_root / ".env.local"))
    merged.update(parse_env_file(repo / ".env.local"))
    merged.update(os.environ)
    return merged


@contextlib.contextmanager
def acquire_build_lock(lock_path: Path, timeout_sec: float = BUILD_LOCK_TIMEOUT_SEC) -> Iterator[None]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = lock_path.open("a+b")
    try:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        deadline = time.monotonic() + timeout_sec
        while True:
            try:
                state_mod._lock_fd(handle.fileno())
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Timed out waiting for build lock {lock_path}") from exc
                time.sleep(0.5)
        try:
            yield
        finally:
            state_mod._unlock_fd(handle.fileno())
    finally:
        handle.close()


def refresh_lease_heartbeat(config_path: Path, state_override: str | None, pr: int, lease_token: str | None) -> None:
    if not lease_token:
        return
    argv = ["heartbeat", "--config", str(config_path), "--pr", str(pr), "--lease-token", lease_token]
    if state_override:
        argv.extend(["--state", state_override])
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = state_mod.main(argv)
    if rc != 0:
        raise RuntimeError(f"Lease heartbeat for PR #{pr} failed with exit code {rc}; aborting release operation.")
    raw = buf.getvalue().strip()
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Lease heartbeat for PR #{pr} returned malformed JSON; aborting release operation.") from exc
    if not isinstance(payload, dict) or payload.get("refreshed") is not True:
        reason = payload.get("reason", "unknown") if isinstance(payload, dict) else "invalid_payload"
        raise RuntimeError(f"Lease ownership lost for PR #{pr} (reason={reason}); aborting release operation.")


def sync_windows_mirror(repo: Path, mirror_dir: Path, ddc_dir: Path | None) -> None:
    mirror_dir.mkdir(parents=True, exist_ok=True)
    if ddc_dir is not None:
        ddc_dir.mkdir(parents=True, exist_ok=True)
    robocopy = shutil.which("robocopy.exe") or shutil.which("robocopy")
    if not robocopy:
        raise RuntimeError("robocopy.exe not found; cannot sync Windows NTFS build mirror")
    cmd = [
        robocopy,
        str(repo),
        str(mirror_dir),
        "/MIR",
        "/MT:16",
        "/R:2",
        "/W:2",
        "/NFL",
        "/NDL",
        "/NJH",
        "/NJS",
        "/NP",
        "/FFT",
        "/XD",
        "Binaries",
        "Intermediate",
        "Saved",
        "DerivedDataCache",
        ".git",
        ".venv",
        ".pi",
        ".vs",
        ".idea",
        "__pycache__",
        "/XF",
        ".env.local",
    ]
    run_cmd(cmd, timeout=MIRROR_TIMEOUT_SEC, allowed_codes=frozenset(range(8)))


def resolve_ue_uat(env_map: dict[str, str]) -> Path:
    uat_raw = env_map.get("UE_UAT", "").strip()
    if uat_raw:
        uat = Path(uat_raw)
        if uat.is_file():
            return uat
    ue_root = env_map.get("UE_ROOT", "").strip()
    if ue_root:
        candidate = Path(ue_root) / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("UE_UAT / UE_ROOT not configured or RunUAT.bat not found in environment or .env.local")


def is_transient_ubt_lock_error(message: str) -> bool:
    low = message.lower()
    if any(marker in low for marker in UBT_LOCK_MARKERS):
        return True
    if "being used by another process" in low and UBT_LOCK_CONTEXT_RE.search(message):
        return True
    return False


def run_ue_build_cook_run(
    uat_path: Path,
    project_file: Path,
    stage_dir: Path,
    platform: str,
    client_config: str,
    ddc_dir: Path | None,
    max_retries: int = 2,
    retry_delay_sec: float = 15.0,
    on_retry: Callable[[], None] | None = None,
) -> float:
    uat_args = [
        "BuildCookRun",
        f"-project={project_file}",
        "-noP4",
        f"-platform={platform}",
        f"-clientconfig={client_config}",
        "-build",
        "-cook",
        "-stage",
        "-pak",
        "-iostore",
        "-unattended",
        "-utf8output",
        f"-stagingdirectory={stage_dir}",
    ]
    if client_config == "Shipping":
        uat_args.append("-nodebuginfo")

    cmd = ["cmd.exe", "/d", "/c", str(uat_path), *uat_args] if os.name == "nt" else [str(uat_path), *uat_args]
    run_env = dict(os.environ)
    if ddc_dir is not None:
        run_env["UE-LocalDataCachePath"] = str(ddc_dir)

    attempts = max(0, int(max_retries)) + 1
    started = time.monotonic()
    for attempt in range(attempts):
        if stage_dir.exists():
            shutil.rmtree(stage_dir)
        stage_dir.mkdir(parents=True, exist_ok=True)
        try:
            run_cmd(cmd, env=run_env, timeout=BUILD_TIMEOUT_SEC)
            return round(time.monotonic() - started, 2)
        except RuntimeError as exc:
            inspect_text = getattr(exc, "full_output", "") or str(exc)
            if attempt < attempts - 1 and is_transient_ubt_lock_error(inspect_text):
                if on_retry is not None:
                    on_retry()
                delay = max(0.0, float(retry_delay_sec)) * (attempt + 1)
                if delay > 0.0:
                    time.sleep(delay)
                continue
            raise
    raise RuntimeError("Unreachable: UE build retry loop terminated unexpectedly")


def locate_staged_windows_root(stage_dir: Path) -> Path:
    for candidate in (stage_dir / "Windows", stage_dir / "WindowsNoEditor", stage_dir):
        if (candidate / "Engine").is_dir() or any(candidate.glob("*.exe")):
            return candidate
    raise FileNotFoundError(f"Packaged Windows output folder not found under {stage_dir}")


def stage_release_notices(repo: Path, package_root: Path) -> None:
    notices_src = repo / "Build" / "Notices" / "NOTICES.txt"
    tp_src = repo / "Build" / "Notices" / "ThirdPartyNotices"
    if not notices_src.is_file() or not tp_src.is_dir():
        raise FileNotFoundError("Build/Notices/NOTICES.txt or Build/Notices/ThirdPartyNotices/ missing")
    shutil.copy2(notices_src, package_root / "NOTICES.txt")
    tp_dst = package_root / "ThirdPartyNotices"
    if tp_dst.exists():
        shutil.rmtree(tp_dst)
    shutil.copytree(tp_src, tp_dst)


def create_release_zip(
    package_root: Path,
    zip_path: Path,
    folder_prefix: str,
    *,
    verify_fn: Callable[[Path], list[str]] | None = None,
) -> None:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{zip_path.name}-", suffix=".tmp", dir=str(zip_path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with zipfile.ZipFile(
            tmp_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1, allowZip64=True
        ) as zf:
            for item in sorted(package_root.rglob("*")):
                if item.is_file():
                    rel = item.relative_to(package_root).as_posix()
                    arcname = f"{folder_prefix}/{rel}"
                    if item.suffix.lower() in INCOMPRESSIBLE_EXTS:
                        zf.write(item, arcname, compress_type=zipfile.ZIP_STORED)
                    else:
                        zf.write(item, arcname, compress_type=zipfile.ZIP_DEFLATED, compresslevel=1)
        if verify_fn is not None:
            zip_errors = verify_fn(tmp_path)
            if zip_errors:
                raise RuntimeError("Packaged release ZIP verification failed: " + "; ".join(zip_errors))
        state_mod.replace_with_retry(tmp_path, zip_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _read_utf8_zip_member(zf: zipfile.ZipFile, entry: str, errors: list[str]) -> str:
    try:
        raw = zf.read(entry)
    except KeyError:
        errors.append(f"Missing required archive entry: {entry}")
        return ""
    if not raw.strip():
        errors.append(f"Archive entry is empty: {entry}")
        return ""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"Invalid UTF-8 in {entry}: {exc}")
        return ""


def _check_ofl_clauses(text: str, entry: str, errors: list[str]) -> None:
    for clause in OFL_REQUIRED_CLAUSES:
        if clause not in text:
            errors.append(f"{entry}: missing SIL OFL 1.1 clause '{clause}'")


def verify_packaged_zip(
    zip_path: Path, folder_prefix: str, artifact_prefix: str, client_config: str
) -> list[str]:
    errors: list[str] = []
    if not zip_path.is_file():
        return [f"Release ZIP not found: {zip_path}"]
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = [n.replace("\\", "/").lstrip("/") for n in zf.namelist()]
        name_set = set(names)
        prefix = f"{folder_prefix}/"

        exe_entry = f"{prefix}{artifact_prefix}.exe"
        if exe_entry not in name_set:
            errors.append(f"Missing executable entry: {exe_entry}")
        if client_config == "Shipping":
            pdbs = [n for n in names if n.lower().endswith(".pdb")]
            if pdbs:
                errors.append(f"Shipping archive contains {len(pdbs)} .pdb file(s): {pdbs[0]}")

        notices_text = _read_utf8_zip_member(zf, f"{prefix}NOTICES.txt", errors)
        body_text = _read_utf8_zip_member(zf, f"{prefix}ThirdPartyNotices/MurimBody-OFL-1.1.txt", errors)
        display_text = _read_utf8_zip_member(zf, f"{prefix}ThirdPartyNotices/MurimDisplay-OFL-1.1.txt", errors)

        if notices_text:
            _check_ofl_clauses(notices_text, f"{prefix}NOTICES.txt", errors)
            for token in ("FreeType", "Source Sans 3", "2023 Adobe", "Kaisei Tokumin"):
                if token not in notices_text:
                    errors.append(f"NOTICES.txt missing token '{token}'")
        if body_text:
            _check_ofl_clauses(body_text, "MurimBody-OFL-1.1.txt", errors)
            for token in ("Source Sans 3", "2023 Adobe"):
                if token not in body_text:
                    errors.append(f"MurimBody-OFL-1.1.txt missing token '{token}'")
        if display_text:
            _check_ofl_clauses(display_text, "MurimDisplay-OFL-1.1.txt", errors)
            for token in ("Kaisei Tokumin", "2020 The Kaisei Project Authors"):
                if token not in display_text:
                    errors.append(f"MurimDisplay-OFL-1.1.txt missing token '{token}'")
    return errors


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def resolve_pr_title(repository: str, pr_number: int, explicit_title: str | None) -> str:
    if explicit_title and explicit_title.strip():
        return explicit_title.strip()
    if not repository:
        return ""
    try:
        proc = run_cmd(
            ["gh", "pr", "view", str(pr_number), "--repo", repository, "--json", "title", "--jq", ".title"],
            timeout=30,
        )
        return proc.stdout.strip()
    except (RuntimeError, subprocess.TimeoutExpired):
        return ""


def build_release_title(tag_name: str, raw_title: str | None, pr_number: int) -> str:
    cleaned = state_mod.sanitize_inline_text(raw_title or "")
    cleaned = PR_TITLE_PREFIX_RE.sub("", cleaned).strip(" -—–:")
    if not cleaned:
        cleaned = f"PR #{pr_number}"
    return f"{tag_name} - {cleaned[:100]}"


def build_default_release_notes(
    tag_name: str,
    release_title: str,
    pr_number: int,
    commit_sha: str,
    client_config: str,
    zip_name: str,
    zip_size: int,
    sha256_hex: str,
) -> str:
    mib = zip_size / (1024 * 1024)
    return (
        f"## The Winds of Murim {release_title}\n\n"
        f"Win64 {client_config} build from `main` (`{commit_sha}`) published by the automated Release Pipeline "
        f"after PR #{pr_number} passed deterministic quality gates and the 3-seat cold review council.\n\n"
        "### Verification\n"
        "- **Release Pipeline:** Deterministic quality gates (`PASS`) and 3-seat cold code review council (`0` confirmed blockers).\n"
        "- **Release Package:** T-TOOL-06 third-party notices verified (`NOTICES.txt`, `ThirdPartyNotices/`), "
        "0 `.pdb` symbols included.\n\n"
        "### Assets\n"
        f"- `{zip_name}` ({mib:,.1f} MiB)\n"
        f"- SHA-256 `{sha256_hex}`\n"
    )


def resolve_merge_commit(repo: Path, repository: str, base_branch: str, pr_number: int, explicit_commit: str | None) -> str:
    if explicit_commit:
        if not state_mod.is_valid_sha(explicit_commit):
            raise ValueError(f"Invalid --commit SHA: {explicit_commit}")
        return explicit_commit
    out = run_cmd(
        ["gh", "pr", "view", str(pr_number), "--repo", repository, "--json", "mergeCommit", "--jq", ".mergeCommit.oid"]
    ).stdout.strip()
    if state_mod.is_valid_sha(out):
        return out
    fallback = run_cmd(["git", "-C", str(repo), "rev-parse", "--verify", f"origin/{base_branch}^{{commit}}"]).stdout.strip()
    if not state_mod.is_valid_sha(fallback):
        raise RuntimeError(f"Could not resolve merge commit SHA for PR #{pr_number}")
    return fallback


def prepare_merge_checkout(repo: Path, base_branch: str, commit_sha: str, expected_version: str) -> None:
    if not state_mod.is_safe_ref_name(base_branch):
        raise ValueError(f"Unsafe base branch: {base_branch}")
    if not state_mod.is_valid_sha(commit_sha):
        raise ValueError(f"Invalid commit SHA: {commit_sha}")
    status = run_cmd(["git", "-C", str(repo), "status", "--porcelain"]).stdout.strip()
    if status:
        raise RuntimeError("Working tree is not clean before release checkout")
    run_cmd(["git", "-C", str(repo), "fetch", "origin", "--", base_branch], timeout=120)
    run_cmd(["git", "-C", str(repo), "merge-base", "--is-ancestor", commit_sha, f"origin/{base_branch}"])
    run_cmd(["git", "-C", str(repo), "checkout", "--detach", commit_sha], timeout=120)

    lfs_check = subprocess.run(
        ["git", "-C", str(repo), "lfs", "version"],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    if lfs_check.returncode == 0:
        run_cmd(["git", "-C", str(repo), "lfs", "pull"], timeout=MIRROR_TIMEOUT_SEC)

    actual_ver = read_version_file(repo)
    actual_ini = read_default_game_ini_version(repo)
    expected = format_semver(parse_semver(expected_version))
    if actual_ver != expected or actual_ini != expected:
        raise RuntimeError(
            f"Merged commit {commit_sha[:10]} version mismatch: VERSION={actual_ver}, "
            f"DefaultGame.ini={actual_ini}, expected={expected}"
        )


def publish_github_release(
    repository: str,
    tag_name: str,
    commit_sha: str,
    release_title: str,
    notes_text: str,
    zip_path: Path,
    sha256_path: Path,
    draft: bool,
    prerelease: bool,
) -> str:
    exists = subprocess.run(
        ["gh", "release", "view", tag_name, "--repo", repository],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=30,
    )
    if exists.returncode == 0:
        raise RuntimeError(f"GitHub release {tag_name} already exists in {repository}; refusing to overwrite")

    fd, tmp_notes = tempfile.mkstemp(prefix="murim-release-notes-", suffix=".md")
    notes_path = Path(tmp_notes)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(notes_text)
        cmd = [
            "gh",
            "release",
            "create",
            tag_name,
            str(zip_path),
            str(sha256_path),
            "--repo",
            repository,
            "--target",
            commit_sha,
            "--title",
            release_title,
            "--notes-file",
            str(notes_path),
        ]
        if draft:
            cmd.append("--draft")
        if prerelease:
            cmd.append("--prerelease")
        proc = run_cmd(cmd, timeout=UPLOAD_TIMEOUT_SEC)
    finally:
        notes_path.unlink(missing_ok=True)

    for line in reversed(proc.stdout.splitlines()):
        stripped = line.strip()
        if stripped.startswith("https://"):
            return stripped
    return run_cmd(
        ["gh", "release", "view", tag_name, "--repo", repository, "--json", "url", "--jq", ".url"]
    ).stdout.strip()


def _print_skip_build_plan(rel_cfg: dict[str, Any], changed_count: int) -> int:
    print(
        json.dumps(
            {
                "shouldMerge": True,
                "mergeMethod": rel_cfg["mergeMethod"],
                "shouldBuildRelease": False,
                "reason": "no_game_or_build_files_changed",
                "matchedPaths": [],
                "changedPathCount": changed_count,
            },
            indent=2,
        )
    )
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    config = state_mod.load_json(Path(args.config))
    rel_cfg = get_release_config(config)
    repo = Path(args.repo).resolve()
    repository = str(config.get("project", {}).get("repository", ""))

    if not rel_cfg["enabled"] or not rel_cfg["mergeOnPass"]:
        print(
            json.dumps(
                {
                    "shouldMerge": False,
                    "mergeMethod": rel_cfg["mergeMethod"],
                    "shouldBuildRelease": False,
                    "reason": "release_stage_disabled",
                },
                indent=2,
            )
        )
        return 0

    if not state_mod.is_safe_ref_name(args.base):
        raise ValueError(f"Unsafe base ref: {args.base}")
    if not state_mod.is_safe_ref_name(args.head):
        raise ValueError(f"Unsafe head ref: {args.head}")

    include_remote = not args.skip_remote_check
    if not include_remote or not rel_cfg["buildAndReleaseOnGameChanges"]:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            fut_changed = pool.submit(get_changed_files, repo, args.base, args.head)
            fut_existing = pool.submit(
                collect_existing_versions, repo, repository, rel_cfg["tagPrefix"], include_remote
            )
            changed = fut_changed.result()
            matched = match_build_paths(changed, rel_cfg)
            if rel_cfg["buildAndReleaseOnGameChanges"] and not matched:
                try:
                    fut_existing.result()
                except Exception:
                    pass
                return _print_skip_build_plan(rel_cfg, len(changed))
            current_ver = read_version_file(repo)
            ini_ver = read_default_game_ini_version(repo)
            existing = fut_existing.result()
    else:
        changed = get_changed_files(repo, args.base, args.head)
        matched = match_build_paths(changed, rel_cfg)
        if not matched:
            return _print_skip_build_plan(rel_cfg, len(changed))
        current_ver = read_version_file(repo)
        ini_ver = read_default_game_ini_version(repo)
        existing = collect_existing_versions(repo, repository, rel_cfg["tagPrefix"], include_remote)
    should_build, target_ver, needs_bump, reason = select_target_version(
        current_ver, ini_ver, existing, rel_cfg["autoBumpPatch"]
    )
    tag_name = f"{rel_cfg['tagPrefix']}{target_ver}"
    artifact_name = f"{rel_cfg['artifactPrefix']}-{tag_name}-win64.zip"
    payload = {
        "shouldMerge": True,
        "mergeMethod": rel_cfg["mergeMethod"],
        "shouldBuildRelease": should_build,
        "reason": reason,
        "matchedPaths": matched,
        "changedPathCount": len(changed),
        "currentVersion": current_ver,
        "defaultGameIniVersion": ini_ver,
        "targetVersion": target_ver,
        "tagName": tag_name,
        "needsVersionBump": needs_bump,
        "artifactName": artifact_name,
        "sha256Name": f"{artifact_name}.sha256",
    }
    print(json.dumps(payload, indent=2))
    return 0


def cmd_bump_version(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    version = format_semver(parse_semver(args.version))
    modified = write_version_files(repo, version)
    print(json.dumps({"version": version, "modifiedFiles": modified}, indent=2))
    return 0


def resolve_output_dir(env_map: dict[str, str], mirror_dir: Path | None, override: str | None) -> Path:
    if override:
        return Path(override).expanduser().resolve()
    env_out = env_map.get("TWOM_RELEASE_OUT_DIR", "").strip()
    if env_out:
        return Path(env_out).expanduser().resolve()
    if mirror_dir is not None:
        return mirror_dir.parent.resolve()
    return Path("~/.t3/murim-releases").expanduser().resolve()


def cmd_build_and_release(args: argparse.Namespace) -> int:
    cfg_path = Path(args.config).resolve()
    config = state_mod.load_json(cfg_path)
    rel_cfg = get_release_config(config)
    repo = Path(args.repo).resolve()
    repository = str(config.get("project", {}).get("repository", ""))
    base_branch = str(args.base or config.get("project", {}).get("defaultBase", "main"))
    version = format_semver(parse_semver(args.version))
    tag_name = f"{rel_cfg['tagPrefix']}{version}"
    folder_prefix = f"{rel_cfg['artifactPrefix']}-{tag_name}-win64"
    zip_name = f"{folder_prefix}.zip"

    env_map = load_machine_env(repo)
    uat_path = resolve_ue_uat(env_map)
    mirror_raw = env_map.get("TWOM_WIN_MIRROR_DIR", "").strip()
    mirror_dir = Path(mirror_raw) if (rel_cfg["useWinMirror"] and mirror_raw) else None
    ddc_raw = env_map.get("TWOM_UE_DDC_DIR", "").strip()
    ddc_dir = Path(ddc_raw) if ddc_raw else None
    out_dir = resolve_output_dir(env_map, mirror_dir, args.output_dir)
    stage_dir = out_dir / f"stage-{tag_name}-ship"
    zip_path = out_dir / zip_name
    sha256_path = out_dir / f"{zip_name}.sha256"
    lock_path = Path(rel_cfg["buildLockFile"]).expanduser()

    commit_sha = resolve_merge_commit(repo, repository, base_branch, args.pr, args.commit)
    with acquire_build_lock(lock_path):
        refresh_lease_heartbeat(cfg_path, args.state, args.pr, args.lease_token)
        prepare_merge_checkout(repo, base_branch, commit_sha, version)

        if mirror_dir is not None:
            sync_windows_mirror(repo, mirror_dir, ddc_dir)
            project_file = mirror_dir / f"{rel_cfg['artifactPrefix']}.uproject"
        else:
            project_file = repo / f"{rel_cfg['artifactPrefix']}.uproject"

        refresh_lease_heartbeat(cfg_path, args.state, args.pr, args.lease_token)
        build_sec = run_ue_build_cook_run(
            uat_path,
            project_file,
            stage_dir,
            rel_cfg["platform"],
            rel_cfg["clientConfig"],
            ddc_dir,
            on_retry=lambda: refresh_lease_heartbeat(cfg_path, args.state, args.pr, args.lease_token),
        )
        refresh_lease_heartbeat(cfg_path, args.state, args.pr, args.lease_token)

        pkg_root = locate_staged_windows_root(stage_dir)
        stage_release_notices(repo, pkg_root)
        create_release_zip(
            pkg_root,
            zip_path,
            folder_prefix,
            verify_fn=lambda candidate: verify_packaged_zip(
                candidate, folder_prefix, rel_cfg["artifactPrefix"], rel_cfg["clientConfig"]
            ),
        )

        sha256_hex = compute_sha256(zip_path)
        state_mod.atomic_write_text(sha256_path, f"{sha256_hex}  {zip_name}\n")

        raw_title = resolve_pr_title(repository, args.pr, args.title)
        release_title = build_release_title(tag_name, raw_title, args.pr)
        if args.notes_file:
            notes_text = Path(args.notes_file).read_text(encoding="utf-8")
        else:
            notes_text = build_default_release_notes(
                tag_name,
                release_title,
                args.pr,
                commit_sha,
                rel_cfg["clientConfig"],
                zip_name,
                zip_path.stat().st_size,
                sha256_hex,
            )

        release_url = ""
        lease_warning: str | None = None
        if not args.skip_release:
            refresh_lease_heartbeat(cfg_path, args.state, args.pr, args.lease_token)
            release_url = publish_github_release(
                repository,
                tag_name,
                commit_sha,
                release_title,
                notes_text,
                zip_path,
                sha256_path,
                rel_cfg["draft"],
                rel_cfg["prerelease"],
            )
            try:
                refresh_lease_heartbeat(cfg_path, args.state, args.pr, args.lease_token)
            except (RuntimeError, OSError, subprocess.SubprocessError, ValueError) as exc:
                lease_warning = str(exc)

    result: dict[str, Any] = {
        "tagName": tag_name,
        "version": version,
        "mergeCommitSha": commit_sha,
        "buildDurationSec": build_sec,
        "stageDir": str(stage_dir),
        "zipPath": str(zip_path),
        "zipSizeBytes": zip_path.stat().st_size,
        "sha256": sha256_hex,
        "sha256Path": str(sha256_path),
        "noticeCheckPassed": True,
        "releaseUrl": release_url,
    }
    if lease_warning is not None:
        result["leaseWarning"] = lease_warning
    print(json.dumps(result, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Post-PASS merge planning, Win64 Shipping build, and GitHub release.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="Determine merge, build/release eligibility, and target version.")
    p_plan.add_argument("--config", default=".agents/orchestrator.json")
    p_plan.add_argument("--repo", default=".")
    p_plan.add_argument("--base", default="origin/main")
    p_plan.add_argument("--head", default="HEAD")
    p_plan.add_argument("--skip-remote-check", action="store_true")
    p_plan.set_defaults(func=cmd_plan)

    p_bump = sub.add_parser("bump-version", help="Sync VERSION and Config/DefaultGame.ini ProjectVersion.")
    p_bump.add_argument("--repo", default=".")
    p_bump.add_argument("--version", required=True)
    p_bump.set_defaults(func=cmd_bump_version)

    p_rel = sub.add_parser("build-and-release", help="Build Win64 Shipping archive and publish GitHub Release.")
    p_rel.add_argument("--config", default=".agents/orchestrator.json")
    p_rel.add_argument("--state", default=None)
    p_rel.add_argument("--repo", default=".")
    p_rel.add_argument("--base", default=None)
    p_rel.add_argument("--pr", type=int, required=True)
    p_rel.add_argument("--commit", default=None)
    p_rel.add_argument("--version", required=True)
    p_rel.add_argument("--title", default="")
    p_rel.add_argument("--notes-file", default=None)
    p_rel.add_argument("--output-dir", default=None)
    p_rel.add_argument("--lease-token", default=None)
    p_rel.add_argument("--skip-release", action="store_true")
    p_rel.set_defaults(func=cmd_build_and_release)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
