#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-006 Valley Groundcover & Understory (DEC-045 Wave 2A Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-042 Family 2 Option B, VR-P0-05):
  - SM_Groundcover_Grass_01.fbx: <= 320 tris, H 0.45 m, R <= 0.65 m, no collision
  - SM_Groundcover_Reed_01.fbx:  <= 420 tris, H 1.45 m, R <= 0.85 m, no collision
  - SM_Groundcover_Shrub_01.fbx: <= 850 tris, H 1.15 m, R <= 1.35 m, no collision

Wave 2A Remediation craft (VR-P0-05, LINT-ART-09):
  - SM_Groundcover_Grass_01: Slender upright-to-gracefully-arching wild meadow grass blade tufts
    (uneven organic tuft heights 0.25-0.45 m, crisp narrow fanned cards — NEVER dome or cotton-ball shapes!).
  - SM_Groundcover_Reed_01: Slender upright waterside reed sheaves showcasing feathery golden plumes.
  - SM_Groundcover_Shrub_01: Asymmetric solidly-grounded mountain fern & woody shrub understory.
  - Strict upward hemispherical normals (LINT-ART-09: mean_nz > 0.60, 0% < 0.0) + grounded root AO
    in WindWeights.A (0.0 at z=0 base -> 1.0 at tips).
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
    """Slender upright-to-gently-arching wild meadow grass blade tufts (H=0.45 m, R<=0.65 m, <=320 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.45
    max_radius_m = 0.65

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Cohesive organic wild-meadow grass clump: 1 lush upright center + 3 closely nestled asymmetric blade fans
    # (eliminates separated X-cross islands from -55 deg while staying airy & upright — NEVER a cotton ball!)
    tuft_specs = [
        ( 0.00,  0.00, 1.00, 7),  # Primary tall slender central blade sheaf
        ( 0.14,  0.09, 0.86, 5),  # Closely nestled NE blade fan
        (-0.13,  0.11, 0.78, 5),  # Shorter NW blade fan
        (-0.08, -0.14, 0.90, 5),  # South-west arching blade fan
    ]  # 22 cards * 8 tris = 176 tris (<= 320, cohesive & spiky!)

    for t_idx, (tx, ty, h_mult, cards_in_tuft) in enumerate(tuft_specs):
        for ci in range(cards_in_tuft):
            ang = (ci * 2.0 * math.pi / float(cards_in_tuft)) + t_idx * 0.72 + rng.uniform(-0.26, 0.26)
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))

            # Crisp upright blade stance (0.08..0.28 rad) with graceful natural tip arch (ZERO flat dome!)
            tilt = rng.uniform(0.08, 0.28)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

            c_h = height_m * h_mult * (1.0 if (t_idx == 0 and ci == 0) else rng.uniform(0.70, 1.00))
            c_w = rng.uniform(0.32, 0.46)
            base = Vector((tx + rng.uniform(-0.05, 0.05), ty + rng.uniform(-0.05, 0.05), 0.0))
            center = base + up_dir * (c_h * 0.50)

            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=center,
                right=right_dir,
                up=up_dir,
                width=c_w,
                height=c_h,
                bend=rng.uniform(0.028, 0.056),
                u_range=UV_GRASS[0],
                v_range=UV_GRASS[1],
                tag_value=1,
                subdiv_v=2,
                ensure_upward_normal=True,
                desired_normal=Vector((out_dir.x * 0.34, out_dir.y * 0.34, 0.94)).normalized(),
            )

    _finalize_groundcover(bm, "SM_Groundcover_Grass_01", output_path, height_m, max_radius_m, 320, normal_up_bias=0.86)


def build_riverside_reeds(output_path: Path, seed: int) -> None:
    """Slender upright-to-gently-swaying stream-bank reed sheaves (H=1.45 m, R<=0.85 m, <=420 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 1.45
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Full-360 organic waterside reed cluster (22 cards * 8 = 176 tris <= 420; full silhouette from all angles!)
    sheaves = [
        ( 0.00,  0.00, 1.00, 8),
        ( 0.20, -0.14, 0.88, 5),
        (-0.18,  0.16, 0.82, 5),
        ( 0.12,  0.22, 0.76, 4),
    ]
    for s_idx, (sx, sy, h_mult, n_cards) in enumerate(sheaves):
        for ci in range(n_cards):
            # Full 2*pi distribution across azimuths so top-down -55 deg never reads as a narrow stripe!
            ang = (ci * 2.0 * math.pi / float(n_cards)) + s_idx * 0.85 + rng.uniform(-0.24, 0.24)
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tilt = rng.uniform(0.06, 0.22)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

            c_h = height_m * h_mult * (1.0 if (s_idx == 0 and ci == 0) else rng.uniform(0.74, 0.98))
            c_w = rng.uniform(0.42, 0.62)
            base = Vector((sx + rng.uniform(-0.08, 0.08), sy + rng.uniform(-0.08, 0.08), 0.0))
            center = base + up_dir * (c_h * 0.50)

            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=center,
                right=right_dir,
                up=up_dir,
                width=c_w,
                height=c_h,
                bend=rng.uniform(0.030, 0.065),
                u_range=UV_REED[0],
                v_range=UV_REED[1],
                tag_value=1,
                subdiv_v=2,
                ensure_upward_normal=True,
                desired_normal=Vector((out_dir.x * 0.28, out_dir.y * 0.28, 0.96)).normalized(),
            )

    _finalize_groundcover(bm, "SM_Groundcover_Reed_01", output_path, height_m, max_radius_m, 420, normal_up_bias=0.84)


def build_mountain_shrub(output_path: Path, seed: int) -> None:
    """Asymmetric solidly-grounded mountain understory fern & woody shrub cluster (H=1.15 m, R<=1.35 m, <=850 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 1.15
    max_radius_m = 1.35

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # ALL shrub & fern frond cards root directly on ground (z = 0.0) with natural asymmetric height variation
    # 0. Central heart crown fronds (4 upright crossed cards closing the top-down -55 deg center cleanly!)
    for i in range(4):
        ang = i * (math.pi / 4.0) + rng.uniform(-0.18, 0.18)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.06, 0.18)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
        c_h = height_m * rng.uniform(0.86, 1.00)
        c_w = rng.uniform(0.90, 1.20)
        center = Vector((rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06), 0.0)) + up_dir * (c_h * 0.50)
        u_rng, v_rng = UV_SHRUB_UPPER if i % 2 == 0 else UV_SHRUB_LOWER
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=center,
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.03, 0.06),
            u_range=u_rng,
            v_range=v_rng,
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.25, out_dir.y * 0.25, 0.97)).normalized(),
        )

    # 1. Core upright woody shrub sprays (12 cards rooted near center)
    for i in range(12):
        ang = (i * 2.0 * math.pi / 12.0) + rng.uniform(-0.26, 0.26)
        ring_r = (0.04 if i < 3 else rng.uniform(0.10, 0.34)) * max_radius_m
        bx, by = math.cos(ang) * ring_r, math.sin(ang) * ring_r
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.14, 0.36)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

        # Subtle directional height asymmetry so silhouette is organic (never a uniform round bush!)
        asym = 1.0 + 0.14 * math.cos(ang - 0.7)
        c_h = height_m * (1.0 if i == 0 else rng.uniform(0.74, 0.96) * asym)
        c_w = rng.uniform(0.86, 1.24)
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
            desired_normal=Vector((out_dir.x * 0.40, out_dir.y * 0.40, 0.92)).normalized(),
        )

    # 2. Outer grounded skirt of arching fern fronds & low woody shoots (14 cards rooted at z=0.0)
    for i in range(14):
        ang = (i * 2.0 * math.pi / 14.0) + 0.22 + rng.uniform(-0.22, 0.22)
        ring_r = rng.uniform(0.20, 0.48) * max_radius_m
        bx, by = math.cos(ang) * ring_r, math.sin(ang) * ring_r
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.42, 0.72)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

        c_h = height_m * rng.uniform(0.54, 0.80)
        c_w = rng.uniform(0.78, 1.15)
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
            bend=rng.uniform(0.05, 0.088),
            u_range=u_rng,
            v_range=v_rng,
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.46, out_dir.y * 0.46, 0.89)).normalized(),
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
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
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

    def gc_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x / max(max_radius_m, 0.1), co_m.y / max(max_radius_m, 0.1), 0.0))
        dome = (radial * (1.0 - normal_up_bias) + Vector((0.0, 0.0, normal_up_bias))).normalized()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (dome * 0.76 + fn * 0.24).normalized()
        if blended.z < 0.35:
            blended = Vector((blended.x, blended.y, 0.55)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac ** 1.4
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        # Preserves exact root AO: 0.0 grounded base -> 1.0 sunlit tips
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
