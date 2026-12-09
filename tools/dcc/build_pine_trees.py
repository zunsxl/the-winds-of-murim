#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-004 Mountain Evergreen / Pine Trees (DEC-045 Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-042 Family 2 Option B, ART_README.md §3.1):
  - SM_Tree_Pine_01.fbx: <= 8,500 tris, H 16.0 m, R <= 4.8 m, UCP_SM_Tree_Pine_01_01 (stately broad-tiered Chinese mountain pine)
  - SM_Tree_Pine_02.fbx: <= 8,500 tris, H 12.5 m, R <= 5.0 m, UCP_SM_Tree_Pine_02_01 (gnarled windswept Huangshan ridge pine)

Remediation craft (AR-P0-01, AR-P0-02, LINT-ART-09):
  - Dramatic sprawling gnarled Chinese ridge pine silhouettes with bold sweeping horizontal limbs
    and broad tiered horizontal/domed needle plates (2.6-3.8 m crossed/domed pad clusters).
  - Strict outward/upward hemispherical +Z card normals (mean normal.z > 0.60, 0% < 0.0).
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path
from typing import List, Tuple

import bmesh
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import (
    add_bent_card,
    add_domed_pad,
    add_tapered_tube,
    create_capsule_collision,
    export_ue5_fbx,
    finalize_render_mesh,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Leaf_Pine_D.png 2x2 dense warm evergreen bough grid
PINE_BOUGH_UVS = [
    ((0.015, 0.485), (0.515, 0.985)),  # TL
    ((0.515, 0.985), (0.515, 0.985)),  # TR
    ((0.015, 0.485), (0.015, 0.485)),  # BL
    ((0.515, 0.985), (0.015, 0.485)),  # BR
]


def add_pine_pad_cluster(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    center: Vector,
    out_dir: Vector,
    pad_w: float,
    pad_l: float,
    uv_idx_base: int,
    rng: random.Random,
) -> None:
    """Build a broad sculpted 3D Chinese pine needle plate (3 stacked domed layers + cross fullness)."""
    fwd_xy = Vector((out_dir.x, out_dir.y, 0.0))
    if fwd_xy.length < 1e-4:
        fwd_xy = Vector((1.0, 0.0, 0.0))
    fwd_xy.normalize()
    side_xy = Vector((-fwd_xy.y, fwd_xy.x, 0.0))

    # 1. Broad lower horizontal plate
    u0, v0 = PINE_BOUGH_UVS[uv_idx_base % 4]
    add_domed_pad(
        bm,
        uv_layer,
        tag_layer,
        center=center + Vector((0.0, 0.0, -0.18)),
        forward=fwd_xy,
        width=pad_w * 1.06,
        length=pad_l * 1.02,
        dome_height=0.34,
        pitch_rad=rng.uniform(-0.10, 0.08),
        u_range=u0,
        v_range=v0,
        tag_value=1,
        grid_u=2,
        grid_v=2,
    )

    # 2. Rotated mid-upper sunlit dome plate (creates thick stepped needle cloud silhouette)
    rot_ang = rng.uniform(0.45, 1.15) * (1.0 if rng.random() > 0.5 else -1.0)
    fwd_rot = Vector((
        fwd_xy.x * math.cos(rot_ang) - fwd_xy.y * math.sin(rot_ang),
        fwd_xy.x * math.sin(rot_ang) + fwd_xy.y * math.cos(rot_ang),
        0.0,
    )).normalized()
    u1, v1 = PINE_BOUGH_UVS[(uv_idx_base + 1) % 4]
    add_domed_pad(
        bm,
        uv_layer,
        tag_layer,
        center=center + Vector((0.0, 0.0, 0.32)) + fwd_xy * (pad_l * 0.05),
        forward=fwd_rot,
        width=pad_w * 0.90,
        length=pad_l * 0.86,
        dome_height=0.48,
        pitch_rad=rng.uniform(-0.06, 0.14),
        u_range=u1,
        v_range=v1,
        tag_value=1,
        grid_u=2,
        grid_v=2,
    )

    # 3. Gently pitched angled fullness card for shallow -24 deg vista readability
    u2, v2 = PINE_BOUGH_UVS[(uv_idx_base + 2) % 4]
    tilt_up = (fwd_xy * 0.82 + Vector((0.0, 0.0, 0.57))).normalized()
    right_up = Vector((fwd_xy.y, -fwd_xy.x, 0.0)).normalized()
    add_bent_card(
        bm,
        uv_layer,
        tag_layer,
        center=center + Vector((0.0, 0.0, 0.10)) + side_xy * rng.uniform(-0.20, 0.20),
        right=right_up,
        up=tilt_up,
        width=pad_w * 0.84,
        height=pad_l * 0.72,
        bend=0.14,
        u_range=u2,
        v_range=v2,
        tag_value=1,
        subdiv_v=1,
        ensure_upward_normal=True,
        desired_normal=Vector((fwd_xy.x * 0.35, fwd_xy.y * 0.35, 0.94)).normalized(),
    )


def build_pine_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    trunk_base_r: float,
    windswept: bool,
    seed: int,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Sculpted gnarled Chinese pine trunk with grounded vertical root flare & bold Huangshan S-curve
    trunk_h = height_m * 0.84
    trunk_pts: List[Vector] = []
    trunk_rads: List[float] = []
    n_seg = 13
    for i in range(n_seg):
        t = i / float(n_seg - 1)
        z = t * trunk_h
        # Smooth ramp s_bend = 0 for i=0,1 so the root base sits 100% flat & grounded on z=0.0
        t_bend = max(0.0, (t - 0.06) / 0.94)
        s_ramp = t_bend * t_bend * (3.0 - 2.0 * t_bend)
        if windswept:
            # Dramatic sweeping S-curve cliffside ridge pine
            x = (math.sin(t_bend * math.pi * 1.55) * 1.55 + (t_bend ** 1.15) * 1.30) * s_ramp
            y = (math.cos(t_bend * math.pi * 1.15) * 0.68 * t_bend) * s_ramp
        else:
            # Stately gnarled mountain pine with graceful organic bend
            x = (math.sin(t_bend * math.pi * 1.25) * 0.72) * s_ramp
            y = (math.cos(t_bend * math.pi * 0.95) * 0.45 * t_bend) * s_ramp
        flare = 1.56 if i == 0 else (1.22 if i == 1 else 1.0)
        rad = max(0.065, trunk_base_r * ((1.0 - 0.80 * t) ** 1.02) * flare)
        trunk_pts.append(Vector((x, y, z)))
        trunk_rads.append(rad)

    add_tapered_tube(bm, uv_layer, tag_layer, trunk_pts, trunk_rads, sides=8, tag_value=0)

    # 2. Bold sweeping horizontal limbs & wide dramatic tiered needle pads
    tiers = 5 if not windswept else 4
    pad_idx = 0
    for tier in range(tiers):
        tier_frac = tier / float(max(1, tiers - 1))
        t_h = (0.33 if not windswept else 0.34) + 0.61 * tier_frac
        base_idx = min(len(trunk_pts) - 1, int(t_h * (len(trunk_pts) - 1)))
        origin = trunk_pts[base_idx].copy()

        # Broad horizontal spread reaching well out toward max_radius_m (dramatic wide umbrella tiers!)
        tier_radius = max_radius_m * (0.94 - 0.22 * tier_frac)
        boughs_in_tier = 4 if tier < tiers - 1 else 3

        for bi in range(boughs_in_tier):
            if windswept:
                # Asymmetric horizontal sweep favoring +X/+Y with one counter-balance limb
                if bi == 0 and tier % 2 == 0:
                    az = math.pi + rng.uniform(-0.45, 0.45)
                else:
                    az = -0.95 + (bi / float(max(1, boughs_in_tier - 1))) * 2.40 + tier * 0.28 + rng.uniform(-0.18, 0.18)
            else:
                az = (bi * 2.0 * math.pi / boughs_in_tier) + tier * 0.86 + rng.uniform(-0.22, 0.22)

            b_len = tier_radius * rng.uniform(0.76, 1.02)
            out_xy = Vector((math.cos(az), math.sin(az), 0.0))
            side_xy = Vector((-out_xy.y, out_xy.x, 0.0))

            # Sweeping horizontal Chinese pine bough: arches gently outward and lifts into wide needle plate
            b_pts = [
                origin,
                origin + out_xy * (b_len * 0.36) + side_xy * rng.uniform(-0.22, 0.22) + Vector((0.0, 0.0, -0.42)),
                origin + out_xy * (b_len * 0.72) + side_xy * rng.uniform(-0.28, 0.28) + Vector((0.0, 0.0, -0.18)),
                origin + out_xy * b_len + Vector((0.0, 0.0, 0.25)),
            ]
            b_r0 = max(0.06, trunk_rads[base_idx] * 0.58)
            b_rads = [b_r0, b_r0 * 0.68, b_r0 * 0.42, 0.035]
            add_tapered_tube(bm, uv_layer, tag_layer, b_pts, b_rads, sides=5, tag_value=0)

            # Broad outer needle plate (2.8-3.8 m wide!)
            pad_w = rng.uniform(2.85, 3.78) * (1.02 - 0.14 * tier_frac)
            pad_l = pad_w * rng.uniform(0.84, 0.96)
            add_pine_pad_cluster(
                bm,
                uv_layer,
                tag_layer,
                center=b_pts[3] + Vector((0.0, 0.0, 0.18)),
                out_dir=out_xy,
                pad_w=pad_w,
                pad_l=pad_l,
                uv_idx_base=pad_idx,
                rng=rng,
            )
            pad_idx += 1

            # Forked side needle pad broadening each horizontal tier into a sweeping cloud terrace
            sub_side = 1.0 if (tier + bi) % 2 == 0 else -1.0
            sub_az = az + sub_side * rng.uniform(0.48, 0.78)
            sub_dir = Vector((math.cos(sub_az), math.sin(sub_az), 0.0))
            sub_tip = b_pts[1] + sub_dir * (b_len * 0.52) + Vector((0.0, 0.0, 0.24))
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [b_pts[1], b_pts[1].lerp(sub_tip, 0.55), sub_tip],
                [b_rads[1] * 0.72, b_rads[1] * 0.44, 0.026],
                sides=4,
                tag_value=0,
            )
            sub_w = rng.uniform(2.55, 3.35) * (1.00 - 0.12 * tier_frac)
            add_pine_pad_cluster(
                bm,
                uv_layer,
                tag_layer,
                center=sub_tip + Vector((0.0, 0.0, 0.20)),
                out_dir=sub_dir,
                pad_w=sub_w,
                pad_l=sub_w * 0.88,
                uv_idx_base=pad_idx,
                rng=rng,
            )
            pad_idx += 1

    # 3. Broad flattened-dome Chinese umbrella crown cap spanning the summit
    apex = trunk_pts[-1] + Vector((0.0, 0.0, height_m * 0.04))
    for k in range(4):
        ang = k * math.pi * 0.5 + 0.35
        cap_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        cap_center = apex + cap_dir * (max_radius_m * 0.36) + Vector((0.0, 0.0, 0.28 * (k % 2)))
        add_pine_pad_cluster(
            bm,
            uv_layer,
            tag_layer,
            center=cap_center,
            out_dir=cap_dir,
            pad_w=rng.uniform(3.05, 3.75),
            pad_l=rng.uniform(2.75, 3.45),
            uv_idx_base=pad_idx + k,
            rng=rng,
        )
    add_domed_pad(
        bm,
        uv_layer,
        tag_layer,
        center=apex + Vector((0.0, 0.0, 0.76)),
        forward=Vector((1.0, 0.25, 0.0)).normalized(),
        width=3.80,
        length=3.60,
        dome_height=0.68,
        pitch_rad=0.0,
        u_range=PINE_BOUGH_UVS[0][0],
        v_range=PINE_BOUGH_UVS[0][1],
        tag_value=1,
        grid_u=2,
        grid_v=2,
    )

    # Normalize exact height [0.0, height_m] and horizontal radius <= 0.96 * max_radius_m
    zs = [v.co.z for v in bm.verts]
    z_min, z_max = min(zs), max(zs)
    z_scale = height_m / max(z_max - z_min, 1e-4)
    for v in bm.verts:
        v.co.z = (v.co.z - z_min) * z_scale
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * 0.96:
        r_scale = (max_radius_m * 0.95) / cur_r
        for v in bm.verts:
            v.co.x *= r_scale
            v.co.y *= r_scale

    # Outward/upward hemispherical normal function for pine pads (LINT-ART-09)
    crown_origin = Vector((trunk_pts[-1].x * 0.4, trunk_pts[-1].y * 0.4, height_m * 0.42))

    def pine_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        hemi = co_m - crown_origin
        hemi.z = max(0.55, hemi.z * 0.75 + height_m * 0.25)
        hemi.normalize()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (fn * 0.55 + hemi * 0.45).normalized()
        if blended.z < 0.25:
            blended = Vector((blended.x, blended.y, 0.45)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac ** 1.45
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.20 + 0.80 * h_frac
        return (r_sway, phase, b_sel, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=pine_leaf_normal,
    )
    tri_count = len(obj.data.polygons)
    print(f"[ART-004] {name}: {tri_count} tris")
    assert tri_count <= 8500, f"{name} exceeded 8,500 tris: {tri_count}"

    create_capsule_collision(f"UCP_{name}_01", radius_m=trunk_base_r * 1.15, height_m=trunk_h * 0.85)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-004 mountain pine FBXs.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260104)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_pine_variant(
        "SM_Tree_Pine_01",
        out_dir / "SM_Tree_Pine_01.fbx",
        height_m=16.0,
        max_radius_m=4.8,
        trunk_base_r=0.52,
        windswept=False,
        seed=args.seed + 1,
    )
    build_pine_variant(
        "SM_Tree_Pine_02",
        out_dir / "SM_Tree_Pine_02.fbx",
        height_m=12.5,
        max_radius_m=5.0,
        trunk_base_r=0.48,
        windswept=True,
        seed=args.seed + 2,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
