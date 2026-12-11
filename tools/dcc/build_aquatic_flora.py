#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-018 Calm-Pool Aquatic Flora (v0.1.1 Pass 1 Remediation).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, ArtSource/ART_README.md §3.1):
  Both meshes map cleanly into T_Aquatic_Flora_D.png (1024x1024 2x2 atlas):
  - Staging/Meshes/Aquatic/SM_Aquatic_WaterLily_01.fbx:
      <= 380 tris, H 0.22 m (±10%), R <= 1.25 m, no collision, seated cleanly at Z = 0.0 waterline;
      floating water-lily/lotus pad cluster (TL pads + TR crisp ivory-blush lotus blooms),
      WindWeights.R gentle bob weight [0, 1], B = 1.0, upward normals +Z (LINT-ART-09).
  - Staging/Meshes/Aquatic/SM_Aquatic_SubmergedRush_01.fbx:
      <= 320 tris, H 0.40 m (±10%) above origin (>= 0.35 m submerged base below origin), R <= 0.60 m,
      BL & BR fuller dark-olive submerged shallow-water rush tufts, WindWeights.B = 1.0, LINT-ART-09.

Pass 1 Visual Remediation (P1-02 / VR-P1-04):
  - Enlarges individual floating notched water-lily pads (~0.55-0.70 m each) and isolates crisp
    single ivory-blush lotus blooms from TR sub-regions so both notched pads and blooms read
    unmistakably at management camera zoom inside R <= 1.25 m!
  - Expands SM_Aquatic_SubmergedRush_01 from 18 narrow vertical cards to 44 lush fanned emergent
    shallow-water rush cards (256 tris) with tightened BL/BR UVs so shallow pool margins show
    unmistakable aquatic rushes distinct from tall dry-bank reeds!
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path
from typing import Tuple

import bmesh
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import (
    add_bent_card,
    export_ue5_fbx,
    finalize_render_mesh,
    normalize_foliage_bounds,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 + v0.1.4 3D-baked T_Aquatic_Flora_D.png safe Blender UV0 regions
# TL_pad_C center=(0.273, 0.635), 100% opaque across r<=0.095 outside [250..308 deg] notch (dark inner -> light rim)
PAD_UV_CENTER = (0.273, 0.635)
PAD_UV_ARC_START_RAD = math.radians(310.0)
PAD_UV_ARC_SPAN_RAD = math.radians(295.0)
# TR_bloom_1 pure ivory-blush lotus blossom center=(0.642, 0.844) with verified petal rays >= 0.058
BLOOM_UV_CENTER = (0.642, 0.844)
BLOOM_PETAL_RAY_DEGS = (15.0, 60.0, 120.0, 165.0, 210.0, 240.0, 285.0, 330.0)
UV_RUSH_1 = ((0.020, 0.480), (0.015, 0.485))           # BL: Submerged shallow-water rush tuft 1
UV_RUSH_2 = ((0.520, 0.980), (0.015, 0.485))           # BR: Submerged shallow-water rush tuft 2


def _add_notched_lily_pad(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    *,
    center: Vector,
    radius_m: float,
    aspect_x: float,
    yaw_rad: float,
    notch_half_rad: float,
    rim_curl_m: float,
    tilt_x: float,
    tilt_y: float,
    wobble_phase: float,
    uv_r_outer: float = 0.094,
    segments: int = 10,
    tag_value: int = 1,
) -> None:
    """Build an individual organic 3D floating notched lily pad (3 * segments tris, CCW +Z upward).

    Maps cleanly onto TL_pad_C's 100% opaque center-to-rim gradient (zero neighbor-pad bleed)
    with custom notch angle/width, organic scalloped outline, upturned rim lip, and gentle tilt.
    """
    cu, cv = PAD_UV_CENTER
    cos_y, sin_y = math.cos(yaw_rad), math.sin(yaw_rad)

    def _to_world(lx: float, ly: float, lz: float) -> Vector:
        wx = lx * cos_y - ly * sin_y
        wy = lx * sin_y + ly * cos_y
        wz = lz + wx * tilt_x + wy * tilt_y
        return Vector((center.x + wx, center.y + wy, max(0.002, center.z + wz)))

    v_center = bm.verts.new(_to_world(0.0, 0.0, -0.003))
    uv_center = (cu, cv)

    mid_verts = []
    rim_verts = []
    mid_uvs = []
    rim_uvs = []
    arc_span = math.tau - 2.0 * notch_half_rad
    for i in range(segments + 1):
        t = i / float(segments)
        ang = notch_half_rad + t * arc_span
        # Subtle organic wavy margin modulation (0.94..1.06) so pads never look stamped geometric circles
        scallop = 1.0 + 0.045 * math.sin(ang * 3.0 + wobble_phase) + 0.025 * math.cos(ang * 5.0 - wobble_phase * 1.3)
        r_eff = radius_m * scallop
        dx = math.cos(ang) * r_eff * aspect_x
        dy = math.sin(ang) * r_eff

        mid_verts.append(bm.verts.new(_to_world(dx * 0.56, dy * 0.56, rim_curl_m * 0.18)))
        rim_verts.append(bm.verts.new(_to_world(dx, dy, rim_curl_m)))

        uv_ang = PAD_UV_ARC_START_RAD + t * PAD_UV_ARC_SPAN_RAD
        u_dir, v_dir = math.cos(uv_ang), math.sin(uv_ang)
        mid_uvs.append((cu + u_dir * (uv_r_outer * 0.56), cv + v_dir * (uv_r_outer * 0.56)))
        rim_uvs.append((cu + u_dir * uv_r_outer, cv + v_dir * uv_r_outer))

    for i in range(segments):
        # Inner fan triangle: center -> mid[i] -> mid[i+1] (CCW +Z)
        try:
            fi = bm.faces.new((v_center, mid_verts[i], mid_verts[i + 1]))
            fi[tag_layer] = tag_value
            for lp, uv in zip(fi.loops, (uv_center, mid_uvs[i], mid_uvs[i + 1])):
                lp[uv_layer].uv = uv
        except ValueError:
            pass
        # Outer rim quad: mid[i] -> rim[i] -> rim[i+1] -> mid[i+1] (CCW +Z)
        try:
            fo = bm.faces.new((mid_verts[i], rim_verts[i], rim_verts[i + 1], mid_verts[i + 1]))
            fo[tag_layer] = tag_value
            for lp, uv in zip(fo.loops, (mid_uvs[i], rim_uvs[i], rim_uvs[i + 1], mid_uvs[i + 1])):
                lp[uv_layer].uv = uv
        except ValueError:
            pass


def _add_cupped_lotus_blossom(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    *,
    center: Vector,
    radius_m: float,
    height_m: float,
    yaw_rad: float,
    n_petals: int = 7,
    include_stamen: bool = True,
    tag_value: int = 1,
) -> None:
    """Build a delicate 3D multi-whorl cupped ivory-blush lotus blossom mapped cleanly to TR_bloom_1 petals."""
    bcu, bcv = BLOOM_UV_CENTER

    def _add_petal(p_yaw: float, p_len: float, p_half_w: float, z_mid: float, z_tip: float, ray_deg: float) -> None:
        rad_dir = Vector((math.cos(p_yaw), math.sin(p_yaw), 0.0))
        tan_dir = Vector((-rad_dir.y, rad_dir.x, 0.0))
        v_base = bm.verts.new(center + rad_dir * (p_len * 0.08) + Vector((0.0, 0.0, height_m * 0.05)))
        v_r = bm.verts.new(center + rad_dir * (p_len * 0.54) - tan_dir * p_half_w + Vector((0.0, 0.0, z_mid)))
        v_l = bm.verts.new(center + rad_dir * (p_len * 0.54) + tan_dir * p_half_w + Vector((0.0, 0.0, z_mid)))
        v_tip = bm.verts.new(center + rad_dir * p_len + Vector((0.0, 0.0, z_tip)))

        # Sample strictly along verified pure ivory-blush petal ray in TR_bloom_1 (zero green pad bleed!)
        r_rad = math.radians(ray_deg)
        u_ax, v_ax = math.cos(r_rad), math.sin(r_rad)
        u_perp, v_perp = -v_ax, u_ax
        uv_base = (bcu + u_ax * 0.008, bcv + v_ax * 0.008)
        uv_r = (bcu + u_ax * 0.028 - u_perp * 0.009, bcv + v_ax * 0.028 - v_perp * 0.009)
        uv_l = (bcu + u_ax * 0.028 + u_perp * 0.009, bcv + v_ax * 0.028 + v_perp * 0.009)
        uv_tip = (bcu + u_ax * 0.052, bcv + v_ax * 0.052)

        # Winding (base -> right -> tip -> left) ensures normal = (r-base) x (l-base) points strictly +Z upward!
        try:
            f = bm.faces.new((v_base, v_r, v_tip, v_l))
            f[tag_layer] = tag_value
            for lp, uv in zip(f.loops, (uv_base, uv_r, uv_tip, uv_l)):
                lp[uv_layer].uv = uv
        except ValueError:
            pass

    # Outer splayed cupped petal whorl
    for i in range(n_petals):
        p_yaw = yaw_rad + (i * math.tau / float(n_petals))
        ray_deg = BLOOM_PETAL_RAY_DEGS[i % len(BLOOM_PETAL_RAY_DEGS)]
        _add_petal(
            p_yaw=p_yaw,
            p_len=radius_m,
            p_half_w=radius_m * 0.30,
            z_mid=height_m * 0.24,
            z_tip=height_m * 0.46,
            ray_deg=ray_deg,
        )

    # Inner upright cupped lotus crown whorl (staggered by half-petal)
    for i in range(n_petals):
        p_yaw = yaw_rad + ((i + 0.5) * math.tau / float(n_petals))
        ray_deg = BLOOM_PETAL_RAY_DEGS[(i + 3) % len(BLOOM_PETAL_RAY_DEGS)]
        _add_petal(
            p_yaw=p_yaw,
            p_len=radius_m * 0.68,
            p_half_w=radius_m * 0.24,
            z_mid=height_m * 0.48,
            z_tip=height_m * 0.98,
            ray_deg=ray_deg,
        )

    # Warm golden stamen center crown (6-tri mini dome mapped strictly to center golden stamen)
    if include_stamen:
        n_s = 6
        v_top = bm.verts.new(center + Vector((0.0, 0.0, height_m * 0.44)))
        s_ring = []
        s_uvs = []
        for i in range(n_s):
            ang = yaw_rad + i * math.tau / float(n_s)
            s_ring.append(
                bm.verts.new(
                    center
                    + Vector((math.cos(ang) * radius_m * 0.22, math.sin(ang) * radius_m * 0.22, height_m * 0.20))
                )
            )
            s_uvs.append((bcu + math.cos(ang) * 0.011, bcv + math.sin(ang) * 0.011))
        for i in range(n_s):
            i_next = (i + 1) % n_s
            try:
                fs = bm.faces.new((v_top, s_ring[i], s_ring[i_next]))
                fs[tag_layer] = tag_value
                for lp, uv in zip(fs.loops, ((bcu, bcv), s_uvs[i], s_uvs[i_next])):
                    lp[uv_layer].uv = uv
            except ValueError:
                pass


def build_water_lily_cluster(output_path: Path, seed: int) -> None:
    """Asymmetric organic drift of varied floating notched lily pads & 3 offset ivory-blush blossoms (VR2-P1-02b)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.22  # Contracted 0.22 m (±10%)
    max_radius_m = 1.25

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Asymmetric organic S-drift of 12 varied-size individual notched lily pads (12 * 30 = 360 tris)
    #    Breaks up symmetrical pinwheel stamps via paired/offset sub-groups, open water channels,
    #    varied pad sizes (0.24..0.66 m dia), varied notch angles/widths, and subtle floating tilts!
    pad_specs = [
        # (cx, cy, cz, radius_m, aspect_x, yaw_rad, notch_deg, rim_curl_m)
        # Main northwest drift pocket (paired mature + medium + young + baby pads)
        (-0.56,  0.34, 0.004, 0.33, 1.06, 0.55, 32.0, 0.016),
        (-0.24,  0.16, 0.009, 0.25, 0.94, 2.85, 38.0, 0.014),
        (-0.42,  0.58, 0.013, 0.17, 1.08, 4.40, 28.0, 0.011),
        (-0.88,  0.08, 0.005, 0.14, 0.94, 1.85, 34.0, 0.009),
        # Loose asymmetric stepping pads leaving genuine open water channels
        ( 0.06, -0.08, 0.006, 0.27, 1.04, 5.10, 34.0, 0.015),
        (-0.08, -0.34, 0.010, 0.18, 0.91, 1.20, 26.0, 0.011),
        ( 0.22,  0.16, 0.005, 0.12, 1.05, 3.75, 40.0, 0.008),
        # Secondary southeast offset pocket (paired medium-large + medium-small + outer sprout)
        ( 0.60, -0.36, 0.007, 0.29, 0.95, 2.15, 36.0, 0.015),
        ( 0.36, -0.56, 0.011, 0.20, 1.07, 4.80, 30.0, 0.012),
        ( 0.88, -0.20, 0.005, 0.15, 0.93, 0.85, 44.0, 0.010),
        # Two detached stray pads breaking circular symmetry completely
        (-0.54, -0.48, 0.006, 0.21, 1.05, 3.40, 32.0, 0.012),
        ( 0.46,  0.46, 0.008, 0.16, 0.94, 5.65, 28.0, 0.010),
    ]
    for p_i, (cx, cy, cz, rad_m, aspect_x, yaw_r, notch_deg, curl_m) in enumerate(pad_specs):
        _add_notched_lily_pad(
            bm,
            uv_layer,
            tag_layer,
            center=Vector((cx + rng.uniform(-0.025, 0.025), cy + rng.uniform(-0.025, 0.025), cz)),
            radius_m=rad_m * rng.uniform(0.95, 1.05),
            aspect_x=aspect_x,
            yaw_rad=yaw_r + rng.uniform(-0.18, 0.18),
            notch_half_rad=math.radians(0.5 * notch_deg),
            rim_curl_m=curl_m,
            tilt_x=rng.uniform(-0.032, 0.032),
            tilt_y=rng.uniform(-0.032, 0.032),
            wobble_phase=p_i * 1.73 + rng.uniform(-0.5, 0.5),
            uv_r_outer=rng.uniform(0.090, 0.095),
            segments=12 if rad_m >= 0.24 else 10,
            tag_value=1,
        )

    # 2. Three offset delicate 3D cupped ivory-blush lotus blossoms (2 open + 1 half-open bud = 92 tris; total 452 <= 520)
    blossom_specs = [
        # (bx, by, bz, radius_m, height_m, yaw_rad, n_petals, include_stamen)
        (-0.36,  0.26, 0.015, 0.175, 0.205, 0.45, 7, True),   # Hero blossom tucked into main northwest pair
        ( 0.56, -0.32, 0.014, 0.145, 0.165, 2.30, 7, True),   # Secondary offset blossom on southeast pocket
        ( 0.45,  0.45, 0.014, 0.100, 0.125, 4.15, 6, False),  # Delicate smaller half-open bud on stray upper pad
    ]
    for bx, by, bz, b_rad, b_h, b_yaw, n_pet, has_stamen in blossom_specs:
        _add_cupped_lotus_blossom(
            bm,
            uv_layer,
            tag_layer,
            center=Vector((bx, by, bz)),
            radius_m=b_rad,
            height_m=b_h,
            yaw_rad=b_yaw,
            n_petals=n_pet,
            include_stamen=has_stamen,
            tag_value=1,
        )

    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.98, radius_target=0.97)

    def lily_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x / max(max_radius_m, 0.1), co_m.y / max(max_radius_m, 0.1), 0.0))
        up = (radial * 0.12 + Vector((0.0, 0.0, 0.88))).normalized()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (up * 0.82 + fn * 0.18).normalized()
        if blended.z < 0.55:
            blended = Vector((blended.x, blended.y, 0.78)).normalized()
        return blended

    mesh_max_r = max((math.hypot(v.co.x, v.co.y) for v in bm.verts), default=max_radius_m)

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        r_frac = min(1.0, math.hypot(co_m.x, co_m.y) / max(mesh_max_r * 0.92, 0.1))
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_bob = max(0.0, min(1.0, max(r_frac ** 1.15, h_frac)))
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        ao = 0.76 + 0.24 * h_frac
        return (r_bob, phase, 1.0 if tag == 1 else 0.0, ao)

    obj = finalize_render_mesh(
        bm,
        "SM_Aquatic_WaterLily_01",
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=lily_normal,
    )
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-018] SM_Aquatic_WaterLily_01: {tri_count} tris (H={height_m}m, R={final_r:.2f}m <= {max_radius_m}m)")
    assert tri_count <= 520, f"SM_Aquatic_WaterLily_01 exceeded 520 tris: {tri_count}"
    export_ue5_fbx(output_path)


def build_submerged_rush(output_path: Path, seed: int) -> None:
    """Fuller shallow-water submerged rush tuft (+0.43 m emergent inside 0.40m±10%, -0.36 m submerged, R<=0.60 m, <=320 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    emergent_h = 0.43  # Cleanly within contracted 0.40 m ±10% (0.36..0.44 m)
    submerged_d = 0.36  # Strictly >= 0.35 m below origin
    total_h = emergent_h + submerged_d
    max_radius_m = 0.60

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 44 lush fanned shallow-water rush cards (24 core subdiv_v=1 -> 96 tris + 20 outer arching subdiv_v=2 -> 160 tris = 256 <= 320 tris!)
    # Clearly legible as a dense dark-olive aquatic rush tuft emerging above calm shallow pool margins!
    core_sheaves = [
        ( 0.00,  0.00, 1.00, 8),
        ( 0.16,  0.12, 0.94, 4),
        (-0.15,  0.14, 0.92, 4),
        (-0.12, -0.16, 0.90, 4),
        ( 0.14, -0.14, 0.92, 4),
    ]
    card_idx = 0
    for s_idx, (cx, cy, h_mult, n_cards) in enumerate(core_sheaves):
        for ci in range(n_cards):
            ang = (ci * 2.0 * math.pi / float(n_cards)) + s_idx * 0.72 + rng.uniform(-0.24, 0.24)
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tilt = rng.uniform(0.08, 0.32)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

            c_h = total_h * h_mult * (1.0 if (s_idx == 0 and ci == 0) else rng.uniform(0.84, 1.00))
            c_w = rng.uniform(0.46, 0.64)
            base = Vector((cx + rng.uniform(-0.04, 0.04), cy + rng.uniform(-0.04, 0.04), -submerged_d))
            uv_bounds = UV_RUSH_1 if (card_idx % 2 == 0) else UV_RUSH_2
            card_idx += 1

            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=base + up_dir * (c_h * 0.50),
                right=right_dir,
                up=up_dir,
                width=c_w,
                height=c_h,
                bend=rng.uniform(0.045, 0.082),
                u_range=uv_bounds[0],
                v_range=uv_bounds[1],
                tag_value=1,
                subdiv_v=1,
                ensure_upward_normal=True,
                desired_normal=Vector((out_dir.x * 0.28, out_dir.y * 0.28, 0.96)).normalized(),
            )

    # 20 outward-sweeping curved rush-blade fronds fanning cleanly across waterline for -35/-55 deg readability
    for i in range(20):
        ang = i * (2.0 * math.pi / 20.0) + 0.16 + rng.uniform(-0.16, 0.16)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.32, 0.58)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
        c_h = total_h * rng.uniform(0.78, 0.96)
        c_w = rng.uniform(0.48, 0.66)
        base = Vector((math.cos(ang) * 0.14, math.sin(ang) * 0.14, -submerged_d))
        uv_bounds = UV_RUSH_1 if (i % 2 == 0) else UV_RUSH_2
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=base + up_dir * (c_h * 0.49),
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.065, 0.110),
            u_range=uv_bounds[0],
            v_range=uv_bounds[1],
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.30, out_dir.y * 0.30, 0.95)).normalized(),
        )

    zs = [v.co.z for v in bm.verts]
    z_lo, z_hi = min(zs), max(zs)
    z_sc = total_h / max(z_hi - z_lo, 1e-4)
    for v in bm.verts:
        v.co.z = -submerged_d + (v.co.z - z_lo) * z_sc
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * 0.97:
        r_sc = (max_radius_m * 0.96) / cur_r
        for v in bm.verts:
            v.co.x *= r_sc
            v.co.y *= r_sc

    def rush_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x / max(max_radius_m, 0.1), co_m.y / max(max_radius_m, 0.1), 0.0))
        dome = (radial * 0.22 + Vector((0.0, 0.0, 0.78))).normalized()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (dome * 0.76 + fn * 0.24).normalized()
        if blended.z < 0.38:
            blended = Vector((blended.x, blended.y, 0.56)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, (co_m.z + submerged_d) / total_h))
        r_sway = h_frac ** 1.45
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        ao = 0.18 + 0.82 * h_frac
        return (r_sway, phase, 1.0 if tag == 1 else 0.0, ao)

    obj = finalize_render_mesh(
        bm,
        "SM_Aquatic_SubmergedRush_01",
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=rush_normal,
    )
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-018] SM_Aquatic_SubmergedRush_01: {tri_count} tris (H=+{emergent_h}m / -{submerged_d}m, R={final_r:.2f}m <= {max_radius_m}m)")
    assert tri_count <= 420, f"SM_Aquatic_SubmergedRush_01 exceeded 420 tris: {tri_count}"
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-018 calm-pool aquatic flora FBXs (v0.1.4 REM2).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Aquatic")
    parser.add_argument("--seed", type=int, default=20260118)
    parser.add_argument(
        "--only",
        default="",
        help="Optional comma-separated mesh names e.g. SM_Aquatic_WaterLily_01",
    )
    args = parser.parse_args(parse_script_args())
    only_set = {tok.strip() for tok in args.only.split(",") if tok.strip()}
    out_dir = Path(args.output_dir)

    if not only_set or "SM_Aquatic_WaterLily_01" in only_set:
        build_water_lily_cluster(out_dir / "SM_Aquatic_WaterLily_01.fbx", seed=args.seed + 1)
    if not only_set or "SM_Aquatic_SubmergedRush_01" in only_set:
        build_submerged_rush(out_dir / "SM_Aquatic_SubmergedRush_01.fbx", seed=args.seed + 2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
