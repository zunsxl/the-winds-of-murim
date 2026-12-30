#!/usr/bin/env python3
"""Deterministic Diff-Scoped Test Impact Selector & Parallel Runner Gate (TI-1 .. TI-2).

Routes changed repository paths to exact fast, passing Python unittest targets and
executes them concurrently via ``ThreadPoolExecutor`` with per-target timeouts and
zero ``shell=True`` invocations.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

if __name__ == "__main__":
    sys.dont_write_bytecode = True

if __package__ in (None, ""):
    _QG_ROOT = Path(__file__).resolve().parents[1]
    if str(_QG_ROOT) not in sys.path:
        sys.path.insert(0, str(_QG_ROOT))
    from gates.common import GateReport
    from gates.scan_context import (
        ctx_changed_files as _ctx_changed_files,
        ctx_deleted_files as _ctx_deleted_files,
        ctx_is_git_repo as _ctx_is_git_repo,
        ctx_iter_repo_files as _ctx_iter_repo_files,
        ctx_load_waivers as _ctx_load_waivers,
        ctx_rev_parse as _ctx_rev_parse,
    )
else:
    from .common import GateReport
    from .scan_context import (
        ctx_changed_files as _ctx_changed_files,
        ctx_deleted_files as _ctx_deleted_files,
        ctx_is_git_repo as _ctx_is_git_repo,
        ctx_iter_repo_files as _ctx_iter_repo_files,
        ctx_load_waivers as _ctx_load_waivers,
        ctx_rev_parse as _ctx_rev_parse,
    )

_GIT_CONTEXT_ENV_KEYS = frozenset(
    {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR"}
)
_RECURSION_GUARD_ENV = "TWOM_TI_ACTIVE_TARGETS"
_TIMEOUT_RETRY_MULTIPLIER = 3
_STOPPED_OUTPUT_SEC = 10  # For the last output of a suite that was stopped
_TEST_PY_NAME_RE = re.compile(r"^(?:test_.*|.*_test)\.py$", re.IGNORECASE)
TIER_PR = "pr"
TIER_NIGHTLY = "nightly"
VALID_TIERS: Tuple[str, ...] = (TIER_PR, TIER_NIGHTLY)

# Core fast CI/CD tests executed in full-repo PR mode (never recursively calls quality-gates/tests).
CORE_FAST_TARGETS: Tuple[str, ...] = (
    ".agents/skills/issues-pipeline/scripts/test_issues_pipeline.py",
    ".agents/skills/issues-pipeline/scripts/test_issues_pipeline_cov.py",
    ".agents/skills/issues-pipeline/scripts/test_issues_trigger.py",
    ".agents/skills/issues-pipeline/scripts/test_issues_handoff.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_state.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_cov.py",
    ".agents/skills/verification-pipeline/scripts/test_verification_pipeline.py",
    ".agents/skills/verification-pipeline/scripts/test_verification_council.py",
    ".agents/skills/verification-pipeline/scripts/test_verification_inspection.py",
    ".agents/skills/verification-pipeline/scripts/test_verification_playtest.py",
    ".agents/skills/verification-pipeline/scripts/test_verification_scope.py",
    ".agents/skills/verification-pipeline/scripts/test_verification_cov.py",
    ".agents/skills/windows-build/scripts/test_windows_build.py",
    ".agents/skills/workflow/scripts/test_workflow_config.py",
    ".agents/skills/workflow/scripts/test_workflow_config_cov.py",
    "tests/test_pipeline_git_fixture.py",
    "tools/art/verify_release_notices.py",
)

# Fine-grained quality-gates module routing: avoids dragging in unrelated heavy suites when
# editing a single self-contained gate module. Heavy suites (such as test_sj022_gates.py,
# >8s standalone) are routed strictly under --tier nightly per DEC-172 / DEC-174.
# Core shared engine modules discover and run all PR-eligible quality-gates/tests/test_*.py suites.
QUALITY_GATE_FINE_RULES: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...], Tuple[str, ...]], ...] = (
    (
        (
            "quality-gates/run_gates.py",
            "quality-gates/gates/common.py",
            "quality-gates/gates/scan_context.py",
            "quality-gates/gates/cache.py",
            "quality-gates/gates/__init__.py",
        ),
        (".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",),
        ("quality-gates/tests",),
    ),
    (
        (
            "quality-gates/gates/repo_hygiene_gate.py",
            "quality-gates/gates/config_integrity_gate.py",
        ),
        (
            "quality-gates/tests/test_repo_and_config_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_cov_hygiene_data_gates.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/data_integrity_gate.py",),
        (
            "quality-gates/tests/test_data_and_impact_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_cov_hygiene_data_gates.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/test_impact_gate.py",),
        (
            "quality-gates/tests/test_data_and_impact_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_cov_hygiene_data_gates.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/ue5_cpp_safety_gate.py",),
        (
            "quality-gates/tests/test_static_analysis_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_cov_static_gates.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/python_quality_gate.py",),
        (
            "quality-gates/tests/test_static_analysis_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_cov_static_gates.py",
        ),
        (),
    ),
    (
        (
            "quality-gates/gates/art_quality_gate.py",
            "quality-gates/gates/art_inventory_gate.py",
        ),
        (
            "quality-gates/tests/test_gates.py",
            "quality-gates/tests/test_cov_specs_art_gates.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/security_privacy_gate.py",),
        (
            "quality-gates/tests/test_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_cov_static_gates.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/correctness_maintainability_gate.py",),
        (
            "quality-gates/tests/test_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_cov_hygiene_data_gates.py",
        ),
        (),
    ),
    (
        ("quality-gates/gates/code_quality_gate.py",),
        (
            "quality-gates/tests/test_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_cov_static_gates.py",
        ),
        (),
    ),
    (
        (
            "quality-gates/gates/product_spec_gate.py",
            "quality-gates/gates/requirements_architecture_gate.py",
        ),
        (
            "quality-gates/tests/test_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_cov_specs_art_gates.py",
        ),
        (),
    ),
)

RELEASE_PIPELINE_TARGETS: Tuple[str, ...] = (
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_state.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py",
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_cov.py",
    ".agents/skills/workflow/scripts/test_workflow_config.py",
    ".agents/skills/workflow/scripts/test_workflow_config_cov.py",
)

# Deterministic impact routing table: (path_prefixes_lower, static_targets, discover_dirs).
# Pre-existing slow (>5s), LFS-reading, or broken legacy suites (e.g. tools/terrain/test_shuangjin_terrain.py,
# tools/test_phase2_tooling.py, tools/art/test_visual_fidelity.py, tools/shuangjin/nature/test_repair.py) are
# routed exclusively under --tier nightly (NIGHTLY_IMPACT_RULES / NIGHTLY_BULK_TARGETS) per DEC-172 / DEC-174
# and filtered out of PR mode across direct, prefix, discovery, and fallback selection.
IMPACT_RULES: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...], Tuple[str, ...]], ...] = (
    *QUALITY_GATE_FINE_RULES,
    (
        (
            ".agents/orchestrator.json",
            ".agents/skills/issues-pipeline/",
            ".claude/skills/issues-pipeline/",
            ".github/workflows/issues-pipeline-trigger.yml",
        ),
        (),
        (".agents/skills/issues-pipeline/scripts",),
    ),
    (
        (
            ".agents/orchestrator.json",
            ".agents/skills/release-pipeline/",
            ".claude/skills/release-pipeline/",
            ".github/workflows/pr-quality-gates.yml",
            ".github/workflows/pr-conflict-trigger.yml",
        ),
        RELEASE_PIPELINE_TARGETS,
        (),
    ),
    (
        ("tests/pipeline_git_fixture.py",),
        (
            ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py",
            ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py",
            ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py",
            ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py",
            "tests/test_pipeline_git_fixture.py",
        ),
        (),
    ),
    # The nightly pipeline builds on the release pipeline's scripts and shares its git fixture.
    (
        (
            ".agents/orchestrator.json",
            ".agents/skills/verification-pipeline/",
            ".claude/skills/verification-pipeline/",
            ".agents/skills/release-pipeline/scripts/",
            "tests/pipeline_git_fixture.py",
        ),
        (),
        (".agents/skills/verification-pipeline/scripts",),
    ),
    (
        (
            ".agents/skills/windows-build/",
            ".claude/skills/windows-build/",
        ),
        (),
        (".agents/skills/windows-build/scripts",),
    ),
    # The nightly tour in orchestrator.json names views and conditions from these files.
    (
        (
            "tools/shuangjin/engine/views.py",
            "tools/shuangjin/engine/district_views.py",
            "tools/shuangjin/engine/capture.py",
        ),
        (".agents/skills/workflow/scripts/test_workflow_config.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/compiled.py", "tools/shuangjin/engine/build_cpp.py"),
        ("tools/shuangjin/engine/test_compiled.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/run.py", "tools/shuangjin/engine/capture.py"),
        ("tools/shuangjin/engine/test_run.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/tests.py",),
        ("tools/shuangjin/engine/test_tests.py",),
        (),
    ),
    (
        ("tools/shuangjin/common/dcc.py",),
        ("tools/shuangjin/common/test_dcc.py",),
        (),
    ),
    (
        ("tools/shuangjin/common/cache_data.py",),
        ("tools/shuangjin/common/test_cache_data.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/air_pass.py",),
        ("tools/shuangjin/engine/test_air_pass.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/recover.py",),
        ("tools/shuangjin/engine/test_recover.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/tables.py",),
        ("tools/shuangjin/engine/test_tables.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/weather_pass.py",),
        ("tools/shuangjin/engine/test_weather_pass.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/sky_material.py",),
        ("tools/shuangjin/engine/test_sky_material.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/particles.py",),
        ("tools/shuangjin/engine/test_particles.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/import_assets.py",),
        ("tools/shuangjin/engine/test_import_assets.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/inspect_map.py",),
        ("tools/shuangjin/engine/test_inspect_map.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/traversal.py",),
        ("tools/shuangjin/engine/test_traversal.py",),
        (),
    ),
    (
        (
            "tools/shuangjin/navigation/",
            "tools/shuangjin/arch/landmarks/check_stairs.py",
            "tools/shuangjin/arch/landmarks/den.py",
            "artsource/shuangjin/crossings/city.json",
            "staging/crossings/manifest/furniture.json",
            "staging/crossings/manifest/street.json",
            "staging/crossings/manifest/trade.json",
            "staging/crossings/placements/dressing_",
            "staging/crossings/placements/rooms_dressing_",
            "staging/crossings/placements/rooms_houses.json",
            "staging/crossings/placements/rooms_landmarks.json",
            "staging/crossings/placements/doors_",
            "content/data/residents.json",
            "content/data/footpaths/",
            "content/data/population/",
            "content/data/crossings/sj_",
        ),
        ("tools/shuangjin/navigation/test_footpaths.py",),
        (),
    ),
    (
        ("tools/shuangjin/surface/shelter.py",),
        ("tools/shuangjin/surface/test_shelter.py",),
        (),
    ),
    (
        ("tools/shuangjin/survey/district_coverage.py",),
        ("tools/shuangjin/survey/test_district_coverage.py",),
        (),
    ),
    (
        ("tools/shuangjin/common/",),
        ("tools/shuangjin/common/test_common_cov.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/",),
        ("tools/shuangjin/engine/test_engine_cov.py",),
        (),
    ),
    (
        ("tools/shuangjin/surface/",),
        (
            "tools/shuangjin/surface/test_surface_cov.py",
            "tools/shuangjin/surface/test_surface_sets_cov.py",
        ),
        (),
    ),
    (
        ("tools/shuangjin/survey/",),
        (
            "tools/shuangjin/survey/test_survey_cov.py",
            "tools/shuangjin/survey/test_survey_city_cov.py",
        ),
        (),
    ),
    (
        ("tools/perf/",),
        (
            "tools/perf/test_perf_profile.py",
            "tools/perf/test_perf_cov.py",
        ),
        (),
    ),
    (
        ("tools/dcc/dcc_env.py", "tools/dcc/build_all_meshes.py", "tools/dcc/shuangjin_street_levels.py"),
        ("tools/dcc/test_dcc_host_cov.py",),
        (),
    ),
    (
        ("tools/dcc/hero/animation/",),
        ("tools/dcc/hero/animation/test_animation_cov.py",),
        (),
    ),
    (
        ("tools/dcc/hero/character/",),
        (
            "tools/dcc/hero/character/test_clean_blend.py",
            "tools/dcc/hero/character/test_proof_rules.py",
            "tools/dcc/hero/character/test_character_pure_cov.py",
        ),
        (),
    ),
    (
        (
            "tools/dcc/shuangjin_r2/check_gltf.py",
            "tools/dcc/shuangjin_r2/check_hair.py",
            "tools/dcc/shuangjin_r2/check_hair_maps.py",
            "tools/dcc/shuangjin_r2/check_head.py",
            "tools/dcc/shuangjin_r2/check_khronos.py",
            "tools/dcc/shuangjin_r2/check_record.py",
            "tools/dcc/shuangjin_r2/sheet.py",
            "tools/dcc/shuangjin_r2/slot.py",
            "tools/dcc/shuangjin_r2/surface_palette.py",
            "tools/dcc/shuangjin_r2/engine/cameras.py",
        ),
        ("tools/dcc/shuangjin_r2/test_r2_pure_cov.py",),
        (),
    ),
    (
        (
            "tools/dcc/shuangjin_r2/assemble.py",
            "tools/dcc/shuangjin_r2/audit_r2.py",
            "tools/dcc/shuangjin_r2/bake.py",
            "tools/dcc/shuangjin_r2/check_seen.py",
            "tools/dcc/shuangjin_r2/hair_keys.py",
            "tools/dcc/shuangjin_r2/hero_core.py",
            "tools/dcc/shuangjin_r2/hero_marks.py",
            "tools/dcc/shuangjin_r2/hero_part.py",
            "tools/dcc/shuangjin_r2/rig_retarget.py",
        ),
        ("tools/dcc/shuangjin_r2/test_r2_audit_assemble_cov.py",),
        (),
    ),
    (
        (
            "tools/dcc/shuangjin_r2/tiles.py",
            "tools/dcc/shuangjin_r2/tiles_cards.py",
            "tools/dcc/shuangjin_r2/tiles_drape.py",
            "tools/dcc/shuangjin_r2/tiles_sheet.py",
            "tools/dcc/shuangjin_r2/tiles_silk.py",
            "tools/dcc/shuangjin_r2/engine/boards.py",
            "tools/dcc/shuangjin_r2/engine/guest.py",
            "tools/dcc/shuangjin_r2/engine/maps.py",
            "tools/dcc/shuangjin_r2/engine/pairs.py",
        ),
        ("tools/dcc/shuangjin_r2/test_r2_tiles_engine_cov.py",),
        (),
    ),
    (
        (
            "tools/dcc/shuangjin_r2/face_chart.py",
            "tools/dcc/shuangjin_r2/face_maps.py",
            "tools/dcc/shuangjin_r2/hair_atlas.py",
            "tools/dcc/shuangjin_r2/hair_chart.py",
            "tools/dcc/shuangjin_r2/hair_maps.py",
            "tools/dcc/shuangjin_r2/hero_maps.py",
            "tools/dcc/shuangjin_r2/hero_roots.py",
        ),
        ("tools/dcc/shuangjin_r2/test_r2_face_hair_cov.py",),
        (),
    ),
    (
        (
            "tools/dcc/shuangjin_r2/hair_groom.py",
            "tools/dcc/shuangjin_r2/hero_groom.py",
        ),
        ("tools/dcc/shuangjin_r2/test_r2_groom_cov.py",),
        (),
    ),
    (
        (
            "tools/dcc/shuangjin_r2/surface_atlas.py",
            "tools/dcc/shuangjin_r2/surface_look.py",
            "tools/dcc/shuangjin_r2/surface_maps.py",
            "tools/dcc/shuangjin_r2/surface_paint.py",
            "tools/dcc/shuangjin_r2/surface_parts.py",
            "tools/dcc/shuangjin_r2/surface_rim.py",
            "tools/dcc/shuangjin_r2/surface_skin.py",
        ),
        ("tools/dcc/shuangjin_r2/test_r2_surface_cov.py",),
        (),
    ),
    (
        (
            "tools/shuangjin/nature/atlas.py",
            "tools/shuangjin/nature/memo.py",
            "tools/shuangjin/nature/paving.py",
            "tools/shuangjin/nature/planting.py",
            "tools/shuangjin/nature/repair.py",
        ),
        ("tools/shuangjin/nature/test_nature_pure_cov.py",),
        (),
    ),
    (
        (
            "tools/shuangjin/nature/banks.py",
            "tools/shuangjin/nature/check.py",
            "tools/shuangjin/nature/placement.py",
            "tools/shuangjin/nature/window.py",
        ),
        ("tools/shuangjin/nature/test_nature_placement_cov.py",),
        (),
    ),
    (
        (
            "tools/shuangjin/infra/forks.py",
            "tools/shuangjin/infra/stone.py",
            "tools/shuangjin/infra/turn.py",
            "tools/shuangjin/dressing/night.py",
        ),
        ("tools/shuangjin/infra/test_infra_pure_cov.py",),
        (),
    ),
    (
        (
            "tools/shuangjin/infra/check.py",
            "tools/shuangjin/infra/views.py",
        ),
        ("tools/shuangjin/infra/test_infra_check_cov.py",),
        (),
    ),
    (
        (
            "tools/shuangjin/dressing/evidence.py",
            "tools/shuangjin/dressing/footing.py",
            "tools/shuangjin/dressing/inputs.py",
            "tools/shuangjin/dressing/ways.py",
        ),
        ("tools/shuangjin/dressing/test_dressing_pure_cov.py",),
        (),
    ),
    (
        (".coveragerc", "quality-gates/coverage_report.py"),
        (
            "quality-gates/tests/test_data_and_impact_gates.py",
            "quality-gates/tests/test_runner_engine.py",
            "quality-gates/tests/test_cov_runner_core.py",
            "quality-gates/tests/test_cov_hygiene_data_gates.py",
        ),
        (),
    ),
    (
        (".agents/", ".claude/"),
        RELEASE_PIPELINE_TARGETS,
        (),
    ),
    (
        ("build/notices/", "tools/art/verify_release_notices.py"),
        (
            "tools/art/verify_release_notices.py",
            "tools/art/test_art_helpers_cov.py",
        ),
        (),
    ),
    (
        ("tools/art/lint_art.py",),
        ("tools/art/test_lint_art_unit.py",),
        (),
    ),
    (
        ("tools/art/pack_pbr_maps.py",),
        ("tools/art/test_pack_pbr_unit.py",),
        (),
    ),
    (
        ("tools/art/generate_nano_banana.py",),
        ("tools/art/test_generate_nano_banana.py",),
        (),
    ),
    (
        ("tools/art/visual_fidelity.py",),
        ("tools/art/test_art_helpers_cov.py",),
        (),
    ),
    (
        ("content/data/sj_", "content/data/shuangjin"),
        (
            "tools/city/test_district_design.py",
            "tools/city/test_district_review.py",
            "tools/city/test_shuangjin_growth.py",
        ),
        (),
    ),
    (
        ("tools/city/",),
        (
            "tools/city/test_district_design.py",
            "tools/city/test_district_review.py",
            "tools/city/test_shuangjin_growth.py",
            "tools/city/test_city_cov.py",
            "tools/city/test_city_layout_cov.py",
            "tools/city/test_city_pdf_cov.py",
        ),
        (),
    ),
    (
        ("tools/terrain/", "tools/terrain_spline.py"),
        (
            "tools/terrain/test_terrain_spline.py",
            "tools/terrain/test_terrain_cov.py",
        ),
        (),
    ),
    (
        ("tools/ue_import/run_ue_steps.py",),
        ("tools/ue_import/test_run_ue_steps_cov.py",),
        (),
    ),
    (
        ("tools/ue_import/",),
        (
            "tools/ue_import/test_shuangjin_runner.py",
            "tools/ue_import/test_import_hero_animations.py",
        ),
        (),
    ),
)

# Heavy (>5s), Git LFS-reading, and DCC/Blender suites routed ONLY under --tier nightly
# (used by verification-pipeline per DEC-174; never added to PR fast rules under DEC-172).
NIGHTLY_IMPACT_RULES: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...], Tuple[str, ...]], ...] = (
    (
        (
            "quality-gates/run_gates.py",
            "quality-gates/gates/common.py",
            "quality-gates/gates/scan_context.py",
            "quality-gates/gates/cache.py",
            "quality-gates/gates/__init__.py",
            "quality-gates/gates/art_quality_gate.py",
            "quality-gates/gates/art_inventory_gate.py",
            "quality-gates/gates/security_privacy_gate.py",
            "quality-gates/gates/correctness_maintainability_gate.py",
            "quality-gates/tests/test_sj022_gates.py",
        ),
        ("quality-gates/tests/test_sj022_gates.py",),
        (),
    ),
    (
        (
            "quality-gates/coverage_report.py",
            "quality-gates/gates/test_impact_gate.py",
            ".coveragerc",
            "quality-gates/tests/test_coverage_integration_nightly.py",
        ),
        ("quality-gates/tests/test_coverage_integration_nightly.py",),
        (),
    ),
    (
        ("source/murimcore/", "source/murimgame/", "source/murimgametests/", "content/data/"),
        (".agents/skills/verification-pipeline/scripts/test_verification_scope.py",),
        (),
    ),
    (
        ("tools/art/visual_fidelity.py", "tools/art/test_visual_fidelity.py"),
        ("tools/art/test_visual_fidelity.py",),
        (),
    ),
    (
        ("tools/terrain/",),
        ("tools/terrain/test_shuangjin_terrain.py",),
        (),
    ),
    (
        ("tools/city/", "content/data/sj_", "content/data/shuangjin"),
        (
            "tools/city/test_shuangjin_census.py",
            "tools/city/test_shuangjin_east_rim.py",
            "tools/city/test_shuangjin_lantern_court.py",
        ),
        (),
    ),
    (
        ("tools/dcc/build_all_meshes.py", "tools/ue_import/run_ue_steps.py", "tools/sync_win_mirror.sh"),
        ("tools/test_phase2_tooling.py",),
        (),
    ),
    (
        ("tools/dcc/hero/",),
        (),
        ("tools/dcc/hero/character",),
    ),
    (
        ("tools/dcc/shuangjin_r2/",),
        (),
        ("tools/dcc/shuangjin_r2",),
    ),
    (
        ("tools/ue_import/",),
        ("tools/ue_import/test_import_hero_character.py",),
        (),
    ),
    (
        ("tools/shuangjin/engine/",),
        (
            "tools/shuangjin/engine/test_audit_evidence.py",
            "tools/shuangjin/engine/test_district_views.py",
            "tools/shuangjin/engine/test_motion_pass.py",
            "tools/shuangjin/engine/test_package.py",
            "tools/shuangjin/engine/test_presets.py",
            "tools/shuangjin/engine/test_saved_channels.py",
            "tools/shuangjin/engine/test_solids.py",
        ),
        (),
    ),
    (
        ("tools/shuangjin/nature/",),
        (),
        ("tools/shuangjin/nature",),
    ),
    (
        ("tools/shuangjin/surface/",),
        (),
        ("tools/shuangjin/surface",),
    ),
    (
        ("tools/shuangjin/survey/",),
        (),
        ("tools/shuangjin/survey",),
    ),
    (
        ("tools/shuangjin/infra/",),
        (),
        ("tools/shuangjin/infra",),
    ),
    (
        (
            "content/data/footpaths/",
            "staging/crossings/meshes/landmarks/",
            "staging/crossings/meshes/walls/",
            "tools/shuangjin/navigation/dressing.py",
            "staging/crossings/meshes/trade/",
            "staging/crossings/meshes/street/",
            "staging/crossings/meshes/furniture/",
            "staging/crossings/placements/rooms_dressing_",
            "staging/crossings/placements/dressing_",
        ),
        ("tools/shuangjin/arch/landmarks/test_stairways.py",),
        (),
    ),
    (
        ("tools/shuangjin/arch/",),
        (),
        ("tools/shuangjin/arch", "tools/shuangjin/arch/landmarks"),
    ),
    (
        ("tools/shuangjin/dressing/",),
        (),
        ("tools/shuangjin/dressing",),
    ),
)

# Extra bulk targets run in unscoped full-repo `--tier nightly` mode.
NIGHTLY_BULK_TARGETS: Tuple[str, ...] = (
    "quality-gates/tests/test_coverage_integration_nightly.py",
    "quality-gates/tests/test_sj022_gates.py",
    "tools/perf/test_perf_profile.py",
    "tools/perf/test_perf_cov.py",
    "tools/terrain/test_terrain_spline.py",
    "tools/terrain/test_terrain_cov.py",
    "tools/dcc/test_dcc_host_cov.py",
    "tools/dcc/hero/animation/test_animation_cov.py",
    "tools/dcc/hero/character/test_clean_blend.py",
    "tools/dcc/hero/character/test_proof_rules.py",
    "tools/dcc/hero/character/test_character_pure_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_pure_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_audit_assemble_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_tiles_engine_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_face_hair_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_groom_cov.py",
    "tools/dcc/shuangjin_r2/test_r2_surface_cov.py",
    "tools/dcc/shuangjin_r2/test_check_hair.py",
    "tools/dcc/shuangjin_r2/test_check_head.py",
    "tools/art/test_lint_art_unit.py",
    "tools/art/test_pack_pbr_unit.py",
    "tools/art/test_generate_nano_banana.py",
    "tools/art/test_art_helpers_cov.py",
    "tools/art/test_visual_fidelity.py",
    "tools/city/test_district_design.py",
    "tools/city/test_district_review.py",
    "tools/city/test_shuangjin_growth.py",
    "tools/city/test_city_cov.py",
    "tools/city/test_city_layout_cov.py",
    "tools/city/test_city_pdf_cov.py",
    "tools/city/test_shuangjin_census.py",
    "tools/city/test_shuangjin_east_rim.py",
    "tools/city/test_shuangjin_lantern_court.py",
    "tools/ue_import/test_shuangjin_runner.py",
    "tools/ue_import/test_run_ue_steps_cov.py",
    "tools/ue_import/test_import_hero_animations.py",
    "tools/ue_import/test_import_hero_character.py",
    "tools/test_phase2_tooling.py",
    "tools/shuangjin/common/test_dcc.py",
    "tools/shuangjin/common/test_cache_data.py",
    "tools/shuangjin/common/test_common_cov.py",
    "tools/shuangjin/dressing/test_dressing_pure_cov.py",
    "tools/shuangjin/infra/test_infra_pure_cov.py",
    "tools/shuangjin/infra/test_infra_check_cov.py",
    "tools/shuangjin/infra/test_forks.py",
    "tools/shuangjin/nature/test_nature_pure_cov.py",
    "tools/shuangjin/nature/test_nature_placement_cov.py",
    "tools/shuangjin/nature/test_repair.py",
    "tools/shuangjin/nature/test_cliffs.py",
    "tools/shuangjin/nature/test_planting.py",
    "tools/shuangjin/nature/test_vista.py",
    "tools/shuangjin/surface/test_textures.py",
    "tools/shuangjin/surface/test_shelter.py",
    "tools/shuangjin/surface/test_plaster.py",
    "tools/shuangjin/surface/test_rain.py",
    "tools/shuangjin/surface/test_surface_cov.py",
    "tools/shuangjin/surface/test_surface_sets_cov.py",
    "tools/shuangjin/survey/test_court.py",
    "tools/shuangjin/survey/test_district_coverage.py",
    "tools/shuangjin/survey/test_paving.py",
    "tools/shuangjin/survey/test_stairs.py",
    "tools/shuangjin/survey/test_roof_reach.py",
    "tools/shuangjin/survey/test_terrain.py",
    "tools/shuangjin/survey/test_survey_cov.py",
    "tools/shuangjin/survey/test_survey_city_cov.py",
    "tools/shuangjin/engine/test_air_pass.py",
    "tools/shuangjin/engine/test_audit_evidence.py",
    "tools/shuangjin/engine/test_compiled.py",
    "tools/shuangjin/engine/test_district_views.py",
    "tools/shuangjin/engine/test_engine_cov.py",
    "tools/shuangjin/engine/test_import_assets.py",
    "tools/shuangjin/engine/test_inspect_map.py",
    "tools/shuangjin/engine/test_lighting.py",
    "tools/shuangjin/engine/test_litter.py",
    "tools/shuangjin/engine/test_motion_pass.py",
    "tools/shuangjin/engine/test_package.py",
    "tools/shuangjin/engine/test_particles.py",
    "tools/shuangjin/engine/test_presets.py",
    "tools/shuangjin/engine/test_recover.py",
    "tools/shuangjin/engine/test_run.py",
    "tools/shuangjin/engine/test_saved_channels.py",
    "tools/shuangjin/engine/test_sky_material.py",
    "tools/shuangjin/engine/test_solids.py",
    "tools/shuangjin/engine/test_tables.py",
    "tools/shuangjin/engine/test_tests.py",
    "tools/shuangjin/engine/test_traversal.py",
    "tools/shuangjin/engine/test_weather_pass.py",
)

# Longest-Processing-Time-First (LPT) launch priority weights so known heavier suites start
# first and minimize parallel makespan tail latency (results remain emitted in sorted order).
_LPT_SUITE_WEIGHTS: Dict[str, int] = {
    "quality-gates/tests/test_sj022_gates.py": 100,
    "quality-gates/tests/test_repo_and_config_gates.py": 90,
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_remediation.py": 105,
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_gates.py": 100,
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_flow.py": 95,
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_state.py": 45,
    ".agents/skills/release-pipeline/scripts/test_release_pipeline_release.py": 80,
    ".agents/skills/verification-pipeline/scripts/test_verification_repairs.py": 105,
    ".agents/skills/verification-pipeline/scripts/test_verification_pipeline.py": 105,
    ".agents/skills/verification-pipeline/scripts/test_verification_council.py": 85,
    "quality-gates/tests/test_runner_engine.py": 75,
    "quality-gates/tests/test_static_analysis_gates.py": 65,
    "quality-gates/tests/test_gates.py": 60,
    "quality-gates/tests/test_data_and_impact_gates.py": 50,
    ".agents/skills/workflow/scripts/test_workflow_config.py": 35,
    "tools/shuangjin/arch/landmarks/test_doorways.py": 110,
    "tools/shuangjin/arch/landmarks/test_stairways.py": 110,
    "tools/shuangjin/dressing/test_dressing.py": 100,
    "tools/shuangjin/dressing/test_dressing_rooms.py": 105,
    "tools/shuangjin/infra/test_forks.py": 100,
    "tools/city/test_shuangjin_census.py": 100,
    "tools/terrain/test_shuangjin_terrain.py": 100,
    "tools/shuangjin/arch/test_projections.py": 100,
    "tools/shuangjin/infra/test_paved_edges.py": 100,
    "tools/shuangjin/infra/test_retaining.py": 100,
    "tools/shuangjin/dressing/test_stair_ways.py": 100,
    "tools/city/test_shuangjin_east_rim.py": 90,
    "tools/shuangjin/arch/landmarks/test_solidity.py": 85,
    "tools/shuangjin/arch/test_stairs.py": 85,
    "tools/city/test_shuangjin_lantern_court.py": 80,
    "tools/dcc/shuangjin_r2/test_check_head.py": 80,
    "tools/shuangjin/survey/test_terrain.py": 80,
    "tools/city/test_district_review.py": 60,
    "tools/shuangjin/infra/test_galleries.py": 55,
}


@dataclass
class TargetRunResult:
    target: str
    status: str  # PASS | FAIL | TIMEOUT | ERROR
    duration_ms: int
    returncode: int
    command: str
    tail: str = ""
    retried: bool = False
    uninstrumented_fallback: bool = False


# ---------------------------------------------------------------------------
# Context-aware helpers
# ---------------------------------------------------------------------------

def _rel_posix(fp: Path, repo: Path) -> str:
    try:
        return fp.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        try:
            return fp.relative_to(repo).as_posix()
        except ValueError:
            return fp.as_posix()


# ---------------------------------------------------------------------------
# Target selection
# ---------------------------------------------------------------------------

def _matches_prefix(rel_low: str, prefix: str) -> bool:
    if prefix.endswith("/") or prefix.endswith("_"):
        return rel_low.startswith(prefix)
    return rel_low == prefix or rel_low.startswith(prefix + "/") or rel_low.startswith(prefix)


# Fast PR-eligible targets explicitly vetted as zero-LFS and <=5s.
_PR_EXPLICIT_TARGETS: frozenset[str] = frozenset(
    t.lower()
    for t in (
        *CORE_FAST_TARGETS,
        *(target for _, static_targets, _ in IMPACT_RULES for target in static_targets),
    )
)

# Nightly-only heavy/LFS/DCC test targets and prefixes excluded from --tier pr
# across direct-test, prefix, discovery, and fallback selection (DEC-172 / DEC-174).
_NIGHTLY_ONLY_TARGETS: frozenset[str] = frozenset(
    t.lower()
    for t in (
        *(target for _, static_targets, _ in NIGHTLY_IMPACT_RULES for target in static_targets),
        *NIGHTLY_BULK_TARGETS,
    )
    if t.lower() not in _PR_EXPLICIT_TARGETS
)

_NIGHTLY_ONLY_TEST_PREFIXES: Tuple[str, ...] = (
    "tools/art/test_shuangjin_",
    "tools/terrain/test_shuangjin_terrain.py",
    "tools/test_phase2_tooling.py",
    "tools/dcc/shuangjin_npc/",
    "tools/dcc/regions/",
    "tools/dcc/shuangjin_r2/",
    "tools/shuangjin/arch/",
    "tools/shuangjin/dressing/",
    "tools/shuangjin/infra/",
    "tools/shuangjin/nature/",
)


def _is_pr_eligible_target(rel_posix: str) -> bool:
    """Return False for Nightly-only heavy/LFS/DCC suites so they never leak into --tier pr."""
    low = rel_posix.lower()
    if low in _PR_EXPLICIT_TARGETS:
        return True
    if low in _NIGHTLY_ONLY_TARGETS:
        return False
    return not any(low.startswith(pref) for pref in _NIGHTLY_ONLY_TEST_PREFIXES)


def _norm_target_key(path: Path) -> str:
    return os.path.normcase(os.path.normpath(str(path.resolve())))


def select_impacted_targets(
    repo: Path,
    changed_rels: Sequence[str],
    exclude_active: bool = True,
    tier: str = TIER_PR,
) -> List[str]:
    """Deterministically map changed repo-relative paths to sorted existing unittest file paths."""
    if tier not in VALID_TIERS:
        raise ValueError(f"Unsupported test-impact tier {tier!r}; expected one of {VALID_TIERS}")
    active_rules = IMPACT_RULES if tier == TIER_PR else (*IMPACT_RULES, *NIGHTLY_IMPACT_RULES)
    repo_resolved = Path(repo).resolve()
    selected: Set[str] = set()
    active_guard: Set[str] = set()
    if exclude_active:
        raw_guard = os.environ.get(_RECURSION_GUARD_ENV, "")
        if raw_guard:
            active_guard = {
                os.path.normcase(os.path.normpath(item.strip()))
                for item in raw_guard.split(os.pathsep)
                if item.strip()
            }

    for raw_rel in changed_rels:
        raw_path = Path(raw_rel)
        if raw_path.is_absolute() or bool(raw_path.drive):
            try:
                resolved_raw = raw_path.resolve()
                if not resolved_raw.is_relative_to(repo_resolved):
                    continue
                rel = resolved_raw.relative_to(repo_resolved).as_posix()
            except (OSError, ValueError):
                continue
        else:
            rel = raw_rel.replace("\\", "/")
            while rel.startswith("./"):
                rel = rel[2:]
            rel = rel.lstrip("/")
            if ".." in rel.split("/"):
                try:
                    resolved_raw = (repo_resolved / rel).resolve()
                    if not resolved_raw.is_relative_to(repo_resolved):
                        continue
                    rel = resolved_raw.relative_to(repo_resolved).as_posix()
                except (OSError, ValueError):
                    continue
        rel_low = rel.lower()

        # Direct rule: any added/modified test_*.py or *_test.py strictly inside repo is included,
        # excluding gate implementation modules under quality-gates/gates/ (e.g., test_impact_gate.py)
        # and retired automated playtest suites under tests/playtest/ (DEC-171).
        # Under --tier pr, Nightly-only heavy/LFS/DCC suites are filtered out uniformly below.
        name = rel.rsplit("/", 1)[-1]
        if _TEST_PY_NAME_RE.match(name) and not rel_low.startswith(("quality-gates/gates/", "tests/playtest/")):
            fp = repo_resolved / rel
            try:
                fp_resolved = fp.resolve()
                in_repo = fp_resolved.is_relative_to(repo_resolved)
            except (OSError, ValueError):
                in_repo = False
            if in_repo and fp_resolved.is_file():
                resolved_rel = fp_resolved.relative_to(repo_resolved).as_posix()
                if not resolved_rel.lower().startswith(("quality-gates/gates/", "tests/playtest/")):
                    selected.add(resolved_rel)

        # Prefix routing rules
        matched_any_rule = False
        for prefixes, static_targets, discover_dirs in active_rules:
            if any(_matches_prefix(rel_low, pref) for pref in prefixes):
                matched_any_rule = True
                for t in static_targets:
                    tfp = repo_resolved / t
                    try:
                        tfp_resolved = tfp.resolve()
                        if tfp_resolved.is_relative_to(repo_resolved) and tfp_resolved.is_file():
                            selected.add(tfp_resolved.relative_to(repo_resolved).as_posix())
                    except (OSError, ValueError):
                        continue
                for d in discover_dirs:
                    ddir = repo_resolved / d
                    if ddir.is_dir():
                        for fp in sorted(ddir.glob("*.py")):
                            if _TEST_PY_NAME_RE.match(fp.name):
                                try:
                                    fp_resolved = fp.resolve()
                                    if fp_resolved.is_relative_to(repo_resolved):
                                        selected.add(fp_resolved.relative_to(repo_resolved).as_posix())
                                except (OSError, ValueError):
                                    continue

        # Fail-safe fallback for any new/unlisted Python module under quality-gates/ (excluding
        # individual test files under quality-gates/tests/ already handled by the direct rule).
        if (
            not matched_any_rule
            and rel_low.startswith("quality-gates/")
            and rel_low.endswith(".py")
            and not (rel_low.startswith("quality-gates/tests/") and _TEST_PY_NAME_RE.match(name))
        ):
            ddir = repo_resolved / "quality-gates" / "tests"
            if ddir.is_dir():
                for fp in sorted(ddir.glob("*.py")):
                    if _TEST_PY_NAME_RE.match(fp.name):
                        try:
                            fp_resolved = fp.resolve()
                            if fp_resolved.is_relative_to(repo_resolved):
                                selected.add(fp_resolved.relative_to(repo_resolved).as_posix())
                        except (OSError, ValueError):
                            continue

    if tier == TIER_PR:
        selected = {t for t in selected if _is_pr_eligible_target(t)}

    if active_guard:
        selected = {t for t in selected if _norm_target_key(repo_resolved / t) not in active_guard}

    return sorted(selected)


def _deferred_nightly_targets(repo: Path, changed_rels: Sequence[str]) -> List[str]:
    """Return directly changed Nightly-only test files that were skipped under --tier pr."""
    repo_resolved = repo.resolve()
    deferred: Set[str] = set()
    for raw in changed_rels:
        rel = raw.replace("\\", "/").strip()
        if not rel or rel.lower().startswith("tests/playtest/"):
            continue
        p = Path(rel)
        if p.is_absolute() or not _TEST_PY_NAME_RE.match(p.name):
            continue
        cand = repo_resolved / rel
        try:
            cand_resolved = cand.resolve()
            if not cand_resolved.is_relative_to(repo_resolved) or not cand_resolved.is_file():
                continue
            resolved_rel = cand_resolved.relative_to(repo_resolved).as_posix()
        except (OSError, ValueError):
            continue
        if resolved_rel.lower() == "quality-gates/gates/test_impact_gate.py":
            continue
        if not _is_pr_eligible_target(resolved_rel):
            deferred.add(resolved_rel)
    return sorted(deferred)


def _format_deferred_note(repo: Path, touched: Sequence[str], tier: str) -> str:
    if tier != TIER_PR:
        return ""
    deferred = _deferred_nightly_targets(repo, touched)
    if not deferred:
        return ""
    return f"; deferred to --tier nightly: {', '.join(deferred)}"


def _resolve_targets(
    repo: Path,
    base: Optional[str],
    head: Optional[str],
    paths: Optional[Sequence[str]],
    report: GateReport,
    ctx: object,
    tier: str = TIER_PR,
) -> Tuple[List[str], str]:
    """Return (sorted_targets, mode_description)."""
    if tier not in VALID_TIERS:
        report.add_blocked(f"Unsupported --tier value {tier!r}; expected one of {', '.join(VALID_TIERS)}.")
        return [], "tier"
    if base or head:
        if not (base and head):
            report.add_blocked("Both --base and --head are required for git diff mode.")
            return [], "diff"
        if base.startswith("-") or head.startswith("-"):
            report.add_blocked(f"Invalid git revision(s) starting with '-': base={base}, head={head}")
            return [], "diff"
        if not _ctx_is_git_repo(repo, ctx):
            report.add_blocked(f"Not a git repository: {repo}")
            return [], "diff"
        if not _ctx_rev_parse(repo, base, ctx) or not _ctx_rev_parse(repo, head, ctx):
            report.add_blocked(f"Invalid git revision(s): base={base}, head={head}")
            return [], "diff"
        changed = _ctx_changed_files(repo, base, head, ctx)
        if changed is None:
            report.add_blocked(f"Failed to compute git diff {base}...{head}")
            return [], "diff"
        deleted = _ctx_deleted_files(repo, base, head, ctx)
        touched = sorted({p.replace("\\", "/") for p in (*changed, *deleted) if p.strip()})
        selected = select_impacted_targets(repo, touched, tier=tier)
        defer_note = "" if selected else _format_deferred_note(repo, touched, tier)
        return (
            selected,
            f"diff ({len(changed)} changed, {len(deleted)} deleted file(s), tier={tier}{defer_note})",
        )

    if paths:
        files = _ctx_iter_repo_files(repo, paths=paths, exts=None, ctx=ctx)
        rels = [_rel_posix(fp, repo) for fp in files]
        selected = select_impacted_targets(repo, rels, tier=tier)
        defer_note = "" if selected else _format_deferred_note(repo, rels, tier)
        return selected, f"paths ({len(rels)} file(s), tier={tier}{defer_note})"

    # Full-repo mode: PR runs core fast CI/CD tests; nightly adds bulk/LFS/tooling suites
    candidates = CORE_FAST_TARGETS if tier == TIER_PR else (*CORE_FAST_TARGETS, *NIGHTLY_BULK_TARGETS)
    targets = sorted({t for t in candidates if (repo / t).is_file()})
    label = "full-repo core fast suite" if tier == TIER_PR else "full-repo nightly bulk suite"
    return targets, label


# ---------------------------------------------------------------------------
# Parallel subprocess execution
# ---------------------------------------------------------------------------

def _extract_failure_tail(stdout: str, stderr: str, max_lines: int = 8) -> str:
    combined = "\n".join(part.strip() for part in (stderr, stdout) if part and part.strip())
    lines = [ln for ln in combined.splitlines() if ln.strip()]
    if not lines:
        return "(no output)"
    tail = lines[-max_lines:]
    text = " | ".join(tail)
    if len(text) > 600:
        text = "..." + text[-597:]
    return text


def _safe_file_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _order_targets_lpt(repo: Path, targets: Sequence[str]) -> List[str]:
    """Order targets Longest-Processing-Time-First to minimize parallel makespan tail latency."""
    return sorted(
        targets,
        key=lambda rel: (
            -_LPT_SUITE_WEIGHTS.get(rel.lower(), 0),
            -_safe_file_size(repo / rel),
            rel,
        ),
    )


def _default_workers() -> int:
    """Every core of a small machine. A large one keeps a quarter free for the engine that runs beside the suites."""
    cores = os.cpu_count() or 4
    return max(1, min(8, cores), min(12, cores * 3 // 4))


def _stop_tree(proc: "subprocess.Popen[str]") -> None:
    """Stop a suite together with everything it started."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False, timeout=30)
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
    proc.kill()


def _run_bounded(cmd: Sequence[str], cwd: Path, env: Dict[str, str], timeout_sec: int) -> "subprocess.CompletedProcess[str]":
    """Like subprocess.run, but a suite over its limit cannot hold up the gate.

    subprocess.run stops only the suite's own process and then waits for the end of its output. Worker processes of the
    suite outlive it with that pipe open, so the wait never ends.
    """
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
        start_new_session=os.name != "nt",
        creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0),  # The game that plays beside them goes first
    )
    try:
        out, err = proc.communicate(timeout=timeout_sec)
    except subprocess.TimeoutExpired:
        _stop_tree(proc)
        try:
            out, err = proc.communicate(timeout=_STOPPED_OUTPUT_SEC)
        except subprocess.TimeoutExpired as late:
            out, err = late.stdout, late.stderr
        raise subprocess.TimeoutExpired(cmd, timeout_sec, out, err) from None
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def _run_single_target(
    repo: Path,
    target_rel: str,
    timeout_sec: int,
    active_targets_env: str,
    coverage_rc: Optional[Path] = None,
) -> TargetRunResult:
    repo = repo.resolve()  # A temporary folder on Windows can come with a short name, such as RUNNER~1
    fp = (repo / target_rel).resolve()
    unit_args = ["-m", "unittest", "discover", "-s", str(fp.parent), "-p", fp.name]
    if coverage_rc is not None:
        cmd = [sys.executable, "-B", "-m", "coverage", "run", f"--rcfile={coverage_rc}", *unit_args]
    else:
        cmd = [sys.executable, "-B", *unit_args]
    display_cmd = f"python -B -m unittest discover -s {fp.parent.relative_to(repo).as_posix() if fp.parent != repo else '.'} -p {fp.name}"

    env = {k: v for k, v in os.environ.items() if k not in _GIT_CONTEXT_ENV_KEYS}
    py_parts = [str(fp.parent), str(repo)]
    if env.get("PYTHONPATH"):
        py_parts.append(env["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(py_parts)
    env[_RECURSION_GUARD_ENV] = active_targets_env
    if coverage_rc is not None:
        env.pop("COVERAGE_FILE", None)
        env["COVERAGE_PROCESS_START"] = str(coverage_rc)

    t0 = time.perf_counter()
    try:
        proc = _run_bounded(cmd, repo, env, timeout_sec)
        duration_ms = int((time.perf_counter() - t0) * 1000)
        if proc.returncode == 0:
            return TargetRunResult(
                target=target_rel,
                status="PASS",
                duration_ms=duration_ms,
                returncode=0,
                command=display_cmd,
            )
        return TargetRunResult(
            target=target_rel,
            status="FAIL",
            duration_ms=duration_ms,
            returncode=proc.returncode,
            command=display_cmd,
            tail=_extract_failure_tail(proc.stdout, proc.stderr),
        )
    except subprocess.TimeoutExpired as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        out_s = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err_s = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        tail = _extract_failure_tail(out_s, err_s)
        return TargetRunResult(
            target=target_rel,
            status="TIMEOUT",
            duration_ms=duration_ms,
            returncode=-1,
            command=display_cmd,
            tail=f"Timed out after {timeout_sec}s; last output: {tail}",
        )
    except OSError as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        return TargetRunResult(
            target=target_rel,
            status="ERROR",
            duration_ms=duration_ms,
            returncode=127,
            command=display_cmd,
            tail=str(exc),
        )


def _load_coverage_helper() -> Any:
    qg_root = Path(__file__).resolve().parents[1]
    if str(qg_root) not in sys.path:
        sys.path.insert(0, str(qg_root))
    import coverage_report  # type: ignore[import-not-found]

    return coverage_report


_COVERAGE_ERROR_MARKERS: Tuple[str, ...] = (
    "coverage.exceptions.",
    "coverageexception",
    "configerror",
    "unknown patch",
    "error in config",
    "couldn't read",
)


def _looks_like_coverage_error(tail: str) -> bool:
    low = (tail or "").lower()
    return any(marker in low for marker in _COVERAGE_ERROR_MARKERS)


def _execute_targets_parallel(
    repo: Path,
    targets: Sequence[str],
    workers: int,
    timeout_sec: int,
    active_targets_env: str,
    coverage_rc: Optional[Path] = None,
) -> List[TargetRunResult]:
    cov_kwargs: Dict[str, Any] = {"coverage_rc": coverage_rc} if coverage_rc is not None else {}
    results: List[TargetRunResult] = []
    if workers <= 1 or len(targets) == 1:
        for t in targets:
            results.append(_run_single_target(repo, t, timeout_sec, active_targets_env, **cov_kwargs))
    else:
        launch_order = _order_targets_lpt(repo, targets)
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            future_map = {
                pool.submit(_run_single_target, repo, t, timeout_sec, active_targets_env, **cov_kwargs): t
                for t in launch_order
            }
            by_target: Dict[str, TargetRunResult] = {}
            for fut in concurrent.futures.as_completed(future_map):
                res = fut.result()
                by_target[res.target] = res
            results = [by_target[t] for t in targets]

    # A busy host or report-only coverage overhead can starve parallel suites. Re-run each timeout
    # once, alone and with a longer limit—and WITHOUT coverage instrumentation—so coverage overhead
    # can never turn a passing unittest suite into a TI-2 failure. If coverage instrumentation itself
    # errored on a suite, likewise re-run uninstrumented so TI-2 always reflects authoritative results.
    for i, res in enumerate(results):
        if res.status == "TIMEOUT":
            retried_res = _run_single_target(
                repo, res.target, timeout_sec * _TIMEOUT_RETRY_MULTIPLIER, active_targets_env
            )
            retried_res.retried = True
            retried_res.uninstrumented_fallback = coverage_rc is not None
            results[i] = retried_res
        elif coverage_rc is not None and res.status == "FAIL" and _looks_like_coverage_error(res.tail):
            retried_res = _run_single_target(repo, res.target, timeout_sec, active_targets_env)
            retried_res.uninstrumented_fallback = True
            results[i] = retried_res
    return results


def _run_targets_with_optional_coverage(
    repo: Path,
    targets: Sequence[str],
    workers: int,
    timeout_sec: int,
    active_targets_env: str,
    *,
    coverage_enabled: bool,
    coverage_out: Optional[Path],
    coverage_config: Optional[Path],
) -> Tuple[List[TargetRunResult], Optional[Dict[str, Any]]]:
    """Run targets and collect strictly report-only coverage; coverage failures never affect TI-2."""
    if not (coverage_enabled or coverage_out is not None):
        return _execute_targets_parallel(repo, targets, workers, timeout_sec, active_targets_env), None
    results: Optional[List[TargetRunResult]] = None
    cov_summary: Optional[Dict[str, Any]] = None
    try:
        cov_mod = _load_coverage_helper()
        if not cov_mod.coverage_available():
            results = _execute_targets_parallel(repo, targets, workers, timeout_sec, active_targets_env)
            return results, {"available": False, "error": "coverage package is not installed"}
        base_rc = cov_mod.resolve_rcfile(repo, coverage_config)
        with tempfile.TemporaryDirectory(prefix="murim-ti-cov-") as cov_tmp:
            cov_tmp_p = Path(cov_tmp)
            data_file = cov_tmp_p / ".coverage"
            run_rc = cov_mod._build_temp_rcfile(
                base_rc, data_file, cov_tmp_p / "run.coveragerc", repo=repo, strip_report_omit=True
            )
            report_rc = cov_mod._build_temp_rcfile(
                base_rc, data_file, cov_tmp_p / "report.coveragerc", repo=repo, strip_report_omit=False
            )
            ok, preflight_err = cov_mod.preflight_rcfile(repo, run_rc)
            if not ok:
                results = _execute_targets_parallel(repo, targets, workers, timeout_sec, active_targets_env)
                return results, {"available": False, "error": preflight_err}
            results = _execute_targets_parallel(
                repo, targets, workers, timeout_sec, active_targets_env, coverage_rc=run_rc
            )
            fallbacks = [r.target for r in results if r.uninstrumented_fallback]
            if fallbacks:
                cov_summary = {
                    "available": False,
                    "error": (
                        f"coverage incomplete: {len(fallbacks)} suite(s) fell back to uninstrumented "
                        f"execution ({', '.join(fallbacks)})"
                    ),
                }
            else:
                try:
                    cov_summary = cov_mod.combine_and_summarize(repo, report_rc, out_dir=coverage_out)
                except Exception as exc:  # noqa: BLE001 - report-only coverage must never escape gate
                    cov_summary = {"available": False, "error": f"coverage aggregation failed: {exc}"}
        return results, cov_summary
    except Exception as exc:  # noqa: BLE001 - report-only coverage setup/cleanup must never escape gate
        if results is not None:
            # Preserve authoritative unittest results if temp-dir cleanup raised after execution.
            return results, cov_summary or {"available": False, "error": f"coverage cleanup failed: {exc}"}
        results = _execute_targets_parallel(repo, targets, workers, timeout_sec, active_targets_env)
        return results, {"available": False, "error": f"coverage setup failed: {exc}"}


def _record_coverage_check(
    report: GateReport,
    summary: Dict[str, Any],
    coverage_out: Optional[Path],
) -> None:
    if not summary.get("available"):
        reason = summary.get("error") or "coverage data unavailable"
        report.add_check("TI-3", "Report-only Python line coverage", "SKIP", str(reason))
        return
    tot = summary["total"]
    out_note = f"; wrote {coverage_out.as_posix()}" if coverage_out is not None else ""
    report.add_check(
        "TI-3",
        "Report-only Python line coverage",
        "PASS",
        f"{tot['percent']:.2f}% ({tot['covered']}/{tot['statements']} statements across {tot['files']} file(s)){out_note}",
    )
    for row in summary.get("directories", []):
        report.notes.append(
            f"COVERAGE `{row['directory']}`: {row['percent']:.2f}% ({row['covered']}/{row['statements']} stmts)"
        )


# ---------------------------------------------------------------------------
# Gate Entry Point
# ---------------------------------------------------------------------------

def run_test_impact_gate(
    repo: Path,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    decisions_path: Optional[Path] = None,
    max_workers: int = 0,
    timeout_sec: int = 60,
    dry_run: bool = False,
    ctx: object = None,
    tier: str = TIER_PR,
    coverage_enabled: bool = False,
    coverage_out: Optional[Path] = None,
    coverage_config: Optional[Path] = None,
) -> GateReport:
    repo = Path(repo).resolve()
    target_desc = f"{base}...{head}" if base and head else (", ".join(paths) if paths else str(repo))
    report = GateReport(
        gate="Test Impact",
        target=target_desc,
        _finding_prefix="TI",
    )

    waivers = _ctx_load_waivers(repo, decisions_path, ctx)

    targets, mode_desc = _resolve_targets(repo, base, head, paths, report, ctx, tier=tier)
    if report.blocked_reasons:
        report.add_check("TI-1", "Impacted Python test selection", "BLOCKED", "; ".join(report.blocked_reasons))
        report.apply_waivers(waivers)
        return report

    if not targets:
        report.add_check(
            "TI-1",
            "Impacted Python test selection",
            "SKIP",
            f"No impacted Python test suites for changed paths ({mode_desc})",
        )
        report.apply_waivers(waivers)
        return report

    preview_list = ", ".join(targets)
    if dry_run:
        report.add_check(
            "TI-1",
            "Impacted Python test selection",
            "PASS",
            f"Dry run ({mode_desc}): {len(targets)} suite(s) planned: {preview_list}",
        )
        report.add_check(
            "TI-2",
            "Parallel impacted test execution",
            "SKIP",
            "Dry run requested (--dry-run); suites not executed",
        )
        report.apply_waivers(waivers)
        return report

    workers = (
        min(max_workers, len(targets))
        if max_workers and max_workers > 0
        else min(len(targets), _default_workers())
    )

    existing_guard = os.environ.get(_RECURSION_GUARD_ENV, "")
    guard_items = (
        [os.path.normcase(os.path.normpath(x.strip())) for x in existing_guard.split(os.pathsep) if x.strip()]
        if existing_guard
        else []
    )
    guard_items.extend(_norm_target_key(repo / t) for t in targets)
    active_targets_env = os.pathsep.join(sorted(set(guard_items)))

    t_wall0 = time.perf_counter()
    results, cov_summary = _run_targets_with_optional_coverage(
        repo,
        targets,
        workers,
        timeout_sec,
        active_targets_env,
        coverage_enabled=coverage_enabled,
        coverage_out=coverage_out,
        coverage_config=coverage_config,
    )
    wall_ms = int((time.perf_counter() - t_wall0) * 1000)

    report.add_check(
        "TI-1",
        "Impacted Python test selection",
        "PASS",
        f"Selected {len(targets)} suite(s) via {mode_desc} (workers={workers}): {preview_list}",
    )

    failed = 0
    for res in results:
        retry_note = f", re-run alone after a {timeout_sec}s timeout" if res.retried else ""
        report.notes.append(f"{res.status}: `{res.target}` ({res.duration_ms}ms{retry_note})")
        if res.status != "PASS":
            failed += 1
            report.add_finding(
                "TI-2",
                "HIGH",
                res.target,
                f"Impacted test suite `{res.target}` {res.status} (exit={res.returncode}, {res.duration_ms}ms) "
                f"via `{res.command}`: {res.tail}",
                f"Re-run `{res.command}` locally, fix the failing assertion/error, and re-verify.",
            )

    passed = len(results) - failed
    evidence = f"{passed}/{len(results)} passed in {wall_ms}ms wall time (workers={workers})"
    recovered = [res.target for res in results if res.retried and res.status == "PASS"]
    if recovered:
        evidence += f"; {len(recovered)} passed only after exceeding the {timeout_sec}s limit: {', '.join(recovered)}"
    report.add_check(
        "TI-2",
        "Parallel impacted test execution",
        "PASS" if failed == 0 else "FAIL",
        evidence,
    )
    if cov_summary is not None:
        _record_coverage_check(report, cov_summary, coverage_out)

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic Diff-Scoped Test Impact Gate (TI-1..TI-3)")
    parser.add_argument("--repo", default=Path("."), type=Path, help="Repository root path")
    parser.add_argument("--base", default=None, help="Base git revision for diff scan")
    parser.add_argument("--head", default=None, help="Head git revision for diff scan")
    parser.add_argument("--paths", nargs="*", default=None, help="Explicit file/directory paths to scan")
    parser.add_argument("--decisions", default=None, type=Path, help="Optional path to docs/decisions.md")
    parser.add_argument("--max-workers", type=int, default=0, help="Max parallel worker threads (0 = auto)")
    parser.add_argument("--timeout", type=int, default=60, help="Per-suite timeout in seconds (default: 60)")
    parser.add_argument("--dry-run", action="store_true", help="Report planned impacted suites without executing")
    parser.add_argument("--tier", choices=VALID_TIERS, default=TIER_PR, help="Test routing tier (default: pr)")
    parser.add_argument("--coverage", action="store_true", help="Collect report-only coverage.py metrics (Nightly)")
    parser.add_argument("--coverage-out", default=None, type=Path, help="Directory to write report-only coverage files")
    parser.add_argument("--coverage-config", default=None, type=Path, help="Optional path to .coveragerc")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)

    report = run_test_impact_gate(
        repo=args.repo.resolve(),
        base=args.base,
        head=args.head,
        paths=args.paths,
        decisions_path=args.decisions,
        max_workers=args.max_workers,
        timeout_sec=args.timeout,
        dry_run=args.dry_run,
        tier=args.tier,
        coverage_enabled=args.coverage,
        coverage_out=args.coverage_out.resolve() if args.coverage_out else None,
        coverage_config=args.coverage_config.resolve() if args.coverage_config else None,
    )
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(report.to_markdown())
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
