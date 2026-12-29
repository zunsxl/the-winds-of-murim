#!/usr/bin/env python3
"""Build, verify, and atomically deploy a Win64 package of The Winds of Murim to this device's Desktop.

Subcommands:
  plan   Read-only preflight resolving device paths, UE installation, version parity, and incremental cache state.
  build  Sync mirror, run incremental UAT build/cook/stage, verify output, and atomically deploy to Desktop.
  verify Run full post-build verification checks against an existing packaged Windows build folder.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import concurrent.futures
import contextlib
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
import re
import shutil
import socket
import stat
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

SCRIPT_DIR = Path(__file__).resolve().parent
RELEASE_SCRIPTS_DIR = SCRIPT_DIR.parents[1] / "release-pipeline" / "scripts"
if str(RELEASE_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(RELEASE_SCRIPTS_DIR))

import release_pipeline_release as rel
import release_pipeline_state as state_mod

ARTIFACT_PREFIX = "TheWindsOfMurim"
DEFAULT_PLATFORM = "Win64"
VALID_CONFIGS: tuple[str, ...] = ("Shipping", "Development")
GAME_BUILD_PATHS: tuple[str, ...] = (
    "Content",
    "Build",
    "Config",
    "Source",
    "TheWindsOfMurim.uproject",
)
REQUIRED_PACKED_ASSETS: tuple[str, ...] = (
    "Maps/L_ShuangjinCrossings",
    "Maps/L_ShuangjinCrossings_Detail",
    "Core/MPC_MurimWorldState",
    "Shuangjin/Engine/NS_CityRainPrecipitation",
    "Shuangjin/Textures/T_SJ_Shelter",
)
FORBIDDEN_PACKED_ASSETS: tuple[str, ...] = ("Maps/L_Shuangjin",)
WINDOWS_RESERVED_NAMES: frozenset[str] = frozenset(
    {
        "con",
        "prn",
        "aux",
        "nul",
        *(f"com{i}" for i in range(1, 10)),
        *(f"lpt{i}" for i in range(1, 10)),
    }
)
ILLEGAL_FOLDER_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
FOLDERID_DESKTOP_GUID = "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}"
DRIVE_FIXED = 3

NOTICES_MAIN_TOKENS: tuple[str, ...] = (
    "FreeType",
    "Source Sans 3",
    "2023 Adobe",
    "Kaisei Tokumin",
    "2020 The Kaisei Project Authors",
)
NOTICES_BODY_TOKENS: tuple[str, ...] = ("Source Sans 3", "2023 Adobe")
NOTICES_DISPLAY_TOKENS: tuple[str, ...] = ("Kaisei Tokumin", "2020 The Kaisei Project Authors")


# ---------------------------------------------------------------------------
# Host, naming, and version helpers
# ---------------------------------------------------------------------------


def get_device_hostname() -> str:
    """Return the current device hostname without hardcoding any machine identity."""
    raw = os.environ.get("COMPUTERNAME") or socket.gethostname() or ""
    return raw.strip() or "unknown"


def ensure_windows_host() -> None:
    """Fail fast with an actionable message if invoked outside Windows."""
    if os.name != "nt":
        raise RuntimeError(
            f"Win64 builds require a Windows host (current platform: {sys.platform}). "
            "Run this skill on the Windows device where you want the Desktop build deployed."
        )


def default_folder_name(version: str, client_config: str) -> str:
    """Compute the default Desktop build folder name for a version and client configuration."""
    normalized = rel.format_semver(rel.parse_semver(version))
    if client_config == "Development":
        return f"{ARTIFACT_PREFIX}-v{normalized}-win64-dev"
    if client_config == "Shipping":
        return f"{ARTIFACT_PREFIX}-v{normalized}-win64"
    raise ValueError(f"Unsupported client config: {client_config!r}")


def validate_folder_name(name: str) -> str:
    """Validate a single Windows Desktop folder name against traversal and illegal characters."""
    if not isinstance(name, str) or not name or not name.strip():
        raise ValueError("Desktop folder name must not be empty.")
    if name != name.strip() or name.endswith((".", " ")):
        raise ValueError(f"Invalid folder name {name!r}: leading/trailing whitespace or trailing dot is not allowed.")
    if name in (".", "..") or ".." in name:
        raise ValueError(f"Invalid folder name {name!r}: parent directory references ('..') are not allowed.")
    if ILLEGAL_FOLDER_CHARS_RE.search(name):
        raise ValueError(f"Invalid folder name {name!r}: contains path separators or illegal Windows characters.")
    stem = name.split(".", 1)[0].lower()
    if stem in WINDOWS_RESERVED_NAMES:
        raise ValueError(f"Invalid folder name {name!r}: '{stem}' is a reserved Windows device name.")
    return name


def expected_game_binary_rel(client_config: str) -> str:
    """Return the relative path to the packaged Win64 game executable inside the build root."""
    exe_name = (
        f"{ARTIFACT_PREFIX}.exe"
        if client_config == "Development"
        else f"{ARTIFACT_PREFIX}-Win64-{client_config}.exe"
    )
    return f"{ARTIFACT_PREFIX}/Binaries/Win64/{exe_name}"


def validate_version_parity(repo: Path) -> tuple[str, str]:
    """Read VERSION and Config/DefaultGame.ini ProjectVersion and require an exact match."""
    version = rel.read_version_file(repo)
    ini_version = rel.read_default_game_ini_version(repo)
    if version != ini_version:
        raise ValueError(
            f"Version mismatch: VERSION={version} != Config/DefaultGame.ini ProjectVersion={ini_version}. "
            "Sync both files before building."
        )
    return version, ini_version


def read_engine_association(repo: Path) -> str:
    """Read EngineAssociation from TheWindsOfMurim.uproject, defaulting to '5.8'."""
    uproject = repo / f"{ARTIFACT_PREFIX}.uproject"
    if not uproject.is_file():
        return "5.8"
    try:
        data = json.loads(uproject.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "5.8"
    assoc = data.get("EngineAssociation") if isinstance(data, dict) else None
    return assoc.strip() if isinstance(assoc, str) and assoc.strip() else "5.8"


# ---------------------------------------------------------------------------
# Dynamic Desktop resolution
# ---------------------------------------------------------------------------


def _query_windows_known_folder_desktop() -> Path | None:
    """Query Win32 SHGetKnownFolderPath(FOLDERID_Desktop), handling OneDrive redirection."""
    if os.name != "nt":
        return None
    win_dll = getattr(ctypes, "WinDLL", None)
    if win_dll is None:
        return None
    try:
        guid_bytes = uuid.UUID(FOLDERID_DESKTOP_GUID).bytes_le
        guid_buf = ctypes.create_string_buffer(guid_bytes, 16)
        shell32 = win_dll("shell32", use_last_error=True)
        ole32 = win_dll("ole32", use_last_error=True)
        shell32.SHGetKnownFolderPath.argtypes = [
            ctypes.c_void_p,
            wintypes.DWORD,
            wintypes.HANDLE,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        shell32.SHGetKnownFolderPath.restype = ctypes.c_long
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole32.CoTaskMemFree.restype = None
        ptr = ctypes.c_void_p()
        hr = shell32.SHGetKnownFolderPath(guid_buf, 0, None, ctypes.byref(ptr))
        try:
            if hr == 0 and ptr.value:
                resolved = ctypes.wstring_at(ptr.value).strip()
                if resolved:
                    return Path(resolved)
        finally:
            if ptr.value:
                ole32.CoTaskMemFree(ptr)
    except (OSError, AttributeError, ValueError):
        return None
    return None


def _query_windows_registry_desktop() -> Path | None:
    """Query HKCU User Shell Folders Desktop entry as a Windows registry fallback."""
    if os.name != "nt":
        return None
    try:
        import winreg
    except ImportError:
        return None
    subkey = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey) as key:
            raw_value, _reg_type = winreg.QueryValueEx(key, "Desktop")
    except OSError:
        return None
    if not isinstance(raw_value, str) or not raw_value.strip():
        return None
    expanded = os.path.expandvars(raw_value.strip())
    return Path(expanded).expanduser()


def resolve_desktop_dir(override: str | Path | None = None) -> Path:
    """Resolve the active Desktop directory dynamically for the current device."""
    if override is not None:
        raw = str(override).strip()
        if raw:
            return Path(raw).expanduser().resolve()
    env_desktop = os.environ.get("TWOM_DESKTOP_DIR", "").strip()
    if env_desktop:
        return Path(env_desktop).expanduser().resolve()
    if os.name == "nt":
        known = _query_windows_known_folder_desktop()
        if known is not None:
            return known
        reg_desktop = _query_windows_registry_desktop()
        if reg_desktop is not None:
            return reg_desktop
    return Path.home() / "Desktop"


# ---------------------------------------------------------------------------
# Worktree .env.local chain & Unreal Engine discovery
# ---------------------------------------------------------------------------


def list_git_worktree_roots(repo: Path) -> list[Path]:
    """Return deterministically sorted git worktree root directories for this repository."""
    try:
        proc = rel.run_cmd(["git", "-C", str(repo), "worktree", "list", "--porcelain"], timeout=30)
    except (RuntimeError, subprocess.TimeoutExpired, OSError):
        return []
    roots: list[Path] = []
    for line in proc.stdout.splitlines():
        if line.startswith("worktree "):
            raw = line[len("worktree ") :].strip()
            if raw:
                roots.append(Path(raw))
    return sorted(roots, key=lambda p: str(p).casefold())


def _ordered_env_local_dirs(repo: Path) -> list[Path]:
    """Order candidate directories: current repo -> main worktree -> sorted sibling worktrees."""
    ordered: list[Path] = []
    seen: set[str] = set()

    def _add(cand: Path | None) -> None:
        if cand is None:
            return
        try:
            key = str(cand.resolve()).casefold()
        except OSError:
            key = str(cand).casefold()
        if key not in seen:
            seen.add(key)
            ordered.append(cand)

    _add(repo)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_main = pool.submit(rel.find_main_worktree_root, repo)
        f_wts = pool.submit(list_git_worktree_roots, repo)
        main_root = f_main.result()
        worktrees = f_wts.result()
    _add(main_root)
    for wt in worktrees:
        _add(wt)
    return ordered


def load_env_local_chain(repo: Path) -> dict[str, str]:
    """Merge .env.local values across current repo, main worktree, and sibling worktrees."""
    merged: dict[str, str] = {}
    for directory in _ordered_env_local_dirs(repo):
        parsed = rel.parse_env_file(directory / ".env.local")
        for key, value in parsed.items():
            if value.strip() and key not in merged:
                merged[key] = value.strip()
    return merged


def _uat_from_ue_root(ue_root: Path) -> Path:
    return ue_root / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"


def _ue_root_from_uat(uat_path: Path) -> Path:
    if (
        len(uat_path.parents) >= 4
        and uat_path.parent.name.casefold() == "batchfiles"
        and uat_path.parents[2].name.casefold() == "engine"
    ):
        return uat_path.parents[3]
    return uat_path.parent


def _make_ue_result(engine_assoc: str, ue_root: Path, uat_path: Path, source: str) -> dict[str, Any]:
    return {
        "engineAssociation": engine_assoc,
        "ueRoot": ue_root,
        "uatPath": uat_path,
        "unrealPakPath": ue_root / "Engine" / "Binaries" / "Win64" / "UnrealPak.exe",
        "source": source,
    }


def _ue_from_mapping(
    mapping: dict[str, str],
    engine_assoc: str,
    source: str,
) -> dict[str, Any] | None:
    uat_raw = mapping.get("UE_UAT", "").strip()
    if uat_raw:
        uat = Path(uat_raw).expanduser()
        if uat.is_file():
            return _make_ue_result(engine_assoc, _ue_root_from_uat(uat), uat, source)
    root_raw = mapping.get("UE_ROOT", "").strip()
    if root_raw:
        root = Path(root_raw).expanduser()
        uat = _uat_from_ue_root(root)
        if uat.is_file():
            return _make_ue_result(engine_assoc, root, uat, source)
    return None


def _resolve_ue_from_cli(
    engine_assoc: str,
    ue_root_override: str | Path | None,
    uat_override: str | Path | None,
) -> dict[str, Any] | None:
    if uat_override is not None and str(uat_override).strip():
        uat = Path(str(uat_override).strip()).expanduser().resolve()
        if not uat.is_file():
            raise FileNotFoundError(f"--uat path does not exist: {uat}")
        ue_root = (
            Path(str(ue_root_override).strip()).expanduser().resolve()
            if ue_root_override is not None and str(ue_root_override).strip()
            else _ue_root_from_uat(uat)
        )
        return _make_ue_result(engine_assoc, ue_root, uat, "cli")
    if ue_root_override is not None and str(ue_root_override).strip():
        root = Path(str(ue_root_override).strip()).expanduser().resolve()
        uat = _uat_from_ue_root(root)
        if not uat.is_file():
            raise FileNotFoundError(f"RunUAT.bat not found under --ue-root {root}: expected {uat}")
        return _make_ue_result(engine_assoc, root, uat, "cli")
    return None


def _probe_ue_from_launcher_manifest(engine_assoc: str) -> dict[str, Any] | None:
    """Inspect Epic Games Launcher LauncherInstalled.dat for a matching UE installation."""
    prog_data = os.environ.get("ProgramData") or os.environ.get("PROGRAMDATA") or ""
    if not prog_data and os.name == "nt":
        sys_drive = os.environ.get("SystemDrive", "C:")
        prog_data = f"{sys_drive}\\ProgramData"
    if not prog_data:
        return None
    manifest = Path(prog_data) / "Epic" / "UnrealEngineLauncher" / "LauncherInstalled.dat"
    if not manifest.is_file():
        return None
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    installs = data.get("InstallationList") if isinstance(data, dict) else None
    if not isinstance(installs, list):
        return None
    expected_app = f"ue_{engine_assoc}".casefold()
    for entry in installs:
        if not isinstance(entry, dict):
            continue
        app_name = str(entry.get("AppName", "")).strip().casefold()
        app_ver = str(entry.get("AppVersion", "")).strip()
        loc = str(entry.get("InstallLocation", "")).strip()
        matches = app_name == expected_app or (
            app_name.startswith("ue_") and (app_ver == engine_assoc or app_ver.startswith(f"{engine_assoc}."))
        )
        if not matches or not loc:
            continue
        root = Path(loc)
        uat = _uat_from_ue_root(root)
        if uat.is_file():
            return _make_ue_result(engine_assoc, root, uat, "launcher-manifest")
    return None


def _ue_root_matches_version(root: Path, engine_assoc: str) -> bool:
    """Check whether a candidate UE root directory matches the requested EngineAssociation."""
    ver_file = root / "Engine" / "Build" / "Build.version"
    if ver_file.is_file():
        try:
            data = json.loads(ver_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                maj = data.get("MajorVersion")
                minor = data.get("MinorVersion")
                if isinstance(maj, int) and isinstance(minor, int):
                    return f"{maj}.{minor}" == engine_assoc
        except (OSError, ValueError):
            pass
    return f"ue_{engine_assoc}".casefold() in root.name.casefold()


def _probe_ue_from_registry(engine_assoc: str) -> dict[str, Any] | None:
    """Query Windows Registry keys for Epic Games Unreal Engine installations."""
    if os.name != "nt":
        return None
    try:
        import winreg
    except ImportError:
        return None
    hklm_subkeys = (
        rf"SOFTWARE\EpicGames\Unreal Engine\{engine_assoc}",
        rf"SOFTWARE\WOW6432Node\EpicGames\Unreal Engine\{engine_assoc}",
    )
    for subkey in hklm_subkeys:
        with contextlib.suppress(OSError):
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey) as key:
                raw_dir, _ = winreg.QueryValueEx(key, "InstalledDirectory")
                if isinstance(raw_dir, str) and raw_dir.strip():
                    root = Path(raw_dir.strip())
                    uat = _uat_from_ue_root(root)
                    if uat.is_file():
                        return _make_ue_result(engine_assoc, root, uat, "registry")
    return _probe_ue_from_hkcu_builds(winreg, engine_assoc)


def _probe_ue_from_hkcu_builds(winreg_mod: Any, engine_assoc: str) -> dict[str, Any] | None:
    """Inspect HKCU Unreal Engine source-build registry mappings."""
    subkey = r"SOFTWARE\Epic Games\Unreal Engine\Builds"
    try:
        with winreg_mod.OpenKey(winreg_mod.HKEY_CURRENT_USER, subkey) as key:
            idx = 0
            while True:
                try:
                    name, val, _ = winreg_mod.EnumValue(key, idx)
                except OSError:
                    break
                idx += 1
                if not isinstance(val, str) or not val.strip():
                    continue
                root = Path(val.strip())
                uat = _uat_from_ue_root(root)
                if uat.is_file() and (str(name).strip() == engine_assoc or _ue_root_matches_version(root, engine_assoc)):
                    return _make_ue_result(engine_assoc, root, uat, "registry")
    except OSError:
        return None
    return None


def _iter_fixed_windows_drives() -> list[str]:
    """Return drive root prefixes (e.g. 'C:\\') for all local fixed Windows drives."""
    if os.name != "nt":
        return []
    win_dll = getattr(ctypes, "WinDLL", None)
    if win_dll is None:
        return []
    try:
        kernel32 = win_dll("kernel32", use_last_error=True)
        kernel32.GetLogicalDrives.restype = wintypes.DWORD
        kernel32.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetDriveTypeW.restype = wintypes.UINT
        mask = int(kernel32.GetLogicalDrives())
    except (OSError, AttributeError):
        return []
    drives: list[str] = []
    for bit in range(26):
        if mask & (1 << bit):
            root = f"{chr(ord('A') + bit)}:\\"
            if int(kernel32.GetDriveTypeW(root)) == DRIVE_FIXED:
                drives.append(root)
    return drives


def _probe_ue_from_standard_dirs(engine_assoc: str) -> dict[str, Any] | None:
    """Probe standard Epic Games Unreal Engine folders on the user home and local fixed drives."""
    folder = f"UE_{engine_assoc}"
    candidates: list[Path] = [Path.home() / "Epic Games" / folder]
    for env_key in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        base = os.environ.get(env_key, "").strip()
        if base:
            candidates.append(Path(base) / "Epic Games" / folder)
    for drive in _iter_fixed_windows_drives():
        candidates.append(Path(f"{drive}Epic Games") / folder)
        candidates.append(Path(f"{drive}Program Files") / "Epic Games" / folder)
    seen: set[str] = set()
    for root in candidates:
        key = str(root).casefold()
        if key in seen:
            continue
        seen.add(key)
        uat = _uat_from_ue_root(root)
        if uat.is_file():
            return _make_ue_result(engine_assoc, root, uat, "drive-probe")
    return None


def resolve_ue_installation(
    repo: Path,
    *,
    ue_root_override: str | Path | None = None,
    uat_override: str | Path | None = None,
    env_local: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Resolve UE root, RunUAT.bat, and UnrealPak.exe dynamically for the current device."""
    engine_assoc = read_engine_association(repo)

    cli_hit = _resolve_ue_from_cli(engine_assoc, ue_root_override, uat_override)
    if cli_hit is not None:
        return cli_hit

    env_hit = _ue_from_mapping(dict(os.environ), engine_assoc, "env")
    if env_hit is not None:
        return env_hit

    if env_local is not None:
        local_hit = _ue_from_mapping(env_local, engine_assoc, "env-local")
        if local_hit is not None:
            return local_hit
    else:
        for directory in _ordered_env_local_dirs(repo):
            parsed = rel.parse_env_file(directory / ".env.local")
            local_hit = _ue_from_mapping(parsed, engine_assoc, "env-local")
            if local_hit is not None:
                return local_hit

    for probe in (
        _probe_ue_from_launcher_manifest,
        _probe_ue_from_registry,
        _probe_ue_from_standard_dirs,
    ):
        found = probe(engine_assoc)
        if found is not None:
            return found

    raise FileNotFoundError(
        f"Unreal Engine {engine_assoc} (RunUAT.bat) was not found on this device. "
        "Pass --ue-root / --uat, set UE_ROOT / UE_UAT, or configure UE_ROOT in .env.local."
    )


# ---------------------------------------------------------------------------
# Mirror, DDC, stage, and lock path resolution
# ---------------------------------------------------------------------------


def _load_orchestrator_config(repo: Path) -> dict[str, Any]:
    cfg_path = repo / ".agents" / "orchestrator.json"
    if not cfg_path.is_file():
        return {}
    try:
        return state_mod.load_json(cfg_path)
    except (OSError, ValueError):
        return {}


def resolve_build_lock_path(repo: Path) -> Path:
    """Resolve the shared Win64 build lock path from orchestrator.json with safe fallback."""
    cfg = _load_orchestrator_config(repo)
    raw = ((cfg.get("releasePipeline") or {}).get("release") or {}).get("buildLockFile")
    lock_str = raw.strip() if isinstance(raw, str) and raw.strip() else rel.DEFAULT_BUILD_LOCK
    return Path(lock_str).expanduser()


def _has_default_mirror_markers(path: Path) -> bool:
    if not path.is_dir():
        return False
    return (path / rel.RELEASE_RECEIPT_REL).is_file() or (path / f"{ARTIFACT_PREFIX}.uproject").is_file()


def _probe_warm_mirror_dir() -> Path | None:
    """Locate an existing warm Win64 build mirror on local fixed Windows drives."""
    fallback: Path | None = None
    for drive in _iter_fixed_windows_drives():
        cand = Path(f"{drive}twom-build") / "mirror"
        if not cand.is_dir():
            continue
        if (cand / rel.RELEASE_RECEIPT_REL).is_file():
            return cand.resolve()
        has_warm_state = (
            (cand / f"{ARTIFACT_PREFIX}.uproject").is_file()
            or (cand / "Intermediate").is_dir()
            or (cand / "Saved" / "Cooked").is_dir()
        )
        if fallback is None and has_warm_state:
            fallback = cand.resolve()
    return fallback


def _has_warm_ddc_markers(path: Path) -> bool:
    if not path.is_dir():
        return False
    return any((path / marker).is_dir() for marker in ("Zen", "Buckets", "UbaCache"))


def _probe_warm_ddc_dir() -> Path | None:
    """Locate an existing warm Unreal DDC directory on local fixed Windows drives."""
    for drive in _iter_fixed_windows_drives():
        cand = Path(f"{drive}twom-build") / "DDC"
        if _has_warm_ddc_markers(cand):
            return cand.resolve()
    return None


def _resolve_mirror_dir(
    env_local: dict[str, str],
    mirror_dir_override: str | Path | None,
    no_mirror: bool,
) -> Path | None:
    if no_mirror:
        return None
    if mirror_dir_override is not None and str(mirror_dir_override).strip():
        return Path(str(mirror_dir_override).strip()).expanduser().resolve()
    raw_mirror = os.environ.get("TWOM_WIN_MIRROR_DIR", "").strip() or env_local.get("TWOM_WIN_MIRROR_DIR", "").strip()
    if raw_mirror:
        return Path(raw_mirror).expanduser().resolve()
    default_mirror = (Path.home() / ".t3" / "murim-win64-build" / "mirror").resolve()
    if _has_default_mirror_markers(default_mirror):
        return default_mirror
    probed = _probe_warm_mirror_dir()
    return probed if probed is not None else default_mirror


def _resolve_ddc_dir(
    repo: Path,
    env_local: dict[str, str],
    ddc_dir_override: str | Path | None,
    *,
    mirror_dir: Path | None = None,
) -> Path:
    if ddc_dir_override is not None and str(ddc_dir_override).strip():
        return Path(str(ddc_dir_override).strip()).expanduser().resolve()
    for key, val in os.environ.items():
        if key.casefold() == "ue-localdatacachepath" and val.strip():
            return Path(val.strip()).expanduser().resolve()
    raw_twom = os.environ.get("TWOM_UE_DDC_DIR", "").strip() or env_local.get("TWOM_UE_DDC_DIR", "").strip()
    if raw_twom:
        return Path(raw_twom).expanduser().resolve()
    if mirror_dir is not None:
        sibling_ddc = mirror_dir.parent / "DDC"
        if _has_warm_ddc_markers(sibling_ddc):
            return sibling_ddc.resolve()
    cfg = _load_orchestrator_config(repo)
    raw_cfg_ddc = ((cfg.get("verificationPipeline") or {}).get("cache") or {}).get("ddcDir")
    cfg_ddc = Path(raw_cfg_ddc.strip()).expanduser().resolve() if isinstance(raw_cfg_ddc, str) and raw_cfg_ddc.strip() else None
    if cfg_ddc is not None and _has_warm_ddc_markers(cfg_ddc):
        return cfg_ddc
    probed = _probe_warm_ddc_dir()
    if probed is not None:
        return probed
    return cfg_ddc if cfg_ddc is not None else (Path.home() / ".t3" / "murim-ue-ddc").resolve()


def resolve_build_dirs(
    repo: Path,
    version: str,
    client_config: str,
    *,
    env_local: dict[str, str] | None = None,
    mirror_dir_override: str | Path | None = None,
    ddc_dir_override: str | Path | None = None,
    stage_dir_override: str | Path | None = None,
    no_mirror: bool = False,
) -> dict[str, Path | None]:
    """Resolve device-local mirror, DDC, staging, and build-lock directories."""
    layered = env_local if env_local is not None else load_env_local_chain(repo)
    normalized_ver = rel.format_semver(rel.parse_semver(version))
    cfg_lower = client_config.lower()

    mirror_dir = _resolve_mirror_dir(layered, mirror_dir_override, no_mirror)
    ddc_dir = _resolve_ddc_dir(repo, layered, ddc_dir_override, mirror_dir=mirror_dir)

    if stage_dir_override is not None and str(stage_dir_override).strip():
        stage_dir = Path(str(stage_dir_override).strip()).expanduser().resolve()
    elif mirror_dir is not None:
        stage_dir = (mirror_dir.parent / f"stage-v{normalized_ver}-{cfg_lower}").resolve()
    else:
        stage_dir = (Path.home() / ".t3" / "murim-win64-build" / f"stage-v{normalized_ver}-{cfg_lower}").resolve()

    return {
        "mirrorDir": mirror_dir,
        "ddcDir": ddc_dir,
        "stageDir": stage_dir,
        "lockPath": resolve_build_lock_path(repo),
    }


# ---------------------------------------------------------------------------
# Git status (game-path scoped), LFS preflight, and incremental planning
# ---------------------------------------------------------------------------


def get_git_head_sha(repo: Path) -> str:
    """Return the full 40-character HEAD commit SHA for the repository."""
    sha = rel.run_cmd(["git", "-C", str(repo), "rev-parse", "HEAD"], timeout=30).stdout.strip()
    if not state_mod.is_valid_sha(sha):
        raise RuntimeError(f"Unexpected git HEAD SHA in {repo}: {sha!r}")
    return sha


def get_dirty_game_paths(repo: Path) -> list[str]:
    """Return sorted dirty or untracked paths scoped strictly to game build inputs."""
    proc = rel.run_cmd(
        [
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
            *GAME_BUILD_PATHS,
        ],
        timeout=30,
    )
    entries = proc.stdout.split("\x00")
    dirty: list[str] = []
    idx = 0
    while idx < len(entries):
        item = entries[idx]
        idx += 1
        if not item:
            continue
        status_xy = item[:2]
        path_part = item[3:].replace("\\", "/")
        if path_part:
            dirty.append(path_part)
        if ("R" in status_xy or "C" in status_xy) and idx < len(entries):
            old_part = entries[idx].replace("\\", "/")
            idx += 1
            if old_part:
                dirty.append(old_part)
    return sorted(set(dirty))


def compute_game_cook_and_stage_digests(
    repo: Path,
    commit_sha: str,
    dirty_game_paths: list[str] | None = None,
    *,
    verify_head: bool = True,
) -> tuple[str, str]:
    """Compute cook/stage input digests when cook/stage inputs are clean (allowing NonUFS & cook-safe C++ edits)."""
    if not state_mod.is_valid_sha(commit_sha):
        return "", ""
    try:
        if verify_head:
            head_sha = get_git_head_sha(repo)
            if head_sha.lower() != commit_sha.lower():
                return "", ""
        dirty = dirty_game_paths if dirty_game_paths is not None else get_dirty_game_paths(repo)
        if dirty:
            dirty_classes = rel.classify_dirty_game_paths(repo, dirty)
            if dirty_classes["cookAffecting"] or dirty_classes["stageAffecting"]:
                return "", ""
        listed = rel.run_cmd(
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
                *GAME_BUILD_PATHS,
            ],
            timeout=60,
        ).stdout.splitlines()
    except (RuntimeError, subprocess.TimeoutExpired, OSError):
        return "", ""
    return rel.compute_cook_and_stage_digests_from_tree(repo, listed)


def _stage_cache_stat_matches(
    cache_root: Path,
    stage_meta: Any,
    *,
    ignore_rels: frozenset[str] = frozenset(),
) -> bool:
    """Fast metadata-only check for preflight plan predicting whether stage cache is warm."""
    if not isinstance(stage_meta, dict) or not cache_root.is_dir():
        return False
    manifest = stage_meta.get("manifest")
    file_digests = stage_meta.get("fileDigests")
    if not isinstance(manifest, dict) or not manifest or not isinstance(file_digests, dict):
        return False
    if set(manifest.keys()) != set(file_digests.keys()):
        return False
    if f"{ARTIFACT_PREFIX}/Content/Paks/global.utoc" not in manifest:
        return False
    for rel_path, expected in manifest.items():
        if not isinstance(rel_path, str) or not isinstance(expected, list) or len(expected) != 2:
            return False
        cand = cache_root / rel_path
        if not cand.is_file():
            return False
        if rel_path in ignore_rels:
            continue
        st = cand.stat()
        if st.st_size != expected[0] or st.st_mtime_ns != expected[1]:
            return False
    return True


def _collect_incremental_digests(
    repo: Path,
    project_root: Path,
    uat_path: Path | None,
    commit_sha: str,
    client_config: str,
    dirty_game_paths: list[str] | None,
    *,
    verify_head: bool = True,
) -> dict[str, str]:
    has_root = project_root.is_dir()
    target_scope = "shipping" if client_config == "Shipping" else "development"
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        f_cook = pool.submit(
            compute_game_cook_and_stage_digests,
            repo,
            commit_sha,
            dirty_game_paths,
            verify_head=verify_head,
        )
        f_src = pool.submit(rel._compute_source_build_digest, repo, uat_path) if uat_path is not None else None
        f_ship = (
            pool.submit(rel._compute_source_build_digest, repo, uat_path, scope=target_scope)
            if uat_path is not None
            else None
        )
        f_ed_src = (
            pool.submit(rel._compute_source_build_digest, repo, uat_path, scope="editor_cook")
            if uat_path is not None
            else None
        )
        f_ed_mod = pool.submit(rel._compute_editor_modules_digest, project_root) if has_root else None
        f_tgt_bin = (
            pool.submit(rel._compute_target_binary_digest, project_root, ARTIFACT_PREFIX, client_config)
            if has_root
            else None
        )
        f_prov = (
            pool.submit(rel._compute_cook_output_provenance, project_root, ARTIFACT_PREFIX) if has_root else None
        )
        cook_digest, stage_digest = f_cook.result()
        return {
            "sourceDigest": f_src.result() if f_src is not None else "",
            "shippingSourceDigest": f_ship.result() if f_ship is not None else "",
            "editorSourceDigest": f_ed_src.result() if f_ed_src is not None else "",
            "editorModulesDigest": f_ed_mod.result() if f_ed_mod is not None else "",
            "targetBinaryDigest": f_tgt_bin.result() if f_tgt_bin is not None else "",
            "cookDigest": cook_digest,
            "stageDigest": stage_digest,
            "compressionConfigDigest": rel._compute_compression_config_digest(repo),
            "rendererConfigDigest": rel._compute_renderer_config_digest(repo),
            "ufsConfigDigest": rel._compute_ufs_config_digest(repo),
            "engineBuildVersionSha256": rel._read_engine_build_version_sha(uat_path) if uat_path is not None else "",
            "cookOutputProvenance": f_prov.result() if f_prov is not None else "",
            "stampNonce": rel._read_cook_stamp_nonce(project_root) if has_root else "",
        }


def _compute_stage_fast_path_flags(
    receipt: dict[str, Any],
    digests: dict[str, str],
    project_root: Path,
    client_config: str,
    *,
    skip_build: bool,
    skip_cook: bool,
    no_compile_editor: bool,
    force_build: bool,
    clean_cook: bool,
) -> tuple[str, str, bool, bool]:
    expected_sig = rel._stage_cache_signature(
        ARTIFACT_PREFIX,
        DEFAULT_PLATFORM,
        client_config,
        digests["sourceDigest"],
        digests["targetBinaryDigest"],
        digests["cookDigest"],
        digests["stageDigest"],
        digests["compressionConfigDigest"],
        digests["engineBuildVersionSha256"],
    )
    expected_ufs_sig = rel._stage_ufs_signature(
        ARTIFACT_PREFIX,
        DEFAULT_PLATFORM,
        client_config,
        digests["cookDigest"],
        digests["stageDigest"],
        digests["compressionConfigDigest"],
        digests["ufsConfigDigest"],
        digests["engineBuildVersionSha256"],
    )
    cache_root = project_root / rel.STAGE_CACHE_REL
    stage_stat_ok = _stage_cache_stat_matches(cache_root, receipt.get("stageCacheMeta"))
    ufs_stage_stat_ok = stage_stat_ok or _stage_cache_stat_matches(
        cache_root,
        receipt.get("stageCacheMeta"),
        ignore_rels=frozenset({expected_game_binary_rel(client_config)}),
    )
    sig_match = (bool(expected_sig) and receipt.get("stageCacheSignature") == expected_sig) or (
        bool(expected_ufs_sig)
        and receipt.get("stageUfsSignature") == expected_ufs_sig
        and bool(digests["targetBinaryDigest"])
        and receipt.get("targetBinaryDigest") == digests["targetBinaryDigest"]
    )
    fast_nonufs = all((skip_build, skip_cook, not force_build, not clean_cook, sig_match, stage_stat_ok))
    fast_binary_stage = all(
        (
            client_config == "Shipping",
            not skip_build,
            skip_cook,
            no_compile_editor,
            not force_build,
            not clean_cook,
            bool(expected_ufs_sig),
            receipt.get("stageUfsSignature") == expected_ufs_sig,
            ufs_stage_stat_ok,
        )
    )
    return expected_sig, expected_ufs_sig, fast_nonufs, fast_binary_stage


def _evaluate_receipt_reuse(
    receipt: dict[str, Any],
    digests: dict[str, str],
    project_root: Path,
    client_config: str,
    *,
    force_build: bool,
    clean_cook: bool,
) -> dict[str, Any]:
    same_platform = receipt.get("platform") == DEFAULT_PLATFORM
    same_target = (
        receipt.get("clientConfig") == client_config and receipt.get("artifactPrefix") == ARTIFACT_PREFIX
    )
    editor_dlls_ok = bool(digests["editorModulesDigest"]) and (
        receipt.get("editorModulesDigest") == digests["editorModulesDigest"]
    )
    prev_ship_src = receipt.get("shippingSourceDigest") or receipt.get("sourceDigest") or ""
    cur_ship_src = digests["shippingSourceDigest"] or digests["sourceDigest"]
    target_source_ok = bool(cur_ship_src) and same_platform and prev_ship_src == cur_ship_src
    prev_ed_src = receipt.get("editorSourceDigest") or receipt.get("sourceDigest") or ""
    cur_ed_src = digests["editorSourceDigest"] or digests["sourceDigest"]
    editor_source_ok = bool(cur_ed_src) and same_platform and prev_ed_src == cur_ed_src

    cook_ok = all(
        (
            bool(digests["cookDigest"]),
            same_platform,
            same_target,
            receipt.get("cookInputsDigest") == digests["cookDigest"],
            receipt.get("engineBuildVersionSha256", "") == digests["engineBuildVersionSha256"],
        )
    )
    provenance_ok = all(
        (
            bool(digests["cookOutputProvenance"]),
            receipt.get("cookOutputProvenance") == digests["cookOutputProvenance"],
            bool(digests["stampNonce"]),
            receipt.get("cookStampNonce") == digests["stampNonce"],
        )
    )
    skip_cook = all((not clean_cook, not force_build, editor_dlls_ok, cook_ok, provenance_ok))
    no_compile_editor = all((not force_build, same_platform, editor_dlls_ok, skip_cook or editor_source_ok))
    skip_build = all(
        (
            not force_build,
            same_platform,
            same_target,
            target_source_ok,
            bool(digests["targetBinaryDigest"]),
            receipt.get("targetBinaryDigest") == digests["targetBinaryDigest"],
        )
    )
    expected_sig, expected_ufs_sig, fast_nonufs, fast_binary_stage = _compute_stage_fast_path_flags(
        receipt,
        digests,
        project_root,
        client_config,
        skip_build=skip_build,
        skip_cook=skip_cook,
        no_compile_editor=no_compile_editor,
        force_build=force_build,
        clean_cook=clean_cook,
    )
    prev_renderer = str(receipt.get("rendererConfigDigest") or "")
    renderer_changed = bool(digests["rendererConfigDigest"]) and bool(prev_renderer) and (
        prev_renderer != digests["rendererConfigDigest"]
    )
    return {
        "expectedStageSignature": expected_sig,
        "expectedStageUfsSignature": expected_ufs_sig,
        "noCompileEditor": no_compile_editor,
        "skipBuild": skip_build,
        "skipCook": skip_cook,
        "fastNonUfsRefresh": fast_nonufs,
        "fastBinaryStageRefresh": fast_binary_stage,
        "rendererConfigChanged": renderer_changed,
    }


def plan_incremental_windows_build(
    repo: Path,
    project_root: Path,
    uat_path: Path | None,
    commit_sha: str,
    client_config: str,
    *,
    force_build: bool = False,
    clean_cook: bool = False,
    dirty_game_paths: list[str] | None = None,
    verify_head: bool = True,
) -> dict[str, Any]:
    """Compute incremental build/cook/stage reuse plan using game-path-scoped dirty checks."""
    receipt = rel._load_build_receipt(project_root) if project_root.is_dir() else {}
    digests = _collect_incremental_digests(
        repo,
        project_root,
        uat_path,
        commit_sha,
        client_config,
        dirty_game_paths,
        verify_head=verify_head,
    )
    flags = _evaluate_receipt_reuse(
        receipt,
        digests,
        project_root,
        client_config,
        force_build=force_build,
        clean_cook=clean_cook,
    )
    return {
        "sourceDigest": digests["sourceDigest"],
        "shippingSourceDigest": digests["shippingSourceDigest"],
        "editorSourceDigest": digests["editorSourceDigest"],
        "editorModulesDigest": digests["editorModulesDigest"],
        "targetBinaryDigest": digests["targetBinaryDigest"],
        "cookDigest": digests["cookDigest"],
        "stageDigest": digests["stageDigest"],
        "compressionConfigDigest": digests["compressionConfigDigest"],
        "rendererConfigDigest": digests["rendererConfigDigest"],
        "ufsConfigDigest": digests["ufsConfigDigest"],
        "engineBuildVersionSha256": digests["engineBuildVersionSha256"],
        "cookOutputProvenance": digests["cookOutputProvenance"],
        "cookStampNonce": digests["stampNonce"] if flags["skipCook"] else "",
        "hasWarmReceipt": bool(receipt),
        **flags,
    }


def _is_lfs_pointer_file(path: str, size: int) -> bool:
    if not (rel.LFS_POINTER_MIN_BYTES <= size <= rel.LFS_POINTER_MAX_BYTES):
        return False
    header = rel.LFS_POINTER_HEADER
    try:
        with open(path, "rb") as handle:
            return handle.read(len(header)) == header
    except OSError as exc:
        raise OSError(f"Failed to read Git LFS preflight candidate {path}: {exc}") from exc


def _scan_dir_lfs_pointers(top_dir: Path, *, exclude_ext: bool) -> int:
    pointers = 0
    stack = [str(top_dir)]
    while stack:
        cur = stack.pop()
        with os.scandir(cur) as it:
            entries = list(it)
        for entry in entries:
            if rel.is_reparse_or_link(entry):
                continue
            name_cf = entry.name.casefold()
            if entry.is_dir(follow_symlinks=False):
                if name_cf in rel.MIRROR_PROTECTED_DIR_NAMES:
                    continue
                if exclude_ext and name_cf in rel.MIRROR_EXTERNAL_ACTOR_DIR_NAMES:
                    continue
                stack.append(entry.path)
            elif entry.is_file(follow_symlinks=False):
                if _is_lfs_pointer_file(entry.path, entry.stat(follow_symlinks=False).st_size):
                    pointers += 1
    return pointers


def _scan_game_lfs_pointer_count(repo: Path) -> int:
    """Count unmaterialized Git LFS pointer files under game build paths via fast os.scandir."""
    exclude_ext = not rel._cooked_maps_use_external_actors(repo)
    total = 0
    for top_name in ("Content", "Build", "Source", "Config"):
        top_dir = repo / top_name
        if top_dir.is_dir():
            total += _scan_dir_lfs_pointers(top_dir, exclude_ext=exclude_ext)
    return total


def ensure_git_lfs_pulled(repo: Path, *, skip: bool = False) -> dict[str, Any]:
    """Check game-path Git LFS pointers via fast stat/header scan; pull and fail closed if pointers remain."""
    if skip:
        return {"skipped": True, "lfsAvailable": None, "pointerCount": 0, "pulled": False}
    pointer_count = _scan_game_lfs_pointer_count(repo)
    if pointer_count == 0:
        return {"skipped": False, "lfsAvailable": True, "pointerCount": 0, "pulled": False, "scanMode": "fast-stat"}
    check = subprocess.run(
        ["git", "-C", str(repo), "lfs", "version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=15,
    )
    if check.returncode != 0:
        raise RuntimeError(
            f"Found {pointer_count} unmaterialized Git LFS pointer(s) under game build paths, "
            "but `git lfs` is unavailable. Install Git LFS and run `git lfs pull` (or pass --skip-lfs-pull)."
        )
    rel.run_cmd(
        ["git", "-C", str(repo), "lfs", "pull", "-I", rel.LFS_BUILD_INCLUDE],
        timeout=rel.MIRROR_TIMEOUT_SEC,
    )
    remaining = _scan_game_lfs_pointer_count(repo)
    if remaining > 0:
        raise RuntimeError(
            f"Git LFS pull completed but {remaining} unmaterialized Git LFS pointer(s) still remain under game build paths."
        )
    return {
        "skipped": False,
        "lfsAvailable": True,
        "pointerCount": pointer_count,
        "pulled": True,
        "scanMode": "fast-stat",
    }


# ---------------------------------------------------------------------------
# UAT build execution with persistent streaming log
# ---------------------------------------------------------------------------


def default_log_path(stage_dir: Path) -> Path:
    """Return a timestamped persistent build log path beside the staging directory."""
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    return stage_dir.parent / "logs" / f"windows-build-{stamp}.log"


def _prepare_ddc_env(ddc_dir: Path | None) -> dict[str, str]:
    run_env = dict(os.environ)
    run_env["UE_SKIP_UBT_SDK_SETUP"] = "1"
    if ddc_dir is not None:
        for stale_key in [k for k in run_env if k.casefold() == "ue-localdatacachepath"]:
            run_env.pop(stale_key, None)
        ddc_str = str(ddc_dir)
        run_env["UE-LocalDataCachePath"] = ddc_str.replace("/", "\\") if os.name == "nt" else ddc_str
    return run_env


def _handle_readonly_remove_error(func: Any, path: str, _exc_info: Any) -> None:
    with contextlib.suppress(OSError):
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    func(path)


def _safe_rmtree(path: Path, retries: int = 3) -> None:
    """Remove a directory tree, clearing read-only bits and retrying briefly on transient Windows locks."""
    if not path.exists():
        return
    for attempt in range(max(1, retries)):
        try:
            shutil.rmtree(path, onexc=_handle_readonly_remove_error)
            return
        except OSError:
            if attempt >= retries - 1:
                raise
            time.sleep(0.25 * (attempt + 1))


def _run_subprocess_logged(
    cmd: list[str],
    run_env: dict[str, str],
    log_path: Path,
    *,
    label: str,
    header_label: str | None = None,
    before_attempt: Callable[[], None] | None = None,
    append: bool = False,
    retry_ubt_lock: bool = False,
    max_retries: int = 2,
    retry_delay_sec: float = 15.0,
) -> float:
    """Run a build/cook/UAT command streaming stdout+stderr to log_path with optional UBT lock retry."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    attempts = (max(0, int(max_retries)) + 1) if retry_ubt_lock else 1
    banner = header_label or label
    started = time.monotonic()
    for attempt in range(attempts):
        if before_attempt is not None:
            before_attempt()
        mode = "a" if (append or attempt > 0) else "w"
        with log_path.open(mode, encoding="utf-8", errors="replace") as log_handle:
            log_handle.write(f"=== {banner} attempt {attempt + 1}/{attempts} ({state_mod.utc_now_iso()}) ===\n")
            log_handle.write(f"Command: {' '.join(cmd)}\n\n")
            log_handle.flush()
            proc = subprocess.run(
                cmd,
                env=run_env,
                stdin=subprocess.DEVNULL,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                close_fds=True,
                check=False,
                timeout=rel.BUILD_TIMEOUT_SEC,
            )
        if proc.returncode == 0:
            return round(time.monotonic() - started, 2)
        log_text = log_path.read_text(encoding="utf-8", errors="replace")
        if retry_ubt_lock and attempt < attempts - 1 and rel.is_transient_ubt_lock_error(log_text):
            delay = max(0.0, float(retry_delay_sec)) * (attempt + 1)
            if delay > 0.0:
                time.sleep(delay)
            continue
        tail = log_text[-1500:].strip()
        raise rel.CommandError(
            f"{label} failed (exit {proc.returncode}); full log saved at {log_path}\n{tail}",
            full_output=log_text,
            returncode=proc.returncode,
        )
    raise RuntimeError(f"Unreachable: {label} retry loop terminated unexpectedly.")


def run_uat_logged(
    uat_path: Path,
    project_file: Path,
    stage_dir: Path,
    platform: str,
    client_config: str,
    ddc_dir: Path | None,
    log_path: Path,
    *,
    max_retries: int = 2,
    retry_delay_sec: float = 15.0,
    append_log: bool = False,
    **uat_opts: Any,
) -> float:
    """Invoke RunUAT directly (no cmd.exe /c wrapper), streaming output to a persistent log file."""
    skip_stage = bool(uat_opts.get("skip_stage", False))
    cmd = rel.prepare_uat_invocation(
        uat_path,
        project_file,
        stage_dir,
        platform,
        client_config,
        ddc_dir,
        **uat_opts,
    )
    run_env = _prepare_ddc_env(ddc_dir)

    def _reset_stage_dir() -> None:
        if stage_dir.exists():
            _safe_rmtree(stage_dir)
        stage_dir.mkdir(parents=True, exist_ok=True)

    return _run_subprocess_logged(
        cmd,
        run_env,
        log_path,
        label="RunUAT",
        header_label="windows-build UAT",
        before_attempt=None if skip_stage else _reset_stage_dir,
        append=append_log,
        retry_ubt_lock=True,
        max_retries=max_retries,
        retry_delay_sec=retry_delay_sec,
    )


# ---------------------------------------------------------------------------
# Post-build verification suite
# ---------------------------------------------------------------------------


def _dir_tree_stats(root: Path) -> tuple[int, int, int]:
    """Return (file_count, total_bytes, pdb_count) under root via fast os.scandir."""
    file_count = 0
    total_bytes = 0
    pdb_count = 0
    if not root.is_dir():
        return 0, 0, 0
    stack = [str(root)]
    while stack:
        cur = stack.pop()
        with os.scandir(cur) as it:
            for entry in it:
                if entry.is_dir(follow_symlinks=False):
                    stack.append(entry.path)
                elif entry.is_file(follow_symlinks=False):
                    file_count += 1
                    total_bytes += entry.stat(follow_symlinks=False).st_size
                    if entry.name.lower().endswith(".pdb"):
                        pdb_count += 1
    return file_count, total_bytes, pdb_count


def _verify_required_files(package_root: Path, client_config: str, errors: list[str]) -> None:
    required_rels = (
        f"{ARTIFACT_PREFIX}.exe",
        expected_game_binary_rel(client_config),
        f"{ARTIFACT_PREFIX}/Content/Paks/{ARTIFACT_PREFIX}-Windows.pak",
        f"{ARTIFACT_PREFIX}/Content/Paks/{ARTIFACT_PREFIX}-Windows.ucas",
        f"{ARTIFACT_PREFIX}/Content/Paks/{ARTIFACT_PREFIX}-Windows.utoc",
        f"{ARTIFACT_PREFIX}/Content/Paks/global.ucas",
        f"{ARTIFACT_PREFIX}/Content/Paks/global.utoc",
    )
    for rel_path in required_rels:
        candidate = package_root / rel_path
        if not candidate.is_file():
            errors.append(f"Missing required packaged file: {rel_path}")
        elif candidate.stat().st_size <= 0:
            errors.append(f"Required packaged file is empty: {rel_path}")


def _read_nonempty_utf8(path: Path, label: str, errors: list[str]) -> str:
    if not path.is_file():
        errors.append(f"Missing required notice file: {label}")
        return ""
    raw = path.read_bytes()
    if not raw.strip():
        errors.append(f"Notice file is empty: {label}")
        return ""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"Invalid UTF-8 in {label}: {exc}")
        return ""


def _verify_notices(package_root: Path, errors: list[str]) -> bool:
    before = len(errors)
    specs = (
        ("NOTICES.txt", NOTICES_MAIN_TOKENS),
        ("ThirdPartyNotices/MurimBody-OFL-1.1.txt", NOTICES_BODY_TOKENS),
        ("ThirdPartyNotices/MurimDisplay-OFL-1.1.txt", NOTICES_DISPLAY_TOKENS),
    )
    for rel_path, tokens in specs:
        text = _read_nonempty_utf8(package_root / rel_path, rel_path, errors)
        if not text:
            continue
        rel._check_ofl_clauses(text, rel_path, errors)
        for token in tokens:
            if token not in text:
                errors.append(f"{rel_path}: missing required token '{token}'")
    return len(errors) == before


def _verify_crossings_data(repo: Path, package_root: Path, errors: list[str]) -> int:
    src_dir = repo / "Content" / "Data" / "Crossings"
    pkg_dir = package_root / ARTIFACT_PREFIX / "Content" / "Data" / "Crossings"
    if not src_dir.is_dir():
        errors.append(f"Source Crossings data directory missing: {src_dir}")
        return 0
    src_files = {
        p.name: (p.stat().st_size, rel.compute_sha256(p))
        for p in sorted(src_dir.glob("*.json"))
        if p.is_file()
    }
    if "Atmosphere.json" not in src_files:
        errors.append("Source Content/Data/Crossings/Atmosphere.json is missing.")
    empty_src = [name for name, (size, _) in src_files.items() if size <= 0]
    if empty_src:
        errors.append(f"Source Crossings JSON file(s) are empty: {', '.join(empty_src)}")
    if not pkg_dir.is_dir():
        errors.append(f"Packaged Crossings data directory missing: {ARTIFACT_PREFIX}/Content/Data/Crossings")
        return 0
    pkg_files = {
        p.name: (p.stat().st_size, rel.compute_sha256(p))
        for p in sorted(pkg_dir.glob("*.json"))
        if p.is_file()
    }
    missing = sorted(set(src_files) - set(pkg_files))
    extra = sorted(set(pkg_files) - set(src_files))
    mismatched = sorted(name for name in (set(src_files) & set(pkg_files)) if src_files[name] != pkg_files[name])
    if missing:
        errors.append(f"Packaged Crossings JSON missing {len(missing)} file(s): {', '.join(missing[:5])}")
    if extra:
        errors.append(f"Packaged Crossings JSON has {len(extra)} unexpected file(s): {', '.join(extra[:5])}")
    if mismatched:
        errors.append(f"Packaged Crossings JSON SHA-256 mismatch for: {', '.join(mismatched[:5])}")
    return len(pkg_files)


def _verify_container_contents(
    package_root: Path,
    unreal_pak: Path | None,
    errors: list[str],
) -> dict[str, Any]:
    utoc_path = package_root / ARTIFACT_PREFIX / "Content" / "Paks" / f"{ARTIFACT_PREFIX}-Windows.utoc"
    result: dict[str, Any] = {
        "checked": False,
        "utocPath": str(utoc_path),
        "missingAssets": [],
        "forbiddenAssets": [],
    }
    if not utoc_path.is_file():
        return result
    if unreal_pak is None or not unreal_pak.is_file():
        errors.append(f"UnrealPak.exe not found; cannot inspect IoStore container {utoc_path.name}.")
        return result
    with tempfile.TemporaryDirectory(prefix="twom-pak-", ignore_cleanup_errors=True) as tmp_dir:
        csv_path = Path(tmp_dir) / "container.csv"
        try:
            rel.run_cmd(
                [str(unreal_pak), f"-ListContainer={utoc_path}", f"-csv={csv_path}"],
                timeout=120,
            )
        except (RuntimeError, subprocess.TimeoutExpired, OSError) as exc:
            errors.append(f"UnrealPak -ListContainer failed: {exc}")
            return result
        if not csv_path.is_file():
            errors.append("UnrealPak -ListContainer did not produce a container CSV listing.")
            return result
        packed = csv_path.read_text(encoding="utf-8", errors="replace").replace("\\", "/")
    missing = [asset for asset in REQUIRED_PACKED_ASSETS if f"/Content/{asset}." not in packed]
    forbidden = [asset for asset in FORBIDDEN_PACKED_ASSETS if f"/Content/{asset}." in packed]
    result["checked"] = True
    result["missingAssets"] = missing
    result["forbiddenAssets"] = forbidden
    if missing:
        errors.append(f"IoStore container missing required asset(s): {', '.join(missing)}")
    if forbidden:
        errors.append(f"IoStore container contains forbidden legacy asset(s): {', '.join(forbidden)}")
    return result


def verify_packaged_build(
    package_root: Path,
    repo: Path,
    client_config: str,
    *,
    unreal_pak: Path | None = None,
) -> dict[str, Any]:
    """Run all post-build integrity, notice, data parity, and IoStore checks in parallel."""
    if not package_root.is_dir():
        return {
            "passed": False,
            "targetDir": str(package_root),
            "clientConfig": client_config,
            "fileCount": 0,
            "totalBytes": 0,
            "pdbCount": 0,
            "noticesPassed": False,
            "crossingsJsonCount": 0,
            "containerCheck": {"checked": False, "utocPath": "", "missingAssets": [], "forbiddenAssets": []},
            "errors": [f"Packaged build folder not found: {package_root}"],
        }

    req_errors: list[str] = []
    notice_errors: list[str] = []
    cross_errors: list[str] = []
    pak_errors: list[str] = []

    def _run_tree_and_req() -> tuple[int, int, int]:
        fc, tb, pc = _dir_tree_stats(package_root)
        _verify_required_files(package_root, client_config, req_errors)
        if client_config == "Shipping" and pc > 0:
            first_pdb = next(
                p.relative_to(package_root).as_posix()
                for p in sorted(package_root.rglob("*"))
                if p.is_file() and p.suffix.lower() == ".pdb"
            )
            req_errors.append(f"Shipping build contains {pc} .pdb file(s): {first_pdb}")
        return fc, tb, pc

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        f_tree = pool.submit(_run_tree_and_req)
        f_notices = pool.submit(_verify_notices, package_root, notice_errors)
        f_cross = pool.submit(_verify_crossings_data, repo, package_root, cross_errors)
        f_pak = pool.submit(_verify_container_contents, package_root, unreal_pak, pak_errors)
        file_count, total_bytes, pdb_count = f_tree.result()
        notices_passed = f_notices.result()
        crossings_count = f_cross.result()
        container_info = f_pak.result()

    errors = [*req_errors, *notice_errors, *cross_errors, *pak_errors]
    return {
        "passed": len(errors) == 0,
        "targetDir": str(package_root),
        "clientConfig": client_config,
        "fileCount": file_count,
        "totalBytes": total_bytes,
        "pdbCount": pdb_count,
        "noticesPassed": notices_passed,
        "crossingsJsonCount": crossings_count,
        "containerCheck": container_info,
        "errors": errors,
    }


# ---------------------------------------------------------------------------
# Atomic Desktop deployment with same-volume NTFS hardlink reuse
# ---------------------------------------------------------------------------


def _deploy_manifest_path(stage_dir: Path, target_dir: Path) -> Path:
    key = hashlib.sha256(str(target_dir.resolve()).casefold().encode("utf-8")).hexdigest()[:16]
    return stage_dir.parent / "deploy-manifests" / f"{key}.json"


def _load_deploy_manifest(manifest_path: Path | None) -> dict[str, list[Any]]:
    if manifest_path is None or not manifest_path.is_file():
        return {}
    try:
        data = state_mod.load_json(manifest_path)
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("schemaVersion") != 1:
        return {}
    files = data.get("files")
    return files if isinstance(files, dict) else {}


def _save_deploy_manifest(manifest_path: Path | None, target_dir: Path, staged_digests: dict[str, str]) -> None:
    if manifest_path is None or not target_dir.is_dir():
        return
    meta = _scan_dir_files_meta(target_dir)
    files_map: dict[str, list[Any]] = {}
    for rel_path, (sz, mt, ino) in meta.items():
        dig = staged_digests.get(rel_path, "")
        files_map[rel_path] = [sz, mt, ino, dig]
    payload = {
        "schemaVersion": 1,
        "updatedAtUtc": state_mod.utc_now_iso(),
        "files": files_map,
    }
    with contextlib.suppress(OSError):
        state_mod.atomic_write_text(manifest_path, json.dumps(payload, separators=(",", ":")) + "\n")


def _scan_dir_files_meta(root: Path) -> dict[str, tuple[int, int, int]]:
    """Return {rel_posix: (st_size, st_mtime_ns, real_st_ino)} skipping links/junctions."""
    out: dict[str, tuple[int, int, int]] = {}
    if not root.is_dir():
        return out
    stack: list[tuple[str, str]] = [(str(root), "")]
    while stack:
        cur, prefix = stack.pop()
        with os.scandir(cur) as it:
            for entry in it:
                if rel.is_reparse_or_link(entry):
                    continue
                if entry.is_dir(follow_symlinks=False):
                    stack.append((entry.path, f"{prefix}{entry.name}/"))
                elif entry.is_file(follow_symlinks=False):
                    # Use os.stat (not DirEntry.stat) so Windows returns the real 64-bit NTFS file index in st_ino.
                    st = os.stat(entry.path, follow_symlinks=False)
                    out[f"{prefix}{entry.name}"] = (st.st_size, st.st_mtime_ns, st.st_ino)
    return out


def _copy_tree_fast(src_root: Path, dst_root: Path) -> None:
    """Mirror staged build folder into Desktop staging temp folder via robocopy or shutil.copytree."""
    robocopy = (shutil.which("robocopy.exe") or shutil.which("robocopy")) if os.name == "nt" else None
    if robocopy:
        dst_root.mkdir(parents=True, exist_ok=True)
        cmd = [
            robocopy,
            str(src_root),
            str(dst_root),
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
        ]
        rel.run_cmd(cmd, timeout=rel.MIRROR_TIMEOUT_SEC, allowed_codes=frozenset(range(8)))
        return
    shutil.copytree(src_root, dst_root)


def _select_reusable_desktop_files(
    staged_root: Path,
    staged_meta: dict[str, tuple[int, int, int]],
    target_dir: Path,
    desktop_dir: Path,
    deploy_manifest: dict[str, list[Any]],
    staged_digests: dict[str, str],
) -> tuple[set[str], dict[str, str]]:
    """Select cryptographically verified unchanged files in target_dir eligible for same-volume os.link reuse."""
    if not target_dir.is_dir() or not staged_digests:
        return set(), {}
    try:
        if os.stat(target_dir).st_dev != os.stat(desktop_dir).st_dev:
            return set(), {}
    except OSError:
        return set(), {}
    target_meta = _scan_dir_files_meta(target_dir)
    candidates: list[str] = []

    for rel_path, (s_sz, s_mt, _s_ino) in staged_meta.items():
        s_dig = staged_digests.get(rel_path)
        t_info = target_meta.get(rel_path)
        if not s_dig or t_info is None or t_info[0] != s_sz:
            continue
        dm = deploy_manifest.get(rel_path)
        manifest_match = (
            isinstance(dm, list)
            and len(dm) == 4
            and dm[3] == s_dig
            and t_info == (dm[0], dm[1], dm[2])
        )
        if manifest_match or t_info[1] == s_mt:
            candidates.append(rel_path)

    if not candidates:
        return set(), {}

    # Always cryptographically prove target_dir bytes match staged_root bytes (prevents same-size/same-mtime tampering).
    # Hashing staged_root and target_dir in parallel with 16 MiB chunked SHA-256 completes in ~0.35s for 2.7 GB.
    staged_items = [(r, staged_root / r) for r in candidates]
    target_items = [(r, target_dir / r) for r in candidates]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_src = pool.submit(rel.hash_files_chunked_parallel, staged_items)
        f_dst = pool.submit(rel.hash_files_chunked_parallel, target_items)
        src_chunk_digests = f_src.result()
        dst_chunk_digests = f_dst.result()

    reusable: set[str] = set()
    verified_digests: dict[str, str] = {}
    for rel_path in candidates:
        s_chunk = src_chunk_digests.get(rel_path)
        if s_chunk and s_chunk == dst_chunk_digests.get(rel_path):
            reusable.add(rel_path)
            verified_digests[rel_path] = staged_digests[rel_path]
    return reusable, verified_digests


def _populate_staging_with_hardlinks(
    staged_root: Path,
    target_dir: Path,
    staging_dir: Path,
    staged_meta: dict[str, tuple[int, int, int]],
    reusable: set[str],
) -> int:
    """Populate staging_dir by hardlinking reusable files from target_dir and copying changed files."""
    staging_dir.mkdir(parents=True, exist_ok=True)
    to_copy: list[str] = []
    linked = 0
    for rel_path in sorted(staged_meta.keys()):
        dst = staging_dir / rel_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        if rel_path in reusable:
            try:
                os.link(target_dir / rel_path, dst)
                linked += 1
                continue
            except OSError:
                pass
        to_copy.append(rel_path)

    if to_copy:
        workers = min(16, max(4, os.cpu_count() or 4))

        def _copy_one(rel_path: str) -> None:
            shutil.copy2(staged_root / rel_path, staging_dir / rel_path)

        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(_copy_one, to_copy))
    return linked


def _stage_desktop_copy(
    staged_root: Path,
    desktop_dir: Path,
    folder_name: str,
    client_config: str,
    *,
    manifest_path: Path | None = None,
    staged_digests: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Copy or hardlink-reuse verified staged build into a hidden Desktop staging folder."""
    validated = validate_folder_name(folder_name)
    started = time.monotonic()
    staged_meta = _scan_dir_files_meta(staged_root)
    src_files = len(staged_meta)
    src_bytes = sum(row[0] for row in staged_meta.values())
    if src_files == 0:
        raise RuntimeError(f"Staged build directory is empty: {staged_root}")

    desktop_dir.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex[:8]
    target_dir = desktop_dir / validated
    staging_dir = desktop_dir / f".{validated}.staging-{token}"
    backup_dir = desktop_dir / f".{validated}.old-{token}"
    digests_map = staged_digests or {}
    reusable: set[str] = set()
    if digests_map and target_dir.is_dir():
        deploy_manifest = _load_deploy_manifest(manifest_path)
        reusable, _ = _select_reusable_desktop_files(
            staged_root, staged_meta, target_dir, desktop_dir, deploy_manifest, digests_map
        )

    hardlinked_count = 0
    try:
        if reusable:
            hardlinked_count = _populate_staging_with_hardlinks(
                staged_root, target_dir, staging_dir, staged_meta, reusable
            )
        else:
            _copy_tree_fast(staged_root, staging_dir)
        dst_files, dst_bytes, dst_pdbs = _dir_tree_stats(staging_dir)
        if dst_files != src_files or dst_bytes != src_bytes:
            raise RuntimeError(
                f"Desktop staging copy integrity mismatch: expected {src_files} files ({src_bytes} bytes), "
                f"got {dst_files} files ({dst_bytes} bytes)."
            )
        if client_config == "Shipping" and dst_pdbs > 0:
            raise RuntimeError(f"Desktop staging copy contains {dst_pdbs} .pdb file(s) in Shipping mode.")
    except Exception:
        with contextlib.suppress(OSError):
            _safe_rmtree(staging_dir)
        raise

    return {
        "targetDir": target_dir,
        "stagingDir": staging_dir,
        "backupDir": backup_dir,
        "fileCount": dst_files,
        "totalBytes": dst_bytes,
        "hardlinkedFiles": hardlinked_count,
        "started": started,
        "manifestPath": manifest_path,
        "stagedDigests": digests_map,
    }


def _commit_desktop_swap(staged_ctx: dict[str, Any], *, final_digests: dict[str, str] | None = None) -> dict[str, Any]:
    """Atomically swap a prepared Desktop staging folder into target_dir with full rollback."""
    target_dir: Path = staged_ctx["targetDir"]
    staging_dir: Path = staged_ctx["stagingDir"]
    backup_dir: Path = staged_ctx["backupDir"]
    moved_existing = False
    try:
        if target_dir.exists():
            target_dir.rename(backup_dir)
            moved_existing = True
        staging_dir.rename(target_dir)
    except OSError as exc:
        if moved_existing and backup_dir.exists() and not target_dir.exists():
            with contextlib.suppress(OSError):
                backup_dir.rename(target_dir)
        with contextlib.suppress(OSError):
            _safe_rmtree(staging_dir)
        raise RuntimeError(
            f"Failed to swap build folder into {target_dir}: {exc}. "
            f"Close any running {ARTIFACT_PREFIX} process or open handle locking this folder and retry."
        ) from exc

    stale_backup = ""
    if moved_existing and backup_dir.exists():
        try:
            _safe_rmtree(backup_dir)
        except OSError:
            stale_backup = str(backup_dir)

    digests_to_save = final_digests if final_digests is not None else staged_ctx.get("stagedDigests") or {}
    _save_deploy_manifest(staged_ctx.get("manifestPath"), target_dir, digests_to_save)

    result: dict[str, Any] = {
        "targetDir": str(target_dir),
        "fileCount": staged_ctx["fileCount"],
        "totalBytes": staged_ctx["totalBytes"],
        "replacedExisting": moved_existing,
        "hardlinkedFiles": staged_ctx["hardlinkedFiles"],
        "deployDurationSec": round(time.monotonic() - staged_ctx["started"], 2),
    }
    if stale_backup:
        result["staleBackupDir"] = stale_backup
    return result


def deploy_to_desktop(
    staged_root: Path,
    desktop_dir: Path,
    folder_name: str,
    client_config: str,
    *,
    manifest_path: Path | None = None,
    staged_digests: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Copy verified staged build to a hidden Desktop sibling and atomically swap into place."""
    staged_ctx = _stage_desktop_copy(
        staged_root,
        desktop_dir,
        folder_name,
        client_config,
        manifest_path=manifest_path,
        staged_digests=staged_digests,
    )
    return _commit_desktop_swap(staged_ctx)


# ---------------------------------------------------------------------------
# Build orchestration helpers (Direct UBT, Pipelined Build+Cook, Fast Refresh)
# ---------------------------------------------------------------------------


def _run_uat_stage_only(
    uat_path: Path,
    project_file: Path,
    stage_dir: Path,
    client_config: str,
    ddc_dir: Path | None,
    log_path: Path,
    *,
    clean_cook: bool = False,
    reference_container: Path | None = None,
    zen_endpoint: str | None = None,
) -> float:
    dur = run_uat_logged(
        uat_path,
        project_file,
        stage_dir,
        DEFAULT_PLATFORM,
        client_config,
        ddc_dir,
        log_path,
        skip_build=True,
        no_compile_editor=True,
        skip_cook=True,
        clean_cook=clean_cook,
        reference_container=reference_container,
        zen_endpoint=zen_endpoint,
        append_log=True,
    )
    rel.capture_direct_stage_template(project_file.parent, uat_path, client_config, ARTIFACT_PREFIX)
    return dur


def _stage_nonufs_tree_direct(
    project_root: Path,
    uat_path: Path,
    dst_win: Path,
    client_config: str,
    nonufs_pairs: list[list[str]],
) -> None:
    """Copy/hardlink all NonUFS binaries, DLLs, Data, Notices, and bootstrapper in parallel with Pak/IoStore."""
    staged_ini = dst_win / "Engine" / "Config" / f"StagedBuild_{ARTIFACT_PREFIX}.ini"
    staged_ini.parent.mkdir(parents=True, exist_ok=True)
    staged_ini.write_bytes(b"")

    exe_name = (
        f"{ARTIFACT_PREFIX}.exe"
        if client_config == "Development"
        else f"{ARTIFACT_PREFIX}-Win64-{client_config}.exe"
    )
    copy_pairs: list[tuple[Path, Path]] = [
        (Path(src), dst_win / dst.replace("\\", "/")) for src, dst in nonufs_pairs
    ]

    bin_prefix = f"{ARTIFACT_PREFIX}/Binaries/Win64/".lower()
    for src, dst in copy_pairs:
        if client_config == "Shipping" and dst.suffix.lower() == ".pdb":
            continue
        dst_rel_low = dst.relative_to(dst_win).as_posix().lower()
        if dst_rel_low.startswith(bin_prefix):
            # Never hardlink mutable project Binaries/Win64/** outputs (including nested D3D12/tbb DLLs).
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        else:
            rel._hardlink_or_copy(src, dst)

    # Always copy (never hardlink) mutable game binary & bootstrapper so stage/cache never alias UBT/UAT outputs.
    for src_bin, dst_bin in (
        (project_root / "Binaries" / "Win64" / exe_name, dst_win / expected_game_binary_rel(client_config)),
        (project_root / "Intermediate" / "Staging" / f"{ARTIFACT_PREFIX}.exe", dst_win / f"{ARTIFACT_PREFIX}.exe"),
    ):
        dst_bin.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_bin, dst_bin)

    for src_rel, dst_rel in (
        (Path("Content") / "Data", Path(ARTIFACT_PREFIX) / "Content" / "Data"),
        (Path("Build") / "Notices", Path(ARTIFACT_PREFIX) / "Build" / "Notices"),
    ):
        src_dir = project_root / src_rel
        dst_dir = dst_win / dst_rel
        if src_dir.is_dir():
            shutil.copytree(src_dir, dst_dir, dirs_exist_ok=True)


def _write_direct_stage_manifests(dst_win: Path, ufs_dst_rels: list[str]) -> None:
    paks_prefix = f"{ARTIFACT_PREFIX}/Content/Paks/"
    nonufs_lines: list[str] = []
    pak_lines: list[str] = []
    for rel_path in sorted(_scan_dir_files_meta(dst_win).keys()):
        if rel_path in ("Manifest_NonUFSFiles_Win64.txt", "Manifest_UFSFiles_Win64.txt"):
            continue
        ts = rel._format_manifest_timestamp(dst_win / rel_path)
        if rel_path.startswith(paks_prefix):
            pak_lines.append(f"{rel_path}\t{ts}")
        else:
            nonufs_lines.append(f"{rel_path}\t{ts}")
    ufs_lines = [f"{r}\t1601-01-01T00:00:00.000Z" for r in sorted(set(ufs_dst_rels))]
    ufs_lines.extend(pak_lines)
    (dst_win / "Manifest_NonUFSFiles_Win64.txt").write_text(
        "\n".join(nonufs_lines) + ("\n" if nonufs_lines else ""), encoding="utf-8", newline="\n"
    )
    (dst_win / "Manifest_UFSFiles_Win64.txt").write_text(
        "\n".join(ufs_lines) + ("\n" if ufs_lines else ""), encoding="utf-8", newline="\n"
    )


def _prepare_direct_stage_inputs(
    project_root: Path,
    uat_path: Path,
    client_config: str,
    tmp_root: Path,
    *,
    zen_endpoint: str,
) -> tuple[dict[str, Any], list[str], list[str], list[str]] | None:
    """Validate all fail-closed Direct Parallel Stage preconditions and build Pak/IoStore lists."""
    template = rel.load_direct_stage_template(project_root, uat_path, client_config, ARTIFACT_PREFIX)
    if template is None:
        return None
    exe_name = (
        f"{ARTIFACT_PREFIX}.exe"
        if client_config == "Development"
        else f"{ARTIFACT_PREFIX}-Win64-{client_config}.exe"
    )
    required = (
        project_root / "Intermediate" / "Staging" / f"{ARTIFACT_PREFIX}.exe",
        project_root / "Binaries" / "Win64" / exe_name,
        project_root / "Build" / "Windows" / "FileOpenOrder" / "GameOpenOrder.log",
    )
    if not all(p.is_file() for p in required):
        return None
    io_res = rel.query_zen_oplog_iostore_entries(project_root, ARTIFACT_PREFIX, zen_endpoint=zen_endpoint)
    if io_res is None:
        return None
    proj_res = rel.build_direct_stage_project_pak_lines(
        project_root, ARTIFACT_PREFIX, tmp_root / "Config", uat_path=uat_path
    )
    if proj_res is None:
        return None
    iostore_lines, io_ufs_rels = io_res
    proj_pak_lines, proj_ufs_rels = proj_res
    engine_pak_lines: list[str] = template["enginePakLines"]
    engine_ufs_rels = [
        m.group(2).removeprefix("../../../")
        for ln in engine_pak_lines
        if (m := rel._QUOTED_PAIR_RE.match(str(ln)))
    ]
    pak_lines = [*engine_pak_lines, *proj_pak_lines]
    ufs_rels = [*engine_ufs_rels, *io_ufs_rels, *proj_ufs_rels]
    return template, pak_lines, iostore_lines, ufs_rels


def _try_direct_parallel_stage(
    uat_path: Path,
    project_file: Path,
    stage_dir: Path,
    client_config: str,
    run_env: dict[str, str],
    log_path: Path,
    unreal_pak: Path | None,
    *,
    zen_endpoint: str,
    reference_container: Path | None,
) -> float | None:
    """Bypass UAT Stage for Shipping by running Pak || IoStore || NonUFS copy concurrently (fail-closed)."""
    if client_config != "Shipping" or unreal_pak is None or not unreal_pak.is_file():
        return None
    project_root = project_file.parent
    tmp_root = Path(tempfile.mkdtemp(prefix="twom-dstage-"))
    pak_out_log = tmp_root / "pak_stdout.log"
    io_out_log = tmp_root / "iostore_stdout.log"
    merged_logs = False
    try:
        prepared = _prepare_direct_stage_inputs(
            project_root, uat_path, client_config, tmp_root, zen_endpoint=zen_endpoint
        )
        if prepared is None:
            return None
        template, pak_lines, iostore_lines, ufs_rels = prepared

        started = time.monotonic()
        if stage_dir.exists():
            _safe_rmtree(stage_dir)
        dst_win = stage_dir / "Windows"
        paks_dir = dst_win / ARTIFACT_PREFIX / "Content" / "Paks"
        paks_dir.mkdir(parents=True, exist_ok=True)

        pak_list = tmp_root / f"PakList_{ARTIFACT_PREFIX}-Windows.txt"
        io_list = tmp_root / f"PakListIoStore_{ARTIFACT_PREFIX}-Windows.txt"
        pak_cmds = tmp_root / "PakCommands.txt"
        io_cmds = tmp_root / "IoStoreCommands.txt"
        pak_out = paks_dir / f"{ARTIFACT_PREFIX}-Windows.pak"
        utoc_out = paks_dir / f"{ARTIFACT_PREFIX}-Windows.utoc"
        pak_list.write_text("\r\n".join(pak_lines) + "\r\n", encoding="utf-8-sig", newline="")
        io_list.write_text("\r\n".join(iostore_lines) + "\r\n", encoding="utf-8-sig", newline="")
        pak_cmds.write_text(f'"{pak_out}" -create="{pak_list}"\r\n', encoding="utf-8-sig", newline="")
        io_cmds.write_text(
            f'-Output="{utoc_out}" -ContainerName={ARTIFACT_PREFIX}-Windows -ResponseFile="{io_list}"\r\n',
            encoding="utf-8-sig",
            newline="",
        )
        pak_cmd, io_cmd = rel.build_direct_unrealpak_cmds(
            unreal_pak,
            project_file,
            dst_win,
            ARTIFACT_PREFIX,
            client_config,
            pak_commands=pak_cmds,
            iostore_commands=io_cmds,
            pak_log=tmp_root / "UnrealPak_Pak.log",
            iostore_log=tmp_root / "UnrealPak_IoStore.log",
            zen_endpoint=zen_endpoint,
            reference_container=reference_container,
        )
        stage_errs: list[BaseException] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            f_pak = pool.submit(_run_subprocess_logged, pak_cmd, run_env, pak_out_log, label="Direct Stage (Pak)")
            f_io = pool.submit(_run_subprocess_logged, io_cmd, run_env, io_out_log, label="Direct Stage (IoStore)")
            f_nonufs = pool.submit(
                _stage_nonufs_tree_direct, project_root, uat_path, dst_win, client_config, template["nonUfsPairs"]
            )
            for fut in (f_pak, f_io, f_nonufs):
                try:
                    fut.result()
                except BaseException as exc:
                    stage_errs.append(exc)

        if stage_errs:
            raise stage_errs[0]

        expected_paks = (
            paks_dir / "global.utoc",
            paks_dir / "global.ucas",
            utoc_out,
            paks_dir / f"{ARTIFACT_PREFIX}-Windows.ucas",
            pak_out,
        )
        if not all(p.is_file() and p.stat().st_size > 0 for p in expected_paks):
            raise RuntimeError("Direct parallel stage produced incomplete Pak/IoStore container outputs.")

        _write_direct_stage_manifests(dst_win, ufs_rels)
        stage_sec = round(time.monotonic() - started, 2)
        with log_path.open("a", encoding="utf-8", errors="replace") as handle:
            for sub in (pak_out_log, io_out_log):
                if sub.is_file():
                    handle.write(sub.read_text(encoding="utf-8", errors="replace"))
            handle.write(f"\nStage command time: {stage_sec:.2f} s (direct_parallel_stage)\nBUILD SUCCESSFUL\n")
        merged_logs = True
        return stage_sec
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        with contextlib.suppress(OSError):
            with log_path.open("a", encoding="utf-8", errors="replace") as handle:
                for sub in (pak_out_log, io_out_log):
                    if sub.is_file():
                        handle.write(sub.read_text(encoding="utf-8", errors="replace"))
                handle.write(f"\nDirect parallel stage failed ({exc}); falling back to UAT Stage-only.\n")
            merged_logs = True
        with contextlib.suppress(OSError):
            if stage_dir.exists():
                _safe_rmtree(stage_dir)
        return None
    finally:
        if not merged_logs:
            with contextlib.suppress(OSError):
                with log_path.open("a", encoding="utf-8", errors="replace") as handle:
                    for sub in (pak_out_log, io_out_log):
                        if sub.is_file():
                            handle.write(sub.read_text(encoding="utf-8", errors="replace"))
        with contextlib.suppress(OSError):
            _safe_rmtree(tmp_root, retries=1)


def _run_direct_stage_or_uat_fallback(
    uat_path: Path,
    project_file: Path,
    stage_dir: Path,
    client_config: str,
    ddc_dir: Path | None,
    run_env: dict[str, str],
    log_path: Path,
    direct_tools: dict[str, Path | None],
    *,
    clean_cook: bool,
    reference_container: Path | None,
    zen_endpoint: str,
) -> float:
    stage_sec = _try_direct_parallel_stage(
        uat_path,
        project_file,
        stage_dir,
        client_config,
        run_env,
        log_path,
        direct_tools.get("unrealPak"),
        zen_endpoint=zen_endpoint,
        reference_container=None if clean_cook else reference_container,
    )
    if stage_sec is not None:
        return stage_sec
    return _run_uat_stage_only(
        uat_path,
        project_file,
        stage_dir,
        client_config,
        ddc_dir,
        log_path,
        clean_cook=clean_cook,
        reference_container=reference_container,
        zen_endpoint=zen_endpoint or None,
    )


def _run_direct_ubt_fast_stage(
    uat_path: Path,
    project_file: Path,
    stage_dir: Path,
    client_config: str,
    ddc_dir: Path | None,
    log_path: Path,
    receipt: dict[str, Any],
    build_plan: dict[str, Any],
    get_verified_cache: Callable[[], dict[str, list[int]] | None],
    direct_tools: dict[str, Path | None],
) -> tuple[str, float] | None:
    """Compile target binary directly via UBT while cache verifies in background, then fast-stage."""
    dotnet_exe = direct_tools.get("dotnet")
    ubt_dll = direct_tools.get("ubtDll")
    if dotnet_exe is None or ubt_dll is None:
        return None
    uba_endpoint = rel.ensure_uba_cache_service(uat_path, ddc_dir)
    strip_debug = client_config == "Shipping" and not rel._shipping_debug_info_enabled()
    ubt_cmd = rel.build_direct_ubt_cmd(
        dotnet_exe,
        ubt_dll,
        project_file,
        ARTIFACT_PREFIX,
        DEFAULT_PLATFORM,
        client_config,
        uba_cache_endpoint=uba_endpoint,
        strip_shipping_debug=strip_debug,
    )
    run_env = _prepare_ddc_env(ddc_dir)
    started = time.monotonic()
    build_sec = _run_subprocess_logged(
        ubt_cmd,
        run_env,
        log_path,
        label="windows-build Direct UBT",
        retry_ubt_lock=True,
    )
    verified_cache = get_verified_cache()
    if verified_cache is None:
        # Fallback verification ignoring only the replaced game binary (protects against legacy aliased caches).
        verified_cache = rel._verify_stage_cache(
            project_file.parent / rel.STAGE_CACHE_REL,
            receipt.get("stageCacheMeta"),
            ARTIFACT_PREFIX,
            ignore_rels=frozenset({expected_game_binary_rel(client_config)}),
        )
    stage_sec = (
        rel._try_fast_binary_stage_refresh(
            project_file.parent,
            stage_dir,
            ARTIFACT_PREFIX,
            client_config,
            receipt,
            build_plan["expectedStageUfsSignature"],
            verified_cache,
        )
        if verified_cache is not None
        else None
    )
    if stage_sec is None:
        # Target binary is already built; fall back to UAT Stage-only without recompiling.
        _run_uat_stage_only(uat_path, project_file, stage_dir, client_config, ddc_dir, log_path)
        return "uat", round(time.monotonic() - started, 2)
    with log_path.open("a", encoding="utf-8", errors="replace") as handle:
        handle.write(f"\nBuild command time: {build_sec:.2f} s\n")
        handle.write(f"Stage command time: {stage_sec:.2f} s (fast_binary_stage_refresh)\n")
        handle.write("BUILD SUCCESSFUL\n")
    return "direct_ubt_fast_stage_refresh", round(time.monotonic() - started, 2)


def _run_concurrent_target_and_cook(
    target_cmd: list[str],
    cook_cmd: list[str],
    run_env: dict[str, str],
    log_path: Path,
    client_config: str,
    *,
    ed_sec: float,
    append_log: bool,
) -> None:
    """Run Shipping/Development UBT and UnrealEditor-Cmd Cook concurrently, merging logs."""
    # Manage temp dir directly and suppress OSError on cleanup so UnrealTraceServer holding cook.log
    # (WinError 32) never fails a successful build or raises during GC finalization.
    tmp_root = Path(tempfile.mkdtemp(prefix="twom-pipe-"))
    tgt_log = tmp_root / "target_ubt.log"
    cook_log = tmp_root / "cook.log"
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f_tgt = pool.submit(
                _run_subprocess_logged,
                target_cmd,
                run_env,
                tgt_log,
                label=f"windows-build Direct UBT ({client_config})",
                retry_ubt_lock=True,
            )
            f_cook = pool.submit(
                _run_subprocess_logged,
                cook_cmd,
                run_env,
                cook_log,
                label="windows-build Direct Cook",
            )
            tgt_err: BaseException | None = None
            cook_err: BaseException | None = None
            tgt_sec = 0.0
            cook_sec = 0.0
            try:
                tgt_sec = f_tgt.result()
            except BaseException as exc:
                tgt_err = exc
            try:
                cook_sec = f_cook.result()
            except BaseException as exc:
                cook_err = exc

        with log_path.open("a" if append_log else "w", encoding="utf-8", errors="replace") as handle:
            if tgt_log.is_file():
                handle.write(tgt_log.read_text(encoding="utf-8", errors="replace"))
                handle.write(f"\nBuild command time: {ed_sec + tgt_sec:.2f} s\n\n")
            if cook_log.is_file():
                handle.write(cook_log.read_text(encoding="utf-8", errors="replace"))
                handle.write(f"\nCook command time: {cook_sec:.2f} s\n\n")
        if tgt_err is not None:
            raise RuntimeError(f"windows-build Direct UBT ({client_config}) failed. Full log: {log_path}") from tgt_err
        if cook_err is not None:
            raise RuntimeError(f"windows-build Direct Cook failed. Full log: {log_path}") from cook_err
    finally:
        with contextlib.suppress(OSError):
            _safe_rmtree(tmp_root, retries=1)


def _ensure_pipeline_services(
    uat_path: Path,
    project_file: Path,
    ddc_dir: Path | None,
    zen_endpoint: str,
) -> tuple[str, str]:
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_uba = pool.submit(rel.ensure_uba_cache_service, uat_path, ddc_dir)
        f_zen = (
            pool.submit(
                rel.ensure_zen_server_running,
                uat_path,
                ddc_dir,
                project_root=project_file.parent,
                skip_cook=False,
            )
            if not zen_endpoint
            else None
        )
        return f_uba.result(), (f_zen.result() if f_zen is not None else zen_endpoint)


def resolve_cook_editor_target(project_root: Path, artifact_prefix: str = ARTIFACT_PREFIX) -> str:
    """Use the slim CookEditor target (omitting MurimGameTests) when present, else standard Editor."""
    cook_target = f"{artifact_prefix}CookEditor"
    if (project_root / "Source" / f"{cook_target}.Target.cs").is_file():
        return cook_target
    return f"{artifact_prefix}Editor"


@dataclass(frozen=True)
class _DirectCookStageSpec:
    uat_path: Path
    project_file: Path
    stage_dir: Path
    client_config: str
    ddc_dir: Path | None
    log_path: Path
    build_plan: dict[str, Any]
    get_verified_cache: Callable[[], dict[str, list[int]] | None]
    direct_tools: dict[str, Path | None]
    clean_cook: bool
    zen_endpoint: str


def _run_direct_cook_stage_pipeline(
    spec: _DirectCookStageSpec,
    *,
    need_editor: bool,
    need_target: bool,
) -> float:
    """Run optional CookEditor UBT -> (Cook || capped Target UBT, or Cook alone) -> Direct Stage."""
    editor_cmd = spec.direct_tools["editorCmd"]
    assert editor_cmd is not None
    run_env = _prepare_ddc_env(spec.ddc_dir)
    spec.log_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    uba_endpoint, resolved_zen = _ensure_pipeline_services(
        spec.uat_path, spec.project_file, spec.ddc_dir, spec.zen_endpoint
    )
    cook_cmd = rel.build_direct_cook_cmd(
        editor_cmd,
        spec.project_file,
        DEFAULT_PLATFORM,
        ddc_dir=spec.ddc_dir,
        zen_endpoint=resolved_zen,
        uba_cache_endpoint=uba_endpoint,
        iterate_cook=True,
        clean_cook=spec.clean_cook,
        renderer_config_changed=bool(spec.build_plan.get("rendererConfigChanged")),
    )
    ed_sec = 0.0
    wrote_log = False
    if need_editor:
        dotnet_exe = spec.direct_tools["dotnet"]
        ubt_dll = spec.direct_tools["ubtDll"]
        assert dotnet_exe is not None and ubt_dll is not None
        ed_target = resolve_cook_editor_target(spec.project_file.parent, ARTIFACT_PREFIX)
        ed_cmd = rel.build_direct_ubt_cmd(
            dotnet_exe,
            ubt_dll,
            spec.project_file,
            ed_target,
            DEFAULT_PLATFORM,
            "Development",
            uba_cache_endpoint=uba_endpoint,
            strip_shipping_debug=False,
        )
        ed_sec = _run_subprocess_logged(
            ed_cmd,
            run_env,
            spec.log_path,
            label="windows-build Direct UBT (Editor)",
            append=False,
            retry_ubt_lock=True,
        )
        wrote_log = True

    if need_target:
        dotnet_exe = spec.direct_tools["dotnet"]
        ubt_dll = spec.direct_tools["ubtDll"]
        assert dotnet_exe is not None and ubt_dll is not None
        strip_debug = spec.client_config == "Shipping" and not rel._shipping_debug_info_enabled()
        # Cap overlapped target UBT below all logical cores so concurrent Direct Cook isn't CPU-starved.
        concurrent_max_actions = max(2, (os.cpu_count() or 8) * 3 // 4)
        target_cmd = rel.build_direct_ubt_cmd(
            dotnet_exe,
            ubt_dll,
            spec.project_file,
            ARTIFACT_PREFIX,
            DEFAULT_PLATFORM,
            spec.client_config,
            uba_cache_endpoint=uba_endpoint,
            strip_shipping_debug=strip_debug,
            max_parallel_actions=concurrent_max_actions,
        )
        _run_concurrent_target_and_cook(
            target_cmd,
            cook_cmd,
            run_env,
            spec.log_path,
            spec.client_config,
            ed_sec=ed_sec,
            append_log=wrote_log,
        )
    else:
        cook_sec = _run_subprocess_logged(
            cook_cmd, run_env, spec.log_path, label="windows-build Direct Cook", append=wrote_log
        )
        with spec.log_path.open("a", encoding="utf-8", errors="replace") as handle:
            if need_editor:
                handle.write(f"\nBuild command time: {ed_sec:.2f} s\n")
            handle.write(f"\nCook command time: {cook_sec:.2f} s\n\n")

    ref_container: Path | None = None
    if not spec.clean_cook and spec.get_verified_cache() is not None:
        cand = spec.project_file.parent / rel.STAGE_CACHE_REL / ARTIFACT_PREFIX / "Content" / "Paks" / "global.utoc"
        if cand.is_file():
            ref_container = cand

    _run_direct_stage_or_uat_fallback(
        spec.uat_path,
        spec.project_file,
        spec.stage_dir,
        spec.client_config,
        spec.ddc_dir,
        run_env,
        spec.log_path,
        spec.direct_tools,
        clean_cook=spec.clean_cook,
        reference_container=ref_container,
        zen_endpoint=resolved_zen,
    )
    return round(time.monotonic() - started, 2)


def _try_fast_nonufs_path(
    project_root: Path,
    stage_dir: Path,
    commit_sha: str,
    log_path: Path,
    receipt: dict[str, Any],
    build_plan: dict[str, Any],
    verified_cache: dict[str, list[int]] | None,
    *,
    force_build: bool,
    clean_cook: bool,
) -> float | None:
    if not (
        build_plan["skipBuild"]
        and build_plan["skipCook"]
        and build_plan.get("fastNonUfsRefresh")
        and verified_cache is not None
        and not force_build
        and not clean_cook
    ):
        return None
    expected_sig = build_plan["expectedStageSignature"]
    sig_to_use = expected_sig if receipt.get("stageCacheSignature") == expected_sig else receipt.get("stageCacheSignature", "")
    fast_sec = rel._try_fast_nonufs_stage_refresh(
        project_root,
        stage_dir,
        ARTIFACT_PREFIX,
        receipt,
        sig_to_use,
        verified_cache,
    )
    if fast_sec is None:
        return None
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        f"=== windows-build fast NonUFS stage refresh ({state_mod.utc_now_iso()}) ===\n"
        f"Commit: {commit_sha}\nDuration: {fast_sec}s\n",
        encoding="utf-8",
        newline="\n",
    )
    return fast_sec


def _can_attempt_fast_binary_stage(
    project_root: Path,
    receipt: dict[str, Any],
    build_plan: dict[str, Any],
) -> bool:
    """Cheap O(1) guard deciding whether Direct UBT can overlap background stage-cache verification."""
    expected_ufs = build_plan.get("expectedStageUfsSignature") or ""
    return (
        bool(build_plan.get("fastBinaryStageRefresh"))
        and bool(expected_ufs)
        and receipt.get("stageUfsSignature") == expected_ufs
        and receipt.get("compressionConfigDigest") == build_plan.get("compressionConfigDigest")
        and receipt.get("engineBuildVersionSha256", "") == build_plan.get("engineBuildVersionSha256", "")
        and (project_root / rel.STAGE_CACHE_REL).is_dir()
    )


def _make_verified_cache_getter(
    project_root: Path,
    receipt: dict[str, Any],
    rel_cfg: dict[str, Any],
    build_plan: dict[str, Any],
    *,
    clean_cook: bool,
    preverified_cache: dict[str, list[int]] | None,
    preverified_cache_getter: Callable[[], dict[str, list[int]] | None] | None,
) -> Callable[[], dict[str, list[int]] | None]:
    resolved = False
    cached: dict[str, list[int]] | None = None

    def _get() -> dict[str, list[int]] | None:
        nonlocal resolved, cached
        if clean_cook:
            return None
        if not resolved:
            resolved = True
            if preverified_cache_getter is not None:
                cached = preverified_cache_getter()
            elif preverified_cache is not None:
                cached = preverified_cache
            else:
                cached = rel._verified_stage_cache_for_reuse(project_root, receipt, rel_cfg, build_plan)
        return cached

    return _get


def _try_direct_cook_stage_path(
    spec: _DirectCookStageSpec,
    *,
    has_direct_ubt: bool,
) -> tuple[str, float, str] | None:
    if spec.build_plan["skipCook"] or spec.direct_tools.get("editorCmd") is None:
        return None
    need_editor = not spec.build_plan["noCompileEditor"]
    need_target = not spec.build_plan["skipBuild"]
    if (need_editor or need_target) and not has_direct_ubt:
        return None
    dur = _run_direct_cook_stage_pipeline(spec, need_editor=need_editor, need_target=need_target)
    mode = "pipelined_build_cook_stage" if (need_editor or need_target) else "direct_cook_and_stage"
    return mode, dur, uuid.uuid4().hex


def _execute_build_or_refresh(
    repo: Path,
    project_file: Path,
    uat_path: Path,
    stage_dir: Path,
    commit_sha: str,
    client_config: str,
    ddc_dir: Path | None,
    log_path: Path,
    build_plan: dict[str, Any],
    *,
    force_build: bool,
    clean_cook: bool,
    preverified_cache: dict[str, list[int]] | None = None,
    preverified_cache_getter: Callable[[], dict[str, list[int]] | None] | None = None,
    zen_endpoint: str | None = None,
) -> tuple[str, float, str]:
    """Run fast NonUFS refresh, direct UBT + fast stage, pipelined build+cook, or UAT BuildCookRun."""
    project_root = project_file.parent
    receipt = rel._load_build_receipt(project_root)
    rel_cfg = {"platform": DEFAULT_PLATFORM, "clientConfig": client_config, "artifactPrefix": ARTIFACT_PREFIX}
    get_verified_cache = _make_verified_cache_getter(
        project_root,
        receipt,
        rel_cfg,
        build_plan,
        clean_cook=clean_cook,
        preverified_cache=preverified_cache,
        preverified_cache_getter=preverified_cache_getter,
    )

    if all((build_plan["skipBuild"], build_plan["skipCook"], build_plan.get("fastNonUfsRefresh"), not force_build, not clean_cook)):
        fast_sec = _try_fast_nonufs_path(
            project_root,
            stage_dir,
            commit_sha,
            log_path,
            receipt,
            build_plan,
            get_verified_cache(),
            force_build=force_build,
            clean_cook=clean_cook,
        )
        if fast_sec is not None:
            return "fast_nonufs_stage_refresh", fast_sec, build_plan["cookStampNonce"]

    rel.invalidate_receipt_fields(
        project_root,
        receipt,
        clear_cook=not build_plan["skipCook"],
        clear_binary=not build_plan["skipBuild"],
        clear_editor=not build_plan["noCompileEditor"],
    )
    if not build_plan["skipCook"]:
        (project_root / rel.COOK_STAMP_REL).unlink(missing_ok=True)

    direct_tools = rel.resolve_ue_direct_tools(uat_path)
    has_direct_ubt = direct_tools.get("dotnet") is not None and direct_tools.get("ubtDll") is not None
    can_fast_bin = all(
        (
            client_config == "Shipping",
            has_direct_ubt,
            not force_build,
            not clean_cook,
            _can_attempt_fast_binary_stage(project_root, receipt, build_plan),
        )
    )
    if can_fast_bin:
        fast_bin = _run_direct_ubt_fast_stage(
            uat_path,
            project_file,
            stage_dir,
            client_config,
            ddc_dir,
            log_path,
            receipt,
            build_plan,
            get_verified_cache,
            direct_tools,
        )
        if fast_bin is not None:
            return fast_bin[0], fast_bin[1], build_plan["cookStampNonce"]

    direct_spec = _DirectCookStageSpec(
        uat_path=uat_path,
        project_file=project_file,
        stage_dir=stage_dir,
        client_config=client_config,
        ddc_dir=ddc_dir,
        log_path=log_path,
        build_plan=build_plan,
        get_verified_cache=get_verified_cache,
        direct_tools=direct_tools,
        clean_cook=clean_cook,
        zen_endpoint=zen_endpoint or "",
    )
    direct_res = _try_direct_cook_stage_path(direct_spec, has_direct_ubt=has_direct_ubt)
    if direct_res is not None:
        return direct_res

    uat_kwargs = rel._build_incremental_uat_kwargs(
        project_root, rel_cfg, build_plan, get_verified_cache(), clean_cook=clean_cook
    )
    if zen_endpoint is not None:
        uat_kwargs["zen_endpoint"] = zen_endpoint
    build_sec = run_uat_logged(
        uat_path, project_file, stage_dir, DEFAULT_PLATFORM, client_config, ddc_dir, log_path, **uat_kwargs
    )
    rel.capture_direct_stage_template(project_root, uat_path, client_config, ARTIFACT_PREFIX)
    nonce = build_plan["cookStampNonce"] if (build_plan["skipCook"] and build_plan["cookStampNonce"]) else uuid.uuid4().hex
    return "uat", build_sec, nonce


def _discard_staging_cache_root(staging_cache_root: Path | None) -> None:
    if staging_cache_root is not None and staging_cache_root.exists():
        with contextlib.suppress(OSError):
            _safe_rmtree(staging_cache_root)


def _can_commit_clean_receipt(
    repo: Path | None,
    commit_sha: str,
    dirty_game_paths: list[str],
    build_plan: dict[str, Any],
) -> bool:
    if dirty_game_paths or not (build_plan["cookDigest"] and build_plan["stageDigest"]):
        return False
    if repo is not None and (get_git_head_sha(repo) != commit_sha or get_dirty_game_paths(repo)):
        return False
    return True


def _persist_clean_build_cache(
    project_root: Path,
    stage_dir: Path,
    commit_sha: str,
    client_config: str,
    build_plan: dict[str, Any],
    *,
    build_mode: str,
    cook_nonce: str,
    dirty_game_paths: list[str],
    precomputed_stage_meta: dict[str, Any] | None = None,
    precomputed_digests: dict[str, str] | None = None,
    prior_receipt: dict[str, Any] | None = None,
    staging_cache_root: Path | None = None,
    repo: Path | None = None,
) -> dict[str, Any]:
    """Persist cook stamp, stage cache, and build receipt only for clean, unchanged game-path builds."""
    if not _can_commit_clean_receipt(repo, commit_sha, dirty_game_paths, build_plan):
        _discard_staging_cache_root(staging_cache_root)
        return precomputed_stage_meta or {}
    receipt = prior_receipt if prior_receipt is not None else rel._load_build_receipt(project_root)
    preserved_ed_src = (
        str(receipt.get("editorSourceDigest") or receipt.get("sourceDigest") or "")
        if build_plan.get("noCompileEditor")
        else None
    )
    if build_mode == "fast_nonufs_stage_refresh":
        stage_meta = receipt.get("stageCacheMeta") or {}
        rel._save_build_receipt(
            project_root,
            commit_sha,
            ARTIFACT_PREFIX,
            DEFAULT_PLATFORM,
            client_config,
            build_plan,
            cook_stamp_nonce=cook_nonce,
            stage_cache_meta=stage_meta,
            recompute_outputs=False,
            preserve_editor_source_digest=preserved_ed_src or None,
        )
        return stage_meta
    if not (build_plan["skipCook"] and build_plan["cookStampNonce"]):
        rel._write_cook_stamp_nonce(project_root, cook_nonce)
    if staging_cache_root is not None and staging_cache_root.is_dir():
        rel.commit_staged_windows_cache(project_root, staging_cache_root)
    stage_cache_meta = (
        precomputed_stage_meta
        if precomputed_stage_meta is not None
        else rel._cache_staged_windows(
            project_root, stage_dir, ARTIFACT_PREFIX, precomputed_digests=precomputed_digests
        )
    )
    rel._save_build_receipt(
        project_root,
        commit_sha,
        ARTIFACT_PREFIX,
        DEFAULT_PLATFORM,
        client_config,
        build_plan,
        cook_stamp_nonce=cook_nonce,
        stage_cache_meta=stage_cache_meta,
        recompute_binary=(not build_plan["skipBuild"]) or (build_mode == "uat" and not build_plan["noCompileEditor"]),
        recompute_editor=not build_plan["noCompileEditor"],
        recompute_cook=not build_plan["skipCook"],
        preserve_editor_source_digest=preserved_ed_src or None,
    )
    return stage_cache_meta


# ---------------------------------------------------------------------------
# Subcommand implementations: plan, build, verify
# ---------------------------------------------------------------------------


def _resolve_plan_ue(
    repo: Path,
    args: argparse.Namespace,
    env_local: dict[str, str],
    missing_prereqs: list[str],
) -> tuple[dict[str, Any] | None, Path | None]:
    ue_info: dict[str, Any] | None = None
    try:
        ue_info = resolve_ue_installation(
            repo,
            ue_root_override=args.ue_root,
            uat_override=args.uat,
            env_local=env_local,
        )
    except FileNotFoundError as exc:
        missing_prereqs.append(str(exc))
    unreal_pak: Path | None = ue_info["unrealPakPath"] if ue_info is not None else None
    if ue_info is not None and (unreal_pak is None or not unreal_pak.is_file()):
        missing_prereqs.append(f"UnrealPak.exe not found at expected path: {unreal_pak}")
    return ue_info, unreal_pak


def _resolve_build_dirs_from_args(
    repo: Path,
    version: str,
    client_config: str,
    env_local: dict[str, str],
    args: argparse.Namespace,
) -> dict[str, Path | None]:
    return resolve_build_dirs(
        repo,
        version,
        client_config,
        env_local=env_local,
        mirror_dir_override=args.mirror_dir,
        ddc_dir_override=args.ddc_dir,
        stage_dir_override=args.stage_dir,
        no_mirror=bool(args.no_mirror),
    )


def _common_build_report_fields(
    command: str,
    repo: Path,
    version: str,
    commit_sha: str,
    dirty_game_paths: list[str],
    client_config: str,
    desktop_dir: Path,
    folder_name: str,
    target_dir: Path,
    dirs: dict[str, Path | None],
) -> dict[str, Any]:
    return {
        "command": command,
        "hostname": get_device_hostname(),
        "repoRoot": str(repo),
        "version": version,
        "commitSha": commit_sha,
        "dirtyGamePaths": dirty_game_paths,
        "gamePathsDirty": bool(dirty_game_paths),
        "clientConfig": client_config,
        "platform": DEFAULT_PLATFORM,
        "desktopDir": str(desktop_dir),
        "folderName": folder_name,
        "targetDir": str(target_dir),
        "launcherExe": str(target_dir / f"{ARTIFACT_PREFIX}.exe"),
        "gameBinary": str(target_dir / expected_game_binary_rel(client_config)),
        "mirrorDir": str(dirs["mirrorDir"]) if dirs["mirrorDir"] is not None else None,
        "ddcDir": str(dirs["ddcDir"]),
        "stageDir": str(dirs["stageDir"]),
    }


def run_plan(args: argparse.Namespace) -> dict[str, Any]:
    """Execute read-only preflight planning and return structured JSON-ready dict."""
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        raise FileNotFoundError(f"Repository root not found: {repo}")
    client_config = str(args.config)
    missing_prereqs: list[str] = []

    is_win = os.name == "nt"
    if not is_win:
        missing_prereqs.append(f"Win64 builds require a Windows host (current platform: {sys.platform}).")

    version = rel.read_version_file(repo)
    ini_version = rel.read_default_game_ini_version(repo)
    version_ok = version == ini_version
    if not version_ok:
        missing_prereqs.append(
            f"Version mismatch: VERSION={version} != Config/DefaultGame.ini ProjectVersion={ini_version}."
        )

    folder_name = validate_folder_name(args.folder_name or default_folder_name(version, client_config))
    desktop_dir = resolve_desktop_dir(args.desktop)
    target_dir = desktop_dir / folder_name
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        f_env = pool.submit(load_env_local_chain, repo)
        f_sha = pool.submit(get_git_head_sha, repo)
        f_dirty = pool.submit(get_dirty_game_paths, repo)
        env_local = f_env.result()
        commit_sha = f_sha.result()
        dirty_game_paths = f_dirty.result()
    dirs = _resolve_build_dirs_from_args(repo, version, client_config, env_local, args)
    ue_info, unreal_pak = _resolve_plan_ue(repo, args, env_local, missing_prereqs)

    project_root = dirs["mirrorDir"] if dirs["mirrorDir"] is not None else repo
    assert project_root is not None
    inc_plan = plan_incremental_windows_build(
        repo,
        project_root,
        ue_info["uatPath"] if ue_info is not None else None,
        commit_sha,
        client_config,
        force_build=bool(args.force_build),
        clean_cook=bool(args.clean_cook),
        dirty_game_paths=dirty_game_paths,
        verify_head=False,
    )
    payload = _common_build_report_fields(
        "plan", repo, version, commit_sha, dirty_game_paths, client_config, desktop_dir, folder_name, target_dir, dirs
    )
    payload.update(
        {
            "ready": len(missing_prereqs) == 0,
            "isWindowsHost": is_win,
            "defaultGameIniVersion": ini_version,
            "versionParityOk": version_ok,
            "engineAssociation": read_engine_association(repo),
            "ueRoot": str(ue_info["ueRoot"]) if ue_info is not None else None,
            "uatPath": str(ue_info["uatPath"]) if ue_info is not None else None,
            "unrealPakPath": str(unreal_pak) if unreal_pak is not None else None,
            "ueSource": ue_info["source"] if ue_info is not None else None,
            "lockPath": str(dirs["lockPath"]),
            "incrementalPlan": {
                "skipBuild": inc_plan["skipBuild"],
                "noCompileEditor": inc_plan["noCompileEditor"],
                "skipCook": inc_plan["skipCook"],
                "fastNonUfsRefresh": inc_plan["fastNonUfsRefresh"],
                "fastBinaryStageRefresh": inc_plan["fastBinaryStageRefresh"],
                "hasWarmMirror": bool(dirs["mirrorDir"] is not None and dirs["mirrorDir"].is_dir()),
                "hasWarmReceipt": inc_plan["hasWarmReceipt"],
            },
            "missingPrerequisites": missing_prereqs,
        }
    )
    return payload


def _create_desktop_zip(
    pkg_root: Path,
    desktop_dir: Path,
    folder_name: str,
    client_config: str,
    *,
    entry_digests_out: dict[str, str] | None = None,
) -> tuple[str, str, str]:
    zip_path = desktop_dir / f"{folder_name}.zip"
    sha_path = desktop_dir / f"{folder_name}.zip.sha256"
    sha256_hex = rel.create_release_zip(
        pkg_root,
        zip_path,
        folder_name,
        verify_fn=lambda cand: rel.verify_packaged_zip(cand, folder_name, ARTIFACT_PREFIX, client_config),
        entry_digests_out=entry_digests_out,
    )
    state_mod.atomic_write_text(sha_path, f"{sha256_hex}  {zip_path.name}\n")
    return str(zip_path), str(sha_path), sha256_hex


def _known_reusable_stage_digests(
    prior_receipt: dict[str, Any],
    build_mode: str,
    client_config: str,
) -> dict[str, str]:
    """Return already-verified stage file digests that did not change in this build mode."""
    meta = prior_receipt.get("stageCacheMeta")
    file_digests = meta.get("fileDigests") if isinstance(meta, dict) else None
    if not isinstance(file_digests, dict):
        return {}
    if build_mode == "fast_nonufs_stage_refresh":
        changed = {"Manifest_NonUFSFiles_Win64.txt"}
        return {
            k: v
            for k, v in file_digests.items()
            if isinstance(k, str) and isinstance(v, str) and k not in changed
        }
    if build_mode == "direct_ubt_fast_stage_refresh":
        changed = {expected_game_binary_rel(client_config), "Manifest_NonUFSFiles_Win64.txt"}
        return {
            k: v
            for k, v in file_digests.items()
            if isinstance(k, str) and isinstance(v, str) and k not in changed
        }
    return {}


def _preverify_stage_cache_background(
    project_root: Path,
    client_config: str,
    clean_cook: bool,
) -> dict[str, list[int]] | None:
    if clean_cook or not project_root.is_dir():
        return None
    receipt = rel._load_build_receipt(project_root)
    if (
        receipt.get("platform") != DEFAULT_PLATFORM
        or receipt.get("clientConfig") != client_config
        or receipt.get("artifactPrefix") != ARTIFACT_PREFIX
    ):
        return None
    return rel._verify_stage_cache(project_root / rel.STAGE_CACHE_REL, receipt.get("stageCacheMeta"), ARTIFACT_PREFIX)


@dataclass(frozen=True)
class _FinalizeContext:
    repo: Path
    project_root: Path
    stage_dir: Path
    pkg_root: Path
    desktop_dir: Path
    folder_name: str
    client_config: str
    commit_sha: str
    unreal_pak: Path | None
    build_plan: dict[str, Any]
    prior_receipt: dict[str, Any]
    manifest_path: Path
    known_digests: dict[str, str]
    should_cache: bool
    build_mode: str
    cook_nonce: str
    dirty_game_paths: list[str]
    skip_verify: bool


def _commit_finalized_build(
    ctx: _FinalizeContext,
    staged_ctx: dict[str, Any],
    *,
    precomputed_digests: dict[str, str] | None = None,
    precomputed_stage_meta: dict[str, Any] | None = None,
    staging_cache_root: Path | None = None,
) -> dict[str, Any]:
    stage_meta = _persist_clean_build_cache(
        ctx.project_root,
        ctx.stage_dir,
        ctx.commit_sha,
        ctx.client_config,
        ctx.build_plan,
        build_mode=ctx.build_mode,
        cook_nonce=ctx.cook_nonce,
        dirty_game_paths=ctx.dirty_game_paths,
        precomputed_digests=precomputed_digests,
        precomputed_stage_meta=precomputed_stage_meta,
        prior_receipt=ctx.prior_receipt,
        staging_cache_root=staging_cache_root,
        repo=ctx.repo,
    )
    fallback = precomputed_digests if precomputed_digests is not None else ctx.known_digests
    base_digests = (stage_meta.get("fileDigests") if isinstance(stage_meta, dict) else None) or fallback
    final_digests = dict(base_digests) if isinstance(base_digests, dict) else {}
    # Recompute digests of files rewritten in-place during fast refresh so the Desktop deploy manifest never stores stale hashes.
    if ctx.build_mode in ("fast_nonufs_stage_refresh", "direct_ubt_fast_stage_refresh"):
        refreshed_rels = ["Manifest_NonUFSFiles_Win64.txt"]
        if ctx.build_mode == "direct_ubt_fast_stage_refresh":
            refreshed_rels.append(expected_game_binary_rel(ctx.client_config))
        for rel_path in refreshed_rels:
            cand = ctx.pkg_root / rel_path
            if cand.is_file():
                final_digests[rel_path] = rel.compute_sha256(cand)
            else:
                final_digests.pop(rel_path, None)
    return _commit_desktop_swap(staged_ctx, final_digests=final_digests)


def _stage_desktop_from_ctx(ctx: _FinalizeContext) -> dict[str, Any]:
    return _stage_desktop_copy(
        ctx.pkg_root,
        ctx.desktop_dir,
        ctx.folder_name,
        ctx.client_config,
        manifest_path=ctx.manifest_path,
        staged_digests=ctx.known_digests,
    )


def _finalize_with_zip(ctx: _FinalizeContext) -> tuple[dict[str, Any], dict[str, Any], str, str, str]:
    if ctx.skip_verify:
        verification: dict[str, Any] = {"passed": True, "skipped": True, "errors": []}
    else:
        verification = verify_packaged_build(ctx.pkg_root, ctx.repo, ctx.client_config, unreal_pak=ctx.unreal_pak)
        verification["skipped"] = False
        if not verification["passed"]:
            raise RuntimeError("Staged build verification failed: " + "; ".join(verification["errors"]))
    zip_digests: dict[str, str] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f_zip = pool.submit(
            _create_desktop_zip,
            ctx.pkg_root,
            ctx.desktop_dir,
            ctx.folder_name,
            ctx.client_config,
            entry_digests_out=zip_digests if ctx.should_cache else None,
        )
        f_stage = pool.submit(_stage_desktop_from_ctx, ctx)
        zip_path, zip_sha_path, zip_sha256 = f_zip.result()
        staged_ctx = f_stage.result()
    merged_digests = {**ctx.known_digests, **zip_digests}
    deploy_info = _commit_finalized_build(
        ctx,
        staged_ctx,
        precomputed_digests=merged_digests if merged_digests else None,
    )
    return verification, deploy_info, zip_path, zip_sha_path, zip_sha256


_DEPLOY_HASH_BEFORE_STAGE_MIN_BYTES = 256 * 1024 * 1024
_DEPLOY_LARGE_FILE_MIN_BYTES = 32 * 1024 * 1024


def _should_hash_before_desktop_stage(ctx: _FinalizeContext) -> bool:
    """True when hashing staged outputs in parallel with verify can hardlink multi-GB files on Desktop."""
    if ctx.known_digests:
        return False
    target_dir = ctx.desktop_dir / validate_folder_name(ctx.folder_name)
    if not target_dir.is_dir():
        return False
    deploy_manifest = _load_deploy_manifest(ctx.manifest_path)
    if not deploy_manifest:
        return False
    staged_meta = _scan_dir_files_meta(ctx.pkg_root)
    reusable_bytes = 0
    for rel_path, (sz, _mt, _ino) in staged_meta.items():
        if sz < _DEPLOY_LARGE_FILE_MIN_BYTES:
            continue
        dm = deploy_manifest.get(rel_path)
        if isinstance(dm, list) and len(dm) == 4 and dm[0] == sz and dm[3]:
            reusable_bytes += sz
    return reusable_bytes >= _DEPLOY_HASH_BEFORE_STAGE_MIN_BYTES


def _hash_dir_files_for_deploy(root: Path) -> dict[str, str]:
    items = [(rel_path, root / rel_path) for rel_path in _scan_dir_files_meta(root)]
    return rel._hash_stage_files_parallel(items) if items else {}


def _submit_verify_and_cache(
    pool: concurrent.futures.ThreadPoolExecutor,
    ctx: _FinalizeContext,
    *,
    precomputed_digests: dict[str, str] | None,
) -> tuple[
    concurrent.futures.Future[dict[str, Any]] | None,
    concurrent.futures.Future[dict[str, Any]] | None,
    Path | None,
]:
    f_verify = (
        None
        if ctx.skip_verify
        else pool.submit(verify_packaged_build, ctx.pkg_root, ctx.repo, ctx.client_config, unreal_pak=ctx.unreal_pak)
    )
    staging_cache_root: Path | None = None
    f_cache: concurrent.futures.Future[dict[str, Any]] | None = None
    if ctx.should_cache:
        cache_base = ctx.project_root / rel.STAGE_CACHE_REL
        staging_cache_root = cache_base.with_name(f"{cache_base.name}.staging-{uuid.uuid4().hex[:8]}")
        f_cache = pool.submit(
            rel._cache_staged_windows,
            ctx.project_root,
            ctx.stage_dir,
            ARTIFACT_PREFIX,
            precomputed_digests=precomputed_digests,
            target_root=staging_cache_root,
        )
    return f_verify, f_cache, staging_cache_root


def _resolve_verification(f_verify: concurrent.futures.Future[dict[str, Any]] | None) -> dict[str, Any]:
    if f_verify is None:
        return {"passed": True, "skipped": True, "errors": []}
    verification = f_verify.result()
    verification["skipped"] = False
    return verification


def _finalize_without_zip_hash_first(ctx: _FinalizeContext) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run verify || digest/cache hashing first, then hardlink-reuse unchanged multi-GB files on Desktop."""
    staging_cache_root: Path | None = None
    staged_ctx: dict[str, Any] | None = None
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f_verify, f_cache, staging_cache_root = _submit_verify_and_cache(pool, ctx, precomputed_digests=None)
            f_digests = None if ctx.should_cache else pool.submit(_hash_dir_files_for_deploy, ctx.pkg_root)
            verification = _resolve_verification(f_verify)
            if not verification["passed"]:
                for fut in (f_cache, f_digests):
                    if fut is not None:
                        with contextlib.suppress(Exception):
                            fut.result()
                raise RuntimeError("Staged build verification failed: " + "; ".join(verification["errors"]))
            precomputed_meta = f_cache.result() if f_cache is not None else None
            fresh_digests = (
                (precomputed_meta.get("fileDigests") if isinstance(precomputed_meta, dict) else None)
                if f_cache is not None
                else (f_digests.result() if f_digests is not None else {})
            ) or {}

        staged_ctx = _stage_desktop_copy(
            ctx.pkg_root,
            ctx.desktop_dir,
            ctx.folder_name,
            ctx.client_config,
            manifest_path=ctx.manifest_path,
            staged_digests=fresh_digests,
        )
        deploy_info = _commit_finalized_build(
            ctx,
            staged_ctx,
            precomputed_digests=fresh_digests if not ctx.should_cache else None,
            precomputed_stage_meta=precomputed_meta,
            staging_cache_root=staging_cache_root,
        )
        return verification, deploy_info
    except Exception:
        _discard_staging_cache_root(staging_cache_root)
        if staged_ctx is not None and staged_ctx["stagingDir"].exists():
            with contextlib.suppress(OSError):
                _safe_rmtree(staged_ctx["stagingDir"])
        raise


def _finalize_without_zip(ctx: _FinalizeContext) -> tuple[dict[str, Any], dict[str, Any]]:
    if _should_hash_before_desktop_stage(ctx):
        return _finalize_without_zip_hash_first(ctx)
    staging_cache_root: Path | None = None
    staged_ctx: dict[str, Any] | None = None
    f_stage: concurrent.futures.Future[dict[str, Any]] | None = None
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            f_verify, f_cache, staging_cache_root = _submit_verify_and_cache(
                pool, ctx, precomputed_digests=ctx.known_digests or None
            )
            f_stage = pool.submit(_stage_desktop_from_ctx, ctx)
            verification = _resolve_verification(f_verify)
            if not verification["passed"]:
                with contextlib.suppress(Exception):
                    bad_ctx = f_stage.result()
                    _safe_rmtree(bad_ctx["stagingDir"])
                if f_cache is not None:
                    with contextlib.suppress(Exception):
                        f_cache.result()
                raise RuntimeError("Staged build verification failed: " + "; ".join(verification["errors"]))
            precomputed_meta = f_cache.result() if f_cache is not None else None
            staged_ctx = f_stage.result()

        deploy_info = _commit_finalized_build(
            ctx,
            staged_ctx,
            precomputed_stage_meta=precomputed_meta,
            staging_cache_root=staging_cache_root,
        )
        return verification, deploy_info
    except Exception:
        _discard_staging_cache_root(staging_cache_root)
        if staged_ctx is None and f_stage is not None:
            with contextlib.suppress(Exception):
                staged_ctx = f_stage.result()
        if staged_ctx is not None and staged_ctx["stagingDir"].exists():
            with contextlib.suppress(OSError):
                _safe_rmtree(staged_ctx["stagingDir"])
        raise


def _finalize_post_build_stage(
    repo: Path,
    project_root: Path,
    stage_dir: Path,
    pkg_root: Path,
    desktop_dir: Path,
    folder_name: str,
    client_config: str,
    commit_sha: str,
    unreal_pak: Path | None,
    build_plan: dict[str, Any],
    prior_receipt: dict[str, Any],
    *,
    build_mode: str,
    cook_nonce: str,
    dirty_game_paths: list[str],
    skip_verify: bool,
    want_zip: bool,
) -> tuple[dict[str, Any], dict[str, Any], str | None, str | None, str | None]:
    """Overlap verification, stage cache hashing, speculative Desktop staging, and optional --zip."""
    ctx = _FinalizeContext(
        repo=repo,
        project_root=project_root,
        stage_dir=stage_dir,
        pkg_root=pkg_root,
        desktop_dir=desktop_dir,
        folder_name=folder_name,
        client_config=client_config,
        commit_sha=commit_sha,
        unreal_pak=unreal_pak,
        build_plan=build_plan,
        prior_receipt=prior_receipt,
        manifest_path=_deploy_manifest_path(stage_dir, desktop_dir / validate_folder_name(folder_name)),
        known_digests=_known_reusable_stage_digests(prior_receipt, build_mode, client_config),
        should_cache=(
            not dirty_game_paths
            and bool(build_plan["cookDigest"] and build_plan["stageDigest"])
            and build_mode != "fast_nonufs_stage_refresh"
        ),
        build_mode=build_mode,
        cook_nonce=cook_nonce,
        dirty_game_paths=dirty_game_paths,
        skip_verify=skip_verify,
    )
    if want_zip:
        return _finalize_with_zip(ctx)
    verification, deploy_info = _finalize_without_zip(ctx)
    return verification, deploy_info, None, None, None


def _sync_snapshot_and_plan_locked(
    repo: Path,
    args: argparse.Namespace,
    ue_info: dict[str, Any],
    mirror_dir: Path | None,
    ddc_dir: Path,
    expected_version: str,
) -> tuple[str, str, list[str], dict[str, Any], float, dict[str, Any], dict[str, Any]]:
    """Run LFS check, capture post-lock version/HEAD/dirty snapshot, sync mirror, and build incremental plan."""
    project_root = mirror_dir if mirror_dir is not None else repo
    lfs_info = ensure_git_lfs_pulled(repo, skip=bool(args.skip_lfs_pull))
    version, _ = validate_version_parity(repo)
    if version != expected_version:
        raise RuntimeError(
            f"Repository version changed while waiting for build lock ({expected_version} -> {version}); retry."
        )
    commit_sha = get_git_head_sha(repo)
    dirty_game_paths = get_dirty_game_paths(repo)
    sync_sec = 0.0
    if mirror_dir is not None:
        sync_started = time.monotonic()
        rel.sync_windows_mirror(repo, mirror_dir, ddc_dir)
        sync_sec = round(time.monotonic() - sync_started, 2)
    else:
        ddc_dir.mkdir(parents=True, exist_ok=True)
    prior_receipt = rel._load_build_receipt(project_root) if project_root.is_dir() else {}
    build_plan = plan_incremental_windows_build(
        repo,
        project_root,
        ue_info["uatPath"],
        commit_sha,
        str(args.config),
        force_build=bool(args.force_build),
        clean_cook=bool(args.clean_cook),
        dirty_game_paths=dirty_game_paths,
        verify_head=True,
    )
    return version, commit_sha, dirty_game_paths, lfs_info, sync_sec, prior_receipt, build_plan


def _run_locked_build_pipeline(
    repo: Path,
    args: argparse.Namespace,
    desktop_dir: Path,
    folder_name: str,
    ue_info: dict[str, Any],
    dirs: dict[str, Path | None],
    log_path: Path,
    expected_version: str,
) -> dict[str, Any]:
    client_config = str(args.config)
    mirror_dir = dirs["mirrorDir"]
    ddc_dir = dirs["ddcDir"]
    stage_dir = dirs["stageDir"]
    assert ddc_dir is not None and stage_dir is not None
    project_root = mirror_dir if mirror_dir is not None else repo
    clean_cook = bool(args.clean_cook)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pre_pool:
        f_preverify = (
            None
            if clean_cook
            else pre_pool.submit(_preverify_stage_cache_background, project_root, client_config, clean_cook)
        )
        f_zen = (
            pre_pool.submit(
                rel.ensure_zen_server_running,
                ue_info["uatPath"],
                ddc_dir,
                project_root=project_root,
                skip_cook=False,
            )
            if clean_cook
            else None
        )
        version, commit_sha, dirty_game_paths, lfs_info, sync_sec, prior_receipt, build_plan = (
            _sync_snapshot_and_plan_locked(repo, args, ue_info, mirror_dir, ddc_dir, expected_version)
        )

        def _resolve_preverified_cache() -> dict[str, list[int]] | None:
            raw = f_preverify.result() if f_preverify is not None else None
            if raw is not None and (
                prior_receipt.get("compressionConfigDigest") != build_plan["compressionConfigDigest"]
                or prior_receipt.get("engineBuildVersionSha256", "") != build_plan["engineBuildVersionSha256"]
            ):
                return None
            return raw

        zen_endpoint = f_zen.result() if f_zen is not None else None
        build_mode, build_sec, cook_nonce = _execute_build_or_refresh(
            repo,
            project_root / f"{ARTIFACT_PREFIX}.uproject",
            ue_info["uatPath"],
            stage_dir,
            commit_sha,
            client_config,
            ddc_dir,
            log_path,
            build_plan,
            force_build=bool(args.force_build),
            clean_cook=clean_cook,
            preverified_cache_getter=_resolve_preverified_cache,
            zen_endpoint=zen_endpoint or None,
        )

    pkg_root = rel.locate_staged_windows_root(stage_dir)
    rel.stage_release_notices(repo, pkg_root)
    verification, deploy_info, zip_path, zip_sha_path, zip_sha256 = _finalize_post_build_stage(
        repo,
        project_root,
        stage_dir,
        pkg_root,
        desktop_dir,
        folder_name,
        client_config,
        commit_sha,
        ue_info["unrealPakPath"],
        build_plan,
        prior_receipt,
        build_mode=build_mode,
        cook_nonce=cook_nonce,
        dirty_game_paths=dirty_game_paths,
        skip_verify=bool(args.skip_verify),
        want_zip=bool(args.zip),
    )
    return {
        "version": version,
        "commitSha": commit_sha,
        "dirtyGamePaths": dirty_game_paths,
        "lfsPreflight": lfs_info,
        "syncDurationSec": sync_sec,
        "buildDurationSec": build_sec,
        "buildMode": build_mode,
        "buildPlan": build_plan,
        "verification": verification,
        "deployment": deploy_info,
        "zipPath": zip_path,
        "zipSha256Path": zip_sha_path,
        "zipSha256": zip_sha256,
    }


def _resolve_build_context_from_env(
    repo: Path,
    version: str,
    client_config: str,
    args: argparse.Namespace,
) -> tuple[dict[str, Any], dict[str, Path | None]]:
    env_local = load_env_local_chain(repo)
    ue_info = resolve_ue_installation(
        repo,
        ue_root_override=args.ue_root,
        uat_override=args.uat,
        env_local=env_local,
    )
    dirs = _resolve_build_dirs_from_args(repo, version, client_config, env_local, args)
    return ue_info, dirs


def run_build(args: argparse.Namespace) -> dict[str, Any]:
    """Build, verify, and atomically deploy a Win64 package to the current device's Desktop."""
    ensure_windows_host()
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        raise FileNotFoundError(f"Repository root not found: {repo}")
    client_config = str(args.config)
    version, _ = validate_version_parity(repo)
    folder_name = validate_folder_name(args.folder_name or default_folder_name(version, client_config))

    desktop_dir = resolve_desktop_dir(args.desktop)
    ue_info, dirs = _resolve_build_context_from_env(repo, version, client_config, args)

    stage_dir = dirs["stageDir"]
    lock_path = dirs["lockPath"]
    assert stage_dir is not None and lock_path is not None

    log_path = Path(args.log_file).expanduser().resolve() if args.log_file else default_log_path(stage_dir)

    with rel.acquire_build_lock(lock_path):
        outcome = _run_locked_build_pipeline(
            repo, args, desktop_dir, folder_name, ue_info, dirs, log_path, version
        )

    deploy_info = outcome["deployment"]
    build_plan = outcome["buildPlan"]
    commit_sha = outcome["commitSha"]
    dirty_game_paths = outcome["dirtyGamePaths"]
    target_dir = Path(deploy_info["targetDir"])
    payload = _common_build_report_fields(
        "build", repo, outcome["version"], commit_sha, dirty_game_paths, client_config, desktop_dir, folder_name, target_dir, dirs
    )
    payload.update(
        {
            "ueRoot": str(ue_info["ueRoot"]),
            "uatPath": str(ue_info["uatPath"]),
            "buildMode": outcome["buildMode"],
            "incrementalPlan": {
                "skipBuild": build_plan["skipBuild"],
                "noCompileEditor": build_plan["noCompileEditor"],
                "skipCook": build_plan["skipCook"],
                "fastNonUfsRefresh": build_plan["fastNonUfsRefresh"],
                "fastBinaryStageRefresh": build_plan["fastBinaryStageRefresh"],
            },
            "lfsPreflight": outcome["lfsPreflight"],
            "syncDurationSec": outcome["syncDurationSec"],
            "buildDurationSec": outcome["buildDurationSec"],
            "deployDurationSec": deploy_info["deployDurationSec"],
            "logPath": str(log_path),
            "zipPath": outcome["zipPath"],
            "zipSha256Path": outcome["zipSha256Path"],
            "zipSha256": outcome["zipSha256"],
            "verification": outcome["verification"],
            "deployment": deploy_info,
        }
    )
    return payload


def run_verify(args: argparse.Namespace) -> dict[str, Any]:
    """Verify an existing packaged Windows build folder (defaulting to current Desktop build)."""
    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        raise FileNotFoundError(f"Repository root not found: {repo}")
    client_config = str(args.config)

    if args.target:
        target_dir = Path(args.target).expanduser().resolve()
    else:
        version = rel.read_version_file(repo)
        target_dir = resolve_desktop_dir() / default_folder_name(version, client_config)

    unreal_pak: Path | None = None
    with contextlib.suppress(FileNotFoundError):
        ue_info = resolve_ue_installation(
            repo,
            ue_root_override=args.ue_root,
            uat_override=args.uat,
        )
        unreal_pak = ue_info["unrealPakPath"]

    report = verify_packaged_build(target_dir, repo, client_config, unreal_pak=unreal_pak)
    return {
        "command": "verify",
        "hostname": get_device_hostname(),
        "repoRoot": str(repo),
        "launcherExe": str(target_dir / f"{ARTIFACT_PREFIX}.exe"),
        "gameBinary": str(target_dir / expected_game_binary_rel(client_config)),
        "unrealPakPath": str(unreal_pak) if unreal_pak is not None else None,
        **report,
    }


# ---------------------------------------------------------------------------
# Human-readable text output & CLI argument parser
# ---------------------------------------------------------------------------


def format_text_report(payload: dict[str, Any]) -> str:
    """Format a plan, build, or verify result dict as concise human-readable text."""
    cmd = payload.get("command", "")
    lines: list[str] = []
    if cmd == "plan":
        inc = payload.get("incrementalPlan") or {}
        lines.extend(
            [
                f"Windows Build Plan ({'READY' if payload.get('ready') else 'NOT READY'})",
                f"  Hostname:        {payload.get('hostname')}",
                f"  Repo:            {payload.get('repoRoot')}",
                f"  Version:         {payload.get('version')} (DefaultGame.ini={payload.get('defaultGameIniVersion')})",
                f"  Commit:          {payload.get('commitSha')}",
                f"  Game paths:      {'DIRTY (' + ', '.join(payload.get('dirtyGamePaths', [])) + ')' if payload.get('gamePathsDirty') else 'clean'}",
                f"  Config:          {payload.get('clientConfig')}",
                f"  Desktop target:  {payload.get('targetDir')}",
                f"  Launcher exe:    {payload.get('launcherExe')}",
                f"  UE root:         {payload.get('ueRoot') or '(not found)'} ({payload.get('ueSource') or 'none'})",
                f"  Mirror dir:      {payload.get('mirrorDir') or '(disabled)'}",
                f"  DDC dir:         {payload.get('ddcDir')}",
                f"  Stage dir:       {payload.get('stageDir')}",
                f"  Incremental:     skipBuild={inc.get('skipBuild')} noCompileEditor={inc.get('noCompileEditor')} "
                f"skipCook={inc.get('skipCook')} fastNonUfsRefresh={inc.get('fastNonUfsRefresh')}",
            ]
        )
        missing = payload.get("missingPrerequisites") or []
        if missing:
            lines.append("  Missing prerequisites:")
            for item in missing:
                lines.append(f"    - {item}")
        return "\n".join(lines)

    if cmd == "build":
        verif = payload.get("verification") or {}
        verif_label = "SKIPPED" if verif.get("skipped") else ("PASS" if verif.get("passed") else "FAIL")
        lines.extend(
            [
                f"Windows Build Complete ({payload.get('clientConfig')} v{payload.get('version')})",
                f"  Hostname:        {payload.get('hostname')}",
                f"  Commit:          {payload.get('commitSha')}",
                f"  Desktop target:  {payload.get('targetDir')}",
                f"  Launcher exe:    {payload.get('launcherExe')}",
                f"  Game binary:     {payload.get('gameBinary')}",
                f"  Build mode:      {payload.get('buildMode')}",
                f"  Timing (sec):    sync={payload.get('syncDurationSec')} build={payload.get('buildDurationSec')} "
                f"deploy={payload.get('deployDurationSec')}",
                f"  Verification:    {verif_label}",
                f"  Log file:        {payload.get('logPath')}",
            ]
        )
        if payload.get("zipPath"):
            lines.append(f"  ZIP archive:     {payload.get('zipPath')} (SHA-256: {payload.get('zipSha256')})")
        return "\n".join(lines)

    lines.extend(
        [
            f"Windows Build Verification ({'PASS' if payload.get('passed') else 'FAIL'})",
            f"  Hostname:        {payload.get('hostname')}",
            f"  Target folder:   {payload.get('targetDir')}",
            f"  Config:          {payload.get('clientConfig')}",
            f"  Files / Bytes:   {payload.get('fileCount')} / {payload.get('totalBytes')}",
            f"  PDB count:       {payload.get('pdbCount')}",
            f"  Notices:         {'PASS' if payload.get('noticesPassed') else 'FAIL'}",
            f"  Crossings JSONs: {payload.get('crossingsJsonCount')}",
        ]
    )
    for err in payload.get("errors") or []:
        lines.append(f"  ERROR: {err}")
    return "\n".join(lines)


def _add_common_plan_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repo", default=".", help="Path to the repository checkout (default: current directory).")
    parser.add_argument(
        "--config",
        choices=VALID_CONFIGS,
        default="Shipping",
        help="Unreal client build configuration (default: Shipping).",
    )
    parser.add_argument("--desktop", default=None, help="Explicit Desktop output directory override.")
    parser.add_argument("--folder-name", default=None, help="Override target folder name on Desktop.")
    parser.add_argument("--ue-root", default=None, help="Explicit Unreal Engine root directory.")
    parser.add_argument("--uat", default=None, help="Explicit path to RunUAT.bat.")
    parser.add_argument("--mirror-dir", default=None, help="Override NTFS warm mirror directory.")
    parser.add_argument("--ddc-dir", default=None, help="Override Unreal Derived Data Cache directory.")
    parser.add_argument("--stage-dir", default=None, help="Override UAT staging directory.")
    parser.add_argument("--no-mirror", action="store_true", help="Build directly from the repo checkout without mirroring.")
    parser.add_argument("--force-build", action="store_true", help="Ignore cached C++ binary digests and force -build.")
    parser.add_argument("--clean-cook", action="store_true", help="Disable -skipcook/-iterate and run a clean cook.")
    parser.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for windows_build.py."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="Read-only preflight resolving device paths, UE install, and cache plan.")
    _add_common_plan_flags(p_plan)

    p_build = sub.add_parser("build", help="Build, verify, and atomically deploy the Win64 package to Desktop.")
    _add_common_plan_flags(p_build)
    p_build.add_argument("--zip", action="store_true", help="Also write <folder>.zip and .sha256 on Desktop.")
    p_build.add_argument("--skip-lfs-pull", action="store_true", help="Skip Git LFS pointer check/pull preflight.")
    p_build.add_argument("--skip-verify", action="store_true", help="Skip post-stage verification before deploying.")
    p_build.add_argument("--log-file", default=None, help="Override persistent UAT build log file path.")

    p_verify = sub.add_parser("verify", help="Verify an existing packaged Windows build folder.")
    p_verify.add_argument("--repo", default=".", help="Path to the repository checkout (default: current directory).")
    p_verify.add_argument(
        "--target",
        default=None,
        help="Path to the packaged Windows build folder (default: current device Desktop build).",
    )
    p_verify.add_argument(
        "--config",
        choices=VALID_CONFIGS,
        default="Shipping",
        help="Expected client build configuration (default: Shipping).",
    )
    p_verify.add_argument("--ue-root", default=None, help="Explicit Unreal Engine root directory.")
    p_verify.add_argument("--uat", default=None, help="Explicit path to RunUAT.bat.")
    p_verify.add_argument(
        "--format",
        choices=("json", "text"),
        default="json",
        help="Output format (default: json).",
    )

    return parser


def _emit_output(payload: dict[str, Any], fmt: str) -> None:
    if fmt == "text":
        print(format_text_report(payload))
    else:
        print(json.dumps(payload, indent=2))


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning process exit status."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            payload = run_plan(args)
            _emit_output(payload, args.format)
            return 0
        if args.command == "build":
            payload = run_build(args)
            _emit_output(payload, args.format)
            return 0
        if args.command == "verify":
            payload = run_verify(args)
            _emit_output(payload, args.format)
            return 0 if payload.get("passed") else 1
        raise ValueError(f"Unknown command: {args.command!r}")
    except (ValueError, FileNotFoundError, RuntimeError, TimeoutError, OSError) as exc:
        print(f"windows-build {args.command} failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
