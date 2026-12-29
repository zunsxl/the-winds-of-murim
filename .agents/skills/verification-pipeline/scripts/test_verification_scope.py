"""Tests for the deterministic diff-impact classifier (verification_scope.py)."""

from __future__ import annotations

import re
import sys
import unittest
from collections import defaultdict
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parents[3]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import verification_scope as scope_mod  # noqa: E402

DECLARED_RE = re.compile(r'IMPLEMENT_\w*AUTOMATION_TEST\w*\(\s*\w+\s*,\s*(?:\w+\s*,\s*)?"([^"]+)"([^)]*)\)')
INCLUDE_RE = re.compile(r'#include\s+"([^"]+)"')
JSON_LIT_RE = re.compile(r'([A-Za-z0-9_/]+\.json)')
GAME_ASSET_RE = re.compile(r'/Game/([A-Za-z0-9_/\-]+)')
SHARED_HUB_HEADERS = frozenset({
    "MurimGameMode.h",
    "MurimPlayerController.h",
    "MurimTimeWeatherSubsystem.h",
    "MurimConfigFileLoader.h",
    "MurimPlaytestHookSubsystem.h",
})


def _declared_nullrhi_tests() -> dict[str, list[str]]:
    by_file: dict[str, list[str]] = {}
    for path in sorted((REPO_ROOT / "Source").rglob("*.cpp")):
        text = path.read_text(encoding="utf-8", errors="replace")
        names = [name for name, flags in DECLARED_RE.findall(text) if "NonNullRHI" not in flags]
        if names:
            by_file[path.relative_to(REPO_ROOT).as_posix()] = names
    return by_file


def _filter_matches(pattern: str, all_names: set[str]) -> set[str]:
    parts = [part.strip().lower() for part in pattern.split("+") if part.strip()]
    return {name for name in all_names if any(part in name.lower() for part in parts)}


def _transitive_include_graph() -> dict[Path, set[Path]]:
    """Build transitive #include closure across all C++ headers/sources in Source/."""
    src = REPO_ROOT / "Source"
    all_files = [*src.rglob("*.h"), *src.rglob("*.cpp")]
    by_suffix: dict[str, list[Path]] = defaultdict(list)
    for fp in all_files:
        rel = fp.relative_to(src).as_posix()
        by_suffix[fp.name.lower()].append(fp)
        for marker in ("/Public/", "/Private/"):
            if marker in rel:
                by_suffix[rel.split(marker, 1)[1].lower()].append(fp)
    direct: dict[Path, set[Path]] = {}
    for fp in all_files:
        txt = fp.read_text(encoding="utf-8", errors="replace")
        deps: set[Path] = set()
        for inc in INCLUDE_RE.findall(txt):
            key = inc.replace("\\", "/").lower()
            for cand in by_suffix.get(key) or by_suffix.get(key.rsplit("/", 1)[-1], []):
                deps.add(cand)
        direct[fp] = deps
    closure: dict[Path, set[Path]] = {}
    for fp in all_files:
        seen: set[Path] = set()
        stack = list(direct.get(fp, ()))
        while stack:
            cur = stack.pop()
            if cur not in seen:
                seen.add(cur)
                stack.extend(direct.get(cur, ()))
        closure[fp] = seen
    return closure


class ScopeClassifierTests(unittest.TestCase):
    def test_empty_or_none_returns_full_scope(self) -> None:
        for raw in (None, [], ["", "   "]):
            with self.subTest(raw=raw):
                full = scope_mod.analyze_diff_scope(raw)
                self.assertEqual(
                    full,
                    {
                        "needsPlaytest": True,
                        "needsBuild": True,
                        "needsCppTests": True,
                        "cppTestFilter": "Murim",
                        "needsInspect": True,
                        "needsWalk": True,
                        "needsStills": True,
                        "needsArtAudit": True,
                        "globalVisualChange": True,
                        "stillsConditions": ["noon", "rain"],
                        "needsLowPreset": True,
                        "extraLightingConditions": ["dawn", "night"],
                        "changedDistricts": [],
                        "artFiles": [],
                        "domains": ["full"],
                        "reason": "Full scope (no diff file list supplied).",
                    },
                )
        quick_full = scope_mod.analyze_diff_scope([], quick=True, configured_conditions=("noon", "rain"))
        self.assertEqual(quick_full["stillsConditions"], ["noon"])
        self.assertFalse(quick_full["needsLowPreset"])
        self.assertEqual(quick_full["extraLightingConditions"], [])

    def test_non_game_changes_skip_playtest_and_art_audit(self) -> None:
        files = [
            "docs/README.md",
            ".agents/orchestrator.json",
            "quality-gates/run_gates.py",
            "tools/art/verify_release_notices.py",
        ]
        result = scope_mod.analyze_diff_scope(files)
        self.assertFalse(result["needsPlaytest"])
        self.assertFalse(result["needsBuild"])
        self.assertFalse(result["needsCppTests"])
        self.assertEqual(result["cppTestFilter"], "")
        self.assertFalse(result["needsInspect"])
        self.assertFalse(result["needsWalk"])
        self.assertFalse(result["needsStills"])
        self.assertFalse(result["needsLowPreset"])
        self.assertEqual(result["extraLightingConditions"], [])
        self.assertFalse(result["needsArtAudit"])
        self.assertEqual(result["stillsConditions"], [])
        self.assertEqual(result["artFiles"], [])
        self.assertFalse(scope_mod.touches_game_runtime(files))
        self.assertFalse(scope_mod.touches_game_runtime([]))
        self.assertFalse(scope_mod.is_heavy_cpp_scope(result))

    def test_source_art_only_skips_playtest_but_keeps_art_audit(self) -> None:
        files = [
            "ArtSource/Characters/Shuangjin/previews/HuaYan.png",
            "docs/references/visual-fidelity/street.webp",
            "docs/atlas/cities/shuangjin/README.md",
        ]
        result = scope_mod.analyze_diff_scope(files)
        self.assertFalse(result["needsPlaytest"])
        self.assertTrue(result["needsArtAudit"])
        self.assertEqual(result["artFiles"], files)
        self.assertFalse(scope_mod.touches_game_runtime(files))

    def test_domain_specific_cpp_and_data_filters(self) -> None:
        cases = (
            (
                "Source\\MurimCore\\Private\\MurimClockModel.cpp",
                ("MurimCore.Clock", "MurimCore.Weather", "MurimGame.Runtime", "MurimGame.UI", "Murim.Runtime.HeroCamera"),
                True, False, False, False,
            ),
            (
                "Source/MurimCore/Private/MurimRng.cpp",
                ("MurimCore.Rng", *scope_mod.TIME_WEATHER_WORLD_SUITES),
                True, False, False, False,
            ),
            (
                "Source/MurimCore/Private/MurimHeroLocomotionModel.cpp",
                ("MurimCore.Hero", "Murim.Runtime.Hero", "Murim.Runtime.HeroAnim", "Murim.Runtime.HeroCamera", "MurimGame.Runtime"),
                True, True, False, True,
            ),
            (
                "Content/Data/HeroCamera.json",
                ("MurimCore.HeroCamera", "Murim.Runtime.HeroCamera", "MurimGame.Runtime.Hero"),
                False, True, False, False,
            ),
            (
                "Content/Data/HeroAnimation.json",
                ("MurimCore.Hero", "Murim.Runtime.HeroAnim", "Murim.Runtime.HeroLegs"),
                False, True, False, False,
            ),
            (
                "Source/MurimGame/Private/Hero/MurimHeroAnimCore.cpp",
                ("MurimCore.Hero", "Murim.Runtime.Hero", "Murim.Runtime.HeroAnim"),
                True, True, False, True,
            ),
            (
                "Source/MurimGame/Private/Hero/MurimHeroAnimInstance.cpp",
                ("MurimCore.Hero", "Murim.Runtime.Hero", "Murim.Runtime.HeroAnim", "Murim.Runtime.HeroCamera"),
                True, True, False, True,
            ),
            (
                "Source/MurimCore/Private/MurimCityV3Validator.cpp",
                ("MurimCore.City", "MurimGame.Runtime", "MurimGame.VfxAssets"),
                True, False, False, False,
            ),
            (
                "Source/MurimGame/Private/Hero/MurimHeroSurface.cpp",
                ("Murim.Runtime.Hero", "Murim.Runtime.HeroAnim", "Murim.Runtime.HeroCamera", "MurimGame.Runtime.Hero"),
                True, True, False, True,
            ),
            (
                "Content/Characters/HuaYan/SK_HuaYan.uasset",
                ("Murim.Runtime.Hero", "Murim.Runtime.HeroAnim", "Murim.Runtime.HeroCamera", "MurimGame.Runtime.Hero"),
                False, True, False, True,
            ),
            (
                "Content/Core/M_MurimFoliage.uasset",
                ("MurimGame.Integration", "MurimGame.Runtime", "MurimGame.VfxAssets"),
                False, False, True, False,
            ),
            (
                "Source/MurimGame/Private/UI/MurimHudBarWidget.cpp",
                ("MurimGame.UI", "MurimGame.Integration", "MurimGame.Runtime"),
                True, True, False, False,
            ),
            (
                "Content/UI/WBP_Hud.uasset",
                ("MurimGame.UI", "MurimGame.Integration", "MurimGame.Runtime"),
                False, True, False, False,
            ),
            (
                "Content/Data/Crossings/SJ_Lots_D2_01.json",
                ("MurimCore.City", "MurimGame.Crossings", "MurimGame.Integration", "MurimGame.Runtime"),
                False, False, True, False,
            ),
        )
        for path, required_tokens, needs_build, needs_walk, needs_stills, is_heavy in cases:
            with self.subTest(path=path):
                result = scope_mod.analyze_diff_scope([path])
                self.assertTrue(result["needsPlaytest"])
                self.assertTrue(result["needsCppTests"])
                actual_tokens = set(result["cppTestFilter"].split("+"))
                for token in required_tokens:
                    self.assertIn(token, actual_tokens)
                self.assertEqual(result["needsBuild"], needs_build)
                self.assertEqual(result["needsWalk"], needs_walk)
                self.assertEqual(result["needsStills"], needs_stills)
                self.assertEqual(scope_mod.is_heavy_cpp_scope(result), is_heavy)
                self.assertTrue(scope_mod.touches_game_runtime([path]))

    def test_unmapped_content_and_plugins_fall_back_safely_to_playtest(self) -> None:
        for path in ("Content/Audio/SFX_Bell.uasset", "Content/Weapons/SW_Blade.uasset"):
            with self.subTest(path=path):
                res = scope_mod.analyze_diff_scope([path])
                self.assertTrue(res["needsPlaytest"])
                self.assertTrue(res["needsCppTests"])
                self.assertEqual(res["cppTestFilter"], "Murim")
                self.assertTrue(res["needsWalk"])
                self.assertTrue(res["needsStills"])
                self.assertTrue(res["globalVisualChange"])
                self.assertTrue(res["needsArtAudit"])
                self.assertTrue(scope_mod.touches_game_runtime([path]))

        plugin = scope_mod.analyze_diff_scope(["Plugins/MurimTooling/Source/Plugin.cpp"])
        self.assertTrue(plugin["needsPlaytest"])
        self.assertTrue(plugin["needsBuild"])
        self.assertTrue(plugin["needsCppTests"])
        self.assertEqual(plugin["cppTestFilter"], "Murim")
        self.assertTrue(plugin["needsWalk"])
        self.assertTrue(plugin["needsStills"])
        self.assertTrue(scope_mod.is_heavy_cpp_scope(plugin))
        self.assertTrue(scope_mod.touches_game_runtime(["Plugins/MurimTooling/Source/Plugin.cpp"]))

    def test_safe_fallbacks_always_run_full_murim_suite(self) -> None:
        fallback_paths = (
            "Source/MurimCore/Public/MurimTypes.h",
            "Source/MurimCore/Public/MurimCoreTypes.h",
            "Source/MurimCore/Public/MurimHeroTypes.h",
            "Source/MurimCore/Private/MurimConfigValidator.cpp",
            "Source/MurimCore/Private/MurimMotionModel.cpp",
            "Source/MurimCore/Private/MurimShelterGrid.cpp",
            "Source/MurimCore/Private/MurimCrossingsValidator.cpp",
            "Source/MurimGame/Private/Core/MurimTimeWeatherSubsystem.cpp",
            "Source/MurimGame/Private/Hero/MurimHeroCharacter.cpp",
            "Source/MurimGame/Private/Settings/MurimUserSettings.cpp",
            "Source/MurimGame/Public/Core/MurimConstants.h",
            "Source/MurimGame/MurimGame.Build.cs",
            "Source/TheWindsOfMurim.Target.cs",
            "Config/DefaultGame.ini",
            "TheWindsOfMurim.uproject",
            "Source/MurimGame/Private/Core/MurimGameMode.cpp",
            "Source/MurimGame/Private/Camera/MurimPlayerController.cpp",
            "Source/MurimEditor/Private/MurimCityAssemblyLibrary.cpp",
            "tools/shuangjin/engine/tests.py",
            "Source/MurimCore/Private/MurimUnmappedSystem.cpp",
            "Content/Data/ClockConfig.json",
        )
        for path in fallback_paths:
            with self.subTest(path=path):
                result = scope_mod.analyze_diff_scope([path])
                self.assertTrue(result["needsCppTests"])
                self.assertEqual(result["cppTestFilter"], "Murim")
                self.assertTrue(scope_mod.is_heavy_cpp_scope(result))

        mixed = scope_mod.analyze_diff_scope([
            "Source/MurimCore/Private/MurimCityV3Validator.cpp",
            "Source/MurimGame/Public/Core/MurimConstants.h",
        ])
        self.assertEqual(mixed["cppTestFilter"], "Murim")

    def test_visual_district_localization_and_conditions(self) -> None:
        dry = scope_mod.analyze_diff_scope(["Staging/Crossings/Placements/dressing_D1.json"])
        self.assertTrue(dry["needsInspect"])
        self.assertFalse(dry["needsWalk"])
        self.assertTrue(dry["needsStills"])
        self.assertFalse(dry["globalVisualChange"])
        self.assertEqual(dry["changedDistricts"], ["D1"])
        self.assertEqual(dry["stillsConditions"], ["noon"])
        self.assertFalse(dry["needsLowPreset"])
        self.assertEqual(dry["extraLightingConditions"], [])

        wet = scope_mod.analyze_diff_scope(["Content/Data/Crossings/SJ_Cover_D1_01.json"])
        self.assertTrue(wet["needsStills"])
        self.assertFalse(wet["globalVisualChange"])
        self.assertEqual(wet["stillsConditions"], ["noon", "rain"])
        self.assertFalse(wet["needsLowPreset"])
        self.assertEqual(wet["extraLightingConditions"], ["dawn", "night"])

        wet_quick = scope_mod.analyze_diff_scope(["Content/Data/Crossings/SJ_Cover_D1_01.json"], quick=True)
        self.assertEqual(wet_quick["stillsConditions"], ["noon"])
        self.assertFalse(wet_quick["needsLowPreset"])
        self.assertEqual(wet_quick["extraLightingConditions"], [])

        for global_path in (
            "Content/Data/Crossings/Atmosphere.json",
            "Content/Materials/M_Stone.uasset",
            "Content/Core/MPC_MurimWorldState.uasset",
            "Content/VFX/Crossings/NS_Rain.uasset",
            "Content/Environment/Lighting/Sky.uasset",
            "Config/DefaultEngine.ini",
            "Config/DefaultScalability.ini",
            "tools/shuangjin/engine/capture.py",
            "tools/shuangjin/engine/views.py",
            "tools/shuangjin/engine/district_views.py",
            "Source/MurimGame/Private/Core/MurimAtmosphereProfile.cpp",
            "Content/Maps/L_ShuangjinCrossings.umap",
            "Staging/Crossings/Placements/shared_bridges.json",
        ):
            with self.subTest(path=global_path):
                res = scope_mod.analyze_diff_scope([global_path])
                self.assertTrue(res["needsStills"])
                self.assertTrue(res["globalVisualChange"])
                self.assertEqual(res["stillsConditions"], ["noon", "rain"])
                self.assertTrue(res["needsLowPreset"])
                self.assertEqual(res["extraLightingConditions"], ["dawn", "night"])
                quick = scope_mod.analyze_diff_scope([global_path], quick=True)
                self.assertFalse(quick["needsLowPreset"])
                self.assertEqual(quick["extraLightingConditions"], [])

    def test_low_parity_uses_entire_diff_but_lighting_only_uses_stills_paths(self) -> None:
        dry = "Staging/Crossings/Placements/dressing_D1.json"
        dry_with_doc = scope_mod.analyze_diff_scope([dry, "docs/rain.md"])
        self.assertTrue(dry_with_doc["needsStills"])
        self.assertFalse(dry_with_doc["needsLowPreset"])
        self.assertEqual(dry_with_doc["extraLightingConditions"], [])

        settings_test = "Source/MurimGame/Private/Tests/Runtime/MurimUserSettingsTests.cpp"
        mixed = scope_mod.analyze_diff_scope([dry, settings_test, "docs/rain.md"])
        self.assertTrue(mixed["needsLowPreset"])
        self.assertEqual(mixed["extraLightingConditions"], [])
        self.assertFalse(scope_mod.analyze_diff_scope([dry, settings_test], quick=True)["needsLowPreset"])

    def test_standalone_settings_and_stills_tools_trigger_stills_and_low_parity(self) -> None:
        for settings_path in (
            "Source/MurimGame/Private/Settings/MurimUserSettings.cpp",
            "Source/MurimGame/Public/Settings/MurimUserSettings.h",
        ):
            with self.subTest(path=settings_path):
                res = scope_mod.analyze_diff_scope([settings_path])
                self.assertTrue(res["needsBuild"])
                self.assertTrue(res["needsCppTests"])
                self.assertEqual(res["cppTestFilter"], "Murim")
                self.assertTrue(res["needsPlaytest"])
                self.assertTrue(res["needsStills"])
                self.assertTrue(res["globalVisualChange"])
                self.assertTrue(res["needsLowPreset"])
                self.assertEqual(res["stillsConditions"], ["noon", "rain"])
                self.assertEqual(res["extraLightingConditions"], ["dawn", "night"])
                self.assertTrue(scope_mod.touches_game_runtime([settings_path]))
                quick = scope_mod.analyze_diff_scope([settings_path], quick=True)
                self.assertTrue(quick["needsPlaytest"])
                self.assertTrue(quick["needsStills"])
                self.assertFalse(quick["needsLowPreset"])
                self.assertEqual(quick["extraLightingConditions"], [])

        for tool_path in (
            "tools/shuangjin/engine/presets.py",
            "tools/shuangjin/engine/recover.py",
            "tools/shuangjin/engine/audit_evidence.py",
        ):
            with self.subTest(path=tool_path):
                res = scope_mod.analyze_diff_scope([tool_path])
                self.assertFalse(res["needsBuild"])
                self.assertFalse(res["needsCppTests"])
                self.assertTrue(res["needsPlaytest"])
                self.assertTrue(res["needsStills"])
                self.assertTrue(res["globalVisualChange"])
                self.assertTrue(res["needsLowPreset"])
                self.assertEqual(res["stillsConditions"], ["noon", "rain"])
                self.assertEqual(res["extraLightingConditions"], ["dawn", "night"])
                self.assertTrue(res["needsArtAudit"])
                self.assertTrue(scope_mod.touches_game_runtime([tool_path]))
                quick = scope_mod.analyze_diff_scope([tool_path], quick=True)
                self.assertTrue(quick["needsPlaytest"])
                self.assertTrue(quick["needsStills"])
                self.assertFalse(quick["needsLowPreset"])
                self.assertEqual(quick["extraLightingConditions"], [])

    def test_needs_extended_playtest_budget(self) -> None:
        self.assertTrue(scope_mod.needs_extended_playtest_budget(None))
        self.assertTrue(scope_mod.needs_extended_playtest_budget({}))

        for label, paths in (
            ("heavy_cpp", ["Source/MurimCore/Private/MurimHeroLocomotionModel.cpp"]),
            ("atmosphere_json", ["Content/Data/Crossings/Atmosphere.json"]),
            ("city_map", ["Content/Maps/L_ShuangjinCrossings.umap"]),
            ("user_settings", ["Source/MurimGame/Private/Settings/MurimUserSettings.cpp"]),
            ("presets_tool", ["tools/shuangjin/engine/presets.py"]),
            (
                "walk_plus_extra_lighting",
                ["Source/MurimGame/Private/UI/MurimHudBarWidget.cpp", "Content/Data/Crossings/SJ_Cover_D1_01.json"],
            ),
        ):
            with self.subTest(extended=label):
                scope = scope_mod.analyze_diff_scope(paths)
                self.assertTrue(scope_mod.needs_extended_playtest_budget(scope))
                self.assertFalse(scope_mod.needs_extended_playtest_budget({**scope, "quick": True}))

        for label, scope in (
            ("quick_flag_only", {"quick": True}),
            ("quick_atmosphere", scope_mod.analyze_diff_scope(["Content/Data/Crossings/Atmosphere.json"], quick=True)),
            ("quick_city_map", scope_mod.analyze_diff_scope(["Content/Maps/L_ShuangjinCrossings.umap"], quick=True)),
            ("doc_only", scope_mod.analyze_diff_scope(["docs/README.md"])),
            ("dry_district", scope_mod.analyze_diff_scope(["Staging/Crossings/Placements/dressing_D1.json"])),
            ("ui_only", scope_mod.analyze_diff_scope(["Source/MurimGame/Private/UI/MurimHudBarWidget.cpp"])),
        ):
            with self.subTest(compact=label):
                self.assertFalse(scope_mod.needs_extended_playtest_budget(scope))

    def test_lighting_conditions_follow_configured_order(self) -> None:
        for paths in (None, ["Content/Data/Crossings/SJ_Cover_D1_01.json"], ["Config/DefaultEngine.ini"]):
            with self.subTest(paths=paths):
                result = scope_mod.analyze_diff_scope(paths, configured_lighting_conditions=("night", "mist"))
                self.assertEqual(result["extraLightingConditions"], ["night", "mist"])
                disabled = scope_mod.analyze_diff_scope(paths, configured_lighting_conditions=())
                self.assertEqual(disabled["extraLightingConditions"], [])
                self.assertEqual(disabled["stillsConditions"], ["noon", "rain"])

    def test_changed_districts_excludes_character_paths(self) -> None:
        paths = [
            "Staging/Crossings/Placements/dressing_D1.json",
            "Content/Shuangjin/D6/SM_Shrine.uasset",
            "ArtSource/Characters/Shuangjin/previews/D4.webp",
            "docs/ID42.md",
        ]
        self.assertEqual(scope_mod.changed_districts(paths), ["D1", "D6"])

    def test_every_declared_cpp_test_file_in_repo_is_covered_without_dead_tokens(self) -> None:
        by_file = _declared_nullrhi_tests()
        all_names = {name for names in by_file.values() for name in names}
        self.assertGreaterEqual(len(all_names), 150)

        for rel_path, expected_names in by_file.items():
            with self.subTest(file=rel_path):
                result = scope_mod.analyze_diff_scope([rel_path])
                self.assertTrue(result["needsCppTests"])
                matched = _filter_matches(result["cppTestFilter"], all_names)
                missing = set(expected_names) - matched
                self.assertEqual(missing, set(), f"{rel_path} filter {result['cppTestFilter']!r} missed {missing}")

        for source_file in sorted((REPO_ROOT / "Source").rglob("*")):
            if not source_file.is_file():
                continue
            rel = source_file.relative_to(REPO_ROOT).as_posix()
            result = scope_mod.analyze_diff_scope([rel])
            self.assertTrue(result["needsBuild"], rel)
            self.assertTrue(result["needsCppTests"], rel)
            for token in result["cppTestFilter"].split("+"):
                self.assertTrue(
                    _filter_matches(token, all_names),
                    f"Dead filter token {token!r} for {rel}",
                )

    def test_every_production_header_and_json_covers_all_transitive_cpp_tests(self) -> None:
        """Static proof against the live C++ codebase: no production header or Content/Data JSON omits a dependent test."""
        by_file = _declared_nullrhi_tests()
        all_names = {name for names in by_file.values() for name in names}
        closure = _transitive_include_graph()

        # Verify every production header (and its paired .cpp) covers all NullRHI tests that transitively #include it.
        src = REPO_ROOT / "Source"
        for header in sorted(src.rglob("*.h")):
            if "Tests" in header.parts:
                continue
            dependent_tests: set[str] = set()
            for rel_test, names in by_file.items():
                if header in closure.get(REPO_ROOT / rel_test, ()):
                    dependent_tests.update(names)
            if not dependent_tests:
                continue
            rel_h = header.relative_to(REPO_ROOT).as_posix()
            candidates = [rel_h]
            paired_cpp = Path(rel_h.replace("/Public/", "/Private/")).with_suffix(".cpp")
            if (REPO_ROOT / paired_cpp).is_file():
                candidates.append(paired_cpp.as_posix())
            for prod_path in candidates:
                with self.subTest(prod=prod_path):
                    result = scope_mod.analyze_diff_scope([prod_path])
                    matched = _filter_matches(result["cppTestFilter"], all_names)
                    missing = dependent_tests - matched
                    self.assertEqual(
                        missing, set(),
                        f"{prod_path} filter {result['cppTestFilter']!r} omitted transitive tests: {sorted(missing)[:6]}",
                    )

        # Verify every shipped Content/Data JSON referenced by any C++ test selects all tests that load it.
        json_dependents: dict[str, set[str]] = defaultdict(set)
        for rel_test, names in by_file.items():
            txt = (REPO_ROOT / rel_test).read_text(encoding="utf-8", errors="replace")
            for lit in JSON_LIT_RE.findall(txt):
                for candidate in (lit, f"Content/{lit}", f"Content/Data/{lit}", f"Content/Data/Crossings/{lit}"):
                    if (REPO_ROOT / candidate).is_file():
                        json_dependents[candidate].update(names)
        self.assertIn("Content/Data/HeroCamera.json", json_dependents)
        for json_path, dependent_tests in sorted(json_dependents.items()):
            with self.subTest(json=json_path):
                result = scope_mod.analyze_diff_scope([json_path])
                matched = _filter_matches(result["cppTestFilter"], all_names)
                missing = dependent_tests - matched
                self.assertEqual(
                    missing, set(),
                    f"{json_path} filter {result['cppTestFilter']!r} omitted dependent tests: {sorted(missing)[:6]}",
                )

    def test_direct_cpp_callers_and_game_asset_references_are_covered(self) -> None:
        """Static proof covering direct production .cpp callers (excluding SHARED_HUB_HEADERS) AND /Game/ asset references."""
        by_file = _declared_nullrhi_tests()
        all_names = {name for names in by_file.values() for name in names}
        src = REPO_ROOT / "Source"
        all_files = [*src.rglob("*.h"), *src.rglob("*.cpp")]
        by_suffix: dict[str, list[Path]] = defaultdict(list)
        for fp in all_files:
            rel = fp.relative_to(src).as_posix()
            by_suffix[fp.name.lower()].append(fp)
            for marker in ("/Public/", "/Private/"):
                if marker in rel:
                    by_suffix[rel.split(marker, 1)[1].lower()].append(fp)
        direct_inc: dict[Path, set[Path]] = {}
        for fp in all_files:
            deps: set[Path] = set()
            for inc in INCLUDE_RE.findall(fp.read_text(encoding="utf-8", errors="replace")):
                key = inc.replace("\\", "/").lower()
                for cand in by_suffix.get(key) or by_suffix.get(key.rsplit("/", 1)[-1], []):
                    deps.add(cand)
            direct_inc[fp] = deps

        # 1. Every direct production .cpp caller of a production header H must have its directly-tested suites covered.
        for header in sorted(src.rglob("*.h")):
            if "Tests" in header.parts:
                continue
            rel_h = header.relative_to(REPO_ROOT).as_posix()
            filt = scope_mod.analyze_diff_scope([rel_h])["cppTestFilter"]
            if filt == "Murim":
                continue
            covered = _filter_matches(filt, all_names)
            for cpp in all_files:
                if cpp.suffix != ".cpp" or "Tests" in cpp.parts or header not in direct_inc[cpp]:
                    continue
                caller_h = Path(cpp.as_posix().replace("/Private/", "/Public/")).with_suffix(".h")
                if not caller_h.is_file() or caller_h.name in SHARED_HUB_HEADERS:
                    continue
                for rel_test, names in by_file.items():
                    if caller_h in direct_inc[REPO_ROOT / rel_test]:
                        missing = set(names) - covered
                        self.assertEqual(
                            missing, set(),
                            f"{rel_h} (filter={filt!r}) via caller {caller_h.name} missed: {sorted(missing)[:4]}",
                        )

        # 2. Every /Game/... asset path referenced by any C++ automation test selects every test in that test file.
        asset_dependents: dict[str, set[str]] = defaultdict(set)
        for rel_test, names in by_file.items():
            txt = (REPO_ROOT / rel_test).read_text(encoding="utf-8", errors="replace")
            for raw_ref in GAME_ASSET_RE.findall(txt):
                asset_path = f"Content/{raw_ref}Sample.uasset" if raw_ref.endswith("/") else f"Content/{raw_ref}.uasset"
                asset_dependents[asset_path].update(names)
        self.assertIn("Content/Characters/HuaYan/SK_HuaYan.uasset", asset_dependents)
        self.assertIn("Content/Core/M_MurimFoliage.uasset", asset_dependents)
        for asset_path, dependent_tests in sorted(asset_dependents.items()):
            with self.subTest(asset=asset_path):
                res = scope_mod.analyze_diff_scope([asset_path])
                self.assertTrue(res["needsCppTests"], f"{asset_path} must trigger C++ tests")
                matched = _filter_matches(res["cppTestFilter"], all_names)
                missing = dependent_tests - matched
                self.assertEqual(
                    missing, set(),
                    f"{asset_path} filter {res['cppTestFilter']!r} omitted dependent tests: {sorted(missing)[:6]}",
                )


if __name__ == "__main__":
    unittest.main()
