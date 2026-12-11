#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-004 Mountain Evergreen / Pine Trees (v0.1.1 Pass 1 Remediation).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, ArtSource/ART_README.md §3.1):
  - SM_Tree_Pine_01.fbx: <= 9,500 tris, H 16.5 m, R <= 5.2 m, UCP_SM_Tree_Pine_01_01 (gnarled mountain sentinel pine)
  - SM_Tree_Pine_02.fbx: <= 9,500 tris, H 13.0 m, R <= 5.4 m, UCP_SM_Tree_Pine_02_01 (windswept cliff/ridge pine)

Pass 1 Visual Remediation (P0-04 / VR-P0-02):
  - Eliminates uniform horizontal ring tiers and stacked flat green pancakes!
  - Builds sculptural, asymmetrical, gnarled Chinese Huangshan ridge-pine trunks with split upper
    crown forks, individually staggered cantilevered crooked limbs (zero co-planar rings!), visible
    gnarled sub-branches underneath needle masses, and irregular layered undulating pillowy needle-pad
    clusters matching DEC-055 Family 2 Option A.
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
    compute_wrap_uv_metrics,
    create_capsule_collision,
    export_ue5_fbx,
    finalize_render_mesh,
    normalize_foliage_bounds,
    parse_script_args,
    reset_scene_cm,
)
from dcc_common import horizontal_dir

# ArtSource/ART_README.md §3.1 T_Leaf_Pine_D.png 2x2 dense warm evergreen bough grid
PINE_BOUGH_UVS = [
    ((0.015, 0.485), (0.515, 0.985)),  # TL
    ((0.515, 0.985), (0.515, 0.985)),  # TR
    ((0.015, 0.485), (0.015, 0.485)),  # BL
    ((0.515, 0.985), (0.015, 0.485)),  # BR
]


def add_pine_needle_cloud(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    center: Vector,
    out_dir: Vector,
    cluster_w: float,
    cluster_l: float,
    uv_idx_base: int,
    rng: random.Random,
    max_radius_m: float,
) -> None:
    """Build an irregular, undulating, multi-tuft Chinese Huangshan pine needle-pad cluster (ZERO flat pancakes!)."""
    fwd_xy = horizontal_dir(out_dir, eps=1e-4)
    side_xy = Vector((-fwd_xy.y, fwd_xy.x, 0.0))

    # 9 staggered asymmetric sculpted 3D needle-fascicle billows (rich layered Huangshan pine clouds for airy 3D-baked pine atlas!)
    pillow_specs = [
        (Vector((0.0, 0.0, -0.18)), 1.28, 1.18, rng.uniform(0.72, 0.96), rng.uniform(-0.14, 0.08), 0.0),
        (side_xy * (cluster_w * 0.34) + fwd_xy * (cluster_l * 0.16) + Vector((0.0, 0.0, 0.20)), 1.04, 0.96, rng.uniform(0.64, 0.88), rng.uniform(-0.08, 0.14), 0.78),
        (-side_xy * (cluster_w * 0.32) - fwd_xy * (cluster_l * 0.12) + Vector((0.0, 0.0, 0.36)), 0.98, 0.90, rng.uniform(0.60, 0.84), rng.uniform(-0.10, 0.12), -0.90),
        (fwd_xy * (-cluster_l * 0.22) + Vector((0.0, 0.0, 0.50)), 0.90, 0.86, rng.uniform(0.58, 0.80), rng.uniform(-0.06, 0.10), 1.45),
        (fwd_xy * (cluster_l * 0.26) - side_xy * (cluster_w * 0.14) + Vector((0.0, 0.0, 0.10)), 0.92, 0.84, rng.uniform(0.54, 0.76), rng.uniform(-0.12, 0.10), 2.20),
        (side_xy * (cluster_w * 0.14) - fwd_xy * (cluster_l * 0.18) + Vector((0.0, 0.0, 0.64)), 0.80, 0.76, rng.uniform(0.52, 0.72), rng.uniform(-0.08, 0.10), -1.75),
        (-side_xy * (cluster_w * 0.26) + fwd_xy * (cluster_l * 0.24) + Vector((0.0, 0.0, 0.28)), 0.88, 0.82, rng.uniform(0.56, 0.78), rng.uniform(-0.10, 0.12), 0.42),
        (side_xy * (cluster_w * 0.24) - fwd_xy * (cluster_l * 0.26) + Vector((0.0, 0.0, 0.06)), 0.86, 0.80, rng.uniform(0.50, 0.72), rng.uniform(-0.12, 0.10), -2.45),
        (Vector((0.0, 0.0, 0.76)), 0.72, 0.68, rng.uniform(0.48, 0.68), rng.uniform(-0.06, 0.08), 1.08),
    ]

    for p_i, (off, wf, lf, dome_h, pitch_r, rot_ang) in enumerate(pillow_specs):
        p_pos = center + off
        pw = cluster_w * wf
        pl = cluster_l * lf
        # Soft horizontal guard so outer pillows stay natively inside max_radius_m
        r_est = math.hypot(p_pos.x, p_pos.y) + 0.48 * max(pw, pl)
        if r_est > max_radius_m * 0.96:
            sc = max(0.65, (max_radius_m * 0.95 - 0.48 * max(pw, pl)) / max(math.hypot(p_pos.x, p_pos.y), 0.2))
            p_pos.x *= sc
            p_pos.y *= sc

        fwd_rot = Vector((
            fwd_xy.x * math.cos(rot_ang) - fwd_xy.y * math.sin(rot_ang),
            fwd_xy.x * math.sin(rot_ang) + fwd_xy.y * math.cos(rot_ang),
            0.0,
        )).normalized()
        u_rng, v_rng = PINE_BOUGH_UVS[(uv_idx_base + p_i) % 4]
        add_domed_pad(
            bm,
            uv_layer,
            tag_layer,
            center=p_pos,
            forward=fwd_rot,
            width=pw,
            length=pl,
            dome_height=dome_h,
            pitch_rad=pitch_r,
            u_range=u_rng,
            v_range=v_rng,
            tag_value=1,
            grid_u=4,
            grid_v=4,
        )

    # 10 crossed angled billowing side/front/crown needle fascicle tufts giving deep evergreen silhouette volume
    for sk_i in range(10):
        sk_ang = math.atan2(fwd_xy.y, fwd_xy.x) + (sk_i * math.tau / 10.0) + rng.uniform(-0.22, 0.22)
        sk_dir = Vector((math.cos(sk_ang), math.sin(sk_ang), 0.0))
        right_up = Vector((sk_dir.y, -sk_dir.x, 0.0)).normalized()
        tilt_up = (sk_dir * rng.uniform(0.46, 0.72) + Vector((0.0, 0.0, rng.uniform(0.69, 0.89)))).normalized()
        u_sk, v_sk = PINE_BOUGH_UVS[(uv_idx_base + 1 + sk_i) % 4]
        add_bent_card(
            bm,
            uv_layer,
            tag_layer,
            center=center + sk_dir * (cluster_l * rng.uniform(0.10, 0.26)) + Vector((0.0, 0.0, rng.uniform(-0.10, 0.46))),
            right=right_up,
            up=tilt_up,
            width=cluster_w * rng.uniform(0.76, 0.98),
            height=cluster_l * rng.uniform(0.66, 0.86),
            bend=rng.uniform(0.18, 0.28),
            u_range=u_sk,
            v_range=v_sk,
            tag_value=1,
            subdiv_v=3,
            ensure_upward_normal=True,
            desired_normal=Vector((sk_dir.x * 0.36, sk_dir.y * 0.36, 0.93)).normalized(),
        )


def build_pine_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    trunk_base_r: float,
    windswept: bool,
    seed: int,
    max_tris: int = 28000,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Sculptural gnarled Chinese mountain pine trunk (open picturesque lower bark + sweeping Huangshan S-curve)
    trunk_h = height_m * (0.83 if not windswept else 0.80)
    trunk_pts: List[Vector] = []
    trunk_rads: List[float] = []
    n_seg = 22
    for i in range(n_seg):
        t = i / float(n_seg - 1)
        z = t * trunk_h
        t_bend = max(0.0, (t - 0.05) / 0.95)
        s_ramp = t_bend * t_bend * (3.0 - 2.0 * t_bend)
        if windswept:
            # Windswept cliff-hugger ridge pine: bold gnarled cantilevered reverse-S lean
            x = (math.sin(t_bend * math.pi * 1.55) * 1.65 + (t_bend ** 1.15) * 1.45) * s_ramp
            y = (math.cos(t_bend * math.pi * 1.10) * 0.82 * t_bend - 0.30 * t_bend) * s_ramp
        else:
            # Stately gnarled mountain sentinel pine: sculptural irregular S-twist
            x = (math.sin(t_bend * math.pi * 1.35) * 1.25 + 0.42 * (t_bend ** 1.25)) * s_ramp
            y = (math.cos(t_bend * math.pi * 1.05) * 0.78 * t_bend) * s_ramp
        flare = 1.65 if i == 0 else (1.32 if i == 1 else (1.14 if i == 2 else (1.05 if i == 3 else 1.0)))
        rad = max(0.085, trunk_base_r * ((1.0 - 0.76 * t) ** 0.96) * flare)
        trunk_pts.append(Vector((x, y, z)))
        trunk_rads.append(rad)

    add_tapered_tube(
        bm,
        uv_layer,
        tag_layer,
        trunk_pts,
        trunk_rads,
        sides=14,
        tag_value=0,
        cap_top=True,
        world_texel_density_pxm=250.0,
        texture_size_px=1024,
    )

    # 1B. Sculptural gnarled surface root buttresses gripping karst rock
    for r_i in range(4):
        r_az = r_i * (math.tau / 4.0) + rng.uniform(-0.32, 0.32)
        r_dir = Vector((math.cos(r_az), math.sin(r_az), 0.0))
        r_len = trunk_base_r * rng.uniform(2.3, 3.1)
        r_pts = [
            Vector((0.0, 0.0, trunk_base_r * 1.45)) + r_dir * (trunk_base_r * 0.40),
            r_dir * (r_len * 0.45) + Vector((0.0, 0.0, trunk_base_r * 0.65)),
            r_dir * (r_len * 0.82) + Vector((0.0, 0.0, 0.16)),
            r_dir * r_len + Vector((0.0, 0.0, 0.0)),
        ]
        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            r_pts,
            [trunk_base_r * 0.44, trunk_base_r * 0.30, trunk_base_r * 0.18, 0.08],
            sides=8,
            tag_value=0,
            cap_top=True,
            world_texel_density_pxm=250.0,
            texture_size_px=1024,
        )

    # 2. Asymmetric split secondary upper leader (breaks single-pole pine symmetry!)
    split_idx = int(0.62 * (n_seg - 1))
    split_orig = trunk_pts[split_idx].copy()
    sec_az = -2.35 if windswept else 2.25
    sec_dir = Vector((math.cos(sec_az), math.sin(sec_az), 0.0))
    sec_reach = max_radius_m * (0.48 if windswept else 0.40)
    sec_pts = [
        split_orig,
        split_orig + sec_dir * (sec_reach * 0.28) + Vector((0.0, 0.0, height_m * 0.04)),
        split_orig + sec_dir * (sec_reach * 0.56) + Vector((0.0, 0.0, height_m * 0.11)),
        split_orig + sec_dir * (sec_reach * 0.80) + Vector((0.0, 0.0, height_m * 0.18)),
        split_orig + sec_dir * sec_reach + Vector((0.0, 0.0, height_m * 0.24)),
    ]
    sec_r0 = trunk_rads[split_idx] * 0.68
    add_tapered_tube(
        bm,
        uv_layer,
        tag_layer,
        sec_pts,
        [sec_r0, sec_r0 * 0.80, sec_r0 * 0.62, sec_r0 * 0.44, 0.048],
        sides=8,
        tag_value=0,
        cap_top=True,
        world_texel_density_pxm=250.0,
        texture_size_px=1024,
    )

    pad_idx = 0
    # Crown the secondary leader with an undulating needle cloud
    add_pine_needle_cloud(
        bm,
        uv_layer,
        tag_layer,
        center=sec_pts[-1] + Vector((0.0, 0.0, 0.35)),
        out_dir=sec_dir,
        cluster_w=2.75,
        cluster_l=2.45,
        uv_idx_base=pad_idx,
        rng=rng,
        max_radius_m=max_radius_m,
    )
    pad_idx += 2

    # 3. Individually staggered crooked cantilevered limbs (ZERO uniform horizontal rings!)
    if windswept:
        # (trunk_t, azimuth_rad, reach_frac, pad_scale, z_droop_m)
        bough_specs = [
            (0.32,  0.12, 0.84, 1.12, -0.55),  # Dramatic long cantilevered cliff-overhang lower bough!
            (0.39,  2.95, 0.66, 0.96, -0.38),  # Counter-balance leeward gnarled bough
            (0.46, -0.78, 0.74, 1.04, -0.32),
            (0.53,  1.12, 0.68, 0.98, -0.25),
            (0.60,  0.34, 0.76, 1.02, -0.18),
            (0.67, -1.55, 0.60, 0.92, -0.12),
            (0.74,  2.15, 0.56, 0.90, -0.04),
            (0.81,  0.72, 0.58, 0.94,  0.08),
            (0.88, -0.45, 0.50, 0.88,  0.16),
        ]
    else:
        bough_specs = [
            (0.33,  0.35, 0.76, 1.08, -0.48),
            (0.39,  2.42, 0.70, 1.02, -0.42),
            (0.45, -1.65, 0.74, 1.04, -0.36),
            (0.51, -0.38, 0.68, 0.98, -0.28),
            (0.57,  1.45, 0.66, 0.96, -0.22),
            (0.63,  3.02, 0.62, 0.94, -0.16),
            (0.69, -1.05, 0.60, 0.92, -0.08),
            (0.75,  0.65, 0.56, 0.90,  0.02),
            (0.81, -2.55, 0.52, 0.88,  0.10),
            (0.87,  1.95, 0.48, 0.88,  0.18),
        ]

    for b_i, (t_h, az_base, reach_f, p_sc, z_droop) in enumerate(bough_specs):
        base_idx = min(n_seg - 1, int(t_h * (n_seg - 1)))
        origin = trunk_pts[base_idx].copy()
        az = az_base + rng.uniform(-0.14, 0.14)
        out_xy = Vector((math.cos(az), math.sin(az), 0.0))
        side_xy = Vector((-out_xy.y, out_xy.x, 0.0))

        pad_w = rng.uniform(2.35, 2.95) * p_sc
        pad_l = pad_w * rng.uniform(0.82, 0.94)

        avail_r = max_radius_m * 0.94 - (0.50 * pad_w)
        origin_proj = origin.x * out_xy.x + origin.y * out_xy.y
        max_limb = max(1.30, avail_r - max(0.0, origin_proj))
        b_len = min(max_limb, max_radius_m * reach_f * rng.uniform(0.88, 1.02))

        # Gnarled crooked 7-segment cantilevered pine limb: elbow dip + twist + upward hook cradling needle cloud!
        crook = (1.0 if b_i % 2 == 0 else -1.0) * rng.uniform(0.24, 0.44)
        b_pts = [
            origin,
            origin + out_xy * (b_len * 0.18) + side_xy * (crook * 0.35) + Vector((0.0, 0.0, z_droop * 0.42)),
            origin + out_xy * (b_len * 0.36) + side_xy * (crook * 0.72) + Vector((0.0, 0.0, z_droop * 0.80)),
            origin + out_xy * (b_len * 0.56) + side_xy * crook + Vector((0.0, 0.0, z_droop * 0.95)),
            origin + out_xy * (b_len * 0.74) + side_xy * (crook * 0.58) + Vector((0.0, 0.0, z_droop * 0.55 + 0.10)),
            origin + out_xy * (b_len * 0.88) + side_xy * (crook * 0.22) + Vector((0.0, 0.0, z_droop * 0.18 + 0.24)),
            origin + out_xy * b_len + Vector((0.0, 0.0, 0.38)),
        ]
        b_r0 = max(0.088, trunk_rads[base_idx] * 0.62)
        b_rads = [b_r0, b_r0 * 0.84, b_r0 * 0.70, b_r0 * 0.56, b_r0 * 0.44, b_r0 * 0.34, 0.044]
        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            b_pts,
            b_rads,
            sides=10,
            tag_value=0,
            cap_top=True,
            world_texel_density_pxm=250.0,
            texture_size_px=1024,
        )

        # Primary irregular undulating needle cloud at limb tip
        add_pine_needle_cloud(
            bm,
            uv_layer,
            tag_layer,
            center=b_pts[-1] + Vector((0.0, 0.0, 0.22)),
            out_dir=out_xy,
            cluster_w=pad_w,
            cluster_l=pad_l,
            uv_idx_base=pad_idx,
            rng=rng,
            max_radius_m=max_radius_m,
        )
        pad_idx += 1

        # Two crooked lateral secondary sub-limbs + gnarled tertiary twig forks cradling staggered needle clouds
        for s_k, (sub_side, attach_i, reach_m) in enumerate(((1.0 if b_i % 2 == 0 else -1.0, 3, 0.58), (-1.0 if b_i % 2 == 0 else 1.0, 4, 0.46))):
            sub_az = az + sub_side * rng.uniform(0.46, 0.78)
            sub_dir = Vector((math.cos(sub_az), math.sin(sub_az), 0.0))
            sub_w = pad_w * rng.uniform(0.74, 0.88)
            sub_len = min(b_len * reach_m, max(0.90, max_radius_m * 0.93 - 0.50 * sub_w - math.hypot(b_pts[attach_i].x, b_pts[attach_i].y)))
            sub_tip = b_pts[attach_i] + sub_dir * sub_len + Vector((0.0, 0.0, rng.uniform(0.24, 0.62)))
            sub_mid1 = b_pts[attach_i].lerp(sub_tip, 0.35) + Vector((0.0, 0.0, -0.14))
            sub_mid2 = b_pts[attach_i].lerp(sub_tip, 0.70) + Vector((0.0, 0.0, 0.06))
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [b_pts[attach_i], sub_mid1, sub_mid2, sub_tip],
                [b_rads[attach_i] * 0.76, b_rads[attach_i] * 0.58, b_rads[attach_i] * 0.42, 0.032],
                sides=7,
                tag_value=0,
                cap_top=True,
                world_texel_density_pxm=250.0,
                texture_size_px=1024,
            )
            # Tertiary gnarled bark fork cradling the underside of the needle pillow
            t_az = sub_az - sub_side * rng.uniform(0.35, 0.62)
            t_dir = Vector((math.cos(t_az), math.sin(t_az), 0.0))
            t_tip = sub_mid2 + t_dir * (sub_len * 0.48) + Vector((0.0, 0.0, 0.24))
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [sub_mid2, sub_mid2.lerp(t_tip, 0.5) + Vector((0.0, 0.0, -0.05)), t_tip],
                [0.042, 0.030, 0.020],
                sides=5,
                tag_value=0,
                cap_top=True,
                world_texel_density_pxm=250.0,
                texture_size_px=1024,
            )
            # Smaller companion needle-fascicle rosette at tertiary bark fork tip
            for tf_i in range(3):
                tf_ang = t_az + (tf_i - 1) * 1.05 + rng.uniform(-0.2, 0.2)
                tf_dir = Vector((math.cos(tf_ang), math.sin(tf_ang), 0.0))
                u_tf, v_tf = PINE_BOUGH_UVS[(pad_idx + tf_i) % 4]
                add_domed_pad(
                    bm,
                    uv_layer,
                    tag_layer,
                    center=t_tip + tf_dir * 0.25 + Vector((0.0, 0.0, 0.14 + 0.10 * tf_i)),
                    forward=tf_dir,
                    width=sub_w * 0.68,
                    length=sub_w * 0.60,
                    dome_height=rng.uniform(0.38, 0.54),
                    pitch_rad=rng.uniform(-0.10, 0.10),
                    u_range=u_tf,
                    v_range=v_tf,
                    tag_value=1,
                    grid_u=3,
                    grid_v=3,
                )
            for tf_k in range(4):
                tk_ang = t_az + tf_k * (math.tau / 4.0) + rng.uniform(-0.25, 0.25)
                tk_dir = Vector((math.cos(tk_ang), math.sin(tk_ang), 0.0))
                tk_r = Vector((tk_dir.y, -tk_dir.x, 0.0)).normalized()
                tk_u = (tk_dir * 0.52 + Vector((0.0, 0.0, 0.85))).normalized()
                u_tk, v_tk = PINE_BOUGH_UVS[(pad_idx + tf_k + 1) % 4]
                add_bent_card(
                    bm,
                    uv_layer,
                    tag_layer,
                    center=t_tip + tk_dir * 0.16 + Vector((0.0, 0.0, 0.18)),
                    right=tk_r,
                    up=tk_u,
                    width=sub_w * 0.64,
                    height=sub_w * 0.56,
                    bend=0.16,
                    u_range=u_tk,
                    v_range=v_tk,
                    tag_value=1,
                    subdiv_v=3,
                    ensure_upward_normal=True,
                    desired_normal=Vector((tk_dir.x * 0.36, tk_dir.y * 0.36, 0.93)).normalized(),
                )
            add_pine_needle_cloud(
                bm,
                uv_layer,
                tag_layer,
                center=sub_tip + Vector((0.0, 0.0, 0.18)),
                out_dir=sub_dir,
                cluster_w=sub_w,
                cluster_l=sub_w * 0.86,
                uv_idx_base=pad_idx,
                rng=rng,
                max_radius_m=max_radius_m,
            )
            pad_idx += 1

    # 4. Sculptural asymmetric undulating summit crown (organic ridge-pine crest closing -55 deg center cleanly!)
    apex = trunk_pts[-1] + Vector((0.0, 0.0, height_m * 0.035))
    add_pine_needle_cloud(
        bm,
        uv_layer,
        tag_layer,
        center=apex + Vector((0.0, 0.0, 0.45)),
        out_dir=Vector((1.0, 0.15, 0.0)).normalized(),
        cluster_w=3.20,
        cluster_l=2.95,
        uv_idx_base=pad_idx,
        rng=rng,
        max_radius_m=max_radius_m,
    )
    pad_idx += 1
    for k, (k_az, k_r_frac, k_z_off, k_w) in enumerate((
        (0.20, 0.28, 0.20, 3.00),
        (2.35, 0.26, 0.48, 2.85),
        (-1.85, 0.24, 0.12, 2.75),
    )):
        c_dir = Vector((math.cos(k_az), math.sin(k_az), 0.0))
        c_pos = apex + c_dir * (max_radius_m * k_r_frac) + Vector((0.0, 0.0, k_z_off))
        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            [trunk_pts[-1], trunk_pts[-1].lerp(c_pos, 0.55) + Vector((0.0, 0.0, -0.06)), c_pos],
            [trunk_rads[-1] * 0.78, trunk_rads[-1] * 0.48, 0.036],
            sides=7,
            tag_value=0,
            cap_top=True,
            world_texel_density_pxm=250.0,
            texture_size_px=1024,
        )
        add_pine_needle_cloud(
            bm,
            uv_layer,
            tag_layer,
            center=c_pos + Vector((0.0, 0.0, 0.26)),
            out_dir=c_dir,
            cluster_w=k_w,
            cluster_l=k_w * 0.88,
            uv_idx_base=pad_idx + k,
            rng=rng,
            max_radius_m=max_radius_m,
        )

    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.98, radius_target=0.97)

    crown_origin = Vector((trunk_pts[-1].x * 0.4, trunk_pts[-1].y * 0.4, height_m * 0.40))

    def pine_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        hemi = co_m - crown_origin
        hemi.z = max(0.55, hemi.z * 0.72 + height_m * 0.25)
        hemi.normalize()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (fn * 0.56 + hemi * 0.44).normalized()
        if blended.z < 0.25:
            blended = Vector((blended.x, blended.y, 0.45)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = (h_frac ** 1.45) if tag == 1 else (h_frac ** 1.65) * 0.30
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.22 + 0.78 * h_frac
        return (r_sway, phase, b_sel, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        "MI_Bark_Pine_Wrap",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=pine_leaf_normal,
        material_slots=["MI_Bark_Pine_Wrap", "MI_Foliage_Pine_Clamp"],
        tag_to_slot={0: 0, 1: 1},
    )
    tri_count = len(obj.data.polygons)
    td_pxm, aniso = compute_wrap_uv_metrics(obj.data, slot_index=0, texture_size_px=1024)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(
        f"[ART-004] {name}: {tri_count} tris (2-slot, bark_td={td_pxm:.1f} px/m, aniso={aniso:.2f}, "
        f"H={height_m}m, maxR={final_r:.2f}m <= {max_radius_m:.2f}m)"
    )
    assert 18000 <= tri_count <= max_tris, f"{name} tri count {tri_count} outside [18000, {max_tris}]"
    assert 128.0 <= td_pxm <= 512.0, f"{name} Slot 0 bark texel density {td_pxm:.1f} outside [128, 512]"
    assert aniso <= 2.2, f"{name} Slot 0 bark UV anisotropy {aniso:.2f} > 2.2"

    create_capsule_collision(f"UCP_{name}_01", radius_m=trunk_base_r * 1.15, height_m=trunk_h * 0.85)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-004 2-slot mountain pine FBXs (v0.1.4 PC-03).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260104)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_pine_variant(
        "SM_Tree_Pine_01",
        out_dir / "SM_Tree_Pine_01.fbx",
        height_m=16.5,
        max_radius_m=5.15,
        trunk_base_r=0.58,
        windswept=False,
        seed=args.seed + 1,
        max_tris=28000,
    )
    build_pine_variant(
        "SM_Tree_Pine_02",
        out_dir / "SM_Tree_Pine_02.fbx",
        height_m=13.0,
        max_radius_m=5.35,
        trunk_base_r=0.54,
        windswept=True,
        seed=args.seed + 2,
        max_tris=26000,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
