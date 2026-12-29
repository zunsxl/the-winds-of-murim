#!/usr/bin/env python3
"""Plan, version, build and publish a Win64 Shipping release of a merged PR. Run on the owner's request."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import concurrent.futures
import contextlib
import hashlib
import json
import os
import queue
import re
import shutil
import socket
import struct
import subprocess
import tempfile
import threading
import time
import uuid
import zipfile
import zlib
from pathlib import Path
from typing import Any, Callable, Iterator

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import release_pipeline_state as state_mod

SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
INI_SECTION_RE = re.compile(r"^\s*\[(.+?)\]\s*$")
INI_VERSION_RE = re.compile(r"^(\s*ProjectVersion\s*=\s*)([^\s#;]+)(.*)$")
MAPS_TO_COOK_RE = re.compile(r'^\s*\+MapsToCook\s*=\s*\([^)]*FilePath\s*=\s*"([^"]+)"')
ENV_LINE_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$")
PR_TITLE_PREFIX_RE = re.compile(r"^v?\d+\.\d+\.\d+\s*[-—–:]\s*", re.IGNORECASE)

DEFAULT_BUILD_PREFIXES = ("Source/", "Content/", "Config/", "Build/")
DEFAULT_BUILD_EXACT = ("VERSION", "TheWindsOfMurim.uproject")
DEFAULT_BUILD_LOCK = "~/.t3/murim-win64-release-build.lock"
BUILD_TIMEOUT_SEC = 3600
MIRROR_TIMEOUT_SEC = 900
UPLOAD_TIMEOUT_SEC = 1800
BUILD_LOCK_TIMEOUT_SEC = 1800.0
ZIP_BUFFER_SIZE = 8 * 1024 * 1024
ZIP_COPY_CHUNK_SIZE = 8 * 1024 * 1024
ZIP64_LIMIT = 0xFFFFFFFF
ZIP64_SENTINEL = 0xFFFFFFFF
CHUNK_DIGEST_SIZE = 64 * 1024 * 1024
UBA_CACHE_DEFAULT_PORT = 1347
UBA_CACHE_CAPACITY_GB = 20
LFS_BUILD_INCLUDE = "Content/**,Build/**,Source/**,Config/**"
RELEASE_RECEIPT_REL = Path("Saved") / "Crossings" / "release_build_receipt.json"
COOK_STAMP_REL = Path("Saved") / "Crossings" / "release_cook_stamp.json"
STAGE_CACHE_REL = Path("Saved") / "Crossings" / "last_staged_windows"
COOK_STORE_REL = Path("Saved") / "Cooked" / "Windows" / "ue.projectstore"
COOK_PROVENANCE_META_FILES: tuple[str, ...] = (
    "AssetRegistry.bin",
    "Metadata/CookMetadata.ucookmeta",
    "Metadata/zenfs.manifest",
    "Metadata/CookedSettings.txt",
    "Metadata/CookedIniVersion.txt",
    "Metadata/DevelopmentAssetRegistry.bin",
)

NON_BUILD_MIRROR_DIRS: tuple[str, ...] = (
    "ArtSource",
    "Staging",
    "docs",
    "tests",
    "output",
    "tools",
    "quality-gates",
    ".agents",
    ".claude",
    ".github",
)

INCOMPRESSIBLE_EXTS = frozenset(
    {
        ".ucas",
        ".pak",
        ".utoc",
        ".upipelinecache",
        ".ushaderbytecode",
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


def _cooked_maps_use_external_actors(repo: Path) -> bool:
    ini_path = repo / "Config" / "DefaultGame.ini"
    if not ini_path.is_file():
        return True
    in_section = False
    cooked_maps: list[str] = []
    for line in ini_path.read_text(encoding="utf-8", errors="replace").splitlines():
        sec = INI_SECTION_RE.match(line)
        if sec:
            in_section = sec.group(1).strip() == "/Script/UnrealEd.ProjectPackagingSettings"
            continue
        if not in_section:
            continue
        stripped = line.strip()
        if stripped.lower().startswith("bcookall=") and stripped.split("=", 1)[1].strip().lower() == "true":
            return True
        match = MAPS_TO_COOK_RE.match(line)
        if match:
            cooked_maps.append(match.group(1).strip())
    if not cooked_maps:
        return True
    ext_actors_root = repo / "Content" / "__ExternalActors__"
    ext_objects_root = repo / "Content" / "__ExternalObjects__"
    for raw_path in cooked_maps:
        clean = raw_path.strip().rstrip("/")
        if clean.lower().endswith(".umap"):
            clean = clean[:-5]
        map_name = clean.rsplit("/", 1)[-1]
        if not map_name:
            continue
        candidates = [
            ext_actors_root / "Maps" / map_name,
            ext_objects_root / "Maps" / map_name,
        ]
        if clean.startswith("/Game/"):
            rel_under_game = clean[len("/Game/") :]
            candidates.extend([ext_actors_root / rel_under_game, ext_objects_root / rel_under_game])
        if any(cand.is_dir() for cand in candidates):
            return True
    return False


def sync_windows_mirror(repo: Path, mirror_dir: Path, ddc_dir: Path | None) -> None:
    mirror_dir.mkdir(parents=True, exist_ok=True)
    if ddc_dir is not None:
        ddc_dir.mkdir(parents=True, exist_ok=True)
    robocopy = shutil.which("robocopy.exe") or shutil.which("robocopy")
    if not robocopy:
        raise RuntimeError("robocopy.exe not found; cannot sync Windows NTFS build mirror")
    # Anchor top-level non-build exclusions to `repo` so Windows case-insensitive `/XD`
    # does not exclude nested `Source/*/Private/Tests` directories.
    xd_dirs = [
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
        *(str(repo / name) for name in NON_BUILD_MIRROR_DIRS),
    ]
    if not _cooked_maps_use_external_actors(repo):
        xd_dirs.extend(["__ExternalActors__", "__ExternalObjects__"])
    cmd = [
        robocopy,
        str(repo),
        str(mirror_dir),
        "/MIR",
        "/XJ",
        "/MT:32",
        "/R:2",
        "/W:2",
        "/NFL",
        "/NDL",
        "/NJH",
        "/NJS",
        "/NP",
        "/XD",
        *xd_dirs,
        "/XF",
        ".env.local",
        ".git",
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


def _read_engine_build_version_sha(uat_path: Path) -> str:
    candidates: list[Path] = []
    if len(uat_path.parents) >= 2:
        candidates.append(uat_path.parents[1] / "Build.version")
    candidates.append(uat_path.parent / "Build.version")
    if len(uat_path.parents) >= 4:
        candidates.append(uat_path.parents[3] / "Build.version")
    for cand in candidates:
        if cand.is_file():
            try:
                return hashlib.sha256(cand.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            except OSError:
                return ""
    return ""


def _shipping_debug_info_enabled() -> bool:
    return os.environ.get("TWOM_SHIPPING_DEBUG_INFO", "").strip() == "1"


def _editor_debug_info_enabled() -> bool:
    return os.environ.get("TWOM_EDITOR_DEBUG_INFO", "").strip() == "1"


def _compute_compression_config_digest(project_root: Path) -> str:
    parts: dict[str, str] = {}
    for rel in ("Config/DefaultGame.ini", "Config/DefaultEngine.ini"):
        path = project_root / rel
        if path.is_file():
            try:
                text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
                # Exclude ProjectVersion so version bumps keep reusing verified reference containers.
                if rel == "Config/DefaultGame.ini":
                    lines = [ln for ln in text.splitlines() if not INI_VERSION_RE.match(ln)]
                    text = "\n".join(lines) + ("\n" if lines else "")
                parts[rel] = hashlib.sha256(text.encode("utf-8")).hexdigest()
            except OSError:
                return ""
    return hashlib.sha256(json.dumps(parts, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _compute_source_build_digest(project_root: Path, uat_path: Path) -> str:
    source_dir = project_root / "Source"
    uproject_path = project_root / "TheWindsOfMurim.uproject"
    if not source_dir.is_dir() or not uproject_path.is_file():
        return ""
    try:
        project_version = read_default_game_ini_version(project_root)
        source_hashes: dict[str, str] = {}
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                rel = path.relative_to(project_root).as_posix()
                source_hashes[rel] = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if not source_hashes:
            return ""
        uproject_sha = hashlib.sha256(uproject_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    except (OSError, ValueError):
        return ""
    payload = {
        "schema": 2,
        "sourceFiles": source_hashes,
        "uprojectSha256": uproject_sha,
        "projectVersion": project_version,
        "engineBuildVersionSha256": _read_engine_build_version_sha(uat_path),
        "shippingDebugInfo": _shipping_debug_info_enabled(),
        "editorDebugInfo": _editor_debug_info_enabled(),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _compute_editor_modules_digest(project_root: Path) -> str:
    bin_dir = project_root / "Binaries" / "Win64"
    modules_path = bin_dir / "UnrealEditor.modules"
    if not modules_path.is_file():
        return ""
    try:
        raw_bytes = modules_path.read_bytes()
        data = json.loads(raw_bytes.decode("utf-8"))
        listed = data.get("Modules")
        if not isinstance(listed, dict) or not {"MurimCore", "MurimGame"} <= set(listed.keys()):
            return ""
        bin_resolved = bin_dir.resolve()
        dll_hashes: dict[str, str] = {}
        for mod_name, rel_dll in sorted(listed.items()):
            if not isinstance(mod_name, str) or not isinstance(rel_dll, str) or not rel_dll.strip():
                return ""
            dll_path = (bin_dir / rel_dll).resolve()
            if bin_resolved not in dll_path.parents or not dll_path.is_file():
                return ""
            dll_hashes[mod_name] = compute_sha256(dll_path)
    except (OSError, ValueError, TypeError):
        return ""
    payload = {
        "modulesFileSha256": hashlib.sha256(raw_bytes).hexdigest(),
        "dlls": dll_hashes,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _compute_target_binary_digest(project_root: Path, artifact_prefix: str, client_config: str) -> str:
    exe_name = (
        f"{artifact_prefix}.exe"
        if client_config == "Development"
        else f"{artifact_prefix}-Win64-{client_config}.exe"
    )
    exe_path = project_root / "Binaries" / "Win64" / exe_name
    if not exe_path.is_file():
        return ""
    try:
        return compute_sha256(exe_path)
    except OSError:
        return ""


def _git_clean_ls_tree(repo: Path, commit_sha: str, paths: tuple[str, ...]) -> list[str] | None:
    if not state_mod.is_valid_sha(commit_sha):
        return None
    try:
        head_sha = run_cmd(["git", "-C", str(repo), "rev-parse", "HEAD"], timeout=30).stdout.strip()
        if head_sha.lower() != commit_sha.lower():
            return None
        if run_cmd(["git", "-C", str(repo), "status", "--porcelain"], timeout=30).stdout.strip():
            return None
        return run_cmd(
            [
                "git",
                "-C",
                str(repo),
                "-c",
                "core.quotepath=false",
                "ls-tree",
                "-r",
                "--full-tree",
                commit_sha,
                "--",
                *paths,
            ],
            timeout=60,
        ).stdout.splitlines()
    except (RuntimeError, subprocess.TimeoutExpired, OSError):
        return None


def _compute_cook_and_stage_digests(repo: Path, commit_sha: str) -> tuple[str, str]:
    """Compute cook-inputs and stage-inputs digests in a single git ls-tree pass."""
    listed = _git_clean_ls_tree(
        repo,
        commit_sha,
        ("Content", "Build", "Config", "Source", "TheWindsOfMurim.uproject"),
    )
    if listed is None:
        return "", ""
    cook_entries: list[str] = []
    stage_entries: list[str] = []
    for line in listed:
        if not line:
            continue
        parts = line.split("\t", 1)
        rel = parts[1] if len(parts) == 2 else ""
        if rel.startswith("Build/"):
            if not rel.startswith("Build/Notices/"):
                stage_entries.append(line)
            if rel.startswith("Build/Windows/PipelineCaches/"):
                cook_entries.append(line)
            continue
        if rel.startswith("Content/Data/"):
            continue
        cook_entries.append(line)
    cook_digest = hashlib.sha256("\n".join(cook_entries).encode("utf-8")).hexdigest() if cook_entries else ""
    stage_payload = "\n".join(stage_entries) if stage_entries else "empty-stage-build-inputs"
    stage_digest = hashlib.sha256(stage_payload.encode("utf-8")).hexdigest()
    return cook_digest, stage_digest


def _compute_cook_inputs_digest(repo: Path, commit_sha: str) -> str:
    return _compute_cook_and_stage_digests(repo, commit_sha)[0]


def _compute_stage_inputs_digest(repo: Path, commit_sha: str) -> str:
    """Hash all non-notice Build/ inputs (including Build/Windows/FileOpenOrder/GameOpenOrder.log)."""
    return _compute_cook_and_stage_digests(repo, commit_sha)[1]


def _compute_cook_output_provenance(project_root: Path, artifact_prefix: str) -> str:
    store_path = project_root / COOK_STORE_REL
    if not store_path.is_file():
        return ""
    cooked_root = store_path.parent
    candidates: list[tuple[str, Path]] = [("ue.projectstore", store_path)]
    proj_cooked = cooked_root / artifact_prefix
    for rel in COOK_PROVENANCE_META_FILES:
        cand = proj_cooked / rel
        if cand.is_file():
            candidates.append((f"{artifact_prefix}/{rel}", cand))
    meta: dict[str, list[Any]] = {}
    try:
        for key, path in candidates:
            st = path.stat()
            meta[key] = [st.st_size, st.st_mtime_ns, compute_sha256(path)]
    except OSError:
        return ""
    return hashlib.sha256(json.dumps(meta, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _read_cook_stamp_nonce(project_root: Path) -> str:
    stamp_path = project_root / COOK_STAMP_REL
    if not stamp_path.is_file():
        return ""
    try:
        data = state_mod.load_json(stamp_path)
    except (OSError, ValueError):
        return ""
    nonce = data.get("cookStampNonce") if isinstance(data, dict) else ""
    return nonce if isinstance(nonce, str) and nonce else ""


def _write_cook_stamp_nonce(project_root: Path, nonce: str) -> None:
    payload = {"schemaVersion": 1, "cookStampNonce": nonce, "updatedAtUtc": state_mod.utc_now_iso()}
    state_mod.atomic_write_text(project_root / COOK_STAMP_REL, json.dumps(payload, indent=2) + "\n")


def _load_build_receipt(project_root: Path) -> dict[str, Any]:
    receipt_path = project_root / RELEASE_RECEIPT_REL
    if not receipt_path.is_file():
        return {}
    try:
        return state_mod.load_json(receipt_path)
    except (OSError, ValueError):
        return {}


def _plan_incremental_build(
    repo: Path,
    project_root: Path,
    uat_path: Path,
    commit_sha: str,
    artifact_prefix: str,
    platform: str,
    client_config: str,
    *,
    force_build: bool,
    clean_cook: bool,
) -> dict[str, Any]:
    receipt = _load_build_receipt(project_root)
    source_digest = _compute_source_build_digest(project_root, uat_path)
    editor_digest = _compute_editor_modules_digest(project_root)
    target_digest = _compute_target_binary_digest(project_root, artifact_prefix, client_config)
    cook_digest, stage_digest = _compute_cook_and_stage_digests(repo, commit_sha)
    compression_digest = _compute_compression_config_digest(project_root)
    engine_ver_sha = _read_engine_build_version_sha(uat_path)
    cook_provenance = _compute_cook_output_provenance(project_root, artifact_prefix)
    stamp_nonce = _read_cook_stamp_nonce(project_root)

    same_platform = receipt.get("platform") == platform
    same_target_cfg = receipt.get("clientConfig") == client_config and receipt.get("artifactPrefix") == artifact_prefix
    source_matches = bool(source_digest) and same_platform and receipt.get("sourceDigest") == source_digest
    no_compile_editor = (
        (not force_build)
        and source_matches
        and bool(editor_digest)
        and receipt.get("editorModulesDigest") == editor_digest
    )
    skip_build = (
        no_compile_editor
        and same_target_cfg
        and bool(target_digest)
        and receipt.get("targetBinaryDigest") == target_digest
    )
    cook_matches = (
        bool(cook_digest)
        and same_platform
        and same_target_cfg
        and receipt.get("cookInputsDigest") == cook_digest
        and receipt.get("engineBuildVersionSha256", "") == engine_ver_sha
    )
    provenance_matches = (
        bool(cook_provenance)
        and receipt.get("cookOutputProvenance") == cook_provenance
        and bool(stamp_nonce)
        and receipt.get("cookStampNonce") == stamp_nonce
    )
    skip_cook = (not clean_cook) and no_compile_editor and cook_matches and provenance_matches
    return {
        "sourceDigest": source_digest,
        "editorModulesDigest": editor_digest,
        "targetBinaryDigest": target_digest,
        "cookDigest": cook_digest,
        "stageDigest": stage_digest,
        "compressionConfigDigest": compression_digest,
        "engineBuildVersionSha256": engine_ver_sha,
        "cookOutputProvenance": cook_provenance,
        "cookStampNonce": stamp_nonce if skip_cook else "",
        "noCompileEditor": no_compile_editor,
        "skipBuild": skip_build,
        "skipCook": skip_cook,
    }


def _hardlink_or_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def _chunk_sha256_slice(task: tuple[Path, int, int]) -> bytes:
    path, offset, length = task
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        stream.seek(offset)
        remaining = length
        while remaining > 0:
            block = stream.read(min(remaining, 4 * 1024 * 1024))
            if not block:
                break
            hasher.update(block)
            remaining -= len(block)
    return hasher.digest()


def _compute_parallel_file_digest(path: Path, pool: concurrent.futures.ThreadPoolExecutor) -> str:
    size = path.stat().st_size
    if size <= CHUNK_DIGEST_SIZE:
        return f"sha256:{compute_sha256(path)}"
    tasks = [(path, off, min(CHUNK_DIGEST_SIZE, size - off)) for off in range(0, size, CHUNK_DIGEST_SIZE)]
    digests = list(pool.map(_chunk_sha256_slice, tasks))
    root = hashlib.sha256(struct.pack("<QQ", size, CHUNK_DIGEST_SIZE) + b"".join(digests)).hexdigest()
    return f"csha256-v1:{root}"


def _hash_stage_files_parallel(items: list[tuple[str, Path]]) -> dict[str, str]:
    if not items:
        return {}
    workers = min(12, os.cpu_count() or 4)
    small: list[tuple[str, Path]] = []
    large: list[tuple[str, Path]] = []
    for rel, path in items:
        if path.stat().st_size > CHUNK_DIGEST_SIZE:
            large.append((rel, path))
        else:
            small.append((rel, path))
    results: dict[str, str] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        small_futs = {rel: pool.submit(compute_sha256, path) for rel, path in small}
        for rel, path in large:
            results[rel] = _compute_parallel_file_digest(path, pool)
        for rel, fut in small_futs.items():
            results[rel] = f"sha256:{fut.result()}"
    return results


def _stage_cache_signature(
    artifact_prefix: str,
    platform: str,
    client_config: str,
    source_digest: str,
    target_digest: str,
    cook_digest: str,
    stage_digest: str,
    compression_digest: str,
    engine_ver_sha: str,
) -> str:
    if not (source_digest and target_digest and cook_digest and stage_digest):
        return ""
    payload = {
        "schema": 2,
        "artifactPrefix": artifact_prefix,
        "platform": platform,
        "clientConfig": client_config,
        "sourceDigest": source_digest,
        "targetBinaryDigest": target_digest,
        "cookInputsDigest": cook_digest,
        "stageInputsDigest": stage_digest,
        "compressionConfigDigest": compression_digest,
        "engineBuildVersionSha256": engine_ver_sha,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _is_nonufs_data_or_notice(rel_posix: str, artifact_prefix: str) -> bool:
    data_prefix = f"{artifact_prefix}/Content/Data/"
    notices_prefix = f"{artifact_prefix}/Build/Notices/"
    return (
        rel_posix == "NOTICES.txt"
        or rel_posix.startswith("ThirdPartyNotices/")
        or rel_posix.startswith(data_prefix)
        or rel_posix.startswith(notices_prefix)
    )


def _cache_staged_windows(
    project_root: Path,
    stage_dir: Path,
    artifact_prefix: str,
    *,
    precomputed_digests: dict[str, str] | None = None,
) -> dict[str, Any]:
    try:
        staged_win = locate_staged_windows_root(stage_dir)
    except FileNotFoundError:
        return {}
    global_utoc = staged_win / artifact_prefix / "Content" / "Paks" / "global.utoc"
    if not global_utoc.is_file():
        return {}
    cache_root = project_root / STAGE_CACHE_REL
    if cache_root.exists():
        shutil.rmtree(cache_root)
    cache_root.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, list[int]] = {}
    file_digests: dict[str, str] = {}
    missing_items: list[tuple[str, Path]] = []
    for item in sorted(staged_win.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(staged_win).as_posix()
        if _is_nonufs_data_or_notice(rel, artifact_prefix):
            continue
        dst = cache_root / rel
        _hardlink_or_copy(item, dst)
        st = dst.stat()
        manifest[rel] = [st.st_size, st.st_mtime_ns]
        cached_digest = precomputed_digests.get(rel) if precomputed_digests else None
        if isinstance(cached_digest, str) and cached_digest:
            file_digests[rel] = cached_digest
        else:
            missing_items.append((rel, dst))
    if missing_items:
        file_digests.update(_hash_stage_files_parallel(missing_items))
    return {"manifest": manifest, "fileDigests": file_digests}


def _verify_stage_cache(cache_root: Path, stage_meta: Any, artifact_prefix: str) -> dict[str, list[int]] | None:
    if not isinstance(stage_meta, dict) or not cache_root.is_dir():
        return None
    manifest = stage_meta.get("manifest")
    file_digests = stage_meta.get("fileDigests")
    if not isinstance(manifest, dict) or not manifest or not isinstance(file_digests, dict):
        return None
    if set(manifest.keys()) != set(file_digests.keys()):
        return None
    if f"{artifact_prefix}/Content/Paks/global.utoc" not in manifest:
        return None
    actual_rels = {p.relative_to(cache_root).as_posix() for p in cache_root.rglob("*") if p.is_file()}
    if actual_rels != set(manifest.keys()):
        return None
    to_hash: list[tuple[str, Path]] = []
    for rel, expected in manifest.items():
        if not isinstance(rel, str) or not isinstance(expected, list) or len(expected) != 2:
            return None
        expected_digest = file_digests.get(rel)
        if not isinstance(expected_digest, str) or not expected_digest:
            return None
        cand = cache_root / rel
        if not cand.is_file():
            return None
        st = cand.stat()
        if st.st_size != expected[0] or st.st_mtime_ns != expected[1]:
            return None
        to_hash.append((rel, cand))
    try:
        actual_digests = _hash_stage_files_parallel(to_hash)
    except OSError:
        return None
    if actual_digests != file_digests:
        return None
    return manifest


def _refresh_nonufs_manifest(
    dst_win: Path,
    artifact_prefix: str,
    refresh_dirs: list[Path],
) -> None:
    manifest_path = dst_win / "Manifest_NonUFSFiles_Win64.txt"
    if not manifest_path.is_file():
        return
    refresh_prefixes = (
        f"{artifact_prefix}/Content/Data/",
        f"{artifact_prefix}/Build/Notices/",
    )
    kept = [
        line
        for line in manifest_path.read_text(encoding="utf-8", errors="replace").splitlines()
        if not line.replace("\\", "/").startswith(refresh_prefixes)
    ]
    for folder in refresh_dirs:
        if not folder.is_dir():
            continue
        for item in sorted(folder.rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(dst_win).as_posix()
            mtime = item.stat().st_mtime
            ms = int((mtime % 1.0) * 1000.0)
            stamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(mtime)) + f".{ms:03d}Z"
            kept.append(f"{rel}\t{stamp}")
    kept.sort()
    # Unlink first so writing never mutates the hardlinked cached manifest.
    manifest_path.unlink()
    manifest_path.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8", newline="\n")


def _try_fast_nonufs_stage_refresh(
    project_root: Path,
    stage_dir: Path,
    artifact_prefix: str,
    receipt: dict[str, Any],
    expected_sig: str,
    verified_manifest: dict[str, list[int]] | None = None,
) -> float | None:
    if not expected_sig or receipt.get("stageCacheSignature") != expected_sig:
        return None
    cache_root = project_root / STAGE_CACHE_REL
    manifest = (
        verified_manifest
        if verified_manifest is not None
        else _verify_stage_cache(cache_root, receipt.get("stageCacheMeta"), artifact_prefix)
    )
    if manifest is None:
        return None
    started = time.monotonic()
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    dst_win = stage_dir / "Windows"
    dst_win.mkdir(parents=True, exist_ok=True)
    for rel in sorted(manifest.keys()):
        _hardlink_or_copy(cache_root / rel, dst_win / rel)
    refresh_dirs: list[Path] = []
    for src_rel, dst_rel in (
        (Path("Content") / "Data", Path(artifact_prefix) / "Content" / "Data"),
        (Path("Build") / "Notices", Path(artifact_prefix) / "Build" / "Notices"),
    ):
        src_dir = project_root / src_rel
        dst_dir = dst_win / dst_rel
        if src_dir.is_dir():
            shutil.copytree(src_dir, dst_dir)
            refresh_dirs.append(dst_dir)
    _refresh_nonufs_manifest(dst_win, artifact_prefix, refresh_dirs)
    return round(time.monotonic() - started, 2)


def _save_build_receipt(
    project_root: Path,
    commit_sha: str,
    artifact_prefix: str,
    platform: str,
    client_config: str,
    build_plan: dict[str, Any],
    *,
    cook_stamp_nonce: str,
    stage_cache_meta: dict[str, Any] | None = None,
    recompute_outputs: bool = True,
) -> None:
    target_digest = (
        _compute_target_binary_digest(project_root, artifact_prefix, client_config)
        if recompute_outputs
        else str(build_plan.get("targetBinaryDigest") or "")
    )
    editor_digest = (
        _compute_editor_modules_digest(project_root)
        if recompute_outputs
        else str(build_plan.get("editorModulesDigest") or "")
    )
    cook_provenance = (
        _compute_cook_output_provenance(project_root, artifact_prefix)
        if recompute_outputs
        else str(build_plan.get("cookOutputProvenance") or "")
    )
    stage_sig = (
        _stage_cache_signature(
            artifact_prefix,
            platform,
            client_config,
            build_plan["sourceDigest"],
            target_digest,
            build_plan["cookDigest"],
            build_plan["stageDigest"],
            build_plan["compressionConfigDigest"],
            build_plan["engineBuildVersionSha256"],
        )
        if stage_cache_meta
        else ""
    )
    payload = {
        "schemaVersion": 2,
        "platform": platform,
        "clientConfig": client_config,
        "artifactPrefix": artifact_prefix,
        "commitSha": commit_sha,
        "sourceDigest": build_plan["sourceDigest"],
        "editorModulesDigest": editor_digest,
        "targetBinaryDigest": target_digest,
        "cookInputsDigest": build_plan["cookDigest"],
        "stageInputsDigest": build_plan["stageDigest"],
        "compressionConfigDigest": build_plan["compressionConfigDigest"],
        "engineBuildVersionSha256": build_plan["engineBuildVersionSha256"],
        "cookStampNonce": cook_stamp_nonce,
        "cookOutputProvenance": cook_provenance,
        "stageCacheSignature": stage_sig,
        "stageCacheMeta": stage_cache_meta or {},
        "updatedAtUtc": state_mod.utc_now_iso(),
    }
    state_mod.atomic_write_text(project_root / RELEASE_RECEIPT_REL, json.dumps(payload, indent=2) + "\n")


def _is_tcp_listening(host: str, port: int, timeout: float = 0.15) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def ensure_uba_cache_service(uat_path: Path, ddc_dir: Path | None) -> str:
    if os.name != "nt" or ddc_dir is None or os.environ.get("TWOM_DISABLE_UBA_CACHE") == "1":
        return ""
    if len(uat_path.parents) < 3:
        return ""
    cache_exe = (
        uat_path.parents[2]
        / "Binaries"
        / "Win64"
        / "UnrealBuildAccelerator"
        / "x64"
        / "UbaCacheService.exe"
    )
    if not cache_exe.is_file():
        return ""
    try:
        port = int(os.environ.get("TWOM_UBA_CACHE_PORT", str(UBA_CACHE_DEFAULT_PORT)))
    except ValueError:
        port = UBA_CACHE_DEFAULT_PORT
    host = "127.0.0.1"
    endpoint = f"{host}:{port}"
    if _is_tcp_listening(host, port):
        return endpoint
    cache_dir = ddc_dir / "UbaCache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        subprocess.Popen(
            [
                str(cache_exe),
                f"-dir={cache_dir}",
                f"-port={endpoint}",
                f"-capacity={UBA_CACHE_CAPACITY_GB}",
                "-notips",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
            close_fds=True,
        )
    except OSError:
        return ""
    deadline = time.monotonic() + 2.5
    while time.monotonic() < deadline:
        if _is_tcp_listening(host, port, timeout=0.1):
            return endpoint
        time.sleep(0.1)
    return ""


def _has_warm_zen_ddc(ddc_dir: Path | None) -> bool:
    if ddc_dir is None:
        return False
    ns_dir = ddc_dir / "Zen" / "cache" / "ns_ue.ddc"
    if not ns_dir.is_dir():
        return False
    try:
        return any(ns_dir.iterdir())
    except OSError:
        return False


def _asset_registry_cache_dir(project_file: Path, ddc_dir: Path | None) -> Path | None:
    if ddc_dir is None or not ddc_dir.is_absolute():
        return None
    key = hashlib.sha256(str(project_file.resolve()).lower().encode("utf-8")).hexdigest()[:12]
    ar_dir = ddc_dir / "AssetRegistry" / key
    if " " in str(ar_dir):
        return None
    return ar_dir


def _build_uat_args(
    project_file: Path,
    stage_dir: Path,
    platform: str,
    client_config: str,
    *,
    ddc_dir: Path | None = None,
    uba_cache_endpoint: str = "",
    skip_build: bool,
    no_compile_editor: bool,
    skip_cook: bool,
    iterate_cook: bool,
    clean_cook: bool,
    cook_process_count: int | None,
    reference_container: Path | None,
) -> list[str]:
    uat_args = [
        "BuildCookRun",
        f"-project={project_file}",
        "-noP4",
        "-nocompile",
        "-nocompileuat",
        f"-platform={platform}",
        f"-clientconfig={client_config}",
        "-ddc=InstalledZenOnly",
        "-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=0",
        "-ini:Engine:[DevOptions.Shaders]:PercentageUnusedShaderCompilingThreads=0",
    ]
    strip_shipping_debug = client_config == "Shipping" and not _shipping_debug_info_enabled()
    if skip_build:
        uat_args.append("-skipbuild")
    else:
        uat_args.append("-build")
        ubt_args = ["-AllCores", "-EnableUHTInputCache"]
        if strip_shipping_debug:
            ubt_args.extend(["-NoDebugInfo", "-NoLinkerDebugInfo"])
        if uba_cache_endpoint:
            ubt_args.extend([f"-UBACache={uba_cache_endpoint}", "-UBAWriteCache"])
            uat_args.extend(
                [
                    f"-ini:Engine:[Uba.CacheProvider]:Url={uba_cache_endpoint}",
                    "-ini:Engine:[Uba.CacheProvider]:Write=True",
                ]
            )
        uat_args.append(f"-ubtargs={' '.join(ubt_args)}")
    if no_compile_editor:
        uat_args.append("-nocompileeditor")

    if skip_cook:
        uat_args.append("-skipcook")
    else:
        uat_args.append("-cook")
        cooker_opts: list[str] = []
        ar_cache_dir = _asset_registry_cache_dir(project_file, ddc_dir)
        if ar_cache_dir is not None:
            ar_cache_dir.mkdir(parents=True, exist_ok=True)
            cooker_opts.append(f"-AssetRegistryCacheRootFolder={ar_cache_dir}")
        has_prior_cook = (project_file.parent / COOK_STORE_REL).is_file()
        if iterate_cook and not clean_cook and has_prior_cook:
            uat_args.append("-iterate")
        else:
            if cook_process_count is not None:
                workers = cook_process_count
            elif _has_warm_zen_ddc(ddc_dir):
                workers = 1
            else:
                workers = min(4, max(2, (os.cpu_count() or 4) // 4))
            if workers > 1:
                cooker_opts.append(f"-CookProcessCount={workers}")
        if cooker_opts:
            uat_args.append(f"-AdditionalCookerOptions={' '.join(cooker_opts)}")

    uat_args.extend(
        [
            "-stage",
            "-pak",
            "-iostore",
            "-unattended",
            "-utf8output",
            f"-stagingdirectory={stage_dir}",
        ]
    )
    if reference_container is not None and reference_container.is_file() and not clean_cook:
        uat_args.append(f"-ReferenceContainerGlobalFileName={reference_container}")
    # UAT -nodebuginfo is a staging filter; always keep it on Shipping so local PDBs never leak into release ZIPs.
    if client_config == "Shipping":
        uat_args.append("-nodebuginfo")
    return uat_args


def run_ue_build_cook_run(
    uat_path: Path,
    project_file: Path,
    stage_dir: Path,
    platform: str,
    client_config: str,
    ddc_dir: Path | None,
    max_retries: int = 2,
    retry_delay_sec: float = 15.0,
    *,
    skip_build: bool = False,
    no_compile_editor: bool = False,
    skip_cook: bool = False,
    iterate_cook: bool = True,
    clean_cook: bool = False,
    cook_process_count: int | None = None,
    reference_container: Path | None = None,
) -> float:
    uba_cache_endpoint = "" if skip_build else ensure_uba_cache_service(uat_path, ddc_dir)
    uat_args = _build_uat_args(
        project_file,
        stage_dir,
        platform,
        client_config,
        ddc_dir=ddc_dir,
        uba_cache_endpoint=uba_cache_endpoint,
        skip_build=skip_build,
        no_compile_editor=no_compile_editor,
        skip_cook=skip_cook,
        iterate_cook=iterate_cook,
        clean_cook=clean_cook,
        cook_process_count=cook_process_count,
        reference_container=reference_container,
    )

    cmd = [str(uat_path), *uat_args]
    run_env = dict(os.environ)
    if ddc_dir is not None:
        for stale_key in [k for k in run_env if k.casefold() == "ue-localdatacachepath"]:
            run_env.pop(stale_key, None)
        ddc_str = str(ddc_dir)
        run_env["UE-LocalDataCachePath"] = ddc_str.replace("/", "\\") if os.name == "nt" else ddc_str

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


class _ChunkedSha256Accumulator:
    """Streaming accumulator producing the exact same sha256/csha256-v1 digest as _compute_parallel_file_digest."""

    def __init__(self, chunk_size: int = CHUNK_DIGEST_SIZE) -> None:
        self._chunk_size = chunk_size
        self._total = 0
        self._chunk_pos = 0
        self._current = hashlib.sha256()
        self._digests: list[bytes] = []

    def update(self, data: bytes | bytearray | memoryview) -> None:
        view = memoryview(data).cast("B")
        offset = 0
        length = len(view)
        while offset < length:
            take = min(length - offset, self._chunk_size - self._chunk_pos)
            self._current.update(view[offset : offset + take])
            offset += take
            self._chunk_pos += take
            self._total += take
            if self._chunk_pos == self._chunk_size:
                self._digests.append(self._current.digest())
                self._current = hashlib.sha256()
                self._chunk_pos = 0

    def hexdigest(self) -> str:
        if self._total <= self._chunk_size and not self._digests:
            return f"sha256:{self._current.hexdigest()}"
        if self._chunk_pos > 0:
            self._digests.append(self._current.digest())
        elif self._total == self._chunk_size and len(self._digests) == 1:
            return f"sha256:{self._digests[0].hex()}"
        root = hashlib.sha256(struct.pack("<QQ", self._total, self._chunk_size) + b"".join(self._digests)).hexdigest()
        return f"csha256-v1:{root}"


class _StreamingSha256Writer:
    """Sequential binary file wrapper that computes SHA-256 on the fly without backward seeks."""

    def __init__(self, handle: Any) -> None:
        self._handle = handle
        self._hasher = hashlib.sha256()
        self._pos = 0

    def seekable(self) -> bool:
        return False

    def writable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def write(self, data: bytes | bytearray | memoryview) -> int:
        view = memoryview(data).cast("B")
        written = self._handle.write(view)
        if written != len(view):
            raise OSError(f"Short write to release archive: wrote {written} of {len(view)} bytes")
        self._hasher.update(view)
        self._pos += written
        return written

    def write_chunk_parallel(
        self,
        chunk: bytes,
        prev_crc: int,
        pool: concurrent.futures.ThreadPoolExecutor,
        entry_acc: _ChunkedSha256Accumulator | None = None,
    ) -> int:
        """Write chunk while overlapping zlib.crc32, archive SHA-256, and optional entry digest."""
        f_crc = pool.submit(zlib.crc32, chunk, prev_crc)
        f_sha = pool.submit(self._hasher.update, chunk)
        f_entry = pool.submit(entry_acc.update, chunk) if entry_acc is not None else None
        written = self._handle.write(chunk)
        if written != len(chunk):
            raise OSError(f"Short write to release archive: wrote {written} of {len(chunk)} bytes")
        f_sha.result()
        if f_entry is not None:
            f_entry.result()
        self._pos += written
        return f_crc.result() & 0xFFFFFFFF

    def flush(self) -> None:
        self._handle.flush()

    def hexdigest(self) -> str:
        return self._hasher.hexdigest()


def _dos_datetime(mtime: float) -> tuple[int, int]:
    tm = time.localtime(mtime)
    year = max(1980, tm.tm_year)
    dos_date = ((year - 1980) << 9) | (tm.tm_mon << 5) | tm.tm_mday
    dos_time = (tm.tm_hour << 11) | (tm.tm_min << 5) | (tm.tm_sec // 2)
    return dos_time, dos_date


def _encode_arcname(arcname: str) -> tuple[bytes, int]:
    try:
        return arcname.encode("ascii"), 0
    except UnicodeEncodeError:
        return arcname.encode("utf-8"), 0x0800


def _deflate_file_entry(item: Path, arcname: str, *, compute_digest: bool = False) -> dict[str, Any]:
    st = item.stat()
    dos_time, dos_date = _dos_datetime(st.st_mtime)
    name_bytes, utf8_flag = _encode_arcname(arcname)
    raw = item.read_bytes()
    crc = zlib.crc32(raw) & 0xFFFFFFFF
    entry_digest = ""
    if compute_digest:
        acc = _ChunkedSha256Accumulator()
        acc.update(raw)
        entry_digest = acc.hexdigest()
    comp_obj = zlib.compressobj(level=1, method=zlib.DEFLATED, wbits=-15)
    compressed = comp_obj.compress(raw) + comp_obj.flush()
    return {
        "name_bytes": name_bytes,
        "flag": utf8_flag,
        "method": zipfile.ZIP_DEFLATED,
        "dos_time": dos_time,
        "dos_date": dos_date,
        "crc": crc,
        "comp_size": len(compressed),
        "uncomp_size": len(raw),
        "ext_attr": (st.st_mode & 0xFFFF) << 16,
        "payload": compressed,
        "entry_digest": entry_digest,
    }


def _stream_stored_zip_entry(
    writer: _StreamingSha256Writer,
    item: Path,
    arcname: str,
    hash_pool: concurrent.futures.ThreadPoolExecutor,
    *,
    compute_digest: bool = False,
) -> dict[str, Any]:
    st = item.stat()
    dos_time, dos_date = _dos_datetime(st.st_mtime)
    name_bytes, utf8_flag = _encode_arcname(arcname)
    file_size = st.st_size
    use_zip64 = file_size >= ZIP64_LIMIT
    flag = utf8_flag | 0x0008
    version = 45 if use_zip64 else 20
    # APPNOTE §4.3.9.2 / §4.5.3: ZIP64 data-descriptor entries must carry a 20-byte ZIP64 extra field with 0xFFFFFFFF sentinels.
    local_extra = struct.pack("<HHQQ", 1, 16, 0, 0) if use_zip64 else b""
    local_size_field = ZIP64_SENTINEL if use_zip64 else 0
    header_offset = writer.tell()
    local_hdr = struct.pack(
        "<4sHHHHHIIIHH",
        b"PK\x03\x04",
        version,
        flag,
        zipfile.ZIP_STORED,
        dos_time,
        dos_date,
        0,
        local_size_field,
        local_size_field,
        len(name_bytes),
        len(local_extra),
    )
    writer.write(local_hdr)
    writer.write(name_bytes)
    if local_extra:
        writer.write(local_extra)

    chunks_q: queue.Queue[bytes | BaseException | None] = queue.Queue(maxsize=3)
    stop_event = threading.Event()

    def _put_with_cancel(payload: bytes | BaseException | None) -> bool:
        while not stop_event.is_set():
            try:
                chunks_q.put(payload, timeout=0.05)
                return True
            except queue.Full:
                continue
        return False

    def _reader() -> None:
        try:
            with item.open("rb") as src:
                while not stop_event.is_set():
                    buf = src.read(ZIP_COPY_CHUNK_SIZE)
                    if not buf:
                        break
                    if not _put_with_cancel(buf):
                        return
        except BaseException as exc:  # pragma: no cover - surfaced in consumer
            _put_with_cancel(exc)
        finally:
            _put_with_cancel(None)

    reader_thread = threading.Thread(target=_reader, daemon=True)
    reader_thread.start()
    crc = 0
    total = 0
    entry_acc = _ChunkedSha256Accumulator() if compute_digest else None
    try:
        while True:
            chunk = chunks_q.get()
            if chunk is None:
                break
            if isinstance(chunk, BaseException):
                raise chunk
            if entry_acc is not None:
                crc = writer.write_chunk_parallel(chunk, crc, hash_pool, entry_acc)
            else:
                crc = writer.write_chunk_parallel(chunk, crc, hash_pool)
            total += len(chunk)
    finally:
        stop_event.set()
        while True:
            try:
                chunks_q.get_nowait()
            except queue.Empty:
                break
        reader_thread.join(timeout=5.0)

    if not use_zip64 and total >= ZIP64_LIMIT:
        raise OSError(f"Stored ZIP entry grew across ZIP64 boundary while streaming: {item}")
    if use_zip64:
        writer.write(struct.pack("<4sIQQ", b"PK\x07\x08", crc, total, total))
    else:
        writer.write(struct.pack("<4sIII", b"PK\x07\x08", crc, total, total))
    return {
        "name_bytes": name_bytes,
        "flag": flag,
        "method": zipfile.ZIP_STORED,
        "dos_time": dos_time,
        "dos_date": dos_date,
        "crc": crc,
        "comp_size": total,
        "uncomp_size": total,
        "ext_attr": (st.st_mode & 0xFFFF) << 16,
        "offset": header_offset,
        "entry_digest": entry_acc.hexdigest() if entry_acc is not None else "",
    }


def _write_precompressed_zip_entry(writer: _StreamingSha256Writer, entry: dict[str, Any]) -> dict[str, Any]:
    comp_size = entry["comp_size"]
    uncomp_size = entry["uncomp_size"]
    use_zip64 = comp_size >= ZIP64_LIMIT or uncomp_size >= ZIP64_LIMIT
    extra = struct.pack("<HHQQ", 1, 16, uncomp_size, comp_size) if use_zip64 else b""
    version = 45 if use_zip64 else 20
    header_offset = writer.tell()
    local_hdr = struct.pack(
        "<4sHHHHHIIIHH",
        b"PK\x03\x04",
        version,
        entry["flag"],
        entry["method"],
        entry["dos_time"],
        entry["dos_date"],
        entry["crc"],
        ZIP64_SENTINEL if use_zip64 else comp_size,
        ZIP64_SENTINEL if use_zip64 else uncomp_size,
        len(entry["name_bytes"]),
        len(extra),
    )
    writer.write(local_hdr)
    writer.write(entry["name_bytes"])
    if extra:
        writer.write(extra)
    writer.write(entry["payload"])
    return {
        "name_bytes": entry["name_bytes"],
        "flag": entry["flag"],
        "method": entry["method"],
        "dos_time": entry["dos_time"],
        "dos_date": entry["dos_date"],
        "crc": entry["crc"],
        "comp_size": comp_size,
        "uncomp_size": uncomp_size,
        "ext_attr": entry["ext_attr"],
        "offset": header_offset,
    }


def _finalize_zip64_directory(writer: _StreamingSha256Writer, cd_entries: list[dict[str, Any]]) -> None:
    cd_start = writer.tell()
    for ent in cd_entries:
        z64_vals: list[int] = []
        uncomp_field = ent["uncomp_size"]
        comp_field = ent["comp_size"]
        offset_field = ent["offset"]
        if uncomp_field >= ZIP64_LIMIT:
            z64_vals.append(uncomp_field)
            uncomp_field = ZIP64_SENTINEL
        if comp_field >= ZIP64_LIMIT:
            z64_vals.append(comp_field)
            comp_field = ZIP64_SENTINEL
        if offset_field >= ZIP64_LIMIT:
            z64_vals.append(offset_field)
            offset_field = ZIP64_SENTINEL
        extra = struct.pack(f"<HH{'Q' * len(z64_vals)}", 1, 8 * len(z64_vals), *z64_vals) if z64_vals else b""
        version = 45 if z64_vals else 20
        cd_hdr = struct.pack(
            "<4sHHHHHHIIIHHHHHII",
            b"PK\x01\x02",
            version,
            version,
            ent["flag"],
            ent["method"],
            ent["dos_time"],
            ent["dos_date"],
            ent["crc"],
            comp_field,
            uncomp_field,
            len(ent["name_bytes"]),
            len(extra),
            0,
            0,
            0,
            ent["ext_attr"],
            offset_field,
        )
        writer.write(cd_hdr)
        writer.write(ent["name_bytes"])
        if extra:
            writer.write(extra)

    cd_size = writer.tell() - cd_start
    count = len(cd_entries)
    need_z64_eocd = count >= 0xFFFF or cd_size >= ZIP64_LIMIT or cd_start >= ZIP64_LIMIT
    if need_z64_eocd:
        z64_eocd_offset = writer.tell()
        writer.write(
            struct.pack(
                "<4sQHHIIQQQQ",
                b"PK\x06\x06",
                44,
                45,
                45,
                0,
                0,
                count,
                count,
                cd_size,
                cd_start,
            )
        )
        writer.write(struct.pack("<4sIQI", b"PK\x06\x07", 0, z64_eocd_offset, 1))

    writer.write(
        struct.pack(
            "<4sHHHHIIH",
            b"PK\x05\x06",
            0,
            0,
            min(count, 0xFFFF),
            min(count, 0xFFFF),
            ZIP64_SENTINEL if cd_size >= ZIP64_LIMIT else cd_size,
            ZIP64_SENTINEL if cd_start >= ZIP64_LIMIT else cd_start,
            0,
        )
    )


def create_release_zip(
    package_root: Path,
    zip_path: Path,
    folder_prefix: str,
    *,
    verify_fn: Callable[[Path], list[str]] | None = None,
    entry_digests_out: dict[str, str] | None = None,
) -> str:
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{zip_path.name}-", suffix=".tmp", dir=str(zip_path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    stored_items: list[tuple[str, Path, str]] = []
    deflated_items: list[tuple[str, Path, str]] = []
    for item in sorted(package_root.rglob("*")):
        if not item.is_file():
            continue
        rel = item.relative_to(package_root).as_posix()
        arcname = f"{folder_prefix}/{rel}"
        if item.suffix.lower() in INCOMPRESSIBLE_EXTS:
            stored_items.append((rel, item, arcname))
        else:
            deflated_items.append((rel, item, arcname))

    capture_digests = entry_digests_out is not None
    deflate_workers = min(8, max(2, (os.cpu_count() or 4) // 2))
    hash_workers = 3 if capture_digests else 2
    try:
        with tmp_path.open("wb", buffering=ZIP_BUFFER_SIZE) as raw_handle:
            writer = _StreamingSha256Writer(raw_handle)
            cd_entries: list[dict[str, Any]] = []
            with (
                concurrent.futures.ThreadPoolExecutor(max_workers=deflate_workers) as deflate_pool,
                concurrent.futures.ThreadPoolExecutor(max_workers=hash_workers) as hash_pool,
            ):
                # Compress smaller/deflatable entries in parallel while streaming multi-GiB stored containers.
                deflate_futures = [
                    (rel, deflate_pool.submit(_deflate_file_entry, item, arcname, compute_digest=capture_digests))
                    for rel, item, arcname in deflated_items
                ]
                for rel, item, arcname in stored_items:
                    ent = _stream_stored_zip_entry(writer, item, arcname, hash_pool, compute_digest=capture_digests)
                    cd_entries.append(ent)
                    if entry_digests_out is not None and ent.get("entry_digest"):
                        entry_digests_out[rel] = ent["entry_digest"]
                for rel, fut in deflate_futures:
                    pre = fut.result()
                    if entry_digests_out is not None and pre.get("entry_digest"):
                        entry_digests_out[rel] = pre["entry_digest"]
                    cd_entries.append(_write_precompressed_zip_entry(writer, pre))
            _finalize_zip64_directory(writer, cd_entries)
            writer.flush()
            sha256_hex = writer.hexdigest()
        if verify_fn is not None:
            zip_errors = verify_fn(tmp_path)
            if zip_errors:
                raise RuntimeError("Packaged release ZIP verification failed: " + "; ".join(zip_errors))
        state_mod.replace_with_retry(tmp_path, zip_path)
        return sha256_hex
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
        f"Win64 {client_config} build from `main` (`{commit_sha}`), including PR #{pr_number}.\n\n"
        "### Verification\n"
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
        listed = run_cmd(
            ["git", "-C", str(repo), "lfs", "ls-files", "-I", LFS_BUILD_INCLUDE],
            timeout=120,
        ).stdout.splitlines()
        if any(" - " in line[:16] for line in listed):
            run_cmd(
                ["git", "-C", str(repo), "lfs", "pull", "-I", LFS_BUILD_INCLUDE],
                timeout=MIRROR_TIMEOUT_SEC,
            )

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

    if not rel_cfg["enabled"]:
        print(
            json.dumps(
                {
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


def _verified_stage_cache_for_reuse(
    project_root: Path,
    receipt: dict[str, Any],
    rel_cfg: dict[str, Any],
    build_plan: dict[str, Any],
) -> dict[str, list[int]] | None:
    if (
        receipt.get("platform") != rel_cfg["platform"]
        or receipt.get("clientConfig") != rel_cfg["clientConfig"]
        or receipt.get("artifactPrefix") != rel_cfg["artifactPrefix"]
        or receipt.get("compressionConfigDigest") != build_plan["compressionConfigDigest"]
        or receipt.get("engineBuildVersionSha256", "") != build_plan["engineBuildVersionSha256"]
    ):
        return None
    return _verify_stage_cache(project_root / STAGE_CACHE_REL, receipt.get("stageCacheMeta"), rel_cfg["artifactPrefix"])


def _finalize_deferred_stage_cache(
    pending: dict[str, Any],
    precomputed_digests: dict[str, str],
) -> None:
    if not pending:
        return
    stage_cache_meta = _cache_staged_windows(
        pending["projectRoot"],
        pending["stageDir"],
        pending["artifactPrefix"],
        precomputed_digests=precomputed_digests,
    )
    _save_build_receipt(
        pending["projectRoot"],
        pending["commitSha"],
        pending["artifactPrefix"],
        pending["platform"],
        pending["clientConfig"],
        pending["buildPlan"],
        cook_stamp_nonce=pending["cookStampNonce"],
        stage_cache_meta=stage_cache_meta,
    )


def _build_incremental_uat_kwargs(
    project_root: Path,
    rel_cfg: dict[str, Any],
    build_plan: dict[str, Any],
    verified_cache: dict[str, list[int]] | None,
    *,
    clean_cook: bool,
) -> dict[str, Any]:
    build_kwargs: dict[str, Any] = {}
    if build_plan["skipBuild"]:
        build_kwargs["skip_build"] = True
    if build_plan["noCompileEditor"]:
        build_kwargs["no_compile_editor"] = True
    if build_plan["skipCook"]:
        build_kwargs["skip_cook"] = True
    if clean_cook:
        build_kwargs["clean_cook"] = True
    if not clean_cook and verified_cache is not None:
        ref_container = (
            project_root / STAGE_CACHE_REL / rel_cfg["artifactPrefix"] / "Content" / "Paks" / "global.utoc"
        )
        if ref_container.is_file():
            build_kwargs["reference_container"] = ref_container
    return build_kwargs


def _run_incremental_build(
    repo: Path,
    project_file: Path,
    uat_path: Path,
    stage_dir: Path,
    commit_sha: str,
    rel_cfg: dict[str, Any],
    ddc_dir: Path | None,
    *,
    force_build: bool,
    clean_cook: bool,
    deferred_cache_out: dict[str, Any] | None = None,
) -> float:
    project_root = project_file.parent
    receipt = _load_build_receipt(project_root)
    build_plan = _plan_incremental_build(
        repo,
        project_root,
        uat_path,
        commit_sha,
        rel_cfg["artifactPrefix"],
        rel_cfg["platform"],
        rel_cfg["clientConfig"],
        force_build=force_build,
        clean_cook=clean_cook,
    )
    verified_cache = (
        None
        if clean_cook
        else _verified_stage_cache_for_reuse(project_root, receipt, rel_cfg, build_plan)
    )
    if build_plan["skipBuild"] and build_plan["skipCook"] and not force_build and not clean_cook:
        expected_sig = _stage_cache_signature(
            rel_cfg["artifactPrefix"],
            rel_cfg["platform"],
            rel_cfg["clientConfig"],
            build_plan["sourceDigest"],
            build_plan["targetBinaryDigest"],
            build_plan["cookDigest"],
            build_plan["stageDigest"],
            build_plan["compressionConfigDigest"],
            build_plan["engineBuildVersionSha256"],
        )
        fast_sec = (
            _try_fast_nonufs_stage_refresh(
                project_root, stage_dir, rel_cfg["artifactPrefix"], receipt, expected_sig, verified_cache
            )
            if verified_cache is not None
            else None
        )
        if fast_sec is not None:
            _save_build_receipt(
                project_root,
                commit_sha,
                rel_cfg["artifactPrefix"],
                rel_cfg["platform"],
                rel_cfg["clientConfig"],
                build_plan,
                cook_stamp_nonce=build_plan["cookStampNonce"],
                stage_cache_meta=receipt.get("stageCacheMeta") or {},
                recompute_outputs=False,
            )
            return fast_sec

    build_kwargs = _build_incremental_uat_kwargs(
        project_root, rel_cfg, build_plan, verified_cache, clean_cook=clean_cook
    )

    # Invalidate prior receipt before invoking UAT so a failed build/cook never leaves a stale receipt behind.
    (project_root / RELEASE_RECEIPT_REL).unlink(missing_ok=True)
    if not build_plan["skipCook"]:
        (project_root / COOK_STAMP_REL).unlink(missing_ok=True)

    build_sec = run_ue_build_cook_run(
        uat_path,
        project_file,
        stage_dir,
        rel_cfg["platform"],
        rel_cfg["clientConfig"],
        ddc_dir,
        **build_kwargs,
    )
    if build_plan["skipCook"] and build_plan["cookStampNonce"]:
        cook_stamp_nonce = build_plan["cookStampNonce"]
    else:
        cook_stamp_nonce = uuid.uuid4().hex
        _write_cook_stamp_nonce(project_root, cook_stamp_nonce)
    if deferred_cache_out is not None:
        deferred_cache_out.update(
            {
                "projectRoot": project_root,
                "stageDir": stage_dir,
                "commitSha": commit_sha,
                "artifactPrefix": rel_cfg["artifactPrefix"],
                "platform": rel_cfg["platform"],
                "clientConfig": rel_cfg["clientConfig"],
                "buildPlan": build_plan,
                "cookStampNonce": cook_stamp_nonce,
            }
        )
        return build_sec
    stage_cache_meta = _cache_staged_windows(project_root, stage_dir, rel_cfg["artifactPrefix"])
    _save_build_receipt(
        project_root,
        commit_sha,
        rel_cfg["artifactPrefix"],
        rel_cfg["platform"],
        rel_cfg["clientConfig"],
        build_plan,
        cook_stamp_nonce=cook_stamp_nonce,
        stage_cache_meta=stage_cache_meta,
    )
    return build_sec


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
        prepare_merge_checkout(repo, base_branch, commit_sha, version)

        if mirror_dir is not None:
            sync_windows_mirror(repo, mirror_dir, ddc_dir)
            project_file = mirror_dir / f"{rel_cfg['artifactPrefix']}.uproject"
        else:
            project_file = repo / f"{rel_cfg['artifactPrefix']}.uproject"

        pending_stage_cache: dict[str, Any] = {}
        build_sec = _run_incremental_build(
            repo,
            project_file,
            uat_path,
            stage_dir,
            commit_sha,
            rel_cfg,
            ddc_dir,
            force_build=bool(getattr(args, "force_build", False)),
            clean_cook=bool(getattr(args, "clean_cook", False)),
            deferred_cache_out=pending_stage_cache,
        )

        pkg_root = locate_staged_windows_root(stage_dir)
        stage_release_notices(repo, pkg_root)
        zip_entry_digests: dict[str, str] = {}
        sha256_hex = create_release_zip(
            pkg_root,
            zip_path,
            folder_prefix,
            verify_fn=lambda candidate: verify_packaged_zip(
                candidate, folder_prefix, rel_cfg["artifactPrefix"], rel_cfg["clientConfig"]
            ),
            entry_digests_out=zip_entry_digests if pending_stage_cache else None,
        )
        if pending_stage_cache:
            _finalize_deferred_stage_cache(pending_stage_cache, zip_entry_digests)
        if not sha256_hex:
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
        if not args.skip_release:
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
    print(json.dumps(result, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="Decide whether a build is due and which version it gets.")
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
    p_rel.add_argument("--repo", default=".")
    p_rel.add_argument("--base", default=None)
    p_rel.add_argument("--pr", type=int, required=True)
    p_rel.add_argument("--commit", default=None)
    p_rel.add_argument("--version", required=True)
    p_rel.add_argument("--title", default="")
    p_rel.add_argument("--notes-file", default=None)
    p_rel.add_argument("--output-dir", default=None)
    p_rel.add_argument("--skip-release", action="store_true")
    p_rel.add_argument("--clean-cook", action="store_true")
    p_rel.add_argument("--force-build", action="store_true")
    p_rel.set_defaults(func=cmd_build_and_release)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
