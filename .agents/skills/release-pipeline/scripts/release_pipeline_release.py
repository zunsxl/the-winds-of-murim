#!/usr/bin/env python3
"""Plan, version, build and publish a Win64 Shipping release of a merged PR. Run on the owner's request."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import concurrent.futures
import contextlib
import ctypes
import hashlib
import json
import os
import queue
import re
import shlex
import shutil
import socket
import stat
import struct
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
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
UBA_CACHE_ALT_PORT_START = 1348
UBA_CACHE_ALT_PORT_COUNT = 52
UBA_CACHE_CAPACITY_GB = 20
ZEN_DEFAULT_PORT = 8558
ZEN_ALT_PORT_START = 8559
ZEN_ALT_PORT_COUNT = 41
COOK_MAP_ACTOR_CPPS: frozenset[str] = frozenset(
    {
        "Source/MurimGame/Private/World/MurimBerthActor.cpp",
        "Source/MurimGame/Private/World/MurimCityFallbackDataActor.cpp",
        "Source/MurimGame/Private/World/MurimDoorActor.cpp",
        "Source/MurimGame/Private/World/MurimInteriorShelterVolume.cpp",
    }
)
COOK_SENSITIVE_CPP_RE = re.compile(
    r"\b(?:"
    r"UCLASS|USTRUCT|UENUM|UINTERFACE|UPROPERTY|UFUNCTION|GENERATED_BODY|GENERATED_UCLASS_BODY|"
    r"CreateDefaultSubobject|ConstructorHelpers|FObjectFinder|FClassFinder|"
    r"FSoftObjectPath|FSoftClassPath|TSoftObjectPtr|TSoftClassPtr|"
    r"StaticLoadObject|StaticLoadClass|LoadObject|LoadClass|"
    r"WITH_EDITOR|WITH_EDITORONLY_DATA|"
    r"Serialize\s*\(\s*F(?:Structured)?Archive|PreSave|PostLoad|PostInitProperties|"
    r"BeginCacheForCookedPlatformData|GetAssetRegistryTags|DeclareConstructClasses|"
    r"FPrimaryAssetId|PrimaryAssetLabel"
    r")\b"
)
COOK_UOBJECT_CTOR_RE = re.compile(r"\b([UA][A-Z]\w*)::\1\s*\(")
DEFAULT_INI_KEY_DENYLIST: frozenset[str] = frozenset(
    {
        "keystorepassword",
        "keypassword",
        "debugkeystorepassword",
        "debugkeypassword",
        "rsa.privateexp",
        "rsa.modulus",
        "rsa.publicexp",
        "aes.key",
        "signingpublicexponent",
        "signingmodulus",
        "signingprivateexponent",
        "encryptionkey",
        "devcenterusername",
        "devcenterpassword",
        "iosteamid",
        "signingcertificate",
        "mobileprovision",
        "appstoreconnectkeypath",
        "appstoreconnectissuerid",
        "appstoreconnectkeyid",
        "inikeydenylist",
        "inisectiondenylist",
    }
)
DEFAULT_INI_SECTION_DENYLIST: frozenset[str] = frozenset(
    {
        "hordestorageservers",
        "storageservers",
        "/script/androidfileservereditor.androidfileserverruntimesettings",
    }
)
FAST_CHUNK_DIGEST_BYTES = 16 * 1024 * 1024
LFS_BUILD_INCLUDE = "Content/**,Build/**,Source/**,Config/**"
LFS_POINTER_HEADER = b"version https://git-lfs.github.com/spec/v1"
LFS_POINTER_MIN_BYTES = 80
LFS_POINTER_MAX_BYTES = 1024
RELEASE_RECEIPT_REL = Path("Saved") / "Crossings" / "release_build_receipt.json"
COOK_STAMP_REL = Path("Saved") / "Crossings" / "release_cook_stamp.json"
STAGE_CACHE_REL = Path("Saved") / "Crossings" / "last_staged_windows"
MIRROR_SYNC_MANIFEST_REL = Path("Saved") / "Crossings" / "mirror_sync_manifest.json"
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

MIRROR_PROTECTED_DIR_NAMES: frozenset[str] = frozenset(
    {
        "binaries",
        "intermediate",
        "saved",
        "deriveddatacache",
        ".git",
        ".venv",
        ".pi",
        ".vs",
        ".idea",
        "__pycache__",
    }
)
MIRROR_EXCLUDED_TOP_DIR_NAMES: frozenset[str] = MIRROR_PROTECTED_DIR_NAMES | frozenset(
    d.casefold() for d in NON_BUILD_MIRROR_DIRS
)
MIRROR_EXCLUDED_FILENAMES: frozenset[str] = frozenset({".env.local", ".git"})
MIRROR_EXTERNAL_ACTOR_DIR_NAMES: frozenset[str] = frozenset({"__externalactors__", "__externalobjects__"})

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


def is_reparse_or_link(entry: os.DirEntry[str]) -> bool:
    """Return True if entry is a symlink, Windows junction, or NTFS reparse point."""
    if entry.is_symlink():
        return True
    is_junc = getattr(entry, "is_junction", None)
    if callable(is_junc) and is_junc():
        return True
    if os.name == "nt":
        attrs = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
        if bool(attrs & 0x0400):
            return True
    return False


def _scan_mirror_scope(root: Path, *, exclude_external: bool) -> dict[str, tuple[int, int]]:
    """Walk synced files under root via os.scandir without following symlinks/junctions (fail-closed)."""
    files: dict[str, tuple[int, int]] = {}
    if not root.is_dir():
        return files
    stack: list[tuple[str, str, int]] = [(str(root), "", 0)]
    while stack:
        cur_dir, prefix, depth = stack.pop()
        with os.scandir(cur_dir) as it:
            entries = list(it)
        for entry in entries:
            if is_reparse_or_link(entry):
                continue
            name_cf = entry.name.casefold()
            if entry.is_dir(follow_symlinks=False):
                if depth == 0 and name_cf in MIRROR_EXCLUDED_TOP_DIR_NAMES:
                    continue
                if depth > 0 and name_cf in MIRROR_PROTECTED_DIR_NAMES:
                    continue
                if exclude_external and name_cf in MIRROR_EXTERNAL_ACTOR_DIR_NAMES:
                    continue
                stack.append((entry.path, f"{prefix}{entry.name}/", depth + 1))
            elif entry.is_file(follow_symlinks=False):
                if name_cf in MIRROR_EXCLUDED_FILENAMES:
                    continue
                st = entry.stat(follow_symlinks=False)
                files[f"{prefix}{entry.name}"] = (st.st_size, st.st_mtime_ns)
    return files


def _parse_git_status_z_paths(stdout: str) -> set[str]:
    """Extract normalized dirty/untracked/renamed paths from `git status --porcelain -z`."""
    dirty: set[str] = set()
    entries = stdout.split("\x00")
    idx = 0
    while idx < len(entries):
        item = entries[idx]
        idx += 1
        if not item:
            continue
        status_xy = item[:2]
        path_part = item[3:].replace("\\", "/")
        if path_part:
            dirty.add(path_part)
        if ("R" in status_xy or "C" in status_xy) and idx < len(entries):
            old_part = entries[idx].replace("\\", "/")
            idx += 1
            if old_part:
                dirty.add(old_part)
    return dirty


def _read_git_sync_state(repo: Path, top_items: list[str]) -> tuple[dict[str, str] | None, set[str] | None]:
    """Fetch git HEAD blob SHAs and dirty path set for synced roots in parallel."""
    if not top_items or not (repo / ".git").exists():
        return None, None
    ls_cmd = [
        "git",
        "-C",
        str(repo),
        "-c",
        "core.quotepath=false",
        "ls-tree",
        "-r",
        "--full-tree",
        "HEAD",
        "--",
        *top_items,
    ]
    st_cmd = [
        "git",
        "-C",
        str(repo),
        "-c",
        "core.quotepath=false",
        "status",
        "--porcelain",
        "-z",
        "--untracked-files=all",
        "--",
        *top_items,
    ]
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f_ls = pool.submit(run_cmd, ls_cmd, timeout=60)
            f_st = pool.submit(run_cmd, st_cmd, timeout=60)
            ls_out = f_ls.result().stdout
            st_out = f_st.result().stdout
    except (RuntimeError, subprocess.TimeoutExpired, OSError):
        return None, None

    blob_map: dict[str, str] = {}
    for line in ls_out.splitlines():
        if not line:
            continue
        meta, sep, rel_path = line.partition("\t")
        if not sep:
            continue
        parts = meta.split()
        if len(parts) >= 3 and parts[1] == "blob":
            blob_map[rel_path.replace("\\", "/")] = parts[2]
    return blob_map, _parse_git_status_z_paths(st_out)


def _files_bytes_equal(src: Path, dst: Path) -> bool:
    """Compare two same-size files in 1 MiB chunks, short-circuiting on first mismatch."""
    try:
        with src.open("rb") as f_src, dst.open("rb") as f_dst:
            while True:
                b1 = f_src.read(1024 * 1024)
                b2 = f_dst.read(1024 * 1024)
                if b1 != b2:
                    return False
                if not b1:
                    return True
    except OSError:
        return False


def _copy_file_fresh_mtime(src: Path, dst: Path, old_mtime_ns: int = 0) -> os.stat_result:
    """Copy src bytes to dst ensuring dst mtime_ns is strictly newer than any prior mirror mtime."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        with contextlib.suppress(OSError):
            os.chmod(dst, stat.S_IWRITE | stat.S_IREAD)
    shutil.copyfile(src, dst)
    st = dst.stat()
    if old_mtime_ns > 0 and st.st_mtime_ns <= old_mtime_ns:
        bumped = max(time.time_ns(), old_mtime_ns + 1_000_000)
        os.utime(dst, ns=(bumped, bumped))
        st = dst.stat()
    return st


def _prune_empty_dirs(root: Path, start_dir: Path) -> None:
    cur = start_dir
    root_resolved = root.resolve()
    while cur != root and cur.exists():
        try:
            if root_resolved not in cur.resolve().parents:
                break
            cur.rmdir()
        except OSError:
            break
        cur = cur.parent


def _load_mirror_sync_manifest(mirror_dir: Path) -> dict[str, list[Any]]:
    manifest_path = mirror_dir / MIRROR_SYNC_MANIFEST_REL
    if not manifest_path.is_file():
        return {}
    try:
        data = state_mod.load_json(manifest_path)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("schemaVersion") != 1:
        return {}
    files = data.get("files")
    return files if isinstance(files, dict) else {}


def _save_mirror_sync_manifest(mirror_dir: Path, files_map: dict[str, list[Any]], *, exclude_external: bool) -> None:
    payload = {
        "schemaVersion": 1,
        "excludeExternalActors": exclude_external,
        "updatedAtUtc": state_mod.utc_now_iso(),
        "files": files_map,
    }
    state_mod.atomic_write_text(mirror_dir / MIRROR_SYNC_MANIFEST_REL, json.dumps(payload, separators=(",", ":")) + "\n")


def _classify_mirror_entry(
    rel_path: str,
    repo_stat: tuple[int, int],
    mirror_stat: tuple[int, int] | None,
    prev_entry: Any,
    blob_map: dict[str, str] | None,
    dirty_set: set[str] | None,
) -> tuple[str, str]:
    """Return (action, blob_sha) where action is 'keep', 'compare', or 'copy'."""
    repo_size, repo_mtime = repo_stat
    is_git = blob_map is not None and dirty_set is not None
    is_dirty = is_git and rel_path in dirty_set  # type: ignore[operator]
    blob_sha = "" if (not is_git or is_dirty) else blob_map.get(rel_path, "")  # type: ignore[union-attr]

    if mirror_stat is None or mirror_stat[0] != repo_size:
        return "copy", blob_sha

    prev_valid = isinstance(prev_entry, list) and len(prev_entry) == 4
    if is_git and not is_dirty and prev_valid:
        if blob_sha and prev_entry[0] == blob_sha and prev_entry[1] == repo_size and prev_entry[2] == mirror_stat[1]:
            return "keep", blob_sha

    if not is_git and mirror_stat[1] == repo_mtime:
        return "keep", ""

    return "compare", blob_sha


def _compare_mirror_candidate(
    repo: Path,
    mirror_dir: Path,
    rel_path: str,
    mirror_stat: tuple[int, int],
    prev_entry: Any,
    is_dirty: bool,
) -> tuple[str, bool, str]:
    """Check whether repo/rel_path equals mirror_dir/rel_path; return (rel_path, equal, dirty_sha256)."""
    src = repo / rel_path
    dst = mirror_dir / rel_path
    if is_dirty:
        src_sha = compute_sha256(src)
        prev_valid = isinstance(prev_entry, list) and len(prev_entry) == 4
        if prev_valid and prev_entry[3] and prev_entry[1] == mirror_stat[0] and prev_entry[2] == mirror_stat[1]:
            return rel_path, (src_sha == prev_entry[3]), src_sha
        return rel_path, _files_bytes_equal(src, dst), src_sha
    return rel_path, _files_bytes_equal(src, dst), ""


def _resolved_plainly(path: Path) -> Path:
    r"""Resolve a path to its usual spelling.

    While another copy thread creates one of its folders, Python on Windows can return the same path as \\?\C:\...
    """
    text = str(path.resolve())
    is_drive = text.startswith("\\\\?\\") and text[5:7] == ":\\"
    return Path(text[4:] if is_drive else text)


def _assert_inside_mirror(mirror_resolved: Path, target: Path) -> None:
    """Fail closed if target (or any existing/dangling parent inside mirror) escapes mirror_dir or hits a reparse point."""
    cur = target
    while True:
        if cur == mirror_resolved:
            break
        if os.path.lexists(cur):
            is_rep = cur.is_symlink() or (
                os.name == "nt" and bool(getattr(os.lstat(cur), "st_file_attributes", 0) & 0x0400)
            )
            if is_rep:
                raise OSError(f"Refusing to traverse reparse point inside mirror: {cur}")
        if cur.parent == cur:
            break
        cur = cur.parent
    resolved = _resolved_plainly(target)
    if resolved != mirror_resolved and mirror_resolved not in resolved.parents:
        raise OSError(f"Refusing to mutate path outside mirror root: {target}")


def _delete_mirror_obsolete_paths(mirror_dir: Path, deleted_paths: list[str]) -> None:
    """Delete obsolete mirror files BEFORE copies so Windows NTFS case-only renames never unlink new files."""
    if not deleted_paths:
        return
    mirror_resolved = mirror_dir.resolve()
    for rel_path in deleted_paths:
        victim = mirror_resolved / rel_path
        _assert_inside_mirror(mirror_resolved, victim)
        if os.path.lexists(victim):
            os.chmod(victim, stat.S_IWRITE | stat.S_IREAD)
            victim.unlink()
        _prune_empty_dirs(mirror_resolved, victim.parent)


def _prepare_mirror_copy_target(mirror_resolved: Path, dst: Path) -> None:
    """Ensure dst is safely inside mirror_dir and clear dir-to-file / file-to-dir conflicts."""
    _assert_inside_mirror(mirror_resolved, dst)
    if dst.is_dir():
        shutil.rmtree(dst)
    for anc in dst.parents:
        if anc == mirror_resolved:
            break
        if anc.is_file():
            os.chmod(anc, stat.S_IWRITE | stat.S_IREAD)
            anc.unlink()
            break


def _sync_mirror_incremental(
    repo: Path,
    mirror_dir: Path,
    *,
    exclude_external: bool,
    git_state: tuple[dict[str, str] | None, set[str] | None] | None = None,
    stats_out: dict[str, int] | None = None,
) -> None:
    """Content-aware incremental mirror sync preserving mirror mtimes for byte-identical files."""
    repo_files = _scan_mirror_scope(repo, exclude_external=exclude_external)
    top_items = sorted({rel.split("/", 1)[0] for rel in repo_files})
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        f_mir = pool.submit(_scan_mirror_scope, mirror_dir, exclude_external=False)
        f_man = pool.submit(_load_mirror_sync_manifest, mirror_dir)
        f_git = None if git_state is not None else pool.submit(_read_git_sync_state, repo, top_items)
        mirror_files = f_mir.result()
        prev_manifest = f_man.result()
        blob_map, dirty_set = git_state if git_state is not None else f_git.result()  # type: ignore[union-attr]

    new_manifest: dict[str, list[Any]] = {}
    compare_queue: list[tuple[str, str, bool]] = []
    copy_queue: list[tuple[str, str, str]] = []
    kept_count = 0

    for rel_path, repo_stat in repo_files.items():
        m_stat = mirror_files.get(rel_path)
        prev_entry = prev_manifest.get(rel_path)
        action, blob_sha = _classify_mirror_entry(rel_path, repo_stat, m_stat, prev_entry, blob_map, dirty_set)
        is_dirty = dirty_set is not None and rel_path in dirty_set
        if action == "keep" and m_stat is not None:
            prev_sha = prev_entry[3] if (isinstance(prev_entry, list) and len(prev_entry) == 4) else ""
            new_manifest[rel_path] = [blob_sha, m_stat[0], m_stat[1], prev_sha if is_dirty else ""]
            kept_count += 1
        elif action == "compare" and m_stat is not None:
            compare_queue.append((rel_path, blob_sha, is_dirty))
        else:
            copy_queue.append((rel_path, blob_sha, ""))

    workers = min(16, max(4, os.cpu_count() or 4))
    if compare_queue:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [
                (
                    rel_path,
                    blob_sha,
                    pool.submit(
                        _compare_mirror_candidate,
                        repo,
                        mirror_dir,
                        rel_path,
                        mirror_files[rel_path],
                        prev_manifest.get(rel_path),
                        is_dirty,
                    ),
                )
                for rel_path, blob_sha, is_dirty in compare_queue
            ]
            for rel_path, blob_sha, fut in futs:
                _rp, is_eq, dirty_sha = fut.result()
                if is_eq:
                    m_sz, m_mt = mirror_files[rel_path]
                    new_manifest[rel_path] = [blob_sha, m_sz, m_mt, dirty_sha]
                    kept_count += 1
                else:
                    copy_queue.append((rel_path, blob_sha, dirty_sha))

    # Delete obsolete paths FIRST (handles Windows NTFS file & directory case-only renames and dir-to-file swaps).
    deleted_paths = sorted(set(mirror_files) - set(repo_files))
    casefold_old_mtimes = {k.casefold(): v[1] for k, v in mirror_files.items()}
    _delete_mirror_obsolete_paths(mirror_dir, deleted_paths)

    mirror_resolved = mirror_dir.resolve()

    def _do_copy(item: tuple[str, str, str]) -> tuple[str, list[Any]]:
        rel_path, blob_sha, dirty_sha = item
        old_mt = mirror_files[rel_path][1] if rel_path in mirror_files else casefold_old_mtimes.get(rel_path.casefold(), 0)
        src = repo / rel_path
        dst = mirror_resolved / rel_path
        _prepare_mirror_copy_target(mirror_resolved, dst)
        st = _copy_file_fresh_mtime(src, dst, old_mtime_ns=old_mt)
        is_dirty = dirty_set is not None and rel_path in dirty_set
        final_sha = dirty_sha if dirty_sha else (compute_sha256(src) if is_dirty else "")
        return rel_path, [blob_sha, st.st_size, st.st_mtime_ns, final_sha]

    if copy_queue:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            for rel_path, entry in pool.map(_do_copy, copy_queue):
                new_manifest[rel_path] = entry

    if len(new_manifest) != len(repo_files):
        raise RuntimeError(
            f"Incremental mirror sync reconciliation mismatch: manifest={len(new_manifest)} vs repo={len(repo_files)}"
        )
    for rel_path, _blob_sha, _dirty_sha in copy_queue:
        if not (mirror_dir / rel_path).is_file():
            raise RuntimeError(f"Mirror sync verification failed: missing copied file {rel_path}")

    _save_mirror_sync_manifest(mirror_dir, new_manifest, exclude_external=exclude_external)
    if stats_out is not None:
        stats_out.update(
            {
                "mode": 1,
                "totalFiles": len(repo_files),
                "keptFiles": kept_count,
                "comparedFiles": len(compare_queue),
                "copiedFiles": len(copy_queue),
                "deletedFiles": len(deleted_paths),
            }
        )


def _seed_manifest_after_cold_mirror(repo: Path, mirror_dir: Path, *, exclude_external: bool) -> None:
    """Populate mirror_sync_manifest.json after an initial cold robocopy mirror."""
    mirror_files = _scan_mirror_scope(mirror_dir, exclude_external=exclude_external)
    if not mirror_files:
        return
    top_items = sorted({rel.split("/", 1)[0] for rel in mirror_files})
    blob_map, dirty_set = _read_git_sync_state(repo, top_items)
    files_map: dict[str, list[Any]] = {}
    for rel_path, (size, mtime_ns) in mirror_files.items():
        is_dirty = dirty_set is not None and rel_path in dirty_set
        blob_sha = "" if (blob_map is None or is_dirty) else blob_map.get(rel_path, "")
        files_map[rel_path] = [blob_sha, size, mtime_ns, ""]
    _save_mirror_sync_manifest(mirror_dir, files_map, exclude_external=exclude_external)


def sync_windows_mirror(
    repo: Path,
    mirror_dir: Path,
    ddc_dir: Path | None,
    *,
    git_state: tuple[dict[str, str] | None, set[str] | None] | None = None,
    stats_out: dict[str, int] | None = None,
) -> None:
    mirror_dir.mkdir(parents=True, exist_ok=True)
    mirror_dir = mirror_dir.resolve()
    if ddc_dir is not None:
        ddc_dir.mkdir(parents=True, exist_ok=True)
    exclude_external = not _cooked_maps_use_external_actors(repo)
    is_warm_mirror = (mirror_dir / MIRROR_SYNC_MANIFEST_REL).is_file() or (
        mirror_dir / "TheWindsOfMurim.uproject"
    ).is_file()
    if is_warm_mirror:
        _sync_mirror_incremental(
            repo,
            mirror_dir,
            exclude_external=exclude_external,
            git_state=git_state,
            stats_out=stats_out,
        )
        return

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
    if exclude_external:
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
    _seed_manifest_after_cold_mirror(repo, mirror_dir, exclude_external=exclude_external)
    if stats_out is not None:
        stats_out["mode"] = 0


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


def is_test_source_rel_path(rel_posix: str) -> bool:
    """Return True only for established automation test module/directory paths under Source/."""
    norm = rel_posix.replace("\\", "/")
    if not norm.startswith("Source/"):
        return False
    low = norm.lower()
    return low.startswith("source/murimgametests/") or "/private/tests/" in low


def is_nonufs_only_rel_path(rel_posix: str) -> bool:
    """Return True for NonUFS data/notice paths excluded from cook and IoStore/Pak digests."""
    norm = rel_posix.replace("\\", "/")
    return norm.startswith(("Content/Data/", "Build/Notices/"))


def is_cook_safe_source_file(repo: Path, rel_posix: str) -> bool:
    """Fail-closed predicate: True only when edits to rel_posix cannot affect Cook/IoStore/CDO output."""
    norm = rel_posix.replace("\\", "/")
    if not norm.startswith("Source/"):
        return False
    if is_test_source_rel_path(norm):
        return True
    low = norm.lower()
    if not low.endswith(".cpp"):
        return False
    if norm.startswith("Source/MurimCore/Private/"):
        return True
    if not norm.startswith("Source/MurimGame/Private/"):
        return False
    if norm in COOK_MAP_ACTOR_CPPS:
        return False
    cand = repo / norm
    if not cand.is_file():
        return False
    try:
        text = cand.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    if COOK_SENSITIVE_CPP_RE.search(text) is not None:
        return False
    return COOK_UOBJECT_CTOR_RE.search(text) is None


def classify_dirty_game_paths(repo: Path, dirty_paths: list[str]) -> dict[str, list[str]]:
    """Partition dirty game paths into nonufs, cookSafeSource, cookAffecting, and stageAffecting."""
    nonufs: list[str] = []
    cook_safe_source: list[str] = []
    cook_affecting: list[str] = []
    stage_affecting: list[str] = []
    for raw in dirty_paths:
        norm = raw.replace("\\", "/")
        if is_nonufs_only_rel_path(norm):
            nonufs.append(norm)
            continue
        if norm.startswith("Build/"):
            stage_affecting.append(norm)
            if norm.startswith("Build/Windows/PipelineCaches/"):
                cook_affecting.append(norm)
            continue
        if norm.startswith("Config/") or norm == "TheWindsOfMurim.uproject":
            stage_affecting.append(norm)
            cook_affecting.append(norm)
            continue
        if norm.startswith("Source/") and (repo / norm).is_file() and is_cook_safe_source_file(repo, norm):
            cook_safe_source.append(norm)
            continue
        cook_affecting.append(norm)
    return {
        "nonufs": sorted(set(nonufs)),
        "cookSafeSource": sorted(set(cook_safe_source)),
        "cookAffecting": sorted(set(cook_affecting)),
        "stageAffecting": sorted(set(stage_affecting)),
    }


def _compute_renderer_config_digest(project_root: Path) -> str:
    """Hash Config/DefaultEngine.ini to detect renderer/Nanite setting changes that bust StaticMesh DDC."""
    path = project_root / "Config" / "DefaultEngine.ini"
    if not path.is_file():
        return ""
    try:
        text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    except OSError:
        return ""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _compute_ufs_config_digest(project_root: Path) -> str:
    """Hash .uproject and all Config/*.ini files packed into the UFS .pak container."""
    parts: dict[str, str] = {}
    uproject = project_root / "TheWindsOfMurim.uproject"
    if not uproject.is_file():
        return ""
    try:
        parts["TheWindsOfMurim.uproject"] = hashlib.sha256(
            uproject.read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        cfg_dir = project_root / "Config"
        if cfg_dir.is_dir():
            for path in sorted(cfg_dir.rglob("*.ini")):
                if path.is_file():
                    rel = path.relative_to(project_root).as_posix()
                    parts[rel] = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    except OSError:
        return ""
    return hashlib.sha256(json.dumps(parts, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _source_file_included_for_scope(rel_posix: str, scope: str) -> bool:
    if scope in ("shipping", "development"):
        if is_test_source_rel_path(rel_posix) or rel_posix.startswith("Source/MurimEditor/"):
            return False
        if rel_posix in ("Source/TheWindsOfMurimEditor.Target.cs", "Source/TheWindsOfMurimCookEditor.Target.cs"):
            return False
    elif scope == "editor_cook":
        # TheWindsOfMurimCookEditorTarget inherits TheWindsOfMurimEditorTarget, so keep both target files in scope.
        if is_test_source_rel_path(rel_posix):
            return False
    return True


def _compute_source_build_digest(project_root: Path, uat_path: Path, *, scope: str = "all") -> str:
    source_dir = project_root / "Source"
    uproject_path = project_root / "TheWindsOfMurim.uproject"
    if not source_dir.is_dir() or not uproject_path.is_file():
        return ""
    try:
        project_version = read_default_game_ini_version(project_root)
        source_hashes: dict[str, str] = {}
        for path in sorted(source_dir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(project_root).as_posix()
            if not _source_file_included_for_scope(rel, scope):
                continue
            source_hashes[rel] = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        if not source_hashes:
            return ""
        uproject_sha = hashlib.sha256(uproject_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    except (OSError, ValueError):
        return ""
    payload: dict[str, Any] = {
        "schema": 2,
        "sourceFiles": source_hashes,
        "uprojectSha256": uproject_sha,
        "projectVersion": project_version,
        "engineBuildVersionSha256": _read_engine_build_version_sha(uat_path),
    }
    if scope == "all":
        payload["shippingDebugInfo"] = _shipping_debug_info_enabled()
        payload["editorDebugInfo"] = _editor_debug_info_enabled()
    elif scope == "shipping":
        payload["scope"] = "shipping"
        payload["shippingDebugInfo"] = _shipping_debug_info_enabled()
    elif scope == "development":
        payload["scope"] = "development"
        payload["editorDebugInfo"] = _editor_debug_info_enabled()
    else:
        payload["scope"] = scope
        payload["editorDebugInfo"] = _editor_debug_info_enabled()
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
        filtered_modules: dict[str, str] = {}
        dll_hashes: dict[str, str] = {}
        for mod_name, rel_dll in sorted(listed.items()):
            if mod_name == "MurimGameTests":
                continue
            if not isinstance(mod_name, str) or not isinstance(rel_dll, str) or not rel_dll.strip():
                return ""
            dll_path = (bin_dir / rel_dll).resolve()
            if bin_resolved not in dll_path.parents or not dll_path.is_file():
                return ""
            filtered_modules[mod_name] = rel_dll
            dll_hashes[mod_name] = compute_sha256(dll_path)
    except (OSError, ValueError, TypeError):
        return ""
    payload = {
        "buildId": data.get("BuildId", ""),
        "modules": filtered_modules,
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


def compute_cook_and_stage_digests_from_tree(repo: Path, listed: list[str]) -> tuple[str, str]:
    """Compute fail-closed cook and stage input digests from `git ls-tree` output lines."""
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
        if rel.startswith("Source/") and is_cook_safe_source_file(repo, rel):
            continue
        cook_entries.append(line)
    cook_digest = hashlib.sha256("\n".join(cook_entries).encode("utf-8")).hexdigest() if cook_entries else ""
    stage_payload = "\n".join(stage_entries) if stage_entries else "empty-stage-build-inputs"
    stage_digest = hashlib.sha256(stage_payload.encode("utf-8")).hexdigest()
    return cook_digest, stage_digest


def _compute_cook_and_stage_digests(repo: Path, commit_sha: str) -> tuple[str, str]:
    """Compute cook-inputs and stage-inputs digests in a single git ls-tree pass."""
    listed = _git_clean_ls_tree(
        repo,
        commit_sha,
        ("Content", "Build", "Config", "Source", "TheWindsOfMurim.uproject"),
    )
    if listed is None:
        return "", ""
    return compute_cook_and_stage_digests_from_tree(repo, listed)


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


def _match_scoped_receipt_sources(
    receipt: dict[str, Any],
    *,
    same_platform: bool,
    same_target_cfg: bool,
    source_digest: str,
    editor_source_digest: str,
    target_source_digest: str,
) -> tuple[bool, bool]:
    ed_ok = (
        bool(editor_source_digest) and receipt.get("editorSourceDigest") == editor_source_digest
        if "editorSourceDigest" in receipt
        else bool(source_digest) and receipt.get("sourceDigest") == source_digest
    )
    tgt_ok = (
        bool(target_source_digest) and receipt.get("shippingSourceDigest") == target_source_digest
        if "shippingSourceDigest" in receipt
        else bool(source_digest) and receipt.get("sourceDigest") == source_digest
    )
    return (same_platform and ed_ok), (same_platform and same_target_cfg and tgt_ok)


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
    editor_source_digest = _compute_source_build_digest(project_root, uat_path, scope="editor_cook")
    target_scope = "development" if client_config == "Development" else "shipping"
    target_source_digest = _compute_source_build_digest(project_root, uat_path, scope=target_scope)
    editor_digest = _compute_editor_modules_digest(project_root)
    target_digest = _compute_target_binary_digest(project_root, artifact_prefix, client_config)
    cook_digest, stage_digest = _compute_cook_and_stage_digests(repo, commit_sha)
    compression_digest = _compute_compression_config_digest(project_root)
    engine_ver_sha = _read_engine_build_version_sha(uat_path)
    cook_provenance = _compute_cook_output_provenance(project_root, artifact_prefix)
    stamp_nonce = _read_cook_stamp_nonce(project_root)

    same_platform = receipt.get("platform") == platform
    same_target_cfg = receipt.get("clientConfig") == client_config and receipt.get("artifactPrefix") == artifact_prefix
    editor_source_matches, target_source_matches = _match_scoped_receipt_sources(
        receipt,
        same_platform=same_platform,
        same_target_cfg=same_target_cfg,
        source_digest=source_digest,
        editor_source_digest=editor_source_digest,
        target_source_digest=target_source_digest,
    )
    no_compile_editor = all(
        (not force_build, editor_source_matches, bool(editor_digest), receipt.get("editorModulesDigest") == editor_digest)
    )
    # RunUAT -skipbuild skips both Editor and Target builds, so skip_build requires no_compile_editor.
    skip_build = all(
        (no_compile_editor, target_source_matches, bool(target_digest), receipt.get("targetBinaryDigest") == target_digest)
    )
    cook_matches = all(
        (
            bool(cook_digest),
            same_platform,
            same_target_cfg,
            receipt.get("cookInputsDigest") == cook_digest,
            receipt.get("engineBuildVersionSha256", "") == engine_ver_sha,
        )
    )
    provenance_matches = all(
        (
            bool(cook_provenance),
            receipt.get("cookOutputProvenance") == cook_provenance,
            bool(stamp_nonce),
            receipt.get("cookStampNonce") == stamp_nonce,
        )
    )
    skip_cook = all((not clean_cook, no_compile_editor, cook_matches, provenance_matches))
    return {
        "sourceDigest": source_digest,
        "editorSourceDigest": editor_source_digest,
        "shippingSourceDigest": target_source_digest,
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


def _hash_slice_sha256(item: tuple[Path, int, int]) -> bytes:
    path, offset, length = item
    h = hashlib.sha256()
    with path.open("rb") as handle:
        if offset:
            handle.seek(offset)
        rem = length
        while rem > 0:
            block = handle.read(min(4 * 1024 * 1024, rem))
            if not block:
                break
            h.update(block)
            rem -= len(block)
    return h.digest()


def hash_files_chunked_parallel(items: list[tuple[str, Path]]) -> dict[str, str]:
    """Compute cryptographic parallel 16 MiB-chunked Merkle SHA-256 digests (~0.3s for 2.7 GB on NVMe)."""
    if not items:
        return {}
    slices: list[tuple[str, int, Path, int, int]] = []
    slice_counts: dict[str, int] = {}
    for rel_key, path in items:
        sz = path.stat().st_size
        if sz <= FAST_CHUNK_DIGEST_BYTES:
            slices.append((rel_key, 0, path, 0, sz))
            slice_counts[rel_key] = 1
            continue
        idx = 0
        for off in range(0, sz, FAST_CHUNK_DIGEST_BYTES):
            slices.append((rel_key, idx, path, off, min(FAST_CHUNK_DIGEST_BYTES, sz - off)))
            idx += 1
        slice_counts[rel_key] = idx

    workers = min(12, max(2, os.cpu_count() or 4))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        digests = list(pool.map(_hash_slice_sha256, [(p, o, n) for _, _, p, o, n in slices]))

    grouped: dict[str, list[bytes]] = {k: [b""] * cnt for k, cnt in slice_counts.items()}
    for (rel_key, idx, _p, _o, _n), chunk_dig in zip(slices, digests, strict=True):
        grouped[rel_key][idx] = chunk_dig

    out: dict[str, str] = {}
    for rel_key, parts in grouped.items():
        if len(parts) == 1:
            out[rel_key] = parts[0].hex()
        else:
            root_h = hashlib.sha256(b"murim-chunked-sha256-v1\n")
            for part in parts:
                root_h.update(part)
            out[rel_key] = root_h.hexdigest()
    return out


def _is_mutable_binary_alias(project_root: Path, artifact_prefix: str, rel: str, item: Path) -> bool:
    """True if staged item shares an inode with mutable Binaries/Win64/** or Intermediate/Staging/ outputs."""
    bin_prefix = f"{artifact_prefix}/Binaries/Win64/"
    if rel.startswith(bin_prefix):
        sub_rel = rel[len(bin_prefix) :]
        mirror_bin = project_root / "Binaries" / "Win64" / Path(sub_rel)
        return mirror_bin.is_file() and os.path.samefile(item, mirror_bin)
    if rel == f"{artifact_prefix}.exe":
        boot = project_root / "Intermediate" / "Staging" / f"{artifact_prefix}.exe"
        return boot.is_file() and os.path.samefile(item, boot)
    return False


def commit_staged_windows_cache(project_root: Path, staging_cache_root: Path) -> None:
    """Atomically swap a verified speculative stage-cache directory into STAGE_CACHE_REL."""
    cache_root = project_root / STAGE_CACHE_REL
    if staging_cache_root.resolve() == cache_root.resolve():
        return
    backup = cache_root.with_name(f"{cache_root.name}.old-{uuid.uuid4().hex[:8]}")
    had_old = cache_root.exists()
    if had_old:
        os.replace(cache_root, backup)
    try:
        os.replace(staging_cache_root, cache_root)
    except OSError:
        if had_old and backup.exists() and not cache_root.exists():
            with contextlib.suppress(OSError):
                os.replace(backup, cache_root)
        raise
    if had_old and backup.exists():
        with contextlib.suppress(OSError):
            shutil.rmtree(backup)


def _cache_staged_windows(
    project_root: Path,
    stage_dir: Path,
    artifact_prefix: str,
    *,
    precomputed_digests: dict[str, str] | None = None,
    target_root: Path | None = None,
) -> dict[str, Any]:
    try:
        staged_win = locate_staged_windows_root(stage_dir)
    except FileNotFoundError:
        return {}
    global_utoc = staged_win / artifact_prefix / "Content" / "Paks" / "global.utoc"
    if not global_utoc.is_file():
        return {}
    cache_root = target_root if target_root is not None else (project_root / STAGE_CACHE_REL)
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
        if _is_mutable_binary_alias(project_root, artifact_prefix, rel, item):
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                dst.unlink()
            shutil.copy2(item, dst)
        else:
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


def _verify_stage_cache(
    cache_root: Path,
    stage_meta: Any,
    artifact_prefix: str,
    *,
    ignore_rels: frozenset[str] = frozenset(),
) -> dict[str, list[int]] | None:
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
    expected_checked: dict[str, str] = {}
    for rel, expected in manifest.items():
        if not isinstance(rel, str) or not isinstance(expected, list) or len(expected) != 2:
            return None
        expected_digest = file_digests.get(rel)
        if not isinstance(expected_digest, str) or not expected_digest:
            return None
        cand = cache_root / rel
        if not cand.is_file():
            return None
        if rel in ignore_rels:
            continue
        st = cand.stat()
        if st.st_size != expected[0] or st.st_mtime_ns != expected[1]:
            return None
        to_hash.append((rel, cand))
        expected_checked[rel] = expected_digest
    try:
        actual_digests = _hash_stage_files_parallel(to_hash)
    except OSError:
        return None
    if actual_digests != expected_checked:
        return None
    return manifest


def _stage_ufs_signature(
    artifact_prefix: str,
    platform: str,
    client_config: str,
    cook_digest: str,
    stage_digest: str,
    compression_digest: str,
    ufs_config_digest: str,
    engine_ver_sha: str,
) -> str:
    """Signature for UFS/Pak/IoStore/Engine-DLL stage files independent of the game C++ binary."""
    if not (cook_digest and stage_digest and ufs_config_digest):
        return ""
    payload = {
        "schema": 1,
        "artifactPrefix": artifact_prefix,
        "platform": platform,
        "clientConfig": client_config,
        "cookInputsDigest": cook_digest,
        "stageInputsDigest": stage_digest,
        "compressionConfigDigest": compression_digest,
        "ufsConfigDigest": ufs_config_digest,
        "engineBuildVersionSha256": engine_ver_sha,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _format_manifest_timestamp(path: Path) -> str:
    mtime = path.stat().st_mtime
    ms = int((mtime % 1.0) * 1000.0)
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(mtime)) + f".{ms:03d}Z"


def _refresh_nonufs_manifest(
    dst_win: Path,
    artifact_prefix: str,
    refresh_dirs: list[Path],
    *,
    refresh_files: list[Path] | None = None,
) -> None:
    manifest_path = dst_win / "Manifest_NonUFSFiles_Win64.txt"
    if not manifest_path.is_file():
        return
    refresh_prefixes = (
        f"{artifact_prefix}/Content/Data/",
        f"{artifact_prefix}/Build/Notices/",
    )
    refresh_exact = {
        item.relative_to(dst_win).as_posix()
        for item in (refresh_files or [])
        if item.is_file()
    }
    kept = [
        line
        for line in manifest_path.read_text(encoding="utf-8", errors="replace").splitlines()
        if not line.replace("\\", "/").startswith(refresh_prefixes)
        and line.replace("\\", "/").split("\t", 1)[0] not in refresh_exact
    ]
    for folder in refresh_dirs:
        if not folder.is_dir():
            continue
        for item in sorted(folder.rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(dst_win).as_posix()
            kept.append(f"{rel}\t{_format_manifest_timestamp(item)}")
    for item in refresh_files or []:
        if item.is_file():
            rel = item.relative_to(dst_win).as_posix()
            kept.append(f"{rel}\t{_format_manifest_timestamp(item)}")
    kept.sort()
    # Unlink first so writing never mutates the hardlinked cached manifest.
    manifest_path.unlink()
    manifest_path.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8", newline="\n")


def _assemble_staged_windows_from_cache(
    project_root: Path,
    stage_dir: Path,
    artifact_prefix: str,
    cache_root: Path,
    manifest: dict[str, list[int]],
    *,
    override_files: dict[str, Path] | None = None,
) -> float:
    """Hardlink cached UFS/Pak tree, apply any binary overrides, and refresh NonUFS Data/Notices."""
    overrides = override_files or {}
    started = time.monotonic()
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    dst_win = stage_dir / "Windows"
    dst_win.mkdir(parents=True, exist_ok=True)
    for rel in sorted(manifest.keys()):
        if rel in overrides:
            continue
        _hardlink_or_copy(cache_root / rel, dst_win / rel)
    refresh_files: list[Path] = []
    for rel, src_path in sorted(overrides.items()):
        dst_file = dst_win / rel
        # Always copy overridden binaries (never hardlink) so stage/cache never alias mutable Binaries/Win64/.
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dst_file)
        refresh_files.append(dst_file)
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
    _refresh_nonufs_manifest(dst_win, artifact_prefix, refresh_dirs, refresh_files=refresh_files or None)
    return round(time.monotonic() - started, 2)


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
    return _assemble_staged_windows_from_cache(project_root, stage_dir, artifact_prefix, cache_root, manifest)


def _try_fast_binary_stage_refresh(
    project_root: Path,
    stage_dir: Path,
    artifact_prefix: str,
    client_config: str,
    receipt: dict[str, Any],
    expected_ufs_sig: str,
    verified_manifest: dict[str, list[int]] | None = None,
) -> float | None:
    """Assemble staged Windows build from verified UFS/Pak cache + newly built game executable + NonUFS."""
    if client_config != "Shipping":
        return None
    if not expected_ufs_sig or receipt.get("stageUfsSignature") != expected_ufs_sig:
        return None
    exe_name = (
        f"{artifact_prefix}.exe"
        if client_config == "Development"
        else f"{artifact_prefix}-Win64-{client_config}.exe"
    )
    built_exe = project_root / "Binaries" / "Win64" / exe_name
    if not built_exe.is_file():
        return None
    cache_root = project_root / STAGE_CACHE_REL
    game_bin_rel = f"{artifact_prefix}/Binaries/Win64/{exe_name}"
    manifest = (
        verified_manifest
        if verified_manifest is not None
        else _verify_stage_cache(
            cache_root,
            receipt.get("stageCacheMeta"),
            artifact_prefix,
            ignore_rels=frozenset({game_bin_rel}),
        )
    )
    if manifest is None:
        return None
    return _assemble_staged_windows_from_cache(
        project_root,
        stage_dir,
        artifact_prefix,
        cache_root,
        manifest,
        override_files={game_bin_rel: built_exe},
    )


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
    recompute_binary: bool | None = None,
    recompute_editor: bool | None = None,
    recompute_cook: bool | None = None,
    preserve_editor_source_digest: str | None = None,
) -> None:
    do_bin = recompute_outputs if recompute_binary is None else recompute_binary
    do_ed = recompute_outputs if recompute_editor is None else recompute_editor
    do_cook = recompute_outputs if recompute_cook is None else recompute_cook
    target_digest = (
        _compute_target_binary_digest(project_root, artifact_prefix, client_config)
        if do_bin
        else str(build_plan.get("targetBinaryDigest") or "")
    )
    editor_digest = (
        _compute_editor_modules_digest(project_root)
        if do_ed
        else str(build_plan.get("editorModulesDigest") or "")
    )
    cook_provenance = (
        _compute_cook_output_provenance(project_root, artifact_prefix)
        if do_cook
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
    ufs_cfg_digest = str(build_plan.get("ufsConfigDigest") or _compute_ufs_config_digest(project_root))
    stage_ufs_sig = (
        _stage_ufs_signature(
            artifact_prefix,
            platform,
            client_config,
            build_plan["cookDigest"],
            build_plan["stageDigest"],
            build_plan["compressionConfigDigest"],
            ufs_cfg_digest,
            build_plan["engineBuildVersionSha256"],
        )
        if stage_cache_meta
        else ""
    )
    editor_src_digest = (
        preserve_editor_source_digest
        if preserve_editor_source_digest is not None
        else str(build_plan.get("editorSourceDigest") or build_plan["sourceDigest"])
    )
    payload = {
        "schemaVersion": 2,
        "platform": platform,
        "clientConfig": client_config,
        "artifactPrefix": artifact_prefix,
        "commitSha": commit_sha,
        "sourceDigest": build_plan["sourceDigest"],
        "shippingSourceDigest": str(build_plan.get("shippingSourceDigest") or build_plan["sourceDigest"]),
        "editorSourceDigest": editor_src_digest,
        "editorModulesDigest": editor_digest,
        "targetBinaryDigest": target_digest,
        "cookInputsDigest": build_plan["cookDigest"],
        "stageInputsDigest": build_plan["stageDigest"],
        "compressionConfigDigest": build_plan["compressionConfigDigest"],
        "rendererConfigDigest": str(build_plan.get("rendererConfigDigest") or _compute_renderer_config_digest(project_root)),
        "ufsConfigDigest": ufs_cfg_digest,
        "engineBuildVersionSha256": build_plan["engineBuildVersionSha256"],
        "cookStampNonce": cook_stamp_nonce,
        "cookOutputProvenance": cook_provenance,
        "stageCacheSignature": stage_sig,
        "stageUfsSignature": stage_ufs_sig,
        "stageCacheMeta": stage_cache_meta or {},
        "updatedAtUtc": state_mod.utc_now_iso(),
    }
    state_mod.atomic_write_text(project_root / RELEASE_RECEIPT_REL, json.dumps(payload, indent=2) + "\n")


def invalidate_receipt_fields(
    project_root: Path,
    receipt: dict[str, Any],
    *,
    clear_cook: bool,
    clear_binary: bool,
    clear_editor: bool,
) -> None:
    """Selectively clear invalidated receipt fields while preserving independently verified caches."""
    if not receipt or (clear_cook and clear_binary and clear_editor and not receipt.get("stageCacheMeta")):
        (project_root / RELEASE_RECEIPT_REL).unlink(missing_ok=True)
        return
    updated = dict(receipt)
    if clear_cook:
        updated["cookInputsDigest"] = ""
        updated["cookStampNonce"] = ""
        updated["cookOutputProvenance"] = ""
        updated["stageCacheSignature"] = ""
        updated["stageUfsSignature"] = ""
    if clear_binary:
        updated["targetBinaryDigest"] = ""
        updated["shippingSourceDigest"] = ""
        updated["stageCacheSignature"] = ""
    if clear_editor:
        updated["editorModulesDigest"] = ""
        updated["editorSourceDigest"] = ""
        updated["sourceDigest"] = ""
        updated["stageCacheSignature"] = ""
    updated["updatedAtUtc"] = state_mod.utc_now_iso()
    state_mod.atomic_write_text(project_root / RELEASE_RECEIPT_REL, json.dumps(updated, indent=2) + "\n")


def _is_tcp_listening(host: str, port: int, timeout: float = 0.15) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _normalize_win_path_key(raw: str) -> str:
    cleaned = raw.strip().strip('"').strip("'")
    if not cleaned:
        return ""
    try:
        return os.path.normcase(os.path.normpath(str(Path(cleaned).resolve())))
    except OSError:
        return os.path.normcase(os.path.normpath(cleaned))


def _query_win_process_cmdline(kernel32: Any, ntdll: Any, pid: int, unicode_cls: Any) -> str:
    process_query_limited = 0x1000
    proc_cmdline_class = 60
    handle = kernel32.OpenProcess(process_query_limited, False, pid)
    if not handle:
        return ""
    try:
        buf_size = 4096
        for _ in range(2):
            needed = ctypes.c_ulong(0)
            buf = ctypes.create_string_buffer(buf_size)
            status = ntdll.NtQueryInformationProcess(handle, proc_cmdline_class, buf, buf_size, ctypes.byref(needed))
            if status == 0:
                u_str = unicode_cls.from_buffer(buf)
                if u_str.Buffer and u_str.Length:
                    return ctypes.wstring_at(u_str.Buffer, u_str.Length // 2)
                return ""
            if needed.value > buf_size and needed.value <= 65536:
                buf_size = int(needed.value) + 64
                continue
            return ""
    finally:
        kernel32.CloseHandle(handle)
    return ""


def _list_windows_processes(exe_prefixes: tuple[str, ...]) -> list[tuple[int, str, str]]:
    """Return (pid, exe_name, cmdline) for Windows processes matching exe_prefixes via Win32 API."""
    if os.name != "nt":
        return []
    win_dll = getattr(ctypes, "WinDLL", None)
    if win_dll is None:
        return []
    from ctypes import wintypes

    class _ProcessEntry32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.POINTER(wintypes.ULONG)),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    class _UnicodeString(ctypes.Structure):
        _fields_ = [
            ("Length", wintypes.USHORT),
            ("MaximumLength", wintypes.USHORT),
            ("Buffer", wintypes.LPWSTR),
        ]

    try:
        kernel32 = win_dll("kernel32", use_last_error=True)
        ntdll = win_dll("ntdll", use_last_error=True)
        kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry32W)]
        kernel32.Process32FirstW.restype = wintypes.BOOL
        kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry32W)]
        kernel32.Process32NextW.restype = wintypes.BOOL
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        ntdll.NtQueryInformationProcess.argtypes = [
            wintypes.HANDLE,
            wintypes.ULONG,
            ctypes.c_void_p,
            wintypes.ULONG,
            ctypes.POINTER(wintypes.ULONG),
        ]
        ntdll.NtQueryInformationProcess.restype = wintypes.LONG
    except (OSError, AttributeError):
        return []

    snap = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
    if not snap or snap == wintypes.HANDLE(-1).value:
        return []
    prefixes_low = tuple(p.lower() for p in exe_prefixes)
    found: list[tuple[int, str, str]] = []
    try:
        entry = _ProcessEntry32W()
        entry.dwSize = ctypes.sizeof(entry)
        if kernel32.Process32FirstW(snap, ctypes.byref(entry)):
            while True:
                exe_name = entry.szExeFile
                if exe_name.lower().startswith(prefixes_low):
                    pid = int(entry.th32ProcessID)
                    cmdline = _query_win_process_cmdline(kernel32, ntdll, pid, _UnicodeString)
                    found.append((pid, exe_name, cmdline))
                if not kernel32.Process32NextW(snap, ctypes.byref(entry)):
                    break
    finally:
        kernel32.CloseHandle(snap)
    return found


def _extract_uba_dir_and_port(cmdline: str) -> tuple[str, int]:
    """Parse -dir=<path> and -port=[host:]<port> from a UbaCacheService.exe command line."""
    dir_val = ""
    port_val = UBA_CACHE_DEFAULT_PORT
    try:
        tokens = shlex.split(cmdline, posix=False)
    except ValueError:
        tokens = cmdline.split()
    for tok in tokens:
        clean = tok.strip('"').strip("'")
        low = clean.lower()
        if low.startswith("-dir="):
            dir_val = _normalize_win_path_key(clean[5:])
        elif low.startswith("-port="):
            raw_port = clean[6:].strip('"').strip("'")
            if ":" in raw_port:
                raw_port = raw_port.rsplit(":", 1)[-1]
            with contextlib.suppress(ValueError):
                port_val = int(raw_port)
    return dir_val, port_val


def _choose_uba_cache_port(desired_dir_key: str, base_port: int, host: str) -> tuple[int, bool]:
    """Return (port, already_running_for_desired_dir) avoiding split-brain and unverified listeners."""
    procs = _list_windows_processes(("ubacacheservice",))
    occupied_ports: set[int] = set()
    for _pid, _exe, cmdline in procs:
        if not cmdline:
            continue
        p_dir, p_port = _extract_uba_dir_and_port(cmdline)
        if p_port > 0:
            occupied_ports.add(p_port)
        if p_dir == desired_dir_key and p_port > 0 and _is_tcp_listening(host, p_port):
            return p_port, True

    # Never attach to an unverified listener on base_port; only use base_port when genuinely free.
    if base_port not in occupied_ports and not _is_tcp_listening(host, base_port):
        return base_port, False

    offset = int(hashlib.sha256(desired_dir_key.encode("utf-8")).hexdigest()[:8], 16) % UBA_CACHE_ALT_PORT_COUNT
    for step in range(UBA_CACHE_ALT_PORT_COUNT):
        cand = UBA_CACHE_ALT_PORT_START + ((offset + step) % UBA_CACHE_ALT_PORT_COUNT)
        if cand not in occupied_ports and not _is_tcp_listening(host, cand):
            return cand, False
    return 0, False


def _uba_pid_owns_port_and_dir(pid: int, desired_dir_key: str, port: int) -> bool:
    for proc_pid, _exe, cmdline in _list_windows_processes(("ubacacheservice",)):
        if proc_pid == pid and cmdline:
            p_dir, p_port = _extract_uba_dir_and_port(cmdline)
            if p_dir == desired_dir_key and p_port == port:
                return True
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
        base_port = int(os.environ.get("TWOM_UBA_CACHE_PORT", str(UBA_CACHE_DEFAULT_PORT)))
    except ValueError:
        base_port = UBA_CACHE_DEFAULT_PORT
    host = "127.0.0.1"
    cache_dir = (ddc_dir / "UbaCache").resolve()
    desired_dir_key = _normalize_win_path_key(str(cache_dir))
    port, already_running = _choose_uba_cache_port(desired_dir_key, base_port, host)
    if port <= 0:
        return ""
    endpoint = f"{host}:{port}"
    if already_running:
        return endpoint
    cache_dir.mkdir(parents=True, exist_ok=True)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        proc = subprocess.Popen(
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
        if proc.poll() is not None:
            return ""
        if _is_tcp_listening(host, port, timeout=0.1) and _uba_pid_owns_port_and_dir(proc.pid, desired_dir_key, port):
            return endpoint
        time.sleep(0.1)
    if proc.poll() is None:
        with contextlib.suppress(OSError):
            proc.terminate()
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


def _strip_win_extended_prefix(raw: str) -> str:
    cleaned = raw.strip().strip('"').strip("'")
    for prefix in ("\\\\?\\", "//?/"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
            break
    return _normalize_win_path_key(cleaned)


def _zen_http_get(port: int, path: str, *, accept_json: bool = False, timeout: float = 0.5) -> tuple[int, str]:
    url = f"http://127.0.0.1:{port}{path}"
    headers = {"Accept": "application/json"} if accept_json else {}
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(getattr(resp, "status", 200) or 200)
            body = resp.read().decode("utf-8", errors="replace")
            return status, body
    except (urllib.error.URLError, OSError, ValueError):
        return 0, ""


def _zen_health_info(port: int) -> dict[str, Any] | None:
    status, body = _zen_http_get(port, "/health/info", accept_json=True)
    if status != 200 or not body:
        return None
    try:
        data = json.loads(body)
        return data if isinstance(data, dict) else None
    except ValueError:
        return None


def _zen_is_ready(port: int) -> bool:
    status, _body = _zen_http_get(port, "/health/ready")
    return status == 200


def _read_projectstore_zen_port(project_root: Path | None) -> int | None:
    if project_root is None:
        return None
    store_path = project_root / COOK_STORE_REL
    if not store_path.is_file():
        return None
    try:
        data = json.loads(store_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    zen_cfg = data.get("zenserver") if isinstance(data, dict) else None
    port = zen_cfg.get("hostport") if isinstance(zen_cfg, dict) else None
    if isinstance(port, int) and 1 <= port <= 65535:
        return port
    return None


def _find_zen_tools(uat_path: Path) -> tuple[Path | None, Path | None, Path | None]:
    """Locate (zenserver.exe, zen.exe, security-config.json) for UE 5.8."""
    if len(uat_path.parents) < 4:
        return None, None, None
    ue_bin = uat_path.parents[3] / "Engine" / "Binaries" / "Win64"
    zen_cli = ue_bin / "zen.exe"
    if not zen_cli.is_file():
        return None, None, None
    local_app = os.environ.get("LOCALAPPDATA", "").strip()
    install_dir = Path(local_app) / "UnrealEngine" / "Common" / "Zen" / "Install" if local_app else None
    installed_srv = (install_dir / "zenserver.exe") if install_dir is not None else None
    sec_cfg = (install_dir / "security-config.json") if install_dir is not None else None
    if installed_srv is not None and installed_srv.is_file():
        srv_exe: Path | None = installed_srv
    else:
        fallback = ue_bin / "zenserver.exe"
        srv_exe = fallback if fallback.is_file() else None
    return srv_exe, zen_cli, (sec_cfg if (sec_cfg is not None and sec_cfg.is_file()) else None)


def _pick_alt_zen_port(expected_data_key: str) -> tuple[int, bool]:
    """Select deterministic port in 8559..8599; return (port, already_ready) or (0, False) if all occupied."""
    offset = int(hashlib.sha256(expected_data_key.encode("utf-8")).hexdigest()[:8], 16) % ZEN_ALT_PORT_COUNT
    for step in range(ZEN_ALT_PORT_COUNT):
        cand = ZEN_ALT_PORT_START + ((offset + step) % ZEN_ALT_PORT_COUNT)
        info = _zen_health_info(cand)
        if info is not None:
            cand_root = _strip_win_extended_prefix(str(info.get("DataRoot", "")))
            if cand_root == expected_data_key and _zen_is_ready(cand):
                return cand, True
            continue
        if not _is_tcp_listening("127.0.0.1", cand):
            return cand, False
    return 0, False


def _zen_port_matches_data_root(port: int, expected_key: str) -> bool:
    info = _zen_health_info(port)
    if info is None:
        return False
    running_key = _strip_win_extended_prefix(str(info.get("DataRoot", "")))
    return running_key == expected_key and _zen_is_ready(port)


def ensure_zen_server_running(
    uat_path: Path,
    ddc_dir: Path | None,
    *,
    project_root: Path | None = None,
    skip_cook: bool = False,
    wait_timeout_sec: float = 12.0,
) -> str:
    """Ensure a UE 5.8 ZenServer for ddc_dir/Zen is ready (never killing unrelated instances)."""
    if os.name != "nt" or ddc_dir is None or os.environ.get("TWOM_DISABLE_ZEN_PRESTART") == "1":
        return ""
    srv_exe, zen_cli, sec_cfg = _find_zen_tools(uat_path)
    if srv_exe is None or zen_cli is None:
        return ""
    expected_data_dir = (ddc_dir / "Zen").resolve()
    expected_data_dir.mkdir(parents=True, exist_ok=True)
    expected_key = _strip_win_extended_prefix(str(expected_data_dir))

    target_port = (_read_projectstore_zen_port(project_root) if skip_cook else None) or ZEN_DEFAULT_PORT
    if _zen_port_matches_data_root(target_port, expected_key):
        return f"127.0.0.1:{target_port}"
    if _is_tcp_listening("127.0.0.1", target_port):
        # Never terminate an unrelated listener or another DDC's ZenServer; isolate on an alternate port.
        if skip_cook:
            return ""
        target_port, already_ready = _pick_alt_zen_port(expected_key)
        if target_port <= 0:
            return ""
        if already_ready:
            return f"127.0.0.1:{target_port}"

    cmd = [
        str(srv_exe),
        "--port",
        str(target_port),
        "--data-dir",
        str(expected_data_dir),
        "--http",
        "asio",
        "--gc-cache-duration-seconds",
        "1209600",
        "--gc-interval-seconds",
        "21600",
        "--gc-low-diskspace-threshold",
        "2147483648",
        "--cache-bucket-limit-overwrites",
        "--quiet",
        "--restrict-content-types",
        "--allow-external-oidctoken-exe=false",
    ]
    if sec_cfg is not None:
        cmd.extend(["--security-config-path", str(sec_cfg)])
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        subprocess.Popen(
            cmd,
            cwd=str(srv_exe.parent),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
            close_fds=True,
        )
    except OSError:
        return ""
    deadline = time.monotonic() + max(0.5, float(wait_timeout_sec))
    while time.monotonic() < deadline:
        if _zen_port_matches_data_root(target_port, expected_key):
            return f"127.0.0.1:{target_port}"
        time.sleep(0.05)
    return ""


COOK_FAST_FLAGS: tuple[str, ...] = (
    "-FastExit",
    "-LoadOnlyHostAndTargetPlatformModules",
    "-notraceserver",
    "-traceautostart=0",
    "-notracethreading",
    "-buildmachine",
)
PAK_FAST_FLAGS: tuple[str, ...] = (
    "-ddc=(ZenLocal)",
    "-notraceserver",
    "-traceautostart=0",
    "-notracethreading",
)


def _zen_endpoint_cli_args(zen_endpoint: str) -> list[str]:
    if not zen_endpoint:
        return []
    args = [f"-NoZenAutoLaunch={zen_endpoint}", "-ini:Engine:[Zen]:AutoLaunch=false"]
    if ":" in zen_endpoint:
        host_part, port_str = zen_endpoint.rsplit(":", 1)
        with contextlib.suppress(ValueError):
            port_num = int(port_str)
            if port_num != ZEN_DEFAULT_PORT:
                args.extend(
                    [
                        f"-ini:Engine:[Zen.ConnectExisting]:HostName={host_part}",
                        f"-ini:Engine:[Zen.ConnectExisting]:Port={port_num}",
                    ]
                )
    return args


def resolve_ue_direct_tools(uat_path: Path) -> dict[str, Path | None]:
    """Locate UE bundled dotnet.exe, UnrealBuildTool.dll, UnrealEditor-Cmd.exe, and UnrealPak.exe."""
    if len(uat_path.parents) < 4:
        return {"dotnet": None, "ubtDll": None, "editorCmd": None, "unrealPak": None}
    ue_root = uat_path.parents[3]
    dotnet_root = ue_root / "Engine" / "Binaries" / "ThirdParty" / "DotNet"
    dotnet_exe: Path | None = None
    if dotnet_root.is_dir():
        cands = sorted(dotnet_root.glob("*/win-x64/dotnet.exe"), reverse=True)
        if cands:
            dotnet_exe = cands[0]
    ubt_dll = ue_root / "Engine" / "Binaries" / "DotNET" / "UnrealBuildTool" / "UnrealBuildTool.dll"
    editor_cmd = ue_root / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"
    unreal_pak = ue_root / "Engine" / "Binaries" / "Win64" / "UnrealPak.exe"
    return {
        "dotnet": dotnet_exe if (dotnet_exe is not None and dotnet_exe.is_file()) else None,
        "ubtDll": ubt_dll if ubt_dll.is_file() else None,
        "editorCmd": editor_cmd if editor_cmd.is_file() else None,
        "unrealPak": unreal_pak if unreal_pak.is_file() else None,
    }


class _WinMemoryStatusEx(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_uint32),
        ("dwMemoryLoad", ctypes.c_uint32),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


def _has_ample_physical_memory(min_free_gb: float = 16.0) -> bool:
    """Return True on Windows when at least min_free_gb of physical RAM is free and watchdog override is unset."""
    if os.name != "nt" or os.environ.get("TWOM_KEEP_UBA_MEM_WATCHDOG", "").strip() == "1":
        return False
    try:
        windll = getattr(ctypes, "windll", None)
        if windll is None:
            return False
        status = _WinMemoryStatusEx()
        status.dwLength = ctypes.sizeof(_WinMemoryStatusEx)
        if not windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return False
        return status.ullAvailPhys >= int(min_free_gb * (1024**3))
    except (OSError, AttributeError, ValueError):
        return False


def build_direct_ubt_cmd(
    dotnet_exe: Path,
    ubt_dll: Path,
    project_file: Path,
    target_name: str,
    platform: str,
    config: str,
    *,
    uba_cache_endpoint: str = "",
    strip_shipping_debug: bool = False,
    max_parallel_actions: int | None = None,
) -> list[str]:
    """Build direct dotnet UnrealBuildTool.dll command line for a single UE target."""
    parallel_arg = (
        f"-MaxParallelActions={int(max_parallel_actions)}"
        if max_parallel_actions is not None and max_parallel_actions > 0
        else "-AllCores"
    )
    cmd = [
        str(dotnet_exe),
        str(ubt_dll),
        target_name,
        platform,
        config,
        f"-Project={project_file}",
        f"-remoteini={project_file.parent}",
        parallel_arg,
        "-EnableUHTInputCache",
        "-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=0",
        "-ini:Engine:[DevOptions.Shaders]:PercentageUnusedShaderCompilingThreads=0",
        "-WaitMutex",
        "-NoHotReload",
        "-Progress",
    ]
    if _has_ample_physical_memory():
        cmd.append("-UBADisableWaitOnMem")
    if strip_shipping_debug:
        cmd.extend(["-NoDebugInfo", "-NoLinkerDebugInfo"])
    if uba_cache_endpoint:
        cmd.extend(
            [
                f"-UBACache={uba_cache_endpoint}",
                "-UBAWriteCache",
                f"-ini:Engine:[Uba.CacheProvider]:Url={uba_cache_endpoint}",
                "-ini:Engine:[Uba.CacheProvider]:Write=True",
            ]
        )
    return cmd


def _choose_clean_cook_workers(
    ddc_dir: Path | None,
    cook_process_count: int | None,
    renderer_config_changed: bool,
) -> int:
    _ = (ddc_dir, renderer_config_changed)
    if cook_process_count is not None:
        return max(1, int(cook_process_count))
    # UE 5.8 MPCook (-CookProcessCount>=2) hits 60s+ heartbeat stalls on warm/local cooks; default to 1.
    return 1


def build_direct_cook_cmd(
    editor_cmd: Path,
    project_file: Path,
    platform: str,
    *,
    ddc_dir: Path | None = None,
    zen_endpoint: str = "",
    uba_cache_endpoint: str = "",
    iterate_cook: bool = True,
    clean_cook: bool = False,
    cook_process_count: int | None = None,
    renderer_config_changed: bool = False,
) -> list[str]:
    """Build direct UnrealEditor-Cmd.exe -run=Cook command line matching UAT Cook flags."""
    cook_platform = "Windows" if platform == "Win64" else platform
    cmd = [
        str(editor_cmd),
        str(project_file),
        "-run=Cook",
        f"-TargetPlatform={cook_platform}",
        "-ddc=InstalledZenOnly",
        "-unversioned",
        "-skipeditorcontent",
        "-fileopenlog",
        "-stdout",
        "-CrashForUAT",
        "-unattended",
        "-NoLogTimes",
        "-utf8output",
        "-ini:Engine:[DevOptions.Shaders]:NumUnusedShaderCompilingThreads=0",
        "-ini:Engine:[DevOptions.Shaders]:PercentageUnusedShaderCompilingThreads=0",
        *COOK_FAST_FLAGS,
    ]
    if uba_cache_endpoint:
        cmd.extend(
            [
                f"-ini:Engine:[Uba.CacheProvider]:Url={uba_cache_endpoint}",
                "-ini:Engine:[Uba.CacheProvider]:Write=True",
            ]
        )
    ar_cache_dir = _asset_registry_cache_dir(project_file, ddc_dir)
    if ar_cache_dir is not None:
        ar_cache_dir.mkdir(parents=True, exist_ok=True)
        cmd.append(f"-AssetRegistryCacheRootFolder={ar_cache_dir}")
    has_prior_cook = (project_file.parent / COOK_STORE_REL).is_file()
    if iterate_cook and not clean_cook and has_prior_cook:
        cmd.append("-iterate")
    else:
        workers = _choose_clean_cook_workers(ddc_dir, cook_process_count, renderer_config_changed)
        if workers > 1:
            cmd.append(f"-CookProcessCount={workers}")
    cmd.extend(_zen_endpoint_cli_args(zen_endpoint))
    return cmd


DIRECT_STAGE_TEMPLATE_REL = Path("Saved") / "Crossings" / "direct_stage_template.json"
_QUOTED_PAIR_RE = re.compile(r'^"([^"]+)"\s+"([^"]+)"')
_DIRECT_STAGE_REQUIRED_GAME_INI: dict[str, str] = {
    "buseiostore": "true",
    "bcompressed": "true",
    "bsharematerialshadercode": "true",
    "packagecompressionformat": "oodle",
    "packagecompressionmethod": "selkie",
    "packageadditionalcompressionoptions": "-compressionblocksize=256kb",
    "bpackagecompressionenableddc": "true",
    "packagecompressionminsizetoconsiderddc": "16384",
}
_DIRECT_STAGE_OPTIONAL_GAME_INI_DEFAULTS: dict[str, str] = {
    "packagecompressionlevel_testshipping": "4",
    "packagecompressionminbytessaved": "1024",
    "packagecompressionminpercentsaved": "5",
    "fordistribution": "false",
    "busepakfile": "true",
    "bgeneratechunks": "false",
    "bbuildhttpchunkinstalldata": "false",
    "busezenstore": "true",
}
_COOKED_CONTAINER_EXTS: frozenset[str] = frozenset(
    {".uasset", ".umap", ".ubulk", ".uexp", ".uptnl", ".m.ubulk", ".ushaderbytecode"}
)


def _uat_log_dir_for_ue(ue_root: Path) -> Path | None:
    appdata = os.environ.get("APPDATA", "").strip()
    base = Path(appdata) if appdata else (Path.home() / "AppData" / "Roaming")
    sanitized = re.sub(r"[:\\/ ]+", "+", str(ue_root.resolve())).strip("+")
    cand = base / "Unreal Engine" / "AutomationTool" / "Logs" / sanitized
    return cand if cand.is_dir() else None


def _load_ue_ini_denylists(project_root: Path, uat_path: Path | None) -> tuple[frozenset[str], frozenset[str]]:
    """Read UE 5.8 IniKeyDenylist & IniSectionDenylist from Engine BaseGame.ini + project DefaultGame.ini."""
    keys = set(DEFAULT_INI_KEY_DENYLIST)
    sections = set(DEFAULT_INI_SECTION_DENYLIST)
    ini_paths: list[Path] = []
    if uat_path is not None and len(uat_path.parents) >= 4:
        ini_paths.append(uat_path.parents[3] / "Engine" / "Config" / "BaseGame.ini")
    ini_paths.append(project_root / "Config" / "DefaultGame.ini")
    for ini_path in ini_paths:
        if not ini_path.is_file():
            continue
        with contextlib.suppress(OSError):
            for raw in ini_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                line = raw.strip()
                if not line or line.startswith(";"):
                    continue
                if "=" not in line:
                    continue
                lhs, rhs = line.split("=", 1)
                lhs_clean = lhs.lstrip("+-!.").strip().lower()
                rhs_clean = rhs.strip().strip('"').lower()
                if not rhs_clean:
                    continue
                if lhs_clean == "inikeydenylist":
                    keys.add(rhs_clean)
                elif lhs_clean == "inisectiondenylist":
                    sections.add(rhs_clean)
    return frozenset(keys), frozenset(sections)


def _sanitize_ini_lines_for_shipping(
    raw_text: str,
    key_denylist: frozenset[str],
    section_denylist: frozenset[str],
) -> list[str]:
    """Strip comments, denied sections, and denied keys matching UAT Staging IniKeyDenylist/IniSectionDenylist."""
    out: list[str] = []
    in_denied_section = False
    for raw in raw_text.splitlines():
        stripped = raw.strip()
        if stripped.startswith(";"):
            continue
        sec_m = INI_SECTION_RE.match(raw)
        if sec_m:
            sec_name = sec_m.group(1).strip().lower()
            in_denied_section = sec_name in section_denylist
            if not in_denied_section:
                out.append(raw)
            continue
        if in_denied_section:
            continue
        if "=" in raw:
            key_name = raw.split("=", 1)[0].lstrip("+-!.").strip().lower()
            if key_name in key_denylist:
                continue
        out.append(raw)
    return out


def _parse_packaging_settings_section(ini_path: Path) -> dict[str, str] | None:
    in_pkg = False
    seen: dict[str, str] = {}
    try:
        lines = ini_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return None
    for raw in lines:
        sec_m = INI_SECTION_RE.match(raw)
        if sec_m:
            in_pkg = sec_m.group(1).strip() == "/Script/UnrealEd.ProjectPackagingSettings"
            continue
        if not in_pkg:
            continue
        stripped = raw.strip()
        if not stripped or stripped.startswith(";") or "=" not in stripped:
            continue
        k, v = stripped.split("=", 1)
        seen[k.lstrip("+-!.").strip().lower()] = v.strip().lower()
    return seen


def verify_shipping_packaging_ini_parity(project_root: Path, uat_path: Path | None = None) -> bool:
    """Fail closed to UAT if BaseGame/DefaultGame packaging flags or Config/ layout deviate from Direct Stage constants."""
    cfg_dir = project_root / "Config"
    game_ini = cfg_dir / "DefaultGame.ini"
    if not game_ini.is_file():
        return False
    # Reject any non-editor runtime .ini outside top-level Config/Default*.ini (e.g. Config/Windows/WindowsEngine.ini).
    for cand in sorted(cfg_dir.rglob("*.ini")):
        if not cand.is_file():
            continue
        rel_posix = cand.relative_to(cfg_dir).as_posix()
        name_low = cand.name.lower()
        if name_low.startswith("defaulteditor") or "editor" in rel_posix.lower():
            continue
        if "/" in rel_posix or not name_low.startswith("default"):
            return False

    effective: dict[str, str] = {}
    if uat_path is not None and len(uat_path.parents) >= 4:
        base_ini = uat_path.parents[3] / "Engine" / "Config" / "BaseGame.ini"
        if base_ini.is_file():
            base_vals = _parse_packaging_settings_section(base_ini)
            if base_vals is None:
                return False
            effective.update(base_vals)
    proj_vals = _parse_packaging_settings_section(game_ini)
    if proj_vals is None:
        return False
    effective.update(proj_vals)

    for req_k, req_v in _DIRECT_STAGE_REQUIRED_GAME_INI.items():
        if effective.get(req_k) != req_v:
            return False
    for opt_k, opt_v in _DIRECT_STAGE_OPTIONAL_GAME_INI_DEFAULTS.items():
        if opt_k in effective and effective[opt_k] != opt_v:
            return False
    staging_dir_val = effective.get("stagingdirectory", "")
    if staging_dir_val and staging_dir_val not in ('(path="")', ""):
        return False
    return True


def _collect_cooked_loose_files(project_root: Path, artifact_prefix: str) -> list[str]:
    """Enumerate non-container cooked loose files under Saved/Cooked/Windows/{Engine,<Project>}."""
    cooked_root = project_root / "Saved" / "Cooked" / "Windows"
    found: list[str] = []
    for sub in ("Engine", artifact_prefix):
        sub_dir = cooked_root / sub
        if not sub_dir.is_dir():
            continue
        for item in sorted(sub_dir.rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(cooked_root).as_posix()
            low = rel.lower()
            if f"/{artifact_prefix.lower()}/metadata/" in f"/{low}" or "/engine/metadata/" in f"/{low}":
                continue
            if low.endswith(f"/{artifact_prefix.lower()}/assetregistry.bin"):
                continue
            if any(low.endswith(ext) for ext in _COOKED_CONTAINER_EXTS):
                continue
            found.append(rel)
    return sorted(found)


def _compute_direct_stage_provenance(project_root: Path, client_config: str, artifact_prefix: str) -> dict[str, str] | None:
    """Hash build rules, UBT target receipt, bootstrapper, and upluginmanifest; fail closed (None) if any is missing."""
    prov: dict[str, str] = {}
    src_dir = project_root / "Source"
    rule_hashes: dict[str, str] = {}
    if src_dir.is_dir():
        for p in sorted(src_dir.rglob("*.cs")):
            if p.is_file() and p.name.lower().endswith((".build.cs", ".target.cs")):
                rel = p.relative_to(project_root).as_posix()
                rule_hashes[rel] = compute_sha256(p)
    prov["buildRulesDigest"] = hashlib.sha256(
        json.dumps(rule_hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    target_receipt = (
        project_root / "Binaries" / "Win64" / f"{artifact_prefix}.target"
        if client_config == "Development"
        else project_root / "Binaries" / "Win64" / f"{artifact_prefix}-Win64-{client_config}.target"
    )
    boot_exe = project_root / "Intermediate" / "Staging" / f"{artifact_prefix}.exe"
    uplugin = project_root / "Intermediate" / "Staging" / "Win64" / f"{artifact_prefix}.upluginmanifest"
    for key, path in (
        ("targetReceiptSha256", target_receipt),
        ("bootstrapperSha256", boot_exe),
        ("upluginManifestSha256", uplugin),
    ):
        if not path.is_file():
            return None
        try:
            prov[key] = compute_sha256(path)
        except OSError:
            return None
    return prov


def direct_stage_template_key(
    project_root: Path,
    uat_path: Path,
    client_config: str,
    artifact_prefix: str,
) -> str:
    """Fail-closed key tying cached UAT staging templates to exact engine, config, build rules, and staging artifacts."""
    prov = _compute_direct_stage_provenance(project_root, client_config, artifact_prefix)
    if prov is None:
        return ""
    engine_ver_sha = _read_engine_build_version_sha(uat_path)
    ufs_cfg_digest = _compute_ufs_config_digest(project_root)
    if not ufs_cfg_digest:
        return ""
    exe_name = (
        f"{artifact_prefix}.exe"
        if client_config == "Development"
        else f"{artifact_prefix}-Win64-{client_config}.exe"
    )
    payload = {
        "schema": 2,
        "artifactPrefix": artifact_prefix,
        "clientConfig": client_config,
        "engineBuildVersionSha256": engine_ver_sha,
        "ufsConfigDigest": ufs_cfg_digest,
        "gameBinaryRel": f"{artifact_prefix}/Binaries/Win64/{exe_name}",
        "hasDefaultCryptoIni": (project_root / "Config" / "DefaultCrypto.ini").is_file(),
        **prov,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _parse_nonufs_template_pairs(
    nonufs_file: Path,
    artifact_prefix: str,
    client_config: str,
) -> tuple[list[list[str]], bool]:
    exe_name = (
        f"{artifact_prefix}.exe"
        if client_config == "Development"
        else f"{artifact_prefix}-Win64-{client_config}.exe"
    )
    expected_game_rel = f"{artifact_prefix}/Binaries/Win64/{exe_name}".lower()
    dynamic_dsts = {
        expected_game_rel,
        f"{artifact_prefix}.exe".lower(),
        f"engine/config/stagedbuild_{artifact_prefix}.ini".lower(),
        "notices.txt",
    }
    dynamic_prefixes = (
        f"{artifact_prefix}/Content/Data/".lower(),
        f"{artifact_prefix}/Build/Notices/".lower(),
    )
    pairs: list[list[str]] = []
    saw_expected_bin = False
    for raw in nonufs_file.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        m = _QUOTED_PAIR_RE.match(raw.strip())
        if not m:
            continue
        src, dst = m.group(1), m.group(2).replace("\\", "/")
        low = dst.lower()
        if low == expected_game_rel:
            saw_expected_bin = True
        if low in dynamic_dsts or low.startswith(dynamic_prefixes):
            continue
        if client_config == "Shipping" and low.endswith(".pdb"):
            continue
        pairs.append([src, dst])
    return pairs, saw_expected_bin


def _verify_captured_project_pak_parity(
    project_root: Path,
    uat_path: Path,
    artifact_prefix: str,
    pak_list_lines: list[str],
) -> bool:
    """Confirm Direct Stage's generated project pak list & sanitized INIs match UAT's PakList 1-to-1."""
    uat_proj_entries: dict[str, Path] = {}
    proj_prefix = f"../../../{artifact_prefix}/"
    for ln in pak_list_lines:
        m = _QUOTED_PAIR_RE.match(ln)
        if not m:
            continue
        src_p, dst_s = Path(m.group(1)), m.group(2).replace("\\", "/")
        if dst_s.startswith(proj_prefix):
            uat_proj_entries[dst_s.removeprefix("../../../")] = src_p
    tmp_dir = Path(tempfile.mkdtemp(prefix="twom-tplchk-"))
    try:
        built = build_direct_stage_project_pak_lines(project_root, artifact_prefix, tmp_dir, uat_path=uat_path)
        if built is None:
            return False
        gen_lines, gen_rels = built
        if set(gen_rels) != set(uat_proj_entries.keys()):
            return False
        for ln in gen_lines:
            m = _QUOTED_PAIR_RE.match(ln)
            if not m:
                return False
            gen_src, rel_dst = Path(m.group(1)), m.group(2).replace("\\", "/").removeprefix("../../../")
            if rel_dst.lower().startswith(f"{artifact_prefix.lower()}/config/") and rel_dst.lower().endswith(".ini"):
                uat_ini = uat_proj_entries.get(rel_dst)
                if uat_ini is None or not uat_ini.is_file():
                    return False
                try:
                    gen_txt = gen_src.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")
                    uat_txt = uat_ini.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n")
                except OSError:
                    return False
                if gen_txt != uat_txt:
                    return False
        return True
    finally:
        with contextlib.suppress(OSError):
            shutil.rmtree(tmp_dir)


def capture_direct_stage_template(
    project_root: Path,
    uat_path: Path,
    client_config: str,
    artifact_prefix: str,
) -> bool:
    """Snapshot UAT's Engine PakList and static NonUFS copy list right after a clean Shipping UAT Stage."""
    if client_config != "Shipping" or (project_root / "Config" / "DefaultCrypto.ini").is_file() or len(uat_path.parents) < 4:
        return False
    if not verify_shipping_packaging_ini_parity(project_root, uat_path):
        return False
    tpl_key = direct_stage_template_key(project_root, uat_path, client_config, artifact_prefix)
    if not tpl_key:
        return False
    ue_root = uat_path.parents[3]
    pak_list = (
        ue_root
        / "Engine"
        / "Programs"
        / "AutomationTool"
        / "Saved"
        / "ResponseFiles"
        / f"PakList_{artifact_prefix}-Windows.txt"
    )
    log_dir = _uat_log_dir_for_ue(ue_root)
    nonufs_file = (log_dir / "FinalCopyWin64_NonUFSFiles.txt") if log_dir is not None else None
    if not pak_list.is_file() or nonufs_file is None or not nonufs_file.is_file():
        return False
    try:
        all_pak_lines = [ln.strip() for ln in pak_list.read_text(encoding="utf-8-sig", errors="replace").splitlines() if ln.strip()]
        engine_lines = [ln for ln in all_pak_lines if '"../../../Engine/' in ln]
        nonufs_pairs, saw_expected_bin = _parse_nonufs_template_pairs(nonufs_file, artifact_prefix, client_config)
    except OSError:
        return False
    if not engine_lines or not nonufs_pairs or not saw_expected_bin:
        return False
    if not _verify_captured_project_pak_parity(project_root, uat_path, artifact_prefix, all_pak_lines):
        return False
    payload = {
        "schemaVersion": 2,
        "key": tpl_key,
        "clientConfig": client_config,
        "enginePakLines": engine_lines,
        "nonUfsPairs": nonufs_pairs,
        "cookedLooseFiles": _collect_cooked_loose_files(project_root, artifact_prefix),
        "updatedAtUtc": state_mod.utc_now_iso(),
    }
    try:
        state_mod.atomic_write_text(
            project_root / DIRECT_STAGE_TEMPLATE_REL,
            json.dumps(payload, separators=(",", ":")) + "\n",
        )
    except OSError:
        return False
    return True


def load_direct_stage_template(
    project_root: Path,
    uat_path: Path,
    client_config: str,
    artifact_prefix: str,
) -> dict[str, Any] | None:
    """Return verified Shipping Direct Stage template or None (fail-closed to UAT Stage-only)."""
    if client_config != "Shipping" or (project_root / "Config" / "DefaultCrypto.ini").is_file():
        return None
    if not verify_shipping_packaging_ini_parity(project_root, uat_path):
        return None
    tpl_path = project_root / DIRECT_STAGE_TEMPLATE_REL
    if not tpl_path.is_file():
        return None
    try:
        data = state_mod.load_json(tpl_path)
    except (OSError, ValueError):
        return None
    expected_key = direct_stage_template_key(project_root, uat_path, client_config, artifact_prefix)
    if (
        not expected_key
        or not isinstance(data, dict)
        or data.get("schemaVersion") != 2
        or data.get("key") != expected_key
        or data.get("clientConfig") != client_config
    ):
        return None
    engine_lines = data.get("enginePakLines")
    nonufs_pairs = data.get("nonUfsPairs")
    cooked_loose = data.get("cookedLooseFiles")
    if (
        not isinstance(engine_lines, list)
        or not engine_lines
        or not isinstance(nonufs_pairs, list)
        or not nonufs_pairs
        or not isinstance(cooked_loose, list)
    ):
        return None
    if _collect_cooked_loose_files(project_root, artifact_prefix) != cooked_loose:
        return None
    for line in engine_lines:
        m = _QUOTED_PAIR_RE.match(str(line))
        if not m or not Path(m.group(1)).is_file():
            return None
    for pair in nonufs_pairs:
        if not isinstance(pair, list) or len(pair) != 2:
            return None
        src_s, dst_s = str(pair[0]), str(pair[1]).replace("\\", "/")
        if dst_s.lower().endswith(".pdb") or not Path(src_s).is_file():
            return None
    return data


def _fetch_zen_oplog_entries(project_root: Path, zen_endpoint: str) -> list[dict[str, Any]] | None:
    projectstore = project_root / "Saved" / "Cooked" / "Windows" / "ue.projectstore"
    if not projectstore.is_file():
        return None
    try:
        zs = state_mod.load_json(projectstore).get("zenserver") or {}
        host = str(zs.get("hostname") or "127.0.0.1")
        port = int(zs.get("hostport") or ZEN_DEFAULT_PORT)
        proj_id = str(zs.get("projectid") or "").strip()
        oplog_id = str(zs.get("oplogid") or "").strip()
    except (OSError, ValueError, TypeError):
        return None
    if not (proj_id and oplog_id):
        return None
    ep = zen_endpoint or f"{host}:{port}"
    url = f"http://{ep}/prj/{proj_id}/oplog/{oplog_id}/entries?trim_by_referencedset=true"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            if resp.status != 200:
                return None
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (OSError, ValueError, urllib.error.URLError):
        return None
    entries = payload.get("entries")
    return entries if isinstance(entries, list) and entries else None


def _collect_zen_package_entries(
    cooked_root: Path,
    entries: list[dict[str, Any]],
) -> tuple[list[str], list[str]] | None:
    """Collect IoStore packagedata + bulkdata entries from Zen oplog (fail closed on malformed items)."""
    lines: list[str] = []
    ufs_rels: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            return None
        if "packagestoreentry" not in entry:
            continue
        for bucket in ("packagedata", "bulkdata"):
            raw_bucket = entry.get(bucket)
            if raw_bucket is None:
                continue
            if not isinstance(raw_bucket, list):
                return None
            for item in raw_bucket:
                if not isinstance(item, dict):
                    return None
                raw_name = item.get("filename")
                if not isinstance(raw_name, str):
                    return None
                rel_posix = raw_name.replace("\\", "/").lstrip("/")
                if not rel_posix:
                    return None
                if rel_posix in seen:
                    continue
                seen.add(rel_posix)
                lines.append(f'"{cooked_root / Path(rel_posix)}" "../../../{rel_posix}" -compress')
                ufs_rels.append(rel_posix)
    return (lines, ufs_rels) if lines else None


def query_zen_oplog_iostore_entries(
    project_root: Path,
    artifact_prefix: str,
    *,
    zen_endpoint: str = "",
) -> tuple[list[str], list[str]] | None:
    """Query ZenServer oplog entries and return (iostore_response_lines, ufs_dst_rels) or None."""
    entries = _fetch_zen_oplog_entries(project_root, zen_endpoint)
    if entries is None:
        return None
    cooked_root = project_root / "Saved" / "Cooked" / "Windows"
    collected = _collect_zen_package_entries(cooked_root, entries)
    if collected is None:
        return None
    lines, ufs_rels = collected
    shader_dir = cooked_root / artifact_prefix / "Content"
    shaders = sorted(shader_dir.glob("*.ushaderbytecode")) if shader_dir.is_dir() else []
    if not shaders:
        return None
    for sh in shaders:
        rel_posix = f"{artifact_prefix}/Content/{sh.name}"
        # Shader bytecode archives are omitted from -compress (matches CopyBuildToStagingDirectory.Automation.cs:268).
        lines.append(f'"{sh}" "../../../{rel_posix}"')
        ufs_rels.append(rel_posix)
    return lines, ufs_rels


def build_direct_stage_project_pak_lines(
    project_root: Path,
    artifact_prefix: str,
    tmp_config_dir: Path,
    *,
    uat_path: Path | None = None,
) -> tuple[list[str], list[str]] | None:
    """Assemble the dynamic project .pak lines and UE-denylist-sanitized runtime Config/Default*.ini files."""
    cooked_proj = project_root / "Saved" / "Cooked" / "Windows" / artifact_prefix
    asset_reg = cooked_proj / "AssetRegistry.bin"
    uproject = project_root / f"{artifact_prefix}.uproject"
    uplugin_manifest = project_root / "Intermediate" / "Staging" / "Win64" / f"{artifact_prefix}.upluginmanifest"
    cfg_dir = project_root / "Config"
    if not (asset_reg.is_file() and uproject.is_file() and uplugin_manifest.is_file() and cfg_dir.is_dir()):
        return None
    content_dir = cooked_proj / "Content"
    stinfos = sorted(content_dir.glob("*.stinfo")) if content_dir.is_dir() else []
    ufonts = sorted(content_dir.rglob("*.ufont")) if content_dir.is_dir() else []
    # Exclude Editor-only DefaultEditor*.ini so staged project .pak entries match UAT 1-to-1.
    inis = [p for p in sorted(cfg_dir.glob("Default*.ini")) if not p.name.lower().startswith("defaulteditor")]
    if not stinfos or not inis:
        return None

    lines: list[str] = []
    ufs_rels: list[str] = []
    pairs: list[tuple[Path, str]] = [
        (asset_reg, f"{artifact_prefix}/AssetRegistry.bin"),
        (uproject, f"{artifact_prefix}/{artifact_prefix}.uproject"),
        (uplugin_manifest, f"{artifact_prefix}/Plugins/{artifact_prefix}.upluginmanifest"),
    ]
    for st in stinfos:
        pairs.append((st, f"{artifact_prefix}/Content/{st.name}"))
    for uf in ufonts:
        pairs.append((uf, f"{artifact_prefix}/{uf.relative_to(cooked_proj).as_posix()}"))

    key_denylist, section_denylist = _load_ue_ini_denylists(project_root, uat_path)
    tmp_config_dir.mkdir(parents=True, exist_ok=True)
    for ini_src in inis:
        raw_text = ini_src.read_text(encoding="utf-8-sig", errors="replace")
        cleaned = _sanitize_ini_lines_for_shipping(raw_text, key_denylist, section_denylist)
        ini_dst = tmp_config_dir / ini_src.name
        ini_dst.write_text("\r\n".join(cleaned) + "\r\n", encoding="utf-8-sig", newline="")
        pairs.append((ini_dst, f"{artifact_prefix}/Config/{ini_src.name}"))

    for src, rel_posix in pairs:
        lines.append(f'"{src}" "../../../{rel_posix}" -compress')
        ufs_rels.append(rel_posix)
    return lines, ufs_rels


def build_direct_unrealpak_cmds(
    unreal_pak: Path,
    project_file: Path,
    stage_win: Path,
    artifact_prefix: str,
    client_config: str,
    *,
    pak_commands: Path,
    iostore_commands: Path,
    pak_log: Path,
    iostore_log: Path,
    zen_endpoint: str = "",
    reference_container: Path | None = None,
) -> tuple[list[str], list[str]]:
    """Build the two disjoint UnrealPak.exe command lines (CreateMultiple + CreateIoStoreContainers)."""
    project_root = project_file.parent
    cooked_root = project_root / "Saved" / "Cooked" / "Windows"
    projectstore = cooked_root / "ue.projectstore"
    open_order = project_root / "Build" / "Windows" / "FileOpenOrder" / "GameOpenOrder.log"
    crypto_json = cooked_root / artifact_prefix / "Metadata" / "Crypto.json"
    global_utoc = stage_win / artifact_prefix / "Content" / "Paks" / "global.utoc"
    compress_level = 4 if client_config == "Shipping" else 1
    zen_flags = _zen_endpoint_cli_args(zen_endpoint)
    crypto_flag = [f"-cryptokeys={crypto_json}"] if crypto_json.is_file() else []

    pak_cmd = [
        str(unreal_pak),
        str(project_file),
        *crypto_flag,
        f"-order={open_order}",
        "-unattended",
        "-patchpaddingalign=2048",
        "-compressionformats=Oodle",
        f"-compresslevel={compress_level}",
        "-compressmethod=Selkie",
        "-compressionblocksize=256KB",
        *PAK_FAST_FLAGS,
        *zen_flags,
        f"-ProjectStore={projectstore}",
        "-platform=Windows",
        f"-CreateMultiple={pak_commands}",
        f"-abslog={pak_log}",
    ]
    iostore_cmd = [
        str(unreal_pak),
        str(project_file),
        str(project_file),
        f"-CreateGlobalContainer={global_utoc}",
        f"-ProjectStore={projectstore}",
        f"-CookedDirectory={cooked_root}",
        f"-Commands={iostore_commands}",
        f"-Order={open_order}",
        "-OrderPriority=0",
        "-patchpaddingalign=2048",
        "-compressionformats=Oodle",
        f"-compresslevel={compress_level}",
        "-compressmethod=Selkie",
        "-compressionblocksize=256KB",
        *PAK_FAST_FLAGS,
        *zen_flags,
        *crypto_flag,
        "-compressionMinBytesSaved=1024",
        "-compressionMinPercentSaved=5",
        "-compressionEnableDDC",
        "-compressionMinSizeToConsiderDDC=16384",
        "-WriteBackMetadataToAssetRegistry=Disabled",
        "-platform=Windows",
        "-unattended",
        f"-abslog={iostore_log}",
    ]
    if reference_container is not None and reference_container.is_file():
        iostore_cmd.append(f"-ReferenceContainerGlobalFileName={reference_container}")
    return pak_cmd, iostore_cmd


def _build_uat_args(
    project_file: Path,
    stage_dir: Path,
    platform: str,
    client_config: str,
    *,
    ddc_dir: Path | None = None,
    uba_cache_endpoint: str = "",
    zen_endpoint: str = "",
    skip_build: bool,
    no_compile_editor: bool,
    skip_cook: bool,
    iterate_cook: bool,
    clean_cook: bool,
    cook_process_count: int | None,
    reference_container: Path | None,
    skip_stage: bool = False,
    renderer_config_changed: bool = False,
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
        if _has_ample_physical_memory():
            ubt_args.append("-UBADisableWaitOnMem")
        ubt_args.append("-WaitMutex")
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
        uat_args.append("-SkipCookingEditorContent")
        cooker_opts: list[str] = list(COOK_FAST_FLAGS)
        ar_cache_dir = _asset_registry_cache_dir(project_file, ddc_dir)
        if ar_cache_dir is not None:
            ar_cache_dir.mkdir(parents=True, exist_ok=True)
            cooker_opts.append(f"-AssetRegistryCacheRootFolder={ar_cache_dir}")
        has_prior_cook = (project_file.parent / COOK_STORE_REL).is_file()
        if iterate_cook and not clean_cook and has_prior_cook:
            uat_args.append("-iterate")
        else:
            workers = _choose_clean_cook_workers(ddc_dir, cook_process_count, renderer_config_changed)
            if workers > 1:
                cooker_opts.append(f"-CookProcessCount={workers}")
        if cooker_opts:
            uat_args.append(f"-AdditionalCookerOptions={' '.join(cooker_opts)}")

    if zen_endpoint and (not skip_cook or not skip_stage):
        uat_args.extend(_zen_endpoint_cli_args(zen_endpoint))

    if skip_stage:
        uat_args.extend(["-skipstage", "-unattended", "-utf8output"])
        return uat_args

    pak_opts = [*PAK_FAST_FLAGS, *_zen_endpoint_cli_args(zen_endpoint)]
    uat_args.extend(
        [
            "-stage",
            "-pak",
            "-iostore",
            f"-AdditionalPakOptions={' '.join(pak_opts)}",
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


def prepare_uat_invocation(
    uat_path: Path,
    project_file: Path,
    stage_dir: Path,
    platform: str,
    client_config: str,
    ddc_dir: Path | None,
    **uat_opts: Any,
) -> list[str]:
    """Ensure UBA cache and ZenServer services concurrently and assemble the RunUAT command line."""
    resolved_opts: dict[str, Any] = {
        "skip_build": False,
        "no_compile_editor": False,
        "skip_cook": False,
        "iterate_cook": True,
        "clean_cook": False,
        "cook_process_count": None,
        "reference_container": None,
        "skip_stage": False,
        "renderer_config_changed": False,
    }
    zen_endpoint = uat_opts.pop("zen_endpoint", None)
    resolved_opts.update(uat_opts)
    skip_build = bool(resolved_opts["skip_build"])
    skip_cook = bool(resolved_opts["skip_cook"])
    skip_stage = bool(resolved_opts["skip_stage"])
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_uba = None if skip_build else pool.submit(ensure_uba_cache_service, uat_path, ddc_dir)
        f_zen = (
            pool.submit(
                ensure_zen_server_running,
                uat_path,
                ddc_dir,
                project_root=project_file.parent,
                skip_cook=skip_cook,
            )
            if zen_endpoint is None and (not skip_cook or not skip_stage)
            else None
        )
        uba_cache_endpoint = f_uba.result() if f_uba is not None else ""
        resolved_zen = f_zen.result() if f_zen is not None else (zen_endpoint or "")
    uat_args = _build_uat_args(
        project_file,
        stage_dir,
        platform,
        client_config,
        ddc_dir=ddc_dir,
        uba_cache_endpoint=uba_cache_endpoint,
        zen_endpoint=resolved_zen,
        **resolved_opts,
    )
    return [str(uat_path), *uat_args]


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
    skip_stage: bool = False,
    renderer_config_changed: bool = False,
    zen_endpoint: str | None = None,
) -> float:
    cmd = prepare_uat_invocation(
        uat_path,
        project_file,
        stage_dir,
        platform,
        client_config,
        ddc_dir,
        skip_build=skip_build,
        no_compile_editor=no_compile_editor,
        skip_cook=skip_cook,
        iterate_cook=iterate_cook,
        clean_cook=clean_cook,
        cook_process_count=cook_process_count,
        reference_container=reference_container,
        skip_stage=skip_stage,
        renderer_config_changed=renderer_config_changed,
        zen_endpoint=zen_endpoint,
    )
    run_env = dict(os.environ)
    run_env["UE_SKIP_UBT_SDK_SETUP"] = "1"
    if ddc_dir is not None:
        for stale_key in [k for k in run_env if k.casefold() == "ue-localdatacachepath"]:
            run_env.pop(stale_key, None)
        ddc_str = str(ddc_dir)
        run_env["UE-LocalDataCachePath"] = ddc_str.replace("/", "\\") if os.name == "nt" else ddc_str

    attempts = max(0, int(max_retries)) + 1
    started = time.monotonic()
    for attempt in range(attempts):
        if not skip_stage:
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
    # RunUAT -skipbuild skips BOTH Editor and Client compilation; only pass it when noCompileEditor is also True.
    if build_plan["skipBuild"] and build_plan["noCompileEditor"]:
        build_kwargs["skip_build"] = True
    if build_plan["noCompileEditor"]:
        build_kwargs["no_compile_editor"] = True
    if build_plan["skipCook"]:
        build_kwargs["skip_cook"] = True
    if clean_cook:
        build_kwargs["clean_cook"] = True
    if build_plan.get("rendererConfigChanged"):
        build_kwargs["renderer_config_changed"] = True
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
