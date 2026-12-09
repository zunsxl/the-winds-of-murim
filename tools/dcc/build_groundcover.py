#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-006 Valley Meadow Grass, Clearing Turf, Wildflowers, Reeds & Shrubs (v0.1.1).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, ArtSource/ART_README.md §3.1):
  - SM_Groundcover_Grass_01.fbx:        <= 360 tris, H 0.65 m, R <= 0.85 m, no collision (BL tall meadow grass)
  - SM_Groundcover_ClearingTurf_01.fbx: <= 260 tris, H 0.24 m, R <= 0.90 m, no collision (BR calmer clearing turf)
  - SM_Groundcover_Wildflower_01.fbx:   <= 340 tris, H 0.48 m, R <= 0.75 m, no collision (T_Wildflower_Atlas 2x2)
  - SM_Groundcover_Reed_01.fbx:         <= 460 tris, H 1.50 m, R <= 0.90 m, no collision (TL dry-bank reeds)
  - SM_Groundcover_Shrub_01.fbx:        <= 900 tris, H 1.20 m, R <= 1.40 m, no collision (TR understory shrub ONLY)

All 5 meshes enforce strict upward hemispherical normals (LINT-ART-09: mean_nz > 0.55, 0% < 0.0),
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
# Tightly fitted to each quadrant's occupied botanical artwork bounds (no empty top margin squashing!)
UV_REED = ((0.014, 0.486), (0.512, 0.905))           # TL: Dry-Bank Shoreline Reeds & Buff-Gold Plumes
UV_SHRUB = ((0.514, 0.986), (0.512, 0.840))          # TR: Mountain Woodland Understory Shrub
UV_GRASS = ((0.014, 0.486), (0.012, 0.320))          # BL: Tall Wind-Swept Fringe Meadow Grass
UV_CLEARING_TURF = ((0.514, 0.985), (0.012, 0.178))  # BR: Calmer Lower-Cropped Clearing Turf & Clover

# ArtSource/ART_README.md §3.1 T_Wildflower_Atlas_D.png (2x2 quadrants)
WILDFLOWER_UVS = [
    ((0.01, 0.49), (0.51, 0.99)),  # TL: Warm-Cream Wild Daisies & Anemones
    ((0.51, 0.99), (0.51, 0.99)),  # TR: Pale Buttercup-Gold Mountain Florets
    ((0.01, 0.49), (0.01, 0.49)),  # BL: Soft Lavender-Lilac Mountain Asters
    ((0.51, 0.99), (0.01, 0.49)),  # BR: Delicate Blush-White & Cream Meadow Sprigs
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
    subdiv_v: int = 2


def _add_radial_tuft_cards(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    rng: random.Random,
    height_m: float,
    clusters: Sequence[Tuple[float, float, float, int]],
    style: _RadialTuftStyle,
) -> None:
    """Spawn radially fanned upright groundcover cards across organic sub-tufts."""
    card_idx = 0
    for idx, (cx, cy, h_mult, n_cards) in enumerate(clusters):
        for ci in range(n_cards):
            ang = (ci * 2.0 * math.pi / float(n_cards)) + idx * style.phase_step + rng.uniform(-style.ang_jitter, style.ang_jitter)
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tilt = rng.uniform(*style.tilt_range)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

            c_h = height_m * h_mult * (1.0 if (idx == 0 and ci == 0) else rng.uniform(*style.h_var_range))
            c_w = rng.uniform(*style.w_range)
            base = Vector((
                cx + rng.uniform(-style.pos_jitter, style.pos_jitter),
                cy + rng.uniform(-style.pos_jitter, style.pos_jitter),
                0.0,
            ))
            center = base + up_dir * (c_h * 0.50)

            uv_bounds = style.uv_choices[card_idx % len(style.uv_choices)]
            card_idx += 1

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
                subdiv_v=style.subdiv_v,
                ensure_upward_normal=True,
                desired_normal=Vector((out_dir.x * style.normal_xy, out_dir.y * style.normal_xy, style.normal_z)).normalized(),
            )


def build_tufted_grass(output_path: Path, seed: int) -> None:
    """Tall sweeping wind-rippled fringe meadow grass tuft (H=0.65 m, R<=0.85 m, <=360 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.65
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 28 cards * 8 tris = 224 tris (<= 360); lush sweeping wind-rippled wild meadow grass cluster
    tuft_specs = [
        ( 0.00,  0.00, 1.00, 8),
        ( 0.22,  0.14, 0.88, 5),
        (-0.20,  0.18, 0.82, 5),
        (-0.14, -0.22, 0.92, 5),
        ( 0.16, -0.18, 0.78, 5),
    ]
    grass_style = _RadialTuftStyle(
        phase_step=0.68,
        ang_jitter=0.25,
        tilt_range=(0.10, 0.34),
        h_var_range=(0.72, 1.00),
        w_range=(0.48, 0.68),
        pos_jitter=0.06,
        bend_range=(0.042, 0.085),
        uv_choices=(UV_GRASS,),
        normal_xy=0.34,
        normal_z=0.94,
    )
    _add_radial_tuft_cards(bm, uv_layer, tag_layer, rng, height_m, tuft_specs, grass_style)
    _finalize_groundcover(bm, "SM_Groundcover_Grass_01", output_path, height_m, max_radius_m, 360, normal_up_bias=0.86)


def build_clearing_turf(output_path: Path, seed: int) -> None:
    """Calmer lower-cropped clearing meadow grass & clover cluster (H=0.24 m, R<=0.90 m, <=260 tris, EC-20)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.24
    max_radius_m = 0.90

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Lush low-cropped pasture-clover carpet (30 cards * 8 tris = 240 tris <= 260)
    # Tilted organically (22-50 deg) and tightly UV-fitted to BR [0.012..0.178] so -35/-55 deg views
    # read as continuous soft meadow turf — ZERO sparse flat X-sticks!
    tuft_specs = [
        ( 0.00,  0.00, 1.00, 8),
        ( 0.24,  0.15, 0.92, 6),
        (-0.22,  0.17, 0.88, 6),
        (-0.16, -0.22, 0.94, 5),
        ( 0.20, -0.19, 0.86, 5),
    ]
    turf_style = _RadialTuftStyle(
        phase_step=0.62,
        ang_jitter=0.24,
        tilt_range=(0.38, 0.86),
        h_var_range=(0.76, 1.00),
        w_range=(0.52, 0.72),
        pos_jitter=0.06,
        bend_range=(0.032, 0.058),
        uv_choices=(UV_CLEARING_TURF,),
        normal_xy=0.22,
        normal_z=0.98,
    )
    _add_radial_tuft_cards(bm, uv_layer, tag_layer, rng, height_m, tuft_specs, turf_style)
    _finalize_groundcover(bm, "SM_Groundcover_ClearingTurf_01", output_path, height_m, max_radius_m, 260, normal_up_bias=0.90)


def build_wildflower_patch(output_path: Path, seed: int) -> None:
    """Seasonal mountain wildflower patch cluster (H=0.48 m, R<=0.75 m, <=340 tris, T_Wildflower_Atlas_D 2x2)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.48
    max_radius_m = 0.75

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 24 cards * 8 tris = 192 tris (<= 340); delicate varied clumps mixing cream, pale-gold, lilac & blush blooms
    clusters = [
        ( 0.00,  0.00, 1.00, 6),
        ( 0.20,  0.14, 0.86, 5),
        (-0.18,  0.16, 0.92, 5),
        (-0.15, -0.20, 0.80, 4),
        ( 0.16, -0.17, 0.84, 4),
    ]
    wf_style = _RadialTuftStyle(
        phase_step=0.83,
        ang_jitter=0.30,
        tilt_range=(0.14, 0.38),
        h_var_range=(0.70, 1.00),
        w_range=(0.40, 0.56),
        pos_jitter=0.06,
        bend_range=(0.025, 0.055),
        uv_choices=WILDFLOWER_UVS,
        normal_xy=0.32,
        normal_z=0.95,
    )
    _add_radial_tuft_cards(bm, uv_layer, tag_layer, rng, height_m, clusters, wf_style)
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

    # 26 cards * 8 tris = 208 tris (<= 460)
    sheaves = [
        ( 0.00,  0.00, 1.00, 8),
        ( 0.22, -0.14, 0.90, 6),
        (-0.20,  0.16, 0.84, 6),
        ( 0.14,  0.24, 0.78, 6),
    ]
    reed_style = _RadialTuftStyle(
        phase_step=0.85,
        ang_jitter=0.24,
        tilt_range=(0.06, 0.24),
        h_var_range=(0.74, 0.98),
        w_range=(0.46, 0.68),
        pos_jitter=0.08,
        bend_range=(0.032, 0.070),
        uv_choices=(UV_REED,),
        normal_xy=0.28,
        normal_z=0.96,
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

    # 0. Central crown woody sprays closing -55 deg top-down center cleanly
    for i in range(5):
        ang = i * (math.pi / 5.0) + rng.uniform(-0.18, 0.18)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.06, 0.20)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
        c_h = height_m * rng.uniform(0.86, 1.00)
        c_w = rng.uniform(0.96, 1.28)
        center = Vector((rng.uniform(-0.07, 0.07), rng.uniform(-0.07, 0.07), 0.0)) + up_dir * (c_h * 0.50)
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

    # 1. Core upright woody shrub sprays (12 cards rooted near center)
    for i in range(12):
        ang = (i * 2.0 * math.pi / 12.0) + rng.uniform(-0.26, 0.26)
        ring_r = (0.04 if i < 3 else rng.uniform(0.10, 0.34)) * max_radius_m
        bx, by = math.cos(ang) * ring_r, math.sin(ang) * ring_r
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.16, 0.38)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

        asym = 1.0 + 0.14 * math.cos(ang - 0.7)
        c_h = height_m * (1.0 if i == 0 else rng.uniform(0.74, 0.96) * asym)
        c_w = rng.uniform(0.92, 1.28)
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

    # 2. Outer grounded skirt of arching woody shoots (14 cards rooted at z=0.0)
    for i in range(14):
        ang = (i * 2.0 * math.pi / 14.0) + 0.22 + rng.uniform(-0.22, 0.22)
        ring_r = rng.uniform(0.20, 0.46) * max_radius_m
        bx, by = math.cos(ang) * ring_r, math.sin(ang) * ring_r
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.42, 0.72)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

        c_h = height_m * rng.uniform(0.54, 0.80)
        c_w = rng.uniform(0.84, 1.18)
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
    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.96, radius_target=0.95)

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
    print(f"[ART-006] {name}: {tri_count} tris (H={height_m}m, R<={max_radius_m}m)")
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
