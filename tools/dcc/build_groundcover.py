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


def build_tufted_grass(output_path: Path, seed: int) -> None:
    """Airy, irregular, crisscrossing upright-to-sweeping tapered meadow grass blade cluster (H=0.70 m, R<=0.85 m, <=360 tris, AR2-BLK-06a)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.70  # Cleanly within contracted 0.65 m ±10% (0.585..0.715 m)
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Broken asymmetric multi-pocket footprint (ZERO concentric sponge dome AND ZERO flat X-cardboard lines!)
    # 44 curved cross-cupped sweeping blade fans (8 tris each = 352 <= 360 tris!) curving organically
    # at 14-34 deg sweep angles so -28/-45/-58 deg views read as lush wind-swept blades!
    pockets = [
        ( 0.04, -0.05, 1.00, 6),
        ( 0.34,  0.18, 0.94, 5),
        (-0.32,  0.22, 0.92, 5),
        (-0.25, -0.32, 0.96, 5),
        ( 0.28, -0.29, 0.88, 5),
        ( 0.48, -0.04, 0.84, 4),
        (-0.46, -0.06, 0.86, 4),
        ( 0.08,  0.42, 0.82, 4),
        (-0.08, -0.46, 0.84, 3),
        ( 0.38,  0.34, 0.78, 3),
    ]
    _scatter_irregular_blades(
        bm,
        uv_layer,
        tag_layer,
        rng,
        centers=pockets,
        height_m=height_m,
        h_var_range=(0.66, 1.00),
        w_range=(0.40, 0.60),
        top_taper=0.70,
        tilt_range=(0.18, 0.50),   # Airy sweeping grass blades (eliminates both pillow dome & flat X-cards!)
        arch_range=(0.16, 0.28),   # Graceful wind-swept curved blade arch
        pos_jitter=0.13,
        wind_dir=Vector((0.88, 0.47, 0.0)),
        wind_strength=0.48,
        uv_choices=(UV_GRASS,),
        subdiv_v_primary=2,
        subdiv_v_secondary=2,
        cross_cup_range=(0.045, 0.085),
    )

    _finalize_groundcover(
        bm,
        "SM_Groundcover_Grass_01",
        output_path,
        height_m,
        max_radius_m,
        360,
        normal_up_bias=0.95,
        flat_upward_normals=True,
        ao_floor=0.58,
    )


def build_clearing_turf(output_path: Path, seed: int) -> None:
    """Airy, irregular crisscrossing low-cropped sweeping clearing turf (H=0.255 m, R<=0.90 m, <=260 tris, EC-20, AR2-BLK-06a)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.255  # Cleanly within contracted 0.24 m ±10% (0.216..0.264 m)
    max_radius_m = 0.90

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 32 curved cross-cupped low-cropped sweeping turf fans (8 tris each = 256 <= 260 tris!)
    # Sweeping 20-40 deg curved blade angle + cross-cup eliminates straight X-card lines at -58 deg completely!
    pockets = [
        ( 0.02, -0.04, 1.00, 4),
        ( 0.34,  0.20, 0.95, 4),
        (-0.32,  0.22, 0.92, 4),
        (-0.26, -0.32, 0.96, 4),
        ( 0.30, -0.28, 0.90, 4),
        ( 0.50, -0.03, 0.86, 3),
        (-0.48, -0.05, 0.88, 3),
        ( 0.06,  0.46, 0.84, 3),
        (-0.06, -0.48, 0.86, 3),
    ]
    _scatter_irregular_blades(
        bm,
        uv_layer,
        tag_layer,
        rng,
        centers=pockets,
        height_m=height_m,
        h_var_range=(0.74, 1.00),
        w_range=(0.38, 0.58),
        top_taper=0.78,
        tilt_range=(0.30, 0.64),   # Soft sweeping low-turf blade tilt -> lush continuous carpet at -58 deg!
        arch_range=(0.09, 0.17),
        pos_jitter=0.14,
        wind_dir=Vector((0.88, 0.47, 0.0)),
        wind_strength=0.35,
        uv_choices=(UV_CLEARING_TURF,),
        subdiv_v_primary=2,
        subdiv_v_secondary=2,
        cross_cup_range=(0.045, 0.080),
    )

    _finalize_groundcover(
        bm,
        "SM_Groundcover_ClearingTurf_01",
        output_path,
        height_m,
        max_radius_m,
        260,
        normal_up_bias=0.97,
        flat_upward_normals=True,
        ao_floor=0.66,
    )


def build_wildflower_patch(output_path: Path, seed: int) -> None:
    """Slender upright / gently angled wildflower blossom stem clusters rising above grass (H=0.52 m, R<=0.75 m, <=340 tris, AR2-BLK-06b)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.52  # Cleanly within contracted 0.48 m ±10% (0.432..0.528 m), lifting above meadow grass
    max_radius_m = 0.75

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 60 slender upright/gently-angled blossom stem cards across 9 airy organic stem sprigs
    # (mix of 3-seg 6-tri & 2-seg 4-tri -> ~300..324 <= 340 tris!) — ZERO flat ground-hugging mats!
    sprig_pockets = [
        ( 0.03, -0.02, 1.00, 8),
        ( 0.28,  0.20, 0.94, 7),
        (-0.26,  0.22, 0.96, 7),
        (-0.22, -0.28, 0.90, 7),
        ( 0.26, -0.24, 0.92, 7),
        ( 0.44,  0.02, 0.86, 6),
        (-0.42, -0.04, 0.88, 6),
        ( 0.05,  0.40, 0.84, 6),
        (-0.06, -0.42, 0.85, 6),
    ]
    _scatter_irregular_blades(
        bm,
        uv_layer,
        tag_layer,
        rng,
        centers=sprig_pockets,
        height_m=height_m,
        h_var_range=(0.72, 1.00),
        w_range=(0.24, 0.38),   # Slender botanical stem proportions (NO wide horizontal chalky mats!)
        top_taper=0.88,         # Preserve delicate open blossom-head width at stem tips
        tilt_range=(0.04, 0.26),  # Upright to gently nodding stems rising above meadow grass!
        arch_range=(0.04, 0.095),
        pos_jitter=0.09,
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
        340,
        normal_up_bias=0.92,
        flat_upward_normals=True,
        ao_floor=0.34,
    )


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
    *,
    flat_upward_normals: bool = False,
    ao_floor: float = 0.0,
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
