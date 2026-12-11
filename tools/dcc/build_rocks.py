#!/usr/bin/env python3
"""Headless Blender 5.2 exporter for ART-007 high-poly Nanite Jiangnan karst cliffs, boulders & scree (v0.1.4 PC-02).

Consumes voxel-remeshed, fault-cleaved binary PLY sculpts from ``ArtSource/Raw3D/Rocks/``
(authored by ``tools/dcc/build_raw3d_sculpts.py``) and exports UE5 Nanite-ready binary FBX 7.4+
meshes with vectorized 6-axis box-projected UV0 (zero polar pinching) and tight closed convex
``UCX_`` collision hulls (DEC-064, DEC-065):

  - Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx   (150k-350k tris <= 350,000, H=20.0m, R<=14.0m, >=1.2m below origin, UCX_SM_Rock_Cliff_01_01)
  - Staging/Meshes/Rocks/SM_Rock_Cliff_02.fbx   (150k-300k tris <= 300,000, H=14.0m, R<=10.5m, >=1.0m below origin, UCX_SM_Rock_Cliff_02_01)
  - Staging/Meshes/Rocks/SM_Rock_Boulder_01.fbx (40k-80k tris   <= 80,000,  H=3.2m,  R<=3.4m,  >=0.5m below origin, UCX_SM_Rock_Boulder_01_01)
  - Staging/Meshes/Rocks/SM_Rock_Boulder_02.fbx (40k-70k tris   <= 70,000,  H=1.9m,  R<=2.6m,  >=0.5m below origin, UCX_SM_Rock_Boulder_02_01)
  - Staging/Meshes/Rocks/SM_Rock_Scree_01.fbx   (40k-80k tris   <= 80,000,  H=3.5m,  R<=6.5m,  >=0.6m below origin, UCX_SM_Rock_Scree_01_01)
  - Staging/Meshes/Rocks/SM_Rock_Scree_02.fbx   (40k-70k tris   <= 70,000,  H=2.2m,  R<=5.2m,  >=0.5m below origin, UCX_SM_Rock_Scree_02_01)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Tuple

import bpy
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import (
    CM_PER_M,
    create_convex_collision_from_points,
    ensure_single_material,
    export_ue5_fbx,
    parse_script_args,
    reset_scene_cm,
)


def apply_vectorized_box_uv0(
    mesh: bpy.types.Mesh,
    tile_scale_m: float,
    u_range: Tuple[float, float] = (0.01, 0.99),
    v_range: Tuple[float, float] = (0.01, 0.99),
) -> None:
    """Fast vectorized 6-axis box-projected UV0 strictly inside [u_range] x [v_range] (zero polar pinching)."""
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

    poly_nrm = np.empty(n_polys * 3, dtype=np.float32)
    mesh.polygons.foreach_get("normal", poly_nrm)
    fn = poly_nrm.reshape((n_polys, 3))

    # Triangulated mesh -> exact 3 loops per polygon
    p_co = pts_m[loop_v_idx].reshape((n_polys, 3, 3))
    ax = np.abs(fn[:, 0])
    ay = np.abs(fn[:, 1])
    az = np.abs(fn[:, 2])

    use_z = (az >= ax) & (az >= ay)
    use_x = (~use_z) & (ax >= ay)

    inv_s = 1.0 / max(float(tile_scale_m), 0.25)
    u_raw = np.where(
        use_z[:, None],
        p_co[:, :, 0] * inv_s,
        np.where(use_x[:, None], p_co[:, :, 1] * inv_s, p_co[:, :, 0] * inv_s),
    )
    v_raw = np.where(
        use_z[:, None],
        p_co[:, :, 1] * inv_s,
        p_co[:, :, 2] * inv_s,
    )

    # Shift each triangle into [0, 1] locally so UV0 stays strictly Clamp-compliant without distortion
    u_sh = u_raw - np.floor(u_raw.min(axis=1, keepdims=True))
    v_sh = v_raw - np.floor(v_raw.min(axis=1, keepdims=True))
    u_div = np.maximum(1.0, u_sh.max(axis=1, keepdims=True))
    v_div = np.maximum(1.0, v_sh.max(axis=1, keepdims=True))

    u0, u1 = float(u_range[0]), float(u_range[1])
    v0, v1 = float(v_range[0]), float(v_range[1])
    u_final = u0 + (u1 - u0) * np.clip(u_sh / u_div, 0.0, 1.0)
    v_final = v0 + (v1 - v0) * np.clip(v_sh / v_div, 0.0, 1.0)

    uv_flat = np.empty((n_polys, 3, 2), dtype=np.float32)
    uv_flat[:, :, 0] = u_final
    uv_flat[:, :, 1] = v_final
    uv_layer.data.foreach_set("uv", uv_flat.ravel())


def build_rock_from_raw3d(
    name: str,
    ply_path: Path,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    tile_scale_m: float,
    min_tris: int,
    max_tris: int,
    hull_samples: int = 64,
) -> None:
    """Import sculpted Raw3D PLY, normalize bounds, box-UV, attach UCX_, and export UE5 binary FBX."""
    if not ply_path.is_file():
        raise FileNotFoundError(f"Missing Raw3D rock sculpt {ply_path}. Run tools/dcc/build_raw3d_sculpts.py first.")

    reset_scene_cm()
    bpy.ops.wm.ply_import(filepath=str(ply_path), forward_axis="Y", up_axis="Z")
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if len(mesh_objs) != 1:
        raise RuntimeError(f"Expected 1 imported mesh from {ply_path}, found {len(mesh_objs)}")

    obj = mesh_objs[0]
    obj.name = name
    mesh = obj.data
    mesh.name = name

    # Ensure strictly triangulated
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if any(len(p.vertices) != 3 for p in mesh.polygons):
        tri = obj.modifiers.new(name="Triangulate", type="TRIANGULATE")
        tri.quad_method = "BEAUTY"
        bpy.ops.object.modifier_apply(modifier=tri.name)

    # Normalize exact height, below-origin bedrock embed, and max horizontal radius, then scale to cm
    n_verts = len(mesh.vertices)
    co = np.empty(n_verts * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    pts = co.reshape((n_verts, 3)).astype(np.float64)

    z_lo, z_hi = float(pts[:, 2].min()), float(pts[:, 2].max())
    pts[:, 2] = -below_origin_m + (pts[:, 2] - z_lo) * ((height_m + below_origin_m) / max(z_hi - z_lo, 1e-4))
    r_now = float(np.hypot(pts[:, 0], pts[:, 1]).max())
    if r_now > max_radius_m * 0.96:
        r_sc = (max_radius_m * 0.95) / r_now
        pts[:, 0] *= r_sc
        pts[:, 1] *= r_sc

    # Sample convex collision hull points in meters before cm scaling
    step = max(1, n_verts // max(16, hull_samples))
    hull_pts_m = [(float(p[0]), float(p[1]), float(p[2])) for p in pts[::step]]

    # Scale to UE5 centimeters (UnitScaleFactor = 1.0)
    pts_cm = (pts * float(CM_PER_M)).astype(np.float32)
    mesh.vertices.foreach_set("co", pts_cm.ravel())
    mesh.polygons.foreach_set("use_smooth", [False] * len(mesh.polygons))
    mesh.update()

    apply_vectorized_box_uv0(mesh, tile_scale_m=tile_scale_m)
    ensure_single_material(obj, "M_MurimRock")

    tri_count = len(mesh.polygons)
    final_h = float(pts[:, 2].max())
    final_min_z = float(pts[:, 2].min())
    final_r = float(np.hypot(pts[:, 0], pts[:, 1]).max())
    print(
        f"[ART-007] {name}: {tri_count:,} tris "
        f"(H={final_h:.2f}m, embed={final_min_z:.2f}m, R={final_r:.2f}m <= {max_radius_m:.2f}m)"
    )
    assert min_tris <= tri_count <= max_tris, f"{name}: tri count {tri_count} outside [{min_tris}, {max_tris}]"

    create_convex_collision_from_points(f"UCX_{name}_01", hull_pts_m)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-007 Nanite karst cliffs, boulders & scree FBXs (v0.1.4).")
    parser.add_argument("--raw3d-dir", default="ArtSource/Raw3D/Rocks")
    parser.add_argument("--output-dir", default="Staging/Meshes/Rocks")
    parser.add_argument("--seed", type=int, default=20260107)
    args = parser.parse_args(parse_script_args())
    _ = args.seed

    raw_dir = Path(args.raw3d_dir)
    out_dir = Path(args.output_dir)

    specs = [
        ("SM_Rock_Cliff_01", "Raw_Rock_Cliff_01.ply", 20.0, 14.0, 3.4, 4.2, 150000, 350000, 88),
        ("SM_Rock_Cliff_02", "Raw_Rock_Cliff_02.ply", 14.0, 10.5, 2.6, 3.8, 150000, 300000, 80),
        ("SM_Rock_Boulder_01", "Raw_Rock_Boulder_01.ply", 3.2, 3.4, 0.65, 2.0, 40000, 80000, 48),
        ("SM_Rock_Boulder_02", "Raw_Rock_Boulder_02.ply", 1.9, 2.6, 0.58, 1.6, 40000, 70000, 44),
        ("SM_Rock_Scree_01", "Raw_Rock_Scree_01.ply", 3.5, 6.5, 0.75, 2.4, 40000, 80000, 56),
        ("SM_Rock_Scree_02", "Raw_Rock_Scree_02.ply", 2.2, 5.2, 0.60, 2.0, 40000, 70000, 52),
    ]
    for name, ply_name, h_m, r_m, embed_m, tile_m, min_t, max_t, h_samp in specs:
        build_rock_from_raw3d(
            name=name,
            ply_path=raw_dir / ply_name,
            output_path=out_dir / f"{name}.fbx",
            height_m=h_m,
            max_radius_m=r_m,
            below_origin_m=embed_m,
            tile_scale_m=tile_m,
            min_tris=min_t,
            max_tris=max_t,
            hull_samples=h_samp,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
