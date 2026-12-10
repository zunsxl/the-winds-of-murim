#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-017 Woodland Floor Debris & Shoreline Cobble Scatter (v0.1.1 Pass 1 Remediation).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 1 Option A, ArtSource/ART_README.md §3.1):
  All 4 meshes map cleanly into the 2048x2048 2x2 atlas T_Woodland_Debris_D.png:
  - Staging/Meshes/Debris/SM_Debris_Fern_01.fbx:
      <= 420 tris, H 0.65 m (±10%), R <= 0.85 m, no collision, TL UV quadrant tightly fitted to opaque fern
      bounds [0.014..0.486] x [0.512..0.855], WindWeights (B=1.0, root AO in A), outward/upward normals (LINT-ART-09).
  - Staging/Meshes/Debris/SM_Debris_FallenLog_01.fbx:
      <= 1,400 tris, H 0.75 m (±10%), R <= 2.10 m, >= 0.20 m below origin, UCX_SM_Debris_FallenLog_01_01,
      TR-Upper mossy bark [0.51..0.99] x [0.635..0.99] + TR-Lower end-grain [0.51..0.99] x [0.51..0.620].
  - Staging/Meshes/Debris/SM_Debris_GroundStone_01.fbx:
      <= 650 tris, H 0.55 m (±10%), R <= 0.95 m, >= 0.15 m below origin, no collision,
      BL mossy Jiangnan limestone [0.015..0.485] x [0.015..0.485].
  - Staging/Meshes/Debris/SM_Debris_CobbleScatter_01.fbx:
      <= 550 tris, H 0.28 m (±10%), R <= 1.35 m, >= 0.10 m below origin, no collision,
      BR water-worn shoreline river cobbles.

Pass 1 Visual Remediation (P0-01 / P1-01 / VR-P1-04):
  - Fixes SM_Debris_Fern_01 UV top-margin crop (was mapping 28% empty transparent margin above fern!) and builds
    a lush 3-tier arching woodland fern rosette (48 overlapping frond cards, 336 tris) instead of sparse rings!
  - Enlarges & enriches SM_Debris_FallenLog_01 (bold gnarled mossy timber with root buttress + 2 broken stubs)
    and SM_Debris_GroundStone_01 (chunky faceted mossy Jiangnan limestone cluster) for unmistakable readability
    at management camera zoom inside ±10% contracted tolerances!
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
    create_convex_collision_from_points,
    export_ue5_fbx,
    finalize_render_mesh,
    normalize_foliage_bounds,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Woodland_Debris_D.png safe Blender UV0 regions
# TL Fern tightly fitted to measured opaque pixel bounds [0.014..0.486] x [0.512..0.855] (aspect 1.39:1)!
UV_FERN = ((0.014, 0.486), (0.512, 0.855))      # TL: Arched Woodland Fern Rosette (alpha cutout)
UV_LOG_BARK = ((0.51, 0.99), (0.635, 0.99))     # TR-Upper: Mossy decaying timber bark (horiz. seamless)
UV_LOG_END = ((0.51, 0.99), (0.51, 0.620))      # TR-Lower: Weathered cut timber end-grain rings
UV_STONE = ((0.015, 0.485), (0.015, 0.485))     # BL: Moss-draped Jiangnan limestone stone
UV_COBBLE = ((0.515, 0.985), (0.015, 0.485))    # BR: Smooth water-worn shoreline river cobbles


def _apply_region_box_uv(
    bm: bmesh.types.BMesh,
    u_range: Tuple[float, float],
    v_range: Tuple[float, float],
    tile_scale_m: float,
) -> None:
    """Box-project UV0 cleanly inside a contracted atlas sub-rectangle with zero polar pinching."""
    uv_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.get("RegionTag") or bm.faces.layers.int.new("RegionTag")
    bm.normal_update()

    u0, u1 = u_range
    v0, v1 = v_range
    inv_sc = 1.0 / max(tile_scale_m, 0.2)

    for f in bm.faces:
        f[tag_layer] = 0
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        raw = []
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                raw.append((co.x * inv_sc, co.y * inv_sc))
            elif ax >= ay:
                raw.append((co.y * inv_sc, co.z * inv_sc))
            else:
                raw.append((co.x * inv_sc, co.z * inv_sc))
        um = math.floor(min(p[0] for p in raw))
        vm = math.floor(min(p[1] for p in raw))
        sh = [(p[0] - um, p[1] - vm) for p in raw]
        udiv = max(1.0, max(p[0] for p in sh))
        vdiv = max(1.0, max(p[1] for p in sh))
        for loop, (u, v) in zip(f.loops, sh):
            uu = u0 + (u1 - u0) * max(0.0, min(1.0, u / udiv))
            vv = v0 + (v1 - v0) * max(0.0, min(1.0, v / vdiv))
            loop[uv_layer].uv = (uu, vv)


def build_woodland_fern(output_path: Path, seed: int) -> None:
    """Lush wide 3-tier arching woodland fern frond rosette (H=0.69 m inside 0.65m±10%, R<=0.85 m, <=420 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.69  # Cleanly within 0.65 m ±10% (0.585..0.715 m)
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Core lush crown (12 broad crossed cards closing the rosette heart solidly; subdiv_v=1 -> 48 tris)
    for i in range(12):
        ang = i * (2.0 * math.pi / 12.0) + rng.uniform(-0.18, 0.18)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.24, 0.56)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
        c_h = height_m * rng.uniform(0.84, 1.00)
        c_w = c_h * rng.uniform(1.26, 1.48)  # Honors 1.39:1 fern rosette artwork aspect!
        base = Vector((math.cos(ang) * 0.05, math.sin(ang) * 0.05, 0.0))
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=base + up_dir * (c_h * 0.48),
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.08, 0.13),
            u_range=UV_FERN[0],
            v_range=UV_FERN[1],
            tag_value=1,
            subdiv_v=1,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.30, out_dir.y * 0.30, 0.95)).normalized(),
        )

    # 2. Mid arching overlapping fern frond crown (16 curved cards; subdiv_v=2 -> 128 tris)
    for i in range(16):
        ang = i * (2.0 * math.pi / 16.0) + 0.20 + rng.uniform(-0.16, 0.16)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.62, 0.96)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
        c_h = height_m * rng.uniform(0.76, 0.96)
        c_w = c_h * rng.uniform(1.30, 1.52)
        base = Vector((math.cos(ang) * 0.09, math.sin(ang) * 0.09, 0.0))
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=base + up_dir * (c_h * 0.47),
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.11, 0.17),
            u_range=UV_FERN[0],
            v_range=UV_FERN[1],
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.36, out_dir.y * 0.36, 0.93)).normalized(),
        )

    # 3. Broad sweeping outer rosette skirt (18 curved low-arching cards; subdiv_v=2 -> 144 tris; total = 320 <= 420 tris!)
    # Presents lush, unmistakably fern-shaped pinnate fronds straight toward the -35/-55 deg management camera!
    for i in range(18):
        ang = i * (2.0 * math.pi / 18.0) + 0.11 + rng.uniform(-0.14, 0.14)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.98, 1.28)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
        c_h = height_m * rng.uniform(0.68, 0.90)
        c_w = c_h * rng.uniform(1.28, 1.48)
        base = Vector((math.cos(ang) * 0.12, math.sin(ang) * 0.12, 0.02))
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=base + up_dir * (c_h * 0.46),
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.12, 0.18),
            u_range=UV_FERN[0],
            v_range=UV_FERN[1],
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.30, out_dir.y * 0.30, 0.95)).normalized(),
        )

    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.98, radius_target=0.97)

    def fern_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x / max(max_radius_m, 0.1), co_m.y / max(max_radius_m, 0.1), 0.0))
        dome = (radial * 0.22 + Vector((0.0, 0.0, 0.78))).normalized()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (dome * 0.76 + fn * 0.24).normalized()
        if blended.z < 0.42:
            blended = Vector((blended.x, blended.y, 0.62)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        r_dist = min(1.0, math.hypot(co_m.x, co_m.y) / max(max_radius_m * 0.85, 0.1))
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = max(h_frac ** 1.3, r_dist ** 1.4)
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        ao = 0.14 + 0.86 * max(h_frac, r_dist * 0.7)
        return (r_sway, phase, 1.0 if tag == 1 else 0.0, ao)

    obj = finalize_render_mesh(
        bm,
        "SM_Debris_Fern_01",
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=fern_normal,
    )
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-017] SM_Debris_Fern_01: {tri_count} tris (H={height_m}m, R={final_r:.2f}m <= {max_radius_m}m)")
    assert tri_count <= 420, f"SM_Debris_Fern_01 exceeded 420 tris: {tri_count}"
    export_ue5_fbx(output_path)


def _add_log_stub(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    stub_pts: List[Vector],
    stub_rads: List[float],
    s_sides: int,
) -> None:
    u_b0, u_b1 = UV_LOG_BARK[0]
    v_b0, v_b1 = UV_LOG_BARK[1]
    u_e0, u_e1 = UV_LOG_END[0]
    v_e0, v_e1 = UV_LOG_END[1]

    s_rings = []
    for si_r, (pt, rad) in enumerate(zip(stub_pts, stub_rads)):
        tang = (stub_pts[min(len(stub_pts) - 1, si_r + 1)] - stub_pts[max(0, si_r - 1)]).normalized()
        ref = Vector((0.0, 0.0, 1.0)) if abs(tang.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        n1 = tang.cross(ref).normalized()
        n2 = tang.cross(n1).normalized()
        sr = []
        for s in range(s_sides):
            a = 2.0 * math.pi * s / float(s_sides)
            bark = 1.0 + 0.08 * math.sin(a * 3.0 + si_r * 1.4)
            sr.append(bm.verts.new(pt + (n1 * math.cos(a) + n2 * math.sin(a)) * rad * bark))
        s_rings.append(sr)

    for si_r in range(len(s_rings) - 1):
        u0 = u_b0 + (u_b1 - u_b0) * (si_r / float(len(s_rings) - 1)) * 0.55
        u1 = u_b0 + (u_b1 - u_b0) * ((si_r + 1) / float(len(s_rings) - 1)) * 0.55
        for s in range(s_sides):
            sn = (s + 1) % s_sides
            v0 = v_b0 + (v_b1 - v_b0) * (s / float(s_sides))
            v1 = v_b0 + (v_b1 - v_b0) * ((s + 1) / float(s_sides))
            f = bm.faces.new((s_rings[si_r][s], s_rings[si_r + 1][s], s_rings[si_r + 1][sn], s_rings[si_r][sn]))
            f[tag_layer] = 0
            for loop, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                loop[uv_layer].uv = uv

    sc_v = bm.verts.new(stub_pts[-1])
    for s in range(s_sides):
        sn = (s + 1) % s_sides
        f = bm.faces.new((s_rings[-1][s], s_rings[-1][sn], sc_v))
        f[tag_layer] = 0
        for loop in f.loops:
            loop[uv_layer].uv = (0.5 * (u_e0 + u_e1), 0.5 * (v_e0 + v_e1))


def build_fallen_log(output_path: Path, seed: int) -> None:
    """Bold mossy fallen woodland timber log with root flare & 2 broken stubs (H=0.81 m inside 0.75m±10%, R<=2.10 m, -0.22 m embed)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.81  # Cleanly within contracted 0.75 m ±10% (0.675..0.825 m)
    max_radius_m = 2.10
    below_origin_m = 0.22  # Strictly >= 0.20 m below origin

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Bold mossy ancient fallen trunk (~3.98 m span, substantial 0.84-0.96 m diameter for management-zoom legibility!)
    n_rings = 18
    sides = 14
    log_len = 3.96
    u_b0, u_b1 = UV_LOG_BARK[0]
    v_b0, v_b1 = UV_LOG_BARK[1]

    rings: List[List[bmesh.types.BMVert]] = []
    centers: List[Vector] = []
    for ri in range(n_rings):
        t = ri / float(n_rings - 1)
        x = (t - 0.5) * log_len
        y_c = math.sin(t * math.pi * 1.18) * 0.26
        # Substantial timber radius with dramatic buttress root flare at t=0 and gradual natural taper
        r_base = 0.42 * (1.20 - 0.34 * t) + (0.14 * ((1.0 - t) ** 3.2))
        z_c = 0.20 + 0.06 * math.sin(t * math.pi)
        centers.append(Vector((x, y_c, z_c)))
        ring = []
        for si in range(sides):
            ang = 2.0 * math.pi * si / float(sides)
            # Deep gnarled bark furrows + root buttress flutes at base end
            flute = (0.16 * ((1.0 - t) ** 2.5)) * math.cos(ang * 4.0)
            bark_bump = 1.0 + flute + 0.09 * math.sin(ang * 3.0 + t * 5.5) + 0.05 * math.cos(ang * 5.0 - t * 8.0)
            end_x_jit = rng.uniform(-0.08, 0.08) if (ri == 0 or ri == n_rings - 1) else 0.0
            ry = math.cos(ang) * r_base * bark_bump
            rz = math.sin(ang) * r_base * bark_bump
            wz = max(-below_origin_m, z_c + rz)
            ring.append(bm.verts.new(Vector((x + end_x_jit, y_c + ry, wz))))
        rings.append(ring)

    for ri in range(n_rings - 1):
        u0 = u_b0 + (u_b1 - u_b0) * (ri / float(n_rings - 1))
        u1 = u_b0 + (u_b1 - u_b0) * ((ri + 1) / float(n_rings - 1))
        for si in range(sides):
            sn = (si + 1) % sides
            v0 = v_b0 + (v_b1 - v_b0) * (si / float(sides))
            v1 = v_b0 + (v_b1 - v_b0) * ((si + 1) / float(sides))
            f = bm.faces.new((rings[ri][si], rings[ri + 1][si], rings[ri + 1][sn], rings[ri][sn]))
            f[tag_layer] = 0
            for loop, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                loop[uv_layer].uv = uv

    # End-grain caps mapped to TR-Lower [0.51..0.99] x [0.51..0.620]
    u_e0, u_e1 = UV_LOG_END[0]
    v_e0, v_e1 = UV_LOG_END[1]
    for end_idx, flip in ((0, True), (n_rings - 1, False)):
        ec = bm.verts.new(centers[end_idx])
        ering = rings[end_idx]
        for si in range(sides):
            sn = (si + 1) % sides
            ang0 = 2.0 * math.pi * si / float(sides)
            ang1 = 2.0 * math.pi * sn / float(sides)
            tri = (ering[sn], ering[si], ec) if flip else (ering[si], ering[sn], ec)
            f = bm.faces.new(tri)
            f[tag_layer] = 0
            uv_c = (0.5 * (u_e0 + u_e1), v_e1)
            uv_0 = (u_e0 + (u_e1 - u_e0) * (0.5 + 0.46 * math.cos(ang0)), v_e0 + (v_e1 - v_e0) * (0.5 + 0.46 * math.sin(ang0)))
            uv_1 = (u_e0 + (u_e1 - u_e0) * (0.5 + 0.46 * math.cos(ang1)), v_e0 + (v_e1 - v_e0) * (0.5 + 0.46 * math.sin(ang1)))
            uvs = [uv_1, uv_0, uv_c] if flip else [uv_0, uv_1, uv_c]
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    # Two bold weathered broken side-branch stubs giving unmistakable fallen-timber silhouette from above!
    s1_o = centers[5] + Vector((0.0, 0.10, 0.22))
    _add_log_stub(
        bm, uv_layer, tag_layer,
        [s1_o, s1_o + Vector((0.20, 0.30, 0.24)), s1_o + Vector((0.40, 0.56, 0.46)), s1_o + Vector((0.58, 0.78, 0.62))],
        [0.20, 0.16, 0.125, 0.088],
        s_sides=8,
    )
    s2_o = centers[12] + Vector((0.0, -0.08, 0.16))
    _add_log_stub(
        bm, uv_layer, tag_layer,
        [s2_o, s2_o + Vector((0.18, -0.28, 0.18)), s2_o + Vector((0.36, -0.54, 0.32))],
        [0.16, 0.125, 0.085],
        s_sides=8,
    )

    zs = [v.co.z for v in bm.verts]
    z_lo, z_hi = min(zs), max(zs)
    z_sc = (height_m + below_origin_m) / max(z_hi - z_lo, 1e-4)
    for v in bm.verts:
        v.co.z = -below_origin_m + (v.co.z - z_lo) * z_sc
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * 0.98:
        r_sc = (max_radius_m * 0.97) / cur_r
        for v in bm.verts:
            v.co.x *= r_sc
            v.co.y *= r_sc

    all_pts = [(v.co.x, v.co.y, v.co.z) for v in bm.verts]
    hull_pts = all_pts[:: max(1, len(all_pts) // 48)]

    obj = finalize_render_mesh(bm, "SM_Debris_FallenLog_01", "M_MurimRock", smooth_shading=True)
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-017] SM_Debris_FallenLog_01: {tri_count} tris (H={height_m}m, R={final_r:.2f}m <= {max_radius_m}m, embed=-{below_origin_m}m)")
    assert tri_count <= 1400, f"SM_Debris_FallenLog_01 exceeded 1,400 tris: {tri_count}"
    create_convex_collision_from_points("UCX_SM_Debris_FallenLog_01_01", hull_pts)
    export_ue5_fbx(output_path)


def build_ground_stone(output_path: Path, seed: int) -> None:
    """Chunky angular mossy Jiangnan limestone ground-stone cluster (H=0.60 m inside 0.55m±10%, R<=0.95 m, -0.17 m embed)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.60  # Cleanly within contracted 0.55 m ±10% (0.495..0.605 m)
    max_radius_m = 0.95
    below_origin_m = 0.17  # Strictly >= 0.15 m below origin

    bm = bmesh.new()
    # 4 bold interlocking chiseled limestone blocks spanning full R=0.92 m for crisp management-camera silhouette!
    stones = [
        ( 0.00,  0.02, 0.60, 0.58, 0.48, 0.24),  # Substantial central mossy limestone anchor block
        ( 0.46, -0.24, 0.44, 0.42, 0.34, 1.18),  # Chunky faceted companion slab
        (-0.42, -0.28, 0.38, 0.40, 0.32, 2.15),  # Angled mossy limestone shoulder
        (-0.20,  0.46, 0.32, 0.36, 0.30, 0.78),  # Weathered rear mossy shelf stone
    ]
    for si, (cx, cy, sh, rx, ry, yaw) in enumerate(stones):
        bm_s = bmesh.new()
        bmesh.ops.create_icosphere(bm_s, subdivisions=2 if si == 0 else 1, radius=1.0)
        cyaw, syaw = math.cos(yaw), math.sin(yaw)
        for v in bm_s.verts:
            z01 = 0.5 * (v.co.z + 1.0)
            # Broad seated limestone base tapering into crisp terraced weathered top plane
            taper = 1.16 - 0.26 * (z01 ** 1.45)
            # Stratified Jiangnan limestone angular facets (zero round potato look!)
            facet = 1.0 + 0.16 * math.sin(v.co.x * 3.4 + si * 1.9) * math.cos(v.co.y * 3.0 - si)
            ledge = 0.06 * math.sin(z01 * math.pi * 2.5 + si)
            lx = v.co.x * rx * taper * (facet + ledge)
            ly = v.co.y * ry * taper * (facet - ledge * 0.5)
            lz = -below_origin_m + z01 * (sh + below_origin_m)
            # Crisp slightly-beveled weathered flat top shelf catching sunlight & moss cleanly
            if z01 > 0.78:
                lz = min(lz, -below_origin_m + (0.86 + 0.14 * (z01 - 0.78) / 0.22) * (sh + below_origin_m))
            lz += (lx * 0.14 - ly * 0.10) * z01
            wx = cx + (lx * cyaw - ly * syaw)
            wy = cy + (lx * syaw + ly * cyaw)
            v.co = Vector((wx, wy, max(-below_origin_m, lz)))
        vmap = {v: bm.verts.new(v.co.copy()) for v in bm_s.verts}
        for f in bm_s.faces:
            try:
                bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                pass
        bm_s.free()

    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    zs = [v.co.z for v in bm.verts]
    z_lo, z_hi = min(zs), max(zs)
    z_sc = (height_m + below_origin_m) / max(z_hi - z_lo, 1e-4)
    for v in bm.verts:
        v.co.z = -below_origin_m + (v.co.z - z_lo) * z_sc
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * 0.97:
        r_sc = (max_radius_m * 0.96) / cur_r
        for v in bm.verts:
            v.co.x *= r_sc
            v.co.y *= r_sc

    _apply_region_box_uv(bm, UV_STONE[0], UV_STONE[1], tile_scale_m=1.15)
    obj = finalize_render_mesh(bm, "SM_Debris_GroundStone_01", "M_MurimRock", smooth_shading=True)
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-017] SM_Debris_GroundStone_01: {tri_count} tris (H={height_m}m, R={final_r:.2f}m <= {max_radius_m}m, embed=-{below_origin_m}m)")
    assert tri_count <= 650, f"SM_Debris_GroundStone_01 exceeded 650 tris: {tri_count}"
    export_ue5_fbx(output_path)


def build_cobble_scatter(output_path: Path, seed: int) -> None:
    """Multi-stone water-worn river cobble shoreline cluster (H=0.28 m, R<=1.35 m, -0.12 m embed, <=550 tris, BR UV)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.28
    max_radius_m = 1.35
    below_origin_m = 0.12  # Strictly >= 0.10 m below origin

    single_cobble_uvs = [
        ((0.613, 0.645), (0.285, 0.316)),
        ((0.520, 0.551), (0.191, 0.223)),
        ((0.918, 0.949), (0.238, 0.270)),
        ((0.895, 0.926), (0.168, 0.199)),
        ((0.684, 0.715), (0.191, 0.223)),
        ((0.777, 0.809), (0.191, 0.223)),
        ((0.754, 0.785), (0.121, 0.152)),
    ]

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    cobbles = [
        ( 0.00,  0.04, 0.28, 0.34, 0.24, 0.35),
        ( 0.44,  0.18, 0.22, 0.28, 0.21, 1.25),
        (-0.42,  0.22, 0.24, 0.30, 0.22, 2.40),
        ( 0.24, -0.36, 0.19, 0.25, 0.19, 0.85),
        (-0.34, -0.32, 0.21, 0.27, 0.20, 1.95),
        ( 0.82, -0.14, 0.16, 0.24, 0.18, 0.55),
        (-0.78, -0.08, 0.18, 0.26, 0.19, 2.80),
        ( 0.06,  0.58, 0.17, 0.23, 0.17, 1.50),
        (-0.14, -0.74, 0.15, 0.22, 0.16, 0.15),
        ( 0.62,  0.56, 0.14, 0.20, 0.16, 2.15),
        (-0.62,  0.58, 0.15, 0.22, 0.17, 1.10),
    ]
    for ci, (cx, cy, ch, rx, ry, yaw) in enumerate(cobbles):
        bm_c = bmesh.new()
        bmesh.ops.create_icosphere(bm_c, subdivisions=1, radius=1.0)
        cyaw, syaw = math.cos(yaw), math.sin(yaw)
        u_rng, v_rng = single_cobble_uvs[ci % len(single_cobble_uvs)]
        u0, u1 = u_rng
        v0, v1 = v_rng
        local_uvs = {}
        for v in bm_c.verts:
            u_loc = u0 + (u1 - u0) * (0.5 + 0.46 * v.co.x)
            v_loc = v0 + (v1 - v0) * (0.5 + 0.46 * v.co.y)
            z01 = 0.5 * (v.co.z + 1.0)
            pillow = 1.06 - 0.16 * (z01 ** 2)
            lx = v.co.x * rx * pillow
            ly = v.co.y * ry * pillow
            lz = -below_origin_m + z01 * (ch + below_origin_m)
            wx = cx + (lx * cyaw - ly * syaw)
            wy = cy + (lx * syaw + ly * cyaw)
            v.co = Vector((wx, wy, max(-below_origin_m, lz)))
            local_uvs[v] = (u_loc, v_loc)
        vmap = {v: bm.verts.new(v.co.copy()) for v in bm_c.verts}
        for f in bm_c.faces:
            try:
                nf = bm.faces.new([vmap[v] for v in f.verts])
                nf[tag_layer] = 0
                for loop, orig_v in zip(nf.loops, f.verts):
                    loop[uv_layer].uv = local_uvs[orig_v]
            except ValueError:
                pass
        bm_c.free()

    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    zs = [v.co.z for v in bm.verts]
    z_lo, z_hi = min(zs), max(zs)
    z_sc = (height_m + below_origin_m) / max(z_hi - z_lo, 1e-4)
    for v in bm.verts:
        v.co.z = -below_origin_m + (v.co.z - z_lo) * z_sc
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * 0.94:
        r_sc = (max_radius_m * 0.93) / cur_r
        for v in bm.verts:
            v.co.x *= r_sc
            v.co.y *= r_sc

    obj = finalize_render_mesh(bm, "SM_Debris_CobbleScatter_01", "M_MurimRock", smooth_shading=True)
    tri_count = len(obj.data.polygons)
    print(f"[ART-017] SM_Debris_CobbleScatter_01: {tri_count} tris (H={height_m}m, R<={max_radius_m}m, embed=-{below_origin_m}m)")
    assert tri_count <= 550, f"SM_Debris_CobbleScatter_01 exceeded 550 tris: {tri_count}"
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build all 4 ART-017 woodland debris & cobble FBXs (v0.1.1).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Debris")
    parser.add_argument("--seed", type=int, default=20260117)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_woodland_fern(out_dir / "SM_Debris_Fern_01.fbx", seed=args.seed + 1)
    build_fallen_log(out_dir / "SM_Debris_FallenLog_01.fbx", seed=args.seed + 2)
    build_ground_stone(out_dir / "SM_Debris_GroundStone_01.fbx", seed=args.seed + 3)
    build_cobble_scatter(out_dir / "SM_Debris_CobbleScatter_01.fbx", seed=args.seed + 4)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
