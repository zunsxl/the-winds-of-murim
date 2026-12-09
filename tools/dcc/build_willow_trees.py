#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-016 Riverside Weeping Willow Trees (v0.1.1).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, ArtSource/ART_README.md §3.1):
  - SM_Tree_Willow_01.fbx: <= 10,500 tris, H 12.5 m, R <= 7.2 m, UCP_SM_Tree_Willow_01_01
      Iconic wide riverside weeping willow with gracefully arched dark-furrowed boughs,
      slender drooping bare Winter twigs (B=0), and long cascading leaf curtains (B=1).
  - SM_Tree_Willow_02.fbx: <= 10,500 tris, H 10.0 m, R <= 6.4 m, UCP_SM_Tree_Willow_02_01
      Leaning poolside weeping willow with asymmetric waterward drape.

UV & Vertex Color Contract:
  - T_Leaf_Willow_D.png (2048x2048): 4 vertical hanging curtain strips:
      Strip 1..4: U in [0.01..0.24], [0.26..0.49], [0.51..0.74], [0.76..0.99],
      V_blender = 0.99 at top bough attachment -> 0.01 at bottom swaying tip.
  - WindWeights:
      R = primary sway weight (0.0 at ground trunk base; on leaf curtains increases smoothly
          from ~0.16 at top bough anchor down to 1.00 at swaying bottom frond tips!)
      G = per-curtain / branch phase offset [0, 1]
      B = 0.0 on arched trunk, boughs & slender hanging Winter twigs; 1.0 on draping leaf curtains
      A = vertical / crown AO [0.20, 1.00]
  - LINT-ART-09: All leaf-curtain triangles enforce outward/upward hemispherical crown normals
      (mean normal.z > 0.40, 0% < 0.0) for luminous backlit foliage translucency.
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
    add_domed_pad,
    add_tapered_tube,
    create_capsule_collision,
    export_ue5_fbx,
    finalize_render_mesh,
    normalize_foliage_bounds,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Leaf_Willow_D.png 4 vertical strips (top-anchored at V_blender=0.99)
WILLOW_STRIP_US: List[Tuple[float, float]] = [
    (0.01, 0.24),
    (0.26, 0.49),
    (0.51, 0.74),
    (0.76, 0.99),
]
WILLOW_STRIP_V = (0.01, 0.99)


def add_willow_curtain_strip(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    anchor: Vector,
    out_dir: Vector,
    width: float,
    length: float,
    outward_bow: float,
    sway_drift: Vector,
    u_range: Tuple[float, float],
    v_range: Tuple[float, float] = WILLOW_STRIP_V,
    yaw_twist: float = 0.0,
    subdiv_v: int = 4,
    z_floor: float = 0.95,
) -> None:
    """Add a gracefully cascading hanging willow leaf curtain strip anchored at top (V_blender=0.99).

    Gently bows outward from the crown dome and drapes downward toward z_floor with subtle organic twist.
    """
    out_xy = Vector((out_dir.x, out_dir.y, 0.0))
    if out_xy.length < 1e-5:
        out_xy = Vector((1.0, 0.0, 0.0))
    out_xy.normalize()
    base_right = Vector((-out_xy.y, out_xy.x, 0.0)).normalized()

    # Clamp curtain length so tips clear ground cleanly (framing trunk & riverbank underneath)
    eff_len = max(1.35, min(length, anchor.z - z_floor))
    u0, u1 = u_range
    v0, v1 = v_range

    rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for iv in range(subdiv_v + 1):
        # td = 0 at top bough attach (V_blender=v1=0.99) -> 1 at hanging bottom tip (V_blender=v0=0.01)
        td = iv / float(subdiv_v)
        # Graceful parabolic waterfall drape: arches softly outward then falls plumb with gentle wind sway
        out_arc = outward_bow * (1.0 - (1.0 - td) ** 1.8) + 0.14 * math.sin(td * math.pi)
        z_drop = eff_len * (td ** 1.08)
        p_mid = anchor + out_xy * out_arc + sway_drift * (td ** 1.6) - Vector((0.0, 0.0, z_drop))

        # Slight twist along length gives volumetric shimmer from all camera angles
        tw = yaw_twist * td
        r_vec = (base_right * math.cos(tw) + out_xy * math.sin(tw)).normalized()
        # Slightly wider in upper-mid curtain, gently tapered at bottom tips
        w_row = width * (0.86 + 0.24 * math.sin(td * math.pi * 0.85))
        vl = bm.verts.new(p_mid - r_vec * (0.5 * w_row))
        vr = bm.verts.new(p_mid + r_vec * (0.5 * w_row))
        rows.append((vl, vr))

    for iv in range(subdiv_v):
        td0 = iv / float(subdiv_v)
        td1 = (iv + 1) / float(subdiv_v)
        # V_blender = 0.99 at top (td=0) -> 0.01 at bottom tip (td=1)
        vv0 = v1 - (v1 - v0) * td0
        vv1 = v1 - (v1 - v0) * td1
        l0, r0 = rows[iv]
        l1, r1 = rows[iv + 1]
        try:
            f = bm.faces.new((l0, r0, r1, l1))
        except ValueError:
            continue
        f[tag_layer] = 1
        for loop, uv in zip(f.loops, [(u0, vv0), (u1, vv0), (u1, vv1), (u0, vv1)]):
            loop[uv_layer].uv = uv


def add_willow_crown_veil(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    anchor: Vector,
    out_dir: Vector,
    width: float,
    length: float,
    u_range: Tuple[float, float],
) -> None:
    """Add an upper-crown arched weeping frond veil closing the -55 deg top-down crown silhouette cleanly."""
    out_xy = Vector((out_dir.x, out_dir.y, 0.0))
    if out_xy.length < 1e-5:
        out_xy = Vector((1.0, 0.0, 0.0))
    out_xy.normalize()
    right = Vector((out_xy.y, -out_xy.x, 0.0)).normalized()

    u0, u1 = u_range
    # Use upper 68% of the hanging curtain strip for lush arched crown dome veils
    v_top = 0.98
    v_bot = 0.30
    subdiv_v = 3

    rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for iv in range(subdiv_v + 1):
        td = iv / float(subdiv_v)
        # Arches smoothly up slightly then sweeps outward and downward like weeping crown shoulders
        horiz = length * td
        z_curve = 0.32 * math.sin(td * math.pi * 0.75) - (td ** 1.75) * (length * 0.62)
        p_mid = anchor + out_xy * horiz + Vector((0.0, 0.0, z_curve))
        w_row = width * (0.78 + 0.34 * math.sin(td * math.pi * 0.85))
        cup = -0.10 * width
        rows.append((
            bm.verts.new(p_mid - right * (0.5 * w_row) + Vector((0.0, 0.0, cup))),
            bm.verts.new(p_mid),
            bm.verts.new(p_mid + right * (0.5 * w_row) + Vector((0.0, 0.0, cup))),
        ))

    u_mid = 0.5 * (u0 + u1)
    for iv in range(subdiv_v):
        td0 = iv / float(subdiv_v)
        td1 = (iv + 1) / float(subdiv_v)
        vv0 = v_top - (v_top - v_bot) * td0
        vv1 = v_top - (v_top - v_bot) * td1
        l0, c0, r0 = rows[iv]
        l1, c1, r1 = rows[iv + 1]
        for quad, uvs in (
            ((l0, c0, c1, l1), [(u0, vv0), (u_mid, vv0), (u_mid, vv1), (u0, vv1)]),
            ((c0, r0, r1, c1), [(u_mid, vv0), (u1, vv0), (u1, vv1), (u_mid, vv1)]),
        ):
            try:
                f = bm.faces.new(quad)
            except ValueError:
                continue
            f[tag_layer] = 1
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


def build_willow_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    trunk_base_r: float,
    lean_waterward: float,
    num_primary_boughs: int,
    seed: int,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Gracefully arched furrowed willow trunk with strong riverside root buttress flare
    trunk_h = height_m * 0.44
    trunk_pts: List[Vector] = []
    trunk_rads: List[float] = []
    n_seg = 10
    lean_dir_x = lean_waterward
    lean_dir_y = rng.uniform(-0.35, 0.35)
    for i in range(n_seg):
        t = i / float(n_seg - 1)
        z = t * trunk_h
        curve_x = lean_dir_x * (t ** 1.25) + math.sin(t * math.pi) * 0.32
        curve_y = lean_dir_y * (t ** 1.15) + math.cos(t * math.pi * 0.8) * 0.16 * t
        flare = 1.65 if i == 0 else (1.25 if i == 1 else 1.0)
        rad = max(0.14, trunk_base_r * ((1.0 - 0.56 * t) ** 0.95) * flare)
        trunk_pts.append(Vector((curve_x, curve_y, z)))
        trunk_rads.append(rad)

    add_tapered_tube(bm, uv_layer, tag_layer, trunk_pts, trunk_rads, sides=8, tag_value=0)

    # Collect curtain anchor points: (pos, out_dir, drape_len, is_outer)
    curtain_anchors: List[Tuple[Vector, Vector, float, bool]] = []
    veil_anchors: List[Tuple[Vector, Vector, float]] = []

    trunk_top = trunk_pts[-1].copy()
    z_floor = 1.10 if height_m > 11.0 else 0.85

    # 2. Broad fountain-like arched primary boughs + weeping secondary limbs + bare hanging Winter twigs (B=0)
    for bi in range(num_primary_boughs):
        az_base = (bi * 2.0 * math.pi / float(num_primary_boughs)) + rng.uniform(-0.22, 0.22)
        # Waterward (+X) bias on leaning poolside willow variant
        water_bias = 1.0 + (0.28 * math.cos(az_base) if lean_waterward > 1.0 else 0.12 * math.cos(az_base))
        out_xy = Vector((math.cos(az_base), math.sin(az_base), 0.0))
        side_xy = Vector((-out_xy.y, out_xy.x, 0.0))

        attach_idx = max(5, min(n_seg - 1, int((0.68 + 0.32 * (bi % 3) / 2.0) * (n_seg - 1))))
        origin = trunk_pts[attach_idx].copy()

        # Primary bough arches up steeply into dome crown then sweeps wide & gracefully outward
        avail_r = max_radius_m * 0.82
        b_reach = min(avail_r, max_radius_m * rng.uniform(0.56, 0.72) * water_bias)
        b_peak_z = height_m * rng.uniform(0.76, 0.92)
        b_tip_z = height_m * rng.uniform(0.58, 0.74)

        b_pts: List[Vector] = []
        b_rads: List[float] = []
        b_r0 = max(0.08, trunk_rads[attach_idx] * 0.56)
        for s in range(6):
            st = s / 5.0
            r_xy = b_reach * (st ** 0.92)
            # Fountain arch curve: climbs steeply then arches over gently downward at outer tip
            z_arch = (
                origin.z * (1.0 - st)
                + b_tip_z * st
                + (b_peak_z - 0.5 * (origin.z + b_tip_z)) * math.sin(st * math.pi)
            )
            crook = math.sin(st * math.pi * 1.4 + bi) * 0.24 * st
            p = Vector((
                origin.x + out_xy.x * r_xy + side_xy.x * crook,
                origin.y + out_xy.y * r_xy + side_xy.y * crook,
                z_arch,
            ))
            b_pts.append(p)
            b_rads.append(max(0.028, b_r0 * (1.0 - 0.76 * st)))

        add_tapered_tube(bm, uv_layer, tag_layer, b_pts, b_rads, sides=5, tag_value=0)
        veil_anchors.append((b_pts[2], out_xy, rng.uniform(2.6, 3.6)))
        veil_anchors.append((b_pts[3], out_xy, rng.uniform(2.4, 3.2)))
        curtain_anchors.append((b_pts[3], out_xy, rng.uniform(4.2, 6.2), False))
        curtain_anchors.append((b_pts[-1], out_xy, rng.uniform(4.6, 6.8), True))

        # 2 weeping secondary limbs per primary bough curving outward & hanging gracefully
        for sec_i, (j_idx, side_s) in enumerate(((2, -1.0), (4, 1.0))):
            s_orig = b_pts[j_idx].copy()
            s_az = az_base + side_s * rng.uniform(0.38, 0.74)
            s_dir = Vector((math.cos(s_az), math.sin(s_az), 0.0))
            s_reach = b_reach * rng.uniform(0.36, 0.52)
            s_mid = s_orig + s_dir * (s_reach * 0.55) + Vector((0.0, 0.0, rng.uniform(0.45, 0.95)))
            s_tip = s_orig + s_dir * s_reach + Vector((0.0, 0.0, rng.uniform(-0.55, 0.15)))
            # Keep inside horizontal radius envelope
            tip_r = math.hypot(s_tip.x, s_tip.y)
            if tip_r > max_radius_m * 0.86:
                sc = (max_radius_m * 0.86) / tip_r
                s_tip.x *= sc
                s_tip.y *= sc
                s_mid.x *= sc
                s_mid.y *= sc
            s_r0 = max(0.025, b_rads[j_idx] * 0.65)
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [s_orig, s_mid, s_tip],
                [s_r0, s_r0 * 0.52, 0.014],
                sides=4,
                tag_value=0,
            )
            veil_anchors.append((s_mid, s_dir, rng.uniform(2.1, 2.9)))
            curtain_anchors.append((s_mid, s_dir, rng.uniform(4.2, 6.0), False))
            curtain_anchors.append((s_tip, s_dir, rng.uniform(4.5, 6.4), True))

            # 2 slender hanging Winter willow branch tendrils (B=0) per secondary limb!
            # Gives unmistakable weeping willow silhouette even when bare in Winter!
            for tw_i, tw_anchor in enumerate((s_mid, s_tip)):
                hang_len = min(tw_anchor.z - z_floor - 0.3, rng.uniform(2.4, 4.4))
                if hang_len > 1.0:
                    tw_out = s_dir * rng.uniform(0.28, 0.58)
                    tw_pts = [
                        tw_anchor,
                        tw_anchor + tw_out * 0.45 - Vector((0.0, 0.0, hang_len * 0.32)),
                        tw_anchor + tw_out * 0.85 - Vector((0.0, 0.0, hang_len * 0.68)),
                        tw_anchor + tw_out * 1.05 - Vector((0.0, 0.0, hang_len)),
                    ]
                    add_tapered_tube(
                        bm,
                        uv_layer,
                        tag_layer,
                        tw_pts,
                        [0.016, 0.012, 0.008, 0.005],
                        sides=3,
                        tag_value=0,
                        cap_top=False,
                    )

        # Hanging Winter tendril off primary bough tip
        p_hang = min(b_pts[-1].z - z_floor - 0.25, rng.uniform(2.8, 4.8))
        if p_hang > 1.0:
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [
                    b_pts[-1],
                    b_pts[-1] + out_xy * 0.38 - Vector((0.0, 0.0, p_hang * 0.34)),
                    b_pts[-1] + out_xy * 0.62 - Vector((0.0, 0.0, p_hang * 0.70)),
                    b_pts[-1] + out_xy * 0.72 - Vector((0.0, 0.0, p_hang)),
                ],
                [0.020, 0.014, 0.009, 0.005],
                sides=3,
                tag_value=0,
                cap_top=False,
            )

    # 3. Upper central crown dome boughs (creates iconic tall rounded-fountain willow crest!)
    for ui in range(4):
        u_az = ui * (math.pi * 0.5) + 0.42 + rng.uniform(-0.25, 0.25)
        u_dir = Vector((math.cos(u_az), math.sin(u_az), 0.0))
        u_mid = trunk_top + u_dir * (max_radius_m * 0.18) + Vector((0.0, 0.0, height_m * 0.34))
        u_tip = trunk_top + u_dir * (max_radius_m * 0.38) + Vector((0.0, 0.0, height_m * 0.48))
        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            [trunk_top, u_mid, u_tip],
            [trunk_rads[-1] * 0.48, trunk_rads[-1] * 0.26, 0.015],
            sides=4,
            tag_value=0,
        )
        veil_anchors.append((u_mid + Vector((0.0, 0.0, 0.4)), u_dir, rng.uniform(2.5, 3.3)))
        veil_anchors.append((u_tip, u_dir, rng.uniform(2.8, 3.6)))
        curtain_anchors.append((u_tip, u_dir, rng.uniform(4.6, 6.6), False))

    # 4. Airy layered weeping crown veils (narrow delicate arching cascade ribbons closing -55 deg crown cleanly!)
    strip_counter = 0
    for v_pos, v_dir, v_len in veil_anchors:
        for vi_sub, ang_jit in enumerate((-0.28, 0.28)):
            v_az = math.atan2(v_dir.y, v_dir.x) + ang_jit + rng.uniform(-0.14, 0.14)
            vd = Vector((math.cos(v_az), math.sin(v_az), 0.0))
            u_rng = WILLOW_STRIP_US[strip_counter % len(WILLOW_STRIP_US)]
            strip_counter += 1
            add_willow_crown_veil(
                bm,
                uv_layer,
                tag_layer,
                anchor=v_pos + Vector((0.0, 0.0, rng.uniform(-0.15, 0.22))),
                out_dir=vd,
                width=rng.uniform(0.92, 1.32),
                length=v_len * rng.uniform(0.85, 1.08),
                u_range=u_rng,
            )

    # Crown apex cap veils radiating softly from summit (narrow cascading wisps, zero shingle look!)
    summit = Vector((trunk_top.x + lean_dir_x * 0.18, trunk_top.y + lean_dir_y * 0.18, height_m * 0.94))
    for k in range(10):
        k_az = k * (2.0 * math.pi / 10.0) + rng.uniform(-0.18, 0.18)
        k_dir = Vector((math.cos(k_az), math.sin(k_az), 0.0))
        add_willow_crown_veil(
            bm,
            uv_layer,
            tag_layer,
            anchor=summit + Vector((math.cos(k_az) * 0.35, math.sin(k_az) * 0.35, rng.uniform(-0.25, 0.18))),
            out_dir=k_dir,
            width=rng.uniform(0.98, 1.35),
            length=rng.uniform(2.4, 3.4),
            u_range=WILLOW_STRIP_US[k % len(WILLOW_STRIP_US)],
        )

    # Additional fine drooping bare Winter branchlets (B=0) hanging gracefully around upper crown dome
    for w_i, (c_pos, c_dir, c_len, _is_outer) in enumerate(curtain_anchors):
        if w_i % 2 == 0:
            hang_l = min(c_pos.z - z_floor - 0.15, c_len * 0.78)
            if hang_l > 1.2:
                add_tapered_tube(
                    bm,
                    uv_layer,
                    tag_layer,
                    [
                        c_pos,
                        c_pos + c_dir * 0.28 - Vector((0.0, 0.0, hang_l * 0.30)),
                        c_pos + c_dir * 0.46 - Vector((0.0, 0.0, hang_l * 0.65)),
                        c_pos + c_dir * 0.52 - Vector((0.0, 0.0, hang_l)),
                    ],
                    [0.014, 0.010, 0.007, 0.004],
                    sides=3,
                    tag_value=0,
                    cap_top=False,
                )

    # 5. Long cascading weeping leaf curtains (paired V-crossed strips for 360-deg lush willow silhouette!)
    breeze_vec = Vector((0.32, 0.14, 0.0))
    for c_idx, (c_pos, c_dir, c_len, is_outer) in enumerate(curtain_anchors):
        n_pair = 3 if is_outer else 2
        for pi in range(n_pair):
            ang_off = (pi - 0.5 * (n_pair - 1)) * 0.58 + rng.uniform(-0.18, 0.18)
            base_az = math.atan2(c_dir.y, c_dir.x) + ang_off
            p_dir = Vector((math.cos(base_az), math.sin(base_az), 0.0))
            p_anchor = c_pos + p_dir * rng.uniform(0.10, 0.55) + Vector((0.0, 0.0, rng.uniform(-0.20, 0.35)))
            r_xy = math.hypot(p_anchor.x, p_anchor.y)
            if r_xy > max_radius_m * 0.85:
                sc = (max_radius_m * 0.85) / r_xy
                p_anchor.x *= sc
                p_anchor.y *= sc

            w_strip = rng.uniform(1.25, 1.85) * (1.08 if is_outer else 0.94)
            l_strip = c_len * rng.uniform(0.84, 1.12)
            u_rng = WILLOW_STRIP_US[(c_idx + pi) % len(WILLOW_STRIP_US)]

            # Primary outer-facing curtain strip
            add_willow_curtain_strip(
                bm,
                uv_layer,
                tag_layer,
                anchor=p_anchor,
                out_dir=p_dir,
                width=w_strip,
                length=l_strip,
                outward_bow=rng.uniform(0.32, 0.68),
                sway_drift=breeze_vec * rng.uniform(0.6, 1.3),
                u_range=u_rng,
                yaw_twist=rng.uniform(-0.42, 0.42),
                subdiv_v=4,
                z_floor=z_floor,
            )

            # Crossed volumetric companion strip (rotated ~65 deg so never edge-on from any angle!)
            if pi == 0 or is_outer:
                u_rng2 = WILLOW_STRIP_US[(c_idx + pi + 2) % len(WILLOW_STRIP_US)]
                add_willow_curtain_strip(
                    bm,
                    uv_layer,
                    tag_layer,
                    anchor=p_anchor + Vector((0.0, 0.0, -0.15)),
                    out_dir=p_dir,
                    width=w_strip * 0.90,
                    length=l_strip * 0.92,
                    outward_bow=rng.uniform(0.24, 0.52),
                    sway_drift=breeze_vec * rng.uniform(0.5, 1.2),
                    u_range=u_rng2,
                    yaw_twist=(1.08 if (c_idx + pi) % 2 == 0 else -1.08),
                    subdiv_v=3,
                    z_floor=z_floor,
                )

    # Normalize exact vertical span [0.0, height_m] and horizontal radius <= 0.96 * max_radius_m
    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.96, radius_target=0.95)

    # Outward/upward hemispherical crown normals on all leaf curtains (LINT-ART-09)
    crown_norm_origin = Vector((lean_dir_x * 0.45, lean_dir_y * 0.45, height_m * 0.34))

    def willow_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        hemi = co_m - crown_norm_origin
        hemi.z = max(0.50, hemi.z * 0.72 + height_m * 0.24)
        if hemi.length < 1e-4:
            hemi = Vector((0.0, 0.0, 1.0))
        else:
            hemi.normalize()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (hemi * 0.78 + fn * 0.22).normalized()
        if blended.z < 0.26:
            blended = Vector((blended.x, blended.y, 0.42)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        if tag == 1:
            # ART-016 contract: R increases smoothly from top bough anchor (V_blender=0.99)
            # down to swaying bottom frond tip (V_blender=0.01)!
            t_drape = max(0.0, min(1.0, (0.99 - uv[1]) / 0.98))
            r_sway = 0.16 + 0.84 * (t_drape ** 1.25)
            # Gentle vertical AO: slightly brighter on upper sunlit crown dome, softly shaded inside lower skirt
            ao = 0.38 + 0.62 * h_frac
            return (r_sway, phase, 1.0, ao)
        # Trunk, arched boughs & bare Winter twigs (B = 0.0): anchored R = 0.0 at ground z=0
        r_sway = (h_frac ** 1.5) * 0.38
        ao = 0.16 + 0.84 * h_frac
        return (r_sway, phase, 0.0, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=willow_leaf_normal,
    )
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-016] {name}: {tri_count} tris (H={height_m}m, maxR={final_r:.2f}m <= {max_radius_m:.2f}m)")
    assert tri_count <= 10500, f"{name} exceeded 10,500 tris: {tri_count}"

    create_capsule_collision(f"UCP_{name}_01", radius_m=trunk_base_r * 1.15, height_m=trunk_h * 0.90)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-016 weeping willow tree FBXs (v0.1.1).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260116)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_willow_variant(
        "SM_Tree_Willow_01",
        out_dir / "SM_Tree_Willow_01.fbx",
        height_m=12.5,
        max_radius_m=7.2,
        trunk_base_r=0.58,
        lean_waterward=0.72,
        num_primary_boughs=7,
        seed=args.seed + 1,
    )
    build_willow_variant(
        "SM_Tree_Willow_02",
        out_dir / "SM_Tree_Willow_02.fbx",
        height_m=10.0,
        max_radius_m=6.4,
        trunk_base_r=0.48,
        lean_waterward=1.45,
        num_primary_boughs=6,
        seed=args.seed + 2,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
