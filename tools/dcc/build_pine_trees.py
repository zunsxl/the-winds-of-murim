#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-004 Mountain Evergreen / Pine Trees.

Contract (v0.1.0-technical-spec.md, DEC-042 Family 2 Option B, ART_README.md §3.1):
  - SM_Tree_Pine_01.fbx: <= 8,500 tris, H 16.0 m, R <= 4.8 m, UCP_SM_Tree_Pine_01_01 (tall layered pine)
  - SM_Tree_Pine_02.fbx: <= 8,500 tris, H 12.5 m, R <= 5.0 m, UCP_SM_Tree_Pine_02_01 (windswept ridge pine)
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

# ArtSource/ART_README.md §3.1 T_Leaf_Pine_D.png 2x2 grid
PINE_BOUGH_UVS = [
    ((0.01, 0.49), (0.51, 0.99)),
    ((0.51, 0.99), (0.51, 0.99)),
    ((0.01, 0.49), (0.01, 0.49)),
    ((0.51, 0.99), (0.01, 0.49)),
]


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

    # 1. Gnarled Chinese mountain pine trunk
    trunk_h = height_m * 0.92
    trunk_pts: List[Vector] = []
    trunk_rads: List[float] = []
    n_seg = 11
    for i in range(n_seg):
        t = i / float(n_seg - 1)
        z = t * trunk_h
        if windswept:
            # Dramatic S-curve wind-sculpted ridge trunk
            x = math.sin(t * math.pi * 1.45) * 1.15 + t * 0.85
            y = math.cos(t * math.pi * 1.1) * 0.45 * t
        else:
            x = math.sin(t * math.pi * 1.2) * 0.35
            y = math.cos(t * math.pi * 0.9) * 0.25 * t
        flare = 1.4 if i == 0 else 1.0
        rad = max(0.05, trunk_base_r * ((1.0 - 0.84 * t) ** 1.05) * flare)
        trunk_pts.append(Vector((x, y, z)))
        trunk_rads.append(rad)

    add_tapered_tube(bm, uv_layer, tag_layer, trunk_pts, trunk_rads, sides=8, tag_value=0)

    # 2. Bold layered horizontal boughs & needle pads
    tiers = 6 if not windswept else 5
    for tier in range(tiers):
        t_h = 0.34 + 0.60 * (tier / float(max(1, tiers - 1)))
        base_idx = min(len(trunk_pts) - 1, int(t_h * (len(trunk_pts) - 1)))
        origin = trunk_pts[base_idx].copy()
        tier_radius = max_radius_m * (0.92 - 0.48 * (tier / float(tiers)))
        boughs_in_tier = 4 if tier < tiers - 1 else 3

        for bi in range(boughs_in_tier):
            if windswept:
                # Bias boughs downwind (+X/+Y) for unmistakable ridge pine silhouette
                az = -0.75 + (bi / float(max(1, boughs_in_tier - 1))) * 2.2 + rng.uniform(-0.22, 0.22)
            else:
                az = (bi * 2.0 * math.pi / boughs_in_tier) + tier * 0.72 + rng.uniform(-0.2, 0.2)

            b_len = tier_radius * rng.uniform(0.75, 1.0)
            b_pts = [
                origin,
                origin + Vector((math.cos(az) * b_len * 0.52, math.sin(az) * b_len * 0.52, -0.25)),
                origin + Vector((math.cos(az) * b_len, math.sin(az) * b_len, 0.18)),
            ]
            b_rads = [trunk_rads[base_idx] * 0.52, trunk_rads[base_idx] * 0.30, 0.03]
            add_tapered_tube(bm, uv_layer, tag_layer, b_pts, b_rads, sides=5, tag_value=0)

            # Layered horizontal needle pads along outer bough (great for Winter upper-bough snow dusting)
            for p_idx, pad_t in enumerate((0.55, 0.85, 1.0)):
                pad_pos = b_pts[0].lerp(b_pts[2], pad_t) + Vector((0.0, 0.0, 0.15 + 0.12 * p_idx))
                out_dir = Vector((math.cos(az), math.sin(az), 0.0)).normalized()
                side_dir = Vector((-out_dir.y, out_dir.x, 0.0))
                # Two crossed horizontal/slightly pitched bough pads
                for tilt in (-0.18, 0.22):
                    up_dir = (out_dir * 0.92 + Vector((0.0, 0.0, 0.38 + tilt))).normalized()
                    right_dir = side_dir
                    w = (1.55 + 0.55 * (1.0 - tier / float(tiers))) * (0.85 + 0.25 * pad_t)
                    h = w * 0.88
                    u_rng, v_rng = PINE_BOUGH_UVS[(tier + bi + p_idx) % len(PINE_BOUGH_UVS)]
                    add_bent_card(
                        bm,
                        uv_layer,
                        tag_layer,
                        center=pad_pos,
                        right=right_dir,
                        up=up_dir,
                        width=w,
                        height=h,
                        bend=0.22,
                        u_range=u_rng,
                        v_range=v_rng,
                        tag_value=1,
                        subdiv_v=2,
                    )

    # Crown cap pads at apex
    apex = trunk_pts[-1] + Vector((0.0, 0.0, height_m * 0.06))
    for k in range(4):
        ang = k * math.pi * 0.5
        right_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        up_dir = Vector((-math.sin(ang) * 0.85, math.cos(ang) * 0.85, 0.52)).normalized()
        u_rng, v_rng = PINE_BOUGH_UVS[k]
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=apex,
            right=right_dir,
            up=up_dir,
            width=2.1,
            height=1.9,
            bend=0.24,
            u_range=u_rng,
            v_range=v_rng,
            tag_value=1,
            subdiv_v=2,
        )

    # Normalize exact height and radius bounds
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
        r_sway = h_frac ** 1.45
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.18 + 0.82 * h_frac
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
        trunk_base_r=0.45,
        windswept=False,
        seed=args.seed + 1,
    )
    build_pine_variant(
        "SM_Tree_Pine_02",
        out_dir / "SM_Tree_Pine_02.fbx",
        height_m=12.5,
        max_radius_m=5.0,
        trunk_base_r=0.42,
        windswept=True,
        seed=args.seed + 2,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
