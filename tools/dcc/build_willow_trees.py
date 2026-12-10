#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-016 Riverside Weeping Willow Trees (v0.1.1 Pass 1 Remediation).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, ArtSource/ART_README.md §3.1):
  - SM_Tree_Willow_01.fbx: <= 10,500 tris, H 12.5 m, R <= 7.2 m, UCP_SM_Tree_Willow_01_01
      Iconic wide riverside weeping willow with gracefully arched dark-furrowed boughs,
      curved drooping weeping Winter twigs (B=0), and soft cascading leaf curtains (B=1).
  - SM_Tree_Willow_02.fbx: <= 10,500 tris, H 10.0 m, R <= 6.4 m, UCP_SM_Tree_Willow_02_01
      Leaning poolside weeping willow with asymmetric waterward drape.

Pass 1 Visual Remediation (P0-04 / VR-P0-02 / VR-P1-01):
  - Eliminates angular 2-segment "spider-claw" forks, straight upward crown-piercing spikes, and
    vanishing 4 mm wire tendrils!
  - Uses smooth C1 cubic Bezier fountain curves for EVERY primary bough, secondary arch, central
    fountain bough, and cascading weeping Winter twig branch (WindWeights.B = 0):
      * Every upper bough crest stays strictly >= 1.2-1.8 m BELOW the leaf crown summit so ZERO
        sticks EVER poke through the top of the crown in Summer!
      * Drooping bare Winter twig branches taper gracefully from 3.4-4.2 cm -> 1.7-2.2 cm radius
        along smooth 6-segment waterfall arcs so Winter bare willows read as poetic cascading
        fountain silhouettes across all UE5 LODs!
  - Upgrades hanging leaf curtains (WindWeights.B = 1) to soft cupped 3-column curved ribbons
    with organically staggered bottom hem heights and lush enveloping upper crown veils.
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
    create_capsule_collision,
    export_ue5_fbx,
    finalize_render_mesh,
    normalize_foliage_bounds,
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Leaf_Willow_D.png 4 vertical strips (top-anchored at V_blender=0.99)
WILLOW_STRIP_US: List[Tuple[float, float]] = [
    (0.015, 0.235),
    (0.265, 0.485),
    (0.515, 0.735),
    (0.765, 0.985),
]
WILLOW_STRIP_V = (0.014, 0.986)


def _eval_cubic_bezier(p0: Vector, p1: Vector, p2: Vector, p3: Vector, n_pts: int) -> List[Vector]:
    pts: List[Vector] = []
    for i in range(n_pts):
        t = i / float(max(1, n_pts - 1))
        u = 1.0 - t
        pts.append(
            p0 * (u * u * u)
            + p1 * (3.0 * u * u * t)
            + p2 * (3.0 * u * t * t)
            + p3 * (t * t * t)
        )
    return pts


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
    z_floor: float = 1.10,
    cup_depth: float = 0.14,
) -> None:
    """Add a soft 3-column cupped cascading hanging willow leaf curtain strip (V_blender=0.986 top -> 0.014 tip)."""
    out_xy = Vector((out_dir.x, out_dir.y, 0.0))
    if out_xy.length < 1e-5:
        out_xy = Vector((1.0, 0.0, 0.0))
    out_xy.normalize()
    base_right = Vector((-out_xy.y, out_xy.x, 0.0)).normalized()

    eff_len = max(1.45, min(length, anchor.z - z_floor))
    u0, u1 = u_range
    u_mid = 0.5 * (u0 + u1)
    v0, v1 = v_range

    rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for iv in range(subdiv_v + 1):
        td = iv / float(subdiv_v)
        # Smooth waterfall drape: curves softly outward at shoulder then falls with delicate breeze wave
        out_arc = outward_bow * (1.0 - (1.0 - td) ** 2.0) + 0.12 * math.sin(td * math.pi)
        z_drop = eff_len * (td ** 1.06)
        p_mid = anchor + out_xy * out_arc + sway_drift * (td ** 1.55) - Vector((0.0, 0.0, z_drop))

        tw = yaw_twist * td
        r_vec = (base_right * math.cos(tw) + out_xy * math.sin(tw)).normalized()
        n_out = (out_xy * math.cos(tw) - base_right * math.sin(tw)).normalized()

        # Soft willow plume width taper (full in upper-mid cascade, delicate feather tips)
        w_row = width * (0.84 + 0.22 * math.sin(td * math.pi * 0.82))
        cup = cup_depth * width * (0.45 + 0.55 * math.sin(td * math.pi))
        vl = bm.verts.new(p_mid - r_vec * (0.5 * w_row) - n_out * cup)
        vc = bm.verts.new(p_mid + n_out * (cup * 0.35))
        vr = bm.verts.new(p_mid + r_vec * (0.5 * w_row) - n_out * cup)
        rows.append((vl, vc, vr))

    for iv in range(subdiv_v):
        td0 = iv / float(subdiv_v)
        td1 = (iv + 1) / float(subdiv_v)
        vv0 = v1 - (v1 - v0) * td0
        vv1 = v1 - (v1 - v0) * td1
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
    """Add a softly arched weeping upper-crown veil enveloping upper bough tips cleanly."""
    out_xy = Vector((out_dir.x, out_dir.y, 0.0))
    if out_xy.length < 1e-5:
        out_xy = Vector((1.0, 0.0, 0.0))
    out_xy.normalize()
    right = Vector((out_xy.y, -out_xy.x, 0.0)).normalized()

    u0, u1 = u_range
    v_top = 0.98
    v_bot = 0.24
    subdiv_v = 3

    rows: List[Tuple[bmesh.types.BMVert, bmesh.types.BMVert, bmesh.types.BMVert]] = []
    for iv in range(subdiv_v + 1):
        td = iv / float(subdiv_v)
        horiz = length * td
        z_curve = 0.36 * math.sin(td * math.pi * 0.72) - (td ** 1.72) * (length * 0.68)
        p_mid = anchor + out_xy * horiz + Vector((0.0, 0.0, z_curve))
        w_row = width * (0.76 + 0.34 * math.sin(td * math.pi * 0.85))
        cup = -0.12 * width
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
    """Add a smooth 6-segment C1 Bezier drooping bare-Winter willow twig branch (WindWeights.B = 0)."""
    out_xy = Vector((out_dir.x, out_dir.y, 0.0))
    if out_xy.length < 1e-5:
        out_xy = Vector((1.0, 0.0, 0.0))
    out_xy.normalize()

    # Smooth fountain-overhang Bezier: arches gently outward along bough tangent, then cascades gracefully downward
    p0 = anchor.copy()
    p1 = anchor + out_xy * (out_reach * 0.55) + Vector((0.0, 0.0, max(-0.08, min(0.28, tangent_hint.z * 0.35))))
    p2 = anchor + out_xy * (out_reach * 0.92) + breeze_vec * 0.35 - Vector((0.0, 0.0, hang_len * 0.48))
    p3 = anchor + out_xy * (out_reach * 1.05) + breeze_vec - Vector((0.0, 0.0, hang_len))
    pts = _eval_cubic_bezier(p0, p1, p2, p3, 6)
    rads = [r_top * ((1.0 - i / 5.0) ** 0.78) + r_tip * (i / 5.0) for i in range(6)]
    add_tapered_tube(bm, uv_layer, tag_layer, pts, rads, sides=4, tag_value=0, cap_top=True)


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

    # 1. Gracefully curved leaning riverside willow trunk with strong buttress root flare
    trunk_h = height_m * 0.38
    trunk_pts: List[Vector] = []
    trunk_rads: List[float] = []
    n_seg = 10
    lean_dir_x = lean_waterward
    lean_dir_y = rng.uniform(-0.32, 0.32)
    for i in range(n_seg):
        t = i / float(n_seg - 1)
        z = t * trunk_h
        curve_x = lean_dir_x * (t ** 1.18) + math.sin(t * math.pi) * 0.28
        curve_y = lean_dir_y * (t ** 1.12) + math.cos(t * math.pi * 0.75) * 0.14 * t
        flare = 1.66 if i == 0 else (1.28 if i == 1 else (1.08 if i == 2 else 1.0))
        rad = max(0.18, trunk_base_r * ((1.0 - 0.48 * t) ** 0.92) * flare)
        trunk_pts.append(Vector((curve_x, curve_y, z)))
        trunk_rads.append(rad)

    add_tapered_tube(bm, uv_layer, tag_layer, trunk_pts, trunk_rads, sides=8, tag_value=0, cap_top=True)

    # Strict vertical ceiling for ALL wood boughs so ZERO sticks ever poke through the leaf crown top!
    wood_z_cap = height_m * 0.80
    wood_r_cap = max_radius_m * 0.80
    trunk_top = trunk_pts[-1].copy()
    base_z_floor = 1.25 if height_m > 11.0 else 0.95
    breeze_vec = Vector((0.36, 0.14, 0.0))

    # Collect curtain & veil anchors cleanly around/above the arched skeleton
    curtain_anchors: List[Tuple[Vector, Vector, float, bool]] = []
    veil_anchors: List[Tuple[Vector, Vector, float]] = []

    # 2. Smooth C1 Bezier fountain-arched primary boughs + curved weeping secondary limbs + drooping Winter twigs
    for bi in range(num_primary_boughs):
        az_base = (bi * 2.0 * math.pi / float(num_primary_boughs)) + rng.uniform(-0.18, 0.18)
        water_bias = 1.0 + (0.28 * math.cos(az_base) if lean_waterward > 1.0 else 0.12 * math.cos(az_base))
        out_xy = Vector((math.cos(az_base), math.sin(az_base), 0.0))
        side_xy = Vector((-out_xy.y, out_xy.x, 0.0))

        attach_idx = max(5, min(n_seg - 1, int((0.68 + 0.32 * (bi % 3) / 2.0) * (n_seg - 1))))
        origin = trunk_pts[attach_idx].copy()

        b_reach = min(wood_r_cap * 0.84, max_radius_m * rng.uniform(0.52, 0.66) * water_bias)
        b_crest_z = min(wood_z_cap, height_m * rng.uniform(0.68, 0.78))
        b_tip_z = height_m * rng.uniform(0.50, 0.62)
        crook = rng.uniform(-0.28, 0.28)

        # Smooth fountain-arch cubic Bezier (zero sharp elbows or upward spikes!)
        bp0 = origin
        bp1 = origin + out_xy * (b_reach * 0.28) + Vector((0.0, 0.0, (b_crest_z - origin.z) * 0.82))
        bp2 = origin + out_xy * (b_reach * 0.74) + side_xy * crook + Vector((0.0, 0.0, (b_crest_z - origin.z) * 1.06))
        bp3 = origin + out_xy * b_reach + side_xy * (crook * 0.6) + Vector((0.0, 0.0, b_tip_z - origin.z))
        # Clamp strictly below wood_z_cap and inside wood_r_cap
        b_pts = []
        for pt in _eval_cubic_bezier(bp0, bp1, bp2, bp3, 8):
            r_xy = math.hypot(pt.x, pt.y)
            if r_xy > wood_r_cap * 0.86:
                sc = (wood_r_cap * 0.86) / r_xy
                pt.x *= sc
                pt.y *= sc
            pt.z = min(wood_z_cap, pt.z)
            b_pts.append(pt)

        b_r0 = max(0.11, trunk_rads[attach_idx] * 0.60)
        b_r_end = max(0.052, b_r0 * 0.30)
        b_rads = [b_r0 * ((1.0 - s / 7.0) ** 0.90) + b_r_end * (s / 7.0) for s in range(8)]
        add_tapered_tube(bm, uv_layer, tag_layer, b_pts, b_rads, sides=6, tag_value=0, cap_top=True)

        # Anchor lush enveloping crown veils ABOVE bough crests so branches are completely draped in Summer!
        veil_anchors.append((b_pts[3] + Vector((0.0, 0.0, 0.75)), out_xy, rng.uniform(2.8, 3.6)))
        veil_anchors.append((b_pts[5] + Vector((0.0, 0.0, 0.65)), out_xy, rng.uniform(2.5, 3.3)))
        curtain_anchors.append((b_pts[5] + Vector((0.0, 0.0, 0.45)), out_xy, rng.uniform(4.4, 6.2), False))
        curtain_anchors.append((b_pts[-1] + Vector((0.0, 0.0, 0.35)), out_xy, rng.uniform(4.6, 6.6), True))

        # Cascading bare-Winter weeping twig off primary bough shoulder & tip (B=0)
        for p_j in (4, 6, 7):
            p_tang = (b_pts[min(7, p_j + 1)] - b_pts[max(0, p_j - 1)]).normalized()
            hang_l = min(b_pts[p_j].z - base_z_floor - 0.55, rng.uniform(3.0, 4.9))
            if hang_l > 1.5:
                add_weeping_twig_branch(
                    bm,
                    uv_layer,
                    tag_layer,
                    anchor=b_pts[p_j],
                    out_dir=out_xy,
                    tangent_hint=p_tang,
                    hang_len=hang_l,
                    out_reach=rng.uniform(0.45, 0.85),
                    breeze_vec=breeze_vec * rng.uniform(0.6, 1.2),
                    r_top=max(0.036, b_rads[p_j] * 0.55),
                    r_tip=0.019,
                )

        # 2 smooth curved arching secondary limbs per primary bough (C1 Bezier, ZERO angular spider-claws!)
        for sec_i, (j_idx, side_s) in enumerate(((3, -1.0), (5, 1.0))):
            s_orig = b_pts[j_idx].copy()
            s_tang = (b_pts[min(7, j_idx + 1)] - b_pts[max(0, j_idx - 1)]).normalized()
            s_az = az_base + side_s * rng.uniform(0.38, 0.68)
            s_dir = Vector((math.cos(s_az), math.sin(s_az), 0.0))
            s_reach = min(max_radius_m * 0.36, b_reach * rng.uniform(0.42, 0.58))

            sp0 = s_orig
            sp1 = s_orig + (s_tang * 0.45 + s_dir * 0.55).normalized() * (s_reach * 0.42) + Vector((0.0, 0.0, rng.uniform(0.35, 0.68)))
            sp2 = s_orig + s_dir * (s_reach * 0.78) + Vector((0.0, 0.0, rng.uniform(0.05, 0.32)))
            sp3 = s_orig + s_dir * s_reach - Vector((0.0, 0.0, rng.uniform(0.45, 0.95)))
            s_pts = []
            for pt in _eval_cubic_bezier(sp0, sp1, sp2, sp3, 6):
                r_xy = math.hypot(pt.x, pt.y)
                if r_xy > wood_r_cap * 0.96:
                    sc = (wood_r_cap * 0.96) / r_xy
                    pt.x *= sc
                    pt.y *= sc
                pt.z = min(wood_z_cap - 0.15, pt.z)
                s_pts.append(pt)

            s_r0 = max(0.052, b_rads[j_idx] * 0.68)
            s_r_end = max(0.032, s_r0 * 0.45)
            s_rads = [s_r0 * (1.0 - k / 5.0) + s_r_end * (k / 5.0) for k in range(6)]
            add_tapered_tube(bm, uv_layer, tag_layer, s_pts, s_rads, sides=5, tag_value=0, cap_top=True)

            veil_anchors.append((s_pts[2] + Vector((0.0, 0.0, 0.65)), s_dir, rng.uniform(2.3, 3.1)))
            curtain_anchors.append((s_pts[3] + Vector((0.0, 0.0, 0.40)), s_dir, rng.uniform(4.2, 6.0), False))
            curtain_anchors.append((s_pts[-1] + Vector((0.0, 0.0, 0.30)), s_dir, rng.uniform(4.4, 6.2), True))

            # 2 graceful drooping bare-Winter weeping twig branches per secondary limb
            for tw_j in (3, 5):
                tw_tang = (s_pts[min(5, tw_j + 1)] - s_pts[max(0, tw_j - 1)]).normalized()
                hang_l = min(s_pts[tw_j].z - base_z_floor - 0.40, rng.uniform(2.6, 4.6))
                if hang_l > 1.4:
                    add_weeping_twig_branch(
                        bm,
                        uv_layer,
                        tag_layer,
                        anchor=s_pts[tw_j],
                        out_dir=s_dir,
                        tangent_hint=tw_tang,
                        hang_len=hang_l,
                        out_reach=rng.uniform(0.36, 0.72),
                        breeze_vec=breeze_vec * rng.uniform(0.5, 1.15),
                        r_top=max(0.032, s_rads[tw_j] * 0.65),
                        r_tip=0.017,
                    )

    # 3. Soft fountain-arched central dome boughs (arch cleanly UP to 0.78*H then CURVE OVER & DOWNWARD!)
    #    ZERO upward spikes poking out of the crown!
    for ui in range(3):
        u_az = ui * (2.0 * math.pi / 3.0) + 0.55 + rng.uniform(-0.22, 0.22)
        u_dir = Vector((math.cos(u_az), math.sin(u_az), 0.0))
        u_reach = max_radius_m * rng.uniform(0.38, 0.48)
        up0 = trunk_top.copy()
        up1 = trunk_top + u_dir * (u_reach * 0.25) + Vector((0.0, 0.0, height_m * 0.34))
        up2 = trunk_top + u_dir * (u_reach * 0.72) + Vector((0.0, 0.0, height_m * 0.44))
        up3 = trunk_top + u_dir * u_reach + Vector((0.0, 0.0, height_m * 0.24))
        u_pts = [Vector((p.x, p.y, min(wood_z_cap, p.z))) for p in _eval_cubic_bezier(up0, up1, up2, up3, 6)]
        u_rads = [trunk_rads[-1] * 0.52, trunk_rads[-1] * 0.38, 0.072, 0.054, 0.042, 0.032]
        add_tapered_tube(bm, uv_layer, tag_layer, u_pts, u_rads, sides=5, tag_value=0, cap_top=True)

        # Graceful central weeping Winter twig cascading from arched fountain tip
        add_weeping_twig_branch(
            bm,
            uv_layer,
            tag_layer,
            anchor=u_pts[-1],
            out_dir=u_dir,
            tangent_hint=Vector((u_dir.x, u_dir.y, -0.4)),
            hang_len=min(u_pts[-1].z - base_z_floor - 0.6, rng.uniform(2.8, 4.2)),
            out_reach=0.45,
            breeze_vec=breeze_vec * 0.85,
            r_top=0.032,
            r_tip=0.017,
        )
        veil_anchors.append((u_pts[3] + Vector((0.0, 0.0, 1.05)), u_dir, rng.uniform(2.8, 3.6)))
        curtain_anchors.append((u_pts[-1] + Vector((0.0, 0.0, 0.85)), u_dir, rng.uniform(4.8, 6.4), False))

    # 4. Lush enveloping upper weeping crown veils (completely covering upper boughs — ZERO poking sticks!)
    strip_counter = 0
    for v_pos, v_dir, v_len in veil_anchors:
        for ang_jit in (-0.30, 0.30):
            v_az = math.atan2(v_dir.y, v_dir.x) + ang_jit + rng.uniform(-0.14, 0.14)
            vd = Vector((math.cos(v_az), math.sin(v_az), 0.0))
            u_rng = WILLOW_STRIP_US[strip_counter % len(WILLOW_STRIP_US)]
            strip_counter += 1
            add_willow_crown_veil(
                bm,
                uv_layer,
                tag_layer,
                anchor=v_pos + Vector((0.0, 0.0, rng.uniform(0.05, 0.35))),
                out_dir=vd,
                width=rng.uniform(0.95, 1.35),
                length=v_len * rng.uniform(0.88, 1.12),
                u_range=u_rng,
            )

    # Full soft fountain-summit dome veils + upper bridging cascade curtains (seamless unified dome, ZERO floating cap!)
    summit = Vector((trunk_top.x + lean_dir_x * 0.22, trunk_top.y + lean_dir_y * 0.22, height_m * 0.89))
    for k in range(14):
        k_az = k * (2.0 * math.pi / 14.0) + rng.uniform(-0.16, 0.16)
        k_dir = Vector((math.cos(k_az), math.sin(k_az), 0.0))
        add_willow_crown_veil(
            bm,
            uv_layer,
            tag_layer,
            anchor=summit + Vector((math.cos(k_az) * 0.42, math.sin(k_az) * 0.42, rng.uniform(-0.35, 0.22))),
            out_dir=k_dir,
            width=rng.uniform(1.05, 1.48),
            length=rng.uniform(3.2, 4.4),
            u_range=WILLOW_STRIP_US[k % len(WILLOW_STRIP_US)],
        )
        # Upper-shoulder cascade curtains draping seamlessly from summit down over the mid boughs
        if k % 2 == 0:
            add_willow_curtain_strip(
                bm,
                uv_layer,
                tag_layer,
                anchor=summit + k_dir * rng.uniform(1.2, 2.2) + Vector((0.0, 0.0, rng.uniform(-0.65, -0.15))),
                out_dir=k_dir,
                width=rng.uniform(1.05, 1.45),
                length=rng.uniform(4.8, 6.4),
                outward_bow=rng.uniform(0.42, 0.72),
                sway_drift=breeze_vec * 0.75,
                u_range=WILLOW_STRIP_US[(k + 1) % len(WILLOW_STRIP_US)],
                yaw_twist=rng.uniform(-0.35, 0.35),
                subdiv_v=4,
                z_floor=base_z_floor + 1.4,
                cup_depth=0.14,
            )

    # 5. Soft multi-tiered curved weeping leaf curtains (varied bottom hem, zero flat rectangular planks!)
    for c_idx, (c_pos, c_dir, c_len, is_outer) in enumerate(curtain_anchors):
        n_pair = 2 if is_outer else 1
        for pi in range(n_pair):
            ang_off = (pi - 0.5 * (n_pair - 1)) * 0.56 + rng.uniform(-0.18, 0.18)
            base_az = math.atan2(c_dir.y, c_dir.x) + ang_off
            p_dir = Vector((math.cos(base_az), math.sin(base_az), 0.0))
            p_anchor = c_pos + p_dir * rng.uniform(0.10, 0.52) + Vector((0.0, 0.0, rng.uniform(0.05, 0.45)))
            r_xy = math.hypot(p_anchor.x, p_anchor.y)
            if r_xy > max_radius_m * 0.86:
                sc = (max_radius_m * 0.86) / r_xy
                p_anchor.x *= sc
                p_anchor.y *= sc

            # Organic staggered curtain hem height (higher on inner tier, softly uneven on outer drape)
            hem_floor = base_z_floor + rng.uniform(0.0, 1.45) - (0.25 if (lean_waterward > 1.0 and p_dir.x > 0.3) else 0.0)
            hem_floor = max(0.75, hem_floor)

            w_strip = rng.uniform(0.98, 1.42) * (1.06 if is_outer else 0.94)
            l_strip = c_len * rng.uniform(0.86, 1.15)
            u_rng = WILLOW_STRIP_US[(c_idx + pi) % len(WILLOW_STRIP_US)]

            add_willow_curtain_strip(
                bm,
                uv_layer,
                tag_layer,
                anchor=p_anchor,
                out_dir=p_dir,
                width=w_strip,
                length=l_strip,
                outward_bow=rng.uniform(0.32, 0.66),
                sway_drift=breeze_vec * rng.uniform(0.55, 1.25),
                u_range=u_rng,
                yaw_twist=rng.uniform(-0.38, 0.38),
                subdiv_v=4,
                z_floor=hem_floor,
                cup_depth=0.14,
            )

            # Crossed companion curtain rotated ~62 deg so never edge-on from any angle
            if pi == 0:
                u_rng2 = WILLOW_STRIP_US[(c_idx + pi + 2) % len(WILLOW_STRIP_US)]
                add_willow_curtain_strip(
                    bm,
                    uv_layer,
                    tag_layer,
                    anchor=p_anchor + Vector((0.0, 0.0, -0.18)),
                    out_dir=p_dir,
                    width=w_strip * 0.90,
                    length=l_strip * 0.90,
                    outward_bow=rng.uniform(0.24, 0.50),
                    sway_drift=breeze_vec * rng.uniform(0.50, 1.15),
                    u_range=u_rng2,
                    yaw_twist=(1.05 if (c_idx + pi) % 2 == 0 else -1.05),
                    subdiv_v=3,
                    z_floor=hem_floor + 0.25,
                    cup_depth=0.12,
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
            t_drape = max(0.0, min(1.0, (0.986 - uv[1]) / 0.972))
            r_sway = 0.14 + 0.86 * (t_drape ** 1.25)
            ao = 0.38 + 0.62 * h_frac
            return (r_sway, phase, 1.0, ao)
        r_sway = (h_frac ** 1.5) * 0.36
        ao = 0.18 + 0.82 * h_frac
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

    create_capsule_collision(f"UCP_{name}_01", radius_m=trunk_base_r * 1.15, height_m=trunk_h * 0.95)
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
        lean_waterward=0.75,
        num_primary_boughs=7,
        seed=args.seed + 1,
    )
    build_willow_variant(
        "SM_Tree_Willow_02",
        out_dir / "SM_Tree_Willow_02.fbx",
        height_m=10.0,
        max_radius_m=6.4,
        trunk_base_r=0.48,
        lean_waterward=1.55,
        num_primary_boughs=6,
        seed=args.seed + 2,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
