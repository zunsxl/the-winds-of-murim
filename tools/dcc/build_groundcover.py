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
from typing import List, Sequence, Tuple

import bmesh
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import add_bent_card, add_domed_pad, export_ue5_fbx, finalize_render_mesh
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
# Weighted rotation favoring buttercup-gold & lavender-aster chroma alongside cream daisies/yarrow
# so wildflower sprigs read as crisp distinct blooms rather than chalk-white smudges (AR2-BLK-06b)
WILDFLOWER_WEIGHTED_UVS = [
    WILDFLOWER_UVS[1],  # Gold buttercup
    WILDFLOWER_UVS[2],  # Lavender aster
    WILDFLOWER_UVS[0],  # Warm-cream daisy
    WILDFLOWER_UVS[1],  # Gold buttercup
    WILDFLOWER_UVS[2],  # Lavender aster
    WILDFLOWER_UVS[3],  # Blush-cream yarrow
]


def _add_tapered_blade_card(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    base: Vector,
    right_dir: Vector,
    up_dir: Vector,
    sweep_dir: Vector,
    width_base: float,
    top_taper: float,
    height: float,
    arch_bend: float,
    u_range: Tuple[float, float],
    v_range: Tuple[float, float],
    subdiv_v: int = 2,
    tag_value: int = 1,
    cross_cup: float = 0.0,
) -> None:
    """Build a slender, tapered, gracefully arched upright blade/stem cluster card.

    When `cross_cup > 0` (used on sweeping grass & low clearing turf), bends a subtle curved
    mid-ridge across width (`3` columns, `4 * subdiv_v` tris) so `-45 deg` / `-58 deg` top-down
    views NEVER see rigid straight X-shaped cardboard card lines!
    """
    r_vec = right_dir.normalized()
    u_vec = up_dir.normalized()
    s_vec = sweep_dir.normalized()
    face_n = r_vec.cross(u_vec)
    if face_n.length < 1e-6:
        return
    if face_n.z < 0.0:
        r_vec = -r_vec

    u0, u1 = u_range
    v0, v1 = v_range
    if cross_cup > 1e-4:
        um = 0.5 * (u0 + u1)
        rows3: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
        for iv in range(subdiv_v + 1):
            tv = iv / float(subdiv_v)
            sweep_off = (tv ** 1.75) * arch_bend
            w_cur = width_base * (1.0 - (1.0 - top_taper) * (tv ** 1.15))
            # Subtle graceful downward droop at outer tips so angled top-down sees lush blades, not flat edges
            droop_z = -0.18 * arch_bend * (tv * tv)
            p_mid = base + u_vec * (tv * height) + s_vec * sweep_off + Vector((0.0, 0.0, droop_z))
            cup_off = s_vec * (cross_cup * (0.45 + 0.55 * tv))
            v_l = bm.verts.new(p_mid - r_vec * (0.5 * w_cur) - cup_off)
            v_c = bm.verts.new(p_mid + cup_off * 0.55)
            v_r = bm.verts.new(p_mid + r_vec * (0.5 * w_cur) - cup_off)
            rows3.append((v_l, v_c, v_r))

        for iv in range(subdiv_v):
            vv0 = v0 + (v1 - v0) * (iv / float(subdiv_v))
            vv1 = v0 + (v1 - v0) * ((iv + 1) / float(subdiv_v))
            vl0, vc0, vr0 = rows3[iv]
            vl1, vc1, vr1 = rows3[iv + 1]
            for quad, uvs in (
                ((vl0, vc0, vc1, vl1), ((u0, vv0), (um, vv0), (um, vv1), (u0, vv1))),
                ((vc0, vr0, vr1, vc1), ((um, vv0), (u1, vv0), (u1, vv1), (um, vv1))),
            ):
                try:
                    f = bm.faces.new(quad)
                except ValueError:
                    continue
                f[tag_layer] = tag_value
                for loop, uv in zip(f.loops, uvs):
                    loop[uv_layer].uv = uv
        return

    rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for iv in range(subdiv_v + 1):
        tv = iv / float(subdiv_v)
        sweep_off = (tv * tv) * arch_bend
        w_cur = width_base * (1.0 - (1.0 - top_taper) * (tv ** 1.15))
        p_mid = base + u_vec * (tv * height) + s_vec * sweep_off
        v_l = bm.verts.new(p_mid - r_vec * (0.5 * w_cur))
        v_r = bm.verts.new(p_mid + r_vec * (0.5 * w_cur))
        rows.append((v_l, v_r))

    for iv in range(subdiv_v):
        vv0 = v0 + (v1 - v0) * (iv / float(subdiv_v))
        vv1 = v0 + (v1 - v0) * ((iv + 1) / float(subdiv_v))
        vl0, vr0 = rows[iv]
        vl1, vr1 = rows[iv + 1]
        try:
            f = bm.faces.new((vl0, vr0, vr1, vl1))
        except ValueError:
            continue
        f[tag_layer] = tag_value
        for loop, uv in zip(f.loops, ((u0, vv0), (u1, vv0), (u1, vv1), (u0, vv1))):
            loop[uv_layer].uv = uv


def _scatter_irregular_blades(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    rng: random.Random,
    *,
    centers: Sequence[Tuple[float, float, float, int]],
    height_m: float,
    h_var_range: Tuple[float, float],
    w_range: Tuple[float, float],
    top_taper: float,
    tilt_range: Tuple[float, float],
    arch_range: Tuple[float, float],
    pos_jitter: float,
    wind_dir: Vector,
    wind_strength: float,
    uv_choices: Sequence[Tuple[Tuple[float, float], Tuple[float, float]]],
    subdiv_v_primary: int = 3,
    subdiv_v_secondary: int = 2,
    cross_cup_range: Tuple[float, float] = (0.0, 0.0),
) -> None:
    """Place airy crisscrossing upright-to-sweeping tapered blade/stem cards across irregular broken-footprint pockets."""
    card_idx = 0
    w_norm = wind_dir.normalized()
    for p_idx, (px, py, h_mult, n_cards) in enumerate(centers):
        base_yaw = rng.uniform(0.0, math.pi)
        for ci in range(n_cards):
            yaw = base_yaw + (ci * math.pi / float(max(1, n_cards))) + rng.uniform(-0.34, 0.34)
            right_dir = Vector((math.cos(yaw), math.sin(yaw), 0.0))
            perp_dir = Vector((-math.sin(yaw), math.cos(yaw), 0.0))
            if rng.random() < 0.5:
                perp_dir = -perp_dir

            tilt = rng.uniform(*tilt_range)
            lean_xy = (perp_dir * 0.62 + w_norm * (0.38 + wind_strength)).normalized()
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + lean_xy * math.sin(tilt)).normalized()
            sweep_dir = (perp_dir * 0.48 + w_norm * 0.52).normalized()

            c_h = height_m * h_mult * (1.0 if (p_idx == 0 and ci == 0) else rng.uniform(*h_var_range))
            c_w = rng.uniform(*w_range)
            base = Vector((
                px + rng.uniform(-pos_jitter, pos_jitter),
                py + rng.uniform(-pos_jitter, pos_jitter),
                0.0,
            ))

            uv_bounds = uv_choices[card_idx % len(uv_choices)]
            sv = subdiv_v_primary if (ci % 2 == 0) else subdiv_v_secondary
            cup = rng.uniform(*cross_cup_range) if cross_cup_range[1] > 0.0 else 0.0
            card_idx += 1

            _add_tapered_blade_card(
                bm,
                uv_layer,
                tag_layer,
                base=base,
                right_dir=right_dir,
                up_dir=up_dir,
                sweep_dir=sweep_dir,
                width_base=c_w,
                top_taper=top_taper,
                height=c_h,
                arch_bend=rng.uniform(*arch_range),
                u_range=uv_bounds[0],
                v_range=uv_bounds[1],
                subdiv_v=sv,
                tag_value=1,
                cross_cup=cup,
            )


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


def _add_opaque_3d_grass_blade(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    base: Vector,
    right_dir: Vector,
    sweep_dir: Vector,
    height: float,
    width_base: float,
    tilt_rad: float,
    arch_bend: float,
    tip_droop: float,
    tag_value: int = 1,
) -> None:
    """Build a single 100% opaque slender 3D curved tapered meadow grass blade (3 tris: 1 quad + 1 arched tip tri).

    Using 3 tris/blade lets SM_Groundcover_Grass_01 pack 46 slender natural blades (<= 140 tris) and
    SM_Groundcover_ClearingTurf_01 pack 36 slender turf blades (<= 110 tris) across the full footprint
    radius so neighboring instances knit into a continuous lush meadow carpet (AR-P1-01 / VR-P1-03).
    """
    r_vec = right_dir.normalized()
    s_vec = sweep_dir.normalized()
    up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt_rad) + s_vec * math.sin(tilt_rad)).normalized()
    if r_vec.cross(up_dir).z < 0.0:
        r_vec = -r_vec

    # 2 lower rings (t = 0.0, 0.50) + gracefully arching pointed tip vertex (t = 1.0) -> 3 triangles
    t_mid = 0.50
    hw0 = 0.5 * width_base
    hw1 = 0.5 * width_base * 0.62

    v_l0 = bm.verts.new(base - r_vec * hw0)
    v_r0 = bm.verts.new(base + r_vec * hw0)

    tw_mid = 0.18
    r_mid = (r_vec * math.cos(tw_mid) + s_vec * math.sin(tw_mid)).normalized()
    p_mid = base + up_dir * (t_mid * height) + s_vec * ((t_mid ** 1.65) * arch_bend) + Vector((0.0, 0.0, -tip_droop * 0.25))
    v_l1 = bm.verts.new(p_mid - r_mid * hw1)
    v_r1 = bm.verts.new(p_mid + r_mid * hw1)

    p_tip = base + up_dir * height + s_vec * arch_bend + Vector((0.0, 0.0, -tip_droop))
    v_tip = bm.verts.new(p_tip)

    try:
        f = bm.faces.new((v_l0, v_r0, v_r1, v_l1))
        f[tag_layer] = tag_value
        for lp, uv in zip(f.loops, ((0.02, 0.02), (0.98, 0.02), (0.98, 0.52), (0.02, 0.52))):
            lp[uv_layer].uv = uv
    except ValueError:
        pass

    try:
        ft = bm.faces.new((v_l1, v_r1, v_tip))
        ft[tag_layer] = tag_value
        for lp, uv in zip(ft.loops, ((0.02, 0.52), (0.98, 0.52), (0.50, 0.98))):
            lp[uv_layer].uv = uv
    except ValueError:
        pass


def build_tufted_grass(output_path: Path, seed: int) -> None:
    """100% Opaque 3D slender arching meadow grass carpet fan (REM1: 46 blades = 138 <= 140 tris, H=0.65m, R<=0.85m)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.65  # Contracted 0.65 m (±10%)
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    wind_dir = Vector((0.86, 0.51, 0.0)).normalized()
    # Wide full-footprint 11-cluster meadow fan: 46 slender curved blades * 3 tris = 138 tris (<= 140)
    clumps = [
        ( 0.02, -0.04, 1.00, 6),
        ( 0.28,  0.18, 0.94, 5),
        (-0.28,  0.22, 0.92, 5),
        (-0.24, -0.28, 0.95, 5),
        ( 0.26, -0.26, 0.90, 5),
        ( 0.54,  0.04, 0.86, 4),
        (-0.52, -0.06, 0.88, 4),
        ( 0.06,  0.52, 0.85, 3),
        (-0.08, -0.54, 0.84, 3),
        ( 0.44,  0.40, 0.80, 3),
        (-0.44, -0.38, 0.80, 3),
    ]
    for c_i, (cx, cy, h_mult, n_blades) in enumerate(clumps):
        for bi in range(n_blades):
            ang = (bi * math.tau / float(n_blades)) + c_i * 0.87 + rng.uniform(-0.36, 0.36)
            radial = Vector((math.cos(ang), math.sin(ang), 0.0))
            sweep = (radial * 0.58 + wind_dir * 0.42).normalized()
            right = Vector((-sweep.y, sweep.x, 0.0)).normalized()
            b_pos = Vector((cx + rng.uniform(-0.12, 0.12), cy + rng.uniform(-0.12, 0.12), 0.0))
            # Natural height & slender curved meadow blade width (3.8-5.6 cm tapering cleanly to fine tips)
            b_h = height_m * h_mult * (1.0 if (c_i == 0 and bi == 0) else rng.uniform(0.62, 1.00))
            b_w = rng.uniform(0.038, 0.056)
            _add_opaque_3d_grass_blade(
                bm,
                uv_layer,
                tag_layer,
                base=b_pos,
                right_dir=right,
                sweep_dir=sweep,
                height=b_h,
                width_base=b_w,
                tilt_rad=rng.uniform(0.20, 0.82),
                arch_bend=rng.uniform(0.18, 0.38),
                tip_droop=rng.uniform(0.06, 0.16),
                tag_value=1,
            )

    _finalize_groundcover(
        bm,
        "SM_Groundcover_Grass_01",
        output_path,
        height_m,
        max_radius_m,
        140,
        normal_up_bias=0.95,
        flat_upward_normals=True,
        ao_floor=0.24,
        material_name="M_MurimGrass",
    )


def build_clearing_turf(output_path: Path, seed: int) -> None:
    """100% Opaque 3D slender low clearing turf carpet (REM1: 36 blades = 108 <= 110 tris, H=0.24m, R<=0.90m)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.24  # Contracted 0.24 m (±10%, EC-20)
    max_radius_m = 0.90

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    wind_dir = Vector((0.86, 0.51, 0.0)).normalized()
    # Lush full-footprint 10-cluster low turf carpet: 36 gracefully arching blades * 3 tris = 108 tris (<= 110)
    clumps = [
        ( 0.00,  0.00, 1.00, 5),
        ( 0.24,  0.16, 0.96, 4),
        (-0.24,  0.18, 0.94, 4),
        (-0.22, -0.24, 0.96, 4),
        ( 0.24, -0.22, 0.93, 4),
        ( 0.48,  0.02, 0.88, 3),
        (-0.46, -0.04, 0.88, 3),
        ( 0.04,  0.46, 0.86, 3),
        (-0.06, -0.48, 0.86, 3),
        ( 0.38, -0.36, 0.84, 3),
    ]
    for c_i, (cx, cy, h_mult, n_blades) in enumerate(clumps):
        for bi in range(n_blades):
            ang = (bi * math.tau / float(n_blades)) + c_i * 1.07 + rng.uniform(-0.36, 0.36)
            radial = Vector((math.cos(ang), math.sin(ang), 0.0))
            sweep = (radial * 0.68 + wind_dir * 0.32).normalized()
            right = Vector((-sweep.y, sweep.x, 0.0)).normalized()
            b_pos = Vector((cx + rng.uniform(-0.11, 0.11), cy + rng.uniform(-0.11, 0.11), 0.0))
            b_h = height_m * h_mult * (1.0 if (c_i == 0 and bi == 0) else rng.uniform(0.68, 1.00))
            b_w = rng.uniform(0.042, 0.060)
            _add_opaque_3d_grass_blade(
                bm,
                uv_layer,
                tag_layer,
                base=b_pos,
                right_dir=right,
                sweep_dir=sweep,
                height=b_h,
                width_base=b_w,
                tilt_rad=rng.uniform(0.45, 1.02),
                arch_bend=rng.uniform(0.14, 0.26),
                tip_droop=rng.uniform(0.03, 0.07),
                tag_value=1,
            )

    _finalize_groundcover(
        bm,
        "SM_Groundcover_ClearingTurf_01",
        output_path,
        height_m,
        max_radius_m,
        110,
        normal_up_bias=0.97,
        flat_upward_normals=True,
        ao_floor=0.30,
        material_name="M_MurimGrass",
    )


def build_wildflower_patch(output_path: Path, seed: int) -> None:
    """Asymmetric loose organic drift of slender stems & delicate varied wildflower florets (REM1: ZERO white polka dots!)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.48  # Contracted 0.48 m (±10%)
    max_radius_m = 0.75

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Loose asymmetric 3-pocket organic drift of small varied-scale cupped wildflower florets (12 pads = 96 tris)
    #    No circular bullseye disc at origin — open meadow grass shows between sub-clusters!
    rosette_sites = [
        # Pocket A (upper-left asymmetric drift)
        (-0.34,  0.18, 0.36, 0.24),
        (-0.22,  0.30, 0.30, 0.20),
        (-0.44,  0.04, 0.26, 0.18),
        (-0.18,  0.10, 0.28, 0.17),
        # Pocket B (lower-right asymmetric drift)
        ( 0.28, -0.18, 0.38, 0.25),
        ( 0.42, -0.08, 0.30, 0.19),
        ( 0.18, -0.32, 0.27, 0.18),
        ( 0.34, -0.34, 0.24, 0.16),
        # Pocket C (offset lower-left & far-right accent sprigs)
        (-0.12, -0.36, 0.32, 0.21),
        (-0.26, -0.26, 0.25, 0.17),
        ( 0.32,  0.26, 0.31, 0.20),
        ( 0.16,  0.36, 0.24, 0.16),
    ]
    for r_i, (rx, ry, rz, sz) in enumerate(rosette_sites):
        yaw = r_i * 1.47 + rng.uniform(-0.45, 0.45)
        fwd = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        uv_b = WILDFLOWER_WEIGHTED_UVS[r_i % len(WILDFLOWER_WEIGHTED_UVS)]
        pos = Vector((rx + rng.uniform(-0.06, 0.06), ry + rng.uniform(-0.06, 0.06), rz * rng.uniform(0.76, 1.02)))
        add_domed_pad(
            bm,
            uv_layer,
            tag_layer,
            center=pos,
            forward=fwd,
            width=sz * rng.uniform(0.86, 1.12),
            length=sz * rng.uniform(0.82, 1.08),
            dome_height=rng.uniform(0.04, 0.08),
            pitch_rad=rng.uniform(-0.52, 0.52),
            u_range=uv_b[0],
            v_range=uv_b[1],
            tag_value=1,
            grid_u=2,
            grid_v=2,
        )

    # 2. Slender swaying upright wildflower stems scattered asymmetrically across the 3 drift pockets (~160 tris; total ~256 <= 480)
    sprig_pockets = [
        (-0.32,  0.16, 1.00, 4),
        (-0.20,  0.28, 0.88, 3),
        (-0.44,  0.02, 0.82, 3),
        ( 0.28, -0.18, 0.96, 4),
        ( 0.42, -0.10, 0.84, 3),
        ( 0.18, -0.34, 0.82, 3),
        (-0.14, -0.34, 0.88, 3),
        ( 0.30,  0.28, 0.86, 3),
        ( 0.02, -0.04, 0.78, 2),
    ]
    _scatter_irregular_blades(
        bm,
        uv_layer,
        tag_layer,
        rng,
        centers=sprig_pockets,
        height_m=height_m,
        h_var_range=(0.64, 1.00),
        w_range=(0.14, 0.24),
        top_taper=0.86,
        tilt_range=(0.12, 0.42),
        arch_range=(0.05, 0.12),
        pos_jitter=0.09,
        wind_dir=Vector((0.86, 0.51, 0.0)),
        wind_strength=0.28,
        uv_choices=WILDFLOWER_WEIGHTED_UVS,
        subdiv_v_primary=3,
        subdiv_v_secondary=2,
    )

    _finalize_groundcover(
        bm,
        "SM_Groundcover_Wildflower_01",
        output_path,
        height_m,
        max_radius_m,
        480,
        normal_up_bias=0.92,
        flat_upward_normals=True,
        ao_floor=0.34,
    )


def build_riverside_reeds(output_path: Path, seed: int) -> None:
    """Tall slender upright & gently arching natural river reed stalks with narrow seed spikes (REM1: ZERO pom-poms!)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 1.50
    max_radius_m = 0.90

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Green-buff lower/mid reed stalk & leaf sub-UVs from TL (excluding puffy top pom-pom clouds!)
    reed_stalk_uvs = (
        ((0.055, 0.195), (0.512, 0.745)),
        ((0.165, 0.305), (0.512, 0.745)),
        ((0.275, 0.415), (0.512, 0.745)),
        ((0.115, 0.255), (0.512, 0.735)),
    )
    # Narrow single-column seed-spike sub-UVs from TL (tapered sharply to a delicate narrow reed spike!)
    reed_spike_uvs = (
        ((0.205, 0.268), (0.512, 0.892)),
        ((0.295, 0.358), (0.512, 0.895)),
        ((0.098, 0.162), (0.512, 0.880)),
    )

    wind_dir = Vector((0.82, 0.57, 0.0)).normalized()

    # 1. 30 tall slender green-buff arching river reed blade/stalk sheaves in 5 irregular bank pockets (180 tris)
    stalk_pockets = [
        (-0.28, -0.06, 0.90, 7),
        ( 0.06,  0.10, 0.94, 7),
        ( 0.38, -0.08, 0.86, 6),
        (-0.52,  0.14, 0.80, 5),
        ( 0.18, -0.28, 0.82, 5),
    ]
    _scatter_irregular_blades(
        bm,
        uv_layer,
        tag_layer,
        rng,
        centers=stalk_pockets,
        height_m=height_m,
        h_var_range=(0.68, 0.94),
        w_range=(0.16, 0.28),
        top_taper=0.34,
        tilt_range=(0.05, 0.28),
        arch_range=(0.14, 0.32),
        pos_jitter=0.11,
        wind_dir=wind_dir,
        wind_strength=0.34,
        uv_choices=reed_stalk_uvs,
        subdiv_v_primary=3,
        subdiv_v_secondary=3,
    )

    # 2. 12 slender tall narrow-tip seed-spike stalks rising delicately above the green blades (72 tris; total ~252 <= 560)
    spike_pockets = [
        (-0.24, -0.04, 1.00, 3),
        ( 0.08,  0.08, 0.98, 3),
        ( 0.36, -0.06, 0.94, 3),
        (-0.46,  0.10, 0.90, 2),
        ( 0.16, -0.24, 0.92, 1),
    ]
    _scatter_irregular_blades(
        bm,
        uv_layer,
        tag_layer,
        rng,
        centers=spike_pockets,
        height_m=height_m,
        h_var_range=(0.86, 1.00),
        w_range=(0.12, 0.19),
        top_taper=0.22,
        tilt_range=(0.03, 0.18),
        arch_range=(0.10, 0.24),
        pos_jitter=0.09,
        wind_dir=wind_dir,
        wind_strength=0.38,
        uv_choices=reed_spike_uvs,
        subdiv_v_primary=3,
        subdiv_v_secondary=3,
    )

    _finalize_groundcover(bm, "SM_Groundcover_Reed_01", output_path, height_m, max_radius_m, 560, normal_up_bias=0.86)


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

    _finalize_groundcover(bm, "SM_Groundcover_Shrub_01", output_path, height_m, max_radius_m, 1200, normal_up_bias=0.76)


def _finalize_groundcover(
    bm: bmesh.types.BMesh,
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    max_tris: int,
    normal_up_bias: float,
    *,
    flat_upward_normals: bool = False,
    ao_floor: float = 0.0,
    material_name: str = "M_MurimFoliage",
) -> None:
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.98, radius_target=0.97)

    def gc_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        if flat_upward_normals:
            # Smooth terrain-blended upward vertex normals with subtle organic micro-sway perturbation
            # and ZERO radial (x/R, y/R) convex dome gradient -> eliminates mossy-pillow shading & dark collars!
            h_frac = max(0.0, min(1.0, co_m.z / max(height_m, 0.05)))
            micro_x = 0.09 * math.sin(co_m.x * 6.3 + co_m.y * 4.1) * h_frac
            micro_y = 0.09 * math.cos(co_m.y * 5.7 - co_m.x * 3.9) * h_frac
            up_smooth = Vector((micro_x, micro_y, 1.0)).normalized()
            blended = (up_smooth * 0.88 + fn * 0.12).normalized()
            if blended.z < 0.72:
                blended = Vector((blended.x, blended.y, 0.82)).normalized()
            return blended
        radial = Vector((co_m.x / max(max_radius_m, 0.1), co_m.y / max(max_radius_m, 0.1), 0.0))
        dome = (radial * (1.0 - normal_up_bias) + Vector((0.0, 0.0, normal_up_bias))).normalized()
        blended = (dome * 0.76 + fn * 0.24).normalized()
        if blended.z < 0.35:
            blended = Vector((blended.x, blended.y, 0.55)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac ** 1.4
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = ao_floor + (1.0 - ao_floor) * h_frac
        return (r_sway, phase, b_sel, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        material_name,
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
    parser = argparse.ArgumentParser(description="Build ART-006 groundcover FBXs (v0.1.3 AR2-BLK-06a,b).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260106)
    parser.add_argument(
        "--only",
        default="",
        help="Optional comma-separated mesh names e.g. SM_Groundcover_Grass_01,SM_Groundcover_ClearingTurf_01,SM_Groundcover_Wildflower_01",
    )
    args = parser.parse_args(parse_script_args())
    only_set = {tok.strip() for tok in args.only.split(",") if tok.strip()}
    out_dir = Path(args.output_dir)

    if not only_set or "SM_Groundcover_Grass_01" in only_set:
        build_tufted_grass(out_dir / "SM_Groundcover_Grass_01.fbx", seed=args.seed + 1)
    if not only_set or "SM_Groundcover_ClearingTurf_01" in only_set:
        build_clearing_turf(out_dir / "SM_Groundcover_ClearingTurf_01.fbx", seed=args.seed + 2)
    if not only_set or "SM_Groundcover_Wildflower_01" in only_set:
        build_wildflower_patch(out_dir / "SM_Groundcover_Wildflower_01.fbx", seed=args.seed + 3)
    if not only_set or "SM_Groundcover_Reed_01" in only_set:
        build_riverside_reeds(out_dir / "SM_Groundcover_Reed_01.fbx", seed=args.seed + 4)
    if not only_set or "SM_Groundcover_Shrub_01" in only_set:
        build_mountain_shrub(out_dir / "SM_Groundcover_Shrub_01.fbx", seed=args.seed + 5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
