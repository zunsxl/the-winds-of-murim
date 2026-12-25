"""Deterministic UE5 Configuration, Module & Release Notice Integrity Gate (CF-1 .. CF-4)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from .common import GateReport
from .scan_context import (
    ctx_changed_files as _ctx_changed_files,
    ctx_deleted_files as _ctx_deleted_files,
    ctx_is_git_repo as _ctx_is_git_repo,
    ctx_load_waivers as _ctx_load_waivers,
    ctx_read_bytes as _ctx_read_bytes,
    ctx_read_text as _ctx_read_text,
    ctx_rev_parse as _ctx_rev_parse,
)

SEMVER_RE = re.compile(
    r"^(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)

INI_SECTION_RE = re.compile(r"^\[([^\r\n\[\]]+)\]$")

INI_CHANNEL_RE = re.compile(
    r'^\+DefaultChannelResponses\s*=\s*\(.*?\bChannel\s*=\s*ECC_GameTraceChannel(\d+)\b.*?\bName\s*=\s*"([^"]+)"'
)
INI_CHANNEL_REV_RE = re.compile(
    r'^\+DefaultChannelResponses\s*=\s*\(.*?\bName\s*=\s*"([^"]+)".*?\bChannel\s*=\s*ECC_GameTraceChannel(\d+)\b'
)
INI_PROFILE_RE = re.compile(r'^\+Profiles\s*=\s*\(.*?\bName\s*=\s*"([^"]+)"')

HDR_CHANNEL_RE = re.compile(
    r"\bconstexpr\s+ECollisionChannel\s+ECC_([A-Za-z_]\w*)\s*=\s*ECC_GameTraceChannel(\d+)\s*;"
)
HDR_PROFILE_NS_RE = re.compile(r"\bnamespace\s+MurimCollisionProfiles\b")
HDR_PROFILE_CONST_RE = re.compile(
    r'\b(?:(?:inline|static)\s+)*constexpr\s+const\s+TCHAR\s*\*(?:\s*const)?\s*([A-Za-z_]\w*)\s*=\s*TEXT\s*\(\s*"([^"]+)"\s*\)\s*;'
)

OFL_1_1_REQUIRED_MARKERS: Tuple[str, ...] = (
    "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007",
    "PREAMBLE",
    "PERMISSION & CONDITIONS",
    "Neither the Font Software nor any of its individual components",
    "TERMINATION",
    'THE FONT SOFTWARE IS PROVIDED "AS IS"',
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _rel_posix(fp: Path, repo: Path) -> str:
    try:
        return fp.relative_to(repo).as_posix()
    except ValueError:
        return fp.as_posix()


def _strip_cpp_comments_keep_strings(source: str) -> str:
    """Strip C++ `//` and `/* */` comments while preserving string literals and line numbers."""
    out: List[str] = []
    i = 0
    n = len(source)

    def blank(seg: str) -> None:
        out.append("".join("\n" if c == "\n" else " " for c in seg))

    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if ch == '"':
            j = i + 1
            while j < n and source[j] != '"' and source[j] != "\n":
                j += 2 if source[j] == "\\" else 1
            j = min(n, j + 1)
            out.append(source[i:j])
            i = j
            continue
        if ch == "'":
            j = i + 1
            while j < n and source[j] != "'" and source[j] != "\n":
                j += 2 if source[j] == "\\" else 1
            j = min(n, j + 1)
            out.append(source[i:j])
            i = j
            continue
        if ch == "/" and nxt == "/":
            j = source.find("\n", i)
            j = n if j == -1 else j
            blank(source[i:j])
            i = j
            continue
        if ch == "/" and nxt == "*":
            j = source.find("*/", i + 2)
            j = n if j == -1 else j + 2
            blank(source[i:j])
            i = j
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _parse_ini_sections(text: str) -> Dict[str, List[Tuple[int, str]]]:
    """Parse UE5 INI file into `{section_name: [(line_no, stripped_line), ...]}`."""
    sections: Dict[str, List[Tuple[int, str]]] = {}
    current = ""
    for ln, raw_line in enumerate(text.splitlines(), start=1):
        s = raw_line.strip()
        if not s or s.startswith(";"):
            continue
        m = INI_SECTION_RE.match(s)
        if m:
            current = m.group(1).strip()
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append((ln, s))
    return sections


def _collect_scoped_rels(
    repo: Path,
    base: Optional[str],
    head: Optional[str],
    paths: Optional[Sequence[str]],
    ctx: object,
    report: GateReport,
) -> Tuple[Optional[List[str]], bool]:
    """Return (scoped_rels_or_None_for_full_repo, blocked)."""
    if base or head:
        if not (base and head):
            report.add_blocked("Both --base and --head are required for git diff mode.")
            return None, True
        if base.startswith("-") or head.startswith("-"):
            report.add_blocked(f"Invalid git revision(s) starting with '-': base={base}, head={head}")
            return None, True
        if not _ctx_is_git_repo(repo, ctx):
            report.add_blocked(f"Not a git repository: {repo}")
            return None, True
        if not _ctx_rev_parse(repo, base, ctx) or not _ctx_rev_parse(repo, head, ctx):
            report.add_blocked(f"Invalid git revision(s): base={base}, head={head}")
            return None, True
        changed = _ctx_changed_files(repo, base, head, ctx)
        if changed is None:
            report.add_blocked(f"Failed to compute git diff {base}...{head}")
            return None, True
        deleted = _ctx_deleted_files(repo, base, head, ctx)
        touched = (*changed, *deleted)
        return sorted({c.replace("\\", "/") for c in touched if c.strip()}), False

    if paths:
        rels: Set[str] = set()
        for raw in paths:
            # Collapse leading double-slashes (e.g. "//.agents/x") to avoid Windows UNC network lookups.
            cleaned_raw = raw
            if cleaned_raw.startswith(("//", "\\\\")):
                cleaned_raw = cleaned_raw.lstrip("/\\")
            p = Path(cleaned_raw)
            full = p if p.is_absolute() else (repo / p)
            try:
                is_file = full.is_file()
                is_dir = False if is_file else full.is_dir()
            except OSError:
                is_file = False
                is_dir = False
            if is_file:
                rels.add(_rel_posix(full, repo))
            elif is_dir:
                for dirpath, dirnames, filenames in os.walk(full):
                    dirnames[:] = sorted(d for d in dirnames if d != ".git")
                    for fn in sorted(filenames):
                        rels.add(_rel_posix(Path(dirpath) / fn, repo))
            else:
                rel_raw = cleaned_raw.replace("\\", "/")
                while rel_raw.startswith("./"):
                    rel_raw = rel_raw[2:]
                rels.add(rel_raw.lstrip("/"))
        return sorted(rels), False

    return None, False


# ---------------------------------------------------------------------------
# CF-1: VERSION <-> Config/DefaultGame.ini ProjectVersion SemVer parity
# ---------------------------------------------------------------------------

def _check_cf1_version_parity(repo: Path, ctx: object, report: GateReport) -> None:
    version_path = repo / "VERSION"
    game_ini_path = repo / "Config" / "DefaultGame.ini"
    hits = 0

    ver_str = ""
    if not version_path.is_file():
        hits += 1
        report.add_finding(
            "CF-1",
            "HIGH",
            "VERSION",
            "Missing required `VERSION` file at repository root.",
            "Create `VERSION` containing a valid SemVer string matching `Config/DefaultGame.ini` `ProjectVersion`.",
        )
    else:
        ver_str = _ctx_read_text(version_path, ctx).strip()
        if not SEMVER_RE.match(ver_str):
            hits += 1
            report.add_finding(
                "CF-1",
                "HIGH",
                "VERSION:1",
                f"`VERSION` value `{ver_str}` is not valid SemVer (`MAJOR.MINOR.PATCH`).",
                "Update `VERSION` to a valid SemVer string (e.g., `0.2.20`).",
            )

    proj_ver = ""
    proj_ver_line = 1
    if not game_ini_path.is_file():
        hits += 1
        report.add_finding(
            "CF-1",
            "HIGH",
            "Config/DefaultGame.ini",
            "Missing required `Config/DefaultGame.ini`.",
            "Restore `Config/DefaultGame.ini` with `[/Script/EngineSettings.GeneralProjectSettings]` `ProjectVersion`.",
        )
    else:
        sections = _parse_ini_sections(_ctx_read_text(game_ini_path, ctx))
        gen_lines = sections.get("/Script/EngineSettings.GeneralProjectSettings", [])
        for ln, line in gen_lines:
            if line.startswith("ProjectVersion="):
                proj_ver = line.split("=", 1)[1].strip()
                proj_ver_line = ln
                break
        if not proj_ver:
            hits += 1
            report.add_finding(
                "CF-1",
                "HIGH",
                "Config/DefaultGame.ini",
                "Missing `ProjectVersion=` under `[/Script/EngineSettings.GeneralProjectSettings]`.",
                "Set `ProjectVersion=<VERSION>` under `[/Script/EngineSettings.GeneralProjectSettings]`.",
            )
        elif not SEMVER_RE.match(proj_ver):
            hits += 1
            report.add_finding(
                "CF-1",
                "HIGH",
                f"Config/DefaultGame.ini:{proj_ver_line}",
                f"`ProjectVersion={proj_ver}` is not valid SemVer (`MAJOR.MINOR.PATCH`).",
                "Set `ProjectVersion` to a valid SemVer string matching `VERSION`.",
            )

    if ver_str and proj_ver and SEMVER_RE.match(ver_str) and SEMVER_RE.match(proj_ver) and ver_str != proj_ver:
        hits += 1
        report.add_finding(
            "CF-1",
            "HIGH",
            f"Config/DefaultGame.ini:{proj_ver_line}",
            f"Version mismatch: `VERSION` is `{ver_str}` but `Config/DefaultGame.ini` `ProjectVersion` is `{proj_ver}`.",
            "Keep `VERSION` and `Config/DefaultGame.ini` `ProjectVersion` identical.",
        )

    report.add_check(
        "CF-1",
        "VERSION and Config/DefaultGame.ini ProjectVersion SemVer parity",
        "PASS" if hits == 0 else "FAIL",
        f"VERSION={ver_str or '(missing)'}, ProjectVersion={proj_ver or '(missing)'}; {hits} issue(s)",
    )


# ---------------------------------------------------------------------------
# CF-2: Config/DefaultEngine.ini <-> Source/**/MurimCollisionChannels.h sync
# ---------------------------------------------------------------------------

def _find_collision_header(repo: Path) -> Optional[Path]:
    source_dir = repo / "Source"
    if not source_dir.is_dir():
        return None
    matches = sorted(source_dir.rglob("MurimCollisionChannels.h"))
    return matches[0] if matches else None


def _check_cf2_collision_sync(repo: Path, ctx: object, report: GateReport) -> None:
    engine_ini_path = repo / "Config" / "DefaultEngine.ini"
    hdr_path = _find_collision_header(repo)
    hits = 0

    if not engine_ini_path.is_file():
        hits += 1
        report.add_finding(
            "CF-2",
            "CRITICAL",
            "Config/DefaultEngine.ini",
            "Missing `Config/DefaultEngine.ini` for collision channel verification.",
            "Restore `Config/DefaultEngine.ini` with `[/Script/Engine.CollisionProfile]`.",
        )
    if hdr_path is None:
        hits += 1
        report.add_finding(
            "CF-2",
            "CRITICAL",
            "Source/**/MurimCollisionChannels.h",
            "Missing `MurimCollisionChannels.h` under `Source/`.",
            "Ensure `MurimCollisionChannels.h` exists and mirrors `[/Script/Engine.CollisionProfile]`.",
        )
    if hits > 0 or hdr_path is None:
        report.add_check(
            "CF-2",
            "DefaultEngine.ini and MurimCollisionChannels.h 1-to-1 collision sync",
            "FAIL",
            f"Missing required collision config/header ({hits} issue(s))",
        )
        return

    hdr_rel = _rel_posix(hdr_path, repo)

    # Parse DefaultEngine.ini [/Script/Engine.CollisionProfile]
    sections = _parse_ini_sections(_ctx_read_text(engine_ini_path, ctx))
    cp_lines = sections.get("/Script/Engine.CollisionProfile", [])
    ini_channels_by_name: Dict[str, Tuple[int, int]] = {}  # name -> (slot, line)
    ini_channels_by_slot: Dict[int, Tuple[str, int]] = {}  # slot -> (name, line)
    ini_profiles: Dict[str, int] = {}  # name -> line

    for ln, line in cp_lines:
        m = INI_CHANNEL_RE.match(line)
        if m:
            slot = int(m.group(1))
            name = m.group(2)
        else:
            mr = INI_CHANNEL_REV_RE.match(line)
            if mr:
                name = mr.group(1)
                slot = int(mr.group(2))
            else:
                slot = -1
                name = ""
        if slot != -1:
            if slot in ini_channels_by_slot:
                prev_name, prev_ln = ini_channels_by_slot[slot]
                hits += 1
                report.add_finding(
                    "CF-2",
                    "CRITICAL",
                    f"Config/DefaultEngine.ini:{ln}",
                    f"Duplicate collision slot `ECC_GameTraceChannel{slot}` for `{name}` (already assigned to `{prev_name}` at line {prev_ln}).",
                    "Assign each custom collision channel a unique `ECC_GameTraceChannelN` slot.",
                )
            else:
                ini_channels_by_slot[slot] = (name, ln)
            if name in ini_channels_by_name:
                hits += 1
                report.add_finding(
                    "CF-2",
                    "CRITICAL",
                    f"Config/DefaultEngine.ini:{ln}",
                    f"Duplicate collision channel name `{name}` in `[/Script/Engine.CollisionProfile]`.",
                    "Remove duplicate `+DefaultChannelResponses` entries.",
                )
            else:
                ini_channels_by_name[name] = (slot, ln)
            continue

        pm = INI_PROFILE_RE.match(line)
        if pm:
            pname = pm.group(1)
            if pname in ini_profiles:
                hits += 1
                report.add_finding(
                    "CF-2",
                    "CRITICAL",
                    f"Config/DefaultEngine.ini:{ln}",
                    f"Duplicate collision profile `+Profiles=(Name=\"{pname}\", ...)`.",
                    "Keep a single profile definition per name in `[/Script/Engine.CollisionProfile]`.",
                )
            else:
                ini_profiles[pname] = ln

    # Parse MurimCollisionChannels.h
    hdr_raw = _ctx_read_text(hdr_path, ctx)
    hdr_clean = _strip_cpp_comments_keep_strings(hdr_raw)
    hdr_channels_by_name: Dict[str, Tuple[int, int]] = {}
    hdr_channels_by_slot: Dict[int, Tuple[str, int]] = {}

    for m in HDR_CHANNEL_RE.finditer(hdr_clean):
        name = m.group(1)
        slot = int(m.group(2))
        ln = hdr_clean[: m.start()].count("\n") + 1
        if slot in hdr_channels_by_slot:
            prev_name, prev_ln = hdr_channels_by_slot[slot]
            hits += 1
            report.add_finding(
                "CF-2",
                "CRITICAL",
                f"{hdr_rel}:{ln}",
                f"Duplicate collision slot `ECC_GameTraceChannel{slot}` in header (`ECC_{name}` collides with `ECC_{prev_name}` at line {prev_ln}).",
                "Assign a unique `ECC_GameTraceChannelN` constant per channel.",
            )
        else:
            hdr_channels_by_slot[slot] = (name, ln)
        if name in hdr_channels_by_name:
            hits += 1
            report.add_finding(
                "CF-2",
                "CRITICAL",
                f"{hdr_rel}:{ln}",
                f"Duplicate collision channel constant `ECC_{name}`.",
                "Remove duplicate `constexpr ECollisionChannel` declarations.",
            )
        else:
            hdr_channels_by_name[name] = (slot, ln)

    # Extract MurimCollisionProfiles namespace body
    hdr_profiles: Dict[str, int] = {}
    ns_match = HDR_PROFILE_NS_RE.search(hdr_clean)
    if ns_match:
        brace_idx = hdr_clean.find("{", ns_match.end())
        if brace_idx != -1:
            depth = 0
            end_idx = len(hdr_clean)
            for idx in range(brace_idx, len(hdr_clean)):
                if hdr_clean[idx] == "{":
                    depth += 1
                elif hdr_clean[idx] == "}":
                    depth -= 1
                    if depth == 0:
                        end_idx = idx
                        break
            ns_body = hdr_clean[brace_idx : end_idx + 1]
            for pm in HDR_PROFILE_CONST_RE.finditer(ns_body):
                pname = pm.group(2)
                ln = hdr_clean[: brace_idx + pm.start()].count("\n") + 1
                hdr_profiles[pname] = ln

    # 1-to-1 channel parity check
    for name, (ini_slot, ini_ln) in sorted(ini_channels_by_name.items()):
        if name not in hdr_channels_by_name:
            hits += 1
            report.add_finding(
                "CF-2",
                "CRITICAL",
                f"Config/DefaultEngine.ini:{ini_ln}",
                f"INI collision channel `{name}` (`ECC_GameTraceChannel{ini_slot}`) is missing `ECC_{name}` in `{hdr_rel}`.",
                f"Declare `constexpr ECollisionChannel ECC_{name} = ECC_GameTraceChannel{ini_slot};` in `{hdr_rel}`.",
            )
        else:
            hdr_slot, hdr_ln = hdr_channels_by_name[name]
            if hdr_slot != ini_slot:
                hits += 1
                report.add_finding(
                    "CF-2",
                    "CRITICAL",
                    f"{hdr_rel}:{hdr_ln}",
                    f"Collision channel slot drift for `{name}`: `DefaultEngine.ini` maps to `ECC_GameTraceChannel{ini_slot}`, "
                    f"but `{hdr_rel}` maps `ECC_{name}` to `ECC_GameTraceChannel{hdr_slot}`.",
                    "Align `ECC_GameTraceChannelN` slot numbers between `Config/DefaultEngine.ini` and `MurimCollisionChannels.h`.",
                )

    for name, (hdr_slot, hdr_ln) in sorted(hdr_channels_by_name.items()):
        if name not in ini_channels_by_name:
            hits += 1
            report.add_finding(
                "CF-2",
                "CRITICAL",
                f"{hdr_rel}:{hdr_ln}",
                f"Header collision channel `ECC_{name}` (`ECC_GameTraceChannel{hdr_slot}`) is missing from `Config/DefaultEngine.ini`.",
                f"Add `+DefaultChannelResponses=(Channel=ECC_GameTraceChannel{hdr_slot},...,Name=\"{name}\")` to `Config/DefaultEngine.ini`.",
            )

    # 1-to-1 profile parity check
    for pname, hdr_ln in sorted(hdr_profiles.items()):
        if pname not in ini_profiles:
            hits += 1
            report.add_finding(
                "CF-2",
                "CRITICAL",
                f"{hdr_rel}:{hdr_ln}",
                f"Collision profile constant `TEXT(\"{pname}\")` has no `+Profiles=(Name=\"{pname}\", ...)` in `Config/DefaultEngine.ini`.",
                f"Add `+Profiles=(Name=\"{pname}\", ...)` under `[/Script/Engine.CollisionProfile]` in `Config/DefaultEngine.ini`.",
            )

    for pname, ini_ln in sorted(ini_profiles.items()):
        if pname not in hdr_profiles:
            hits += 1
            report.add_finding(
                "CF-2",
                "CRITICAL",
                f"Config/DefaultEngine.ini:{ini_ln}",
                f"INI collision profile `\"{pname}\"` is missing from `namespace MurimCollisionProfiles` in `{hdr_rel}`.",
                f"Expose `TEXT(\"{pname}\")` inside `namespace MurimCollisionProfiles` in `{hdr_rel}`.",
            )

    report.add_check(
        "CF-2",
        "DefaultEngine.ini and MurimCollisionChannels.h 1-to-1 collision sync",
        "PASS" if hits == 0 else "FAIL",
        f"Verified {len(ini_channels_by_name)} channel(s) and {len(ini_profiles)} profile(s); {hits} issue(s)",
    )


# ---------------------------------------------------------------------------
# CF-3: .uproject <-> Source/*/*.Build.cs symmetry & critical UE5 INI invariants
# ---------------------------------------------------------------------------

def _check_cf3_uproject_and_inis(
    repo: Path,
    scoped_rels: Optional[List[str]],
    ctx: object,
    report: GateReport,
) -> None:
    hits = 0

    # 3a. .uproject <-> Source/*/*.Build.cs module symmetry
    uprojects = sorted(repo.glob("*.uproject"))
    uproject_modules: Set[str] = set()
    uproject_rel = "*.uproject"
    if not uprojects:
        hits += 1
        report.add_finding(
            "CF-3",
            "HIGH",
            "*.uproject",
            "No `.uproject` file found at repository root.",
            "Ensure the Unreal Engine `.uproject` descriptor exists at repository root.",
        )
    else:
        uproj = uprojects[0]
        uproject_rel = uproj.name
        try:
            uproj_data = json.loads(_ctx_read_bytes(uproj, ctx).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            hits += 1
            report.add_finding(
                "CF-3",
                "HIGH",
                uproject_rel,
                f"Invalid UTF-8/JSON in `{uproject_rel}`: {exc}.",
                "Fix JSON syntax in the `.uproject` file.",
            )
            uproj_data = None

        if isinstance(uproj_data, dict):
            mods = uproj_data.get("Modules", [])
            if not isinstance(mods, list) or not mods:
                hits += 1
                report.add_finding(
                    "CF-3",
                    "HIGH",
                    uproject_rel,
                    f"`{uproject_rel}` has no `Modules` list.",
                    "Declare project C++ modules in `.uproject` `Modules`.",
                )
            else:
                for entry in mods:
                    name = entry.get("Name") if isinstance(entry, dict) else None
                    if not isinstance(name, str) or not name.strip():
                        hits += 1
                        report.add_finding(
                            "CF-3",
                            "HIGH",
                            uproject_rel,
                            "Module entry in `.uproject` is missing a non-empty `Name`.",
                            "Specify `Name`, `Type`, and `LoadingPhase` for every `.uproject` module.",
                        )
                        continue
                    if name in uproject_modules:
                        hits += 1
                        report.add_finding(
                            "CF-3",
                            "HIGH",
                            uproject_rel,
                            f"Duplicate module `{name}` listed in `{uproject_rel}`.",
                            "Remove duplicate module entries from `.uproject`.",
                        )
                    uproject_modules.add(name)

    source_dir = repo / "Source"
    build_cs_modules: Dict[str, str] = {}
    if source_dir.is_dir():
        for bcs in sorted(source_dir.glob("*/*.Build.cs")):
            dir_name = bcs.parent.name
            stem = bcs.name[: -len(".Build.cs")]
            rel = _rel_posix(bcs, repo)
            if stem != dir_name:
                hits += 1
                report.add_finding(
                    "CF-3",
                    "HIGH",
                    rel,
                    f"Build rules file `{bcs.name}` does not match parent module directory `{dir_name}`.",
                    f"Rename to `Source/{dir_name}/{dir_name}.Build.cs` or move into `Source/{stem}/`.",
                )
            build_cs_modules[stem] = rel

    for mod in sorted(uproject_modules):
        expected = source_dir / mod / f"{mod}.Build.cs"
        if not expected.is_file():
            hits += 1
            report.add_finding(
                "CF-3",
                "HIGH",
                uproject_rel,
                f"Module `{mod}` registered in `{uproject_rel}` has no matching `Source/{mod}/{mod}.Build.cs`.",
                f"Create `Source/{mod}/{mod}.Build.cs` or remove the stale module from `{uproject_rel}`.",
            )

    for mod, rel in sorted(build_cs_modules.items()):
        if uproject_modules and mod not in uproject_modules:
            hits += 1
            report.add_finding(
                "CF-3",
                "HIGH",
                rel,
                f"Module `{mod}` (`{rel}`) is not registered in `{uproject_rel}`.",
                f"Add `{mod}` to `Modules` in `{uproject_rel}` or remove the orphaned `.Build.cs`.",
            )

    # 3b. Critical DefaultEngine.ini invariants
    engine_ini = repo / "Config" / "DefaultEngine.ini"
    if not engine_ini.is_file():
        hits += 1
        report.add_finding(
            "CF-3",
            "HIGH",
            "Config/DefaultEngine.ini",
            "Missing required `Config/DefaultEngine.ini`.",
            "Restore `Config/DefaultEngine.ini` with required UE5 project invariants.",
        )
    else:
        eng_sections = _parse_ini_sections(_ctx_read_text(engine_ini, ctx))
        maps_kv = {
            line.split("=", 1)[0].strip(): line.split("=", 1)[1].strip()
            for _, line in eng_sections.get("/Script/EngineSettings.GameMapsSettings", [])
            if "=" in line
        }
        for key in ("GameDefaultMap", "EditorStartupMap", "GlobalDefaultGameMode"):
            if not maps_kv.get(key):
                hits += 1
                report.add_finding(
                    "CF-3",
                    "HIGH",
                    "Config/DefaultEngine.ini",
                    f"Missing or empty `{key}` under `[/Script/EngineSettings.GameMapsSettings]`.",
                    f"Set a non-empty `{key}=...` value in `Config/DefaultEngine.ini`.",
                )

        rend_kv = {
            line.split("=", 1)[0].strip(): line.split("=", 1)[1].strip()
            for _, line in eng_sections.get("/Script/Engine.RendererSettings", [])
            if "=" in line
        }
        if rend_kv.get("r.AllowStaticLighting", "").lower() != "false":
            hits += 1
            report.add_finding(
                "CF-3",
                "HIGH",
                "Config/DefaultEngine.ini",
                "Required renderer invariant `r.AllowStaticLighting=False` is missing or changed under `[/Script/Engine.RendererSettings]`.",
                "Set `r.AllowStaticLighting=False` in `[/Script/Engine.RendererSettings]`.",
            )

        win_pairs = [
            (line.split("=", 1)[0].strip(), line.split("=", 1)[1].strip())
            for _, line in eng_sections.get("/Script/WindowsTargetPlatform.WindowsTargetSettings", [])
            if "=" in line
        ]
        if not any(k == "DefaultGraphicsRHI" and v == "DefaultGraphicsRHI_DX12" for k, v in win_pairs):
            hits += 1
            report.add_finding(
                "CF-3",
                "HIGH",
                "Config/DefaultEngine.ini",
                "Required `DefaultGraphicsRHI=DefaultGraphicsRHI_DX12` is missing under `[/Script/WindowsTargetPlatform.WindowsTargetSettings]`.",
                "Keep `DefaultGraphicsRHI=DefaultGraphicsRHI_DX12` in `Config/DefaultEngine.ini`.",
            )
        if not any(k == "+D3D12TargetedShaderFormats" and v == "PCD3D_SM6" for k, v in win_pairs):
            hits += 1
            report.add_finding(
                "CF-3",
                "HIGH",
                "Config/DefaultEngine.ini",
                "Required `+D3D12TargetedShaderFormats=PCD3D_SM6` is missing under `[/Script/WindowsTargetPlatform.WindowsTargetSettings]`.",
                "Keep `+D3D12TargetedShaderFormats=PCD3D_SM6` in `Config/DefaultEngine.ini`.",
            )

    # 3c. Critical DefaultGame.ini packaging invariants
    game_ini = repo / "Config" / "DefaultGame.ini"
    if not game_ini.is_file():
        hits += 1
        report.add_finding(
            "CF-3",
            "HIGH",
            "Config/DefaultGame.ini",
            "Missing required `Config/DefaultGame.ini`.",
            "Restore `Config/DefaultGame.ini` with required packaging settings.",
        )
    else:
        game_sections = _parse_ini_sections(_ctx_read_text(game_ini, ctx))
        pkg_lines = [line for _, line in game_sections.get("/Script/UnrealEd.ProjectPackagingSettings", [])]
        if not any(line.startswith("+MapsToCook=") and line.split("=", 1)[1].strip() for line in pkg_lines):
            hits += 1
            report.add_finding(
                "CF-3",
                "HIGH",
                "Config/DefaultGame.ini",
                "Missing `+MapsToCook=...` entry under `[/Script/UnrealEd.ProjectPackagingSettings]`.",
                "Declare at least one `+MapsToCook=(FilePath=\"...\")` entry in `Config/DefaultGame.ini`.",
            )
        for req_dir in (
            '+DirectoriesToAlwaysStageAsNonUFS=(Path="Data")',
            '+DirectoriesToAlwaysStageAsNonUFS=(Path="../Build/Notices")',
        ):
            if not any(line == req_dir for line in pkg_lines):
                hits += 1
                report.add_finding(
                    "CF-3",
                    "HIGH",
                    "Config/DefaultGame.ini",
                    f"Missing required staging entry `{req_dir}` under `[/Script/UnrealEd.ProjectPackagingSettings]`.",
                    f"Preserve `{req_dir}` in `Config/DefaultGame.ini` so packaged builds include runtime data and notices.",
                )

    # 3d. Validate UTF-8 and well-formed [Section] headers for scanned Config/*.ini
    config_dir = repo / "Config"
    ini_files: List[Path] = []
    if scoped_rels is None:
        if config_dir.is_dir():
            ini_files = sorted(config_dir.glob("*.ini"))
    else:
        seen_ini: Set[Path] = set()
        for rel in scoped_rels:
            low = rel.lower()
            if low.startswith("config/") and low.endswith(".ini"):
                fp = repo / rel
                if fp.is_file() and fp not in seen_ini:
                    seen_ini.add(fp)
                    ini_files.append(fp)
        for core_ini in (engine_ini, game_ini):
            if core_ini.is_file() and core_ini not in seen_ini:
                seen_ini.add(core_ini)
                ini_files.append(core_ini)
        ini_files.sort()

    for ini_fp in ini_files:
        ini_rel = _rel_posix(ini_fp, repo)
        raw = _ctx_read_bytes(ini_fp, ctx)
        if b"\x00" in raw:
            hits += 1
            report.add_finding(
                "CF-3",
                "HIGH",
                ini_rel,
                f"INI file `{ini_rel}` contains NUL (`\\x00`) bytes.",
                "Re-save the INI file as clean UTF-8 text.",
            )
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            hits += 1
            report.add_finding(
                "CF-3",
                "HIGH",
                ini_rel,
                f"INI file `{ini_rel}` is not valid UTF-8: {exc}.",
                "Convert the INI file to valid UTF-8 encoding.",
            )
            continue
        for ln, raw_line in enumerate(text.splitlines(), start=1):
            s = raw_line.strip()
            if not s or s.startswith(";"):
                continue
            if s.startswith("[") and not INI_SECTION_RE.match(s):
                hits += 1
                report.add_finding(
                    "CF-3",
                    "HIGH",
                    f"{ini_rel}:{ln}",
                    f"Malformed INI section header `{s}`.",
                    "Use well-formed `[SectionName]` headers with matching brackets and no nested brackets.",
                )

    report.add_check(
        "CF-3",
        ".uproject module symmetry and critical UE5 INI invariants",
        "PASS" if hits == 0 else "FAIL",
        f"Checked {len(uproject_modules)} module(s) and {len(ini_files)} INI file(s); {hits} issue(s)",
    )


# ---------------------------------------------------------------------------
# CF-4: Pre-merge Release Notice Readiness (T-TOOL-06 on Build/Notices/)
# ---------------------------------------------------------------------------

def _check_cf4_release_notices(repo: Path, ctx: object, report: GateReport) -> None:
    hits = 0
    required_files: List[Tuple[str, Tuple[str, ...]]] = [
        (
            "Build/Notices/NOTICES.txt",
            ("FreeType", "Source Sans 3", "2023 Adobe", "Kaisei Tokumin", "2020 The Kaisei Project Authors"),
        ),
        (
            "Build/Notices/ThirdPartyNotices/MurimBody-OFL-1.1.txt",
            ("Source Sans 3", "2023 Adobe"),
        ),
        (
            "Build/Notices/ThirdPartyNotices/MurimDisplay-OFL-1.1.txt",
            ("Kaisei Tokumin", "2020 The Kaisei Project Authors"),
        ),
    ]

    for rel, required_tokens in required_files:
        fp = repo / rel
        if not fp.is_file():
            hits += 1
            report.add_finding(
                "CF-4",
                "HIGH",
                rel,
                f"Missing required third-party release notice file `{rel}`.",
                "Restore the required attribution notice file under `Build/Notices/` (T-TOOL-06).",
            )
            continue

        raw = _ctx_read_bytes(fp, ctx)
        if not raw.strip():
            hits += 1
            report.add_finding(
                "CF-4",
                "HIGH",
                rel,
                f"Release notice file `{rel}` is empty.",
                "Populate the file with full UTF-8 license and copyright attribution text.",
            )
            continue

        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            hits += 1
            report.add_finding(
                "CF-4",
                "HIGH",
                rel,
                f"Release notice file `{rel}` is not valid UTF-8: {exc}.",
                "Re-save the notice file using valid UTF-8 encoding.",
            )
            continue

        for marker in OFL_1_1_REQUIRED_MARKERS:
            if marker not in text:
                hits += 1
                report.add_finding(
                    "CF-4",
                    "HIGH",
                    rel,
                    f"Missing required SIL OFL 1.1 clause `{marker}` in `{rel}`.",
                    "Include the complete verbatim SIL Open Font License 1.1 text.",
                )

        for token in required_tokens:
            if token not in text:
                hits += 1
                report.add_finding(
                    "CF-4",
                    "HIGH",
                    rel,
                    f"Missing required attribution/copyright token `{token}` in `{rel}`.",
                    f"Restore the `{token}` attribution notice in `{rel}`.",
                )

    report.add_check(
        "CF-4",
        "Pre-merge release notice readiness (T-TOOL-06 on Build/Notices/)",
        "PASS" if hits == 0 else "FAIL",
        f"Verified {len(required_files)} notice file(s); {hits} issue(s)",
    )


# ---------------------------------------------------------------------------
# Main Gate Entrypoint
# ---------------------------------------------------------------------------

def run_config_integrity_gate(
    repo: Path,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    decisions_path: Optional[Path] = None,
    ctx: object = None,
) -> GateReport:
    target_desc = (
        f"{base}...{head}"
        if (base and head)
        else (", ".join(paths) if paths else str(repo))
    )
    report = GateReport(
        gate="Config Integrity",
        target=target_desc,
        _finding_prefix="CF",
    )

    waivers = _ctx_load_waivers(repo, decisions_path, ctx)

    scoped_rels, blocked = _collect_scoped_rels(repo, base, head, paths, ctx, report)
    if blocked:
        report.add_check("CF-1", "Configuration integrity scope", "BLOCKED", "; ".join(report.blocked_reasons))
        return report

    if scoped_rels is None:
        run_cf1 = run_cf2 = run_cf3 = run_cf4 = True
    else:
        lows = [r.lower() for r in scoped_rels]
        run_cf1 = any(r == "version" or r == "config/defaultgame.ini" for r in lows)
        run_cf2 = any(
            r == "config/defaultengine.ini"
            or (r.endswith(".h") and "collisionchannels" in Path(r).name)
            for r in lows
        )
        run_cf3 = any(
            r.endswith(".uproject")
            or (r.startswith("config/") and r.endswith(".ini"))
            or (r.startswith("source/") and (r.endswith(".build.cs") or r.endswith(".target.cs")))
            for r in lows
        )
        run_cf4 = any(r == "build/notices" or r.startswith("build/notices/") for r in lows)

    if run_cf1:
        _check_cf1_version_parity(repo, ctx, report)
    else:
        report.add_check("CF-1", "VERSION and Config/DefaultGame.ini ProjectVersion SemVer parity", "SKIP", "No version files in scope")

    if run_cf2:
        _check_cf2_collision_sync(repo, ctx, report)
    else:
        report.add_check("CF-2", "DefaultEngine.ini and MurimCollisionChannels.h 1-to-1 collision sync", "SKIP", "No collision config/header files in scope")

    if run_cf3:
        _check_cf3_uproject_and_inis(repo, scoped_rels, ctx, report)
    else:
        report.add_check("CF-3", ".uproject module symmetry and critical UE5 INI invariants", "SKIP", "No .uproject, Build.cs/Target.cs, or Config/*.ini files in scope")

    if run_cf4:
        _check_cf4_release_notices(repo, ctx, report)
    else:
        report.add_check("CF-4", "Pre-merge release notice readiness (T-TOOL-06 on Build/Notices/)", "SKIP", "No Build/Notices/ files in scope")

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic UE5 Configuration Integrity Gate (CF-1 .. CF-4)")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--base", default=None, help="Base git revision for diff scan")
    parser.add_argument("--head", default=None, help="Head git revision for diff scan")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit file/directory paths to scan")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    report = run_config_integrity_gate(
        repo=args.repo.resolve(),
        base=args.base,
        head=args.head,
        paths=args.paths,
        decisions_path=args.decisions.resolve() if args.decisions else None,
    )
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.to_markdown())
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
