#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-002 water meshes.

Contract (v0.1.0-technical-spec.md, DEC-043):
  - Staging/Meshes/Water/SM_StreamRibbon_01.fbx:
      <= 15,000 tris, Height 131.0 m, Radius <= 900.0 m,
      vertex color R = bank edge mask (0 edge -> 1 center), no collision
  - Staging/Meshes/Water/SM_NaturalPool_01.fbx:
      <= 6,000 tris, Height 2.0 m, Radius <= 85.0 m,
      vertex color R = shoreline fade (0 edge -> 1 center), no collision
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import List, Tuple

import bmesh
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import export_ue5_fbx, finalize_render_mesh, parse_script_args, reset_scene_cm


def catmull_rom_samples(
    waypoints: List[List[float]], samples_per_seg: int = 16
) -> List[Tuple[float, float, float, float]]:
    pts = [tuple(float(v) for v in w) for w in waypoints]
    n = len(pts)
    out: List[Tuple[float, float, float, float]] = []
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        count = samples_per_seg + (1 if i == n - 2 else 0)
        for s in range(count):
            t = s / float(samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            vals = []
            for k in range(4):
                v = 0.5 * (
                    2.0 * p1[k]
                    + (-p0[k] + p2[k]) * t
                    + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3
                )
                vals.append(v)
            out.append((vals[0], vals[1], vals[2], vals[3]))
    return out


def build_stream_ribbon(vars_cfg: dict, output_path: Path) -> None:
    reset_scene_cm()
    # Filter playable stream waypoints from NE spring (135 m) down to south exit
    raw_wps = vars_cfg["streamWaypointsMeters"]
    # Use indices 1..12 (NE spring 135m -> south rim ~2.2m) so total span <= 1700m (radius <= 850m)
    wps = [w for w in raw_wps if -710.0 <= float(w[0]) <= 570.0]
    dense = catmull_rom_samples(wps, samples_per_seg=14)

    # Compute centroid in XY and exact Z bounds to center pivot & hit 131.0 m height
    xs = [p[0] for p in dense]
    ys = [p[1] for p in dense]
    zs = [p[2] for p in dense]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    z_min = min(zs)
    z_span = max(max(zs) - z_min, 1e-4)
    target_h = 131.0

    # Check max radius after recentering; scale XY gently if needed to stay <= 880 m
    max_r = max(math.hypot(p[0] - cx, p[1] - cy) + p[3] for p in dense)
    xy_scale = min(1.0, 875.0 / max(max_r, 1.0))

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    cross_samples = 7  # 6 quads across width -> ~12 tris/step * ~155 steps = ~1,860 tris (<= 15,000)
    rows: List[List[bmesh.types.BMVert]] = []
    # Store normalized bank distance in UV0.x so color_fn can read it cleanly
    n_pts = len(dense)
    for i, (wx, wy, wz, half_w) in enumerate(dense):
        px = (wx - cx) * xy_scale
        py = (wy - cy) * xy_scale
        pz = ((wz - z_min) / z_span) * target_h

        if i == 0:
            tx = (dense[1][0] - dense[0][0]) * xy_scale
            ty = (dense[1][1] - dense[0][1]) * xy_scale
        elif i == n_pts - 1:
            tx = (dense[-1][0] - dense[-2][0]) * xy_scale
            ty = (dense[-1][1] - dense[-2][1]) * xy_scale
        else:
            tx = (dense[i + 1][0] - dense[i - 1][0]) * xy_scale
            ty = (dense[i + 1][1] - dense[i - 1][1]) * xy_scale

        t_len = math.hypot(tx, ty) + 1e-6
        # Right perpendicular vector
        rx, ry = -ty / t_len, tx / t_len
        hw = half_w * xy_scale * 1.15

        row = []
        for j in range(cross_samples):
            s = (j / float(cross_samples - 1)) * 2.0 - 1.0  # -1..+1
            vx = px + rx * (s * hw)
            vy = py + ry * (s * hw)
            row.append(bm.verts.new(Vector((vx, vy, pz))))
        rows.append(row)

    for i in range(n_pts - 1):
        v0 = 0.01 + 0.98 * (i / float(n_pts - 1))
        v1 = 0.01 + 0.98 * ((i + 1) / float(n_pts - 1))
        for j in range(cross_samples - 1):
            u0 = 0.01 + 0.98 * (j / float(cross_samples - 1))
            u1 = 0.01 + 0.98 * ((j + 1) / float(cross_samples - 1))
            f = bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
            f[tag_layer] = 0
            for loop, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                loop[uv_layer].uv = uv

    def water_mask_color(_co_m: Vector, uv: Tuple[float, float], _tag: int):
        # uv[0] goes 0.01..0.99 across width; bank mask R = 0 at edges -> 1 at center
        u_norm = max(0.0, min(1.0, (uv[0] - 0.01) / 0.98))
        bank_mask = math.sin(u_norm * math.pi)
        return (bank_mask, uv[1], 0.0, 1.0)

    finalize_render_mesh(
        bm,
        "SM_StreamRibbon_01",
        "M_MurimWater",
        color_attr_name="WaterMask",
        color_fn=water_mask_color,
    )
    export_ue5_fbx(output_path)


def build_natural_pool(vars_cfg: dict, output_path: Path) -> None:
    reset_scene_cm()
    pool_cfg = vars_cfg["naturalPoolMeters"]
    rx_base = min(float(pool_cfg["radiusX"]), 80.0)
    ry_base = min(float(pool_cfg["radiusY"]), 68.0)
    target_h = 2.0

    n_rings = 14
    n_ang = 48  # 14 * 48 * 2 = 1,344 tris (<= 6,000)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    center_v = bm.verts.new(Vector((0.0, 0.0, target_h)))
    rings: List[List[bmesh.types.BMVert]] = []
    for ir in range(1, n_rings + 1):
        t = ir / float(n_rings)
        ring = []
        for ia in range(n_ang):
            ang = 2.0 * math.pi * ia / float(n_ang)
            # Gentle organic bend & shoreline contour
            wobble = 1.0 + 0.07 * math.sin(ang * 3.0 + 0.5) + 0.04 * math.cos(ang * 5.0 - 0.8)
            x = rx_base * t * wobble * math.cos(ang)
            y = ry_base * t * wobble * math.sin(ang)
            # Subtle crown/basin depth profile: outer rim at z=0.0 m, water surface center at z=2.0 m
            # Wait: outer rim slopes gently from z=2.0 m down to 0.0 m at shoreline skirt so height = 2.0 m
            z = target_h * (1.0 - (t ** 4.0))
            ring.append(bm.verts.new(Vector((x, y, z))))
        rings.append(ring)

    # Center fan
    for ia in range(n_ang):
        ia_next = (ia + 1) % n_ang
        ang0 = 2.0 * math.pi * ia / float(n_ang)
        ang1 = 2.0 * math.pi * ia_next / float(n_ang)
        r_uv = 0.48 / float(n_rings)
        f = bm.faces.new((center_v, rings[0][ia], rings[0][ia_next]))
        f[tag_layer] = 0
        uvs = [
            (0.5, 0.5),
            (0.5 + r_uv * math.cos(ang0), 0.5 + r_uv * math.sin(ang0)),
            (0.5 + r_uv * math.cos(ang1), 0.5 + r_uv * math.sin(ang1)),
        ]
        for loop, uv in zip(f.loops, uvs):
            loop[uv_layer].uv = uv

    # Concentric quads
    for ir in range(n_rings - 1):
        t0 = (ir + 1) / float(n_rings)
        t1 = (ir + 2) / float(n_rings)
        for ia in range(n_ang):
            ia_next = (ia + 1) % n_ang
            ang0 = 2.0 * math.pi * ia / float(n_ang)
            ang1 = 2.0 * math.pi * ia_next / float(n_ang)
            f = bm.faces.new(
                (rings[ir][ia], rings[ir + 1][ia], rings[ir + 1][ia_next], rings[ir][ia_next])
            )
            f[tag_layer] = 0
            uvs = [
                (0.5 + 0.48 * t0 * math.cos(ang0), 0.5 + 0.48 * t0 * math.sin(ang0)),
                (0.5 + 0.48 * t1 * math.cos(ang0), 0.5 + 0.48 * t1 * math.sin(ang0)),
                (0.5 + 0.48 * t1 * math.cos(ang1), 0.5 + 0.48 * t1 * math.sin(ang1)),
                (0.5 + 0.48 * t0 * math.cos(ang1), 0.5 + 0.48 * t0 * math.sin(ang1)),
            ]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    def pool_fade_color(_co_m: Vector, uv: Tuple[float, float], _tag: int):
        dist = math.hypot(uv[0] - 0.5, uv[1] - 0.5) / 0.48
        shore_fade = max(0.0, min(1.0, 1.0 - dist))
        return (shore_fade, 0.5, 0.0, 1.0)

    finalize_render_mesh(
        bm,
        "SM_NaturalPool_01",
        "M_MurimWater",
        color_attr_name="WaterMask",
        color_fn=pool_fade_color,
    )
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-002 stream and pool FBX meshes.")
    parser.add_argument("--vars", default="ArtSource/Terrain/HomeValley.vars.json")
    parser.add_argument("--output-dir", default="Staging/Meshes/Water")
    args = parser.parse_args(parse_script_args())

    vars_cfg = json.loads(Path(args.vars).read_text(encoding="utf-8"))
    out_dir = Path(args.output_dir)
    build_stream_ribbon(vars_cfg, out_dir / "SM_StreamRibbon_01.fbx")
    build_natural_pool(vars_cfg, out_dir / "SM_NaturalPool_01.fbx")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
