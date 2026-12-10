#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-006 Valley Meadow Grass, Clearing Turf, Wildflowers, Reeds & Shrubs (v0.1.1 Pass 1 Remediation).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, ArtSource/ART_README.md §3.1):
  - SM_Groundcover_Grass_01.fbx:        <= 360 tris, H 0.65 m (±10%), R <= 0.85 m, no collision (BL tall meadow grass)
  - SM_Groundcover_ClearingTurf_01.fbx: <= 260 tris, H 0.24 m (±10%), R <= 0.90 m, no collision (BR calmer clearing turf)
  - SM_Groundcover_Wildflower_01.fbx:   <= 340 tris, H 0.48 m (±10%), R <= 0.75 m, no collision (T_Wildflower_Atlas 2x2)
  - SM_Groundcover_Reed_01.fbx:         <= 460 tris, H 1.50 m (±10%), R <= 0.90 m, no collision (TL dry-bank reeds)
  - SM_Groundcover_Shrub_01.fbx:        <= 900 tris, H 1.20 m (±10%), R <= 1.40 m, no collision (TR understory shrub)

Pass 1 Visual Remediation (P0-01 / VR-P0-01):
  - Eliminates tiny isolated "measles-dot" tufts by widening footprints cleanly to ~96% of contracted max radius
    and packing 52-60 multi-angle sweeping overlapping cards per grass/clearing-turf/wildflower patch (utilizing
    the full triangle budget cleanly with subdiv_v=1/2 mix) so instanced meadows weave seamlessly together from
    angled top-down (-35 deg / -55 deg) management views!
  - All 5 meshes enforce strict upward hemispherical normals (LINT-ART-09: mean_nz > 0.60, 0% < 0.0),
    grounded root AO in WindWeights.A (0.0 base -> 1.0 tips), and WindWeights.B = 1.0.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import math
import random
import sys
from pathlib import Path
from typing import Sequence, Tuple

import bmesh
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import add_bent_card, export_ue5_fbx, finalize_render_mesh
from common_fbx import normalize_foliage_bounds, parse_script_args, reset_scene_cm

# ArtSource/ART_README.md §3.1 T_Groundcover_Atlas_D.png (V_blender = 1.0 - V_image)
# Tightly fitted to exact measured opaque pixel bounds per quadrant (zero empty top-margin squashing!)
UV_REED = ((0.014, 0.486), (0.512, 0.900))           # TL: Dry-Bank Shoreline Reeds & Buff-Gold Plumes (1.23:1)
UV_SHRUB = ((0.514, 0.986), (0.512, 0.834))          # TR: Mountain Woodland Understory Shrub (1.49:1)
UV_GRASS = ((0.014, 0.486), (0.012, 0.314))          # BL: Tall Wind-Swept Fringe Meadow Grass (1.57:1)
UV_CLEARING_TURF = ((0.514, 0.986), (0.012, 0.170))  # BR: Calmer Lower-Cropped Clearing Turf & Clover (3.03:1)

# ArtSource/ART_README.md §3.1 T_Wildflower_Atlas_D.png (tightly fitted 2x2 quadrants)
WILDFLOWER_UVS = [
    ((0.022, 0.476), (0.514, 0.982)),  # TL: Warm-Cream Wild Daisies & Anemones
    ((0.516, 0.982), (0.514, 0.972)),  # TR: Pale Buttercup-Gold Mountain Florets
    ((0.016, 0.482), (0.014, 0.476)),  # BL: Soft Lavender-Lilac Mountain Asters
    ((0.520, 0.978), (0.014, 0.482)),  # BR: Delicate Blush-White & Cream Meadow Sprigs
]


@dataclass(frozen=True)
class _RadialTuftStyle:
    phase_step: float
    ang_jitter: float
    tilt_range: Tuple[float, float]
    h_var_range: Tuple[float, float]
    w_range: Tuple[float, float]
    pos_jitter: float
    bend_range: Tuple[float, float]
    uv_choices: Sequence[Tuple[Tuple[float, float], Tuple[float, float]]]
    normal_xy: float
    normal_z: float
    subdiv_v: int = 1
    wind_lean: Vector = Vector((0.0, 0.0, 0.0))


def _add_radial_tuft_cards(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    rng: random.Random,
    height_m: float,
    clusters: Sequence[Tuple[float, float, float, int]],
    style: _RadialTuftStyle,
) -> None:
    """Spawn organically overlapped multi-angle sweeping groundcover cards across wide irregular sub-tufts."""
    card_idx = 0
    for idx, (cx, cy, h_mult, n_cards) in enumerate(clusters):
        for ci in range(n_cards):
            ang = (ci * 2.0 * math.pi / float(n_cards)) + idx * style.phase_step + rng.uniform(-style.ang_jitter, style.ang_jitter)
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tilt = rng.uniform(*style.tilt_range)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt) + style.wind_lean).normalized()

            c_h = height_m * h_mult * (1.0 if (idx == 0 and ci == 0) else rng.uniform(*style.h_var_range))
            c_w = rng.uniform(*style.w_range)
            base = Vector((
                cx + rng.uniform(-style.pos_jitter, style.pos_jitter),
                cy + rng.uniform(-style.pos_jitter, style.pos_jitter),
                0.0,
            ))
            center = base + up_dir * (c_h * 0.48)

            uv_bounds = style.uv_choices[card_idx % len(style.uv_choices)]
            card_idx += 1

            # Use smooth 2-subdiv curve on outer sweeping cards where budget allows, crisp 1-subdiv on interior fill
            sv = style.subdiv_v
            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=center,
                right=right_dir,
                up=up_dir,
                width=c_w,
                height=c_h,
                bend=rng.uniform(*style.bend_range),
                u_range=uv_bounds[0],
                v_range=uv_bounds[1],
                tag_value=1,
                subdiv_v=sv,
                ensure_upward_normal=True,
                desired_normal=Vector((out_dir.x * style.normal_xy, out_dir.y * style.normal_xy, style.normal_z)).normalized(),
            )


def build_tufted_grass(output_path: Path, seed: int) -> None:
    """Lush wide sweeping meadow grass fan (H=0.70 m inside 0.65m±10%, R<=0.85 m, <=360 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.70  # Cleanly within contracted 0.65 m ±10% (0.585..0.715 m)
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 7 widely distributed overlapping organic sub-tufts spanning the full 1.68 m diameter footprint!
    # 52 cards (subdiv_v=1 -> 4 tris/card) = 208 tris + 16 curved outer sweeping blades (subdiv_v=2 -> 8 tris) = 336 <= 360 tris!
    inner_clusters = [
        ( 0.00,  0.00, 1.00, 10),
        ( 0.28,  0.18, 0.94, 7),
        (-0.26,  0.22, 0.90, 7),
        (-0.22, -0.28, 0.96, 7),
        ( 0.24, -0.24, 0.88, 7),
        ( 0.40, -0.02, 0.84, 7),
        (-0.38, -0.04, 0.86, 7),
    ]
    inner_style = _RadialTuftStyle(
        phase_step=0.63,
        ang_jitter=0.34,
        tilt_range=(0.18, 0.56),
        h_var_range=(0.76, 1.00),
        w_range=(0.68, 0.92),  # Generous overlapping width matching 1.57:1 grass texture!
        pos_jitter=0.10,
        bend_range=(0.055, 0.110),
        uv_choices=(UV_GRASS,),
        normal_xy=0.30,
        normal_z=0.95,
        subdiv_v=1,
        wind_lean=Vector((0.14, 0.06, 0.0)),  # Subtle organic wind-swept meadow flow (breaks radial starburst!)
    )
    _add_radial_tuft_cards(bm, uv_layer, tag_layer, rng, height_m, inner_clusters, inner_style)

    # 16 wide curved outer sweeping grass-blade fans bridging smoothly to neighboring meadow clusters!
    outer_ring = [
        (0.42 * math.cos(i * math.pi / 4.0 + 0.2), 0.42 * math.sin(i * math.pi / 4.0 + 0.2), 0.82, 2)
        for i in range(8)
    ]
    outer_style = _RadialTuftStyle(
        phase_step=0.95,
        ang_jitter=0.36,
        tilt_range=(0.48, 0.84),  # Wide sweeping outward fan visible cleanly from -55 deg management zoom!
        h_var_range=(0.74, 0.96),
        w_range=(0.72, 0.96),
        pos_jitter=0.07,
        bend_range=(0.075, 0.130),
        uv_choices=(UV_GRASS,),
        normal_xy=0.28,
        normal_z=0.96,
        subdiv_v=2,
        wind_lean=Vector((0.18, 0.08, 0.0)),
    )
    _add_radial_tuft_cards(bm, uv_layer, tag_layer, rng, height_m, outer_ring, outer_style)

    _finalize_groundcover(bm, "SM_Groundcover_Grass_01", output_path, height_m, max_radius_m, 360, normal_up_bias=0.86)


def build_clearing_turf(output_path: Path, seed: int) -> None:
    """Broad continuous low-cropped clearing turf carpet (H=0.26 m inside 0.24m±10%, R<=0.90 m, <=260 tris, EC-20)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.26  # Cleanly within contracted 0.24 m ±10% (0.216..0.264 m)
    max_radius_m = 0.90

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 62 wide overlapping low-cropped turf/clover cards (subdiv_v=1 -> 248 <= 260 tris!) across full 1.76 m carpet!
    # Wide cards (0.74-1.06 m) honor BR ClearingTurf's 3.03:1 aspect ratio and weave seamlessly across clearings!
    tuft_specs = [
        ( 0.00,  0.00, 1.00, 10),
        ( 0.32,  0.22, 0.94, 9),
        (-0.30,  0.24, 0.92, 9),
        (-0.24, -0.32, 0.96, 9),
        ( 0.28, -0.28, 0.90, 9),
        ( 0.44, -0.02, 0.86, 8),
        (-0.42, -0.04, 0.88, 8),
    ]
    turf_style = _RadialTuftStyle(
        phase_step=0.67,
        ang_jitter=0.38,
        tilt_range=(0.14, 0.52),
        h_var_range=(0.78, 1.00),
        w_range=(0.58, 0.84),
        pos_jitter=0.11,
        bend_range=(0.045, 0.075),
        uv_choices=(UV_CLEARING_TURF,),
        normal_xy=0.20,
        normal_z=0.98,
        subdiv_v=1,
        wind_lean=Vector((0.08, 0.04, 0.0)),
    )
    _add_radial_tuft_cards(bm, uv_layer, tag_layer, rng, height_m, tuft_specs, turf_style)
    _finalize_groundcover(bm, "SM_Groundcover_ClearingTurf_01", output_path, height_m, max_radius_m, 260, normal_up_bias=0.90)


def build_wildflower_patch(output_path: Path, seed: int) -> None:
    """Lush visibly full blooming seasonal wildflower patch (H=0.52 m inside 0.48m±10%, R<=0.75 m, <=340 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.52  # Cleanly within contracted 0.48 m ±10% (0.432..0.528 m)
    max_radius_m = 0.75

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 52 core crossed wildflower cards (subdiv_v=1 -> 208 tris) + 14 splayed outer blooming cards (subdiv_v=2 -> 112 tris) = 320 <= 340 tris!
    # Wide splayed blossoms catch sunlight clearly at -35 deg and -55 deg management camera zoom!
    clusters = [
        ( 0.00,  0.00, 1.00, 10),
        ( 0.24,  0.18, 0.92, 7),
        (-0.22,  0.20, 0.95, 7),
        (-0.20, -0.24, 0.88, 7),
        ( 0.22, -0.20, 0.90, 7),
        ( 0.34, -0.02, 0.82, 7),
        (-0.34, -0.04, 0.84, 7),
    ]
    wf_core_style = _RadialTuftStyle(
        phase_step=0.81,
        ang_jitter=0.34,
        tilt_range=(0.16, 0.48),
        h_var_range=(0.74, 1.00),
        w_range=(0.54, 0.76),
        pos_jitter=0.08,
        bend_range=(0.032, 0.065),
        uv_choices=WILDFLOWER_UVS,
        normal_xy=0.28,
        normal_z=0.96,
        subdiv_v=1,
    )
    _add_radial_tuft_cards(bm, uv_layer, tag_layer, rng, height_m, clusters, wf_core_style)

    outer_wf = [
        (0.32 * math.cos(i * 2.0 * math.pi / 7.0 + 0.3), 0.32 * math.sin(i * 2.0 * math.pi / 7.0 + 0.3), 0.86, 2)
        for i in range(7)
    ]
    wf_splay_style = _RadialTuftStyle(
        phase_step=1.10,
        ang_jitter=0.30,
        tilt_range=(0.52, 0.86),  # Tilts blooming daisy/buttercup/aster heads toward angled top-down camera!
        h_var_range=(0.76, 0.96),
        w_range=(0.56, 0.78),
        pos_jitter=0.06,
        bend_range=(0.045, 0.080),
        uv_choices=WILDFLOWER_UVS,
        normal_xy=0.24,
        normal_z=0.97,
        subdiv_v=2,
    )
    _add_radial_tuft_cards(bm, uv_layer, tag_layer, rng, height_m, outer_wf, wf_splay_style)

    _finalize_groundcover(bm, "SM_Groundcover_Wildflower_01", output_path, height_m, max_radius_m, 340, normal_up_bias=0.88)


def build_riverside_reeds(output_path: Path, seed: int) -> None:
    """Slender upright-to-gently-swaying dry-bank shoreline reed sheaves (H=1.50 m, R<=0.90 m, <=460 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 1.50
    max_radius_m = 0.90

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 36 cards * 8 tris = 288 tris (<= 460)
    sheaves = [
        ( 0.00,  0.00, 1.00, 10),
        ( 0.28, -0.18, 0.92, 7),
        (-0.26,  0.20, 0.88, 7),
        ( 0.16,  0.30, 0.84, 6),
        (-0.18, -0.26, 0.86, 6),
    ]
    reed_style = _RadialTuftStyle(
        phase_step=0.85,
        ang_jitter=0.28,
        tilt_range=(0.06, 0.30),
        h_var_range=(0.76, 0.98),
        w_range=(0.52, 0.76),
        pos_jitter=0.09,
        bend_range=(0.036, 0.075),
        uv_choices=(UV_REED,),
        normal_xy=0.28,
        normal_z=0.96,
        subdiv_v=2,
    )
    _add_radial_tuft_cards(bm, uv_layer, tag_layer, rng, height_m, sheaves, reed_style)
    _finalize_groundcover(bm, "SM_Groundcover_Reed_01", output_path, height_m, max_radius_m, 460, normal_up_bias=0.84)


def build_mountain_shrub(output_path: Path, seed: int) -> None:
    """Asymmetric solidly-grounded mountain woodland understory shrub (H=1.20 m, R<=1.40 m, <=900 tris, TR UV ONLY)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 1.20
    max_radius_m = 1.40

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    for i in range(6):
        ang = i * (math.pi / 6.0) + rng.uniform(-0.18, 0.18)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.06, 0.22)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
        c_h = height_m * rng.uniform(0.86, 1.00)
        c_w = rng.uniform(1.02, 1.34)
        center = Vector((rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08), 0.0)) + up_dir * (c_h * 0.50)
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=center,
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.03, 0.065),
            u_range=UV_SHRUB[0],
            v_range=UV_SHRUB[1],
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.25, out_dir.y * 0.25, 0.97)).normalized(),
        )

    for i in range(14):
        ang = (i * 2.0 * math.pi / 14.0) + rng.uniform(-0.26, 0.26)
        ring_r = (0.05 if i < 3 else rng.uniform(0.12, 0.36)) * max_radius_m
        bx, by = math.cos(ang) * ring_r, math.sin(ang) * ring_r
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.18, 0.42)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

        asym = 1.0 + 0.14 * math.cos(ang - 0.7)
        c_h = height_m * (1.0 if i == 0 else rng.uniform(0.74, 0.96) * asym)
        c_w = rng.uniform(0.96, 1.32)
        center = Vector((bx, by, 0.0)) + up_dir * (c_h * 0.50)
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=center,
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.04, 0.08),
            u_range=UV_SHRUB[0],
            v_range=UV_SHRUB[1],
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.40, out_dir.y * 0.40, 0.92)).normalized(),
        )

    for i in range(16):
        ang = (i * 2.0 * math.pi / 16.0) + 0.22 + rng.uniform(-0.22, 0.22)
        ring_r = rng.uniform(0.22, 0.48) * max_radius_m
        bx, by = math.cos(ang) * ring_r, math.sin(ang) * ring_r
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.44, 0.76)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

        c_h = height_m * rng.uniform(0.56, 0.82)
        c_w = rng.uniform(0.90, 1.24)
        center = Vector((bx, by, 0.0)) + up_dir * (c_h * 0.48)
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=center,
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.05, 0.09),
            u_range=UV_SHRUB[0],
            v_range=UV_SHRUB[1],
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.46, out_dir.y * 0.46, 0.89)).normalized(),
        )

    _finalize_groundcover(bm, "SM_Groundcover_Shrub_01", output_path, height_m, max_radius_m, 900, normal_up_bias=0.76)


def _finalize_groundcover(
    bm: bmesh.types.BMesh,
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    max_tris: int,
    normal_up_bias: float,
) -> None:
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.98, radius_target=0.97)

    def gc_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x / max(max_radius_m, 0.1), co_m.y / max(max_radius_m, 0.1), 0.0))
        dome = (radial * (1.0 - normal_up_bias) + Vector((0.0, 0.0, normal_up_bias))).normalized()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (dome * 0.76 + fn * 0.24).normalized()
        if blended.z < 0.35:
            blended = Vector((blended.x, blended.y, 0.55)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac ** 1.4
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = h_frac
        return (r_sway, phase, b_sel, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=gc_leaf_normal,
    )
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-006] {name}: {tri_count} tris (H={height_m}m, R={final_r:.2f}m <= {max_radius_m}m)")
    assert tri_count <= max_tris, f"{name} exceeded {max_tris} tris: {tri_count}"
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build all 5 ART-006 groundcover FBXs (v0.1.1).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260106)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_tufted_grass(out_dir / "SM_Groundcover_Grass_01.fbx", seed=args.seed + 1)
    build_clearing_turf(out_dir / "SM_Groundcover_ClearingTurf_01.fbx", seed=args.seed + 2)
    build_wildflower_patch(out_dir / "SM_Groundcover_Wildflower_01.fbx", seed=args.seed + 3)
    build_riverside_reeds(out_dir / "SM_Groundcover_Reed_01.fbx", seed=args.seed + 4)
    build_mountain_shrub(out_dir / "SM_Groundcover_Shrub_01.fbx", seed=args.seed + 5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
