#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-003 Deciduous Broad-Leaf Trees.

Contract (v0.1.0-technical-spec.md, DEC-042 Family 2 Option B, ART_README.md §3.1):
  - SM_Tree_Deciduous_01.fbx: <= 9,500 tris, H 14.0 m, R <= 6.5 m, UCP_SM_Tree_Deciduous_01_01 (broad spreading)
  - SM_Tree_Deciduous_02.fbx: <= 9,500 tris, H 11.5 m, R <= 5.2 m, UCP_SM_Tree_Deciduous_02_01 (slender upright)
  - SM_Tree_Deciduous_03.fbx: <= 9,500 tris, H 10.5 m, R <= 5.5 m, UCP_SM_Tree_Deciduous_03_01 (Spring flowering)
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
    add_tapered_tube,
    create_capsule_collision,
    export_ue5_fbx,
    finalize_render_mesh,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Leaf_Deciduous_D.png (V_blender = 1.0 - V_image)
DECIDUOUS_GREEN_UVS = [
    ((0.01, 0.49), (0.51, 0.99)),  # Sprig 1 (TL)
    ((0.51, 0.99), (0.51, 0.99)),  # Sprig 2 (TR)
    ((0.01, 0.49), (0.01, 0.49)),  # Sprig 3 (BL)
]
DECIDUOUS_BLOSSOM_UV = ((0.51, 0.99), (0.01, 0.49))  # Spring Peach Blossom (BR)


def build_deciduous_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    trunk_base_r: float,
    num_primary_branches: int,
    canopy_start_frac: float,
    spread_bias: float,
    is_flowering: bool,
    seed: int,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Sculpted organic trunk (z=0 up to ~0.72 * height_m)
    trunk_h = height_m * 0.72
    trunk_pts: List[Vector] = []
    trunk_rads: List[float] = []
    n_seg = 9
    lean_x = rng.uniform(-0.25, 0.25)
    lean_y = rng.uniform(-0.25, 0.25)
    for i in range(n_seg):
        t = i / float(n_seg - 1)
        z = t * trunk_h
        sway = math.sin(t * math.pi * 1.3) * 0.35
        x = lean_x * t + sway * 0.6
        y = lean_y * t + math.cos(t * math.pi) * 0.15 * t
        # Root flare at base
        flare = 1.45 if i == 0 else (1.12 if i == 1 else 1.0)
        rad = max(0.06, trunk_base_r * ((1.0 - 0.78 * t) ** 1.1) * flare)
        trunk_pts.append(Vector((x, y, z)))
        trunk_rads.append(rad)

    add_tapered_tube(bm, uv_layer, tag_layer, trunk_pts, trunk_rads, sides=9, tag_value=0)

    # 2. Primary & secondary boughs radiating into crown
    canopy_centers: List[Tuple[Vector, float]] = []
    for b_idx in range(num_primary_branches):
        t_attach = canopy_start_frac + (0.94 - canopy_start_frac) * (b_idx / float(max(1, num_primary_branches - 1)))
        base_idx = min(len(trunk_pts) - 1, int(t_attach * (len(trunk_pts) - 1)))
        origin = trunk_pts[base_idx].copy()
        az = (b_idx * 2.399963) + rng.uniform(-0.25, 0.25)  # Golden angle distribution
        b_len = max_radius_m * spread_bias * (0.48 + 0.42 * math.sin(t_attach * math.pi))
        rise = height_m * (0.16 + 0.14 * (1.0 - t_attach))

        b_pts = []
        b_rads = []
        start_r = trunk_rads[base_idx] * 0.62
        for s in range(5):
            st = s / 4.0
            r_xy = b_len * st
            z_off = rise * (st ** 0.85) + 0.35 * math.sin(st * math.pi)
            p = origin + Vector((math.cos(az) * r_xy, math.sin(az) * r_xy, z_off))
            b_pts.append(p)
            b_rads.append(max(0.035, start_r * (1.0 - 0.78 * st)))

        add_tapered_tube(bm, uv_layer, tag_layer, b_pts, b_rads, sides=6, tag_value=0)
        canopy_centers.append((b_pts[-1], b_len * 0.48))
        canopy_centers.append((b_pts[2], b_len * 0.38))

        # Two secondary sub-branches per primary branch
        for sub_side in (-1.0, 1.0):
            s_origin = b_pts[2].copy()
            s_az = az + sub_side * rng.uniform(0.45, 0.80)
            s_len = b_len * rng.uniform(0.42, 0.58)
            s_pts = [
                s_origin,
                s_origin + Vector((math.cos(s_az) * s_len * 0.5, math.sin(s_az) * s_len * 0.5, rise * 0.35)),
                s_origin + Vector((math.cos(s_az) * s_len, math.sin(s_az) * s_len, rise * 0.55)),
            ]
            s_rads = [b_rads[2] * 0.68, b_rads[2] * 0.42, 0.025]
            add_tapered_tube(bm, uv_layer, tag_layer, s_pts, s_rads, sides=5, tag_value=0)
            canopy_centers.append((s_pts[-1], s_len * 0.62))

    # Crown apex cluster so exact height reaches height_m
    apex_pt = Vector((lean_x * 0.8, lean_y * 0.8, height_m * 0.88))
    canopy_centers.append((apex_pt, max_radius_m * 0.36))

    # 3. Sculpted Painterly Botanical foliage card clusters (crossed arched cards)
    cards_per_cluster = 6
    for c_idx, (c_pos, c_rad) in enumerate(canopy_centers):
        for k in range(cards_per_cluster):
            az = (k * 2.0 * math.pi / cards_per_cluster) + rng.uniform(-0.3, 0.3) + c_idx * 0.4
            elev = rng.uniform(-0.35, 0.55)
            offset = Vector((
                math.cos(az) * c_rad * rng.uniform(0.25, 0.85),
                math.sin(az) * c_rad * rng.uniform(0.25, 0.85),
                elev * c_rad * 0.55,
            ))
            pos = c_pos + offset
            # Clamp inside contracted canopy envelope
            r_xy = math.hypot(pos.x, pos.y)
            limit_r = max_radius_m * 0.86
            if r_xy > limit_r:
                pos.x *= limit_r / r_xy
                pos.y *= limit_r / r_xy
            pos.z = max(height_m * 0.24, min(height_m * 0.94, pos.z))

            # Card orientation tilted outward for strong sunlit/shadow grouping from angled top-down view
            out_dir = Vector((pos.x, pos.y, 0.4)).normalized()
            side_dir = out_dir.cross(Vector((0.0, 0.0, 1.0)))
            if side_dir.length < 1e-4:
                side_dir = Vector((1.0, 0.0, 0.0))
            side_dir.normalize()
            up_dir = (Vector((0.0, 0.0, 1.0)) * 0.72 + out_dir * 0.45).normalized()
            right_dir = up_dir.cross(out_dir).normalized()

            w = rng.uniform(1.5, 2.35) * (max_radius_m / 6.0)
            h = rng.uniform(1.4, 2.2) * (max_radius_m / 6.0)
            bend = rng.uniform(0.18, 0.32)

            if is_flowering and (c_idx + k) % 3 == 0:
                u_rng, v_rng = DECIDUOUS_BLOSSOM_UV
            else:
                u_rng, v_rng = DECIDUOUS_GREEN_UVS[(c_idx + k) % len(DECIDUOUS_GREEN_UVS)]

            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=pos,
                right=right_dir,
                up=up_dir,
                width=w,
                height=h,
                bend=bend,
                u_range=u_rng,
                v_range=v_rng,
                tag_value=1,
                subdiv_v=2,
            )

    # Normalize exact vertical span to [0.0, height_m] and horizontal radius <= 0.96 * max_radius_m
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

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac ** 1.35
        # Deterministic per-branch phase from XY angle
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.15 + 0.85 * h_frac
        return (r_sway, phase, b_sel, ao)

    finalize_render_mesh(
        bm,
        name,
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
    )
    create_capsule_collision(f"UCP_{name}_01", radius_m=trunk_base_r * 1.15, height_m=trunk_h * 0.85)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-003 deciduous tree FBXs.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260103)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_deciduous_variant(
        "SM_Tree_Deciduous_01",
        out_dir / "SM_Tree_Deciduous_01.fbx",
        height_m=14.0,
        max_radius_m=6.5,
        trunk_base_r=0.52,
        num_primary_branches=9,
        canopy_start_frac=0.38,
        spread_bias=0.92,
        is_flowering=False,
        seed=args.seed + 1,
    )
    build_deciduous_variant(
        "SM_Tree_Deciduous_02",
        out_dir / "SM_Tree_Deciduous_02.fbx",
        height_m=11.5,
        max_radius_m=5.2,
        trunk_base_r=0.38,
        num_primary_branches=8,
        canopy_start_frac=0.42,
        spread_bias=0.82,
        is_flowering=False,
        seed=args.seed + 2,
    )
    build_deciduous_variant(
        "SM_Tree_Deciduous_03",
        out_dir / "SM_Tree_Deciduous_03.fbx",
        height_m=10.5,
        max_radius_m=5.5,
        trunk_base_r=0.40,
        num_primary_branches=8,
        canopy_start_frac=0.34,
        spread_bias=0.88,
        is_flowering=True,
        seed=args.seed + 3,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
