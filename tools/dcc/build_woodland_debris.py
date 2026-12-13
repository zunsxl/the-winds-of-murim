#!/usr/bin/env python3
"""Headless Blender 5.2 exporter for ART-017 Woodland Floor Debris & Shoreline Cobble Scatter.

Contract (docs/specs/v0.2.0-technical-spec.md, DEC-055 Family 1 Option A, ArtSource/ART_README.md §3.1):
  All 4 meshes map cleanly into the 2048x2048 2x2 atlas T_Woodland_Debris_D.png:
  - Staging/Meshes/Debris/SM_Debris_Fern_01.fbx:
      <= 950 tris, H 0.65 m (±10%), R <= 0.85 m, Nanite off, no collision, TL UV quadrant, WindWeights (B=1.0), LINT-ART-09.
  - Staging/Meshes/Debris/SM_Debris_FallenLog_01.fbx:
      15k-35k tris (<= 35,000), H 0.75 m (±10%), R <= 2.10 m, >= 0.20 m below origin, Nanite on,
      UCX_SM_Debris_FallenLog_01_01, sculpted from ArtSource/Raw3D/Debris/Raw_Debris_FallenLog_01.ply.
  - Staging/Meshes/Debris/SM_Debris_GroundStone_01.fbx:
      15k-25k tris (<= 25,000), H 0.55 m (±10%), R <= 0.95 m, >= 0.15 m below origin, Nanite on,
      UCX_SM_Debris_GroundStone_01_01, sculpted from ArtSource/Raw3D/Debris/Raw_Debris_GroundStone_01.ply.
  - Staging/Meshes/Debris/SM_Debris_CobbleScatter_01.fbx:
      15k-25k tris (<= 25,000), H 0.28 m (±10%), R <= 1.35 m, >= 0.10 m below origin, Nanite on,
      UCX_SM_Debris_CobbleScatter_01_01, sculpted from ArtSource/Raw3D/Debris/Raw_Debris_CobbleScatter_01.ply.
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from itertools import product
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
from build_shuangjin_world_infra import stable_fbx_metadata
from dcc_common import extract_tri_mesh_arrays

# ArtSource/ART_README.md §3.1 T_Woodland_Debris_D.png safe Blender UV0 regions
UV_FERN = ((0.014, 0.486), (0.512, 0.855))      # TL: Arched Woodland Fern Rosette (alpha cutout)
UV_LOG_BARK = ((0.51, 0.99), (0.635, 0.99))     # TR-Upper: Mossy decaying timber bark (horiz. seamless)
UV_LOG_END = ((0.51, 0.99), (0.51, 0.620))      # TR-Lower: Weathered cut timber end-grain rings
UV_STONE = ((0.015, 0.485), (0.015, 0.485))     # BL: Moss-draped Jiangnan limestone stone
UV_COBBLE = ((0.515, 0.985), (0.015, 0.485))    # BR: Smooth water-worn shoreline river cobbles


def _add_arched_fern_frond(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    base: Vector,
    out_dir: Vector,
    length: float,
    peak_h: float,
    max_width: float,
    tip_droop: float,
    v_fold: float,
    use_right_frond_uv: bool,
    roll_rad: float = 0.0,
    subdiv_v: int = 5,
) -> None:
    """Build a single gracefully arched, V-folded 3D drooping fern frond mapped along one pinnate TL frond spine.

    Eliminates flat circular frisbee disks by carving individual curved 3D fern fronds radiating
    with clear open shadows between fronds from a dark mossy central rhizome crown (AR-P1-01).
    """
    out_xy = Vector((out_dir.x, out_dir.y, 0.0))
    if out_xy.length < 1e-6:
        out_xy = Vector((1.0, 0.0, 0.0))
    out_xy.normalize()
    right0 = Vector((-out_xy.y, out_xy.x, 0.0)).normalized()

    # Skewed single-frond UV spine in T_Woodland_Debris_D.png TL (stem at U=0.252, V=0.518 -> frond tip at V=0.848)
    u_base = 0.252
    u_tip = 0.354 if use_right_frond_uv else 0.144
    v_base, v_tip = 0.518, 0.848

    rows = []
    uv_rows = []
    for iv in range(subdiv_v + 1):
        t = iv / float(subdiv_v)
        # Graceful fountain arch: rises steeply from dark central crown -> arches outward -> droops at tip
        horiz = length * (t ** 0.92)
        z_arch = peak_h * math.sin((t ** 0.78) * math.pi * 0.84) - tip_droop * (t ** 2.4)
        z_arch = max(0.02, z_arch)
        p_mid = base + out_xy * horiz + Vector((0.0, 0.0, z_arch))

        # Local frond width tapers smoothly at dark base stem and pointed frond apex
        w_prof = 0.28 + 0.72 * math.sin(max(0.0, min(1.0, t ** 0.82)) * math.pi)
        if iv == subdiv_v:
            w_prof = 0.18
        hw = 0.5 * max_width * w_prof
        up_vec = Vector((0.0, 0.0, 1.0))
        r_vec = (right0 * math.cos(roll_rad) + up_vec * math.sin(roll_rad)).normalized()
        u_local = (up_vec * math.cos(roll_rad) - right0 * math.sin(roll_rad)).normalized()

        # Subtle V-fold along frond midrib catches dappled woodland light realistically
        fold = v_fold * w_prof
        vl = bm.verts.new(p_mid - r_vec * hw + u_local * fold)
        vc = bm.verts.new(p_mid - u_local * (fold * 0.35))
        vr = bm.verts.new(p_mid + r_vec * hw + u_local * fold)
        rows.append((vl, vc, vr))

        uc = u_base + (u_tip - u_base) * t
        du = 0.062 * (0.38 + 0.62 * w_prof)
        vv = v_base + (v_tip - v_base) * t
        uv_rows.append((
            (max(0.014, uc - du), vv),
            (uc, vv),
            (min(0.486, uc + du), vv),
        ))

    for iv in range(subdiv_v):
        vl0, vc0, vr0 = rows[iv]
        vl1, vc1, vr1 = rows[iv + 1]
        ul0, uc0, ur0 = uv_rows[iv]
        ul1, uc1, ur1 = uv_rows[iv + 1]
        for quad, uvs in (
            ((vl0, vc0, vc1, vl1), (ul0, uc0, uc1, ul1)),
            ((vc0, vr0, vr1, vc1), (uc0, ur0, ur1, uc1)),
        ):
            try:
                f = bm.faces.new(quad)
            except ValueError:
                continue
            f[tag_layer] = 1
            for lp, uv in zip(f.loops, uvs):
                lp[uv_layer].uv = uv


def build_woodland_fern(output_path: Path, seed: int) -> None:
    """Gracefully arched, separated 3D drooping woodland fern fronds radiating from a dark mossy crown (REM1: <= 950 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.65
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Small dark mossy central rhizome/stem crown (anchors frond bases cleanly on sloped hillsides)
    crown_n = 7
    crown_ring = []
    for ci in range(crown_n):
        ca = ci * (math.tau / float(crown_n)) + rng.uniform(-0.12, 0.12)
        cr = rng.uniform(0.08, 0.12)
        crown_ring.append(bm.verts.new(Vector((math.cos(ca) * cr, math.sin(ca) * cr, 0.0))))
    crown_top = bm.verts.new(Vector((0.0, 0.0, 0.09)))
    for ci in range(crown_n):
        cn = (ci + 1) % crown_n
        try:
            f = bm.faces.new((crown_ring[ci], crown_ring[cn], crown_top))
            f[tag_layer] = 1
            for lp, uv in zip(f.loops, ((0.236, 0.514), (0.268, 0.514), (0.252, 0.548))):
                lp[uv_layer].uv = uv
        except ValueError:
            pass

    # 2. Inner upright arching tier: 6 distinct tall fronds with crisp separation (6 * 20 = 120 tris)
    for i in range(6):
        ang = i * (math.tau / 6.0) + rng.uniform(-0.24, 0.24)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        _add_arched_fern_frond(
            bm,
            uv_layer,
            tag_layer,
            base=Vector((math.cos(ang) * 0.03, math.sin(ang) * 0.03, 0.02)),
            out_dir=out_dir,
            length=rng.uniform(0.50, 0.66),
            peak_h=height_m * (1.02 if i == 0 else rng.uniform(0.84, 1.00)),
            max_width=rng.uniform(0.24, 0.32),
            tip_droop=rng.uniform(0.10, 0.18),
            v_fold=0.032,
            use_right_frond_uv=(i % 2 == 0),
            roll_rad=rng.uniform(-0.18, 0.18),
            subdiv_v=5,
        )

    # 3. Outer sweeping gracefully drooping fern fronds: 10 separated fronds (10 * 20 = 200 tris; total ~327 <= 950)
    for i in range(10):
        ang = i * (math.tau / 10.0) + 0.31 + rng.uniform(-0.20, 0.20)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        _add_arched_fern_frond(
            bm,
            uv_layer,
            tag_layer,
            base=Vector((math.cos(ang) * 0.05, math.sin(ang) * 0.05, 0.01)),
            out_dir=out_dir,
            length=rng.uniform(0.68, 0.84),
            peak_h=height_m * rng.uniform(0.54, 0.74),
            max_width=rng.uniform(0.26, 0.36),
            tip_droop=rng.uniform(0.20, 0.32),
            v_fold=0.036,
            use_right_frond_uv=(i % 2 == 1),
            roll_rad=rng.uniform(-0.22, 0.22),
            subdiv_v=5,
        )

    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.98, radius_target=0.97)

    def fern_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x / max(max_radius_m, 0.1), co_m.y / max(max_radius_m, 0.1), 0.0))
        dome = (radial * 0.26 + Vector((0.0, 0.0, 0.74))).normalized()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (dome * 0.68 + fn * 0.32).normalized()
        if blended.z < 0.38:
            blended = Vector((blended.x, blended.y, 0.56)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        r_dist = min(1.0, math.hypot(co_m.x, co_m.y) / max(max_radius_m * 0.85, 0.1))
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = max(h_frac ** 1.3, r_dist ** 1.4)
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        # Deep dark mossy crown AO at center -> sunlit frond tips
        ao = 0.10 + 0.90 * max(h_frac * 0.85, r_dist ** 0.9)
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
    extracted = extract_tri_mesh_arrays(mesh, CM_PER_M)
    if extracted is None:
        return
    uv_layer, pts_m, p_co, fn = extracted
    n_polys = len(fn)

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
        if name == "SM_Debris_FallenLog_01":
            hull_pts_m = pts[::max(1, n_verts // 48)]
        else:
            # Keep all six axis extrema and sample the eight diagonals in
            # unit-box space so low, wide clusters keep their full height.
            diagonals = np.array(list(product((-1, 1), repeat=3)))
            support = (pts / np.ptp(pts, axis=0)) @ diagonals.T
            indices = np.concatenate((pts.argmin(0), pts.argmax(0), support.argmax(0)))
            hull_pts_m = pts[np.unique(indices)]
        create_convex_collision_from_points(f"UCX_{name}_01", hull_pts_m.tolist())
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-017 woodland debris & cobble FBXs.")
    parser.add_argument("--stones-only", action="store_true", help="Export only GroundStone and CobbleScatter.")
    parser.add_argument("--raw3d-dir", default="ArtSource/Raw3D/Debris")
    parser.add_argument("--output-dir", default="Staging/Meshes/Debris")
    parser.add_argument("--seed", type=int, default=20260117)
    args = parser.parse_args([v for v in parse_script_args() if v not in ("-NoProfile", "-NonInteractive")])

    raw_dir = Path(args.raw3d_dir)
    out_dir = Path(args.output_dir)

    with stable_fbx_metadata():
        build_stones(raw_dir, out_dir)
    if args.stones_only:
        return 0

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
    return 0


def build_stones(raw_dir: Path, out_dir: Path) -> None:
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
        with_collision=True,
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
        with_collision=True,
    )


if __name__ == "__main__":
    raise SystemExit(main())
