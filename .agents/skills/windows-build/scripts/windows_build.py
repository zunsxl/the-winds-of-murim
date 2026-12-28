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
from pathlib import Path
from typing import Any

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
    _add(rel.find_main_worktree_root(repo))
    for wt in list_git_worktree_roots(repo):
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
) -> tuple[str, str]:
    """Compute cook/stage input digests when game build paths are clean (ignoring docs/skills/tests edits)."""
    if not state_mod.is_valid_sha(commit_sha):
        return "", ""
    try:
        head_sha = get_git_head_sha(repo)
        if head_sha.lower() != commit_sha.lower():
            return "", ""
        dirty = dirty_game_paths if dirty_game_paths is not None else get_dirty_game_paths(repo)
        if dirty:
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

    cook_entries: list[str] = []
    stage_entries: list[str] = []
    for line in listed:
        if not line:
            continue
        parts = line.split("\t", 1)
        rel_path = parts[1] if len(parts) == 2 else ""
        if rel_path.startswith("Build/"):
            if not rel_path.startswith("Build/Notices/"):
                stage_entries.append(line)
            if rel_path.startswith("Build/Windows/PipelineCaches/"):
                cook_entries.append(line)
            continue
        if rel_path.startswith("Content/Data/"):
            continue
        cook_entries.append(line)
    cook_digest = hashlib.sha256("\n".join(cook_entries).encode("utf-8")).hexdigest() if cook_entries else ""
    stage_payload = "\n".join(stage_entries) if stage_entries else "empty-stage-build-inputs"
    stage_digest = hashlib.sha256(stage_payload.encode("utf-8")).hexdigest()
    return cook_digest, stage_digest


def _stage_cache_stat_matches(cache_root: Path, stage_meta: Any) -> bool:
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
) -> dict[str, str]:
    has_root = project_root.is_dir()
    cook_digest, stage_digest = compute_game_cook_and_stage_digests(repo, commit_sha, dirty_game_paths)
    return {
        "sourceDigest": rel._compute_source_build_digest(repo, uat_path) if uat_path is not None else "",
        "editorModulesDigest": rel._compute_editor_modules_digest(project_root) if has_root else "",
        "targetBinaryDigest": (
            rel._compute_target_binary_digest(project_root, ARTIFACT_PREFIX, client_config) if has_root else ""
        ),
        "cookDigest": cook_digest,
        "stageDigest": stage_digest,
        "compressionConfigDigest": rel._compute_compression_config_digest(repo),
        "engineBuildVersionSha256": rel._read_engine_build_version_sha(uat_path) if uat_path is not None else "",
        "cookOutputProvenance": rel._compute_cook_output_provenance(project_root, ARTIFACT_PREFIX) if has_root else "",
        "stampNonce": rel._read_cook_stamp_nonce(project_root) if has_root else "",
    }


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
    source_ok = all(
        (
            bool(digests["sourceDigest"]),
            same_platform,
            receipt.get("sourceDigest") == digests["sourceDigest"],
        )
    )
    no_compile_editor = all(
        (
            not force_build,
            source_ok,
            bool(digests["editorModulesDigest"]),
            receipt.get("editorModulesDigest") == digests["editorModulesDigest"],
        )
    )
    skip_build = all(
        (
            no_compile_editor,
            same_target,
            bool(digests["targetBinaryDigest"]),
            receipt.get("targetBinaryDigest") == digests["targetBinaryDigest"],
        )
    )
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
    skip_cook = all((not clean_cook, no_compile_editor, cook_ok, provenance_ok))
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
    fast_nonufs = all(
        (
            skip_build,
            skip_cook,
            not force_build,
            not clean_cook,
            bool(expected_sig),
            receipt.get("stageCacheSignature") == expected_sig,
        )
    ) and _stage_cache_stat_matches(project_root / rel.STAGE_CACHE_REL, receipt.get("stageCacheMeta"))
    return {
        "expectedStageSignature": expected_sig,
        "noCompileEditor": no_compile_editor,
        "skipBuild": skip_build,
        "skipCook": skip_cook,
        "fastNonUfsRefresh": fast_nonufs,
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
) -> dict[str, Any]:
    """Compute incremental build/cook/stage reuse plan using game-path-scoped dirty checks."""
    receipt = rel._load_build_receipt(project_root) if project_root.is_dir() else {}
    digests = _collect_incremental_digests(
        repo, project_root, uat_path, commit_sha, client_config, dirty_game_paths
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
        "editorModulesDigest": digests["editorModulesDigest"],
        "targetBinaryDigest": digests["targetBinaryDigest"],
        "cookDigest": digests["cookDigest"],
        "stageDigest": digests["stageDigest"],
        "compressionConfigDigest": digests["compressionConfigDigest"],
        "engineBuildVersionSha256": digests["engineBuildVersionSha256"],
        "cookOutputProvenance": digests["cookOutputProvenance"],
        "cookStampNonce": digests["stampNonce"] if flags["skipCook"] else "",
        "hasWarmReceipt": bool(receipt),
        **flags,
    }


def ensure_git_lfs_pulled(repo: Path, *, skip: bool = False) -> dict[str, Any]:
    """Check game-path Git LFS pointers and pull any unmaterialized objects."""
    if skip:
        return {"skipped": True, "lfsAvailable": None, "pointerCount": 0, "pulled": False}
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
        return {"skipped": False, "lfsAvailable": False, "pointerCount": 0, "pulled": False}
    listed = rel.run_cmd(
        ["git", "-C", str(repo), "lfs", "ls-files", "-I", rel.LFS_BUILD_INCLUDE],
        timeout=120,
    ).stdout.splitlines()
    pointer_count = sum(1 for line in listed if " - " in line[:16])
    if pointer_count > 0:
        rel.run_cmd(
            ["git", "-C", str(repo), "lfs", "pull", "-I", rel.LFS_BUILD_INCLUDE],
            timeout=rel.MIRROR_TIMEOUT_SEC,
        )
        return {"skipped": False, "lfsAvailable": True, "pointerCount": pointer_count, "pulled": True}
    return {"skipped": False, "lfsAvailable": True, "pointerCount": 0, "pulled": False}


# ---------------------------------------------------------------------------
# UAT build execution with persistent streaming log
# ---------------------------------------------------------------------------


def default_log_path(stage_dir: Path) -> Path:
    """Return a timestamped persistent build log path beside the staging directory."""
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    return stage_dir.parent / "logs" / f"windows-build-{stamp}.log"


def _prepare_ddc_env(ddc_dir: Path | None) -> dict[str, str]:
    run_env = dict(os.environ)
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
    skip_build: bool = False,
    no_compile_editor: bool = False,
    skip_cook: bool = False,
    iterate_cook: bool = True,
    clean_cook: bool = False,
    cook_process_count: int | None = None,
    reference_container: Path | None = None,
) -> float:
    """Invoke RunUAT directly (no cmd.exe /c wrapper), streaming output to a persistent log file."""
    uba_endpoint = "" if skip_build else rel.ensure_uba_cache_service(uat_path, ddc_dir)
    uat_args = rel._build_uat_args(
        project_file,
        stage_dir,
        platform,
        client_config,
        ddc_dir=ddc_dir,
        uba_cache_endpoint=uba_endpoint,
        skip_build=skip_build,
        no_compile_editor=no_compile_editor,
        skip_cook=skip_cook,
        iterate_cook=iterate_cook,
        clean_cook=clean_cook,
        cook_process_count=cook_process_count,
        reference_container=reference_container,
    )
    cmd = [str(uat_path), *uat_args]
    run_env = _prepare_ddc_env(ddc_dir)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    attempts = max(0, int(max_retries)) + 1
    started = time.monotonic()
    for attempt in range(attempts):
        if stage_dir.exists():
            _safe_rmtree(stage_dir)
        stage_dir.mkdir(parents=True, exist_ok=True)
        mode = "w" if attempt == 0 else "a"
        with log_path.open(mode, encoding="utf-8", errors="replace") as log_handle:
            log_handle.write(f"=== windows-build UAT attempt {attempt + 1}/{attempts} ({state_mod.utc_now_iso()}) ===\n")
            log_handle.write(f"Command: {' '.join(cmd)}\n\n")
            log_handle.flush()
            proc = subprocess.run(
                cmd,
                env=run_env,
                stdin=subprocess.DEVNULL,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                check=False,
                timeout=rel.BUILD_TIMEOUT_SEC,
            )
        if proc.returncode == 0:
            return round(time.monotonic() - started, 2)
        log_text = log_path.read_text(encoding="utf-8", errors="replace")
        if attempt < attempts - 1 and rel.is_transient_ubt_lock_error(log_text):
            delay = max(0.0, float(retry_delay_sec)) * (attempt + 1)
            if delay > 0.0:
                time.sleep(delay)
            continue
        tail = log_text[-1500:].strip()
        raise rel.CommandError(
            f"RunUAT failed (exit {proc.returncode}); full log saved at {log_path}\n{tail}",
            full_output=log_text,
            returncode=proc.returncode,
        )
    raise RuntimeError("Unreachable: UAT retry loop terminated unexpectedly.")


# ---------------------------------------------------------------------------
# Post-build verification suite
# ---------------------------------------------------------------------------


def _dir_tree_stats(root: Path) -> tuple[int, int, int]:
    """Return (file_count, total_bytes, pdb_count) under root."""
    file_count = 0
    total_bytes = 0
    pdb_count = 0
    for item in root.rglob("*"):
        if not item.is_file():
            continue
        file_count += 1
        total_bytes += item.stat().st_size
        if item.suffix.lower() == ".pdb":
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
    with tempfile.TemporaryDirectory(prefix="twom-pak-") as tmp_dir:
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
    """Run all post-build integrity, notice, data parity, and IoStore checks on a packaged build."""
    errors: list[str] = []
    if not package_root.is_dir():
        errors.append(f"Packaged build folder not found: {package_root}")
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
            "errors": errors,
        }

    file_count, total_bytes, pdb_count = _dir_tree_stats(package_root)
    _verify_required_files(package_root, client_config, errors)
    if client_config == "Shipping" and pdb_count > 0:
        first_pdb = next(
            p.relative_to(package_root).as_posix()
            for p in sorted(package_root.rglob("*"))
            if p.is_file() and p.suffix.lower() == ".pdb"
        )
        errors.append(f"Shipping build contains {pdb_count} .pdb file(s): {first_pdb}")
    notices_passed = _verify_notices(package_root, errors)
    crossings_count = _verify_crossings_data(repo, package_root, errors)
    container_info = _verify_container_contents(package_root, unreal_pak, errors)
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
# Atomic Desktop deployment
# ---------------------------------------------------------------------------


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


def deploy_to_desktop(
    staged_root: Path,
    desktop_dir: Path,
    folder_name: str,
    client_config: str,
) -> dict[str, Any]:
    """Copy verified staged build to a hidden Desktop sibling and atomically swap into place."""
    validated = validate_folder_name(folder_name)
    started = time.monotonic()
    src_files, src_bytes, _ = _dir_tree_stats(staged_root)
    if src_files == 0:
        raise RuntimeError(f"Staged build directory is empty: {staged_root}")

    desktop_dir.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex[:8]
    target_dir = desktop_dir / validated
    staging_dir = desktop_dir / f".{validated}.staging-{token}"
    backup_dir = desktop_dir / f".{validated}.old-{token}"

    try:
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

    result: dict[str, Any] = {
        "targetDir": str(target_dir),
        "fileCount": dst_files,
        "totalBytes": dst_bytes,
        "replacedExisting": moved_existing,
        "deployDurationSec": round(time.monotonic() - started, 2),
    }
    if stale_backup:
        result["staleBackupDir"] = stale_backup
    return result


# ---------------------------------------------------------------------------
# Build orchestration helpers
# ---------------------------------------------------------------------------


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
) -> tuple[str, float, str]:
    """Run either fast NonUFS stage refresh or UAT BuildCookRun. Returns (mode, seconds, cook_nonce)."""
    project_root = project_file.parent
    receipt = rel._load_build_receipt(project_root)
    rel_cfg = {
        "platform": DEFAULT_PLATFORM,
        "clientConfig": client_config,
        "artifactPrefix": ARTIFACT_PREFIX,
    }
    verified_cache = (
        None
        if clean_cook
        else rel._verified_stage_cache_for_reuse(project_root, receipt, rel_cfg, build_plan)
    )
    if build_plan["skipBuild"] and build_plan["skipCook"] and not force_build and not clean_cook:
        fast_sec = (
            rel._try_fast_nonufs_stage_refresh(
                project_root,
                stage_dir,
                ARTIFACT_PREFIX,
                receipt,
                build_plan["expectedStageSignature"],
                verified_cache,
            )
            if verified_cache is not None
            else None
        )
        if fast_sec is not None:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text(
                f"=== windows-build fast NonUFS stage refresh ({state_mod.utc_now_iso()}) ===\n"
                f"Commit: {commit_sha}\nDuration: {fast_sec}s\n",
                encoding="utf-8",
                newline="\n",
            )
            return "fast_nonufs_stage_refresh", fast_sec, build_plan["cookStampNonce"]

    uat_kwargs = rel._build_incremental_uat_kwargs(
        project_root, rel_cfg, build_plan, verified_cache, clean_cook=clean_cook
    )
    # Invalidate prior receipt before invoking UAT so failed or dirty builds never leave a stale receipt.
    (project_root / rel.RELEASE_RECEIPT_REL).unlink(missing_ok=True)
    if not build_plan["skipCook"]:
        (project_root / rel.COOK_STAMP_REL).unlink(missing_ok=True)

    build_sec = run_uat_logged(
        uat_path,
        project_file,
        stage_dir,
        DEFAULT_PLATFORM,
        client_config,
        ddc_dir,
        log_path,
        **uat_kwargs,
    )
    nonce = build_plan["cookStampNonce"] if (build_plan["skipCook"] and build_plan["cookStampNonce"]) else uuid.uuid4().hex
    return "uat", build_sec, nonce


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
) -> None:
    """Persist cook stamp, stage cache, and build receipt only for clean game-path builds."""
    if dirty_game_paths or not (build_plan["cookDigest"] and build_plan["stageDigest"]):
        return
    if build_mode == "fast_nonufs_stage_refresh":
        receipt = rel._load_build_receipt(project_root)
        rel._save_build_receipt(
            project_root,
            commit_sha,
            ARTIFACT_PREFIX,
            DEFAULT_PLATFORM,
            client_config,
            build_plan,
            cook_stamp_nonce=cook_nonce,
            stage_cache_meta=receipt.get("stageCacheMeta") or {},
            recompute_outputs=False,
        )
        return
    if not (build_plan["skipCook"] and build_plan["cookStampNonce"]):
        rel._write_cook_stamp_nonce(project_root, cook_nonce)
    stage_cache_meta = rel._cache_staged_windows(project_root, stage_dir, ARTIFACT_PREFIX)
    rel._save_build_receipt(
        project_root,
        commit_sha,
        ARTIFACT_PREFIX,
        DEFAULT_PLATFORM,
        client_config,
        build_plan,
        cook_stamp_nonce=cook_nonce,
        stage_cache_meta=stage_cache_meta,
    )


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
    env_local = load_env_local_chain(repo)
    dirs = _resolve_build_dirs_from_args(repo, version, client_config, env_local, args)
    commit_sha = get_git_head_sha(repo)
    dirty_game_paths = get_dirty_game_paths(repo)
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
) -> tuple[str, str, str]:
    zip_path = desktop_dir / f"{folder_name}.zip"
    sha_path = desktop_dir / f"{folder_name}.zip.sha256"
    sha256_hex = rel.create_release_zip(
        pkg_root,
        zip_path,
        folder_name,
        verify_fn=lambda cand: rel.verify_packaged_zip(cand, folder_name, ARTIFACT_PREFIX, client_config),
    )
    state_mod.atomic_write_text(sha_path, f"{sha256_hex}  {zip_path.name}\n")
    return str(zip_path), str(sha_path), sha256_hex


def _run_locked_build_pipeline(
    repo: Path,
    args: argparse.Namespace,
    desktop_dir: Path,
    folder_name: str,
    ue_info: dict[str, Any],
    dirs: dict[str, Path | None],
    log_path: Path,
    commit_sha: str,
    dirty_game_paths: list[str],
) -> dict[str, Any]:
    client_config = str(args.config)
    mirror_dir = dirs["mirrorDir"]
    ddc_dir = dirs["ddcDir"]
    stage_dir = dirs["stageDir"]
    assert ddc_dir is not None and stage_dir is not None

    lfs_info = ensure_git_lfs_pulled(repo, skip=bool(args.skip_lfs_pull))
    sync_sec = 0.0
    if mirror_dir is not None:
        sync_started = time.monotonic()
        rel.sync_windows_mirror(repo, mirror_dir, ddc_dir)
        sync_sec = round(time.monotonic() - sync_started, 2)
        project_root = mirror_dir
    else:
        ddc_dir.mkdir(parents=True, exist_ok=True)
        project_root = repo

    build_plan = plan_incremental_windows_build(
        repo,
        project_root,
        ue_info["uatPath"],
        commit_sha,
        client_config,
        force_build=bool(args.force_build),
        clean_cook=bool(args.clean_cook),
        dirty_game_paths=dirty_game_paths,
    )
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
        clean_cook=bool(args.clean_cook),
    )

    pkg_root = rel.locate_staged_windows_root(stage_dir)
    rel.stage_release_notices(repo, pkg_root)
    if args.skip_verify:
        verification: dict[str, Any] = {"passed": True, "skipped": True, "errors": []}
    else:
        verification = verify_packaged_build(pkg_root, repo, client_config, unreal_pak=ue_info["unrealPakPath"])
        verification["skipped"] = False
        if not verification["passed"]:
            raise RuntimeError("Staged build verification failed: " + "; ".join(verification["errors"]))

    _persist_clean_build_cache(
        project_root,
        stage_dir,
        commit_sha,
        client_config,
        build_plan,
        build_mode=build_mode,
        cook_nonce=cook_nonce,
        dirty_game_paths=dirty_game_paths,
    )
    deploy_info = deploy_to_desktop(pkg_root, desktop_dir, folder_name, client_config)
    zip_path = zip_sha_path = zip_sha256 = None
    if args.zip:
        zip_path, zip_sha_path, zip_sha256 = _create_desktop_zip(pkg_root, desktop_dir, folder_name, client_config)

    return {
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
    env_local = load_env_local_chain(repo)
    ue_info = resolve_ue_installation(
        repo,
        ue_root_override=args.ue_root,
        uat_override=args.uat,
        env_local=env_local,
    )
    dirs = _resolve_build_dirs_from_args(repo, version, client_config, env_local, args)
    stage_dir = dirs["stageDir"]
    lock_path = dirs["lockPath"]
    assert stage_dir is not None and lock_path is not None

    log_path = Path(args.log_file).expanduser().resolve() if args.log_file else default_log_path(stage_dir)
    commit_sha = get_git_head_sha(repo)
    dirty_game_paths = get_dirty_game_paths(repo)

    with rel.acquire_build_lock(lock_path):
        outcome = _run_locked_build_pipeline(
            repo, args, desktop_dir, folder_name, ue_info, dirs, log_path, commit_sha, dirty_game_paths
        )

    deploy_info = outcome["deployment"]
    build_plan = outcome["buildPlan"]
    target_dir = Path(deploy_info["targetDir"])
    payload = _common_build_report_fields(
        "build", repo, version, commit_sha, dirty_game_paths, client_config, desktop_dir, folder_name, target_dir, dirs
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
