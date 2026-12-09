#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-003 Deciduous Broad-Leaf Trees (DEC-045 Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-042 Family 2 Option B, ART_README.md §3.1):
  - SM_Tree_Deciduous_01.fbx: <= 9,500 tris, H 14.0 m, R <= 6.5 m, UCP_SM_Tree_Deciduous_01_01 (broad spreading)
  - SM_Tree_Deciduous_02.fbx: <= 9,500 tris, H 11.5 m, R <= 5.2 m, UCP_SM_Tree_Deciduous_02_01 (slender upright)
  - SM_Tree_Deciduous_03.fbx: <= 9,500 tris, H 10.5 m, R <= 5.5 m, UCP_SM_Tree_Deciduous_03_01 (Spring flowering)

Remediation craft (AR-P0-01, AR-P0-02, LINT-ART-09):
  - Lush asymmetric multi-tuft canopy sub-volumes + dense interior core foliage (zero hollow crown gaps,
    bend <= 0.10, zero radial card swirling).
  - Rich branching skeleton with fine 3rd-order tertiary twigs for realistic bare Winter silhouettes.
  - On variant 03, assigns ~55% green leaf cards (TL/TR/BL) and ~45% BR peach-blossom overlay cards
    (UV0.x in [0.51, 0.99], V_blender in [0.01, 0.49] -> UE5 V-down BR [0.51, 0.99]).
  - Enforces outward/upward hemispherical crown normals (mean normal.z > 0.45, 0% < 0.0).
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

# ArtSource/ART_README.md §3.1 T_Leaf_Deciduous_D.png (V_blender = 1.0 - V_image)
DECIDUOUS_GREEN_UVS = [
    ((0.01, 0.49), (0.51, 0.99)),  # Sprig 1 (TL)
    ((0.51, 0.99), (0.51, 0.99)),  # Sprig 2 (TR)
    ((0.01, 0.49), (0.01, 0.49)),  # Sprig 3 (BL)
]
DECIDUOUS_BLOSSOM_UV = ((0.51, 0.99), (0.01, 0.49))  # Spring Peach Blossom (BR)


def build_deciduous_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    trunk_base_r: float,
    num_primary_branches: int,
    canopy_start_frac: float,
    spread_bias: float,
    is_flowering: bool,
    seed: int,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Organic gnarled hardwood trunk with root flare (z = 0 up to ~0.68 * height_m)
    trunk_h = height_m * 0.68
    trunk_pts: List[Vector] = []
    trunk_rads: List[float] = []
    n_seg = 10
    lean_x = rng.uniform(-0.36, 0.36)
    lean_y = rng.uniform(-0.36, 0.36)
    twist_phase = rng.uniform(0.0, math.pi * 2.0)
    for i in range(n_seg):
        t = i / float(n_seg - 1)
        z = t * trunk_h
        sway_x = math.sin(t * math.pi * 1.35 + twist_phase) * 0.30 * (t ** 0.7)
        sway_y = math.cos(t * math.pi * 1.15 - twist_phase) * 0.22 * (t ** 0.8)
        x = lean_x * t + sway_x
        y = lean_y * t + sway_y
        flare = 1.54 if i == 0 else (1.18 if i == 1 else 1.0)
        rad = max(0.055, trunk_base_r * ((1.0 - 0.80 * t) ** 1.08) * flare)
        trunk_pts.append(Vector((x, y, z)))
        trunk_rads.append(rad)

    add_tapered_tube(bm, uv_layer, tag_layer, trunk_pts, trunk_rads, sides=8, tag_value=0)

    # Crown sub-volume lobe list: (lobe_center, lobe_radius, is_outer_sunlit)
    foliage_lobes: List[Tuple[Vector, float, bool]] = []

    # 2. Primary boughs -> Secondary forks -> Rich 3rd-order tertiary winter twigs
    for b_idx in range(num_primary_branches):
        t_attach = canopy_start_frac + (0.96 - canopy_start_frac) * (b_idx / float(max(1, num_primary_branches - 1)))
        base_idx = min(len(trunk_pts) - 1, int(t_attach * (len(trunk_pts) - 1)))
        origin = trunk_pts[base_idx].copy()

        az = (b_idx * 2.399963) + rng.uniform(-0.30, 0.30)
        asym_scale = 0.78 + 0.38 * (0.5 + 0.5 * math.sin(az * 2.0 + seed * 0.7))
        b_len = max_radius_m * spread_bias * asym_scale * (0.48 + 0.42 * math.sin(t_attach * math.pi))
        rise = height_m * (0.17 + 0.16 * (1.0 - t_attach)) * rng.uniform(0.88, 1.16)

        b_pts: List[Vector] = []
        b_rads: List[float] = []
        start_r = trunk_rads[base_idx] * 0.58
        for s in range(5):
            st = s / 4.0
            r_xy = b_len * st
            z_off = rise * (st ** 0.82) + 0.32 * math.sin(st * math.pi)
            crook = math.sin(st * math.pi * 1.5 + b_idx) * 0.16 * st
            p = origin + Vector((
                math.cos(az) * r_xy - math.sin(az) * crook,
                math.sin(az) * r_xy + math.cos(az) * crook,
                z_off,
            ))
            b_pts.append(p)
            b_rads.append(max(0.032, start_r * (1.0 - 0.76 * st)))

        add_tapered_tube(bm, uv_layer, tag_layer, b_pts, b_rads, sides=5, tag_value=0)
        # Inner-mid bough lobe fills crown heart; outer tip lobe sculpts silhouette
        foliage_lobes.append((b_pts[2] + Vector((0.0, 0.0, 0.45)), b_len * 0.40, False))
        foliage_lobes.append((b_pts[-1] + Vector((0.0, 0.0, 0.30)), b_len * 0.46, True))

        # 2 secondary branches per primary bough
        for sec_i, (joint_idx, sub_side) in enumerate(((2, -1.0), (3, 1.0))):
            s_origin = b_pts[joint_idx].copy()
            s_az = az + sub_side * rng.uniform(0.42, 0.85)
            s_len = b_len * rng.uniform(0.44, 0.62)
            s_rise = rise * rng.uniform(0.38, 0.64)
            s_mid = s_origin + Vector((
                math.cos(s_az) * s_len * 0.52,
                math.sin(s_az) * s_len * 0.52,
                s_rise * 0.56,
            ))
            s_tip = s_origin + Vector((
                math.cos(s_az) * s_len,
                math.sin(s_az) * s_len,
                s_rise,
            ))
            s_r0 = max(0.024, b_rads[joint_idx] * 0.65)
            s_pts = [s_origin, s_mid, s_tip]
            s_rads = [s_r0, s_r0 * 0.54, max(0.014, s_r0 * 0.26)]
            add_tapered_tube(bm, uv_layer, tag_layer, s_pts, s_rads, sides=4, tag_value=0)
            foliage_lobes.append((s_tip + Vector((0.0, 0.0, 0.25)), s_len * 0.62, True))

            # 3 fine 3rd-order tertiary twigs per secondary branch for delicate Winter branching
            for tw_i, (tw_t, tw_side) in enumerate(((0.45, -1.0), (0.72, 1.0), (0.95, -0.5))):
                tw_base = s_origin.lerp(s_tip, tw_t)
                tw_az = s_az + tw_side * rng.uniform(0.36, 0.78)
                tw_len = s_len * rng.uniform(0.38, 0.62)
                tw_rise = s_rise * rng.uniform(0.35, 0.75) + rng.uniform(0.25, 0.68)
                tw_mid = tw_base + Vector((
                    math.cos(tw_az) * tw_len * 0.55,
                    math.sin(tw_az) * tw_len * 0.55,
                    tw_rise * 0.60,
                ))
                tw_tip = tw_base + Vector((
                    math.cos(tw_az) * tw_len,
                    math.sin(tw_az) * tw_len,
                    tw_rise,
                ))
                tw_r0 = max(0.013, s_rads[1] * 0.58)
                add_tapered_tube(
                    bm,
                    uv_layer,
                    tag_layer,
                    [tw_base, tw_mid, tw_tip],
                    [tw_r0, tw_r0 * 0.48, 0.006],
                    sides=3,
                    tag_value=0,
                    cap_top=False,
                )
                if tw_i == 1:
                    foliage_lobes.append((tw_tip, max(1.05, tw_len * 0.85), True))

        # Apical tertiary fork off primary tip
        for af_side in (-0.42, 0.42):
            pt_az = az + af_side + rng.uniform(-0.18, 0.18)
            pt_len = b_len * rng.uniform(0.26, 0.40)
            pt_tip = b_pts[-1] + Vector((math.cos(pt_az) * pt_len, math.sin(pt_az) * pt_len, rng.uniform(0.45, 1.05)))
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [b_pts[-1], b_pts[-1].lerp(pt_tip, 0.55) + Vector((0, 0, 0.16)), pt_tip],
                [b_rads[-1] * 0.70, b_rads[-1] * 0.36, 0.007],
                sides=3,
                tag_value=0,
                cap_top=False,
            )

    # Upper leader forks & dense central crown core lobes (eliminates hollow crown center!)
    leader_base = trunk_pts[-1].copy()
    for l_i in range(4):
        l_az = l_i * (math.pi * 0.5) + rng.uniform(-0.30, 0.30)
        l_r = max_radius_m * rng.uniform(0.16, 0.36)
        l_top_z = height_m * rng.uniform(0.84, 0.94)
        l_tip = Vector((leader_base.x + math.cos(l_az) * l_r, leader_base.y + math.sin(l_az) * l_r, l_top_z))
        l_mid = leader_base.lerp(l_tip, 0.52) + Vector((0, 0, 0.25))
        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            [leader_base, l_mid, l_tip],
            [trunk_rads[-1] * 0.68, trunk_rads[-1] * 0.35, 0.008],
            sides=4,
            tag_value=0,
            cap_top=False,
        )
        # Fine crown-top winter twigs
        for tw_s in (-0.65, 0.65):
            tw_tip = l_mid + Vector((
                math.cos(l_az + tw_s) * l_r * 0.75,
                math.sin(l_az + tw_s) * l_r * 0.75,
                rng.uniform(0.7, 1.4),
            ))
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [l_mid, l_mid.lerp(tw_tip, 0.55), tw_tip],
                [trunk_rads[-1] * 0.28, 0.012, 0.006],
                sides=3,
                tag_value=0,
                cap_top=False,
            )
        foliage_lobes.append((l_mid, max_radius_m * 0.34, False))
        foliage_lobes.append((l_tip, max_radius_m * 0.36, True))

    # Dedicated central upper-core cloud lobes so top-down -55 deg views read full & sculptural
    for cz_frac in (0.62, 0.74, 0.85):
        foliage_lobes.append((
            Vector((lean_x * 0.6 + rng.uniform(-0.4, 0.4), lean_y * 0.6 + rng.uniform(-0.4, 0.4), height_m * cz_frac)),
            max_radius_m * 0.36,
            cz_frac >= 0.80,
        ))

    crown_center = Vector((lean_x * 0.5, lean_y * 0.5, height_m * 0.58))

    # 3. Lush Asymmetric Multi-Tuft Canopy Sub-Volumes (bend <= 0.10, zero radial swirl!)
    card_counter = 0
    blossom_counter = 0
    scale_f = max_radius_m / 5.4

    for l_idx, (l_pos, l_rad, is_outer) in enumerate(foliage_lobes):
        lobe_c = l_pos.copy()
        r_xy = math.hypot(lobe_c.x, lobe_c.y)
        limit_r = max_radius_m * 0.74
        if r_xy > limit_r:
            lobe_c.x *= limit_r / r_xy
            lobe_c.y *= limit_r / r_xy
        lobe_c.z = max(height_m * 0.32, min(height_m * 0.91, lobe_c.z))

        def pick_uv(prefer_blossom: bool) -> Tuple[Tuple[float, float], Tuple[float, float]]:
            nonlocal card_counter, blossom_counter
            card_counter += 1
            if not is_flowering:
                return DECIDUOUS_GREEN_UVS[(l_idx + card_counter) % len(DECIDUOUS_GREEN_UVS)]
            cur_ratio = blossom_counter / float(max(1, card_counter - 1))
            want_blossom = (prefer_blossom and cur_ratio < 0.47) or (cur_ratio < 0.43)
            if want_blossom:
                blossom_counter += 1
                return DECIDUOUS_BLOSSOM_UV
            return DECIDUOUS_GREEN_UVS[(l_idx + card_counter) % len(DECIDUOUS_GREEN_UVS)]

        # A. Two staggered gently vaulted crown-cap pads per lobe (fills -55 deg top-down volume richly!)
        for cap_i in range(2):
            ang_cap = l_idx * 1.9 + cap_i * 1.57 + rng.uniform(-0.35, 0.35)
            cap_fwd = Vector((math.cos(ang_cap), math.sin(ang_cap), 0.0))
            cap_off = Vector((math.cos(ang_cap) * 0.28 * scale_f, math.sin(ang_cap) * 0.28 * scale_f, (0.12 + 0.26 * cap_i) * scale_f))
            cap_w = rng.uniform(2.35, 3.15) * scale_f
            cap_l = rng.uniform(2.20, 3.00) * scale_f
            u_rng, v_rng = pick_uv(prefer_blossom=(is_outer and cap_i == 1))
            add_domed_pad(
                bm,
                uv_layer,
                tag_layer,
                center=lobe_c + cap_off,
                forward=cap_fwd,
                width=cap_w,
                length=cap_l,
                dome_height=rng.uniform(0.05, 0.095),  # Strictly <= 0.10
                pitch_rad=rng.uniform(-0.22, 0.24),
                u_range=u_rng,
                v_range=v_rng,
                tag_value=1,
                grid_u=2,
                grid_v=1,
            )

        # B. 5 crossed multi-angle low-bend tuft cards around each sub-volume (rich painterly volume)
        n_tuft = 5 if is_outer else 4
        for k in range(n_tuft):
            t_az = (k * (2.0 * math.pi / n_tuft)) + rng.uniform(-0.42, 0.42) + l_idx * 0.73
            rad_off = l_rad * rng.uniform(0.10, 0.56)
            z_off = rng.uniform(-0.34, 0.40) * l_rad
            c_pos = lobe_c + Vector((math.cos(t_az) * rad_off, math.sin(t_az) * rad_off, z_off))
            c_r = math.hypot(c_pos.x, c_pos.y)
            if c_r > max_radius_m * 0.80:
                c_pos.x *= (max_radius_m * 0.80) / c_r
                c_pos.y *= (max_radius_m * 0.80) / c_r
            c_pos.z = max(height_m * 0.28, min(height_m * 0.94, c_pos.z))

            out_dir = (c_pos - crown_center)
            out_dir.z = max(0.38, out_dir.z * 0.60 + 0.68)
            out_dir.normalize()

            yaw = rng.uniform(0.0, math.pi * 2.0)
            tilt = rng.uniform(0.28, 0.74)
            up_dir = Vector((
                math.cos(yaw) * math.cos(tilt),
                math.sin(yaw) * math.cos(tilt),
                math.sin(tilt),
            )).normalized()
            right_dir = up_dir.cross(out_dir)
            if right_dir.length < 1e-4:
                right_dir = Vector((1.0, 0.0, 0.0))
            right_dir.normalize()
            up_dir = out_dir.cross(right_dir).normalized()

            w = rng.uniform(2.15, 2.95) * scale_f
            h = rng.uniform(2.05, 2.80) * scale_f
            bend = rng.uniform(0.035, 0.092)  # Strictly <= 0.10

            u_rng, v_rng = pick_uv(prefer_blossom=(is_outer and k % 2 == 0))
            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=c_pos,
                right=right_dir,
                up=up_dir,
                width=w,
                height=h,
                bend=bend,
                u_range=u_rng,
                v_range=v_rng,
                tag_value=1,
                subdiv_v=1,
                ensure_upward_normal=True,
                desired_normal=out_dir,
            )

    # Normalize exact vertical span [0.0, height_m] and horizontal radius <= 0.96 * max_radius_m
    zs = [v.co.z for v in bm.verts]
    z_min, z_max = min(zs), max(zs)
    z_scale = height_m / max(z_max - z_min, 1e-4)
    for v in bm.verts:
        v.co.z = (v.co.z - z_min) * z_scale
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    if cur_r > max_radius_m * 0.96:
        r_scale = (max_radius_m * 0.95) / cur_r
        for v in bm.verts:
            v.co.x *= r_scale
            v.co.y *= r_scale

    # Outward/upward hemispherical crown normals (LINT-ART-09)
    crown_norm_origin = Vector((lean_x * 0.4, lean_y * 0.4, height_m * 0.44))

    def deciduous_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        hemi = co_m - crown_norm_origin
        hemi.z = max(0.35, hemi.z * 0.85 + height_m * 0.18)
        if hemi.length < 1e-4:
            hemi = Vector((0.0, 0.0, 1.0))
        else:
            hemi.normalize()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (hemi * 0.72 + fn * 0.28).normalized()
        if blended.z < 0.14:
            blended = Vector((blended.x, blended.y, 0.30)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac ** 1.35
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.18 + 0.82 * h_frac
        return (r_sway, phase, b_sel, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=deciduous_leaf_normal,
    )
    tri_count = len(obj.data.polygons)
    blossom_pct = (100.0 * blossom_counter / max(1, card_counter)) if is_flowering else 0.0
    print(f"[ART-003] {name}: {tri_count} tris, {card_counter} cards (blossom={blossom_pct:.1f}%)")
    assert tri_count <= 9500, f"{name} exceeded 9,500 tris: {tri_count}"

    create_capsule_collision(f"UCP_{name}_01", radius_m=trunk_base_r * 1.15, height_m=trunk_h * 0.85)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-003 deciduous tree FBXs.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260103)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_deciduous_variant(
        "SM_Tree_Deciduous_01",
        out_dir / "SM_Tree_Deciduous_01.fbx",
        height_m=14.0,
        max_radius_m=6.5,
        trunk_base_r=0.54,
        num_primary_branches=9,
        canopy_start_frac=0.38,
        spread_bias=0.92,
        is_flowering=False,
        seed=args.seed + 1,
    )
    build_deciduous_variant(
        "SM_Tree_Deciduous_02",
        out_dir / "SM_Tree_Deciduous_02.fbx",
        height_m=11.5,
        max_radius_m=5.2,
        trunk_base_r=0.40,
        num_primary_branches=8,
        canopy_start_frac=0.40,
        spread_bias=0.80,
        is_flowering=False,
        seed=args.seed + 2,
    )
    build_deciduous_variant(
        "SM_Tree_Deciduous_03",
        out_dir / "SM_Tree_Deciduous_03.fbx",
        height_m=10.5,
        max_radius_m=5.5,
        trunk_base_r=0.42,
        num_primary_branches=8,
        canopy_start_frac=0.34,
        spread_bias=0.88,
        is_flowering=True,
        seed=args.seed + 3,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
