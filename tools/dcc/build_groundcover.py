#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-006 Valley Groundcover & Understory.

Contract (v0.1.0-technical-spec.md, DEC-042 Family 2 Option B, ART_README.md §3.1):
  - SM_Groundcover_Grass_01.fbx: <= 320 tris, H 0.65 m, R <= 0.90 m, no collision
  - SM_Groundcover_Reed_01.fbx:  <= 420 tris, H 1.45 m, R <= 0.85 m, no collision
  - SM_Groundcover_Shrub_01.fbx: <= 850 tris, H 1.20 m, R <= 1.35 m, no collision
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
    export_ue5_fbx,
    finalize_render_mesh,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Groundcover_Atlas_D.png (V_blender = 1.0 - V_image)
UV_REED = ((0.01, 0.49), (0.51, 0.99))        # TL
UV_GRASS = ((0.01, 0.49), (0.01, 0.49))       # BL
UV_SHRUB_UPPER = ((0.51, 0.99), (0.51, 0.99)) # TR
UV_SHRUB_LOWER = ((0.51, 0.99), (0.01, 0.49)) # BR


def build_crossed_clump(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    num_cards: int,
    uv_regions: List[Tuple[Tuple[float, float], Tuple[float, float]]],
    card_w_range: Tuple[float, float],
    tilt_range: Tuple[float, float],
    seed: int,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    for i in range(num_cards):
        ang = (i * math.pi * 2.0 / num_cards) + rng.uniform(-0.18, 0.18)
        ring_r = (0.0 if i < 2 else rng.uniform(0.15, 0.48)) * max_radius_m
        bx = math.cos(ang) * ring_r
        by = math.sin(ang) * ring_r

        c_h = height_m * (1.0 if i == 0 else rng.uniform(0.72, 0.98))
        c_w = rng.uniform(card_w_range[0], card_w_range[1])
        tilt = rng.uniform(tilt_range[0], tilt_range[1])

        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((-math.sin(ang), math.cos(ang), 0.0))
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
        center = Vector((bx, by, 0.0)) + up_dir * (c_h * 0.5)

        u_rng, v_rng = uv_regions[i % len(uv_regions)]
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=center,
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.06, 0.14),
            u_range=u_rng,
            v_range=v_rng,
            tag_value=1,
            subdiv_v=2,
        )

    # Normalize exact height [0.0, height_m] and horizontal radius <= 0.95 * max_radius_m
    zs = [v.co.z for v in bm.verts]
    z_min, z_max = min(zs), max(zs)
    z_scale = height_m / max(z_max - z_min, 1e-4)
    for v in bm.verts:
        v.co.z = (v.co.z - z_min) * z_scale
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * 0.95:
        r_scale = (max_radius_m * 0.94) / cur_r
        for v in bm.verts:
            v.co.x *= r_scale
            v.co.y *= r_scale

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac ** 1.4
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.25 + 0.75 * h_frac
        return (r_sway, phase, b_sel, ao)

    finalize_render_mesh(
        bm,
        name,
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
    )
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-006 groundcover FBXs.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260106)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    # 8 tris per card (subdiv_v=2 -> 2x2 quads = 8 tris):
    # Grass: 14 cards = 112 tris (<= 320)
    build_crossed_clump(
        "SM_Groundcover_Grass_01",
        out_dir / "SM_Groundcover_Grass_01.fbx",
        height_m=0.65,
        max_radius_m=0.90,
        num_cards=14,
        uv_regions=[UV_GRASS],
        card_w_range=(0.45, 0.72),
        tilt_range=(0.08, 0.32),
        seed=args.seed + 1,
    )
    # Reed: 16 cards = 128 tris (<= 420)
    build_crossed_clump(
        "SM_Groundcover_Reed_01",
        out_dir / "SM_Groundcover_Reed_01.fbx",
        height_m=1.45,
        max_radius_m=0.85,
        num_cards=16,
        uv_regions=[UV_REED],
        card_w_range=(0.42, 0.65),
        tilt_range=(0.04, 0.22),
        seed=args.seed + 2,
    )
    # Shrub: 26 cards = 208 tris (<= 850)
    build_crossed_clump(
        "SM_Groundcover_Shrub_01",
        out_dir / "SM_Groundcover_Shrub_01.fbx",
        height_m=1.20,
        max_radius_m=1.35,
        num_cards=26,
        uv_regions=[UV_SHRUB_UPPER, UV_SHRUB_LOWER],
        card_w_range=(0.75, 1.15),
        tilt_range=(0.22, 0.62),
        seed=args.seed + 3,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
