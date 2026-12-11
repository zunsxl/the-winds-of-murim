#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-016 Riverside Weeping Willow Trees (v0.1.4 REM1).

Contract (docs/specs/v0.1.4-technical-spec.md, DEC-055 Family 2 Option A):
  - SM_Tree_Willow_01.fbx: <= 20,000 tris, H 12.5 m, R <= 7.2 m, 2-slot (Slot 0 Bark Wrap + Slot 1 Foliage Clamp), UCP_SM_Tree_Willow_01_01
  - SM_Tree_Willow_02.fbx: <= 18,000 tris, H 10.0 m, R <= 6.4 m, 2-slot (Slot 0 Bark Wrap + Slot 1 Foliage Clamp), UCP_SM_Tree_Willow_02_01

Pass 1 Art & Visual Review Remediation (AR-P0-03 / VR-P0-02):
  - Winter bare-branch LOD resilience (0 LOD bowling-pin / stake collapse):
      * Graceful leaning furrowed trunk transitioning smoothly into substantial, wide-spanning
        sweeping primary boughs, broad overarching secondary limbs, AND 42-52 prominent cascading
        drooping tertiary bare willow twigs on Slot 0 (M_MurimBark, WindWeights.B = 0) with robust
        structural branch radii (0.048-0.062 m shoulders -> 0.026-0.032 m tips) so UE5 LOD0..LOD3
        preserves the unmistakable weeping fountain silhouette at mid and far management distances!
  - Airy, layered, asymmetric warm-season foliage curtains (Slot 1, M_MurimFoliage):
      * Eliminates solid neon-green mop / haystack domes completely concealing the trunk.
      * Mounts layered, gracefully separated cascading leaf curtain clusters with dramatically
        staggered hem lengths and open visual windows revealing the leaning curved trunk and
        overarching dark boughs inside (matching Option A ART-003-006-016-018-ABC.jpg).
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
    add_tapered_tube,
    compute_wrap_uv_metrics,
    create_capsule_collision,
    export_ue5_fbx,
    finalize_render_mesh,
    normalize_foliage_bounds,
    parse_script_args,
    reset_scene_cm,
)
from dcc_common import append_three_col_ribbon_faces, eval_cubic_bezier, horizontal_dir

# T_Leaf_Willow_D.png 4 top-anchored vertical organic tendril strips (V_blender=0.986 top -> 0.014 tip)
WILLOW_STRIP_US: List[Tuple[float, float]] = [
    (0.014, 0.236),
    (0.264, 0.486),
    (0.514, 0.736),
    (0.764, 0.986),
]
WILLOW_STRIP_V = (0.014, 0.986)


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
    z_floor: float = 1.15,
    cup_depth: float = 0.13,
) -> None:
    """Add an airy 3-column gently cupped cascading willow curtain strip with tapered feathered tips."""
    out_xy = horizontal_dir(out_dir)
    base_right = Vector((-out_xy.y, out_xy.x, 0.0)).normalized()

    eff_len = max(1.55, min(length, anchor.z - z_floor))
    v0, v1 = v_range

    rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for iv in range(subdiv_v + 1):
        td = iv / float(subdiv_v)
        out_arc = outward_bow * (1.0 - (1.0 - td) ** 2.0) + 0.10 * math.sin(td * math.pi)
        z_drop = eff_len * (td ** 1.05)
        p_mid = anchor + out_xy * out_arc + sway_drift * (td ** 1.50) - Vector((0.0, 0.0, z_drop))

        tw = yaw_twist * td
        r_vec = (base_right * math.cos(tw) + out_xy * math.sin(tw)).normalized()
        n_out = (out_xy * math.cos(tw) - base_right * math.sin(tw)).normalized()

        # Airy natural willow plume taper (gracefully narrow at top attach, soft mid cascade, feathered tip)
        w_row = width * (0.76 + 0.26 * math.sin(td * math.pi * 0.85)) * (1.0 - 0.16 * (td ** 1.8))
        cup = cup_depth * width * (0.40 + 0.60 * math.sin(td * math.pi))
        vl = bm.verts.new(p_mid - r_vec * (0.5 * w_row) - n_out * cup)
        vc = bm.verts.new(p_mid + n_out * (cup * 0.38))
        vr = bm.verts.new(p_mid + r_vec * (0.5 * w_row) - n_out * cup)
        rows.append((vl, vc, vr))

    append_three_col_ribbon_faces(bm, (uv_layer, tag_layer, 1), rows, u_range, (v1, v0))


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
    """Add an airy arched upper-crown willow spray draping softly over upper boughs without sealing the canopy."""
    out_xy = horizontal_dir(out_dir)
    right = Vector((out_xy.y, -out_xy.x, 0.0)).normalized()

    v_top = 0.98
    v_bot = 0.22
    subdiv_v = 3

    rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for iv in range(subdiv_v + 1):
        td = iv / float(subdiv_v)
        horiz = length * td
        z_curve = 0.34 * math.sin(td * math.pi * 0.72) - (td ** 1.72) * (length * 0.72)
        p_mid = anchor + out_xy * horiz + Vector((0.0, 0.0, z_curve))
        w_row = width * (0.74 + 0.30 * math.sin(td * math.pi * 0.85))
        cup = -0.10 * width
        rows.append((
            bm.verts.new(p_mid - right * (0.5 * w_row) + Vector((0.0, 0.0, cup))),
            bm.verts.new(p_mid),
            bm.verts.new(p_mid + right * (0.5 * w_row) + Vector((0.0, 0.0, cup))),
        ))

    append_three_col_ribbon_faces(bm, (uv_layer, tag_layer, 1), rows, u_range, (v_top, v_bot))


def add_weeping_twig_branch(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    anchor: Vector,
    out_dir: Vector,
    tangent_hint: Vector,
    hang_len: float,
    out_reach: float,
    breeze_vec: Vector,
    r_top: float,
    r_tip: float,
) -> None:
    """Add a smooth 6-segment C1 Bezier drooping bare-Winter weeping willow twig on Slot 0 (LOD-resilient radii)."""
    out_xy = horizontal_dir(out_dir)

    p0 = anchor.copy()
    p1 = anchor + out_xy * (out_reach * 0.56) + Vector((0.0, 0.0, max(-0.04, min(0.32, tangent_hint.z * 0.38))))
    p2 = anchor + out_xy * (out_reach * 0.94) + breeze_vec * 0.38 - Vector((0.0, 0.0, hang_len * 0.46))
    p3 = anchor + out_xy * (out_reach * 1.08) + breeze_vec - Vector((0.0, 0.0, hang_len))
    pts = eval_cubic_bezier(p0, p1, p2, p3, 6)
    rads = [r_top * ((1.0 - i / 5.0) ** 0.72) + r_tip * (i / 5.0) for i in range(6)]
    add_tapered_tube(
        bm,
        uv_layer,
        tag_layer,
        pts,
        rads,
        sides=5,
        tag_value=0,
        cap_top=True,
        world_texel_density_pxm=250.0,
        texture_size_px=1024,
    )


def build_willow_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    trunk_base_r: float,
    lean_waterward: float,
    num_primary_boughs: int,
    seed: int,
    max_tris: int = 20000,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Graceful leaning curved riverside willow trunk (visible beneath airy curtains; NOT a squat bowling pin!)
    trunk_h = height_m * 0.44
    trunk_pts: List[Vector] = []
    trunk_rads: List[float] = []
    n_seg = 10
    lean_dir_x = lean_waterward
    lean_dir_y = rng.uniform(-0.36, 0.36)
    for i in range(n_seg):
        t = i / float(n_seg - 1)
        z = t * trunk_h
        # Graceful sweeping S-bend characteristic of Jiangnan riverside willows
        curve_x = lean_dir_x * (t ** 1.15) + math.sin(t * math.pi) * 0.40
        curve_y = lean_dir_y * (t ** 1.10) + math.sin(t * math.pi * 1.1) * 0.20
        flare = 1.62 if i == 0 else (1.26 if i == 1 else (1.07 if i == 2 else 1.0))
        rad = max(0.18, trunk_base_r * ((1.0 - 0.42 * t) ** 0.88) * flare)
        trunk_pts.append(Vector((curve_x, curve_y, z)))
        trunk_rads.append(rad)

    add_tapered_tube(
        bm,
        uv_layer,
        tag_layer,
        trunk_pts,
        trunk_rads,
        sides=10,
        tag_value=0,
        cap_top=True,
        world_texel_density_pxm=250.0,
        texture_size_px=1024,
    )

    wood_z_cap = height_m * 0.85
    wood_r_cap = max_radius_m * 0.86
    trunk_top = trunk_pts[-1].copy()
    base_z_floor = 1.20 if height_m > 11.0 else 0.95
    breeze_vec = Vector((0.40, 0.16, 0.0))

    # Open trunk-reveal window facing waterward-front (+X / -Y) so dark curved trunk & boughs read clearly!
    window_az = math.atan2(-0.35, 1.0)

    curtain_anchors: List[Tuple[Vector, Vector, float, bool, float]] = []
    veil_anchors: List[Tuple[Vector, Vector, float]] = []

    # 2. Substantial sweeping primary boughs + wide overarching secondary limbs + rich drooping bare-Winter twigs (Slot 0)
    for bi in range(num_primary_boughs):
        az_base = (bi * 2.0 * math.pi / float(num_primary_boughs)) + rng.uniform(-0.18, 0.18)
        water_bias = 1.0 + (0.28 * math.cos(az_base) if lean_waterward > 1.0 else 0.14 * math.cos(az_base))
        out_xy = Vector((math.cos(az_base), math.sin(az_base), 0.0))
        side_xy = Vector((-out_xy.y, out_xy.x, 0.0))

        attach_idx = max(5, min(n_seg - 1, int((0.66 + 0.34 * (bi % 3) / 2.0) * (n_seg - 1))))
        origin = trunk_pts[attach_idx].copy()

        # Broad, sweeping primary boughs giving massive Winter bare-branch volume (NEVER collapses to a stake!)
        b_reach = min(wood_r_cap * 0.88, max_radius_m * rng.uniform(0.60, 0.74) * water_bias)
        b_crest_z = min(wood_z_cap, height_m * rng.uniform(0.74, 0.84))
        b_tip_z = height_m * rng.uniform(0.50, 0.64)
        crook = rng.uniform(-0.34, 0.34)

        bp0 = origin
        bp1 = origin + out_xy * (b_reach * 0.26) + Vector((0.0, 0.0, (b_crest_z - origin.z) * 0.86))
        bp2 = origin + out_xy * (b_reach * 0.72) + side_xy * crook + Vector((0.0, 0.0, (b_crest_z - origin.z) * 1.08))
        bp3 = origin + out_xy * b_reach + side_xy * (crook * 0.65) + Vector((0.0, 0.0, b_tip_z - origin.z))
        b_pts = []
        for pt in eval_cubic_bezier(bp0, bp1, bp2, bp3, 8):
            r_xy = math.hypot(pt.x, pt.y)
            if r_xy > wood_r_cap * 0.90:
                sc = (wood_r_cap * 0.90) / r_xy
                pt.x *= sc
                pt.y *= sc
            pt.z = min(wood_z_cap, pt.z)
            b_pts.append(pt)

        # Robust primary bough radii (0.17..0.28 m -> 0.075 m) preserve unmistakable weeping crown across UE5 LOD1-LOD3!
        b_r0 = max(0.15, trunk_rads[attach_idx] * 0.68)
        b_r_end = max(0.068, b_r0 * 0.38)
        b_rads = [b_r0 * ((1.0 - s / 7.0) ** 0.85) + b_r_end * (s / 7.0) for s in range(8)]
        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            b_pts,
            b_rads,
            sides=7,
            tag_value=0,
            cap_top=True,
            world_texel_density_pxm=250.0,
            texture_size_px=1024,
        )

        # Open window check: lift lower curtain hem slightly on trunk-reveal side so graceful arched wood shows!
        d_win = abs(math.atan2(math.sin(az_base - window_az), math.cos(az_base - window_az)))
        win_hem_lift = 1.65 if d_win < 0.72 else 0.0

        veil_anchors.append((b_pts[4] + Vector((0.0, 0.0, 0.52)), out_xy, rng.uniform(2.5, 3.3)))
        curtain_anchors.append((b_pts[5] + Vector((0.0, 0.0, 0.34)), out_xy, rng.uniform(3.8, 5.4), False, win_hem_lift))
        curtain_anchors.append((b_pts[-1] + Vector((0.0, 0.0, 0.25)), out_xy, rng.uniform(4.4, 6.2), True, win_hem_lift * 0.6))

        # 3 prominent cascading bare-Winter weeping twigs off primary bough arch & tip (robust LOD radii!)
        for p_j in (3, 5, 7):
            p_tang = (b_pts[min(7, p_j + 1)] - b_pts[max(0, p_j - 1)]).normalized()
            hang_l = min(b_pts[p_j].z - base_z_floor - 0.35, rng.uniform(3.4, 5.4))
            if hang_l > 1.6:
                add_weeping_twig_branch(
                    bm,
                    uv_layer,
                    tag_layer,
                    anchor=b_pts[p_j],
                    out_dir=out_xy,
                    tangent_hint=p_tang,
                    hang_len=hang_l,
                    out_reach=rng.uniform(0.55, 1.05),
                    breeze_vec=breeze_vec * rng.uniform(0.6, 1.25),
                    r_top=max(0.048, b_rads[p_j] * 0.62),
                    r_tip=0.026,
                )

        # 2 broad arching secondary limbs per primary bough (C1 Bezier, substantial Winter silhouette!)
        for j_idx, side_s in ((3, -1.0), (5, 1.0)):
            s_orig = b_pts[j_idx].copy()
            s_tang = (b_pts[min(7, j_idx + 1)] - b_pts[max(0, j_idx - 1)]).normalized()
            s_az = az_base + side_s * rng.uniform(0.40, 0.72)
            s_dir = Vector((math.cos(s_az), math.sin(s_az), 0.0))
            s_reach = min(max_radius_m * 0.42, b_reach * rng.uniform(0.48, 0.64))

            sp0 = s_orig
            sp1 = s_orig + (s_tang * 0.42 + s_dir * 0.58).normalized() * (s_reach * 0.44) + Vector((0.0, 0.0, rng.uniform(0.40, 0.75)))
            sp2 = s_orig + s_dir * (s_reach * 0.78) + Vector((0.0, 0.0, rng.uniform(0.05, 0.34)))
            sp3 = s_orig + s_dir * s_reach - Vector((0.0, 0.0, rng.uniform(0.55, 1.15)))
            s_pts = []
            for pt in eval_cubic_bezier(sp0, sp1, sp2, sp3, 6):
                r_xy = math.hypot(pt.x, pt.y)
                if r_xy > wood_r_cap * 0.97:
                    sc = (wood_r_cap * 0.97) / r_xy
                    pt.x *= sc
                    pt.y *= sc
                pt.z = min(wood_z_cap - 0.12, pt.z)
                s_pts.append(pt)

            s_r0 = max(0.078, b_rads[j_idx] * 0.72)
            s_r_end = max(0.044, s_r0 * 0.52)
            s_rads = [s_r0 * (1.0 - k / 5.0) + s_r_end * (k / 5.0) for k in range(6)]
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                s_pts,
                s_rads,
                sides=6,
                tag_value=0,
                cap_top=True,
                world_texel_density_pxm=250.0,
                texture_size_px=1024,
            )

            d_win_s = abs(math.atan2(math.sin(s_az - window_az), math.cos(s_az - window_az)))
            s_win_lift = 1.45 if d_win_s < 0.65 else 0.0

            veil_anchors.append((s_pts[2] + Vector((0.0, 0.0, 0.48)), s_dir, rng.uniform(2.1, 2.8)))
            curtain_anchors.append((s_pts[-1] + Vector((0.0, 0.0, 0.22)), s_dir, rng.uniform(3.8, 5.8), True, s_win_lift))

            # 2 robust drooping bare-Winter weeping twig branches per secondary limb
            for tw_j in (3, 5):
                tw_tang = (s_pts[min(5, tw_j + 1)] - s_pts[max(0, tw_j - 1)]).normalized()
                hang_l = min(s_pts[tw_j].z - base_z_floor - 0.30, rng.uniform(2.9, 4.9))
                if hang_l > 1.5:
                    add_weeping_twig_branch(
                        bm,
                        uv_layer,
                        tag_layer,
                        anchor=s_pts[tw_j],
                        out_dir=s_dir,
                        tangent_hint=tw_tang,
                        hang_len=hang_l,
                        out_reach=rng.uniform(0.45, 0.88),
                        breeze_vec=breeze_vec * rng.uniform(0.55, 1.20),
                        r_top=max(0.044, s_rads[tw_j] * 0.72),
                        r_tip=0.025,
                    )

    # 3. Four sweeping upper crown fountain boughs (rich arching Winter dome volume, NEVER bare pegs!)
    for ui in range(4):
        u_az = ui * (2.0 * math.pi / 4.0) + 0.42 + rng.uniform(-0.22, 0.22)
        u_dir = Vector((math.cos(u_az), math.sin(u_az), 0.0))
        u_reach = max_radius_m * rng.uniform(0.44, 0.56)
        up0 = trunk_top.copy()
        up1 = trunk_top + u_dir * (u_reach * 0.25) + Vector((0.0, 0.0, height_m * 0.36))
        up2 = trunk_top + u_dir * (u_reach * 0.72) + Vector((0.0, 0.0, height_m * 0.45))
        up3 = trunk_top + u_dir * u_reach + Vector((0.0, 0.0, height_m * 0.22))
        u_pts = [Vector((p.x, p.y, min(wood_z_cap, p.z))) for p in eval_cubic_bezier(up0, up1, up2, up3, 6)]
        u_rads = [max(0.13, trunk_rads[-1] * 0.58), 0.11, 0.088, 0.068, 0.052, 0.040]
        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            u_pts,
            u_rads,
            sides=6,
            tag_value=0,
            cap_top=True,
            world_texel_density_pxm=250.0,
            texture_size_px=1024,
        )

        # Pair of cascading upper-crown bare-Winter weeping twigs
        for ut_i in (3, 5):
            add_weeping_twig_branch(
                bm,
                uv_layer,
                tag_layer,
                anchor=u_pts[ut_i],
                out_dir=u_dir,
                tangent_hint=Vector((u_dir.x, u_dir.y, -0.35)),
                hang_len=min(u_pts[ut_i].z - base_z_floor - 0.55, rng.uniform(3.2, 4.8)),
                out_reach=0.55,
                breeze_vec=breeze_vec * 0.85,
                r_top=0.044,
                r_tip=0.025,
            )
        veil_anchors.append((u_pts[3] + Vector((0.0, 0.0, 0.82)), u_dir, rng.uniform(2.6, 3.4)))
        curtain_anchors.append((u_pts[-1] + Vector((0.0, 0.0, 0.62)), u_dir, rng.uniform(4.2, 5.8), False, 0.6))

    # 4. Airy, asymmetrically layered upper crown veils (revealing dappled light & arched wood, NOT a solid haystack!)
    strip_counter = 0
    for v_idx, (v_pos, v_dir, v_len) in enumerate(veil_anchors):
        # Single staggered airy veil per bough shoulder (halving solid mop density!)
        v_az = math.atan2(v_dir.y, v_dir.x) + rng.uniform(-0.28, 0.28)
        vd = Vector((math.cos(v_az), math.sin(v_az), 0.0))
        u_rng = WILLOW_STRIP_US[strip_counter % len(WILLOW_STRIP_US)]
        strip_counter += 1
        add_willow_crown_veil(
            bm,
            uv_layer,
            tag_layer,
            anchor=v_pos + Vector((0.0, 0.0, rng.uniform(0.05, 0.35))),
            out_dir=vd,
            width=rng.uniform(0.88, 1.24),
            length=v_len * rng.uniform(0.86, 1.10),
            u_range=u_rng,
        )

    # Airy asymmetric fountain-summit veils (9 varied sprays instead of 14 heavy helmet caps)
    summit = Vector((trunk_top.x + lean_dir_x * 0.24, trunk_top.y + lean_dir_y * 0.24, height_m * 0.90))
    for k in range(9):
        k_az = k * (2.0 * math.pi / 9.0) + rng.uniform(-0.22, 0.22)
        k_dir = Vector((math.cos(k_az), math.sin(k_az), 0.0))
        add_willow_crown_veil(
            bm,
            uv_layer,
            tag_layer,
            anchor=summit + Vector((math.cos(k_az) * 0.45, math.sin(k_az) * 0.45, rng.uniform(-0.38, 0.24))),
            out_dir=k_dir,
            width=rng.uniform(0.95, 1.35),
            length=rng.uniform(2.9, 4.1),
            u_range=WILLOW_STRIP_US[k % len(WILLOW_STRIP_US)],
        )

    # 5. Layered, asymmetric cascading weeping leaf curtains with varied lengths & open trunk/bough windows!
    for c_idx, (c_pos, c_dir, c_len, is_outer, win_lift) in enumerate(curtain_anchors):
        # Asymmetric cluster rhythm: outer tips get paired angled curtains, inner boughs get single airy drapes
        n_pair = 2 if (is_outer and c_idx % 3 != 0) else 1
        for pi in range(n_pair):
            ang_off = (pi - 0.5 * (n_pair - 1)) * 0.62 + rng.uniform(-0.22, 0.22)
            base_az = math.atan2(c_dir.y, c_dir.x) + ang_off
            p_dir = Vector((math.cos(base_az), math.sin(base_az), 0.0))
            p_anchor = c_pos + p_dir * rng.uniform(0.08, 0.48) + Vector((0.0, 0.0, rng.uniform(-0.05, 0.42)))
            r_xy = math.hypot(p_anchor.x, p_anchor.y)
            if r_xy > max_radius_m * 0.88:
                sc = (max_radius_m * 0.88) / r_xy
                p_anchor.x *= sc
                p_anchor.y *= sc

            # Dramatically varied hem heights (staggered 1.0 m .. 4.2 m!) -> poetic layered willow waterfall!
            hem_floor = base_z_floor + win_lift + rng.uniform(0.0, 2.20)
            if lean_waterward > 1.0 and p_dir.x > 0.35 and win_lift < 0.5:
                hem_floor = max(0.80, hem_floor - 0.45)

            w_strip = rng.uniform(0.86, 1.24) * (1.05 if is_outer else 0.90)
            l_strip = c_len * rng.uniform(0.74, 1.18)
            u_rng = WILLOW_STRIP_US[(c_idx + pi) % len(WILLOW_STRIP_US)]

            add_willow_curtain_strip(
                bm,
                uv_layer,
                tag_layer,
                anchor=p_anchor,
                out_dir=p_dir,
                width=w_strip,
                length=l_strip,
                outward_bow=rng.uniform(0.30, 0.64),
                sway_drift=breeze_vec * rng.uniform(0.55, 1.25),
                u_range=u_rng,
                yaw_twist=rng.uniform(-0.42, 0.42),
                subdiv_v=4,
                z_floor=hem_floor,
                cup_depth=0.13,
            )

            # Selective crossed companion curtain on outer drapes only (preserves airy interior sightlines!)
            if is_outer and pi == 0 and (c_idx % 2 == 0):
                u_rng2 = WILLOW_STRIP_US[(c_idx + 2) % len(WILLOW_STRIP_US)]
                add_willow_curtain_strip(
                    bm,
                    uv_layer,
                    tag_layer,
                    anchor=p_anchor + Vector((0.0, 0.0, -0.22)),
                    out_dir=p_dir,
                    width=w_strip * 0.84,
                    length=l_strip * 0.86,
                    outward_bow=rng.uniform(0.22, 0.46),
                    sway_drift=breeze_vec * rng.uniform(0.50, 1.10),
                    u_range=u_rng2,
                    yaw_twist=(0.98 if c_idx % 4 == 0 else -0.98),
                    subdiv_v=3,
                    z_floor=hem_floor + 0.35,
                    cup_depth=0.11,
                )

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
            t_drape = max(0.0, min(1.0, (0.986 - uv[1]) / 0.972))
            r_sway = 0.14 + 0.86 * (t_drape ** 1.25)
            ao = 0.38 + 0.62 * h_frac
            return (r_sway, phase, 1.0, ao)
        r_sway = (h_frac ** 1.5) * 0.36
        ao = 0.20 + 0.80 * h_frac
        return (r_sway, phase, 0.0, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        "MI_Bark_Willow_Wrap",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=willow_leaf_normal,
        material_slots=["MI_Bark_Willow_Wrap", "MI_Foliage_Willow_Clamp"],
        tag_to_slot={0: 0, 1: 1},
    )
    tri_count = len(obj.data.polygons)
    slot0_tris = sum(1 for p in obj.data.polygons if p.material_index == 0)
    td_pxm, aniso = compute_wrap_uv_metrics(obj.data, slot_index=0, texture_size_px=1024)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(
        f"[ART-016] {name}: {tri_count} tris (2-slot: bark={slot0_tris}, leaves={tri_count - slot0_tris}, "
        f"bark_td={td_pxm:.1f} px/m, aniso={aniso:.2f}, H={height_m}m, maxR={final_r:.2f}m <= {max_radius_m:.2f}m)"
    )
    assert tri_count <= max_tris, f"{name} exceeded {max_tris} tris: {tri_count}"
    assert 128.0 <= td_pxm <= 512.0, f"{name} Slot 0 bark texel density {td_pxm:.1f} outside [128, 512]"
    assert aniso <= 2.2, f"{name} Slot 0 bark UV anisotropy {aniso:.2f} > 2.2"

    create_capsule_collision(f"UCP_{name}_01", radius_m=trunk_base_r * 1.15, height_m=trunk_h * 0.95)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-016 2-slot weeping willow tree FBXs (v0.1.4 REM1).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260116)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_willow_variant(
        "SM_Tree_Willow_01",
        out_dir / "SM_Tree_Willow_01.fbx",
        height_m=12.5,
        max_radius_m=7.2,
        trunk_base_r=0.52,
        lean_waterward=0.95,
        num_primary_boughs=8,
        seed=args.seed + 1,
        max_tris=20000,
    )
    build_willow_variant(
        "SM_Tree_Willow_02",
        out_dir / "SM_Tree_Willow_02.fbx",
        height_m=10.0,
        max_radius_m=6.4,
        trunk_base_r=0.44,
        lean_waterward=1.65,
        num_primary_boughs=7,
        seed=args.seed + 2,
        max_tris=18000,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
