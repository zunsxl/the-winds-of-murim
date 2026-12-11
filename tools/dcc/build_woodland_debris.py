#!/usr/bin/env python3
"""Headless Blender 5.2 exporter for ART-017 Woodland Floor Debris & Shoreline Cobble Scatter (v0.1.4 PC-02).

Contract (docs/specs/v0.1.4-technical-spec.md, DEC-055 Family 1 Option A, ArtSource/ART_README.md §3.1):
  All 4 meshes map cleanly into the 2048x2048 2x2 atlas T_Woodland_Debris_D.png:
  - Staging/Meshes/Debris/SM_Debris_Fern_01.fbx:
      <= 950 tris, H 0.65 m (±10%), R <= 0.85 m, Nanite off, no collision, TL UV quadrant, WindWeights (B=1.0), LINT-ART-09.
  - Staging/Meshes/Debris/SM_Debris_FallenLog_01.fbx:
      15k-35k tris (<= 35,000), H 0.75 m (±10%), R <= 2.10 m, >= 0.20 m below origin, Nanite on,
      UCX_SM_Debris_FallenLog_01_01, sculpted from ArtSource/Raw3D/Debris/Raw_Debris_FallenLog_01.ply.
  - Staging/Meshes/Debris/SM_Debris_GroundStone_01.fbx:
      15k-25k tris (<= 25,000), H 0.55 m (±10%), R <= 0.95 m, >= 0.15 m below origin, Nanite on, no collision,
      sculpted from ArtSource/Raw3D/Debris/Raw_Debris_GroundStone_01.ply.
  - Staging/Meshes/Debris/SM_Debris_CobbleScatter_01.fbx:
      15k-25k tris (<= 25,000), H 0.28 m (±10%), R <= 1.35 m, >= 0.10 m below origin, Nanite on, no collision,
      sculpted from ArtSource/Raw3D/Debris/Raw_Debris_CobbleScatter_01.ply.
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path
from typing import Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_rocks import apply_vectorized_box_uv0
from common_fbx import (
    CM_PER_M,
    add_bent_card,
    create_convex_collision_from_points,
    ensure_single_material,
    export_ue5_fbx,
    finalize_render_mesh,
    normalize_foliage_bounds,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Woodland_Debris_D.png safe Blender UV0 regions
UV_FERN = ((0.014, 0.486), (0.512, 0.855))      # TL: Arched Woodland Fern Rosette (alpha cutout)
UV_LOG_BARK = ((0.51, 0.99), (0.635, 0.99))     # TR-Upper: Mossy decaying timber bark (horiz. seamless)
UV_LOG_END = ((0.51, 0.99), (0.51, 0.620))      # TR-Lower: Weathered cut timber end-grain rings
UV_STONE = ((0.015, 0.485), (0.015, 0.485))     # BL: Moss-draped Jiangnan limestone stone
UV_COBBLE = ((0.515, 0.985), (0.015, 0.485))    # BR: Smooth water-worn shoreline river cobbles


def build_woodland_fern(output_path: Path, seed: int) -> None:
    """Lush wide 3-tier arching woodland fern frond rosette (H=0.68 m inside 0.65m±10%, R<=0.85 m, <=950 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.68
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Core lush crown (14 broad crossed cards; subdiv_v=2 -> 112 tris)
    for i in range(14):
        ang = i * (2.0 * math.pi / 14.0) + rng.uniform(-0.16, 0.16)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.24, 0.56)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
        c_h = height_m * rng.uniform(0.84, 1.00)
        c_w = c_h * rng.uniform(1.26, 1.48)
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
            bend=rng.uniform(0.08, 0.14),
            u_range=UV_FERN[0],
            v_range=UV_FERN[1],
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.30, out_dir.y * 0.30, 0.95)).normalized(),
        )

    # 2. Mid arching overlapping fern frond crown (18 curved cards; subdiv_v=2 -> 144 tris)
    for i in range(18):
        ang = i * (2.0 * math.pi / 18.0) + 0.18 + rng.uniform(-0.14, 0.14)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.60, 0.94)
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

    # 3. Broad sweeping outer rosette skirt (20 curved low-arching cards; subdiv_v=2 -> 160 tris; total = 416 <= 950)
    for i in range(20):
        ang = i * (2.0 * math.pi / 20.0) + 0.11 + rng.uniform(-0.14, 0.14)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.96, 1.26)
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
    assert tri_count <= 950, f"SM_Debris_Fern_01 exceeded 950 tris: {tri_count}"
    export_ue5_fbx(output_path)


def _apply_fallen_log_uv0(mesh: bpy.types.Mesh) -> None:
    """Vectorized cylindrical bark (TR-Upper) + end-grain cap (TR-Lower) UV0 mapping on Nanite FallenLog."""
    n_polys = len(mesh.polygons)
    n_loops = len(mesh.loops)
    n_verts = len(mesh.vertices)
    if n_polys == 0 or n_loops == 0 or n_verts == 0:
        return

    uv_layer = mesh.uv_layers.get("UVMap") or mesh.uv_layers.new(name="UVMap")
    v_co = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", v_co)
    pts_m = v_co.reshape((n_verts, 3)) / float(CM_PER_M)

    loop_v_idx = np.empty(n_loops, dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", loop_v_idx)
    p_co = pts_m[loop_v_idx].reshape((n_polys, 3, 3))

    poly_nrm = np.empty(n_polys * 3, dtype=np.float32)
    mesh.polygons.foreach_get("normal", poly_nrm)
    fn = poly_nrm.reshape((n_polys, 3))

    x_lo, x_hi = float(pts_m[:, 0].min()), float(pts_m[:, 0].max())
    x_span = max(x_hi - x_lo, 0.5)
    p_x_mean = p_co[:, :, 0].mean(axis=1)
    is_end_cap = (np.abs(fn[:, 0]) > 0.78) & ((p_x_mean < x_lo + 0.14 * x_span) | (p_x_mean > x_hi - 0.14 * x_span))

    # Bark cylindrical UVs in TR-Upper [0.51..0.99] x [0.635..0.99]
    u_b0, u_b1 = UV_LOG_BARK[0]
    v_b0, v_b1 = UV_LOG_BARK[1]
    t_x = np.clip((p_co[:, :, 0] - x_lo) / x_span, 0.0, 1.0)
    ang = np.arctan2(p_co[:, :, 2] - 0.18, p_co[:, :, 1])
    t_ang = np.abs(ang) / math.pi  # Mirrored [0..1] eliminates atan2 branch seam across triangles!
    u_bark = u_b0 + (u_b1 - u_b0) * t_x
    v_bark = v_b0 + (v_b1 - v_b0) * t_ang

    # End-grain cap UVs in TR-Lower [0.51..0.99] x [0.51..0.620]
    u_e0, u_e1 = UV_LOG_END[0]
    v_e0, v_e1 = UV_LOG_END[1]
    u_end = u_e0 + (u_e1 - u_e0) * np.clip(0.5 + p_co[:, :, 1] * 0.9, 0.0, 1.0)
    v_end = v_e0 + (v_e1 - v_e0) * np.clip(0.5 + (p_co[:, :, 2] - 0.18) * 0.9, 0.0, 1.0)

    uv_flat = np.empty((n_polys, 3, 2), dtype=np.float32)
    uv_flat[:, :, 0] = np.where(is_end_cap[:, None], u_end, u_bark)
    uv_flat[:, :, 1] = np.where(is_end_cap[:, None], v_end, v_bark)
    uv_layer.data.foreach_set("uv", uv_flat.ravel())


def build_nanite_debris_from_raw3d(
    name: str,
    ply_path: Path,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    min_tris: int,
    max_tris: int,
    *,
    uv_mode: str,
    uv_region: Tuple[Tuple[float, float], Tuple[float, float]],
    tile_scale_m: float = 0.85,
    smooth_shading: bool = True,
    with_collision: bool = False,
) -> None:
    """Import sculpted Raw3D debris PLY, apply atlas-region UV0, and export Nanite binary FBX."""
    if not ply_path.is_file():
        raise FileNotFoundError(f"Missing Raw3D debris sculpt {ply_path}. Run tools/dcc/build_raw3d_sculpts.py first.")

    reset_scene_cm()
    bpy.ops.wm.ply_import(filepath=str(ply_path), forward_axis="Y", up_axis="Z")
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if len(mesh_objs) != 1:
        raise RuntimeError(f"Expected 1 imported mesh from {ply_path}, found {len(mesh_objs)}")

    obj = mesh_objs[0]
    obj.name = name
    mesh = obj.data
    mesh.name = name

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if any(len(p.vertices) != 3 for p in mesh.polygons):
        tri = obj.modifiers.new(name="Triangulate", type="TRIANGULATE")
        tri.quad_method = "BEAUTY"
        bpy.ops.object.modifier_apply(modifier=tri.name)

    n_verts = len(mesh.vertices)
    co = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    pts = co.reshape((n_verts, 3)).astype(np.float64)

    z_lo, z_hi = float(pts[:, 2].min()), float(pts[:, 2].max())
    pts[:, 2] = -below_origin_m + (pts[:, 2] - z_lo) * ((height_m + below_origin_m) / max(z_hi - z_lo, 1e-4))
    r_now = float(np.hypot(pts[:, 0], pts[:, 1]).max())
    if r_now > max_radius_m * 0.97:
        r_sc = (max_radius_m * 0.96) / r_now
        pts[:, 0] *= r_sc
        pts[:, 1] *= r_sc

    step = max(1, n_verts // 48)
    hull_pts_m = [(float(p[0]), float(p[1]), float(p[2])) for p in pts[::step]]

    mesh.vertices.foreach_set("co", (pts * float(CM_PER_M)).astype(np.float32).ravel())
    mesh.polygons.foreach_set("use_smooth", [bool(smooth_shading)] * len(mesh.polygons))
    mesh.update()

    if uv_mode == "log":
        _apply_fallen_log_uv0(mesh)
    else:
        apply_vectorized_box_uv0(mesh, tile_scale_m=tile_scale_m, u_range=uv_region[0], v_range=uv_region[1])
    ensure_single_material(obj, "M_MurimRock")

    tri_count = len(mesh.polygons)
    final_r = float(np.hypot(pts[:, 0], pts[:, 1]).max())
    print(
        f"[ART-017] {name}: {tri_count:,} tris "
        f"(H={float(pts[:, 2].max()):.2f}m, embed={float(pts[:, 2].min()):.2f}m, R={final_r:.2f}m <= {max_radius_m}m)"
    )
    assert min_tris <= tri_count <= max_tris, f"{name}: tri count {tri_count} outside [{min_tris}, {max_tris}]"
    if with_collision:
        create_convex_collision_from_points(f"UCX_{name}_01", hull_pts_m)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build all 4 ART-017 woodland debris & cobble FBXs (v0.1.4).")
    parser.add_argument("--raw3d-dir", default="ArtSource/Raw3D/Debris")
    parser.add_argument("--output-dir", default="Staging/Meshes/Debris")
    parser.add_argument("--seed", type=int, default=20260117)
    args = parser.parse_args(parse_script_args())

    raw_dir = Path(args.raw3d_dir)
    out_dir = Path(args.output_dir)

    build_woodland_fern(out_dir / "SM_Debris_Fern_01.fbx", seed=args.seed + 1)
    build_nanite_debris_from_raw3d(
        "SM_Debris_FallenLog_01",
        raw_dir / "Raw_Debris_FallenLog_01.ply",
        out_dir / "SM_Debris_FallenLog_01.fbx",
        height_m=0.78,
        max_radius_m=2.10,
        below_origin_m=0.22,
        min_tris=15000,
        max_tris=35000,
        uv_mode="log",
        uv_region=UV_LOG_BARK,
        smooth_shading=True,
        with_collision=True,
    )
    build_nanite_debris_from_raw3d(
        "SM_Debris_GroundStone_01",
        raw_dir / "Raw_Debris_GroundStone_01.ply",
        out_dir / "SM_Debris_GroundStone_01.fbx",
        height_m=0.56,
        max_radius_m=0.95,
        below_origin_m=0.17,
        min_tris=15000,
        max_tris=25000,
        uv_mode="box",
        uv_region=UV_STONE,
        tile_scale_m=0.78,
        smooth_shading=False,
        with_collision=False,
    )
    build_nanite_debris_from_raw3d(
        "SM_Debris_CobbleScatter_01",
        raw_dir / "Raw_Debris_CobbleScatter_01.ply",
        out_dir / "SM_Debris_CobbleScatter_01.fbx",
        height_m=0.28,
        max_radius_m=1.35,
        below_origin_m=0.12,
        min_tris=15000,
        max_tris=25000,
        uv_mode="box",
        uv_region=UV_COBBLE,
        tile_scale_m=0.58,
        smooth_shading=True,
        with_collision=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
