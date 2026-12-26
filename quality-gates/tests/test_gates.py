"""Comprehensive deterministic tests for all seven The Winds of Murim (Unreal Engine 5) quality gates and CLI runner."""

from __future__ import annotations

import json
import math
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gates.art_inventory_gate import run_art_inventory_gate
from gates.art_quality_gate import parse_art_contract, run_art_quality_gate, ue_asset_path_for
from gates.code_quality_gate import run_code_quality_gate
from gates.common import (
    EXIT_BLOCKED,
    EXIT_FAIL,
    EXIT_PASS,
    expand_prefixed_ids,
    extract_cpp_methods,
    is_test_file,
    strip_cpp_comments_and_strings,
)
from gates.correctness_maintainability_gate import run_correctness_maintainability_gate
from gates.product_spec_gate import run_product_spec_gate
from gates.requirements_architecture_gate import run_requirements_architecture_gate
from gates.security_privacy_gate import run_security_privacy_gate


VALID_PRODUCT_SPEC = """# The Winds of Murim v0.2.0 · Sample spec

**Status:** Approved

**Release goal.** A player can meditate at a shrine and observe a visual aura change.

## Features

| ID | Feature |
|---|---|
| F-01 | Shrine meditation |

## Controls

| ID | Input | Expected behavior |
|---|---|---|
| CE-1 | Press E near shrine | Start meditating and display the aura. |

## Edge cases

| ID | Situation | What the player experiences |
|---|---|---|
| EC-1 | Moving while meditating | Meditation cancels immediately and the aura hides. |

## Art requirements

| ID | Item | Purpose · features | Variants (count) | Disposition | Direction |
|---|---|---|---|---|---|
| ART-001 | Shrine aura | Visual feedback · F-01 | 2 states (idle, active) | New | A · pale jade glow |

### ART-001 · Shrine aura

- **Variants (2):** idle ring, active pulse.
- **Visual requirements:** readable over stone and grass at default zoom.
- **Acceptance:** release check 1 passes.

### Areas that need no art

| Area | Reason |
|---|---|
| Characters | Reuses existing disciple models. |

## Release acceptance

1. **Meditate at shrine.** Stand near the shrine, press E, observe the aura, then move to cancel it.

## Out of scope

- Combat interruptions

## Open questions

None.
"""


VALID_TECH_SPEC = """# The Winds of Murim v0.2.0 · Technical spec

| | |
|---|---|
| Product spec | [v0.2.0](v0.2.0.md) |
| Implementation baseline | `1234567` |

## 1. Overview

Pure `MurimCore` meditation state machine and `MurimGame` aura component. No networking or save games.
Logs record only event names and no local paths or personal data.
Tunable data lives in `Content/Data/shrine.json` (max 64 KiB, `schemaVersion` 1, fallback to defaults on malformed files).
Developer controls are gated behind `-devlog` and compiled out of Shipping builds.

## 2. Art delivery contracts

### 2.1 ART-001 Shrine aura (integration ARCH-002)

- Path: `ArtSource/Shrine/T_Shrine_Aura.png`, 512x512 RGBA PNG.

## 3. Implementation tickets

| ID | Title | Scope and contract | Depends on | ACs | Checks |
|---|---|---|---|---|---|
| ARCH-001 | Core meditation rules | `Source/MurimCore/Shrine/` | None | F-01, CE-1, EC-1 | T-CORE-01 |
| ARCH-002 | Aura component | `Source/MurimGame/Shrine/`, §2.1 | ARCH-001 | F-01, RC-1 | T-ENG-01, T-ART-01 |

**Execution plan.**

| Group | Tickets | Parallel | Notes |
|---|---|---|---|
| 1 | ARCH-001 | — | Foundation in `Source/MurimCore/Shrine/`. |
| 2 | ARCH-002 | — | Depends on ARCH-001 in `Source/MurimGame/Shrine/`. |

## 4. Test plan

### 4.1 Acceptance-criterion coverage

| Product AC | Spec | Ticket | Checks |
|---|---|---|---|
| F-01, CE-1, EC-1 | §1 | ARCH-001 | T-CORE-01 |
| RC-1 | §2.1 | ARCH-002 | T-ENG-01, T-ART-01, PT-1 |

### 4.2 Core tests

| ID | Setup | Expected |
|---|---|---|
| T-CORE-01 | Start and cancel meditation | State toggles cleanly. |

### 4.3 Engine tests

| ID | Setup | Expected |
|---|---|---|
| T-ENG-01 | Press E and move | Aura toggles. |
| T-ART-01 | Check ART-001 | File and import readiness valid. |

### 4.4 Automated playtests

| ID | Release check | Kind | Scenario | Pass | Evidence |
|---|---|---|---|---|---|
| PT-1 | RC-1 | Capture | Press E beside the shrine on stone and on grass at the default view. | Aura visible and distinct in both captures (Designer review). | Screenshots |

## 5. Version

`Config/DefaultGame.ini` `ProjectVersion=0.2.0`

## 6. Risks and technical decisions

| Topic | Decision |
|---|---|
| Logs | Omit user paths and machine names. |
"""


def _write(repo: Path, rel: str, text: str) -> Path:
    fp = repo / rel
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(text, encoding="utf-8")
    return fp


CORE_BUILD_CS_OK = """using UnrealBuildTool;

public class MurimCore : ModuleRules
{
    public MurimCore(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        bWarningsAsErrors = true;
        PublicDependencyModuleNames.AddRange(new string[] { "Core" });
    }
}
"""

GAME_BUILD_CS_OK = """using UnrealBuildTool;

public class MurimGame : ModuleRules
{
    public MurimGame(ReadOnlyTargetRules Target) : base(Target)
    {
        PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "MurimCore" });
        if (Target.bBuildEditor)
        {
            PrivateDependencyModuleNames.Add("UnrealEd");
        }
    }
}
"""


class TestIdExpansion(unittest.TestCase):
    def test_expand_ranges_and_shorthand(self) -> None:
        self.assertEqual(
            expand_prefixed_ids("T-CORE-01–03, 09, 14 (camera), 15", "T-CORE"),
            {"T-CORE-01", "T-CORE-02", "T-CORE-03", "T-CORE-09", "T-CORE-14", "T-CORE-15"},
        )
        self.assertEqual(
            expand_prefixed_ids("CE-1–CE-4", "CE"),
            {"CE-1", "CE-2", "CE-3", "CE-4"},
        )
        self.assertEqual(
            expand_prefixed_ids("ARCH-001–003", "ARCH"),
            {"ARCH-001", "ARCH-002", "ARCH-003"},
        )


class TestCppParsing(unittest.TestCase):
    SOURCE = r"""#include "MurimUnit.h"
// void Commented(int A) { if (A) {} }
static const TCHAR* Brace = TEXT("{ not a block }");
static const char* Raw = R"json({"a": {"b": 1}})json";
constexpr int64 Big = 1'000'000;

AMurimUnit::AMurimUnit(const FObjectInitializer& Init)
    : Super(Init)
    , Speed(1.0f)
{
    PrimaryActorTick.bCanEverTick = true;
}

void AMurimUnit::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    auto Pick = [this](int32 X) { return X > 0 ? X : -X; };
    for (int32 I = 0; I < 3; ++I)
    {
        if (I == 1 && DeltaTime > 0.f)
        {
            Speed += Pick(I);
        }
    }
}

template <typename T>
T Murim::Lerp(const T& A, const T& B, float Alpha) const
{
    return A + (B - A) * Alpha;
}

bool UMurimSubsystem::Route(int32 A, int32 B, int32 C, int32 D, int32 E, TFunction<void(int32)> F) override
{
    return A || B;
}
"""

    def test_strip_keeps_lines_and_blanks_strings_comments_raw_strings(self) -> None:
        cleaned = strip_cpp_comments_and_strings(self.SOURCE)
        self.assertEqual(cleaned.count("\n"), self.SOURCE.count("\n"))
        self.assertNotIn("Commented", cleaned)
        self.assertNotIn("not a block", cleaned)
        self.assertNotIn('"b"', cleaned)
        self.assertIn("1 000 000", cleaned)

    def test_extract_functions_with_ctor_init_lists_lambdas_and_templates(self) -> None:
        methods = {m.qualified_name: m for m in extract_cpp_methods(self.SOURCE)}
        self.assertEqual(
            set(methods),
            {"AMurimUnit::AMurimUnit", "AMurimUnit::Tick", "Murim::Lerp", "UMurimSubsystem::Route"},
        )
        tick = methods["AMurimUnit::Tick"]
        self.assertEqual(tick.name, "Tick")
        self.assertEqual(tick.param_count, 1)
        self.assertEqual(tick.start_line, 14)
        # for + if + && + lambda ternary
        self.assertEqual(tick.complexity, 5)
        self.assertEqual(tick.max_nesting, 2)
        self.assertEqual(methods["UMurimSubsystem::Route"].param_count, 6)
        self.assertEqual(methods["AMurimUnit::AMurimUnit"].param_count, 1)

    def test_test_file_detection(self) -> None:
        self.assertTrue(is_test_file("Source/MurimCore/Private/Tests/RngTests.cpp"))
        self.assertTrue(is_test_file("Source/MurimGame/Private/ShrineSpec.cpp"))
        self.assertFalse(is_test_file("Source/MurimCore/Private/Contest.cpp"))


class TestProductSpecGate(unittest.TestCase):
    def test_valid_spec_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "docs" / "specs" / "v0.2.0.md"
            spec.parent.mkdir(parents=True)
            spec.write_text(VALID_PRODUCT_SPEC, encoding="utf-8")
            (repo / "docs" / "decisions.md").write_text("# Decisions\n## v0.2.0\nApproved.\n", encoding="utf-8")

            report = run_product_spec_gate(spec, repo)
            self.assertEqual(report.decision, "PASS", report.to_markdown())
            self.assertEqual(report.exit_code, EXIT_PASS)

    def test_detects_placeholders_dups_impl_leaks_and_dangling_art(self) -> None:
        bad_spec = VALID_PRODUCT_SPEC.replace("Press E near shrine", "Press E etc. TBD").replace(
            "Meditation cancels immediately", "Uses an AActor in Source/MurimCore/Shrine.cpp and ART-999"
        )
        # Add duplicate ID
        bad_spec = bad_spec.replace("| F-01 | Shrine meditation |", "| F-01 | Shrine meditation |\n| F-01 | Duplicate |")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "v0.2.0.md"
            spec.write_text(bad_spec, encoding="utf-8")

            report = run_product_spec_gate(spec, repo)
            self.assertEqual(report.decision, "FAIL")
            self.assertEqual(report.exit_code, EXIT_FAIL)
            checks = {f.check_id for f in report.findings}
            self.assertTrue({"PS-2", "PS-3", "PS-4", "PS-5", "PS-7"}.issubset(checks), checks)

    def test_acceptance_must_not_need_a_human_judge(self) -> None:
        bad = VALID_PRODUCT_SPEC.replace(
            "- **Acceptance:** release check 1 passes.", "- **Acceptance:** the aura looks good to a tester."
        ).replace(
            "observe the aura, then move to cancel it.", "and confirm the meditation feels right."
        )
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "v0.2.0.md"
            spec.write_text(bad, encoding="utf-8")
            report = run_product_spec_gate(spec, Path(tmp))
            self.assertEqual(report.decision, "FAIL")
            ps9 = [f for f in report.findings if f.check_id == "PS-9"]
            self.assertEqual(len(ps9), 2, report.to_markdown())
            self.assertEqual({c.check_id: c.status for c in report.checks}["PS-9"], "FAIL")

    def test_missing_file_is_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report = run_product_spec_gate(Path(tmp) / "missing.md", Path(tmp))
            self.assertEqual(report.decision, "BLOCKED")
            self.assertEqual(report.exit_code, EXIT_BLOCKED)


class TestArtInventoryGate(unittest.TestCase):
    def test_valid_inventory_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "v0.2.0.md"
            spec.write_text(VALID_PRODUCT_SPEC, encoding="utf-8")
            report = run_art_inventory_gate(spec, repo)
            self.assertEqual(report.decision, "PASS", report.to_markdown())

    def test_detects_vague_counts_unresolved_direction_and_forbidden_source(self) -> None:
        bad = VALID_PRODUCT_SPEC.replace("2 states (idle, active)", "several states, etc.").replace(
            "A · pale jade glow", "TBD"
        ).replace(
            "readable over stone and grass at default zoom.", "ship directly from docs/references/ref.png"
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "v0.2.0.md"
            spec.write_text(bad, encoding="utf-8")
            report = run_art_inventory_gate(spec, repo)
            self.assertEqual(report.decision, "FAIL")
            checks = {f.check_id for f in report.findings}
            self.assertTrue({"AI-3", "AI-5", "AI-7"}.issubset(checks), checks)
            self.assertTrue(any(f.severity == "CRITICAL" for f in report.findings))

    def test_reuse_resolves_game_package_paths(self) -> None:
        reuse = VALID_PRODUCT_SPEC.replace(
            "| 2 states (idle, active) | New |", "| 2 states (idle, active) | Reuse `/Game/Shrine/T_Shrine_Aura` |"
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "v0.2.0.md"
            spec.write_text(reuse, encoding="utf-8")
            report = run_art_inventory_gate(spec, repo)
            self.assertTrue(any(f.check_id == "AI-4" for f in report.findings), report.to_markdown())
            (repo / "Content" / "Shrine").mkdir(parents=True)
            (repo / "Content" / "Shrine" / "T_Shrine_Aura.uasset").write_bytes(b"\x00")
            report = run_art_inventory_gate(spec, repo)
            self.assertFalse(any(f.check_id == "AI-4" for f in report.findings), report.to_markdown())


class TestRequirementsArchitectureGate(unittest.TestCase):
    def test_valid_tech_spec_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            specs_dir = repo / "docs" / "specs"
            specs_dir.mkdir(parents=True)
            prod = specs_dir / "v0.2.0.md"
            tech = specs_dir / "v0.2.0-technical-spec.md"
            prod.write_text(VALID_PRODUCT_SPEC, encoding="utf-8")
            tech.write_text(VALID_TECH_SPEC, encoding="utf-8")

            report = run_requirements_architecture_gate(tech, prod, repo, check_git=False)
            self.assertEqual(report.decision, "PASS", report.to_markdown())

    def test_auto_detects_sibling_product_spec_for_technical_spec_and_proto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            specs_dir = repo / "docs" / "specs"
            specs_dir.mkdir(parents=True)
            (specs_dir / "v0.2.0.md").write_text(VALID_PRODUCT_SPEC, encoding="utf-8")
            tech = specs_dir / "v0.2.0-technical-spec.md"
            tech.write_text(VALID_TECH_SPEC, encoding="utf-8")

            report = run_requirements_architecture_gate(tech, None, repo, check_git=False)
            self.assertEqual(report.decision, "PASS", report.to_markdown())

            # Tier 1 Greybox prototype naming (-proto-technical-spec.md -> -proto.md)
            proto_prod = specs_dir / "v0.2.0-proto.md"
            proto_tech = specs_dir / "v0.2.0-proto-technical-spec.md"
            proto_prod.write_text(VALID_PRODUCT_SPEC, encoding="utf-8")
            proto_tech.write_text(VALID_TECH_SPEC.replace("v0.2.0.md", "v0.2.0-proto.md"), encoding="utf-8")
            proto_report = run_requirements_architecture_gate(proto_tech, None, repo, check_git=False)
            self.assertEqual(proto_report.decision, "PASS", proto_report.to_markdown())

            # Legacy -technical.md naming remains supported
            legacy = specs_dir / "v0.2.0-technical.md"
            legacy.write_text(VALID_TECH_SPEC, encoding="utf-8")
            legacy_report = run_requirements_architecture_gate(legacy, None, repo, check_git=False)
            self.assertEqual(legacy_report.decision, "PASS", legacy_report.to_markdown())

    def test_detects_cycle_untraced_ac_missing_check_and_parallel_overlap(self) -> None:
        bad_tech = (
            VALID_TECH_SPEC
            .replace("| ARCH-001 | Core meditation rules | `Source/MurimCore/Shrine/` | None | F-01, CE-1, EC-1 | T-CORE-01 |",
                     "| ARCH-001 | Core meditation rules | `Source/MurimCore/Shrine/` | ARCH-002 | F-01, CE-1 | T-CORE-01, T-CORE-99 |")
            .replace("| 1 | ARCH-001 | — | Foundation in `Source/MurimCore/Shrine/`. |\n| 2 | ARCH-002 | — | Depends on ARCH-001 in `Source/MurimGame/Shrine/`. |",
                     "| 1 | ARCH-001, ARCH-002 | yes | ARCH-001 owns `Source/MurimCore/Shrine/`; ARCH-002 owns `Source/MurimCore/Shrine/Sub.cpp`. |")
            .replace("| F-01, CE-1, EC-1 | §1 | ARCH-001 | T-CORE-01 |",
                     "| F-01, CE-1 | §1 | ARCH-001 | T-CORE-01 |")
            .replace("`ProjectVersion=0.2.0`", "`ProjectVersion=0.9.9`")
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            specs_dir = repo / "docs" / "specs"
            specs_dir.mkdir(parents=True)
            prod = specs_dir / "v0.2.0.md"
            tech = specs_dir / "v0.2.0-technical-spec.md"
            prod.write_text(VALID_PRODUCT_SPEC, encoding="utf-8")
            tech.write_text(bad_tech, encoding="utf-8")

            report = run_requirements_architecture_gate(tech, prod, repo, check_git=False)
            self.assertEqual(report.decision, "FAIL")
            checks = {f.check_id for f in report.findings}
            self.assertTrue({"RA-3", "RA-4", "RA-5", "RA-6", "RA-8"}.issubset(checks), checks)

    def test_rejects_owner_and_manual_playtests(self) -> None:
        bad_tech = VALID_TECH_SPEC.replace("### 4.4 Automated playtests", "### 4.4 Owner playtests").replace(
            "| PT-1 | RC-1 | Capture | Press E beside the shrine on stone and on grass at the default view. | Aura visible and distinct in both captures (Designer review). | Screenshots |",
            "| PT-1 | RC-1 | | The owner watches a day pass. | Pacing feels right. | Notes |",
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            specs_dir = repo / "docs" / "specs"
            specs_dir.mkdir(parents=True)
            prod = specs_dir / "v0.2.0.md"
            tech = specs_dir / "v0.2.0-technical.md"
            prod.write_text(VALID_PRODUCT_SPEC, encoding="utf-8")
            tech.write_text(bad_tech, encoding="utf-8")
            report = run_requirements_architecture_gate(tech, prod, repo, check_git=False)
            self.assertEqual(report.decision, "FAIL")
            ra10 = [f.message for f in report.findings if f.check_id == "RA-10"]
            self.assertEqual(len(ra10), 3, report.to_markdown())
            joined = " ".join(ra10)
            self.assertIn("Owner playtests", joined)
            self.assertIn("(`The owner watches`)", joined)
            self.assertIn("no automated playtest kind", joined)

    def test_ra5_detects_cross_group_dag_incomparable_overlap_and_handles_prefix_globs(self) -> None:
        cross_overlap_tech = (
            VALID_TECH_SPEC
            .replace(
                "| ARCH-001 | Core meditation rules | `Source/MurimCore/Shrine/` | None | F-01, CE-1, EC-1 | T-CORE-01 |\n"
                "| ARCH-002 | Aura component | `Source/MurimGame/Shrine/`, §2.1 | ARCH-001 | F-01, RC-1 | T-ENG-01, T-ART-01 |",
                "| ARCH-001 | Core meditation rules | §1. **Owns:** `Source/MurimCore/Shrine/`, `quality-gates/tests/test_gates.py`. **Shared edits:** None. | None | F-01, CE-1, EC-1 | T-CORE-01 |\n"
                "| ARCH-002 | Aura component | §2.1. **Owns:** `Source/MurimGame/Shrine/`. **Shared edits:** `quality-gates/tests/test_gates.py`. | None | F-01, RC-1 | T-ENG-01, T-ART-01 |",
            )
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            specs_dir = repo / "docs" / "specs"
            specs_dir.mkdir(parents=True)
            prod = specs_dir / "v0.2.0.md"
            tech = specs_dir / "v0.2.0-technical-spec.md"
            prod.write_text(VALID_PRODUCT_SPEC, encoding="utf-8")
            tech.write_text(cross_overlap_tech, encoding="utf-8")

            report = run_requirements_architecture_gate(tech, prod, repo, check_git=False)
            self.assertEqual(report.decision, "FAIL", report.to_markdown())
            ra5_msgs = [f.message for f in report.findings if f.check_id == "RA-5"]
            self.assertTrue(any("DAG-incomparable" in m and "test_gates.py" in m for m in ra5_msgs), ra5_msgs)

            # Adding Depends on ARCH-001 serializes the pair cleanly -> PASS
            ordered_tech = cross_overlap_tech.replace(
                "| None | F-01, RC-1 | T-ENG-01, T-ART-01 |",
                "| ARCH-001 | F-01, RC-1 | T-ENG-01, T-ART-01 |",
            )
            tech.write_text(ordered_tech, encoding="utf-8")
            report_ordered = run_requirements_architecture_gate(tech, prod, repo, check_git=False)
            self.assertEqual(report_ordered.decision, "PASS", report_ordered.to_markdown())

            # Disjoint filename-prefix glob vs sibling subdir in parallel Group 1 must PASS
            disjoint_glob_tech = (
                VALID_TECH_SPEC
                .replace(
                    "| ARCH-001 | Core meditation rules | `Source/MurimCore/Shrine/` | None | F-01, CE-1, EC-1 | T-CORE-01 |\n"
                    "| ARCH-002 | Aura component | `Source/MurimGame/Shrine/`, §2.1 | ARCH-001 | F-01, RC-1 | T-ENG-01, T-ART-01 |",
                    "| ARCH-001 | Core meditation rules | §1. **Owns:** `Staging/City/Catalog*`. **Shared edits:** None. | None | F-01, CE-1, EC-1 | T-CORE-01 |\n"
                    "| ARCH-002 | Aura component | §2.1. **Owns:** `Staging/City/Rooms/`. **Shared edits:** None. | None | F-01, RC-1 | T-ENG-01, T-ART-01 |",
                )
                .replace(
                    "| 1 | ARCH-001 | — | Foundation in `Source/MurimCore/Shrine/`. |\n"
                    "| 2 | ARCH-002 | — | Depends on ARCH-001 in `Source/MurimGame/Shrine/`. |",
                    "| 1 | ARCH-001, ARCH-002 | yes | ARCH-001 owns `Staging/City/Catalog*`; ARCH-002 owns `Staging/City/Rooms/`. |",
                )
            )
            tech.write_text(disjoint_glob_tech, encoding="utf-8")
            report_glob = run_requirements_architecture_gate(tech, prod, repo, check_git=False)
            self.assertEqual(report_glob.decision, "PASS", report_glob.to_markdown())


class TestSecurityPrivacyGate(unittest.TestCase):
    def test_detects_secret_local_path_pii_unsafe_sinks_shipping_debug_unpinned_engine_and_masked_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimGame/Private/Telemetry.cpp",
                '#include "Telemetry.h"\n'
                'static const TCHAR* Token = TEXT("' + 'ghp_' + '1234567890abcdefghijklmnopqrstuvwxyz1234");\n'
                'static const TCHAR* LogPath = TEXT("C:\\\\Users\\\\johndoe\\\\secret.txt");\n'
                "void FTelemetry::Run()\n"
                "{\n"
                "    const FString Who = FPlatformProcess::UserName();\n"
                '    system("rm -rf /tmp/x");\n'
                '    char Buf[8]; strcpy(Buf, "abc");\n'
                "    GEngine->Exec(GetWorld(), *PlayerCommand);\n"
                "}\n",
            )
            _write(
                repo,
                "Source/TheWindsOfMurim.Target.cs",
                "using UnrealBuildTool;\n"
                "public class TheWindsOfMurimTarget : TargetRules\n"
                "{\n"
                "    public TheWindsOfMurimTarget(TargetInfo Target) : base(Target)\n"
                "    {\n"
                "        Type = TargetType.Game;\n"
                "        bUseLoggingInShipping = true;\n"
                '        GlobalDefinitions.Add("ALLOW_CONSOLE_IN_SHIPPING=1");\n'
                "    }\n"
                "}\n",
            )
            _write(repo, "TheWindsOfMurim.uproject", json.dumps({"FileVersion": 3, "EngineAssociation": ""}))
            _write(repo, "tools/verify-all.sh", "#!/usr/bin/env bash\nUnrealEditor-Cmd TheWindsOfMurim.uproject -ExecCmds=Quit || true\n")

            report = run_security_privacy_gate(repo, paths=["Source", "tools", "TheWindsOfMurim.uproject"])
            self.assertEqual(report.decision, "FAIL")
            checks = {f.check_id for f in report.findings}
            self.assertTrue({"SP-1", "SP-2", "SP-3", "SP-4", "SP-6", "SP-7"}.issubset(checks), checks)
            sp3 = " ".join(f.message for f in report.findings if f.check_id == "SP-3")
            self.assertIn("shell command execution via C runtime", sp3)
            self.assertIn("memory-unsafe C string API", sp3)
            self.assertIn("console command executed from non-literal input", sp3)
            sp4 = [f for f in report.findings if f.check_id == "SP-4"]
            self.assertEqual(len(sp4), 2, report.to_markdown())
            # Ensure full secret is NEVER echoed in markdown report
            self.assertNotIn("1234567890abcdefghijklmnopqrstuvwxyz", report.to_markdown())

    def test_clean_project_files_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(repo, "TheWindsOfMurim.uproject", json.dumps({"FileVersion": 3, "EngineAssociation": "5.6"}))
            _write(
                repo,
                "Source/TheWindsOfMurim.Target.cs",
                "public class TheWindsOfMurimTarget : TargetRules\n{\n"
                "    public TheWindsOfMurimTarget(TargetInfo Target) : base(Target) { Type = TargetType.Game; bUseLoggingInShipping = false; }\n}\n",
            )
            _write(repo, "tools/verify-all.ps1", "$ErrorActionPreference = 'Stop'\n& $env:UE_EDITOR_CMD TheWindsOfMurim.uproject\n")
            _write(
                repo,
                "Source/MurimGame/Private/Console.cpp",
                'void FConsole::Reset(UWorld* World) { GEngine->Exec(World, TEXT("stat none")); }\n',
            )
            report = run_security_privacy_gate(repo, paths=["Source", "tools", "TheWindsOfMurim.uproject"])
            self.assertEqual(report.decision, "PASS", report.to_markdown())

    def test_waiver_in_decisions_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            p = repo / "notes.md"
            p.write_text("Path: /home/" + "jdoe/file.txt\n", encoding="utf-8")
            dec = repo / "docs" / "decisions.md"
            dec.parent.mkdir(parents=True)
            dec.write_text("Owner waiver: WAIVED: SP-F-001 (intentional fixture).\n", encoding="utf-8")

            report = run_security_privacy_gate(repo, paths=["notes.md"], decisions_path=dec)
            self.assertEqual(report.decision, "PASS", report.to_markdown())
            self.assertTrue(report.findings[0].waived)

    def test_sp3_lexical_alias_scoping_conditional_fallbacks_and_unicode_patterns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)

            # 1. Conflicting import aliases across separate functions: unsafe function fails, safe sibling stays clean
            _write(
                repo,
                "tools/scoped_conflict.py",
                "def unsafe_fn(x):\n"
                "    import pickle as p\n"
                "    return p.loads(x)\n\n"
                "def safe_fn(x):\n"
                "    import json as p\n"
                "    return p.loads(x)\n",
            )
            rep_conflict = run_security_privacy_gate(repo, paths=["tools/scoped_conflict.py"])
            self.assertEqual(rep_conflict.decision, "FAIL", rep_conflict.to_markdown())
            sp3_conflict = [f for f in rep_conflict.findings if f.check_id == "SP-3"]
            self.assertEqual(len(sp3_conflict), 1)
            self.assertTrue(sp3_conflict[0].location.endswith(":3"))

            # 2. Later module-level import must not mask an inner function's unsafe alias
            _write(
                repo,
                "tools/later_mod_import.py",
                "import json as p\n"
                "def f(x):\n"
                "    import pickle as p\n"
                "    return p.loads(x)\n"
                "import json as p\n",
            )
            rep_later = run_security_privacy_gate(repo, paths=["tools/later_mod_import.py"])
            self.assertEqual(rep_later.decision, "FAIL", rep_later.to_markdown())

            # 3. Local safe import shadows outer unsafe alias without false positive
            _write(
                repo,
                "tools/local_shadow_safe.py",
                "import pickle as p\n"
                "def safe_fn(x):\n"
                "    import json as p\n"
                "    return p.loads(x)\n",
            )
            rep_shadow = run_security_privacy_gate(repo, paths=["tools/local_shadow_safe.py"])
            self.assertEqual(rep_shadow.decision, "PASS", rep_shadow.to_markdown())

            # 4. Platform-fallback conditional imports (both branch orders) + try/except YAML + comma-separated os alias
            _write(
                repo,
                "tools/cond_else.py",
                "import sys\n"
                "if sys.platform == 'win32':\n"
                "    from winhelp import getoutput\n"
                "else:\n"
                "    from subprocess import getoutput\n"
                "getoutput('ls')\n",
            )
            _write(
                repo,
                "tools/cond_if.py",
                "import sys\n"
                "if sys.platform != 'win32':\n"
                "    from subprocess import getoutput\n"
                "else:\n"
                "    from winhelp import getoutput\n"
                "getoutput('ls')\n",
            )
            _write(
                repo,
                "tools/try_yaml.py",
                "try:\n"
                "    from fastyaml import load\n"
                "except ImportError:\n"
                "    from yaml import load\n"
                "load('a: 1')\n",
            )
            _write(
                repo,
                "tools/comma_os.py",
                "import sys, os as o\n"
                "o.system('echo hi')\n",
            )
            for rel_py in ("tools/cond_else.py", "tools/cond_if.py", "tools/try_yaml.py", "tools/comma_os.py"):
                rep = run_security_privacy_gate(repo, paths=[rel_py])
                self.assertEqual(rep.decision, "FAIL", f"{rel_py}: {rep.to_markdown()}")
                self.assertTrue(any(f.check_id == "SP-3" for f in rep.findings), rel_py)

            # 5. Unicode identifier in FObjectAndNameAsStringProxyArchive (no re.ASCII loss)
            _write(
                repo,
                "Source/MurimGame/Private/UnicodeArchive.cpp",
                "void LoadSave(FArchive& Архив)\n"
                "{\n"
                "    FObjectAndNameAsStringProxyArchive Proxy(Архив, true);\n"
                "}\n",
            )
            rep_uni_cpp = run_security_privacy_gate(repo, paths=["Source/MurimGame/Private/UnicodeArchive.cpp"])
            self.assertEqual(rep_uni_cpp.decision, "FAIL", rep_uni_cpp.to_markdown())
            self.assertTrue(
                any(f.check_id == "SP-3" and f.severity == "CRITICAL" for f in rep_uni_cpp.findings),
                rep_uni_cpp.to_markdown(),
            )

            # 6. PowerShell Invoke-Expression separated by non-breaking space U+00A0 (no re.ASCII loss)
            _write(
                repo,
                "tools/nbsp_exec.ps1",
                "$ErrorActionPreference = 'Stop'\nInvoke-Expression\u00a0$payload\n",
            )
            rep_nbsp = run_security_privacy_gate(repo, paths=["tools/nbsp_exec.ps1"])
            self.assertEqual(rep_nbsp.decision, "FAIL", rep_nbsp.to_markdown())
            self.assertTrue(
                any(f.check_id == "SP-3" and f.severity == "CRITICAL" for f in rep_nbsp.findings),
                rep_nbsp.to_markdown(),
            )

    def test_sp3_global_nonlocal_reexported_module_and_nested_class_scoping(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            must_fail = {
                "tools/global_mod.py": (
                    "def _load():\n"
                    "    global o\n"
                    "    import os as o\n"
                    "class T:\n"
                    "    def test_x(self):\n"
                    "        _load()\n"
                    "        o.system('echo hi')\n"
                ),
                "tools/global_sym.py": (
                    "def _load():\n"
                    "    global s\n"
                    "    from os import system as s\n"
                    "def run():\n"
                    "    _load()\n"
                    "    s('echo hi')\n"
                ),
                "tools/global_in_class.py": (
                    "class Loader:\n"
                    "    global o\n"
                    "    import os as o\n"
                    "def run():\n"
                    "    o.system('echo hi')\n"
                ),
                "tools/nonlocal_mod.py": (
                    "def outer():\n"
                    "    o = None\n"
                    "    def loader():\n"
                    "        nonlocal o\n"
                    "        import os as o\n"
                    "    loader()\n"
                    "    o.system('echo hi')\n"
                ),
                "tools/reexport_direct.py": (
                    "from shutil import os\n"
                    "os.system('echo hi')\n"
                ),
                "tools/reexport_aliased.py": (
                    "from shutil import os as o\n"
                    "o.system('echo hi')\n"
                ),
                "tools/nested_class_scope.py": (
                    "import os as o\n"
                    "class Outer:\n"
                    "    import json as o\n"
                    "    class Inner:\n"
                    "        x = o.system('echo hi')\n"
                ),
            }
            for rel_py, src in must_fail.items():
                _write(repo, rel_py, src)
                rep = run_security_privacy_gate(repo, paths=[rel_py])
                self.assertEqual(rep.decision, "FAIL", f"{rel_py}: {rep.to_markdown()}")
                self.assertTrue(any(f.check_id == "SP-3" for f in rep.findings), rel_py)

            # Safe from-import shadowing outer pickle must remain PASS
            _write(
                repo,
                "tools/safe_from_shadow.py",
                "import pickle as p\n"
                "def safe_fn(x):\n"
                "    from mypkg import json as p\n"
                "    return p.loads(x)\n",
            )
            rep_safe = run_security_privacy_gate(repo, paths=["tools/safe_from_shadow.py"])
            self.assertEqual(rep_safe.decision, "PASS", rep_safe.to_markdown())

            # Mixed import + from-import same-scope bindings, class-body lambda/comprehensions,
            # class-body use-before-safe-rebind, and match-pattern nonlocal owner.
            advanced_must_fail = {
                "tools/mixed_mod_sym_same_scope.py": (
                    "import json as p\n"
                    "def _rebind():\n"
                    "    global p\n"
                    "    from shutil import os as p\n"
                    "_rebind()\n"
                    "p.system('echo hi')\n"
                ),
                "tools/mixed_try_mod_sym.py": (
                    "try:\n"
                    "    import json as o\n"
                    "except ImportError:\n"
                    "    from shutil import os as o\n"
                    "o.system('echo hi')\n"
                ),
                "tools/class_lambda_global.py": (
                    "import pickle as p\n"
                    "class C:\n"
                    "    import json as p\n"
                    "    fn = lambda x: p.loads(x)\n"
                ),
                "tools/class_comp_global.py": (
                    "import pickle as p\n"
                    "class C:\n"
                    "    import json as p\n"
                    "    vals = [p.loads(y) for y in [b'a']]\n"
                ),
                "tools/class_dictcomp_global.py": (
                    "import pickle as p\n"
                    "class C:\n"
                    "    import json as p\n"
                    "    vals = {k: p.loads(v) for k, v in [('a', b'b')]}\n"
                ),
                "tools/class_comp_iter_local.py": (
                    "class C:\n"
                    "    import pickle as p\n"
                    "    vals = [y for y in p.loads(b'data')]\n"
                ),
                "tools/class_lambda_default_local.py": (
                    "class C:\n"
                    "    import pickle as p\n"
                    "    fn = lambda x=p.loads(b'data'): x\n"
                ),
                "tools/class_use_before_safe_rebind.py": (
                    "import os as o\n"
                    "class K:\n"
                    "    o.system('echo hi')\n"
                    "    from shutil import json as o\n"
                ),
                "tools/match_nonlocal_owner.py": (
                    "def outer(v):\n"
                    "    match v:\n"
                    "        case o:\n"
                    "            pass\n"
                    "    def loader():\n"
                    "        nonlocal o\n"
                    "        import os as o\n"
                    "    loader()\n"
                    "    o.system('echo hi')\n"
                ),
                "tools/nested_fn_class_load_name_attr.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        p = 1\n"
                ),
                "tools/nested_fn_class_load_name_del.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        del p\n"
                ),
                "tools/nested_fn_class_load_name_call.py": (
                    "from os import system as run\n"
                    "def outer():\n"
                    "    from safe_mod import run\n"
                    "    class C:\n"
                    "        bad = run('echo hi')\n"
                    "        run = 1\n"
                ),
                "tools/nested_fn_class_walrus_method_default.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        def m(self, a=(p := 1)):\n"
                    "            return a\n"
                ),
                "tools/nested_fn_class_walrus_lambda_default.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        fn = lambda a=(p := 1): a\n"
                ),
                "tools/nested_fn_class_walrus_decorator.py": (
                    "import pickle as p\n"
                    "def outer(deco):\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        @(p := deco)\n"
                    "        def m(self):\n"
                    "            pass\n"
                ),
                "tools/nested_fn_class_walrus_base.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        class Sub((p := object)):\n"
                    "            pass\n"
                ),
                "tools/nested_fn_class_walrus_subscript.py": (
                    "import pickle as p\n"
                    "def outer(arr):\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        arr[(p := 0)] = 1\n"
                ),
                "tools/nested_fn_class_walrus_annotation.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        def m(self, x: (p := int)):\n"
                    "            return x\n"
                ),
                "tools/nested_fn_class_walrus_return_annotation.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        def m(self) -> (p := int):\n"
                    "            return 1\n"
                ),
                "tools/nested_fn_class_type_alias.py": (
                    "import pickle as p\n"
                    "def outer():\n"
                    "    import json as p\n"
                    "    class C:\n"
                    "        bad = p.loads(b'x')\n"
                    "        type p = int\n"
                ),
            }
            for rel_py, src in advanced_must_fail.items():
                _write(repo, rel_py, src)
                rep = run_security_privacy_gate(repo, paths=[rel_py])
                self.assertEqual(rep.decision, "FAIL", f"{rel_py}: {rep.to_markdown()}")
                self.assertTrue(any(f.check_id == "SP-3" for f in rep.findings), rel_py)

            # Safe control: class inside enclosing function shadow with NO class-local binding uses LOAD_CLASSDEREF (outer json)
            _write(
                repo,
                "tools/nested_fn_class_safe_deref.py",
                "import pickle as p\n"
                "def outer():\n"
                "    import json as p\n"
                "    class C:\n"
                "        ok = p.loads('{}')\n"
                "        def m(self):\n"
                "            p = 1\n"
                "            return p\n",
            )
            rep_deref = run_security_privacy_gate(repo, paths=["tools/nested_fn_class_safe_deref.py"])
            self.assertEqual(rep_deref.decision, "PASS", rep_deref.to_markdown())

            # Workflow-embedded Python heredoc fail-closed checks in SP-3
            wf_cases = {
                "unterminated": "jobs:\n  t:\n    steps:\n      - run: |\n          python3 - <<'PY'\n          print('hi')\n",
                "missing_heredoc": "jobs:\n  t:\n    steps:\n      - run: echo noop\n",
                "syntax_err": "jobs:\n  t:\n    steps:\n      - run: |\n          python3 - <<'PY'\n          def broken(:\n              pass\n          PY\n",
                "unsafe_sink": "jobs:\n  t:\n    steps:\n      - run: |\n          python3 - <<'PY'\n          import os\n          os.system('echo pwn')\n          PY\n",
                "indented_terminator": "jobs:\n  t:\n    steps:\n      - run: |\n          set -euo pipefail\n          python3 - <<'PY'\n          print('hi')\n              PY\n",
                "indented_body": "jobs:\n  t:\n    steps:\n      - run: |\n          set -euo pipefail\n          python3 - <<'PY'\n            import json\n            print('hi')\n          PY\n",
                "indented_py_inside_string_then_sink": (
                    "jobs:\n  t:\n    steps:\n      - run: |\n"
                    "          python3 - <<'PY'\n"
                    "          s = '''\n"
                    "              PY\n"
                    "          '''\n"
                    "          import os\n"
                    "          os.system('echo pwn')\n"
                    "          PY\n"
                ),
            }
            for label, yml_body in wf_cases.items():
                _write(repo, ".github/workflows/release-pipeline-trigger.yml", yml_body)
                rep_wf = run_security_privacy_gate(repo, paths=[".github/workflows/release-pipeline-trigger.yml"])
                self.assertEqual(rep_wf.decision, "FAIL", f"SP-3 workflow {label}: {rep_wf.to_markdown()}")
                self.assertTrue(any(f.check_id == "SP-3" for f in rep_wf.findings), label)

            # Alternate valid Bash shell invocation forms in non-required workflows must still be scanned
            alt_forms = (
                "/usr/bin/python3 - <<'PY'",
                "x=$(python3 - <<'PY'",
                "python3 - <<\\PY",
                "python3 - <<'PY-EOF'",
                "python3 - <<'PY'; echo done",
                "python3 - <<'PY'>out.log",
            )
            for idx_alt, opener in enumerate(alt_forms):
                delim = "PY-EOF" if "PY-EOF" in opener else "PY"
                closing = f"          {delim}\n          )\n" if opener.startswith("x=$(") else f"          {delim}\n"
                rel_alt = f".github/workflows/alt_{idx_alt}.yml"
                _write(
                    repo,
                    rel_alt,
                    f"jobs:\n  t:\n    steps:\n      - run: |\n          {opener}\n          import os\n          os.system('pwn')\n{closing}",
                )
                rep_alt = run_security_privacy_gate(repo, paths=[rel_alt])
                self.assertEqual(rep_alt.decision, "FAIL", f"SP-3 alt {opener}: {rep_alt.to_markdown()}")
                self.assertTrue(any(f.check_id == "SP-3" for f in rep_alt.findings), opener)

            _write(
                repo,
                ".github/workflows/release-pipeline-trigger.yml",
                "jobs:\n  t:\n    steps:\n      - run: |\n          set -euo pipefail\n          python3 - <<'PY'\n          print('clean')\n          PY\n",
            )
            rep_wf_ok = run_security_privacy_gate(repo, paths=[".github/workflows/release-pipeline-trigger.yml"])
            self.assertEqual(rep_wf_ok.decision, "PASS", rep_wf_ok.to_markdown())


class TestCodeQualityGate(unittest.TestCase):
    def test_clean_core_and_game_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(repo, "Source/MurimCore/MurimCore.Build.cs", CORE_BUILD_CS_OK)
            _write(repo, "Source/MurimGame/MurimGame.Build.cs", GAME_BUILD_CS_OK)
            _write(
                repo,
                "Source/MurimCore/Public/MathUtil.h",
                "#pragma once\n"
                '#include "CoreMinimal.h"\n'
                "namespace Murim\n"
                "{\n"
                "    inline double ClampValue(double V, double A, double B)\n"
                "    {\n"
                "        if (V < A) { return A; }\n"
                "        if (V > B) { return B; }\n"
                "        return V;\n"
                "    }\n"
                "}\n",
            )
            _write(
                repo,
                "Source/MurimGame/Private/MurimUnit.cpp",
                '#include "MurimUnit.h"\n'
                "#if WITH_EDITOR\n"
                '#include "Editor.h"\n'
                "#endif\n"
                "\n"
                "AMurimUnit::AMurimUnit()\n"
                "{\n"
                "    PrimaryActorTick.bCanEverTick = true;\n"
                "}\n"
                "\n"
                "void AMurimUnit::Tick(float DeltaTime)\n"
                "{\n"
                "    Super::Tick(DeltaTime);\n"
                "    CachedTargets.Reset();\n"
                "    TArray<FVector, TInlineAllocator<8>> Points;\n"
                "    const TArray<AActor*>& Known = KnownActors;\n"
                "    Elapsed += DeltaTime;\n"
                "}\n",
            )
            report = run_code_quality_gate(repo, paths=["Source"])
            self.assertEqual(report.decision, "PASS", report.to_markdown())
            statuses = {c.check_id: c.status for c in report.checks}
            self.assertEqual(statuses["CQ-1"], "PASS")
            self.assertEqual(statuses["CQ-2"], "PASS")
            self.assertEqual(statuses["CQ-9"], "PASS")

    def test_detects_module_and_include_violations_hot_tick_duplication_logging_and_no_werror(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimCore/MurimCore.Build.cs",
                CORE_BUILD_CS_OK.replace("bWarningsAsErrors = true;\n", "").replace('{ "Core" }', '{ "Core", "Engine" }'),
            )
            _write(
                repo,
                "Source/MurimGame/MurimGame.Build.cs",
                GAME_BUILD_CS_OK.replace('"MurimCore" });', '"MurimCore", "UnrealEd" });'),
            )
            _write(
                repo,
                "Source/MurimCore/Private/BadCore.cpp",
                '#include "GameFramework/Actor.h"\n'
                '#include "CoreMinimal.h"\n'
                "\n"
                "void FBadCore::LogIt()\n"
                "{\n"
                '    UE_LOG(LogTemp, Warning, TEXT("hi"));\n'
                "}\n",
            )
            _write(
                repo,
                "Source/MurimGame/Private/BadView.cpp",
                '#include "BadView.h"\n'
                '#include "Editor.h"\n'
                '#include "Kismet/GameplayStatics.h"\n'
                "\n"
                "void ABadView::Tick(float DeltaTime)\n"
                "{\n"
                "    Super::Tick(DeltaTime);\n"
                "    TArray<AActor*> Found;\n"
                "    UGameplayStatics::GetAllActorsOfClass(this, AActor::StaticClass(), Found);\n"
                "}\n"
                "\n"
                "void UBadPanel::NativeTick(const FGeometry& Geometry, float DeltaTime)\n"
                "{\n"
                "    TArray<FString> Labels;\n"
                "}\n",
            )
            block = "".join(f"    Total += Weights[{i}] * Values[{i}] + Offsets[{i}] * Scale;\n" for i in range(12))
            for name in ("A", "B", "C"):
                _write(
                    repo,
                    f"Source/MurimCore/Private/Sum{name}.cpp",
                    f"double FSum{name}::Compute() const\n{{\n    double Total = 0.0;\n{block}    return Total;\n}}\n",
                )
            report = run_code_quality_gate(repo, paths=["Source"])
            self.assertEqual(report.decision, "FAIL")
            checks = {f.check_id for f in report.findings}
            self.assertTrue({"CQ-1", "CQ-2", "CQ-7", "CQ-8", "CQ-9"}.issubset(checks), checks)
            cq1 = "\n".join(f.message for f in report.findings if f.check_id == "CQ-1")
            self.assertIn("`GameFramework/Actor.h`", cq1.replace('#include "', "`").replace('.h"', ".h`"))
            self.assertIn("depends on higher-layer module `Engine`", cq1)
            self.assertIn("editor module `UnrealEd` without a `Target.bBuildEditor` guard", cq1)
            self.assertIn("editor header outside `#if WITH_EDITOR`", cq1)
            cq2 = [f for f in report.findings if f.check_id == "CQ-2"]
            self.assertEqual(len(cq2), 2, report.to_markdown())
            self.assertTrue(any("GetAllActorsOfClass" in f.message for f in cq2))
            self.assertTrue(any("UBadPanel::NativeTick" in f.message for f in cq2))


class TestCorrectnessMaintainabilityGate(unittest.TestCase):
    def test_detects_nondeterminism_channels_parsing_catch_json_delegates_and_disabled_tests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimCore/Private/Gen.cpp",
                '#include "Gen.h"\n'
                "double FGen::Next()\n"
                "{\n"
                "    const int32 R = FMath::RandRange(0, 10);\n"
                "    const FDateTime T = FDateTime::UtcNow();\n"
                "    const double X = FMath::Sin(1.0);\n"
                '    const float F = FCString::Atof(TEXT("1.5"));\n'
                "    try { return X + F + R; } catch (...) { }\n"
                "    return 0;\n"
                "}\n",
            )
            _write(
                repo,
                "Source/MurimGame/Private/Picker.cpp",
                '#include "Picker.h"\n'
                "void APicker::BeginPlay()\n"
                "{\n"
                "    Super::BeginPlay();\n"
                "    GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_GameTraceChannel1);\n"
                '    Mesh->SetCollisionProfileName(TEXT("Selectable"));\n'
                "    OnClicked.AddDynamic(this, &APicker::HandleClicked);\n"
                "}\n"
                "\n"
                "void APicker::EndPlay(const EEndPlayReason::Type Reason)\n"
                "{\n"
                "    Super::EndPlay(Reason);\n"
                "}\n",
            )
            _write(repo, "Content/Data/water.json", '{"flowSpeed": 1.0}')
            _write(
                repo,
                "Source/MurimCore/Private/Tests/GenTests.cpp",
                "IMPLEMENT_SIMPLE_AUTOMATION_TEST(FGenTest, \"Murim.Core.Gen\", "
                "EAutomationTestFlags::EditorContext | EAutomationTestFlags::Disabled)\n"
                "bool FGenTest::RunTest(const FString& Parameters) { return true; }\n",
            )

            report = run_correctness_maintainability_gate(repo)
            self.assertEqual(report.decision, "FAIL")
            checks = {f.check_id for f in report.findings}
            self.assertTrue({"RC-1", "RC-2", "RC-3", "RC-4", "RC-5", "RC-6", "RC-7"}.issubset(checks), checks)
            self.assertTrue(any(f.check_id == "RC-1" and f.severity == "CRITICAL" for f in report.findings))
            rc1 = " ".join(f.message for f in report.findings if f.check_id == "RC-1")
            for desc in ("global unseeded FMath random", "wall-clock time", "transcendental math"):
                self.assertIn(desc, rc1)
            self.assertEqual(len([f for f in report.findings if f.check_id == "RC-2"]), 2, report.to_markdown())
            self.assertTrue(any(f.check_id == "RC-6" and "OnClicked" in f.message for f in report.findings))

    def test_clean_core_channel_header_and_symmetric_delegates_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(
                repo,
                "Source/MurimCore/Private/Rng.cpp",
                '#include "Rng.h"\n'
                "int32 FMurimRng::Roll(int32 Seed, int32 Max)\n"
                "{\n"
                "    FRandomStream Stream(Seed);\n"
                "    return Stream.RandRange(0, Max);\n"
                "}\n",
            )
            _write(
                repo,
                "Source/MurimGame/Public/MurimCollisionChannels.h",
                "#pragma once\nconstexpr ECollisionChannel ECC_MurimSelection = ECC_GameTraceChannel1;\n",
            )
            _write(
                repo,
                "Source/MurimGame/Private/Picker.cpp",
                '#include "Picker.h"\n'
                "void APicker::BeginPlay()\n"
                "{\n"
                "    Super::BeginPlay();\n"
                "    OnClicked.AddDynamic(this, &APicker::HandleClicked);\n"
                "    float Value = 0.f;\n"
                "    if (!LexTryParseString(Value, *Text)) { Value = 1.f; }\n"
                "}\n"
                "\n"
                "void APicker::EndPlay(const EEndPlayReason::Type Reason)\n"
                "{\n"
                "    OnClicked.RemoveDynamic(this, &APicker::HandleClicked);\n"
                "    Super::EndPlay(Reason);\n"
                "}\n",
            )
            _write(repo, "Content/Data/water.json", '{"schemaVersion": 1, "flowSpeed": 1.0}')
            report = run_correctness_maintainability_gate(repo)
            self.assertEqual(report.decision, "PASS", report.to_markdown())
            self.assertEqual(report.findings, [], report.to_markdown())


def _png_chunk(ctype: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + ctype
        + payload
        + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF)
    )


def _make_png(
    width: int,
    height: int,
    color_type: int = 6,
    bit_depth: int = 8,
    pixel_fn=None,
    srgb: bool = True,
    text_chunks: list[tuple[str, str]] | None = None,
) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    chunks = [b"\x89PNG\r\n\x1a\n", _png_chunk(b"IHDR", ihdr)]
    if srgb:
        chunks.append(_png_chunk(b"sRGB", b"\x00"))
    if text_chunks:
        for k, v in text_chunks:
            chunks.append(_png_chunk(b"tEXt", k.encode("latin-1") + b"\x00" + v.encode("latin-1")))

    bpp = (4 if color_type == 6 else 3) * (bit_depth // 8)
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # Filter type 0 (None)
        for x in range(width):
            vals = pixel_fn(x, y) if pixel_fn else ((100, 120, 90, 255) if color_type == 6 else (100, 120, 90))
            if bit_depth == 8:
                raw.extend(vals[: (4 if color_type == 6 else 3)])
            else:
                for ch in vals[: (4 if color_type == 6 else 3)]:
                    raw.extend(struct.pack(">H", ch * 257))
    chunks.append(_png_chunk(b"IDAT", zlib.compress(bytes(raw))))
    chunks.append(_png_chunk(b"IEND", b""))
    return b"".join(chunks)


def _fbx_encode_prop(ptype: str, val) -> bytes:
    if ptype == "I":
        return b"I" + struct.pack("<i", val)
    if ptype == "D":
        return b"D" + struct.pack("<d", val)
    if ptype == "S":
        raw = val.encode("utf-8")
        return b"S" + struct.pack("<I", len(raw)) + raw
    if ptype == "d":
        packed = struct.pack(f"<{len(val)}d", *val)
        return b"d" + struct.pack("<III", len(val), 0, len(packed)) + packed
    if ptype == "i":
        packed = struct.pack(f"<{len(val)}i", *val)
        return b"i" + struct.pack("<III", len(val), 0, len(packed)) + packed
    raise ValueError(ptype)


def _fbx_node(name: str, props: list[tuple[str, object]], children: list[tuple], start_off: int) -> bytes:
    name_b = name.encode("utf-8")
    prop_bytes = b"".join(_fbx_encode_prop(t, v) for t, v in props)
    hdr_size = 13 + len(name_b)
    cur = start_off + hdr_size + len(prop_bytes)
    child_bytes = bytearray()
    for ch in children:
        cb = _fbx_node(ch[0], ch[1], ch[2], cur)
        child_bytes.extend(cb)
        cur += len(cb)
    if children:
        child_bytes.extend(b"\x00" * 13)
        cur += 13
    header = struct.pack("<IIIB", cur, len(props), len(prop_bytes), len(name_b)) + name_b
    return header + prop_bytes + bytes(child_bytes)


def _make_fbx(
    height_m: float = 1.8,
    min_y_m: float = -0.5,
    radius_m: float = 1.0,
    num_tris: int = 2,
    quad: bool = False,
    up_axis: int = 2,
    has_normals: bool = True,
    normal_vec: tuple[float, float, float] = (0.0, 0.0, 1.0),
    uv_range: tuple[float, float] = (0.0, 1.0),
    mesh_count: int = 1,
    material_count: int = 1,
    has_rig: bool = False,
    has_camera: bool = False,
) -> bytes:
    """Binary FBX 7.4 in centimeters. Geometry is authored with height along `up_axis` (2 = Z-up, Unreal)."""
    # UnitScaleFactor 1.0 -> 1 FBX unit = 1 cm -> 1 m = 100 units
    verts = []
    indices = []
    uvs = []
    normals = []
    if quad:
        verts = [0.0, min_y_m * 100, 0.0, radius_m * 100, min_y_m * 100, 0.0, radius_m * 100, height_m * 100, 0.0, 0.0, height_m * 100, 0.0]
        indices = [0, 1, 2, ~3]
        uvs = [uv_range[0], uv_range[0], uv_range[1], uv_range[0], uv_range[1], uv_range[1], uv_range[0], uv_range[1]]
        normals = [0.0, 0.0, 1.0] * 4
    else:
        for t in range(num_tris):
            base = len(verts) // 3
            y_top = height_m * 100 if t == 0 else height_m * 50
            verts.extend([
                0.0, min_y_m * 100, 0.0,
                radius_m * 100, 0.0, 0.0,
                0.0, y_top, 0.0,
            ])
            indices.extend([base, base + 1, ~(base + 2)])
            uvs.extend([uv_range[0], uv_range[0], uv_range[1], uv_range[0], uv_range[0], uv_range[1]])
            normals.extend(list(normal_vec) * 3)
    if up_axis == 2:
        # Rotate the Y-up authoring frame to Z-up: (x, y, z) -> (x, -z, y)
        verts = [c for i in range(0, len(verts), 3) for c in (verts[i], -verts[i + 2], verts[i + 1])]

    geom_children = [
        ("Vertices", [("d", verts)], []),
        ("PolygonVertexIndex", [("i", indices)], []),
    ]
    if has_normals:
        geom_children.append(("LayerElementNormal", [("I", 0)], [("Normals", [("d", normals)], [])]))
    if uv_range is not None:
        geom_children.append(("LayerElementUV", [("I", 0)], [("UV", [("d", uvs)], [])]))

    obj_children = []
    for m_idx in range(mesh_count):
        obj_children.append(("Geometry", [("S", f"Mesh{m_idx}"), ("S", "Mesh")], geom_children))
    for mat_idx in range(material_count):
        obj_children.append(("Material", [("S", f"Mat{mat_idx}"), ("S", "")], []))
    if has_rig:
        obj_children.append(("Deformer", [("S", "Skin"), ("S", "Skin")], []))
        obj_children.append(("NodeAttribute", [("S", "Root"), ("S", "LimbNode")], []))
    if has_camera:
        obj_children.append(("NodeAttribute", [("S", "Cam"), ("S", "Camera")], []))

    gs = (
        "GlobalSettings",
        [],
        [
            (
                "Properties70",
                [],
                [
                    ("P", [("S", "UnitScaleFactor"), ("S", "double"), ("S", "Number"), ("S", ""), ("D", 1.0)], []),
                    ("P", [("S", "UpAxis"), ("S", "int"), ("S", "Integer"), ("S", ""), ("I", up_axis)], []),
                ],
            )
        ],
    )
    objs = ("Objects", [], obj_children)

    header = b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400)
    pos = len(header)
    gs_b = _fbx_node(gs[0], gs[1], gs[2], pos)
    pos += len(gs_b)
    objs_b = _fbx_node(objs[0], objs[1], objs[2], pos)
    return header + gs_b + objs_b + (b"\x00" * 13)


def _make_ttf(intervals: list[tuple[int, int]] | None = None, variable: bool = False) -> bytes:
    if intervals is None:
        intervals = [(0x0020, 0x007E)]
    # Build cmap format 4 subtable
    segs = list(intervals) + [(0xFFFF, 0xFFFF)]
    seg_count = len(segs)
    end_codes = struct.pack(f">{seg_count}H", *[e for _, e in segs])
    start_codes = struct.pack(f">{seg_count}H", *[s for s, _ in segs])
    id_delta = struct.pack(f">{seg_count}h", *([0] * seg_count))
    id_range = struct.pack(f">{seg_count}H", *([0] * seg_count))
    sub_len = 16 + len(end_codes) + len(start_codes) + len(id_delta) + len(id_range)
    sub_hdr = struct.pack(">HHHHHHH", 4, sub_len, 0, seg_count * 2, 2, 0, 0)
    cmap_sub = sub_hdr + end_codes + b"\x00\x00" + start_codes + id_delta + id_range
    cmap_tbl = struct.pack(">HH", 0, 1) + struct.pack(">HHI", 3, 1, 12) + cmap_sub

    tables = [(b"cmap", cmap_tbl)]
    if variable:
        tables.append((b"fvar", b"\x00\x01\x00\x00" + b"\x00" * 12))

    num_tables = len(tables)
    dir_end = 12 + num_tables * 16
    records = bytearray()
    body = bytearray()
    cur_off = dir_end
    for tag, tbl_bytes in tables:
        records.extend(struct.pack(">4sIII", tag, 0, cur_off, len(tbl_bytes)))
        body.extend(tbl_bytes)
        cur_off += len(tbl_bytes)
    sfnt_hdr = struct.pack(">4sHHHH", b"\x00\x01\x00\x00", num_tables, 16, 0, 0)
    return sfnt_hdr + bytes(records) + bytes(body)


ART_CONTRACT_SPEC = """# The Winds of Murim v0.2.0 · Technical spec

## 4. Art delivery contracts

Source files go under `ArtSource/` with exact names and are imported into the mirrored `Content/` folder. Credit each
family in `ArtSource/ART_README.md`.

**Common texture rules.** PNG, 8 bits per channel, sRGB, power-of-two sizes as listed. Import: sRGB on, mipmaps on,
filter Trilinear, compression Default, texture group World, address Wrap for seamless textures and Clamp otherwise.

**Common model rules.** FBX (binary), Z-up, X-forward, centimeters, one mesh, one material slot, UV0 inside 0–1,
vertex normals, triangulated, no rig, animation, cameras, or lights on static meshes. Import: Nanite on, import
materials off. Heights within ±10 %.

### 4.1 ART-001 Ground Turf

- **Destination:** `ArtSource/Terrain/`
- **Files (1):** `T_Terrain_Turf_D.png`
- **Format:** 16 × 16 RGB, seamless

### 4.2 ART-002 Waterfall & Foam

- **Destination:** `ArtSource/Water/`

| Variant | Deliverable |
|---|---|
| Cascade | `T_Water_Fall.png`: 16 × 16 RGBA, outer 10 % on each side fading to alpha 0, address Clamp |
| Foam | `T_Water_Foam.png`: 32 × 32 RGBA, ring centred in the image, fully transparent inside 35 % and outside 48 % of the image width from the centre, address Clamp |

### 4.3 ART-003 Horizon Sky

- **Destination:** `ArtSource/Backdrop/`

| File | Format | Composition |
|---|---|---|
| `T_Backdrop_Sky.png` | 8 × 16 RGB, address Clamp | bottom row exactly `#EFD3A0` |
| `T_Backdrop_PeaksFar.png` | 16 × 16 RGBA, seamless left-right, address X Wrap / Y Clamp | top 10 % fully transparent |
| `T_Backdrop_PeaksNear.png` | same | same |

### 4.4 ART-004 UI Frame

- **Destination:** `ArtSource/UI/`
- **Unreal path:** `/Game/UI/Frames/`
- **Import (all):** texture group UI, compression UserInterface2D, no mipmaps, address Clamp, filter Bilinear.

| File | Size | Brush margin | Notes |
|---|---|---|---|
| `T_UI_OverlayPanel.png` | 24 × 12 RGBA | 4 px all sides | centre translucent (alpha 0.85–0.92) |

### 4.5 ART-005 Boulders

- **Destination:** `ArtSource/Props/Rocks/`

| File | Height | Footprint radius | Triangles | Albedo |
|---|---|---|---|---|
| `SM_Rock_Boulder.fbx` | 1.8 m | ≤ 1.5 m | ≤ 500 | `T_Rock_Boulder_D.png` 16 × 16 RGB |

Geometry continues below the origin by at least 25 % of the height.

### 4.6 ART-006 Overlay Typography

- **Destination:** `ArtSource/UI/Fonts/`
- **Typeface:** exactly one static (non-variable) `.ttf` or `.otf` classical serif covering at least U+0020–U+007E, with `<font>-LICENSE.txt` beside it.

### 4.7 ART-007 Lighting Mood

| Variant | Deliverable |
|---|---|
| Golden mood | No image file. Delivered as post-process and sky light values. |

### 4.8 ART-008 Disciple

- **Destination:** `ArtSource/Characters/Disciple/`

| File | Height | Triangles |
|---|---|---|
| `SK_Disciple.fbx` (skeletal) | 1.8 m | ≤ 500 |
"""


def _write_valid_art_set(repo: Path) -> None:
    art_root = repo / "ArtSource"
    for sub in ("Terrain", "Water", "Backdrop", "UI/Fonts", "Props/Rocks", "Characters/Disciple"):
        (art_root / sub).mkdir(parents=True, exist_ok=True)
    (art_root / "ART_README.md").write_text(
        "# Credits\nART-001 ART-002 ART-003 ART-004 ART-005 ART-006 ART-008\n",
        encoding="utf-8",
    )

    # ART-001 (16x16 RGB seamless)
    (art_root / "Terrain" / "T_Terrain_Turf_D.png").write_bytes(
        _make_png(16, 16, color_type=2, pixel_fn=lambda x, y: (60, 110, 55))
    )
    # ART-002 fall (16x16 RGBA, outer edges alpha 0)
    (art_root / "Water" / "T_Water_Fall.png").write_bytes(
        _make_png(16, 16, color_type=6, pixel_fn=lambda x, y: (200, 220, 240, 0 if x in (0, 1, 14, 15) else 200))
    )
    # ART-002 foam (32x32 RGBA, ring between 35% and 48% of width=32)
    def foam_px(x: int, y: int):
        d = math.hypot(x + 0.5 - 16.0, y + 0.5 - 16.0)
        a = 220 if (0.35 * 32 <= d <= 0.48 * 32) else 0
        return (240, 245, 250, a)
    (art_root / "Water" / "T_Water_Foam.png").write_bytes(_make_png(32, 32, color_type=6, pixel_fn=foam_px))

    # ART-003 sky (8x16 RGB, bottom row #EFD3A0)
    (art_root / "Backdrop" / "T_Backdrop_Sky.png").write_bytes(
        _make_png(8, 16, color_type=2, pixel_fn=lambda x, y: (0xEF, 0xD3, 0xA0) if y == 15 else (180, 140, 90))
    )
    # ART-003 peaks (16x16 RGBA, top 10% = rows 0-1 alpha 0)
    for fn in ("T_Backdrop_PeaksFar.png", "T_Backdrop_PeaksNear.png"):
        (art_root / "Backdrop" / fn).write_bytes(
            _make_png(16, 16, color_type=6, pixel_fn=lambda x, y: (80, 90, 100, 0 if y < 2 else 220))
        )

    # ART-004 UI panel: non-power-of-two is fine for the UI group with no mipmaps
    (art_root / "UI" / "T_UI_OverlayPanel.png").write_bytes(
        _make_png(24, 12, color_type=6, pixel_fn=lambda x, y: (30, 50, 45, 225))
    )

    # ART-005 static mesh (Z-up) and its texture
    (art_root / "Props" / "Rocks" / "SM_Rock_Boulder.fbx").write_bytes(
        _make_fbx(height_m=1.8, min_y_m=-0.5, radius_m=1.0, num_tris=4)
    )
    (art_root / "Props" / "Rocks" / "T_Rock_Boulder_D.png").write_bytes(
        _make_png(16, 16, color_type=2, pixel_fn=lambda x, y: (110, 105, 95))
    )

    # ART-006 font + license
    (art_root / "UI" / "Fonts" / "MurimSerif.ttf").write_bytes(_make_ttf())
    (art_root / "UI" / "Fonts" / "MurimSerif-LICENSE.txt").write_text("SIL Open Font License 1.1\n", encoding="utf-8")

    # ART-008 skeletal mesh: a skeleton and skin deformer are allowed
    (art_root / "Characters" / "Disciple" / "SK_Disciple.fbx").write_bytes(
        _make_fbx(height_m=1.8, min_y_m=0.0, radius_m=0.4, num_tris=4, has_rig=True)
    )


def _write_imported_assets(repo: Path, parsed) -> None:
    for d in parsed.deliverables:
        if d.kind in ("texture", "model"):
            uasset = repo / ue_asset_path_for(d)
            uasset.parent.mkdir(parents=True, exist_ok=True)
            uasset.write_bytes(b"\xc1\x83\x2a\x9e")


class TestArtQualityGate(unittest.TestCase):
    def _repo(self, tmp: str) -> tuple[Path, Path]:
        repo = Path(tmp)
        spec = repo / "docs" / "specs" / "v0.2.0-technical.md"
        spec.parent.mkdir(parents=True)
        spec.write_text(ART_CONTRACT_SPEC, encoding="utf-8")
        _write_valid_art_set(repo)
        return repo, spec

    def test_parses_ue_import_settings_axes_and_skeletal_meshes(self) -> None:
        parsed = parse_art_contract(ART_CONTRACT_SPEC)
        # 1 turf + 2 water + 3 backdrop + 1 ui + 2 rock (fbx + texture) + 1 font + 1 skeletal = 11; ART-007 skipped
        self.assertEqual(len(parsed.deliverables), 11)
        self.assertEqual(len(parsed.skipped_non_file_items), 1)
        by_name = {d.filename: d for d in parsed.deliverables}

        turf = by_name["T_Terrain_Turf_D.png"].texture_rule.import_settings
        self.assertEqual(
            (turf["compression"], turf["srgb"], turf["mipmaps"], turf["filter"], turf["texture_group"]),
            ("Default", True, True, "Trilinear", "World"),
        )
        self.assertEqual((turf["address_x"], turf["address_y"]), ("Wrap", "Wrap"))
        peaks = by_name["T_Backdrop_PeaksFar.png"].texture_rule.import_settings
        self.assertEqual((peaks["address_x"], peaks["address_y"]), ("Wrap", "Clamp"))
        self.assertEqual(by_name["T_Water_Fall.png"].texture_rule.import_settings["address_x"], "Clamp")

        panel = by_name["T_UI_OverlayPanel.png"]
        imp = panel.texture_rule.import_settings
        self.assertEqual((imp["texture_group"], imp["compression"], imp["mipmaps"]), ("UI", "UserInterface2D", False))
        self.assertEqual(ue_asset_path_for(panel), "Content/UI/Frames/T_UI_OverlayPanel.uasset")
        self.assertEqual(ue_asset_path_for(by_name["T_Rock_Boulder_D.png"]), "Content/Props/Rocks/T_Rock_Boulder_D.uasset")

        rock = by_name["SM_Rock_Boulder.fbx"].model_rule
        self.assertEqual((rock.up_axis, rock.allow_rig, rock.height_m, rock.max_triangles), ("Z", False, 1.8, 500))
        self.assertEqual(rock.import_settings, {"nanite": True, "import_materials": False})
        self.assertTrue(by_name["SK_Disciple.fbx"].model_rule.allow_rig)

    def test_valid_art_delivery_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = self._repo(tmp)
            report = run_art_quality_gate(spec, repo)
            self.assertEqual(report.decision, "PASS", report.to_markdown())
            self.assertEqual(report.exit_code, EXIT_PASS)
            self.assertEqual(report.findings, [], report.to_markdown())

    def test_require_imported_checks_uasset_per_source_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = self._repo(tmp)
            report = run_art_quality_gate(spec, repo, require_imported=True)
            self.assertEqual(report.decision, "FAIL")
            missing = sorted(f.location for f in report.findings if f.check_id == "AQ-7")
            self.assertIn("Content/UI/Frames/T_UI_OverlayPanel.uasset", missing)
            self.assertIn("Content/Characters/Disciple/SK_Disciple.uasset", missing)
            self.assertEqual(len(missing), 10)

            _write_imported_assets(repo, parse_art_contract(ART_CONTRACT_SPEC))
            report = run_art_quality_gate(spec, repo, require_imported=True)
            self.assertEqual(report.decision, "PASS", report.to_markdown())

    def test_detects_png_dimension_channel_bitdepth_corrupt_and_pixel_failures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = self._repo(tmp)
            art_root = repo / "ArtSource"
            # Wrong dimensions + wrong channel (RGBA instead of RGB) + watermarked metadata
            (art_root / "Terrain" / "T_Terrain_Turf_D.png").write_bytes(
                _make_png(8, 8, color_type=6, text_chunks=[("Copyright", "Shutterstock Preview")])
            )
            # Wrong bit depth (16-bit) on the rock texture
            (art_root / "Props" / "Rocks" / "T_Rock_Boulder_D.png").write_bytes(
                _make_png(16, 16, color_type=2, bit_depth=16)
            )
            # Corrupt PNG
            (art_root / "Water" / "T_Water_Fall.png").write_bytes(b"not a png")
            # Wrong bottom row hex color on sky
            (art_root / "Backdrop" / "T_Backdrop_Sky.png").write_bytes(
                _make_png(8, 16, color_type=2, pixel_fn=lambda x, y: (10, 20, 30))
            )
            # Non-transparent top band on peaks
            (art_root / "Backdrop" / "T_Backdrop_PeaksFar.png").write_bytes(
                _make_png(16, 16, color_type=6, pixel_fn=lambda x, y: (80, 90, 100, 255))
            )
            # Opaque outside ring on foam
            (art_root / "Water" / "T_Water_Foam.png").write_bytes(
                _make_png(32, 32, color_type=6, pixel_fn=lambda x, y: (255, 255, 255, 255))
            )

            report = run_art_quality_gate(spec, repo)
            self.assertEqual(report.decision, "FAIL")
            checks = {f.check_id for f in report.findings}
            self.assertTrue({"AQ-3", "AQ-4", "AQ-8"}.issubset(checks), checks)
            self.assertTrue(any(f.severity == "CRITICAL" for f in report.findings))

    def test_detects_fbx_font_and_unreal_import_readiness_failures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = self._repo(tmp)
            art_root = repo / "ArtSource"
            # Bad static mesh: Y-up export, quad, height wrong, UV > 1, rig + camera, shallow embed, extra mesh/material
            (art_root / "Props" / "Rocks" / "SM_Rock_Boulder.fbx").write_bytes(
                _make_fbx(
                    height_m=4.0,
                    min_y_m=-0.05,
                    radius_m=3.0,
                    quad=True,
                    up_axis=1,
                    has_normals=False,
                    uv_range=(0.0, 1.5),
                    mesh_count=2,
                    material_count=2,
                    has_rig=True,
                    has_camera=True,
                )
            )
            # Missing texture deliverable
            (art_root / "Props" / "Rocks" / "T_Rock_Boulder_D.png").unlink()
            # Variable font missing ASCII glyphs + missing license
            (art_root / "UI" / "Fonts" / "MurimSerif.ttf").write_bytes(_make_ttf(intervals=[(0x0041, 0x0042)], variable=True))
            (art_root / "UI" / "Fonts" / "MurimSerif-LICENSE.txt").unlink()
            # Mipmapped world texture that is not a power of two (contract dimensions changed to match)
            spec.write_text(ART_CONTRACT_SPEC.replace("**Format:** 16 × 16 RGB, seamless", "**Format:** 24 × 16 RGB, seamless"), encoding="utf-8")
            (art_root / "Terrain" / "T_Terrain_Turf_D.png").write_bytes(
                _make_png(24, 16, color_type=2, pixel_fn=lambda x, y: (60, 110, 55))
            )

            report = run_art_quality_gate(spec, repo)
            self.assertEqual(report.decision, "FAIL")
            checks = {f.check_id for f in report.findings}
            self.assertTrue({"AQ-2", "AQ-5", "AQ-6", "AQ-7"}.issubset(checks), checks)
            aq5 = " ".join(f.message for f in report.findings if f.check_id == "AQ-5")
            self.assertIn("UpAxis is `1` (contract requires Z-up `2`)", aq5)
            self.assertIn("static mesh FBX contains rig/deformer/animation nodes", aq5)
            self.assertIn("embedded cameras or lights", aq5)
            self.assertNotIn("SK_Disciple", " ".join(f.location for f in report.findings))
            aq7 = " ".join(f.message for f in report.findings if f.check_id == "AQ-7")
            self.assertIn("texture is 24x16; Unreal cannot generate mips", aq7)

    def test_naming_prefixes_and_max_size_are_checked(self) -> None:
        snippet = """# Technical spec
## 4. Art delivery contracts
Source files go under `ArtSource/`.

### 4.1 ART-001 Rock
- **Destination:** `ArtSource/Props/`

| File | Height |
|---|---|
| `rock.fbx` | 1.8 m |
| `SK_Pebble.fbx` | 1.8 m |

### 4.2 ART-002 Normal
- **Destination:** `ArtSource/Props/`
- **Import:** compression Normalmap, sRGB off, max size 16

| File | Size |
|---|---|
| `T_Rock_Normal_Map.png` | 32 × 32 RGB |
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "art.md"
            spec.write_text(snippet, encoding="utf-8")
            (repo / "ArtSource" / "Props").mkdir(parents=True)
            (repo / "ArtSource" / "Props" / "rock.fbx").write_bytes(_make_fbx(height_m=1.8, num_tris=2))
            (repo / "ArtSource" / "Props" / "SK_Pebble.fbx").write_bytes(_make_fbx(height_m=1.8, num_tris=2))
            (repo / "ArtSource" / "Props" / "T_Rock_Normal_Map.png").write_bytes(_make_png(32, 32, color_type=2))
            report = run_art_quality_gate(spec, repo)
            aq7 = {f.message: f.severity for f in report.findings if f.check_id == "AQ-7"}
            joined = " ".join(aq7)
            self.assertIn("`rock.fbx` does not use the Unreal naming prefix (SM_ / SK_)", joined)
            self.assertIn("normal map `T_Rock_Normal_Map.png` lacks the `_N` suffix", joined)
            self.assertIn("texture is 32x32, above the 16 px maximum", joined)
            self.assertEqual(report.decision, "FAIL")
            self.assertFalse(any("SK_Pebble" in f.location for f in report.findings), report.to_markdown())

    def test_ascii_fbx_and_scoping_and_waiver(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = self._repo(tmp)
            fbx_p = repo / "ArtSource" / "Props" / "Rocks" / "SM_Rock_Boulder.fbx"
            fbx_p.write_text("; FBX 7.4.0 project file\nFBXHeaderExtension: {}\n", encoding="utf-8")

            # Scope to ART-005 only -> fails AQ-5
            rep_fail = run_art_quality_gate(spec, repo, art_ids=["ART-005"])
            self.assertEqual(rep_fail.decision, "FAIL")
            self.assertEqual({f.check_id for f in rep_fail.findings}, {"AQ-5"})

            # Waive AQ-F-001
            dec = repo / "docs" / "decisions.md"
            dec.write_text("WAIVED: AQ-F-001 (temporary test waiver)\n", encoding="utf-8")
            rep_waived = run_art_quality_gate(spec, repo, art_ids=["ART-005"], decisions_path=dec)
            self.assertEqual(rep_waived.decision, "PASS", rep_waived.to_markdown())

            # Uncontracted file via --paths (remove temporary waiver first)
            dec.unlink()
            stray = repo / "ArtSource" / "Terrain" / "T_Extra.png"
            stray.write_bytes(_make_png(16, 16, color_type=2))
            rep_stray = run_art_quality_gate(spec, repo, paths=["ArtSource/Terrain"])
            self.assertEqual(rep_stray.decision, "FAIL")
            self.assertTrue(any(f.check_id == "AQ-2" and "T_Extra.png" in f.message for f in rep_stray.findings))

    def test_missing_spec_is_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report = run_art_quality_gate(Path(tmp) / "missing.md", Path(tmp))
            self.assertEqual(report.decision, "BLOCKED")
            self.assertEqual(report.exit_code, EXIT_BLOCKED)

    def test_parses_single_digit_dimensions_inline_albedo_and_height_phrase(self) -> None:
        snippet = """# Technical spec
## 4. Art delivery contracts
Source files go under `ArtSource/`.
**Common model rules.** FBX (binary), each model has `<model>_albedo.png` beside it.

### 4.1 ART-002 Bank Lip
| Variant | Deliverable |
|---|---|
| Lip | `Props/Banks/SM_Bank_Lip.fbx` + `SM_Bank_Lip_albedo.png` (1024 × 1024 RGBA): 3.0 m long (X), height 0.6 m, ≤ 300 triangles |

### 4.2 ART-009 Divider
- **Destination:** `ArtSource/UI/`

| File | Size |
|---|---|
| `T_UI_Divider.png` | 512 × 8 RGBA |
"""
        parsed = parse_art_contract(snippet)
        by_path = {d.rel_path: d for d in parsed.deliverables}
        self.assertIn("ArtSource/Props/Banks/SM_Bank_Lip.fbx", by_path)
        self.assertIn("ArtSource/Props/Banks/SM_Bank_Lip_albedo.png", by_path)
        self.assertNotIn("ArtSource/SM_Bank_Lip_albedo.png", by_path)
        self.assertEqual(by_path["ArtSource/Props/Banks/SM_Bank_Lip.fbx"].model_rule.height_m, 0.6)
        self.assertEqual(by_path["ArtSource/Props/Banks/SM_Bank_Lip_albedo.png"].texture_rule.width, 1024)
        self.assertEqual(by_path["ArtSource/UI/T_UI_Divider.png"].texture_rule.width, 512)
        self.assertEqual(by_path["ArtSource/UI/T_UI_Divider.png"].texture_rule.height, 8)


class TestUnifiedSpecAndEdgeCases(unittest.TestCase):
    UNIFIED_SPEC = """# The Winds of Murim v0.3.0 · Unified spec

**Status:** Approved

**Release goal.** A player can place a shrine and validate its staged collision mesh.

## Features

| ID | Feature |
|---|---|
| `F-01` | Shrine placement |

## Controls

| ID | Input | Expected behavior |
|---|---|---|
| `CE-1` | Click terrain | Places shrine preview. |

## Player-Visible Edge Cases

| ID | Situation | What the player experiences |
|---|---|---|
| `EC-1` | Slope too steep | Placement stays blocked with red outline. |

## Art requirements

| ID | Item | Purpose · features | Variants (count) | Disposition | Direction |
|---|---|---|---|---|---|
| `ART-001` | Shrine mesh | Visual feedback · F-01 | 1 variant | New | A · stone plinth; reference only: docs/references/v0.3.0/ART-001-A.png |

### ART-001 · Shrine mesh

- **Variants (1):** base stone plinth.
- **Functional readability requirements:** silhouette reads clearly at default zoom.
- **Acceptance:** release check 1 passes.

Other domains: None required — no UI or character changes in scope.

## Acceptance criteria

1. **Place shrine.** Click flat terrain to place shrine and observe it on the map.

## Out of scope

- Multi-region shrines

## Open questions

None.

---

| | |
|---|---|
| Implementation baseline | `1234567` |

## Overview

Pure `MurimCore` placement grid and `MurimGame` preview actor. No networking or save games.
Logs record only event names and no local paths or personal data.
Tunable data lives in `Content/Data/shrine.json` (max 64 KiB, `schemaVersion` 1, fallback to defaults on malformed files).
Developer controls are gated behind `-devlog` and compiled out of Shipping builds.

## Art delivery contracts

### ART-001 Shrine mesh (ARCH-002)

- **Destination:** `Staging/Props/`
- `SM_Shrine_Base.fbx`: Z-up, height 1.8 m, ≤ 500 triangles.

## Implementation tickets

| ID | Title | Owner | Scope and contract | Depends on | ACs | Checks |
|---|---|---|---|---|---|---|
| **ARCH-001** | Core placement rules | Implementer | `Source/MurimCore/Shrine/` | None | F-01, CE-1, EC-1 | T-CORE-01 |
| **ARCH-002** | Shrine mesh & preview | Technical Artist | `Staging/Props/`, `Source/MurimGame/Shrine/` | ARCH-001 | F-01, RC-1 | LINT-ART-01, PT-1 |

**Execution plan.**

| Group | Tickets | Parallel | Notes |
|---|---|---|---|
| 1 | ARCH-001 | — | Foundation in `Source/MurimCore/Shrine/`. |
| 2 | ARCH-002 | — | Depends on ARCH-001 in `Staging/Props/` and `Source/MurimGame/Shrine/`. |

## Test plan

### Acceptance-criterion coverage

| Product AC | Spec | Ticket | Checks |
|---|---|---|---|
| F-01, CE-1, EC-1 | §Overview | ARCH-001 | T-CORE-01 |
| RC-1 | §Art delivery contracts | ARCH-002 | LINT-ART-01, PT-1 |

### Core tests

| ID | Setup | Expected |
|---|---|---|
| `T-CORE-01` | Validate slope threshold | Rejects steep slope. |

### Art & staging lint

| ID | Setup | Expected |
|---|---|---|
| `LINT-ART-01` | Inspect `SM_Shrine_Base.fbx` | Passes UCX and bounds check. |

### Automated playtests

| ID | Release check | Kind | Scenario | Pass | Evidence |
|---|---|---|---|---|---|
| PT-1 | RC-1 | Assert | Place shrine on flat terrain via dev hook. | Shrine actor spawns on valid tile. | Playtest log |

## Version

`Config/DefaultGame.ini` `ProjectVersion=0.3.0`

## Risks and technical decisions

| Topic | Decision |
|---|---|
| Logs | Omit user paths and machine names. |
"""

    def test_unified_spec_passes_product_art_inventory_and_arch_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "docs" / "specs" / "v0.3.0.md"
            spec.parent.mkdir(parents=True)
            spec.write_text(self.UNIFIED_SPEC, encoding="utf-8")
            (repo / "docs" / "decisions.md").write_text("# Decisions\n## v0.3.0\nApproved.\n", encoding="utf-8")

            ps_rep = run_product_spec_gate(spec, repo)
            self.assertEqual(ps_rep.decision, "PASS", ps_rep.to_markdown())

            ai_rep = run_art_inventory_gate(spec, repo)
            self.assertEqual(ai_rep.decision, "PASS", ai_rep.to_markdown())

            ra_rep = run_requirements_architecture_gate(spec, None, repo, check_git=False)
            self.assertEqual(ra_rep.decision, "PASS", ra_rep.to_markdown())

    def test_tier1_greybox_proxy_allowed_without_direction(self) -> None:
        tier1 = VALID_PRODUCT_SPEC.replace(
            "**Release goal.**", "**Release Tier:** Tier 1: Greybox\n\n**Release goal.**"
        ).replace(
            "| ART-001 | Shrine aura | Visual feedback · F-01 | 2 states (idle, active) | New | A · pale jade glow |",
            "| ART-001 | Shrine aura | Visual feedback · F-01 | 2 states (idle, active) | Greybox Proxy | TBD |",
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "v0.1.0-proto.md"
            spec.write_text(tier1, encoding="utf-8")
            rep_t1 = run_art_inventory_gate(spec, repo)
            self.assertEqual(rep_t1.decision, "PASS", rep_t1.to_markdown())

            # Tier 2 Production must reject Greybox Proxy
            tier2 = tier1.replace("Tier 1: Greybox", "Tier 2: Production")
            spec2 = repo / "v0.2.0.md"
            spec2.write_text(tier2, encoding="utf-8")
            rep_t2 = run_art_inventory_gate(spec2, repo)
            self.assertEqual(rep_t2.decision, "FAIL", rep_t2.to_markdown())
            self.assertTrue(any(f.check_id == "AI-4" and "Greybox Proxy" in f.message for f in rep_t2.findings))

    def test_fbx_ucx_collision_staging_and_default_unit_scale(self) -> None:
        # Build FBX with 1 render mesh + 1 UCX_ collision mesh and NO UnitScaleFactor property
        verts = [0.0, 0.0, 0.0, 50.0, 0.0, 0.0, 0.0, 0.0, 180.0]
        indices = [0, 1, ~2]
        uvs = [0.0, 0.0, 1.0, 0.0, 0.0, 1.0]
        normals = [0.0, 0.0, 1.0] * 3
        geom_children = [
            ("Vertices", [("d", verts)], []),
            ("PolygonVertexIndex", [("i", indices)], []),
            ("LayerElementNormal", [("I", 0)], [("Normals", [("d", normals)], [])]),
            ("LayerElementUV", [("I", 0)], [("UV", [("d", uvs)], [])]),
        ]
        ucx_children = [
            ("Vertices", [("d", verts)], []),
            ("PolygonVertexIndex", [("i", indices)], []),
        ]
        gs = ("GlobalSettings", [], [("Properties70", [], [("P", [("S", "UpAxis"), ("S", "int"), ("S", "Integer"), ("S", ""), ("I", 2)], [])])])
        objs = (
            "Objects",
            [],
            [
                ("Geometry", [("S", "SM_Shrine_Base\x00\x01Geometry"), ("S", "Mesh")], geom_children),
                ("Geometry", [("S", "UCX_SM_Shrine_Base\x00\x01Geometry"), ("S", "Mesh")], ucx_children),
                ("Material", [("S", "M_Shrine"), ("S", "")], []),
            ],
        )
        header = b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400)
        gs_b = _fbx_node(gs[0], gs[1], gs[2], len(header))
        objs_b = _fbx_node(objs[0], objs[1], objs[2], len(header) + len(gs_b))
        fbx_bytes = header + gs_b + objs_b + (b"\x00" * 13)

        spec_txt = """# Spec
## Art delivery contracts
Source files go under `Staging/`.
### ART-001 Shrine
- **Destination:** `Staging/Props/`
| File | Height | Triangles |
|---|---|---|
| `SM_Shrine_Base.fbx` | 1.8 m | ≤ 500 |
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "v0.3.0.md"
            spec.write_text(spec_txt, encoding="utf-8")
            (repo / "Staging" / "Props").mkdir(parents=True)
            (repo / "Staging" / "Props" / "SM_Shrine_Base.fbx").write_bytes(fbx_bytes)

            rep = run_art_quality_gate(spec, repo)
            self.assertEqual(rep.decision, "PASS", rep.to_markdown())
            self.assertEqual(ue_asset_path_for(parse_art_contract(spec_txt).deliverables[0]), "Content/Props/SM_Shrine_Base.uasset")

    def test_sp6_package_json_and_rc8_word_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _write(repo, "package.json", json.dumps({"name": "tools", "dependencies": {"esbuild": "^0.20.0"}}))
            sp_rep = run_security_privacy_gate(repo, paths=["package.json"])
            self.assertEqual(sp_rep.decision, "FAIL", sp_rep.to_markdown())
            self.assertTrue(any(f.check_id == "SP-6" and "esbuild" in f.message for f in sp_rep.findings))

            # RC-8: T-CORE-10 in test source must NOT satisfy T-CORE-1
            spec = repo / "docs" / "specs" / "v0.2.0.md"
            spec.parent.mkdir(parents=True)
            spec.write_text(
                "## Test plan\n| ID | Setup | Expected |\n|---|---|---|\n| T-CORE-1 | One | Pass |\n",
                encoding="utf-8",
            )
            _write(repo, "Source/MurimCore/Private/Tests/CoreTests.cpp", "// Covers T-CORE-10\n")
            rc_rep = run_correctness_maintainability_gate(repo, spec_path=spec)
            self.assertTrue(any(f.check_id == "RC-8" and "T-CORE-1" in f.message for f in rc_rep.findings), rc_rep.to_markdown())

    def test_aq5_rejects_inverted_downward_foliage_normals(self) -> None:
        spec_txt = """# Spec
## Art delivery contracts
Source files go under `Staging/`.
### ART-004 Mountain Pine
- **Destination:** `Staging/Meshes/Foliage/`
| File | Height | Triangles |
|---|---|---|
| `SM_Tree_Pine_01.fbx` | 1.8 m | ≤ 500 |
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "v0.1.0-technical-spec.md"
            spec.write_text(spec_txt, encoding="utf-8")
            foliage_dir = repo / "Staging" / "Meshes" / "Foliage"
            foliage_dir.mkdir(parents=True)

            # Downward-facing normals (Z = -0.85) must FAIL AQ-5
            bad_fbx = _make_fbx(height_m=1.8, min_y_m=0.0, normal_vec=(0.0, 0.2, -0.85))
            (foliage_dir / "SM_Tree_Pine_01.fbx").write_bytes(bad_fbx)
            bad_rep = run_art_quality_gate(spec, repo)
            self.assertEqual(bad_rep.decision, "FAIL", bad_rep.to_markdown())
            self.assertTrue(
                any(f.check_id == "AQ-5" and "downward-pointing" in f.message for f in bad_rep.findings),
                bad_rep.to_markdown(),
            )

            # Upward-facing normals (Z = +0.85) must PASS AQ-5
            good_fbx = _make_fbx(height_m=1.8, min_y_m=0.0, normal_vec=(0.0, 0.2, 0.85))
            (foliage_dir / "SM_Tree_Pine_01.fbx").write_bytes(good_fbx)
            good_rep = run_art_quality_gate(spec, repo)
            self.assertEqual(good_rep.decision, "PASS", good_rep.to_markdown())


ART_CONTRACT_SPRITE_SPEC = """# The Winds of Murim v0.3.0 · Technical spec

## 4. Art delivery contracts

Every art file is a flat painted texture or sprite: **no 3D model file of any kind is delivered or
accepted**. Source files go under `ArtSource/` with exact names. Credit each family in
`ArtSource/ART_README.md`.

**Common rules for all world art (ART-001–ART-004).**

- **Scale.** 128 pixels = 1 metre of screen plane.
- **Format.** PNG, 8 bits per channel, sRGB, straight alpha where RGBA, exact pixel sizes as listed.

**Seamless tile rules.** RGB, tiles without a visible seam on all four edges, no single feature that would make the
repeat obvious. Import: compression Default, texture group World, sRGB on, mipmaps on, filter Trilinear, address Wrap.

**Sprite rules.** RGBA with a fully transparent background (alpha 0, no matte or halo); the outer 2 pixels of the
canvas are fully transparent unless stated; the canvas and pivot are exactly as listed, with the pivot given in pixels
from the bottom-left corner. Import: texture group Pixels2D, compression UserInterface2D, no mipmaps, filter Nearest,
address Clamp, max size 4096.

**Sprite atlas (integration asset, ARCH-007).** `Content/Props/WorldProps` packs every sprite into one Paper2D atlas
page: max texture size 8192, padding 8.

### 4.1 ART-001 Ground Tiles

- **Destination:** `ArtSource/Terrain/`
- **Files (1):** `T_Terrain_MossTurf.png`
- **Format:** 16 × 16 RGB seamless tile; each depicts 16 m × 16 m of the screen plane.

### 4.2 ART-002 Banks

| Variant | Deliverable |
|---|---|
| Earth bank | `Terrain/T_Terrain_BankEarth.png`: 16 × 16 RGB seamless tile; the large embedded boulders are `T_Rock_Boulder` sprites (ART-004) |
| Lip sprite | `Props/Banks/T_Bank_Lip.png`: sprite, canvas 32 × 16, pivot `(16, 8)`. The outer 3 px at the left and right ends fade to alpha 0 |

### 4.3 ART-003 Water

- **Destination:** `ArtSource/Water/`

| Variant | Deliverable |
|---|---|
| Stream | `T_Water_Stream.png`: 16 × 16 RGB seamless tile |
| Fall and foam | `T_Water_Fall.png`: 16 × 32 RGBA; the outer 10 % on each side fades to alpha 0; address Clamp. And `T_Water_Foam.png`: 40 × 24 RGBA, an oblique foam ring centred in the image, fully transparent inside 35 % and outside 48 % of the image width from the centre measured horizontally (scaled by 0.6 vertically), address Clamp |

Water files import as textures (compression Default, texture group Effects, no mipmaps, filter Trilinear), not sprites.

### 4.4 ART-004 Rocks and Shadow

- **Destination:** `ArtSource/Props/Rocks/`; sprite rules above.

| File | Canvas px | Pivot px | Top px | Logical height |
|---|---|---|---|---|
| `T_Rock_Boulder.png` | 24 × 32 | `(12, 8)` | 14–20 | 1.8 m |

| Variant | Deliverable |
|---|---|
| Ground shadow | `ArtSource/Props/Shadows/T_Shadow_Soft.png`: sprite, canvas 32 × 20, pivot `(10, 12)`. Soft dark patch; alpha at most 0.50 anywhere and 0 on the outer 2 px |
| Atmosphere | No image file. Delivered as material parameter values |

### 4.5 ART-005 UI Frame

- **Destination:** `ArtSource/UI/`
- **Import (all):** texture group UI, compression UserInterface2D, no mipmaps, address Clamp,
  filter Bilinear.

| File | Size | Brush margin | Notes |
|---|---|---|---|
| `T_UI_OverlayPanel.png` | 16 × 16 RGBA | 4 px all sides | centre translucent (alpha 0.85–0.92) |
"""


def _sprite_png(w: int, h: int, pivot: tuple[int, int], top_px: int, margin: int = 2, alpha: int = 255) -> bytes:
    """A solid block standing on the pivot, reaching `top_px` above the pivot row."""
    px, py = pivot
    top_row = (h - py) - top_px
    x0, x1 = max(margin, px - 4), min(w - margin, px + 4)
    return _make_png(
        w,
        h,
        color_type=6,
        pixel_fn=lambda x, y: (90, 100, 80, alpha if (x0 <= x < x1 and top_row <= y < h - margin) else 0),
    )


def _oblique_foam_png(w: int = 40, h: int = 24, v_scale: float = 0.6) -> bytes:
    def px(x: int, y: int):
        d = math.hypot(x + 0.5 - w / 2.0, (y + 0.5 - h / 2.0) / v_scale)
        return (240, 245, 250, 220 if 0.37 * w <= d <= 0.46 * w else 0)

    return _make_png(w, h, color_type=6, pixel_fn=px)


def _write_valid_sprite_art_set(repo: Path) -> None:
    art_root = repo / "ArtSource"
    for sub in ("Terrain", "Water", "UI", "Props/Banks", "Props/Rocks", "Props/Shadows"):
        (art_root / sub).mkdir(parents=True, exist_ok=True)
    (art_root / "ART_README.md").write_text("# Credits\nART-001 ART-002 ART-003 ART-004 ART-005\n", encoding="utf-8")

    for rel in ("Terrain/T_Terrain_MossTurf.png", "Terrain/T_Terrain_BankEarth.png", "Water/T_Water_Stream.png"):
        (art_root / rel).write_bytes(_make_png(16, 16, color_type=2, pixel_fn=lambda x, y: (60, 110, 55)))

    (art_root / "Water" / "T_Water_Fall.png").write_bytes(
        _make_png(16, 32, color_type=6, pixel_fn=lambda x, y: (230, 235, 240, 0 if x in (0, 1, 14, 15) else 210))
    )
    (art_root / "Water" / "T_Water_Foam.png").write_bytes(_oblique_foam_png())

    # Lip: 32x16, pivot (16, 8); ends fade to alpha 0
    (art_root / "Props" / "Banks" / "T_Bank_Lip.png").write_bytes(
        _make_png(32, 16, color_type=6, pixel_fn=lambda x, y: (70, 100, 60, 255 if (3 <= x < 29 and 2 <= y < 14) else 0))
    )
    # Boulder: 24x32, pivot (12, 8), top 14-20 px above the pivot row
    (art_root / "Props" / "Rocks" / "T_Rock_Boulder.png").write_bytes(_sprite_png(24, 32, (12, 8), 17))
    # Shadow: 32x20, pivot (10, 12), alpha <= 0.5
    (art_root / "Props" / "Shadows" / "T_Shadow_Soft.png").write_bytes(_sprite_png(32, 20, (10, 12), 4, alpha=110))

    (art_root / "UI" / "T_UI_OverlayPanel.png").write_bytes(
        _make_png(16, 16, color_type=6, pixel_fn=lambda x, y: (30, 50, 45, 225))
    )


class TestArtQualityGateSpriteContract(unittest.TestCase):
    def _repo(self, tmp: str) -> tuple[Path, Path]:
        repo = Path(tmp)
        spec = repo / "docs" / "specs" / "v0.3.0-technical.md"
        spec.parent.mkdir(parents=True)
        spec.write_text(ART_CONTRACT_SPRITE_SPEC, encoding="utf-8")
        _write_valid_sprite_art_set(repo)
        return repo, spec

    def test_parses_tile_sprite_and_texture_rules_separately(self) -> None:
        parsed = parse_art_contract(ART_CONTRACT_SPRITE_SPEC)
        self.assertTrue(parsed.forbid_models)
        self.assertEqual(len(parsed.skipped_non_file_items), 1)
        by_name = {d.filename: d for d in parsed.deliverables}
        self.assertEqual(
            set(by_name),
            {
                "T_Terrain_MossTurf.png",
                "T_Terrain_BankEarth.png",
                "T_Bank_Lip.png",
                "T_Water_Stream.png",
                "T_Water_Fall.png",
                "T_Water_Foam.png",
                "T_Rock_Boulder.png",
                "T_Shadow_Soft.png",
                "T_UI_OverlayPanel.png",
            },
        )
        self.assertTrue(all(d.kind == "texture" for d in parsed.deliverables))

        # Seamless tiles: wrapped world textures; never sprite settings.
        for name in ("T_Terrain_MossTurf.png", "T_Terrain_BankEarth.png", "T_Water_Stream.png"):
            rule = by_name[name].texture_rule
            self.assertFalse(rule.is_sprite, name)
            self.assertTrue(rule.seamless_4way, name)
            self.assertEqual((rule.width, rule.height, rule.channels), (16, 16, "RGB"), name)
            imp = rule.import_settings
            self.assertEqual((imp["address_x"], imp["address_y"]), ("Wrap", "Wrap"), name)
            expected = ("Effects", False) if name == "T_Water_Stream.png" else ("World", True)
            # The water subsection's "import as textures (...)" clause applies to its tile too.
            self.assertEqual((imp["texture_group"], imp["mipmaps"]), expected, name)
            self.assertEqual(imp["compression"], "Default", name)

        # World sprites: sprite rules, pivot, top range, transparent margin.
        boulder = by_name["T_Rock_Boulder.png"].texture_rule
        self.assertTrue(boulder.is_sprite)
        self.assertEqual((boulder.width, boulder.height, boulder.channels), (24, 32, "RGBA"))
        self.assertEqual(boulder.pivot_px, (12, 8))
        self.assertEqual((boulder.top_px_min, boulder.top_px_max), (14, 20))
        self.assertEqual(boulder.margin_px, 2)
        imp = boulder.import_settings
        self.assertEqual(
            (imp["texture_group"], imp["compression"], imp["mipmaps"], imp["filter"], imp["max_texture_size"]),
            ("Pixels2D", "UserInterface2D", False, "Nearest", 4096),
        )
        self.assertEqual((imp["address_x"], imp["address_y"]), ("Clamp", "Clamp"))

        lip = by_name["T_Bank_Lip.png"].texture_rule
        self.assertTrue(lip.is_sprite)
        self.assertEqual((lip.width, lip.height, lip.pivot_px, lip.outer_lr_fade_px), (32, 16, (16, 8), 3))
        self.assertEqual(by_name["T_Bank_Lip.png"].rel_path, "ArtSource/Props/Banks/T_Bank_Lip.png")

        shadow = by_name["T_Shadow_Soft.png"].texture_rule
        self.assertTrue(shadow.is_sprite)
        self.assertEqual((shadow.pivot_px, shadow.max_alpha, shadow.margin_px), ((10, 12), 0.5, 2))
        self.assertEqual(by_name["T_Shadow_Soft.png"].rel_path, "ArtSource/Props/Shadows/T_Shadow_Soft.png")

        # Plain textures take the subsection's "import as textures (...)" settings.
        fall = by_name["T_Water_Fall.png"].texture_rule
        self.assertFalse(fall.is_sprite)
        self.assertEqual(fall.outer_lr_fade_pct, 10.0)
        self.assertEqual((fall.import_settings["texture_group"], fall.import_settings["mipmaps"]), ("Effects", False))
        self.assertEqual(fall.import_settings["address_x"], "Clamp")
        foam = by_name["T_Water_Foam.png"].texture_rule
        self.assertEqual(
            (foam.ring_inner_transparent_pct, foam.ring_outer_transparent_pct, foam.ring_vertical_scale),
            (35.0, 48.0, 0.6),
        )

        # UI textures keep their own subsection import settings, including the wrapped second line.
        panel = by_name["T_UI_OverlayPanel.png"].texture_rule.import_settings
        self.assertEqual((panel["texture_group"], panel["compression"], panel["filter"]), ("UI", "UserInterface2D", "Bilinear"))
        self.assertFalse(panel["mipmaps"])
        self.assertNotIn("max_texture_size", panel)

    def test_valid_sprite_art_delivery_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = self._repo(tmp)
            report = run_art_quality_gate(spec, repo)
            self.assertEqual(report.decision, "PASS", report.to_markdown())
            self.assertEqual(report.exit_code, EXIT_PASS)
            self.assertEqual(report.findings, [], report.to_markdown())
            statuses = {c.check_id: c.status for c in report.checks}
            self.assertEqual(statuses["AQ-5"], "PASS")
            self.assertEqual(statuses["AQ-7"], "PASS")

    def test_detects_sprite_pixel_failures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = self._repo(tmp)
            art_root = repo / "ArtSource"
            # Too tall: 26 px above the pivot row (contract 14-20), and it reaches the canvas edge
            (art_root / "Props" / "Rocks" / "T_Rock_Boulder.png").write_bytes(_sprite_png(24, 32, (12, 8), 24, margin=0))
            # Shadow too opaque
            (art_root / "Props" / "Shadows" / "T_Shadow_Soft.png").write_bytes(_sprite_png(32, 20, (10, 12), 4, alpha=200))
            # Lip ends do not fade out, and no transparency at all
            (art_root / "Props" / "Banks" / "T_Bank_Lip.png").write_bytes(
                _make_png(32, 16, color_type=6, pixel_fn=lambda x, y: (70, 100, 60, 255))
            )
            # A top-down (circular) ring is not the contracted oblique ring
            (art_root / "Water" / "T_Water_Foam.png").write_bytes(_oblique_foam_png(v_scale=1.0))

            report = run_art_quality_gate(spec, repo)
            self.assertEqual(report.decision, "FAIL", report.to_markdown())
            msgs = [f"{f.location}: {f.message}" for f in report.findings if f.check_id == "AQ-4"]
            joined = "\n".join(msgs)
            self.assertIn("T_Rock_Boulder.png: `ART-004` highest opaque pixel is 24 px above the pivot row", joined)
            self.assertIn("T_Rock_Boulder.png: `ART-004` outer 2 px of the canvas contains", joined)
            self.assertIn("T_Shadow_Soft.png: `ART-004` maximum alpha is 0.78", joined)
            self.assertIn("T_Bank_Lip.png: `ART-002` requires alpha transparency", joined)
            self.assertIn("T_Bank_Lip.png: `ART-002` left/right outer edges", joined)
            self.assertIn("T_Water_Foam.png: `ART-003` radial foam ring", joined)

    def test_detects_sprite_off_pivot_and_empty_sprite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = self._repo(tmp)
            # A canvas large enough for the subject to sit well away from its pivot.
            spec.write_text(
                ART_CONTRACT_SPRITE_SPEC.replace(
                    "| `T_Rock_Boulder.png` | 24 × 32 | `(12, 8)` |", "| `T_Rock_Boulder.png` | 64 × 64 | `(32, 8)` |"
                ),
                encoding="utf-8",
            )
            boulder = repo / "ArtSource" / "Props" / "Rocks" / "T_Rock_Boulder.png"
            # Right height (18 px above the pivot row) but floating at the left edge, away from the pivot
            boulder.write_bytes(
                _make_png(64, 64, color_type=6, pixel_fn=lambda x, y: (90, 100, 80, 255 if (2 <= x < 7 and 38 <= y < 42) else 0))
            )
            report = run_art_quality_gate(spec, repo, art_ids=["ART-004"])
            self.assertEqual(report.decision, "PASS", report.to_markdown())  # advisory only
            self.assertTrue(
                any(f.check_id == "AQ-4" and f.severity == "MEDIUM" and "within 16 px of its pivot" in f.message for f in report.findings),
                report.to_markdown(),
            )
            # Faint pixels only: nothing opaque to measure
            boulder.write_bytes(
                _make_png(64, 64, color_type=6, pixel_fn=lambda x, y: (90, 100, 80, 40 if (24 <= x < 40 and 30 <= y < 60) else 0))
            )
            report = run_art_quality_gate(spec, repo, art_ids=["ART-004"])
            self.assertEqual(report.decision, "FAIL")
            self.assertTrue(any("no opaque pixels" in f.message for f in report.findings), report.to_markdown())

    def test_mipmapped_non_power_of_two_tile_fails_but_ui_and_no_mip_sprites_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = self._repo(tmp)
            spec.write_text(
                ART_CONTRACT_SPRITE_SPEC.replace(
                    "- **Format:** 16 × 16 RGB seamless tile;", "- **Format:** 20 × 16 RGB seamless tile;"
                ),
                encoding="utf-8",
            )
            (repo / "ArtSource" / "Terrain" / "T_Terrain_MossTurf.png").write_bytes(
                _make_png(20, 16, color_type=2, pixel_fn=lambda x, y: (60, 110, 55))
            )
            report = run_art_quality_gate(spec, repo)
            self.assertEqual(report.decision, "FAIL", report.to_markdown())
            aq7 = [f for f in report.findings if f.check_id == "AQ-7"]
            self.assertEqual([f.location for f in aq7], ["ArtSource/Terrain/T_Terrain_MossTurf.png"], report.to_markdown())

    def test_sprite_contract_rejects_any_model_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = self._repo(tmp)
            rocks = repo / "ArtSource" / "Props" / "Rocks"
            (rocks / "SM_Rock_Boulder.fbx").write_bytes(_make_fbx(height_m=1.8, min_y_m=-0.5, radius_m=1.0, num_tris=4))
            (rocks / "rock_extra.obj").write_text("v 0 0 0\n", encoding="utf-8")

            report = run_art_quality_gate(spec, repo)
            self.assertEqual(report.decision, "FAIL", report.to_markdown())
            aq5 = sorted(f.location for f in report.findings if f.check_id == "AQ-5")
            self.assertEqual(
                aq5,
                [
                    "ArtSource/Props/Rocks/SM_Rock_Boulder.fbx",
                    "ArtSource/Props/Rocks/rock_extra.obj",
                ],
            )
            # Explicit --paths are scanned too, and the model is reported once (AQ-5, not AQ-2)
            scoped = run_art_quality_gate(spec, repo, paths=["ArtSource/Props/Rocks"])
            self.assertEqual(scoped.decision, "FAIL")
            self.assertEqual(len([f for f in scoped.findings if f.check_id == "AQ-5"]), 2)
            self.assertFalse([f for f in scoped.findings if f.check_id == "AQ-2"], scoped.to_markdown())

    def test_mesh_contract_keeps_fbx_checks(self) -> None:
        parsed = parse_art_contract(ART_CONTRACT_SPEC)
        self.assertFalse(parsed.forbid_models)
        self.assertTrue(any(d.kind == "model" for d in parsed.deliverables))
        self.assertFalse(any(d.texture_rule.is_sprite for d in parsed.deliverables if d.texture_rule))


class TestCliRunner(unittest.TestCase):
    def test_cli_list_and_json_output(self) -> None:
        runner = ROOT / "run_gates.py"
        proc = subprocess.run(
            [sys.executable, str(runner), "--list"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("product-spec", proc.stdout)
        self.assertIn("art-quality", proc.stdout)
        self.assertIn("correctness-maintainability", proc.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "v0.2.0.md"
            spec.write_text(VALID_PRODUCT_SPEC, encoding="utf-8")
            proc2 = subprocess.run(
                [sys.executable, str(runner), "product-spec", "art-inventory", "--spec", str(spec), "--repo", str(repo), "--format", "json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc2.returncode, 0, proc2.stdout + proc2.stderr)
            payload = json.loads(proc2.stdout)
            self.assertEqual(payload["overall_decision"], "PASS")
            self.assertEqual(len(payload["gates"]), 2)

            tech_spec = repo / "docs" / "specs" / "v0.2.0-technical-spec.md"
            tech_spec.parent.mkdir(parents=True, exist_ok=True)
            tech_spec.write_text(ART_CONTRACT_SPEC, encoding="utf-8")
            _write_valid_art_set(repo)
            proc3 = subprocess.run(
                [sys.executable, str(runner), "art-quality", "--spec", str(tech_spec), "--repo", str(repo), "--format", "json"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc3.returncode, 0, proc3.stdout + proc3.stderr)
            payload3 = json.loads(proc3.stdout)
            self.assertEqual(payload3["overall_decision"], "PASS")
            self.assertEqual(payload3["gates"][0]["gate"], "Art Quality")

            # Combined product + technical spec run using --spec and --product-spec
            prod_in_specs = repo / "docs" / "specs" / "v0.2.0.md"
            prod_in_specs.write_text(VALID_PRODUCT_SPEC, encoding="utf-8")
            tech_spec.write_text(VALID_TECH_SPEC, encoding="utf-8")
            proc4 = subprocess.run(
                [
                    sys.executable,
                    str(runner),
                    "product-spec",
                    "art-inventory",
                    "requirements-architecture",
                    "security-privacy",
                    "--spec",
                    str(tech_spec),
                    "--product-spec",
                    str(prod_in_specs),
                    "--repo",
                    str(repo),
                    "--no-git",
                    "--format",
                    "json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc4.returncode, 0, proc4.stdout + proc4.stderr)
            payload4 = json.loads(proc4.stdout)
            self.assertEqual(payload4["overall_decision"], "PASS")
            self.assertEqual(len(payload4["gates"]), 4)


def _make_multislot_fbx(
    slot_specs: list[tuple[str, tuple[float, float]]],
    uv1_range: tuple[float, float] | None = None,
    height_m: float = 2.0,
) -> bytes:
    """Build a synthetic Z-up binary FBX 7.4 mesh with per-polygon material slots, UV0, and optional UV1."""
    verts: list[float] = []
    indices: list[int] = []
    uv0: list[float] = []
    uv1: list[float] = []
    normals: list[float] = []
    poly_mats: list[int] = []

    for slot_idx, (_, uv_span) in enumerate(slot_specs):
        base = len(verts) // 3
        # Z-up coordinates in cm: triangle extending from (0,0,0) to (100, 0, height_m*100)
        z_top = height_m * 100.0 if slot_idx == 0 else height_m * 50.0
        verts.extend([0.0, 0.0, 0.0, 100.0, 0.0, 0.0, 0.0, 0.0, z_top])
        indices.extend([base, base + 1, ~(base + 2)])
        u_lo, u_hi = uv_span
        uv0.extend([u_lo, u_lo, u_hi, u_lo, u_lo, u_hi])
        if uv1_range is not None:
            w_lo, w_hi = uv1_range
            uv1.extend([w_lo, w_lo, w_hi, w_lo, w_lo, w_hi])
        normals.extend([0.0, 0.0, 1.0] * 3)
        poly_mats.append(slot_idx)

    geom_children = [
        ("Vertices", [("d", verts)], []),
        ("PolygonVertexIndex", [("i", indices)], []),
        ("LayerElementNormal", [("I", 0)], [("Normals", [("d", normals)], [])]),
        (
            "LayerElementMaterial",
            [("I", 0)],
            [
                ("MappingInformationType", [("S", "ByPolygon")], []),
                ("Materials", [("i", poly_mats)], []),
            ],
        ),
        (
            "LayerElementUV",
            [("I", 0)],
            [
                ("Name", [("S", "UVMap")], []),
                ("MappingInformationType", [("S", "ByPolygonVertex")], []),
                ("UV", [("d", uv0)], []),
            ],
        ),
    ]
    if uv1_range is not None:
        geom_children.append(
            (
                "LayerElementUV",
                [("I", 1)],
                [
                    ("Name", [("S", "LightmapUV")], []),
                    ("MappingInformationType", [("S", "ByPolygonVertex")], []),
                    ("UV", [("d", uv1)], []),
                ],
            )
        )

    obj_children = [("Geometry", [("S", "Mesh0"), ("S", "Mesh")], geom_children)]
    for mat_name, _ in slot_specs:
        obj_children.append(("Material", [("S", f"{mat_name}\x00\x01Material"), ("S", "")], []))

    gs = (
        "GlobalSettings",
        [],
        [
            (
                "Properties70",
                [],
                [
                    ("P", [("S", "UnitScaleFactor"), ("S", "double"), ("S", "Number"), ("S", ""), ("D", 1.0)], []),
                    ("P", [("S", "UpAxis"), ("S", "int"), ("S", "Integer"), ("S", ""), ("I", 2)], []),
                ],
            )
        ],
    )
    objs = ("Objects", [], obj_children)
    header = b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400)
    pos = len(header)
    gs_b = _fbx_node(gs[0], gs[1], gs[2], pos)
    pos += len(gs_b)
    objs_b = _fbx_node(objs[0], objs[1], objs[2], pos)
    return header + gs_b + objs_b + (b"\x00" * 13)


def _make_airy_foliage_png(width: int = 64, height: int = 64, mode: str = "airy_35") -> bytes:
    """Create deterministic RGBA botanical cutout PNGs for airy vs solid fill contract tests."""
    if mode == "solid_68":
        # Solid block covering ~68% of the canvas with zero interior sky-gap perforations
        def px_fn(x: int, y: int) -> tuple[int, int, int, int]:
            inside = 6 <= x < 58 and 6 <= y < 60
            return (65, 110, 55, 255 if inside else 0)
    elif mode == "solid_35":
        # Solid block covering ~35% of the canvas with zero interior sky-gap perforations
        def px_fn(x: int, y: int) -> tuple[int, int, int, int]:
            inside = 13 <= x < 51 and 13 <= y < 51
            return (65, 110, 55, 255 if inside else 0)
    elif mode == "sparse_15":
        # Very sparse spray (~15% fill, below [22%, 48%] airy windows)
        def px_fn(x: int, y: int) -> tuple[int, int, int, int]:
            inside = 8 <= x < 56 and 8 <= y < 56 and ((x + y) % 7 == 0)
            return (65, 110, 55, 255 if inside else 0)
    else:
        # Airy botanical branching spray (~33.5% opaque fill with >= 8% interior sky-gap perforations)
        def px_fn(x: int, y: int) -> tuple[int, int, int, int]:
            in_crown = 4 <= x < 60 and 4 <= y < 60
            is_branch = in_crown and ((x % 4 == 0) or (y % 4 == 0))
            return (65, 110, 55, 255 if is_branch else 0)
    return _make_png(width, height, color_type=6, pixel_fn=px_fn)


class TestPhaseBArtPipelineTooling(unittest.TestCase):
    """Deterministic stdlib unit tests T-TOOL-01..T-TOOL-04 (v0.1.3 PB-01 / DEC-061)."""

    def test_t_tool_01_multi_slot_material_caps(self) -> None:
        """T-TOOL-01: Validate 1, 2, 3, 6, and 7 material slots against contract & category caps."""
        spec_txt = """# Technical Spec
## Art Delivery Contracts
Source files go under `Staging/`.
### ART-003 Deciduous Trees
- **Destination:** `Staging/Meshes/Foliage/`
| File | Height | Triangles | Rules & Notes |
|---|---|---|---|
| `SM_Tree_Deciduous_01.fbx` | 2.0 m | <= 500 | Binary FBX 7.4+, Z-up, single mesh, up to 2 materials |
| `SM_Tree_Pine_01.fbx` | 2.0 m | <= 500 | Binary FBX 7.4+, Z-up, single mesh |
### ART-007 Cliffs
- **Destination:** `Staging/Meshes/Rocks/`
| File | Height | Triangles | Rules & Notes |
|---|---|---|---|
| `SM_Rock_Cliff_01.fbx` | 2.0 m | <= 500 | Binary FBX 7.4+, Z-up, single mesh, single material |
### ART-020 Architectural Kit
- **Destination:** `Staging/Meshes/Architecture/`
| File | Height | Triangles | Rules & Notes |
|---|---|---|---|
| `SM_Arch_Pavilion_01.fbx` | 2.0 m | <= 500 | Binary FBX 7.4+, Z-up, single mesh, up to 6 materials |
| `SM_Arch_Hall_01.fbx` | 2.0 m | <= 500 | Binary FBX 7.4+, Z-up, single mesh |
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "spec.md"
            spec.write_text(spec_txt, encoding="utf-8")
            for sub in ("Foliage", "Rocks", "Architecture"):
                (repo / "Staging" / "Meshes" / sub).mkdir(parents=True, exist_ok=True)

            # Passing cases: 1-slot & 2-slot trees, category-default 2-slot pine, 1-slot rock, 6-slot arch kits
            (repo / "Staging/Meshes/Foliage/SM_Tree_Deciduous_01.fbx").write_bytes(
                _make_multislot_fbx([("MI_Bark_Wrap", (0.0, 1.0)), ("MI_Foliage_Clamp", (0.0, 1.0))])
            )
            (repo / "Staging/Meshes/Foliage/SM_Tree_Pine_01.fbx").write_bytes(
                _make_multislot_fbx([("MI_Bark_Wrap", (0.0, 1.0)), ("MI_Foliage_Clamp", (0.0, 1.0))])
            )
            (repo / "Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx").write_bytes(
                _make_multislot_fbx([("M_Rock", (0.0, 1.0))])
            )
            arch_6 = [(f"MI_Arch_{i}_Wrap", (0.0, 1.0)) for i in range(6)]
            (repo / "Staging/Meshes/Architecture/SM_Arch_Pavilion_01.fbx").write_bytes(_make_multislot_fbx(arch_6))
            (repo / "Staging/Meshes/Architecture/SM_Arch_Hall_01.fbx").write_bytes(_make_multislot_fbx(arch_6))

            rep_ok = run_art_quality_gate(spec, repo)
            self.assertEqual(rep_ok.decision, "PASS", rep_ok.to_markdown())

            # 1-slot tree also passes `up to 2 materials`
            (repo / "Staging/Meshes/Foliage/SM_Tree_Deciduous_01.fbx").write_bytes(
                _make_multislot_fbx([("M_MurimFoliage", (0.0, 1.0))])
            )
            rep_one = run_art_quality_gate(spec, repo, art_ids=["ART-003"])
            self.assertEqual(rep_one.decision, "PASS", rep_one.to_markdown())

            # Failing cases: 3-slot tree, 2-slot single-surface rock, 7-slot arch kit
            (repo / "Staging/Meshes/Foliage/SM_Tree_Deciduous_01.fbx").write_bytes(
                _make_multislot_fbx([("MI_Bark", (0.0, 1.0)), ("MI_Leaf", (0.0, 1.0)), ("MI_Extra", (0.0, 1.0))])
            )
            (repo / "Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx").write_bytes(
                _make_multislot_fbx([("M_Rock0", (0.0, 1.0)), ("M_Rock1", (0.0, 1.0))])
            )
            (repo / "Staging/Meshes/Architecture/SM_Arch_Pavilion_01.fbx").write_bytes(
                _make_multislot_fbx([(f"MI_Arch_{i}", (0.0, 1.0)) for i in range(7)])
            )
            rep_fail = run_art_quality_gate(spec, repo)
            self.assertEqual(rep_fail.decision, "FAIL", rep_fail.to_markdown())
            bad_locs = {f.location for f in rep_fail.findings if f.check_id == "AQ-5"}
            self.assertIn("Staging/Meshes/Foliage/SM_Tree_Deciduous_01.fbx", bad_locs)
            self.assertIn("Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx", bad_locs)
            self.assertIn("Staging/Meshes/Architecture/SM_Arch_Pavilion_01.fbx", bad_locs)

    def test_t_tool_02_scoped_uv0_clamp_vs_wrap_and_optional_uv1(self) -> None:
        """T-TOOL-02: Enforce UV0 in [-0.005, 1.005] on Clamp slots, allow Wrap tiling, and allow omitted/custom UV1."""
        spec_txt = """# Technical Spec
## Art Delivery Contracts
Source files go under `Staging/`.
### ART-002 Stream
- **Destination:** `Staging/Meshes/Water/`
| File | Height | Triangles | Rules & Notes |
|---|---|---|---|
| `SM_StreamRibbon_01.fbx` | 2.0 m | <= 500 | Binary FBX 7.4+, Z-up, single mesh, single material (Wrap spline UVs permitted under DEC-061) |
### ART-003 Tree
- **Destination:** `Staging/Meshes/Foliage/`
| File | Height | Triangles | Rules & Notes |
|---|---|---|---|
| `SM_Tree_Deciduous_01.fbx` | 2.0 m | <= 500 | Binary FBX 7.4+, Z-up, single mesh, up to 2 materials |
### ART-006 Groundcover
- **Destination:** `Staging/Meshes/Foliage/`
| File | Height | Triangles | Rules & Notes |
|---|---|---|---|
| `SM_Groundcover_Grass_01.fbx` | 2.0 m | <= 500 | Binary FBX 7.4+, Z-up, single mesh, single material |
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "spec.md"
            spec.write_text(spec_txt, encoding="utf-8")
            (repo / "Staging/Meshes/Water").mkdir(parents=True)
            (repo / "Staging/Meshes/Foliage").mkdir(parents=True)

            # Wrap single-slot [-4, +4] w/ omitted UV1, 2-slot tree (Wrap [-4, +4] + Clamp [-0.004, 1.004]) w/ custom UV1
            (repo / "Staging/Meshes/Water/SM_StreamRibbon_01.fbx").write_bytes(
                _make_multislot_fbx([("M_Water_Wrap", (-4.0, 4.0))], uv1_range=None)
            )
            (repo / "Staging/Meshes/Foliage/SM_Tree_Deciduous_01.fbx").write_bytes(
                _make_multislot_fbx(
                    [("MI_Bark_Wrap", (-4.0, 4.0)), ("MI_Foliage_Clamp", (-0.004, 1.004))],
                    uv1_range=(-8.0, 24.0),
                )
            )
            (repo / "Staging/Meshes/Foliage/SM_Groundcover_Grass_01.fbx").write_bytes(
                _make_multislot_fbx([("M_Grass_Clamp", (0.0, 1.0))], uv1_range=None)
            )
            rep_pass = run_art_quality_gate(spec, repo)
            self.assertEqual(rep_pass.decision, "PASS", rep_pass.to_markdown())

            # Out-of-range Clamp UV0 [-0.5, 1.4] must fail on both 2-slot tree foliage slot & 1-slot grass
            (repo / "Staging/Meshes/Foliage/SM_Tree_Deciduous_01.fbx").write_bytes(
                _make_multislot_fbx(
                    [("MI_Bark_Wrap", (-4.0, 4.0)), ("MI_Foliage_Clamp", (-0.5, 1.4))],
                    uv1_range=None,
                )
            )
            (repo / "Staging/Meshes/Foliage/SM_Groundcover_Grass_01.fbx").write_bytes(
                _make_multislot_fbx([("M_Grass_Clamp", (-0.5, 1.4))], uv1_range=None)
            )
            rep_fail = run_art_quality_gate(spec, repo)
            self.assertEqual(rep_fail.decision, "FAIL", rep_fail.to_markdown())
            clamp_msgs = [f.message for f in rep_fail.findings if f.check_id == "AQ-5"]
            self.assertEqual(len(clamp_msgs), 2, rep_fail.to_markdown())
            self.assertTrue(any("Clamp/cutout slot 1" in m for m in clamp_msgs))

            # Explicit static lighting enabled requires UV1
            static_spec = spec_txt.replace("single mesh, single material |", "single mesh, single material, r.AllowStaticLighting=True |")
            spec.write_text(static_spec, encoding="utf-8")
            (repo / "Staging/Meshes/Foliage/SM_Groundcover_Grass_01.fbx").write_bytes(
                _make_multislot_fbx([("M_Grass_Clamp", (0.0, 1.0))], uv1_range=None)
            )
            rep_static = run_art_quality_gate(spec, repo, art_ids=["ART-006"])
            self.assertEqual(rep_static.decision, "FAIL", rep_static.to_markdown())
            self.assertTrue(any("UV1" in f.message for f in rep_static.findings))

    def test_t_tool_03_airy_botanical_fill_windows_and_sky_gap_contracts(self) -> None:
        """T-TOOL-03: Validate airy botanical fill windows [22%, 48%] + >= 8% sky-gap perforations vs solid 68%."""
        spec_txt = """# Technical Spec
## Art Delivery Contracts
Source files go under `Staging/`.
### ART-004 Pine
- **Destination:** `Staging/Textures/Foliage/`
| File | Size | Format & Import Rules |
|---|---|---|
| `T_Leaf_Pine_D.png` | 64 × 64 | 8-bit RGBA PNG, alpha cutout, airy fill [28%, 48%], sky-gap >= 8%, address Clamp |
### ART-005 Bamboo
- **Destination:** `Staging/Textures/Foliage/`
| File | Size | Format & Import Rules |
|---|---|---|
| `T_Bamboo_CulmLeaf_D.png` | 64 × 64 | 8-bit RGBA PNG, alpha cutout, airy fill [22%, 42%], sky-gap >= 8%, address Clamp |
### ART-003 Deciduous
- **Destination:** `Staging/Textures/Foliage/`
| File | Size | Format & Import Rules |
|---|---|---|
| `T_Leaf_Deciduous_D.png` | 64 × 64 | 8-bit RGBA PNG, alpha cutout, airy fill [26%, 46%], sky-gap >= 8%, address Clamp |
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            spec = repo / "spec.md"
            spec.write_text(spec_txt, encoding="utf-8")
            fdir = repo / "Staging" / "Textures" / "Foliage"
            fdir.mkdir(parents=True)

            airy_png = _make_airy_foliage_png(64, 64, mode="airy_35")
            for fn in ("T_Leaf_Pine_D.png", "T_Bamboo_CulmLeaf_D.png", "T_Leaf_Deciduous_D.png"):
                (fdir / fn).write_bytes(airy_png)

            rep_ok = run_art_quality_gate(spec, repo)
            self.assertEqual(rep_ok.decision, "PASS", rep_ok.to_markdown())

            # Solid 68% cushion, sparse 15% cutout, and gap-free 35% solid block must all fail AQ-4
            (fdir / "T_Leaf_Pine_D.png").write_bytes(_make_airy_foliage_png(64, 64, mode="solid_68"))
            (fdir / "T_Bamboo_CulmLeaf_D.png").write_bytes(_make_airy_foliage_png(64, 64, mode="sparse_15"))
            (fdir / "T_Leaf_Deciduous_D.png").write_bytes(_make_airy_foliage_png(64, 64, mode="solid_35"))

            rep_fail = run_art_quality_gate(spec, repo)
            self.assertEqual(rep_fail.decision, "FAIL", rep_fail.to_markdown())
            aq4_msgs: dict[str, str] = {}
            for f in rep_fail.findings:
                if f.check_id == "AQ-4":
                    aq4_msgs[f.location] = f"{aq4_msgs.get(f.location, '')} {f.message}".strip()
            self.assertIn("outside airy window", aq4_msgs["Staging/Textures/Foliage/T_Leaf_Pine_D.png"])
            self.assertIn("outside airy window", aq4_msgs["Staging/Textures/Foliage/T_Bamboo_CulmLeaf_D.png"])
            self.assertIn("sky-gap perforations", aq4_msgs["Staging/Textures/Foliage/T_Leaf_Deciduous_D.png"])

    def test_t_tool_04_v020_spec_contracts_version_and_playtest_harness_regression(self) -> None:
        """T-TOOL-04: Verify v0.2.0 version sync, 27 ART-003..029 specs, urban Wrap density band, and dual-tier harness."""
        from gates.art_quality_gate import (
            URBAN_WRAP_TEXEL_DENSITY_MAX_PXM,
            URBAN_WRAP_TEXEL_DENSITY_MIN_PXM,
            WRAP_TEXEL_DENSITY_MAX_PXM,
            WRAP_TEXEL_DENSITY_MIN_PXM,
            get_wrap_texel_density_band,
        )

        repo_root = ROOT.parent
        version_str = (repo_root / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(version_str, r"^\d+\.\d+\.\d+$")
        ver_tuple = tuple(int(x) for x in version_str.split("."))
        self.assertGreaterEqual(ver_tuple, (0, 2, 2))
        ini_text = (repo_root / "Config" / "DefaultGame.ini").read_text(encoding="utf-8")
        self.assertIn(f"ProjectVersion={version_str}", ini_text)
        self.assertIn('DirectoriesToAlwaysStageAsNonUFS=(Path="../Build/Notices")', ini_text)
        self.assertIn('+MapsToCook=(FilePath="/Game/Maps/L_ShuangjinCrossings")', ini_text)

        theme_data = json.loads((repo_root / "Content" / "Data" / "UIThemeConfig.json").read_text(encoding="utf-8"))
        self.assertEqual(theme_data["palette"]["disabledMutedSlateHex"], "#938D83")

        # Home Valley clearing pads preserved intact for P2-1 regression (DEC-096)
        valley_data = json.loads((repo_root / "Content" / "Data" / "ValleyBounds.json").read_text(encoding="utf-8"))
        pads = {p["id"]: p for p in valley_data.get("clearingPads", [])}
        self.assertEqual(set(pads.keys()), {"VillageClearing", "EastPoolsideMeadow", "LowerBench", "UpperBench"})

        # Verify urban eye-level Wrap texel density band [256, 1024] vs macro [128, 512]
        self.assertEqual((URBAN_WRAP_TEXEL_DENSITY_MIN_PXM, URBAN_WRAP_TEXEL_DENSITY_MAX_PXM), (256.0, 1024.0))
        self.assertEqual(
            get_wrap_texel_density_band("Staging/Meshes/Shuangjin/Kits/SM_Kit_D1_Wall_01.fbx"),
            (URBAN_WRAP_TEXEL_DENSITY_MIN_PXM, URBAN_WRAP_TEXEL_DENSITY_MAX_PXM),
        )
        self.assertEqual(
            get_wrap_texel_density_band("Staging/Meshes/Foliage/SM_Tree_Deciduous_01.fbx"),
            (WRAP_TEXEL_DENSITY_MIN_PXM, WRAP_TEXEL_DENSITY_MAX_PXM),
        )

        v020_spec = repo_root / "docs" / "specs" / "v0.2.0-technical-spec.md"
        parsed = parse_art_contract(v020_spec.read_text(encoding="utf-8"))
        art_ids = {d.art_id for d in parsed.deliverables}
        self.assertEqual(len(art_ids), 27)
        for num in range(3, 30):
            self.assertIn(f"ART-{num:03d}", art_ids)

        models = {d.filename: d.model_rule for d in parsed.deliverables if d.kind == "model"}
        textures = {d.filename: d.texture_rule for d in parsed.deliverables if d.kind == "texture"}
        self.assertEqual(models["SM_Door_SingleHinged_01.fbx"].max_materials, 3)
        self.assertEqual(models["SM_Landmark_GrandTeahouse_Ext.fbx"].max_materials, 6)
        self.assertIn("T_Shuangjin_H16.png", textures)
        self.assertIn("T_Shuangjin_Mask_InteriorDry.png", textures)
        self.assertIn("T_UI_CompassRibbonFrame.png", textures)
        self.assertNotIn("T_UI_CompassBase.png", textures)
        self.assertNotIn("T_UI_Icon_Clock_Pause.png", textures)

        # Verify playtest harness alignment for baselines, historical 48-view manifest, PT-15 exclusion (DEC-161) & tier-host routing
        playtest_dir = repo_root / "tests" / "playtest"
        if str(playtest_dir) not in sys.path:
            sys.path.insert(0, str(playtest_dir))
        import run_playtests  # type: ignore

        self.assertTrue(
            run_playtests.DEFAULT_BASELINES_DIR.is_dir(),
            f"DEFAULT_BASELINES_DIR must point to an existing baseline folder: {run_playtests.DEFAULT_BASELINES_DIR}",
        )
        self.assertEqual(len(run_playtests.HISTORICAL_V020_STANDARD_VIEWS), 48)
        self.assertEqual(len(run_playtests.EXPECTED_CAPTURE_PNGS), 62)
        self.assertEqual(len(run_playtests.PT30_PARITY_BOARDS), 8)
        self.assertEqual(run_playtests.expected_dimensions_for_png("PT-01-title.png"), (2560, 1440))
        self.assertEqual(run_playtests.expected_dimensions_for_png("PT-03-low-d1-wharves.png"), (1920, 1080))
        self.assertEqual(run_playtests.expected_dimensions_for_png("PT-13-settings-720p.png"), (1280, 720))
        self.assertEqual(run_playtests.expected_dimensions_for_png("PT-13-settings-ultrawide.png"), (3440, 1440))

        # Verify all 29 active PT-* scripts (excluding PT-15 per DEC-161) validate and --tier-host low filters cleanly
        scripts_dir = repo_root / "tests" / "playtest" / "scripts"
        discovered = run_playtests.discover_scripts(scripts_dir, None)
        self.assertEqual(len(discovered), 29)
        self.assertNotIn("PT-15", {sp.stem for sp in discovered})
        parsed = []
        for sp in discovered:
            ok_s, s_data, s_msg = run_playtests.validate_script_schema(sp)
            self.assertTrue(ok_s, f"{sp.name}: {s_msg}")
            parsed.append((sp, s_data))
        low_filtered = run_playtests.filter_scripts_for_tier_host(parsed, "low")
        self.assertEqual({sp.stem for sp, _ in low_filtered}, {"PT-03", "PT-29"})
        with tempfile.TemporaryDirectory() as td_join:
            rc_join = run_playtests.main(["--captures-dir", td_join, "--join-evidence"])
            self.assertEqual(rc_join, 1)

        self.assertEqual(run_playtests.check_measure_telemetry({"checkId": "PT-14", "totalTicks": 120}, {}), [])
        self.assertTrue(run_playtests.check_measure_telemetry({"checkId": "PT-14", "totalTicks": -1}, {}))
        self.assertEqual(run_playtests.check_measure_telemetry({"checkId": "PT-16", "posZCm": 120.0}, {}), [])
        self.assertTrue(run_playtests.check_measure_telemetry({"checkId": "PT-16", "posZCm": 40.0}, {}))

    def test_t_tool_08_sj021_expansion_and_aq5_span_fixtures(self) -> None:
        """T-TOOL-04 & T-TOOL-08: Isolated v0.2.0 (272) & v0.2.1 SJ021 (877) parses, AQ-5 span & datum fixtures."""
        import struct as _st
        from unittest import mock
        from gates.art_quality_gate import ArtDeliverable, ModelRule, ParsedArtContract, inspect_fbx, run_art_quality_gate

        repo_root = ROOT.parent
        v020_parsed = parse_art_contract((repo_root / "docs" / "specs" / "v0.2.0-technical-spec.md").read_text(encoding="utf-8"))
        self.assertEqual(len(v020_parsed.deliverables), 272)

        v021_parsed = parse_art_contract((repo_root / "docs" / "specs" / "v0.2.1-technical-spec.md").read_text(encoding="utf-8"))
        self.assertEqual(len(v021_parsed.deliverables), 877)
        self.assertEqual(len({d.rel_path for d in v021_parsed.deliverables}), 877)
        self.assertTrue(all(d.source_rule_text for d in v021_parsed.deliverables))

        rebuilt_models = [d for d in v021_parsed.deliverables if d.kind == "model" and d.model_rule and d.model_rule.max_span_xyz_m is not None]
        self.assertEqual(len(rebuilt_models), 649)
        for d in rebuilt_models:
            if d.art_id == "ART-021":
                self.assertEqual(d.model_rule.height_m, 0.0)
            else:
                self.assertIsNone(d.model_rule.height_m)

        with self.assertRaises(ValueError):
            parse_art_contract("**Closed inventory `UNKNOWN999`**")

        def _write_span_fbx(path: Path, sx: float, sy: float, sz: float, z0: float = 0.0) -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            verts_cm = [
                0.0, 0.0, z0 * 100.0,
                sx * 100.0, 0.0, z0 * 100.0,
                0.0, sy * 100.0, (z0 + sz) * 100.0,
            ]

            def _prop(tc: str, val: object) -> bytes:
                if tc == "S":
                    b = str(val).encode("utf-8")
                    return b"S" + _st.pack("<I", len(b)) + b
                if tc == "I":
                    return b"I" + _st.pack("<i", int(val))
                if tc == "L":
                    return b"L" + _st.pack("<q", int(val))
                if tc == "D":
                    return b"D" + _st.pack("<d", float(val))
                if tc == "d":
                    arr = list(val)  # type: ignore[arg-type]
                    raw_b = _st.pack(f"<{len(arr)}d", *arr)
                    return b"d" + _st.pack("<III", len(arr), 0, len(raw_b)) + raw_b
                if tc == "i":
                    arr = list(val)  # type: ignore[arg-type]
                    raw_b = _st.pack(f"<{len(arr)}i", *arr)
                    return b"i" + _st.pack("<III", len(arr), 0, len(raw_b)) + raw_b
                raise ValueError(tc)

            def _build_node(name: str, props: list[tuple[str, object]], child_specs: list, offset: int) -> bytes:
                nb = name.encode("ascii")
                pb = b"".join(_prop(t, v) for t, v in props)
                cur = offset + 13 + len(nb) + len(pb)
                cb = bytearray()
                if child_specs:
                    for cn, cp, cc in child_specs:
                        built = _build_node(cn, cp, cc, cur)
                        cb.extend(built)
                        cur += len(built)
                    cb.extend(b"\x00" * 13)
                    cur += 13
                return _st.pack("<III", cur, len(props), len(pb)) + bytes([len(nb)]) + nb + pb + bytes(cb)

            header = b"Kaydara FBX Binary  \x00\x1a\x00" + _st.pack("<I", 7400)
            gs_spec = (
                "GlobalSettings",
                [],
                [
                    (
                        "Properties70",
                        [],
                        [
                            ("P", [("S", "UpAxis"), ("S", "int"), ("S", "Integer"), ("S", ""), ("I", 2)], []),
                            ("P", [("S", "UnitScaleFactor"), ("S", "double"), ("S", "Number"), ("S", ""), ("D", 1.0)], []),
                        ],
                    )
                ],
            )
            geom_spec = (
                "Geometry",
                [("L", 100), ("S", "Geometry::Mesh"), ("S", "Mesh")],
                [
                    ("Vertices", [("d", verts_cm)], []),
                    ("PolygonVertexIndex", [("i", [0, 1, ~2])], []),
                    ("LayerElementNormal", [("I", 0)], [("Normals", [("d", [0.0, 0.0, 1.0] * 3)], [])]),
                    ("LayerElementUV", [("I", 0)], [("UV", [("d", [0.0, 0.0, 1.0, 0.0, 0.0, 1.0])], [])]),
                ],
            )
            obj_spec = (
                "Objects",
                [],
                [
                    geom_spec,
                    ("Material", [("L", 200), ("S", "Material::M_Test"), ("S", "")], []),
                ],
            )
            pos = len(header)
            b1 = _build_node(*gs_spec, pos)
            pos += len(b1)
            b2 = _build_node(*obj_spec, pos)
            path.write_bytes(header + b1 + b2 + b"\x00" * 13)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ok_fbx = tmp_path / "Staging" / "Meshes" / "Shuangjin" / "Kits" / "SM_Kit_D1_01.fbx"
            _write_span_fbx(ok_fbx, 8.0, 10.0, 6.0)
            info_ok = inspect_fbx(ok_fbx)
            self.assertTrue(info_ok.valid)
            self.assertIsNotNone(info_ok.bbox_min_m)
            self.assertIsNotNone(info_ok.bbox_max_m)
            self.assertAlmostEqual(info_ok.bbox_max_m[0] - info_ok.bbox_min_m[0], 8.0, places=4)
            self.assertAlmostEqual(info_ok.bbox_max_m[1] - info_ok.bbox_min_m[1], 10.0, places=4)
            self.assertAlmostEqual(info_ok.bbox_max_m[2] - info_ok.bbox_min_m[2], 6.0, places=4)

            def _run_single_model_aq(rel_path: str, m_rule: ModelRule, art_id: str = "ART-022"):
                spec_file = tmp_path / "dummy-spec.md"
                spec_file.write_text("# Dummy\n", encoding="utf-8")
                contract = ParsedArtContract(
                    base_dir="Staging",
                    deliverables=[
                        ArtDeliverable(
                            art_id=art_id,
                            kind="model",
                            rel_path=rel_path,
                            filename=Path(rel_path).name,
                            source_line=1,
                            model_rule=m_rule,
                        )
                    ],
                )
                with mock.patch("gates.art_quality_gate.parse_art_contract", return_value=contract):
                    return run_art_quality_gate(spec_file, tmp_path)

            kit_rule = ModelRule(
                allow_wrap_uv0=True,
                uv0_in_0_1=False,
                one_material=False,
                max_materials=6,
                max_materials_explicit=True,
                max_span_xyz_m=(24.0, 26.0, 22.0),
                height_m=None,
            )
            rep_ok = _run_single_model_aq("Staging/Meshes/Shuangjin/Kits/SM_Kit_D1_01.fbx", kit_rule)
            self.assertEqual([c.status for c in rep_ok.checks if c.check_id == "AQ-5"], ["PASS"])

            for axis_vals in ((24.05, 10.0, 6.0), (8.0, 26.05, 6.0), (8.0, 10.0, 22.05)):
                _write_span_fbx(ok_fbx, *axis_vals)
                rep_over = _run_single_model_aq("Staging/Meshes/Shuangjin/Kits/SM_Kit_D1_01.fbx", kit_rule)
                self.assertEqual([c.status for c in rep_over.checks if c.check_id == "AQ-5"], ["FAIL"])

            water_fbx = tmp_path / "Staging" / "Meshes" / "Shuangjin" / "Water" / "SM_ShuangjinEstuaryWater.fbx"
            water_rule = ModelRule(
                allow_wrap_uv0=True,
                uv0_in_0_1=False,
                one_material=True,
                max_materials=1,
                max_materials_explicit=True,
                max_span_xyz_m=(13000.0, 13000.0, 0.0),
                height_m=0.0,
                height_tol_pct=0.0,
            )
            _write_span_fbx(water_fbx, 100.0, 100.0, 0.0, z0=0.0)
            rep_w_ok = _run_single_model_aq("Staging/Meshes/Shuangjin/Water/SM_ShuangjinEstuaryWater.fbx", water_rule, "ART-021")
            self.assertEqual([c.status for c in rep_w_ok.checks if c.check_id == "AQ-5"], ["PASS"])

            _write_span_fbx(water_fbx, 100.0, 100.0, 0.0, z0=0.05)
            rep_w_bad = _run_single_model_aq("Staging/Meshes/Shuangjin/Water/SM_ShuangjinEstuaryWater.fbx", water_rule, "ART-021")
            self.assertEqual([c.status for c in rep_w_bad.checks if c.check_id == "AQ-5"], ["FAIL"])

            water_fbx.unlink()
            rep_missing = _run_single_model_aq("Staging/Meshes/Shuangjin/Water/SM_ShuangjinEstuaryWater.fbx", water_rule, "ART-021")
            self.assertEqual([c.status for c in rep_missing.checks if c.check_id == "AQ-2"], ["FAIL"])

    def test_v016_playtest_harness_ihdr_strict_manifest_sidecars_pt18_and_vp13(self) -> None:
        """Verify PNG IHDR rejection, --strict-baseline MANIFEST SHA-256 lock, .meta.json sidecar, PT-18 flow, and V-P1-3."""
        repo_root = ROOT.parent
        playtest_dir = repo_root / "tests" / "playtest"
        if str(playtest_dir) not in sys.path:
            sys.path.insert(0, str(playtest_dir))
        import math
        import shutil
        import run_playtests  # type: ignore

        def write_rgb_png(out_path: Path, width: int, height: int, rows: list[bytes]) -> None:
            ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
            raw = b"".join(b"\x00" + row for row in rows)
            out_path.write_bytes(
                b"".join([
                    b"\x89PNG\r\n\x1a\n",
                    _png_chunk(b"IHDR", ihdr),
                    _png_chunk(b"IDAT", zlib.compress(raw, level=1)),
                    _png_chunk(b"IEND", b""),
                ])
            )

        def write_meta(
            png_path: Path,
            check_id: str,
            w: int,
            h: int,
            extra_path: str = "",
            lens_blocked: Optional[bool] = False,
        ) -> None:
            meta = {
                "schemaVersion": 1,
                "checkId": check_id,
                "filename": png_path.name,
                "expectedWidth": w,
                "expectedHeight": h,
                "observedViewportWidth": w,
                "observedViewportHeight": h,
                "observedBackbufferWidth": w,
                "observedBackbufferHeight": h,
                "screenPercentageActual": 100.0,
                "graphicsQualityPreset": "High",
                "activeUpscalerRenderer": "TSR",
                "cameraPose": {"focusXCm": 0.0, "focusYCm": 0.0, "focusZCm": 0.0, "yawDeg": 0.0, "armLengthCm": 9500.0, "effectivePitchDeg": -42.0, "eyeXCm": 0.0, "eyeYCm": 0.0, "eyeZCm": 5000.0, "fovDeg": 55.0},
                "clock": {"year": 1, "season": 0, "day": 1, "tickInDay": 750, "paused": False},
                "weather": {"state": "Clear", "blendAlpha": 1.0, "rain": 0.0, "snow": 0.0, "mist": 0.0},
            }
            if lens_blocked is not None:
                meta["lensBlocked"] = lens_blocked
            if extra_path:
                meta["note"] = extra_path
            png_path.with_suffix(".meta.json").write_text(json.dumps(meta), encoding="utf-8")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cap_dir = root / "captures"
            base_dir = root / "baselines"
            cap_dir.mkdir()
            base_dir.mkdir()

            # 1. IHDR size exactness + strict baseline missing/SHA-256 lock + sidecar privacy
            good_png = cap_dir / "PT-01-title.png"
            xs_tile = [(x * 13) & 0x7F for x in range(128)]
            tile_rows = [
                bytes(
                    ch
                    for xv in xs_tile
                    for ch in (60 + ((xv ^ ((y * 17) & 0x7F)) & 0x7F), 70 + (((xv * 3) + ((y * 17) & 0x7F)) & 0x7F), 80)
                )
                for y in range(128)
            ]
            full_rows = [tile_rows[y & 0x7F] * 15 for y in range(1080)]
            write_rgb_png(good_png, 1920, 1080, full_rows)
            write_meta(good_png, "PT-01", 1920, 1080)

            bad_ihdr = cap_dir / "PT-01-bad.png"
            write_rgb_png(bad_ihdr, 1707, 1067, [row[: 1707 * 3] for row in full_rows[:1067]])
            write_meta(bad_ihdr, "PT-01", 1707, 1067)

            script = {"schemaVersion": 1, "id": "PT-01", "kind": "Capture", "resolution": [1920, 1080], "evidence": ["PT-01-title.png"]}
            ok_ihdr, msg_ihdr = run_playtests._verify_png_artifact(bad_ihdr, "PT-01-bad.png", script, base_dir, candidate_mode=True)
            self.assertFalse(ok_ihdr)
            self.assertIn("IHDR RESOLUTION MISMATCH", msg_ihdr)

            # Missing baseline passes ONLY under --candidate, MUST fail under --strict-baseline
            ok_cand, _ = run_playtests.verify_evidence(script, cap_dir, base_dir, candidate_mode=True, strict_baseline=False)
            self.assertTrue(ok_cand)
            ok_strict_missing, strict_notes = run_playtests.verify_evidence(script, cap_dir, base_dir, candidate_mode=False, strict_baseline=True)
            self.assertFalse(ok_strict_missing)
            self.assertTrue(any("MANIFEST.json" in n or "MISSING" in n for n in strict_notes))

            # Add valid baseline + MANIFEST.json -> strict passes; tamper baseline -> strict fails
            base_png = base_dir / "PT-01-title.png"
            shutil.copy2(good_png, base_png)
            manifest = {
                "schemaVersion": 1,
                "approvedCommitSha": "27606fac",
                "approvalDecisionId": "DEC-082",
                "entries": [{
                    "filename": "PT-01-title.png",
                    "width": 1920,
                    "height": 1080,
                    "sha256": run_playtests.compute_sha256(base_png),
                    "composed": False,
                }],
            }
            (base_dir / "MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
            ok_strict, strict_notes_ok = run_playtests.verify_evidence(script, cap_dir, base_dir, candidate_mode=False, strict_baseline=True)
            self.assertTrue(ok_strict, strict_notes_ok)

            manifest["entries"][0]["sha256"] = "0" * 64
            (base_dir / "MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
            ok_tamper, tamper_notes = run_playtests.verify_evidence(script, cap_dir, base_dir, candidate_mode=False, strict_baseline=True)
            self.assertFalse(ok_tamper)
            self.assertTrue(any("SHA-256 MISMATCH" in n for n in tamper_notes), tamper_notes)

            # Sidecar PII leak fails
            write_meta(good_png, "PT-01", 1920, 1080, extra_path="/" + "Users/synthetic" + "_acct/secret.ini")
            ok_pii, pii_notes = run_playtests.verify_evidence(script, cap_dir, base_dir, candidate_mode=True)
            self.assertFalse(ok_pii)
            self.assertTrue(any("PRIVACY LEAK" in n for n in pii_notes), pii_notes)

            # Sidecar missing or blocked lensBlocked fails closed
            write_meta(good_png, "PT-01", 1920, 1080, lens_blocked=None)
            ok_missing_lens, missing_lens_notes = run_playtests.verify_evidence(script, cap_dir, base_dir, candidate_mode=True)
            self.assertFalse(ok_missing_lens)
            self.assertTrue(any("missing lensBlocked" in n for n in missing_lens_notes), missing_lens_notes)

            write_meta(good_png, "PT-01", 1920, 1080, lens_blocked=True)
            ok_blocked_lens, blocked_lens_notes = run_playtests.verify_evidence(script, cap_dir, base_dir, candidate_mode=True)
            self.assertFalse(ok_blocked_lens)
            self.assertTrue(any("lensBlocked=true" in n for n in blocked_lens_notes), blocked_lens_notes)

            # 2. PT-18 regional ROIs + phase correlation direction check (synthetic 200x200 motion pairs)
            h, w = 200, 200

            def wave_rows(x_shift: float) -> list[bytes]:
                rows_out: list[bytes] = []
                for y in range(h):
                    cos_y = math.cos(y * 0.25)
                    row = bytearray(w * 3)
                    pos = 0
                    for x in range(w):
                        v = int(max(0.0, min(255.0, 120.0 + 70.0 * math.sin((x - x_shift) * 0.35 + y * 0.15) * cos_y)))
                        row[pos] = v
                        row[pos + 1] = v
                        row[pos + 2] = v
                        pos += 3
                    rows_out.append(bytes(row))
                return rows_out

            rows_t0 = wave_rows(0.0)
            rows_t1_fwd = wave_rows(4.0)
            write_rgb_png(cap_dir / "PT-18-active-t0.png", w, h, rows_t0)
            write_rgb_png(cap_dir / "PT-18-active-t1.png", w, h, rows_t1_fwd)
            write_rgb_png(cap_dir / "PT-18-paused-t0.png", w, h, rows_t0)
            write_rgb_png(cap_dir / "PT-18-paused-t1.png", w, h, rows_t0)
            pt18_data = {
                "schemaVersion": 1,
                "id": "PT-18",
                "waterRoi": [0.1, 0.1, 0.9, 0.9],
                "grassRoi": [0.1, 0.1, 0.9, 0.9],
                "crownRoi": [0.1, 0.1, 0.9, 0.9],
                "waterFlowDir": [1.0, 0.0],
            }
            self.assertEqual(run_playtests.validate_pt18_roi_schema(pt18_data), [])
            ok_flow, flow_notes = run_playtests.verify_pt18_motion_pairs(cap_dir, pt18_data)
            self.assertTrue(ok_flow, flow_notes)

            pt18_rev = dict(pt18_data, waterFlowDir=[-1.0, 0.0])
            ok_rev, rev_notes = run_playtests.verify_pt18_motion_pairs(cap_dir, pt18_rev)
            self.assertFalse(ok_rev, rev_notes)

            # 3. V-P1-3 sky/HUD-excluded crop luminance check
            night_row = bytes([25] * (45 * 3) + [120] * (55 * 3))  # clear water/bank contrast
            write_rgb_png(cap_dir / "PT-13-hud-night.png", 100, 100, [night_row] * 100)
            vista_top = bytes([135] * (100 * 3))  # rear ridge distinct from mid-grove
            vista_bot = bytes([50] * (100 * 3))
            write_rgb_png(cap_dir / "PT-21-summer-midday-vista.png", 100, 100, [vista_top] * 42 + [vista_bot] * 58)
            ok_vp13, vp13_notes = run_playtests.verify_vp13_crop_luminance(cap_dir)
            self.assertTrue(ok_vp13, vp13_notes)

    def test_v016_nano_banana_manifest_pinning(self) -> None:
        """Verify NanoBanana_Manifest.json SHA-256 pinning and path-traversal rejection."""
        tools_art = ROOT.parent / "tools" / "art"
        if str(tools_art) not in sys.path:
            sys.path.insert(0, str(tools_art))
        import generate_nano_banana  # type: ignore

        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            asset = repo / "ArtSource" / "Concepts_2D" / "UI" / "T_Sample.png"
            asset.parent.mkdir(parents=True, exist_ok=True)
            asset.write_bytes(b"PNGDATA123")
            digest = generate_nano_banana.compute_sha256(asset)
            manifest = repo / "ArtSource" / "NanoBanana_Manifest.json"

            # Real schema ("outputs") plus backward-compatible "entries" and "assets" schemas
            for key in ("outputs", "entries", "assets"):
                manifest.write_text(
                    json.dumps({
                        "schemaVersion": 1,
                        key: [{"path": "ArtSource/Concepts_2D/UI/T_Sample.png", "sha256": digest}],
                    }),
                    encoding="utf-8",
                )
                ok, errs = generate_nano_banana.verify_nano_banana_manifest(manifest, repo_root=repo)
                self.assertTrue(ok, (key, errs))

            # SHA-256 mismatch fails on "outputs"
            manifest.write_text(
                json.dumps({
                    "schemaVersion": 1,
                    "outputs": [{"path": "ArtSource/Concepts_2D/UI/T_Sample.png", "sha256": "0" * 64}],
                }),
                encoding="utf-8",
            )
            mismatch_ok, mismatch_errs = generate_nano_banana.verify_nano_banana_manifest(manifest, repo_root=repo)
            self.assertFalse(mismatch_ok)
            self.assertTrue(any("SHA-256 mismatch" in e for e in mismatch_errs), mismatch_errs)

            # Unhydrated Git LFS v1 pointer with matching oid sha256 passes; mismatched oid fails
            lfs_asset = repo / "ArtSource" / "Concepts_2D" / "UI" / "T_LfsSample.png"
            lfs_digest = "a" * 64
            lfs_asset.write_text(
                f"version https://git-lfs.github.com/spec/v1\noid sha256:{lfs_digest}\nsize 4096\n",
                encoding="utf-8",
            )
            manifest.write_text(
                json.dumps({
                    "schemaVersion": 1,
                    "outputs": [{"path": "ArtSource/Concepts_2D/UI/T_LfsSample.png", "sha256": lfs_digest}],
                }),
                encoding="utf-8",
            )
            lfs_ok, lfs_errs = generate_nano_banana.verify_nano_banana_manifest(manifest, repo_root=repo)
            self.assertTrue(lfs_ok, lfs_errs)

            lfs_asset.write_text(
                f"version https://git-lfs.github.com/spec/v1\noid sha256:{'b' * 64}\nsize 4096\n",
                encoding="utf-8",
            )
            lfs_bad_ok, lfs_bad_errs = generate_nano_banana.verify_nano_banana_manifest(manifest, repo_root=repo)
            self.assertFalse(lfs_bad_ok)
            self.assertTrue(any("SHA-256 mismatch" in e for e in lfs_bad_errs), lfs_bad_errs)

            # Path traversal rejected on "outputs" and "entries"
            for key in ("outputs", "entries"):
                manifest.write_text(
                    json.dumps({
                        "schemaVersion": 1,
                        key: [{"path": "../escape.png", "sha256": digest}],
                    }),
                    encoding="utf-8",
                )
                bad_ok, bad_errs = generate_nano_banana.verify_nano_banana_manifest(manifest, repo_root=repo)
                self.assertFalse(bad_ok)
                self.assertTrue(any("Unsafe" in e for e in bad_errs), bad_errs)

        # Verify the real repository ArtSource/NanoBanana_Manifest.json ("outputs" schema: 79 historical + 81 Shuangjin/VFX = 160 entries; v0.2.2 ARCH-002 adds 4 Connectives pairs = 8 PNGs)
        repo_root = ROOT.parent
        real_manifest = repo_root / "ArtSource" / "NanoBanana_Manifest.json"
        self.assertTrue(real_manifest.is_file(), f"Missing manifest: {real_manifest}")
        real_doc = json.loads(real_manifest.read_text(encoding="utf-8"))
        self.assertEqual(real_doc.get("schemaVersion"), 1)
        outputs = real_doc.get("outputs")
        self.assertIsInstance(outputs, list)
        paths = [entry["path"] for entry in outputs]
        self.assertEqual(len(paths), len(set(paths)), "Duplicate paths in NanoBanana_Manifest.json")
        shuangjin_vfx_outputs = [
            p
            for p in paths
            if "/Shuangjin/" in p or p == "ArtSource/Concepts_2D/VFX/T_VFX_FlameFlipbook_D.png"
        ]
        historical_count = len(outputs) - len(shuangjin_vfx_outputs)
        self.assertGreaterEqual(historical_count, 79)
        self.assertEqual(len(shuangjin_vfx_outputs), 81)
        self.assertEqual(len(outputs), 160)
        real_ok, real_errs = generate_nano_banana.verify_nano_banana_manifest(real_manifest, repo_root=repo_root)
        self.assertTrue(real_ok, real_errs)

    def test_t_tool_02_out_of_order_uv_layers_and_multislot_resolver(self) -> None:
        """Regression: non-sequential FBX UV layer indices and UE5 multi-slot resolver (DEC-061)."""
        from gates.art_quality_gate import inspect_fbx

        verts = [0.0, 0.0, 0.0, 100.0, 0.0, 0.0, 0.0, 0.0, 200.0]
        indices = [0, 1, ~2]
        normals = [0.0, 0.0, 1.0] * 3
        uv_extra = [5.0, 5.0, 6.0, 5.0, 5.0, 6.0]
        uv0 = [0.1, 0.1, 0.9, 0.1, 0.1, 0.9]
        uv1 = [0.2, 0.2, 0.8, 0.2, 0.2, 0.8]
        geom_children = [
            ("Vertices", [("d", verts)], []),
            ("PolygonVertexIndex", [("i", indices)], []),
            ("LayerElementNormal", [("I", 0)], [("Normals", [("d", normals)], [])]),
            ("LayerElementUV", [("I", 2)], [("UV", [("d", uv_extra)], [])]),
            ("LayerElementUV", [("I", 1)], [("UV", [("d", uv1)], [])]),
            ("LayerElementUV", [("I", 0)], [("UV", [("d", uv0)], [])]),
        ]
        gs = ("GlobalSettings", [], [("Properties70", [], [("P", [("S", "UpAxis"), ("S", "int"), ("S", "Integer"), ("S", ""), ("I", 2)], [])])])
        objs = ("Objects", [], [("Geometry", [("S", "Mesh0"), ("S", "Mesh")], geom_children), ("Material", [("S", "M_Clamp"), ("S", "")], [])])
        header = b"Kaydara FBX Binary  \x00\x1a\x00" + struct.pack("<I", 7400)
        gs_b = _fbx_node(gs[0], gs[1], gs[2], len(header))
        objs_b = _fbx_node(objs[0], objs[1], objs[2], len(header) + len(gs_b))
        fbx_bytes = header + gs_b + objs_b + (b"\x00" * 13)

        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "SM_OutOfOrderUV.fbx"
            fp.write_bytes(fbx_bytes)
            info = inspect_fbx(fp)
            self.assertTrue(info.valid, info.error)
            self.assertEqual(info.uv_min, (0.1, 0.1))
            self.assertEqual(info.uv_max, (0.9, 0.9))
            self.assertEqual(info.uv1_min, (0.2, 0.2))
            self.assertEqual(info.uv1_max, (0.8, 0.8))

        ue_import_dir = ROOT.parent / "tools" / "ue_import"
        if str(ue_import_dir) not in sys.path:
            sys.path.insert(0, str(ue_import_dir))
        import import_all_assets  # type: ignore

        self.assertEqual(
            import_all_assets.resolve_mesh_material_slots(["M_Unified"], "MI_Single", "MI_Bark", "MI_Leaf"),
            [(0, "Single", "MI_Single")],
        )
        self.assertEqual(
            import_all_assets.resolve_mesh_material_slots(["MI_Foliage_Clamp", "MI_Bark_Wrap"], "MI_Single", "MI_Bark", "MI_Leaf"),
            [(0, "Foliage", "MI_Leaf"), (1, "Bark", "MI_Bark")],
        )
        self.assertEqual(
            import_all_assets.resolve_mesh_material_slots(
                ["Roof", "Wall", "Timber", "Trim", "Stone", "Decal"],
                "MI_Default",
                slot_map={"roof": "MI_Roof", "wall": "MI_Wall", "timber": "MI_Timber"},
            ),
            [
                (0, "Roof", "MI_Roof"),
                (1, "Wall", "MI_Wall"),
                (2, "Timber", "MI_Timber"),
                (3, "Bark", "MI_Default"),
                (4, "Single", "MI_Default"),
                (5, "Foliage", "MI_Default"),
            ],
        )

    def test_git_diff_scoping_ignores_upstream_artsource_on_staging_contract(self) -> None:
        """Regression (AQ-F-001): git-diff mode scopes to contract roots while catching uncontracted staged files."""
        import os
        import subprocess

        spec_txt = """# Technical Spec
## Art Delivery Contracts
Raw Designer source lives under `ArtSource/` and staged deliverables go under `Staging/`.
### ART-006 Groundcover
- **Destination:** `Staging/Textures/Foliage/`
| File | Size | Format & Import Rules |
|---|---|---|
| `T_Wildflower_Atlas_D.png` | 16 × 16 | 8-bit RGBA PNG, sRGB, address Clamp |
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            subprocess.run(["git", "init", "-q"], cwd=repo, env=git_env, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, env=git_env, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, env=git_env, check=True)

            spec = repo / "docs" / "specs" / "v0.1.3-technical-spec.md"
            spec.parent.mkdir(parents=True)
            spec.write_text(spec_txt, encoding="utf-8")

            staged_png = repo / "Staging" / "Textures" / "Foliage" / "T_Wildflower_Atlas_D.png"
            staged_png.parent.mkdir(parents=True)
            staged_png.write_bytes(_make_png(16, 16, color_type=6))

            upstream_png = repo / "ArtSource" / "Concepts_2D" / "Environment" / "Foliage" / "T_Wildflower_Atlas_D.png"
            upstream_png.parent.mkdir(parents=True)
            upstream_png.write_bytes(_make_png(16, 16, color_type=6))

            subprocess.run(["git", "add", "."], cwd=repo, env=git_env, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "base"], cwd=repo, env=git_env, check=True)

            # Commit touching both upstream ArtSource/ and contracted Staging/ must PASS AQ-2
            upstream_png.write_bytes(_make_png(32, 32, color_type=6))
            staged_png.write_bytes(_make_png(16, 16, color_type=6, pixel_fn=lambda x, y: (140, 90, 120, 255)))
            ref_png = repo / "docs" / "references" / "moodboard.png"
            ref_png.parent.mkdir(parents=True)
            ref_png.write_bytes(_make_png(16, 16, color_type=2))
            subprocess.run(["git", "add", "."], cwd=repo, env=git_env, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "rem2-des-and-ta"], cwd=repo, env=git_env, check=True)

            rep_both = run_art_quality_gate(spec, repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_both.decision, "PASS", rep_both.to_markdown())
            self.assertEqual(rep_both.findings, [], rep_both.to_markdown())

            # Commit touching ONLY upstream ArtSource/ on a Staging/ contract must SKIP/PASS
            upstream_png.write_bytes(_make_png(32, 32, color_type=6, pixel_fn=lambda x, y: (110, 80, 100, 255)))
            subprocess.run(["git", "add", "."], cwd=repo, env=git_env, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "upstream-only"], cwd=repo, env=git_env, check=True)

            rep_upstream = run_art_quality_gate(spec, repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_upstream.decision, "PASS", rep_upstream.to_markdown())
            self.assertEqual(rep_upstream.checks[0].status, "SKIP", rep_upstream.to_markdown())

            # Commit adding an uncontracted file inside Staging/ alone must FAIL AQ-2 (not BLOCKED)
            stray_png = repo / "Staging" / "Textures" / "Foliage" / "T_Stray.png"
            stray_png.write_bytes(_make_png(16, 16, color_type=6))
            subprocess.run(["git", "add", "."], cwd=repo, env=git_env, check=True)
            subprocess.run(["git", "commit", "-q", "-m", "stray-staged"], cwd=repo, env=git_env, check=True)

            rep_stray = run_art_quality_gate(spec, repo, base="HEAD~1", head="HEAD")
            self.assertEqual(rep_stray.decision, "FAIL", rep_stray.to_markdown())
            self.assertTrue(
                any(f.check_id == "AQ-2" and "T_Stray.png" in f.message for f in rep_stray.findings),
                rep_stray.to_markdown(),
            )

    def test_shared_grayscale_png_decoder_uv_anisotropy_and_slot_classifier_parity(self) -> None:
        """Verify shared 8/16-bit grayscale PNG unfiltering, UV Jacobian anisotropy, and slot regex parity."""
        from gates.art_quality_gate import (
            BARK_WRAP_SLOT_RE,
            FOLIAGE_CLAMP_SLOT_RE,
            _paeth_predictor,
            read_grayscale_png,
            triangle_uv_anisotropy,
            weighted_median,
        )

        # Build a 5-row 16-bit grayscale PNG exercising filter types 0, 1, 2, 3, and 4
        w, h, bpp = 4, 5, 2
        expected_rows = [
            bytearray([0x10, 0x20, 0x30, 0x40, 0x50, 0x60, 0x70, 0x80]),
            bytearray([0x12, 0x34, 0x56, 0x78, 0x9A, 0xBC, 0xDE, 0xF0]),
            bytearray([0xFE, 0xDC, 0xBA, 0x98, 0x76, 0x54, 0x32, 0x10]),
            bytearray([0x01, 0x23, 0x45, 0x67, 0x89, 0xAB, 0xCD, 0xEF]),
            bytearray([0x88, 0x77, 0x66, 0x55, 0x44, 0x33, 0x22, 0x11]),
        ]
        raw = bytearray()
        prev = bytearray(w * bpp)
        for ftype, row in enumerate(expected_rows):
            raw.append(ftype)
            for i, val in enumerate(row):
                left = row[i - bpp] if i >= bpp else 0
                up = prev[i]
                up_left = prev[i - bpp] if i >= bpp else 0
                if ftype == 0:
                    pred = 0
                elif ftype == 1:
                    pred = left
                elif ftype == 2:
                    pred = up
                elif ftype == 3:
                    pred = (left + up) >> 1
                else:
                    pred = _paeth_predictor(left, up, up_left)
                raw.append((val - pred) & 0xFF)
            prev = row

        ihdr = struct.pack(">IIBBBBB", w, h, 16, 0, 0, 0, 0)
        png16 = b"".join(
            [
                b"\x89PNG\r\n\x1a\n",
                _png_chunk(b"IHDR", ihdr),
                _png_chunk(b"IDAT", zlib.compress(bytes(raw))),
                _png_chunk(b"IEND", b""),
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            p16 = Path(tmp) / "T_Test_H16.png"
            p16.write_bytes(png16)
            dw, dh, dbits, dbytes = read_grayscale_png(p16)
            self.assertEqual((dw, dh, dbits), (w, h, 16))
            self.assertEqual(dbytes, b"".join(expected_rows))

        # Analytical 2x2 Jacobian SVD anisotropy & weighted median
        iso = triangle_uv_anisotropy((2.0, 0.0, 0.0), (0.0, 2.0, 0.0), 0.5, 0.0, 0.0, 0.5)
        stretched = triangle_uv_anisotropy((2.0, 0.0, 0.0), (0.0, 2.0, 0.0), 1.25, 0.0, 0.0, 0.5)
        self.assertIsNotNone(iso)
        self.assertIsNotNone(stretched)
        self.assertAlmostEqual(iso or 0.0, 1.0, places=6)
        self.assertAlmostEqual(stretched or 0.0, 2.5, places=6)
        self.assertEqual(weighted_median([(1.0, 0.2), (2.0, 0.7), (5.0, 0.1)]), 2.0)

        # Slot classification parity across art_quality_gate & import_all_assets
        ue_import_dir = ROOT.parent / "tools" / "ue_import"
        if str(ue_import_dir) not in sys.path:
            sys.path.insert(0, str(ue_import_dir))
        import import_all_assets  # type: ignore

        for wrap_name in ("MI_Bamboo_Culm", "MI_Tree_Trunk", "MI_Stem_Wrap", "MI_Bark_Pine", "Stone_Tile"):
            self.assertIsNotNone(BARK_WRAP_SLOT_RE.search(wrap_name), wrap_name)
            self.assertEqual(import_all_assets.classify_material_slot(wrap_name, 1, 3), "Bark")
        for clamp_name in ("MI_Leaves_Maple", "MI_Foliage_Clamp", "UI_Badge", "MI_Blossom_Atlas"):
            self.assertIsNotNone(FOLIAGE_CLAMP_SLOT_RE.search(clamp_name), clamp_name)
            self.assertEqual(import_all_assets.classify_material_slot(clamp_name, 0, 3), "Foliage")


if __name__ == "__main__":
    unittest.main()
