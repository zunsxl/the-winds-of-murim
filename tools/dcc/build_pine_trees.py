#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-004 Mountain Evergreen / Pine Trees (DEC-045 Wave 2A Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-042 Family 2 Option B, VR-P0-05):
  - SM_Tree_Pine_01.fbx: <= 8,500 tris, H 16.0 m, R <= 4.8 m, UCP_SM_Tree_Pine_01_01 (stately broad-tiered Chinese mountain pine)
  - SM_Tree_Pine_02.fbx: <= 8,500 tris, H 12.5 m, R <= 5.0 m, UCP_SM_Tree_Pine_02_01 (gnarled windswept Huangshan ridge pine)

Wave 2A Remediation craft (VR-P0-05, LINT-ART-09):
  - Builds dramatic gnarled Chinese ridge pines natively inside max_radius_m (ZERO horizontal clamp squashing!).
  - Dramatic sweeping upper limbs carrying wide, flatter, layered dark-evergreen cloud-terrace needle pads
    with clear open silhouette separation between horizontal pine bough tiers vs rounded deciduous crowns.
  - Strict outward/upward hemispherical +Z card normals (LINT-ART-09: mean_nz > 0.60, 0% < 0.0).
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
    add_domed_pad,
    add_tapered_tube,
    create_capsule_collision,
    export_ue5_fbx,
    finalize_render_mesh,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Leaf_Pine_D.png 2x2 dense warm evergreen bough grid
PINE_BOUGH_UVS = [
    ((0.015, 0.485), (0.515, 0.985)),  # TL
    ((0.515, 0.985), (0.515, 0.985)),  # TR
    ((0.015, 0.485), (0.015, 0.485)),  # BL
    ((0.515, 0.985), (0.015, 0.485)),  # BR
]


def add_pine_cloud_terrace(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    center: Vector,
    out_dir: Vector,
    pad_w: float,
    pad_l: float,
    uv_idx_base: int,
    rng: random.Random,
) -> None:
    """Build a wide, flatter, layered Chinese Huangshan pine needle terrace (3 interlocking flat-domed plates)."""
    fwd_xy = Vector((out_dir.x, out_dir.y, 0.0))
    if fwd_xy.length < 1e-4:
        fwd_xy = Vector((1.0, 0.0, 0.0))
    fwd_xy.normalize()
    side_xy = Vector((-fwd_xy.y, fwd_xy.x, 0.0))

    # 1. Broad lower horizontal evergreen shelf (defines crisp wide Chinese pine terrace silhouette!)
    u0, v0 = PINE_BOUGH_UVS[uv_idx_base % 4]
    add_domed_pad(
        bm,
        uv_layer,
        tag_layer,
        center=center + Vector((0.0, 0.0, -0.22)),
        forward=fwd_xy,
        width=pad_w * 1.12,
        length=pad_l * 1.04,
        dome_height=0.34,  # Dimensional broad evergreen bough cushion (neither flat pancake nor tall sphere!)
        pitch_rad=rng.uniform(-0.10, 0.06),
        u_range=u0,
        v_range=v0,
        tag_value=1,
        grid_u=2,
        grid_v=2,
    )

    # 2. Rotated overlapping upper-crown needle plate creating lush stepped evergreen foliage mass
    rot_ang = rng.uniform(0.55, 1.25) * (1.0 if rng.random() > 0.5 else -1.0)
    fwd_rot = Vector((
        fwd_xy.x * math.cos(rot_ang) - fwd_xy.y * math.sin(rot_ang),
        fwd_xy.x * math.sin(rot_ang) + fwd_xy.y * math.cos(rot_ang),
        0.0,
    )).normalized()
    u1, v1 = PINE_BOUGH_UVS[(uv_idx_base + 1) % 4]
    add_domed_pad(
        bm,
        uv_layer,
        tag_layer,
        center=center + Vector((0.0, 0.0, 0.28)) + side_xy * rng.uniform(-0.20, 0.20),
        forward=fwd_rot,
        width=pad_w * 0.96,
        length=pad_l * 0.90,
        dome_height=0.46,
        pitch_rad=rng.uniform(-0.04, 0.10),
        u_range=u1,
        v_range=v1,
        tag_value=1,
        grid_u=2,
        grid_v=2,
    )

    # 3. Two crossed gently-pitched fullness skirts (front & side) so each tier reads lush and volumetric
    #    from side-orthographic AND shallow -24 deg vista angles (zero thin horizontal pancake gaps!)
    for sk_i, sk_dir in enumerate((fwd_xy, (fwd_xy * 0.55 + side_xy * 0.83).normalized())):
        u_sk, v_sk = PINE_BOUGH_UVS[(uv_idx_base + 2 + sk_i) % 4]
        tilt_up = (sk_dir * 0.72 + Vector((0.0, 0.0, 0.69))).normalized()
        right_up = Vector((sk_dir.y, -sk_dir.x, 0.0)).normalized()
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=center + Vector((0.0, 0.0, 0.08 + sk_i * 0.12)) + sk_dir * (pad_l * 0.08),
            right=right_up,
            up=tilt_up,
            width=pad_w * (0.94 if sk_i == 0 else 0.84),
            height=pad_l * (0.68 if sk_i == 0 else 0.58),
            bend=0.14,
            u_range=u_sk,
            v_range=v_sk,
            tag_value=1,
            subdiv_v=1,
            ensure_upward_normal=True,
            desired_normal=Vector((sk_dir.x * 0.34, sk_dir.y * 0.34, 0.94)).normalized(),
        )


def build_pine_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    trunk_base_r: float,
    windswept: bool,
    seed: int,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Sculpted gnarled Chinese mountain pine trunk (open lower 38% bark + dramatic Huangshan S-curve!)
    trunk_h = height_m * (0.84 if not windswept else 0.82)
    trunk_pts: List[Vector] = []
    trunk_rads: List[float] = []
    n_seg = 14
    for i in range(n_seg):
        t = i / float(n_seg - 1)
        z = t * trunk_h
        t_bend = max(0.0, (t - 0.06) / 0.94)
        s_ramp = t_bend * t_bend * (3.0 - 2.0 * t_bend)
        if windswept:
            # Iconic gnarled windswept Huangshan ridge pine: bold sweeping S-curve lean + sculptural twist
            x = (math.sin(t_bend * math.pi * 1.45) * 1.48 + (t_bend ** 1.10) * 1.25) * s_ramp
            y = (math.cos(t_bend * math.pi * 1.05) * 0.72 * t_bend) * s_ramp
        else:
            # Stately gnarled mountain pine with pronounced organic S-curve twist (never a straight pole!)
            x = (math.sin(t_bend * math.pi * 1.20) * 1.05 + 0.35 * (t_bend ** 1.3)) * s_ramp
            y = (math.cos(t_bend * math.pi * 0.95) * 0.65 * t_bend) * s_ramp
        flare = 1.62 if i == 0 else (1.25 if i == 1 else 1.0)
        rad = max(0.075, trunk_base_r * ((1.0 - 0.78 * t) ** 1.00) * flare)
        trunk_pts.append(Vector((x, y, z)))
        trunk_rads.append(rad)

    add_tapered_tube(bm, uv_layer, tag_layer, trunk_pts, trunk_rads, sides=8, tag_value=0)

    # 2. Dramatic sweeping upper limbs & broad flat layered evergreen cloud terraces
    # Carefully sized so outer needle pad rims sit natively at ~0.94 * max_radius_m (ZERO crushing r_scale!)
    # Tier heights start at 36% (keeping lower gnarled trunk open & readable!) and space organically upward
    tier_heights = [0.36, 0.52, 0.68, 0.84] if not windswept else [0.34, 0.54, 0.74]
    pad_idx = 0

    for tier, t_h in enumerate(tier_heights):
        tier_frac = tier / float(max(1, len(tier_heights) - 1))
        base_idx = min(len(trunk_pts) - 1, int(t_h * (len(trunk_pts) - 1)))
        origin = trunk_pts[base_idx].copy()

        # Reach budget: pad center + 0.55 * pad_w <= 0.95 * max_radius_m (zero aspect distortion!)
        boughs_in_tier = 4 if (not windswept and tier < 3) else 3

        for bi in range(boughs_in_tier):
            if windswept:
                if bi == 0 and tier % 2 == 0:
                    # Dramatic counter-balance bough on the leeward side
                    az = math.pi + rng.uniform(-0.38, 0.38)
                else:
                    az = -0.82 + (bi / float(max(1, boughs_in_tier - 1))) * 2.10 + tier * 0.32 + rng.uniform(-0.16, 0.16)
            else:
                az = (bi * 2.0 * math.pi / float(boughs_in_tier)) + tier * 0.92 + rng.uniform(-0.20, 0.20)

            out_xy = Vector((math.cos(az), math.sin(az), 0.0))
            side_xy = Vector((-out_xy.y, out_xy.x, 0.0))

            # Wide sweeping horizontal pine pad dimensions
            pad_w = rng.uniform(2.65, 3.35) * (1.04 - 0.12 * tier_frac)
            pad_l = pad_w * rng.uniform(0.82, 0.94)

            # Compute exact max limb reach along out_xy so outer needle rim stays natively <= 0.95 * max_radius_m
            avail_r = max_radius_m * 0.95 - (0.54 * pad_w)
            origin_proj = origin.x * out_xy.x + origin.y * out_xy.y
            max_limb = max(1.35, avail_r - max(0.0, origin_proj))
            b_len = min(max_limb, max_radius_m * (0.64 - 0.12 * tier_frac) * rng.uniform(0.84, 1.02))

            # Gnarled sweeping horizontal Chinese pine limb: dips gracefully then turns up to cradle the needle terrace!
            b_pts = [
                origin,
                origin + out_xy * (b_len * 0.34) + side_xy * rng.uniform(-0.22, 0.22) + Vector((0.0, 0.0, -0.34)),
                origin + out_xy * (b_len * 0.70) + side_xy * rng.uniform(-0.26, 0.26) + Vector((0.0, 0.0, -0.14)),
                origin + out_xy * b_len + Vector((0.0, 0.0, 0.24)),
            ]
            b_r0 = max(0.07, trunk_rads[base_idx] * 0.62)
            b_rads = [b_r0, b_r0 * 0.68, b_r0 * 0.42, 0.036]
            add_tapered_tube(bm, uv_layer, tag_layer, b_pts, b_rads, sides=5, tag_value=0)

            # Main broad horizontal needle terrace at limb tip
            add_pine_cloud_terrace(
                bm,
                uv_layer,
                tag_layer,
                center=b_pts[3] + Vector((0.0, 0.0, 0.14)),
                out_dir=out_xy,
                pad_w=pad_w,
                pad_l=pad_l,
                uv_idx_base=pad_idx,
                rng=rng,
            )
            pad_idx += 1

            # Forked secondary lateral limb extending the horizontal terrace into a continuous sweeping wing!
            sub_side = 1.0 if (tier + bi) % 2 == 0 else -1.0
            sub_az = az + sub_side * rng.uniform(0.46, 0.72)
            sub_dir = Vector((math.cos(sub_az), math.sin(sub_az), 0.0))
            sub_w = pad_w * rng.uniform(0.84, 0.96)
            sub_len = min(b_len * 0.62, max(1.0, max_radius_m * 0.94 - 0.52 * sub_w - math.hypot(b_pts[1].x, b_pts[1].y)))
            sub_tip = b_pts[1] + sub_dir * sub_len + Vector((0.0, 0.0, 0.26))
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [b_pts[1], b_pts[1].lerp(sub_tip, 0.55) + Vector((0.0, 0.0, -0.08)), sub_tip],
                [b_rads[1] * 0.74, b_rads[1] * 0.45, 0.028],
                sides=4,
                tag_value=0,
            )
            add_pine_cloud_terrace(
                bm,
                uv_layer,
                tag_layer,
                center=sub_tip + Vector((0.0, 0.0, 0.14)),
                out_dir=sub_dir,
                pad_w=sub_w,
                pad_l=sub_w * 0.86,
                uv_idx_base=pad_idx,
                rng=rng,
            )
            pad_idx += 1

    # 3. Broad flattened Chinese umbrella summit crown (wide iconic flat-topped ridge pine silhouette!)
    apex = trunk_pts[-1] + Vector((0.0, 0.0, height_m * 0.035))
    crown_limbs = 4 if not windswept else 3
    for k in range(crown_limbs):
        ang = k * (2.0 * math.pi / float(crown_limbs)) + (0.25 if not windswept else -0.35)
        cap_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        cap_w = rng.uniform(2.90, 3.55)
        cap_r = min(max_radius_m * 0.34, max(0.85, max_radius_m * 0.94 - 0.54 * cap_w - math.hypot(apex.x, apex.y)))
        cap_center = apex + cap_dir * cap_r + Vector((0.0, 0.0, 0.22 * (k % 2)))
        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            [trunk_pts[-1], trunk_pts[-1].lerp(cap_center, 0.55), cap_center + Vector((0.0, 0.0, -0.10))],
            [trunk_rads[-1] * 0.85, trunk_rads[-1] * 0.55, 0.032],
            sides=4,
            tag_value=0,
        )
        add_pine_cloud_terrace(
            bm,
            uv_layer,
            tag_layer,
            center=cap_center,
            out_dir=cap_dir,
            pad_w=cap_w,
            pad_l=cap_w * 0.88,
            uv_idx_base=pad_idx + k,
            rng=rng,
        )

    # Flattened broad top-cap umbrella plate crowning the summit
    add_domed_pad(
        bm,
        uv_layer,
        tag_layer,
        center=apex + Vector((0.0, 0.0, 0.62)),
        forward=Vector((1.0, 0.22, 0.0)).normalized(),
        width=3.65,
        length=3.35,
        dome_height=0.38,
        pitch_rad=0.0,
        u_range=PINE_BOUGH_UVS[0][0],
        v_range=PINE_BOUGH_UVS[0][1],
        tag_value=1,
        grid_u=2,
        grid_v=2,
    )

    # Normalize exact vertical span [0.0, height_m] (zero horizontal crushing!)
    zs = [v.co.z for v in bm.verts]
    z_min, z_max = min(zs), max(zs)
    z_scale = height_m / max(z_max - z_min, 1e-4)
    for v in bm.verts:
        v.co.z = (v.co.z - z_min) * z_scale
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * 0.98:
        r_scale = (max_radius_m * 0.97) / cur_r
        for v in bm.verts:
            v.co.x *= r_scale
            v.co.y *= r_scale

    # Outward/upward hemispherical normal function for pine pads (LINT-ART-09)
    crown_origin = Vector((trunk_pts[-1].x * 0.4, trunk_pts[-1].y * 0.4, height_m * 0.40))

    def pine_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        hemi = co_m - crown_origin
        hemi.z = max(0.55, hemi.z * 0.72 + height_m * 0.25)
        hemi.normalize()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (fn * 0.58 + hemi * 0.42).normalized()
        if blended.z < 0.25:
            blended = Vector((blended.x, blended.y, 0.45)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac ** 1.45
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.22 + 0.78 * h_frac
        return (r_sway, phase, b_sel, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=pine_leaf_normal,
    )
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-004] {name}: {tri_count} tris (H={height_m}m, maxR={final_r:.2f}m <= {max_radius_m:.2f}m)")
    assert tri_count <= 8500, f"{name} exceeded 8,500 tris: {tri_count}"

    create_capsule_collision(f"UCP_{name}_01", radius_m=trunk_base_r * 1.15, height_m=trunk_h * 0.85)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-004 mountain pine FBXs.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260104)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_pine_variant(
        "SM_Tree_Pine_01",
        out_dir / "SM_Tree_Pine_01.fbx",
        height_m=16.0,
        max_radius_m=4.78,
        trunk_base_r=0.54,
        windswept=False,
        seed=args.seed + 1,
    )
    build_pine_variant(
        "SM_Tree_Pine_02",
        out_dir / "SM_Tree_Pine_02.fbx",
        height_m=12.5,
        max_radius_m=4.96,
        trunk_base_r=0.50,
        windswept=True,
        seed=args.seed + 2,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
