#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-017 Woodland Floor Debris & Shoreline Cobbles (DEC-057).

  - SM_Debris_Fern_01.fbx:
      <= 680 tris, H 0.65 m (±10%), R <= 0.85 m, Nanite off, no collision.
      11-frond outward-arching woodland fern star rosette mapped onto the crisp central vertical
      pinnate frond of T_Woodland_Debris_D.png TL (eliminating the 46-card spherical puffball!),
      with natural 3D outward normals (mean_nz ~ 0.55, LINT-ART-09) and deep root AO.
  - SM_Debris_FallenLog_01.fbx   (<= 4,800 tris, Nanite on, UCX_SM_Debris_FallenLog_01_01, from Raw3D)
  - SM_Debris_GroundStone_01.fbx (<= 3,200 tris, Nanite on, no collision, from Raw3D)
  - SM_Debris_CobbleScatter_01.fbx (<= 3,200 tris, Nanite on, no collision, from Raw3D)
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
    export_raw3d_solid_fbx,
    export_ue5_fbx,
    finalize_render_mesh,
    normalize_foliage_bounds,
    parse_script_args,
    reset_scene_cm,
)
from dcc_common import append_three_col_ribbon_faces

REPO_ROOT = SCRIPT_DIR.parents[1]

# Crisp vertical central pinnate fern frond strip inside TL quadrant of T_Woodland_Debris_D.png
UV_SINGLE_FROND_U = (0.175, 0.325)
UV_SINGLE_FROND_V = (0.515, 0.855)


def _add_arching_fern_frond(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    azimuth: float,
    frond_len: float,
    frond_width: float,
    rise_peak: float,
    tip_z: float,
    roll_rad: float,
    subdiv_v: int = 4,
) -> None:
    """Build a 3-column cupped parabolic arching pinnate fern frond radiating from the crown root."""
    out_xy = Vector((math.cos(azimuth), math.sin(azimuth), 0.0))
    right_0 = Vector((-out_xy.y, out_xy.x, 0.0))
    up_0 = Vector((0.0, 0.0, 1.0))
    right = (right_0 * math.cos(roll_rad) + up_0 * math.sin(roll_rad)).normalized()

    rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for iv in range(subdiv_v + 1):
        t = iv / float(subdiv_v)
        r_dist = 0.03 + frond_len * (t ** 0.92)
        # True botanical fern arch: rises steeply from crown, peaks near mid-frond, arches outward/downward at tip
        z_arch = rise_peak * math.sin(t * math.pi * 0.88) * (1.0 - 0.18 * t) + tip_z * math.sin(t * math.pi * 0.52)
        p_mid = out_xy * r_dist + Vector((0.0, 0.0, max(0.01, z_arch)))

        # Pinnate fern silhouette width profile: slender stem -> broad mid pinnae -> pointed tip
        w_row = frond_width * (0.24 + 0.92 * math.sin(min(1.0, t * 1.04) * math.pi * 0.88))
        cup = 0.045 * w_row
        vl = bm.verts.new(p_mid - right * (0.5 * w_row) + Vector((0.0, 0.0, cup)))
        vc = bm.verts.new(p_mid - Vector((0.0, 0.0, cup * 0.5)))
        vr = bm.verts.new(p_mid + right * (0.5 * w_row) + Vector((0.0, 0.0, cup)))
        rows.append((vl, vc, vr))

    append_three_col_ribbon_faces(bm, (uv_layer, tag_layer, 1), rows, UV_SINGLE_FROND_U, UV_SINGLE_FROND_V)


def build_woodland_fern(output_path: Path, seed: int) -> None:
    """11-frond + 5-inner-frond outward-arching woodland fern star rosette (<= 680 tris, LINT-ART-09)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.66  # Inside 0.65 m ±10%
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Outer 11 sweeping pinnate fronds forming an unmistakable star-rosette from -45/-55 deg top-down!
    n_outer = 11
    for i in range(n_outer):
        az = i * (2.0 * math.pi / float(n_outer)) + rng.uniform(-0.12, 0.12)
        _add_arching_fern_frond(
            bm,
            uv_layer,
            tag_layer,
            azimuth=az,
            frond_len=rng.uniform(0.68, 0.82),
            frond_width=rng.uniform(0.32, 0.40),
            rise_peak=rng.uniform(0.44, 0.56),
            tip_z=rng.uniform(-0.04, 0.05),
            roll_rad=rng.uniform(-0.18, 0.18),
            subdiv_v=4,
        )

    # Mid-tier 7 steeper ascending fronds giving layered 3D rosette depth without spherical puffball!
    n_inner = 7
    for i in range(n_inner):
        az = (i + 0.5) * (2.0 * math.pi / float(n_inner)) + rng.uniform(-0.14, 0.14)
        _add_arching_fern_frond(
            bm,
            uv_layer,
            tag_layer,
            azimuth=az,
            frond_len=rng.uniform(0.46, 0.58),
            frond_width=rng.uniform(0.26, 0.33),
            rise_peak=rng.uniform(0.52, 0.66),
            tip_z=rng.uniform(0.24, 0.36),
            roll_rad=rng.uniform(-0.20, 0.20),
            subdiv_v=3,
        )

    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.98, radius_target=0.96)

    def fern_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x, co_m.y, 0.0))
        if radial.length > 1e-4:
            radial.normalize()
        out_n = (radial * 0.62 + Vector((0.0, 0.0, 0.56))).normalized()
        fn = -face_n if face_n.z < 0.0 else face_n
        blended = (out_n * 0.65 + fn * 0.35).normalized()
        if blended.z < 0.22:
            blended = Vector((blended.x, blended.y, 0.38)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        r_dist = min(1.0, math.hypot(co_m.x, co_m.y) / max(max_radius_m * 0.85, 0.1))
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = max(h_frac ** 1.3, r_dist ** 1.35)
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        ao = 0.06 + 0.94 * max(h_frac * 0.85, r_dist)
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
    assert tri_count <= 680, f"SM_Debris_Fern_01 exceeded 680 tris: {tri_count}"
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build all 4 ART-017 woodland debris & cobble FBXs (DEC-057).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Debris")
    parser.add_argument("--raw3d-dir", default=str(REPO_ROOT / "ArtSource" / "Raw3D" / "Debris"))
    parser.add_argument("--seed", type=int, default=20260117)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)
    raw_dir = Path(args.raw3d_dir)

    build_woodland_fern(out_dir / "SM_Debris_Fern_01.fbx", seed=args.seed + 1)

    solid_specs = (
        ("Raw3D_Debris_FallenLog_01.ply", "SM_Debris_FallenLog_01", 4800, True, 52.0),
        ("Raw3D_Debris_GroundStone_01.ply", "SM_Debris_GroundStone_01", 3200, False, 46.0),
        ("Raw3D_Debris_CobbleScatter_01.ply", "SM_Debris_CobbleScatter_01", 3200, False, 65.0),
    )
    for ply_name, mesh_name, max_tris, with_col, crease_deg in solid_specs:
        export_raw3d_solid_fbx(
            ply_path=raw_dir / ply_name,
            mesh_name=mesh_name,
            output_path=out_dir / f"{mesh_name}.fbx",
            max_tris=max_tris,
            with_collision=with_col,
            crease_deg=crease_deg,
        )
        print(f"[ART-017] Exported {mesh_name}.fbx from ArtSource/Raw3D/Debris/{ply_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
