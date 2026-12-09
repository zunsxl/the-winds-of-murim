#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-006 Valley Groundcover & Understory (DEC-045 Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-042 Family 2 Option B, ART_README.md §3.1):
  - SM_Groundcover_Grass_01.fbx: <= 320 tris, H 0.45 m, R <= 0.65 m, no collision
  - SM_Groundcover_Reed_01.fbx:  <= 420 tris, H 1.45 m, R <= 0.85 m, no collision
  - SM_Groundcover_Shrub_01.fbx: <= 850 tris, H 1.15 m, R <= 1.35 m, no collision

Remediation craft (AR-P0-01, AR-P0-02, LINT-ART-09):
  - Cohesive low tufted upright-to-gently-arching meadow blade cluster (zero cabbage domes).
  - Solidly grounded base contact at z=0.0 m across grass, reeds, and understory shrub (zero undercut).
  - Strict upward hemispherical normals (mean normal.z > 0.65, 0% < 0.0) + grounded root AO in WindWeights.A (0->1).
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
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Groundcover_Atlas_D.png (V_blender = 1.0 - V_image)
UV_REED = ((0.01, 0.49), (0.51, 0.99))        # TL
UV_GRASS = ((0.01, 0.49), (0.01, 0.49))       # BL
UV_SHRUB_UPPER = ((0.51, 0.99), (0.51, 0.99)) # TR
UV_SHRUB_LOWER = ((0.51, 0.99), (0.01, 0.49)) # BR


def build_tufted_grass(output_path: Path, seed: int) -> None:
    """Cohesive low tufted upright-to-gently-arching meadow grass cluster (H=0.45 m, R<=0.65 m, <=320 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.45
    max_radius_m = 0.65

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Tightly interlocked natural meadow tuft: 1 rich central clump + 4 closely nestled satellite tufts
    tuft_centers = [
        (0.0, 0.0, 1.00, 6),
        (0.15, 0.10, 0.88, 4),
        (-0.14, 0.12, 0.86, 4),
        (-0.12, -0.15, 0.90, 4),
        (0.14, -0.13, 0.84, 4),
    ]  # 22 cards * 8 tris = 176 tris (<= 320)
    for t_idx, (tx, ty, h_mult, cards_in_tuft) in enumerate(tuft_centers):
        for ci in range(cards_in_tuft):
            ang = (ci * math.pi / float(cards_in_tuft)) + t_idx * 0.62 + rng.uniform(-0.20, 0.20)
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tilt = rng.uniform(0.16, 0.38)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

            c_h = height_m * h_mult * rng.uniform(0.82, 1.02)
            c_w = rng.uniform(0.36, 0.54)
            base = Vector((tx + rng.uniform(-0.04, 0.04), ty + rng.uniform(-0.04, 0.04), 0.0))
            center = base + up_dir * (c_h * 0.48)

            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=center,
                right=right_dir,
                up=up_dir,
                width=c_w,
                height=c_h,
                bend=rng.uniform(0.015, 0.036),
                u_range=UV_GRASS[0],
                v_range=UV_GRASS[1],
                tag_value=1,
                subdiv_v=2,
                ensure_upward_normal=True,
                desired_normal=Vector((out_dir.x * 0.35, out_dir.y * 0.35, 0.94)).normalized(),
            )

    _finalize_groundcover(bm, "SM_Groundcover_Grass_01", output_path, height_m, max_radius_m, 320, normal_up_bias=0.88)


def build_riverside_reeds(output_path: Path, seed: int) -> None:
    """Slender upright-to-gently-swaying stream-bank reed cluster (H=1.45 m, R<=0.85 m, <=420 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 1.45
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    num_cards = 22  # 22 * 8 = 176 tris (<= 420)
    for i in range(num_cards):
        ang = (i * 2.0 * math.pi / num_cards) + rng.uniform(-0.18, 0.18)
        ring_r = (0.0 if i < 4 else rng.uniform(0.10, 0.48)) * max_radius_m
        bx = math.cos(ang) * ring_r
        by = math.sin(ang) * ring_r

        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.08, 0.28)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

        c_h = height_m * (1.0 if i == 0 else rng.uniform(0.76, 0.98))
        c_w = rng.uniform(0.48, 0.72)
        center = Vector((bx, by, 0.0)) + up_dir * (c_h * 0.49)

        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=center,
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.025, 0.055),
            u_range=UV_REED[0],
            v_range=UV_REED[1],
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.30, out_dir.y * 0.30, 0.95)).normalized(),
        )

    _finalize_groundcover(bm, "SM_Groundcover_Reed_01", output_path, height_m, max_radius_m, 420, normal_up_bias=0.84)


def build_mountain_shrub(output_path: Path, seed: int) -> None:
    """Solidly grounded mountain understory shrub & fern cluster (H=1.15 m, R<=1.35 m, <=850 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 1.15
    max_radius_m = 1.35

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # ALL shrub & fern frond cards root directly on ground (z = 0.0) across a broad grounded base
    # so the shrub sits solidly in the earth from side orthographic and -35/-55 deg views (zero floating undercut!).
    # 1. Core upright woody shrub fronds (14 cards rooted near center)
    for i in range(14):
        ang = (i * 2.0 * math.pi / 14.0) + rng.uniform(-0.22, 0.22)
        ring_r = (0.04 if i < 3 else rng.uniform(0.10, 0.34)) * max_radius_m
        bx, by = math.cos(ang) * ring_r, math.sin(ang) * ring_r
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.14, 0.38)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

        c_h = height_m * (1.0 if i == 0 else rng.uniform(0.80, 0.98))
        c_w = rng.uniform(0.95, 1.35)
        # Anchor bottom edge directly on z = 0.0
        center = Vector((bx, by, 0.0)) + up_dir * (c_h * 0.50)
        u_rng, v_rng = UV_SHRUB_UPPER if i % 3 != 0 else UV_SHRUB_LOWER
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=center,
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.04, 0.075),
            u_range=u_rng,
            v_range=v_rng,
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.42, out_dir.y * 0.42, 0.91)).normalized(),
        )

    # 2. Outer grounded skirt of lower woody & fern fronds (16 cards rooted at z=0.0, splaying outward)
    for i in range(16):
        ang = (i * 2.0 * math.pi / 16.0) + 0.19 + rng.uniform(-0.18, 0.18)
        ring_r = rng.uniform(0.22, 0.50) * max_radius_m
        bx, by = math.cos(ang) * ring_r, math.sin(ang) * ring_r
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.42, 0.72)  # Graceful outward splay starting right on the ground
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

        c_h = height_m * rng.uniform(0.58, 0.84)
        c_w = rng.uniform(0.85, 1.25)
        center = Vector((bx, by, 0.0)) + up_dir * (c_h * 0.48)
        u_rng, v_rng = UV_SHRUB_LOWER if i % 2 == 0 else UV_SHRUB_UPPER
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=center,
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.05, 0.085),
            u_range=u_rng,
            v_range=v_rng,
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.48, out_dir.y * 0.48, 0.88)).normalized(),
        )

    _finalize_groundcover(bm, "SM_Groundcover_Shrub_01", output_path, height_m, max_radius_m, 850, normal_up_bias=0.76)


def _finalize_groundcover(
    bm: bmesh.types.BMesh,
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    max_tris: int,
    normal_up_bias: float,
) -> None:
    # Clamp any slight negative base overhang cleanly to z=0.0 before normalizing height
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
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

    def gc_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x / max(max_radius_m, 0.1), co_m.y / max(max_radius_m, 0.1), 0.0))
        dome = (radial * (1.0 - normal_up_bias) + Vector((0.0, 0.0, normal_up_bias))).normalized()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (dome * 0.78 + fn * 0.22).normalized()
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
    parser = argparse.ArgumentParser(description="Build ART-006 groundcover FBXs.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260106)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_tufted_grass(out_dir / "SM_Groundcover_Grass_01.fbx", seed=args.seed + 1)
    build_riverside_reeds(out_dir / "SM_Groundcover_Reed_01.fbx", seed=args.seed + 2)
    build_mountain_shrub(out_dir / "SM_Groundcover_Shrub_01.fbx", seed=args.seed + 3)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
