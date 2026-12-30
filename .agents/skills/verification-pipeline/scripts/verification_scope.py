#!/usr/bin/env python3
"""Deterministic diff-impact classifier for the nightly verification pipeline.

Maps changed repository paths to the exact subset of build, C++ automation tests,
map inspection, hero walk, city stills, and art audit work required with zero
skipped required checks.
"""

from __future__ import annotations

import re
from typing import Any, Sequence

ART_FOLDERS = ("ArtSource/", "Staging/", "Content/", "docs/references/", "docs/atlas/")
DISTRICT_RE = re.compile(r"(?<![A-Za-z0-9])D([1-6])(?![0-9])")
INSPECT_TOOL_RE = re.compile(r"^tools/shuangjin/engine/(?:inspect_map|tables|run|assemble)\.py$")
STILLS_TOOL_RE = re.compile(
    r"^tools/shuangjin/engine/(?:capture|views|district_views|presets|recover|audit_evidence)\.py$"
)
VISUAL_CPP_RE = re.compile(
    r"^Source/MurimGame/(?:Public|Private)/"
    r"(?:Core/Murim(?:TimeWeather|AtmosphereProfile)|Settings/MurimUserSettings\.(?:h|cpp)$|World/|Rendering)"
)
RAIN_SENSITIVE_RE = re.compile(
    r"(?:rain|weather|shelter|cover|water|atmosphere|material|wet|puddle|snow|mist|sky|fog|cloud|lamp|light|vfx)",
    re.IGNORECASE,
)

# Shared C++ headers, module rules, and central orchestration classes whose edits require the full "Murim" suite.
SHARED_CPP_BASENAMES = frozenset({
    "murimtypes.h",
    "murimcoretypes.h",
    "murimherotypes.h",
    "murimgametypes.h",
    "murimconstants.h",
    "murimcollisionchannels.h",
    "murimcoremath.h",
    "murimcoremath.cpp",
    "murimcoremodule.cpp",
    "murimgamemodule.cpp",
    "murimstartupworldguard.h",
    "murimcitydatascope.h",
    "murimtestworldhelper.h",
    "murimconfigvalidator.h",
    "murimconfigvalidator.cpp",
    "murimcrossingsvalidator.h",
    "murimcrossingsvalidator.cpp",
    "murimmotionmodel.h",
    "murimmotionmodel.cpp",
    "murimsheltergrid.h",
    "murimsheltergrid.cpp",
})
FULL_SUITE_MARKERS = (
    "murimgamemode",
    "murimplayercontroller",
    "murimconfigfileloader",
    "murimtimeweathersubsystem",
    "murimusersettings",
    "murimherocharacter",
    "murimberthactor",
    "muriminteriorsheltervolume",
    "murimsystemruntimetests",
    "murimintegrationtests",
    "murimcameraruntimetests",
)
GLOBAL_STILLS_PREFIXES = (
    "Content/Maps/",
    "Content/Materials/",
    "Content/VFX/",
    "Content/Environment/",
    "Content/Core/",
    "Content/__ExternalActors__/",
    "Content/__ExternalObjects__/",
)
LOCALIZABLE_STILLS_PREFIXES = (
    "Content/Shuangjin/",
    "Content/Data/Crossings/",
    "Staging/Crossings/",
)
KNOWN_CONTENT_PREFIXES = (
    *GLOBAL_STILLS_PREFIXES,
    *LOCALIZABLE_STILLS_PREFIXES,
    "Content/Data/",
    "Content/UI/",
    "Content/Characters/",
)
STILLS_CONFIG_FILES = frozenset({"Config/DefaultEngine.ini", "Config/DefaultScalability.ini"})

# Transitive test-suite groups derived from the Source/ #include, direct-caller, JSON, and /Game/ asset graph.
# MurimCrossingsTests.cpp also registers tests outside the MurimGame namespace.
BOOT_SUITES = ("Murim.Boot", "Murim.Crossings")
CROSSINGS_SUITES = ("MurimGame.Crossings", *BOOT_SUITES)
INTEGRATION_SUITES = ("MurimGame.Integration", *BOOT_SUITES)
WORLD_SUITES = ("MurimGame.Crossings", *INTEGRATION_SUITES)
NON_HERO_WORLD_SUITES: tuple[str, ...] = (
    *WORLD_SUITES,
    "MurimGame.Runtime",
    "MurimGame.UI",
    "MurimGame.VfxAssets",
)
TIME_WEATHER_WORLD_SUITES: tuple[str, ...] = (
    "MurimCore.Clock",
    "MurimCore.Weather",
    "MurimCore.District",
    "MurimCore.Door",
    *NON_HERO_WORLD_SUITES,
    "Murim.Runtime.HeroCamera",
    "Murim.Runtime.Cultivation",
)
HERO_ALL_SUITES: tuple[str, ...] = (
    "MurimCore.Hero",
    "Murim.Runtime.Hero",
    "Murim.Runtime.HeroAnim",
    "Murim.Runtime.HeroCamera",
    "MurimGame.Runtime.Hero",
)
HERO_WORLD_SUITES: tuple[str, ...] = (
    *HERO_ALL_SUITES,
    *CROSSINGS_SUITES,
    "MurimGame.Runtime",
    "MurimGame.UI",
)
DOOR_SUITES: tuple[str, ...] = (
    "MurimCore.District",
    "MurimCore.Door",
    "Murim.Runtime.Hero",
    *NON_HERO_WORLD_SUITES,
)
# Exact tokens whose execution exceeds the fast scoped playtest budget (>3m of C++ tests alone).
HEAVY_CPP_TOKENS = frozenset({"murim", "murim.runtime.hero"})


def normalize_path(path: str) -> str:
    """Normalize a repository-relative path to clean forward-slash form."""
    text = path.strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    return text.lstrip("/")


def changed_districts(changed: Sequence[str]) -> list[str]:
    """Districts that the changed files name. Character files use the same letters for people."""
    named = {
        f"D{match}"
        for raw in changed
        for path in (normalize_path(raw),)
        if "/Characters/" not in path and not path.startswith("Characters/")
        for match in DISTRICT_RE.findall(path)
    }
    return sorted(named)


def _is_unmapped_content_path(path: str) -> bool:
    """Any Content/ path outside known data/UI/character/visual prefixes falls back to full playtest."""
    return path.startswith("Content/") and not path.startswith(KNOWN_CONTENT_PREFIXES)


def _is_shared_core_change(path: str) -> bool:
    """Shared MurimCore rules/headers that affect gameplay and require the walk + full C++ suite."""
    if not path.startswith("Source/MurimCore/"):
        return False
    lower = path.lower()
    base = lower.rsplit("/", 1)[-1]
    return lower.endswith((".build.cs", ".target.cs")) or base in SHARED_CPP_BASENAMES


def _triggers_cpp_tests(path: str) -> bool:
    return (
        path.startswith(("Source/", "Plugins/", "Config/", "Content/"))
        or path in ("TheWindsOfMurim.uproject", "tools/shuangjin/engine/tests.py")
    )


def _is_full_suite_fallback(path: str, lower: str, base: str) -> bool:
    if path in ("TheWindsOfMurim.uproject", "tools/shuangjin/engine/tests.py"):
        return True
    if path.startswith(("Config/", "Plugins/", "Source/MurimEditor/")):
        return True
    if lower.endswith((".build.cs", ".target.cs")) or base in SHARED_CPP_BASENAMES:
        return True
    return any(marker in lower for marker in FULL_SUITE_MARKERS)


def _cpp_filters_for_core(lower: str) -> tuple[str, ...] | None:
    if "herocamera" in lower:
        return (
            "MurimCore.HeroCamera",
            "Murim.Runtime.Hero",
            "Murim.Runtime.HeroCamera",
            "Murim.Runtime.Cultivation",
            *NON_HERO_WORLD_SUITES,
        )
    if "herolocomotion" in lower or "hero" in lower:
        # Suites outside the Hero prefix, such as PlaytestHardening and the Lotus Guard HUD, also drive the hero.
        return (*HERO_ALL_SUITES, "MurimGame.Runtime", "MurimGame.UI")
    if "murimrng" in lower:
        return ("MurimCore.Rng", "MurimCore.Cultivation", *TIME_WEATHER_WORLD_SUITES)
    if "clock" in lower or "weather" in lower or "season" in lower or "district" in lower:
        return TIME_WEATHER_WORLD_SUITES
    if "ghostcamera" in lower:
        return ("MurimCore.GhostCamera", *NON_HERO_WORLD_SUITES)
    if "door" in lower:
        return DOOR_SUITES
    if "cityv3validator" in lower:
        return ("MurimCore.City", "MurimGame.Runtime", "MurimGame.VfxAssets")
    return None


def _cpp_filters_for_game(lower: str) -> tuple[str, ...] | None:
    if "/hero/" in lower:
        if "herocamera" in lower:
            return (
                "MurimCore.HeroCamera",
                "Murim.Runtime.Hero",
                "Murim.Runtime.HeroCamera",
                *CROSSINGS_SUITES,
                "MurimGame.Runtime",
                "MurimGame.UI",
            )
        if "heromovement" in lower or "herostairprobe" in lower:
            return (
                "MurimCore.Hero",
                "Murim.Runtime.Hero",
                "Murim.Runtime.HeroCamera",
                *CROSSINGS_SUITES,
                "MurimGame.Runtime",
                "MurimGame.UI",
            )
        return HERO_WORLD_SUITES
    if "murimhero" in lower:
        return HERO_WORLD_SUITES
    if "/world/" in lower:
        if "door" in lower:
            return DOOR_SUITES
        if "cityfallback" in lower:
            return NON_HERO_WORLD_SUITES
        return None
    if "/ui/" in lower:
        return ("MurimGame.UI", *WORLD_SUITES, "MurimGame.Runtime")
    if "/automation/" in lower:
        return NON_HERO_WORLD_SUITES
    if "murimatmosphereprofile" in lower:
        return ("Murim.Runtime.HeroCamera", "Murim.Runtime.Cultivation", *NON_HERO_WORLD_SUITES)
    if "crossings" in lower:
        return ("MurimCore.City", *WORLD_SUITES, "MurimGame.Runtime")
    return None


def _cpp_filters_for_content(path: str) -> tuple[str, ...] | None:
    """Map Content/ data and Unreal assets to every C++ test suite that loads or audits them."""
    if path.startswith("Content/UI/") or path == "Content/Data/UIThemeConfig.json":
        return ("MurimGame.UI", *WORLD_SUITES, "MurimGame.Runtime")
    if path == "Content/Data/HeroCamera.json":
        return ("MurimCore.HeroCamera", "Murim.Runtime.HeroCamera", "MurimGame.Runtime.Hero")
    if path == "Content/Data/HeroAnimation.json":
        return ("MurimCore.Hero", "Murim.Runtime.HeroAnim", "Murim.Runtime.HeroLegs")
    if path == "Content/Data/HeroMovement.json":
        return ("MurimCore.Hero", "Murim.Runtime.Hero", "MurimGame.Runtime.Hero", "Murim.Runtime.Cultivation")
    if path.startswith("Content/Data/Hero") and path.endswith(".json"):
        return HERO_ALL_SUITES
    if path.startswith("Content/Data/Crossings/"):
        return ("MurimCore.City", *WORLD_SUITES, "MurimGame.Runtime", "MurimGame.VfxAssets")
    if path.startswith("Content/Characters/HuaYan/"):
        return ("Murim.Runtime.Hero", "Murim.Runtime.HeroAnim", "Murim.Runtime.HeroCamera", "MurimGame.Runtime.Hero")
    if path.startswith("Content/Characters/"):
        return INTEGRATION_SUITES
    if path.startswith("Content/Core/"):
        return (*INTEGRATION_SUITES, "MurimGame.Runtime", "MurimGame.VfxAssets")
    if path.startswith(("Content/Environment/", "Content/Materials/")):
        return INTEGRATION_SUITES
    if path.startswith("Content/Maps/"):
        return (*WORLD_SUITES, "MurimGame.Runtime")
    if path.startswith("Content/Shuangjin/Meshes/"):
        return (
            "Murim.Runtime.Hero",
            "Murim.Runtime.HeroAnim",
            "Murim.Runtime.HeroCamera",
            *WORLD_SUITES,
            "MurimGame.Runtime",
        )
    if path.startswith("Content/Shuangjin/"):
        return WORLD_SUITES
    if path.startswith("Content/VFX/Crossings/"):
        return (*WORLD_SUITES, "MurimGame.VfxAssets")
    if path.startswith("Content/VFX/"):
        return (*INTEGRATION_SUITES, "MurimGame.VfxAssets")
    return None


def _cpp_filters_for_path(path: str) -> tuple[str, ...] | None:
    """Return exact UE Automation filter prefixes for a C++/content path, or None for full 'Murim' fallback."""
    lower = path.lower()
    base = lower.rsplit("/", 1)[-1]
    if _is_full_suite_fallback(path, lower, base):
        return None
    if path.startswith("Content/"):
        return _cpp_filters_for_content(path)
    if path.startswith("Source/MurimCore/"):
        return _cpp_filters_for_core(lower)
    if path.startswith("Source/MurimGame/"):
        return _cpp_filters_for_game(lower)
    return None


def _resolve_cpp_tests(paths: list[str]) -> tuple[bool, str]:
    triggered = [path for path in paths if _triggers_cpp_tests(path)]
    if not triggered:
        return False, ""
    prefixes: list[str] = []
    for path in triggered:
        matched = _cpp_filters_for_path(path)
        if matched is None:
            return True, "Murim"
        for token in matched:
            if token not in prefixes:
                prefixes.append(token)
    return True, "+".join(prefixes) if prefixes else "Murim"


def _needs_inspect(path: str) -> bool:
    return (
        path.startswith(("Content/Maps/L_ShuangjinCrossings", "Content/Shuangjin/", "Content/VFX/Crossings/", "Staging/Crossings/"))
        or bool(INSPECT_TOOL_RE.match(path))
    )


def _needs_walk(path: str) -> bool:
    if path.startswith(("Source/MurimGame/", "Plugins/", "Content/Characters/", "Content/UI/", "Content/Data/Hero", "Config/")):
        return True
    if path.startswith("Content/Maps/L_ShuangjinCrossings") or _is_unmapped_content_path(path):
        return True
    if path in ("TheWindsOfMurim.uproject", "tools/shuangjin/engine/run.py"):
        return True
    if path.startswith("Source/MurimCore/") and ("hero" in path.lower() or _is_shared_core_change(path)):
        return True
    return False


def _stills_impact(path: str) -> tuple[bool, bool]:
    """Return (needs_stills, is_global_visual_change) for one normalized path."""
    if path.startswith(GLOBAL_STILLS_PREFIXES) or path.startswith("Plugins/") or _is_unmapped_content_path(path):
        return True, True
    if path in STILLS_CONFIG_FILES or bool(VISUAL_CPP_RE.match(path)) or bool(STILLS_TOOL_RE.match(path)):
        return True, True
    if path.startswith(LOCALIZABLE_STILLS_PREFIXES):
        has_district = bool(changed_districts([path]))
        is_atmosphere = path.lower().endswith("/atmosphere.json")
        return True, (not has_district) or is_atmosphere
    return False, False


def _low_parity_sensitive(path: str) -> bool:
    # Config, global content and the standard stills tools already set global_visual.
    base = path.rsplit("/", 1)[-1]
    return (
        path == "tools/shuangjin/engine/presets.py"
        or base in ("DefaultScalability.ini", "DefaultEngine.ini", "Atmosphere.json")
        or "MurimUserSettings" in path
        or "MurimAtmosphereProfile" in path
    )


def _stills_scope(paths: list[str], quick: bool) -> tuple[bool, bool, bool, bool]:
    stills_paths = []
    global_visual = False
    for path in paths:
        triggers_stills, is_global = _stills_impact(path)
        if triggers_stills:
            stills_paths.append(path)
            global_visual = global_visual or is_global
    expanded = bool(stills_paths) and not quick
    low = expanded and (global_visual or any(_low_parity_sensitive(path) for path in paths))
    lighting = expanded and (global_visual or any(RAIN_SENSITIVE_RE.search(path) for path in stills_paths))
    return bool(stills_paths), global_visual, low, lighting


def _build_domains(
    *,
    needs_build: bool,
    needs_cpp: bool,
    needs_inspect: bool,
    needs_walk: bool,
    needs_stills: bool,
    art_files: list[str],
) -> list[str]:
    domains: list[str] = []
    for flag, label in (
        (needs_build, "build"),
        (needs_cpp, "cpp-tests"),
        (needs_inspect, "inspect"),
        (needs_walk, "walk"),
        (needs_stills, "stills"),
        (bool(art_files), "art"),
    ):
        if flag:
            domains.append(label)
    return domains or ["non-game"]


def _build_reason(
    *,
    needs_playtest: bool,
    domains: list[str],
    cpp_filter: str,
    districts: list[str],
    global_visual: bool,
    needs_stills: bool,
) -> str:
    if not needs_playtest:
        return "Skipped playtest (no game runtime, C++, map, visual, or engine tool files changed)."
    parts = [", ".join(domains)]
    if cpp_filter:
        parts.append(f"cpp={cpp_filter}")
    if needs_stills:
        scope_tag = "global-visual" if global_visual else f"districts={','.join(districts)}"
        parts.append(scope_tag)
    return "Scoped playtest: " + "; ".join(parts) + "."


def is_heavy_cpp_scope(scope: dict[str, Any] | None) -> bool:
    """True when the scope executes full Murim or Hero runtime C++ tests (measured 6.5-8m on host)."""
    if not scope:
        return True
    if not scope.get("needsCppTests", False):
        return False
    tokens = {part.strip().lower() for part in str(scope.get("cppTestFilter") or "").split("+") if part.strip()}
    return not tokens or bool(tokens & HEAVY_CPP_TOKENS)


def needs_extended_playtest_budget(scope: dict[str, Any] | None) -> bool:
    """True when the playtest runs heavy C++ tests, Low-preset parity, or combined walk + extra lighting."""
    if not scope:
        return True
    if scope.get("quick"):
        return False
    return (
        is_heavy_cpp_scope(scope)
        or bool(scope.get("needsLowPreset"))
        or (bool(scope.get("needsWalk")) and bool(scope.get("extraLightingConditions")))
    )


def analyze_diff_scope(
    changed_files: Sequence[str] | None,
    *,
    quick: bool = False,
    configured_conditions: Sequence[str] = ("noon", "rain"),
    configured_lighting_conditions: Sequence[str] = ("dawn", "night"),
) -> dict[str, Any]:
    """Classify a set of changed repository paths into exact playtest and art-audit requirements."""
    configured = list(configured_conditions)
    paths = [norm for raw in (changed_files or ()) if (norm := normalize_path(raw))]
    if not paths:
        return {
            "needsPlaytest": True,
            "needsBuild": True,
            "needsCppTests": True,
            "cppTestFilter": "Murim",
            "needsInspect": True,
            "needsWalk": True,
            "needsStills": True,
            "needsArtAudit": True,
            "globalVisualChange": True,
            "stillsConditions": configured[:1 if quick else None],
            "needsLowPreset": not quick,
            "extraLightingConditions": [] if quick else list(configured_lighting_conditions),
            "changedDistricts": [],
            "artFiles": [],
            "domains": ["full"],
            "reason": "Full scope (no diff file list supplied).",
        }

    needs_build = any(path.startswith(("Source/", "Plugins/")) or path == "TheWindsOfMurim.uproject" for path in paths)
    needs_cpp, cpp_filter = _resolve_cpp_tests(paths)
    needs_inspect = any(_needs_inspect(path) for path in paths)
    needs_walk = any(_needs_walk(path) for path in paths)

    needs_stills, global_visual, needs_low, extra_lighting = _stills_scope(paths, quick)

    districts = changed_districts(paths)
    stills_conditions = configured if extra_lighting else configured[:1]
    needs_playtest = needs_build or needs_cpp or needs_inspect or needs_walk or needs_stills
    art_files = [path for path in paths if path.startswith(ART_FOLDERS)]
    needs_art_audit = needs_walk or needs_stills or bool(art_files)
    domains = _build_domains(
        needs_build=needs_build,
        needs_cpp=needs_cpp,
        needs_inspect=needs_inspect,
        needs_walk=needs_walk,
        needs_stills=needs_stills,
        art_files=art_files,
    )
    reason = _build_reason(
        needs_playtest=needs_playtest,
        domains=domains,
        cpp_filter=cpp_filter,
        districts=districts,
        global_visual=global_visual,
        needs_stills=needs_stills,
    )
    return {
        "needsPlaytest": needs_playtest,
        "needsBuild": needs_build,
        "needsCppTests": needs_cpp,
        "cppTestFilter": cpp_filter,
        "needsInspect": needs_inspect,
        "needsWalk": needs_walk,
        "needsStills": needs_stills,
        "needsArtAudit": needs_art_audit,
        "globalVisualChange": global_visual,
        "stillsConditions": stills_conditions if needs_stills else [],
        "needsLowPreset": needs_low,
        "extraLightingConditions": list(configured_lighting_conditions) if extra_lighting else [],
        "changedDistricts": districts,
        "artFiles": art_files,
        "domains": domains,
        "reason": reason,
    }


def touches_game_runtime(changed: Sequence[str]) -> bool:
    """True when any changed file affects the compiled game, C++ tests, map, visuals, or live playtest."""
    paths = [norm for raw in changed if (norm := normalize_path(raw))]
    return bool(paths) and bool(analyze_diff_scope(paths)["needsPlaytest"])
