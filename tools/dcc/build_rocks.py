#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-007 cliff outcrops & stream boulders.

Contract (v0.1.0-technical-spec.md, DEC-042 Family 1 Option C — Golden Loess & Sandstone):
  - Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx   (<= 18,000 tris, H 14.0 m, R <= 12.0 m, 1.0 m below origin, UCX_SM_Rock_Cliff_01_01)
  - Staging/Meshes/Rocks/SM_Rock_Cliff_02.fbx   (<= 16,000 tris, H 9.5 m,  R <= 8.5 m,  1.0 m below origin, UCX_SM_Rock_Cliff_02_01)
  - Staging/Meshes/Rocks/SM_Rock_Boulder_01.fbx (<= 6,500 tris,  H 3.2 m,  R <= 3.4 m,  0.5 m below origin, UCX_SM_Rock_Boulder_01_01)
  - Staging/Meshes/Rocks/SM_Rock_Boulder_02.fbx (<= 5,500 tris,  H 2.1 m,  R <= 2.5 m,  0.5 m below origin, UCX_SM_Rock_Boulder_02_01)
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
    create_convex_collision_from_points,
    export_ue5_fbx,
    finalize_render_mesh,
    parse_script_args,
    reset_scene_cm,
)


def stratified_rock_displacement(p: Vector, seed: int, is_cliff: bool) -> Vector:
    """Apply deterministic stratified sandstone ledges & angular rock facets."""
    x, y, z = p.x, p.y, p.z
    ang = math.atan2(y, x)
    # Multi-frequency angular facets
    f1 = math.sin(ang * 3.0 + seed * 0.7 + z * 1.1)
    f2 = math.cos(ang * 5.0 - seed * 1.3 + x * 0.9)
    f3 = math.sin(x * 2.4 + y * 1.8 - z * 2.1 + seed)
    # Horizontal sandstone strata ledges
    strata = math.sin(z * (9.5 if is_cliff else 6.0) + seed * 0.3)
    strata_step = 0.08 * strata if is_cliff else 0.04 * strata

    radial_scale = 1.0 + 0.16 * f1 + 0.09 * f2 + 0.06 * f3 + strata_step
    # Flatten top slightly for natural sandstone shelf / snow-cap seat
    z_out = z
    if z_out > 0.55:
        z_out = 0.55 + (z_out - 0.55) * (0.62 if is_cliff else 0.78)
    z_out += 0.05 * f3
    return Vector((x * radial_scale, y * radial_scale, z_out))


def build_rock_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    subdivisions: int,
    aspect_xy: Tuple[float, float],
    is_cliff: bool,
    seed: int,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)

    # Displace vertices into stratified sandstone cliff / boulder silhouette
    for v in bm.verts:
        p = stratified_rock_displacement(v.co, seed, is_cliff)
        p.x *= aspect_xy[0]
        p.y *= aspect_xy[1]
        # Asymmetric overhang/slope character
        p.x += 0.12 * math.sin(p.z * 2.3 + seed)
        p.y += 0.08 * math.cos(p.z * 1.9 - seed)
        v.co = p

    # Normalize exact vertical span: [-below_origin_m, +height_m]
    zs = [v.co.z for v in bm.verts]
    z_lo, z_hi = min(zs), max(zs)
    z_span = max(z_hi - z_lo, 1e-5)
    total_h = height_m + below_origin_m
    for v in bm.verts:
        t = (v.co.z - z_lo) / z_span
        v.co.z = -below_origin_m + t * total_h

    # Center XY centroid and fit horizontal radius strictly <= 0.94 * max_radius_m
    cx = sum(v.co.x for v in bm.verts) / len(bm.verts)
    cy = sum(v.co.y for v in bm.verts) / len(bm.verts)
    for v in bm.verts:
        v.co.x -= cx
        v.co.y -= cy
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    target_r = max_radius_m * 0.92
    scale_xy = target_r / max(cur_r, 1e-5)
    for v in bm.verts:
        v.co.x *= scale_xy
        v.co.y *= scale_xy

    # Triplanar-style spherical/cylindrical UV0 strictly in [0.01, 0.99]
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")
    for f in bm.faces:
        f[tag_layer] = 0
        for loop in f.loops:
            co = loop.vert.co
            u = (math.atan2(co.y, co.x) / (2.0 * math.pi)) + 0.5
            v_coord = (co.z + below_origin_m) / total_h
            loop[uv_layer].uv = (
                0.01 + 0.98 * max(0.0, min(1.0, u)),
                0.01 + 0.98 * max(0.0, min(1.0, v_coord)),
            )

    # Sample ~42 deterministic hull points for clean low-poly convex UCX_ collision
    all_pts = [(v.co.x, v.co.y, v.co.z) for v in bm.verts]
    step = max(1, len(all_pts) // 48)
    hull_pts: List[Tuple[float, float, float]] = all_pts[::step]
    # Ensure top and bottom extremes are included in hull
    hull_pts.append((0.0, 0.0, height_m * 0.96))
    hull_pts.append((0.0, 0.0, -below_origin_m * 0.95))

    finalize_render_mesh(bm, name, "M_MurimRock", smooth_shading=False)
    create_convex_collision_from_points(f"UCX_{name}_01", hull_pts)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-007 cliff and boulder FBX meshes.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Rocks")
    parser.add_argument("--seed", type=int, default=20260107)
    args = parser.parse_args(parse_script_args())

    out_dir = Path(args.output_dir)
    # Icosphere subdiv=4 -> 5,120 tris; subdiv=3 -> 1,280 tris (all cleanly under budgets)
    build_rock_variant(
        "SM_Rock_Cliff_01",
        out_dir / "SM_Rock_Cliff_01.fbx",
        height_m=14.0,
        max_radius_m=12.0,
        below_origin_m=1.05,
        subdivisions=4,
        aspect_xy=(1.25, 0.85),
        is_cliff=True,
        seed=args.seed + 1,
    )
    build_rock_variant(
        "SM_Rock_Cliff_02",
        out_dir / "SM_Rock_Cliff_02.fbx",
        height_m=9.5,
        max_radius_m=8.5,
        below_origin_m=1.05,
        subdivisions=4,
        aspect_xy=(0.95, 1.22),
        is_cliff=True,
        seed=args.seed + 2,
    )
    build_rock_variant(
        "SM_Rock_Boulder_01",
        out_dir / "SM_Rock_Boulder_01.fbx",
        height_m=3.2,
        max_radius_m=3.4,
        below_origin_m=0.55,
        subdivisions=3,
        aspect_xy=(1.15, 0.92),
        is_cliff=False,
        seed=args.seed + 3,
    )
    build_rock_variant(
        "SM_Rock_Boulder_02",
        out_dir / "SM_Rock_Boulder_02.fbx",
        height_m=2.1,
        max_radius_m=2.5,
        below_origin_m=0.55,
        subdivisions=3,
        aspect_xy=(0.88, 1.18),
        is_cliff=False,
        seed=args.seed + 4,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
