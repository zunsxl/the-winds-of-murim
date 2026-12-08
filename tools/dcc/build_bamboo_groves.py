#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-005 Bamboo Groves.

Contract (v0.1.0-technical-spec.md, DEC-042 Family 2 Option B, ART_README.md §3.1):
  - SM_Bamboo_Grove_01.fbx: <= 7,500 tris, H 11.0 m, R <= 2.8 m, UCX_SM_Bamboo_Grove_01_01 (7 vertical stalks)
  - SM_Bamboo_Grove_02.fbx: <= 7,500 tris, H 8.5 m,  R <= 2.4 m, UCX_SM_Bamboo_Grove_02_01 (5 arching stalks)
  - WindWeights.R = quadratic bend ramp (z/H)^2, B = 0 on culms, B = 1 on leaf sprays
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
    create_convex_collision_from_points,
    export_ue5_fbx,
    finalize_render_mesh,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Bamboo_CulmLeaf_D.png (V_blender = 1.0 - V_image)
BAMBOO_CULM_U = (0.01, 0.24)
BAMBOO_CULM_V = (0.01, 0.99)
BAMBOO_LEAF_SPRAYS = [
    ((0.26, 0.99), (0.67, 0.99)),  # Spray 1 (top)
    ((0.26, 0.99), (0.34, 0.65)),  # Spray 2 (mid)
    ((0.26, 0.99), (0.01, 0.32)),  # Spray 3 (lower)
]


def build_bamboo_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    num_stalks: int,
    arch_strength: float,
    seed: int,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    stalk_bases: List[Tuple[float, float]] = []
    for s_idx in range(num_stalks):
        if s_idx == 0:
            bx, by = 0.0, 0.0
        else:
            ang = 2.0 * math.pi * (s_idx - 1) / float(num_stalks - 1) + rng.uniform(-0.22, 0.22)
            rad = rng.uniform(0.32, 0.72) * (max_radius_m * 0.42)
            bx, by = math.cos(ang) * rad, math.sin(ang) * rad
        stalk_bases.append((bx, by))

        stalk_h = height_m * (1.0 if s_idx == 0 else rng.uniform(0.78, 0.98))
        lean_ang = math.atan2(by, bx) if (bx != 0.0 or by != 0.0) else rng.uniform(0.0, 2.0 * math.pi)
        lean_dist = arch_strength * (0.65 + 0.55 * (s_idx / float(max(1, num_stalks))))

        pts: List[Vector] = []
        rads: List[float] = []
        n_nodes = 10
        base_r = rng.uniform(0.055, 0.075)
        for ni in range(n_nodes):
            t = ni / float(n_nodes - 1)
            # Graceful parabolic bend toward tip
            bend = (t ** 2.1) * lean_dist
            x = bx + math.cos(lean_ang) * bend
            y = by + math.sin(lean_ang) * bend
            z = t * stalk_h
            pts.append(Vector((x, y, z)))
            rads.append(max(0.015, base_r * (1.0 - 0.72 * t)))

        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            pts,
            rads,
            sides=6,
            u_range=BAMBOO_CULM_U,
            v_range=BAMBOO_CULM_V,
            tag_value=0,
        )

        # Slender lance-leaf sprays along upper 55% of each stalk
        for ni in range(4, n_nodes):
            anchor = pts[ni]
            t_node = ni / float(n_nodes - 1)
            spray_count = 3 if ni >= n_nodes - 3 else 2
            for sp in range(spray_count):
                s_az = lean_ang + (sp * 2.15) + ni * 0.9 + rng.uniform(-0.3, 0.3)
                out_dir = Vector((math.cos(s_az), math.sin(s_az), -0.18)).normalized()
                right_dir = Vector((-math.sin(s_az), math.cos(s_az), 0.0))
                up_dir = (out_dir * 0.82 + Vector((0.0, 0.0, 0.57))).normalized()

                card_w = rng.uniform(0.85, 1.35)
                card_h = rng.uniform(0.95, 1.55)
                center = anchor + out_dir * (card_h * 0.42)
                spray_idx = 0 if t_node > 0.80 else (1 if t_node > 0.60 else 2)
                u_rng, v_rng = BAMBOO_LEAF_SPRAYS[spray_idx]
                add_bent_card(
                    bm,
                    uv_layer,
                    tag_layer,
                    center=center,
                    right=right_dir,
                    up=up_dir,
                    width=card_w,
                    height=card_h,
                    bend=0.22,
                    u_range=u_rng,
                    v_range=v_rng,
                    tag_value=1,
                    subdiv_v=2,
                )

    # Normalize exact vertical span [0, height_m] and horizontal radius <= 0.96 * max_radius_m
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
        # Quadratic bend ramp per ART-005 contract
        r_sway = h_frac * h_frac
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.20 + 0.80 * h_frac
        return (r_sway, phase, b_sel, ao)

    finalize_render_mesh(
        bm,
        name,
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
    )

    # Convex UCX_ collision cylinder enclosing the bamboo stalk cluster base
    hull_pts = []
    hull_r = max(0.55, max_radius_m * 0.36)
    for z in (0.0, height_m * 0.72):
        for k in range(8):
            a = 2.0 * math.pi * k / 8.0
            hull_pts.append((math.cos(a) * hull_r, math.sin(a) * hull_r, z))
    create_convex_collision_from_points(f"UCX_{name}_01", hull_pts)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-005 bamboo grove FBXs.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260105)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_bamboo_variant(
        "SM_Bamboo_Grove_01",
        out_dir / "SM_Bamboo_Grove_01.fbx",
        height_m=11.0,
        max_radius_m=2.8,
        num_stalks=7,
        arch_strength=0.95,
        seed=args.seed + 1,
    )
    build_bamboo_variant(
        "SM_Bamboo_Grove_02",
        out_dir / "SM_Bamboo_Grove_02.fbx",
        height_m=8.5,
        max_radius_m=2.4,
        num_stalks=5,
        arch_strength=1.45,
        seed=args.seed + 2,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
