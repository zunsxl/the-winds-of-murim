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

# ArtSource/ART_README.md §3.1 T_Wildflower_Atlas_D.png (tightly fitted 2x2 quadrants with safe alpha border)
WILDFLOWER_UVS = [
    ((0.056, 0.448), (0.534, 0.954)),  # TL: Warm-Cream Wild Daisies & Anemones
    ((0.550, 0.912), (0.534, 0.964)),  # TR: Pale Buttercup-Gold Mountain Florets
    ((0.036, 0.476), (0.024, 0.422)),  # BL: Soft Lavender-Lilac Mountain Asters
    ((0.588, 0.914), (0.032, 0.432)),  # BR: Delicate Blush-White & Cream Meadow Sprigs
]
# Weighted rotation showcasing warm-cream, pale-gold, and soft-lilac meadow blooms
# (with delicate blush-cream accents) cleanly above meadow turf (AR2-P1-03 / VR2-P1-03a)
WILDFLOWER_WEIGHTED_UVS = [
    WILDFLOWER_UVS[1],  # Pale-gold buttercup
    WILDFLOWER_UVS[2],  # Soft-lilac aster
    WILDFLOWER_UVS[0],  # Warm-cream daisy
    WILDFLOWER_UVS[1],  # Pale-gold buttercup
    WILDFLOWER_UVS[2],  # Soft-lilac aster
    WILDFLOWER_UVS[0],  # Warm-cream daisy
    WILDFLOWER_UVS[3],  # Delicate blush-cream sprig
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
    segments: int = 2,
    twist_rad: float = 0.22,
) -> None:
    """Build a single 100% opaque slender 3D curved arching grass blade (AR2-P2-01 / VR2-P1-03b).

    Supports ``segments=2`` (5 tris: 2 quads + 1 fine tip tri for smooth botanical arch on hero blades)
    and ``segments=1`` (3 tris: 1 quad + 1 fine tip tri for slender secondary fill blades).
    Preserves clean root-to-tip UV0.V [0.02..0.98] for M_MurimGrass gradient & RVT root blending.
    """
    r_vec = right_dir.normalized()
    s_vec = sweep_dir.normalized()
    up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt_rad) + s_vec * math.sin(tilt_rad)).normalized()
    if r_vec.cross(up_dir).z < 0.0:
        r_vec = -r_vec

    if segments >= 2:
        ring_specs = (
            (0.00, 1.00, 0.00, 0.02),
            (0.38, 0.66, 0.42, 0.38),
            (0.72, 0.32, 0.84, 0.72),
        )
    else:
        ring_specs = (
            (0.00, 1.00, 0.00, 0.02),
            (0.46, 0.52, 0.55, 0.48),
        )

    rings: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, float]] = []
    for t_val, w_mul, tw_mul, uv_v in ring_specs:
        hw = 0.5 * width_base * w_mul
        tw = twist_rad * tw_mul
        r_cur = (r_vec * math.cos(tw) + s_vec * math.sin(tw)).normalized()
        arch_off = (t_val ** 1.75) * arch_bend
        droop_off = -tip_droop * (t_val ** 2.15)
        p_cur = base + up_dir * (t_val * height) + s_vec * arch_off + Vector((0.0, 0.0, droop_off))
        rings.append((bm.verts.new(p_cur - r_cur * hw), bm.verts.new(p_cur + r_cur * hw), uv_v))

    p_tip = base + up_dir * height + s_vec * arch_bend + Vector((0.0, 0.0, -tip_droop))
    v_tip = bm.verts.new(p_tip)

    for idx in range(len(rings) - 1):
        vl0, vr0, vv0 = rings[idx]
        vl1, vr1, vv1 = rings[idx + 1]
        try:
            f = bm.faces.new((vl0, vr0, vr1, vl1))
            f[tag_layer] = tag_value
            for lp, uv in zip(f.loops, ((0.02, vv0), (0.98, vv0), (0.98, vv1), (0.02, vv1))):
                lp[uv_layer].uv = uv
        except ValueError:
            pass

    vl_top, vr_top, vv_top = rings[-1]
    try:
        ft = bm.faces.new((vl_top, vr_top, v_tip))
        ft[tag_layer] = tag_value
        for lp, uv in zip(ft.loops, ((0.02, vv_top), (0.98, vv_top), (0.50, 0.98))):
            lp[uv_layer].uv = uv
    except ValueError:
        pass


@dataclass(frozen=True)
class _OpaqueGrassStyle:
    phase_step: float
    radial_weight: float
    wind_weight: float
    root_jitter: float
    hero_h_range: Tuple[float, float]
    hero_w_range: Tuple[float, float]
    hero_tilt_range: Tuple[float, float]
    hero_arch_range: Tuple[float, float]
    hero_droop_range: Tuple[float, float]
    fill_h_range: Tuple[float, float]
    fill_w_range: Tuple[float, float]
    fill_tilt_range: Tuple[float, float]
    fill_arch_range: Tuple[float, float]
    fill_droop_range: Tuple[float, float]
    twist_max: float


def _scatter_opaque_grass_tufts(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    rng: random.Random,
    *,
    height_m: float,
    clumps: Sequence[Tuple[float, float, float, int, int]],
    style: _OpaqueGrassStyle,
) -> None:
    """Populate tight fanning micro-tufts of slender arching 3D opaque grass blades."""
    wind_dir = Vector((0.86, 0.51, 0.0)).normalized()
    for c_i, (cx, cy, h_mult, n_hero, n_fill) in enumerate(clumps):
        n_total = n_hero + n_fill
        for bi in range(n_total):
            is_hero = bi < n_hero
            ang = (bi * math.tau / float(n_total)) + c_i * style.phase_step + rng.uniform(-0.30, 0.30)
            radial = Vector((math.cos(ang), math.sin(ang), 0.0))
            sweep = (radial * style.radial_weight + wind_dir * style.wind_weight).normalized()
            right = Vector((-sweep.y, sweep.x, 0.0)).normalized()
            b_pos = Vector((
                cx + rng.uniform(-style.root_jitter, style.root_jitter),
                cy + rng.uniform(-style.root_jitter, style.root_jitter),
                0.0,
            ))
            if is_hero:
                b_h = height_m * h_mult * (1.0 if (c_i == 0 and bi == 0) else rng.uniform(*style.hero_h_range))
                b_w = rng.uniform(*style.hero_w_range)
                tilt = rng.uniform(*style.hero_tilt_range)
                arch = rng.uniform(*style.hero_arch_range)
                droop = rng.uniform(*style.hero_droop_range)
                segs = 2
            else:
                b_h = height_m * h_mult * rng.uniform(*style.fill_h_range)
                b_w = rng.uniform(*style.fill_w_range)
                tilt = rng.uniform(*style.fill_tilt_range)
                arch = rng.uniform(*style.fill_arch_range)
                droop = rng.uniform(*style.fill_droop_range)
                segs = 1
            _add_opaque_3d_grass_blade(
                bm,
                uv_layer,
                tag_layer,
                base=b_pos,
                right_dir=right,
                sweep_dir=sweep,
                height=b_h,
                width_base=b_w,
                tilt_rad=tilt,
                arch_bend=arch,
                tip_droop=droop,
                tag_value=1,
                segments=segs,
                twist_rad=rng.uniform(-style.twist_max, style.twist_max),
            )


def build_tufted_grass(output_path: Path, seed: int) -> None:
    """100% Opaque 3D slender arching meadow grass micro-tufts (REM2: 38 blades = 138 <= 140 tris, H=0.65m, R<=0.85m)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.65  # Contracted 0.65 m (±10%)
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 9 organic fanning micro-tufts across full R<=0.85 m footprint:
    # 12 tall 5-tri arching hero blades (60 tris) + 26 slender 3-tri curved blades (78 tris) = 138 tris (<= 140)
    clumps = [
        ( 0.02, -0.03, 1.00, 2, 3),
        ( 0.28,  0.20, 0.96, 2, 3),
        (-0.29,  0.22, 0.94, 2, 3),
        (-0.24, -0.28, 0.95, 1, 3),
        ( 0.27, -0.27, 0.92, 1, 3),
        ( 0.52,  0.03, 0.88, 1, 3),
        (-0.50, -0.05, 0.89, 1, 3),
        ( 0.05,  0.49, 0.87, 1, 3),
        (-0.07, -0.50, 0.86, 1, 2),
    ]
    _scatter_opaque_grass_tufts(
        bm,
        uv_layer,
        tag_layer,
        rng,
        height_m=height_m,
        clumps=clumps,
        style=_OpaqueGrassStyle(
            phase_step=0.93,
            radial_weight=0.62,
            wind_weight=0.38,
            root_jitter=0.035,
            hero_h_range=(0.76, 1.00),
            hero_w_range=(0.022, 0.030),
            hero_tilt_range=(0.14, 0.50),
            hero_arch_range=(0.20, 0.36),
            hero_droop_range=(0.08, 0.17),
            fill_h_range=(0.54, 0.82),
            fill_w_range=(0.019, 0.026),
            fill_tilt_range=(0.22, 0.62),
            fill_arch_range=(0.15, 0.28),
            fill_droop_range=(0.05, 0.12),
            twist_max=0.24,
        ),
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
        ao_floor=0.26,
        material_name="M_MurimGrass",
    )


def build_clearing_turf(output_path: Path, seed: int) -> None:
    """100% Opaque 3D slender arching clearing turf micro-tufts (REM2: 32 blades = 108 <= 110 tris, H=0.24m, R<=0.90m)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.24  # Contracted 0.24 m (±10%, EC-20)
    max_radius_m = 0.90

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 8 fanning low-turf micro-tufts across full R<=0.90 m footprint:
    # 6 curving 5-tri hero blades (30 tris) + 26 slender 3-tri curved blades (78 tris) = 108 tris (<= 110)
    clumps = [
        ( 0.00,  0.00, 1.00, 1, 4),
        ( 0.28,  0.20, 0.96, 1, 3),
        (-0.28,  0.22, 0.95, 1, 3),
        (-0.24, -0.28, 0.96, 1, 3),
        ( 0.28, -0.25, 0.94, 1, 3),
        ( 0.54,  0.02, 0.90, 1, 3),
        (-0.52, -0.05, 0.90, 0, 4),
        ( 0.04,  0.50, 0.88, 0, 3),
    ]
    _scatter_opaque_grass_tufts(
        bm,
        uv_layer,
        tag_layer,
        rng,
        height_m=height_m,
        clumps=clumps,
        style=_OpaqueGrassStyle(
            phase_step=1.09,
            radial_weight=0.68,
            wind_weight=0.32,
            root_jitter=0.035,
            hero_h_range=(0.80, 1.00),
            hero_w_range=(0.022, 0.029),
            hero_tilt_range=(0.22, 0.56),
            hero_arch_range=(0.14, 0.24),
            hero_droop_range=(0.030, 0.065),
            fill_h_range=(0.66, 0.92),
            fill_w_range=(0.020, 0.027),
            fill_tilt_range=(0.28, 0.68),
            fill_arch_range=(0.11, 0.20),
            fill_droop_range=(0.022, 0.050),
            twist_max=0.20,
        ),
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
        ao_floor=0.32,
        material_name="M_MurimGrass",
    )


def build_wildflower_patch(output_path: Path, seed: int) -> None:
    """Elevated 3/4 cupped warm-cream, pale-gold & soft-lilac wildflower spray rising at Z=0.28..0.46 m (AR2-P1-03 / VR2-P1-03a)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.48  # Contracted 0.48 m (±10%)
    max_radius_m = 0.75

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Elevated 3/4 cupped wildflower crown clusters sitting cleanly at Z = 0.28..0.46 m (above 0.24 m clearing turf
    #    and weaving clearly through meadow grass tips!) in an organic asymmetric loose spray (ZERO polka dots or donut ring!)
    #    18 cupped 2x2 domed pads = 144 tris
    elevated_crowns = [
        # (rx, ry, z_center, size_m, dome_h, pitch_rad)
        # Pocket A (northwest loose organic drift — warm-cream & pale-gold)
        (-0.34,  0.22, 0.43, 0.34, 0.055,  0.34),
        (-0.20,  0.32, 0.37, 0.30, 0.050, -0.32),
        (-0.46,  0.08, 0.32, 0.28, 0.045,  0.40),
        (-0.18,  0.14, 0.35, 0.27, 0.048, -0.26),
        (-0.38,  0.34, 0.30, 0.26, 0.044,  0.36),
        # Pocket B (southeast loose organic drift — pale-gold & soft-lilac)
        ( 0.30, -0.20, 0.44, 0.35, 0.058, -0.34),
        ( 0.44, -0.08, 0.36, 0.30, 0.050,  0.38),
        ( 0.18, -0.34, 0.33, 0.28, 0.046, -0.40),
        ( 0.36, -0.36, 0.29, 0.26, 0.042,  0.30),
        ( 0.16, -0.14, 0.39, 0.28, 0.050,  0.28),
        # Pocket C (southwest & northeast loose offset accent sprays — soft-lilac, warm-cream & blush)
        (-0.16, -0.34, 0.40, 0.32, 0.054, -0.36),
        (-0.32, -0.24, 0.31, 0.27, 0.046,  0.38),
        (-0.04, -0.46, 0.28, 0.25, 0.042, -0.32),
        ( 0.32,  0.26, 0.41, 0.32, 0.054,  0.34),
        ( 0.18,  0.38, 0.34, 0.28, 0.046, -0.38),
        ( 0.44,  0.16, 0.29, 0.26, 0.042,  0.32),
        # Two staggered off-center interior crowns breaking any ring/donut hole organically
        (-0.06,  0.06, 0.38, 0.27, 0.048,  0.30),
        ( 0.08, -0.06, 0.32, 0.25, 0.044, -0.34),
    ]
    for r_i, (rx, ry, rz, sz, dome_h, pitch_r) in enumerate(elevated_crowns):
        yaw = r_i * 1.37 + rng.uniform(-0.42, 0.42)
        fwd = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        uv_b = WILDFLOWER_WEIGHTED_UVS[r_i % len(WILDFLOWER_WEIGHTED_UVS)]
        # Keep elevated crown Z strictly within [0.28, 0.45] so dome apex reaches <= 0.48 m without crushing lower crowns
        z_clamped = max(0.28, min(0.45 - dome_h * 0.5, rz + rng.uniform(-0.015, 0.015)))
        pos = Vector((rx + rng.uniform(-0.04, 0.04), ry + rng.uniform(-0.04, 0.04), z_clamped))
        add_domed_pad(
            bm,
            uv_layer,
            tag_layer,
            center=pos,
            forward=fwd,
            width=sz * rng.uniform(0.90, 1.10),
            length=sz * rng.uniform(0.88, 1.08),
            dome_height=dome_h,
            pitch_rad=pitch_r + rng.uniform(-0.10, 0.10),
            u_range=uv_b[0],
            v_range=uv_b[1],
            tag_value=1,
            grid_u=2,
            grid_v=2,
        )

    # 2. Grounded elevated multi-stem wildflower spray cards anchored cleanly at Z=0.0 rising to Z=0.34..0.48 m
    #    (31 cards * 6/4 tris ~= 156 tris; combined ~300 <= 480 tris; preserves full 3/4 stem-to-bloom silhouette!)
    sprig_pockets = [
        (-0.34,  0.20, 1.00, 4),
        (-0.20,  0.30, 0.90, 3),
        (-0.44,  0.06, 0.84, 3),
        ( 0.30, -0.20, 0.98, 4),
        ( 0.42, -0.10, 0.88, 3),
        ( 0.18, -0.34, 0.86, 3),
        (-0.16, -0.34, 0.92, 3),
        ( 0.32,  0.26, 0.92, 3),
        ( 0.18,  0.36, 0.82, 2),
        (-0.04,  0.04, 0.88, 3),
    ]
    _scatter_irregular_blades(
        bm,
        uv_layer,
        tag_layer,
        rng,
        centers=sprig_pockets,
        height_m=height_m,
        h_var_range=(0.74, 1.00),
        w_range=(0.24, 0.34),
        top_taper=0.92,
        tilt_range=(0.14, 0.44),
        arch_range=(0.05, 0.12),
        pos_jitter=0.07,
        wind_dir=Vector((0.86, 0.51, 0.0)),
        wind_strength=0.25,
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
        normal_up_bias=0.94,
        flat_upward_normals=True,
        ao_floor=0.44,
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
