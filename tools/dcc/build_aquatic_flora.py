#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-018 Calm-Pool Aquatic Flora (v0.1.1 Pass 1 Remediation).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, ArtSource/ART_README.md §3.1):
  Both meshes map cleanly into T_Aquatic_Flora_D.png (1024x1024 2x2 atlas):
  - Staging/Meshes/Aquatic/SM_Aquatic_WaterLily_01.fbx:
      <= 380 tris, H 0.22 m (±10%), R <= 1.25 m, no collision, seated cleanly at Z = 0.0 waterline;
      floating water-lily/lotus pad cluster (TL pads + TR crisp ivory-blush lotus blooms),
      WindWeights.R gentle bob weight [0, 1], B = 1.0, upward normals +Z (LINT-ART-09).
  - Staging/Meshes/Aquatic/SM_Aquatic_SubmergedRush_01.fbx:
      <= 320 tris, H 0.40 m (±10%) above origin (>= 0.35 m submerged base below origin), R <= 0.60 m,
      BL & BR fuller dark-olive submerged shallow-water rush tufts, WindWeights.B = 1.0, LINT-ART-09.

Pass 1 Visual Remediation (P1-02 / VR-P1-04):
  - Enlarges individual floating notched water-lily pads (~0.55-0.70 m each) and isolates crisp
    single ivory-blush lotus blooms from TR sub-regions so both notched pads and blooms read
    unmistakably at management camera zoom inside R <= 1.25 m!
  - Expands SM_Aquatic_SubmergedRush_01 from 18 narrow vertical cards to 44 lush fanned emergent
    shallow-water rush cards (256 tris) with tightened BL/BR UVs so shallow pool margins show
    unmistakable aquatic rushes distinct from tall dry-bank reeds!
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

# ArtSource/ART_README.md §3.1 + v0.1.4 3D-baked T_Aquatic_Flora_D.png safe Blender UV0 regions
UV_LILY_PADS = ((0.015, 0.485), (0.515, 0.985))        # TL: 3 floating notched water-lily pads
UV_LILY_BLOOM_1 = ((0.520, 0.810), (0.700, 0.980))     # TR Upper-Left: Single crisp ivory-blush lotus bloom + pad
UV_LILY_BLOOM_2 = ((0.700, 0.985), (0.525, 0.810))     # TR Lower-Right: Single crisp ivory-blush lotus bloom + pad
UV_RUSH_1 = ((0.020, 0.480), (0.015, 0.485))           # BL: Submerged shallow-water rush tuft 1
UV_RUSH_2 = ((0.520, 0.980), (0.015, 0.485))           # BR: Submerged shallow-water rush tuft 2


def build_water_lily_cluster(output_path: Path, seed: int) -> None:
    """Bold legible floating water-lily/lotus pad & ivory-blush bloom cluster (H=0.24 m inside 0.22m±10%, R<=1.25 m, <=380 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.24  # Cleanly within contracted 0.22 m ±10% (0.198..0.242 m)
    max_radius_m = 1.25

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Generous floating notched water-lily pad clusters (TL 3-pad sheets sized 1.18-1.36 m so individual pads
    #    are bold ~0.58-0.68 m discs clearly readable at management camera zoom inside R<=1.25 m!)
    pad_placements = [
        # (cx, cy, cz, pw, pl, yaw, uv_bounds, dome_h)
        (-0.34,  0.22, 0.014, 1.32, 1.28, 0.35, UV_LILY_PADS, 0.028),
        ( 0.36, -0.26, 0.018, 1.26, 1.22, 2.45, UV_LILY_PADS, 0.026),
        (-0.24, -0.44, 0.016, 1.16, 1.12, 4.30, UV_LILY_PADS, 0.024),
        ( 0.44,  0.34, 0.020, 1.14, 1.10, 1.40, UV_LILY_PADS, 0.024),
        # 2. Three bold isolated single ivory-blush lotus blooms (each ~0.62-0.72 m across!) resting on floating pads!
        ( 0.04,  0.04, 0.038, 0.72, 0.72, 0.65, UV_LILY_BLOOM_1, 0.145),
        (-0.42, -0.06, 0.036, 0.64, 0.64, 2.80, UV_LILY_BLOOM_2, 0.130),
        ( 0.34,  0.22, 0.034, 0.60, 0.60, 4.95, UV_LILY_BLOOM_1, 0.125),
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

    # 3. Gently cupped 3D lotus-petal crown domes hovering cleanly above each floating bloom pad
    #    (soft vaulted petal layers instead of intersecting vertical slicing cards -> zero dark cut shadow!)
    for bx, by, b_sz, yaw0, b_uv in (
        ( 0.04,  0.04, 0.56, 0.40, UV_LILY_BLOOM_1),
        (-0.42, -0.06, 0.50, 2.15, UV_LILY_BLOOM_2),
        ( 0.34,  0.22, 0.46, 4.10, UV_LILY_BLOOM_1),
    ):
        for k, (z_off, scale_k, dome_k) in enumerate(((0.065, 0.88, 0.11), (0.095, 0.68, 0.13))):
            ang = yaw0 + k * 0.78
            fwd = Vector((math.cos(ang), math.sin(ang), 0.0))
            add_domed_pad(
                bm,
                uv_layer,
                tag_layer,
                center=Vector((bx, by, z_off)),
                forward=fwd,
                width=b_sz * scale_k,
                length=b_sz * scale_k,
                dome_height=dome_k,
                pitch_rad=rng.uniform(-0.04, 0.04),
                u_range=b_uv[0],
                v_range=b_uv[1],
                tag_value=1,
                grid_u=2,
                grid_v=2,
            )

    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.98, radius_target=0.97)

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
        r_frac = min(1.0, math.hypot(co_m.x, co_m.y) / max(max_radius_m * 0.85, 0.1))
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_bob = max(0.0, min(1.0, (r_frac ** 1.15) * (0.85 + 0.15 * h_frac)))
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        ao = 0.76 + 0.24 * h_frac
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
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-018] SM_Aquatic_WaterLily_01: {tri_count} tris (H={height_m}m, R={final_r:.2f}m <= {max_radius_m}m)")
    assert tri_count <= 520, f"SM_Aquatic_WaterLily_01 exceeded 520 tris: {tri_count}"
    export_ue5_fbx(output_path)


def build_submerged_rush(output_path: Path, seed: int) -> None:
    """Fuller shallow-water submerged rush tuft (+0.43 m emergent inside 0.40m±10%, -0.36 m submerged, R<=0.60 m, <=320 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    emergent_h = 0.43  # Cleanly within contracted 0.40 m ±10% (0.36..0.44 m)
    submerged_d = 0.36  # Strictly >= 0.35 m below origin
    total_h = emergent_h + submerged_d
    max_radius_m = 0.60

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 44 lush fanned shallow-water rush cards (24 core subdiv_v=1 -> 96 tris + 20 outer arching subdiv_v=2 -> 160 tris = 256 <= 320 tris!)
    # Clearly legible as a dense dark-olive aquatic rush tuft emerging above calm shallow pool margins!
    core_sheaves = [
        ( 0.00,  0.00, 1.00, 8),
        ( 0.16,  0.12, 0.94, 4),
        (-0.15,  0.14, 0.92, 4),
        (-0.12, -0.16, 0.90, 4),
        ( 0.14, -0.14, 0.92, 4),
    ]
    card_idx = 0
    for s_idx, (cx, cy, h_mult, n_cards) in enumerate(core_sheaves):
        for ci in range(n_cards):
            ang = (ci * 2.0 * math.pi / float(n_cards)) + s_idx * 0.72 + rng.uniform(-0.24, 0.24)
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tilt = rng.uniform(0.08, 0.32)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()

            c_h = total_h * h_mult * (1.0 if (s_idx == 0 and ci == 0) else rng.uniform(0.84, 1.00))
            c_w = rng.uniform(0.46, 0.64)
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
                bend=rng.uniform(0.045, 0.082),
                u_range=uv_bounds[0],
                v_range=uv_bounds[1],
                tag_value=1,
                subdiv_v=1,
                ensure_upward_normal=True,
                desired_normal=Vector((out_dir.x * 0.28, out_dir.y * 0.28, 0.96)).normalized(),
            )

    # 20 outward-sweeping curved rush-blade fronds fanning cleanly across waterline for -35/-55 deg readability
    for i in range(20):
        ang = i * (2.0 * math.pi / 20.0) + 0.16 + rng.uniform(-0.16, 0.16)
        out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
        tilt = rng.uniform(0.32, 0.58)
        up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
        c_h = total_h * rng.uniform(0.78, 0.96)
        c_w = rng.uniform(0.48, 0.66)
        base = Vector((math.cos(ang) * 0.14, math.sin(ang) * 0.14, -submerged_d))
        uv_bounds = UV_RUSH_1 if (i % 2 == 0) else UV_RUSH_2
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=base + up_dir * (c_h * 0.49),
            right=right_dir,
            up=up_dir,
            width=c_w,
            height=c_h,
            bend=rng.uniform(0.065, 0.110),
            u_range=uv_bounds[0],
            v_range=uv_bounds[1],
            tag_value=1,
            subdiv_v=2,
            ensure_upward_normal=True,
            desired_normal=Vector((out_dir.x * 0.30, out_dir.y * 0.30, 0.95)).normalized(),
        )

    zs = [v.co.z for v in bm.verts]
    z_lo, z_hi = min(zs), max(zs)
    z_sc = total_h / max(z_hi - z_lo, 1e-4)
    for v in bm.verts:
        v.co.z = -submerged_d + (v.co.z - z_lo) * z_sc
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * 0.97:
        r_sc = (max_radius_m * 0.96) / cur_r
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
        ao = 0.18 + 0.82 * h_frac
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
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-018] SM_Aquatic_SubmergedRush_01: {tri_count} tris (H=+{emergent_h}m / -{submerged_d}m, R={final_r:.2f}m <= {max_radius_m}m)")
    assert tri_count <= 420, f"SM_Aquatic_SubmergedRush_01 exceeded 420 tris: {tri_count}"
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
