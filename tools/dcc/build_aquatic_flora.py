#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-018 Calm-Pool Aquatic Flora (v0.1.1).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, ArtSource/ART_README.md §3.1):
  Both meshes map cleanly into T_Aquatic_Flora_D.png (1024x1024 2x2 atlas):
  - Staging/Meshes/Aquatic/SM_Aquatic_WaterLily_01.fbx:
      <= 380 tris, H 0.22 m, R <= 1.25 m, no collision, seated cleanly at Z = 0.0 waterline;
      floating water-lily/lotus pad cluster (TL pads + TR delicate ivory-blush blooms),
      WindWeights.R gentle bob weight [0, 1], B = 1.0, upward normals +Z (LINT-ART-09).
  - Staging/Meshes/Aquatic/SM_Aquatic_SubmergedRush_01.fbx:
      <= 320 tris, H 0.40 m above origin (0.75 m total height: 0.35 m submerged base below origin
      + 0.40 m emergent tips above Z = 0), R <= 0.60 m, no collision;
      BL & BR slender dark-olive submerged shallow-water rush tufts, WindWeights.B = 1.0, LINT-ART-09.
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
    add_domed_pad,
    export_ue5_fbx,
    finalize_render_mesh,
    normalize_foliage_bounds,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Aquatic_Flora_D.png (V_blender = 1.0 - V_image)
UV_LILY_PADS = ((0.01, 0.49), (0.51, 0.99))      # TL: Floating notched water-lily pads
UV_LILY_BLOOMS = ((0.51, 0.99), (0.51, 0.99))    # TR: Delicate ivory-blush blooms + small pads
UV_RUSH_1 = ((0.01, 0.49), (0.01, 0.49))         # BL: Submerged shallow-water rush tuft 1
UV_RUSH_2 = ((0.51, 0.99), (0.01, 0.49))         # BR: Submerged shallow-water rush tuft 2


def build_water_lily_cluster(output_path: Path, seed: int) -> None:
    """Floating water-lily/lotus pad & bloom cluster seated at Z=0.0 waterline (H=0.22 m, R<=1.25 m, <=380 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.22
    max_radius_m = 1.25

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Floating pad clusters (TL notched pads: 4 gently undulating overlapping floating sheets right at Z=0.01..0.04 m)
    pad_placements = [
        ( 0.00,  0.00, 0.015, 0.92, 0.92, 0.25, UV_LILY_PADS,   0.025),
        ( 0.48,  0.34, 0.022, 0.80, 0.78, 1.55, UV_LILY_PADS,   0.022),
        (-0.50,  0.26, 0.018, 0.84, 0.82, 2.75, UV_LILY_PADS,   0.022),
        (-0.22, -0.48, 0.020, 0.78, 0.76, 4.10, UV_LILY_PADS,   0.020),
        # 2. Delicate ivory-blush seasonal blooms + small pads (TR quadrant) lifted softly for 3D petal volume
        ( 0.26, -0.22, 0.035, 0.76, 0.74, 0.85, UV_LILY_BLOOMS, 0.095),
        (-0.18,  0.18, 0.040, 0.68, 0.68, 3.45, UV_LILY_BLOOMS, 0.115),
    ]

    for cx, cy, cz, pw, pl, yaw, uv_bounds, dome_h in pad_placements:
        fwd = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        add_domed_pad(
            bm,
            uv_layer,
            tag_layer,
            center=Vector((cx, cy, cz)),
            forward=fwd,
            width=pw,
            length=pl,
            dome_height=dome_h,
            pitch_rad=rng.uniform(-0.04, 0.04),
            u_range=uv_bounds[0],
            v_range=uv_bounds[1],
            tag_value=1,
            grid_u=2,
            grid_v=2,
        )

    # Slight lifted crossed bloom-crown cards over the 2 blooms so ivory-blush petals catch low sun at -35 deg!
    for bx, by, yaw0 in ((0.26, -0.22, 0.6), (-0.18, 0.18, 2.2)):
        for k in range(2):
            ang = yaw0 + k * (math.pi * 0.5)
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tilt = 0.78  # Gently open lotus cup angle (~45 deg)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=Vector((bx, by, 0.11)),
                right=right_dir,
                up=up_dir,
                width=0.46,
                height=0.22,
                bend=0.04,
                u_range=UV_LILY_BLOOMS[0],
                v_range=UV_LILY_BLOOMS[1],
                tag_value=1,
                subdiv_v=1,
                ensure_upward_normal=True,
                desired_normal=Vector((out_dir.x * 0.25, out_dir.y * 0.25, 0.97)).normalized(),
            )

    # Seat cleanly at Z = 0.0 waterline, exact height = 0.22 m, radius <= 1.25 m
    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.96, radius_target=0.95)

    def lily_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x / max(max_radius_m, 0.1), co_m.y / max(max_radius_m, 0.1), 0.0))
        up = (radial * 0.12 + Vector((0.0, 0.0, 0.88))).normalized()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (up * 0.82 + fn * 0.18).normalized()
        if blended.z < 0.55:
            blended = Vector((blended.x, blended.y, 0.78)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        # Gentle radial waterline bob weight: 0.0 at cluster center stem -> 0.96 at outer pad rims (LINT-ART-07!)
        r_frac = min(1.0, math.hypot(co_m.x, co_m.y) / max(max_radius_m * 0.85, 0.1))
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_bob = max(0.0, min(1.0, (r_frac ** 1.15) * (0.85 + 0.15 * h_frac)))
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        ao = 0.72 + 0.28 * h_frac
        return (r_bob, phase, 1.0 if tag == 1 else 0.0, ao)

    obj = finalize_render_mesh(
        bm,
        "SM_Aquatic_WaterLily_01",
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=lily_normal,
    )
    tri_count = len(obj.data.polygons)
    print(f"[ART-018] SM_Aquatic_WaterLily_01: {tri_count} tris (H={height_m}m, R<={max_radius_m}m)")
    assert tri_count <= 380, f"SM_Aquatic_WaterLily_01 exceeded 380 tris: {tri_count}"
    export_ue5_fbx(output_path)


def build_submerged_rush(output_path: Path, seed: int) -> None:
    """Shallow-water submerged rush tuft (0.75 m total: -0.35 m below Z=0 -> +0.40 m emergent tips, R<=0.60 m, <=320 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    emergent_h = 0.40
    submerged_d = 0.36  # Strictly >= 0.35 m below origin
    total_h = emergent_h + submerged_d
    max_radius_m = 0.60

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 18 slender gracefully fanned shallow-water rush cards (18 * 8 = 144 tris <= 320)
    # Rooted at z = -0.36 m on shallow pool bed, emerging cleanly to z = +0.40 m above waterline!
    sheaves = [
        ( 0.00,  0.00, 1.00, 7),
        ( 0.14,  0.10, 0.92, 4),
        (-0.13,  0.12, 0.88, 4),
        ( 0.02, -0.15, 0.90, 3),
    ]
    card_idx = 0
    for s_idx, (cx, cy, h_mult, n_cards) in enumerate(sheaves):
        for ci in range(n_cards):
            ang = (ci * 2.0 * math.pi / float(n_cards)) + s_idx * 0.78 + rng.uniform(-0.22, 0.22)
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tilt = rng.uniform(0.06, 0.26)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

            c_h = total_h * h_mult * (1.0 if (s_idx == 0 and ci == 0) else rng.uniform(0.80, 0.98))
            c_w = rng.uniform(0.32, 0.46)
            base = Vector((cx + rng.uniform(-0.04, 0.04), cy + rng.uniform(-0.04, 0.04), -submerged_d))
            uv_bounds = UV_RUSH_1 if (card_idx % 2 == 0) else UV_RUSH_2
            card_idx += 1

            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=base + up_dir * (c_h * 0.50),
                right=right_dir,
                up=up_dir,
                width=c_w,
                height=c_h,
                bend=rng.uniform(0.035, 0.068),
                u_range=uv_bounds[0],
                v_range=uv_bounds[1],
                tag_value=1,
                subdiv_v=2,
                ensure_upward_normal=True,
                desired_normal=Vector((out_dir.x * 0.30, out_dir.y * 0.30, 0.95)).normalized(),
            )

    # Normalize exact vertical span [-submerged_d, +emergent_h] (so max_up_m == 0.40 m and min_up_m == -0.36 m!)
    zs = [v.co.z for v in bm.verts]
    z_lo, z_hi = min(zs), max(zs)
    z_sc = total_h / max(z_hi - z_lo, 1e-4)
    for v in bm.verts:
        v.co.z = -submerged_d + (v.co.z - z_lo) * z_sc
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * 0.95:
        r_sc = (max_radius_m * 0.94) / cur_r
        for v in bm.verts:
            v.co.x *= r_sc
            v.co.y *= r_sc

    def rush_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x / max(max_radius_m, 0.1), co_m.y / max(max_radius_m, 0.1), 0.0))
        dome = (radial * 0.22 + Vector((0.0, 0.0, 0.78))).normalized()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (dome * 0.76 + fn * 0.24).normalized()
        if blended.z < 0.38:
            blended = Vector((blended.x, blended.y, 0.56)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, (co_m.z + submerged_d) / total_h))
        r_sway = h_frac ** 1.45
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        ao = 0.15 + 0.85 * h_frac
        return (r_sway, phase, 1.0 if tag == 1 else 0.0, ao)

    obj = finalize_render_mesh(
        bm,
        "SM_Aquatic_SubmergedRush_01",
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=rush_normal,
    )
    tri_count = len(obj.data.polygons)
    print(f"[ART-018] SM_Aquatic_SubmergedRush_01: {tri_count} tris (H=+{emergent_h}m / -{submerged_d}m, R<={max_radius_m}m)")
    assert tri_count <= 320, f"SM_Aquatic_SubmergedRush_01 exceeded 320 tris: {tri_count}"
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build both ART-018 calm-pool aquatic flora FBXs (v0.1.1).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Aquatic")
    parser.add_argument("--seed", type=int, default=20260118)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_water_lily_cluster(out_dir / "SM_Aquatic_WaterLily_01.fbx", seed=args.seed + 1)
    build_submerged_rush(out_dir / "SM_Aquatic_SubmergedRush_01.fbx", seed=args.seed + 2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
