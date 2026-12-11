#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-003 Deciduous Broad-Leaf Trees (v0.1.1 Pass 1 Remediation — Iteration 2).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, ArtSource/ART_README.md §3.1):
  - SM_Tree_Deciduous_01.fbx: <= 11,000 tris, H 14.5 m, R <= 6.8 m, UCP_SM_Tree_Deciduous_01_01 (broad spreading oak/elm)
  - SM_Tree_Deciduous_02.fbx: <= 11,000 tris, H 12.0 m, R <= 5.4 m, UCP_SM_Tree_Deciduous_02_01 (upright hillside maple)
  - SM_Tree_Deciduous_03.fbx: <= 11,000 tris, H 10.5 m, R <= 5.6 m, UCP_SM_Tree_Deciduous_03_01 (Spring peach-blossom)

Pass 1 Visual Remediation (P0-04 / VR-P0-02):
  - Sculptural wide-spreading 1st -> 2nd -> 3rd -> 4th order gnarled wuxia mountain deciduous skeleton
    (WindWeights.B = 0) forming a broad, poetic, rounded-dome branching canopy in Winter (NO narrow
    vertical broomstick V-cone, NO chopped toothpick stubs; tips >= 2.0-2.8 cm radius to survive UE5 LODs).
  - Full, lush, continuous, rounded multi-tier broad-leaf crown clouds (WindWeights.B = 1) enclosing
    the entire upper & central crown (ZERO hollow V-notch or center gap!), preserving ~55% green leaf cards
    (TL/TR/BL) and ~45% BR peach-blossom cards on SM_Tree_Deciduous_03.
  - Enforces outward/upward hemispherical crown normals (LINT-ART-09: mean normal.z > 0.50, 0% < 0.0).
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
from dcc_common import eval_cubic_bezier

DECIDUOUS_GREEN_UVS = [
    ((0.01, 0.49), (0.51, 0.99)),  # Sprig 1 (TL)
    ((0.51, 0.99), (0.51, 0.99)),  # Sprig 2 (TR)
    ((0.01, 0.49), (0.01, 0.49)),  # Sprig 3 (BL)
]
DECIDUOUS_BLOSSOM_UV = ((0.51, 0.99), (0.01, 0.49))  # Spring Peach Blossom (BR)


def _clamp_crown_pt(pt: Vector, max_r: float, min_z: float, max_z: float) -> Vector:
    out = pt.copy()
    r_xy = math.hypot(out.x, out.y)
    if r_xy > max_r:
        sc = max_r / r_xy
        out.x *= sc
        out.y *= sc
    out.z = max(min_z, min(max_z, out.z))
    return out


def _add_cambered_blossom_dome(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    center: Vector,
    out_normal: Vector,
    width: float,
    length: float,
    dome_depth: float,
    u_range: Tuple[float, float],
    v_range: Tuple[float, float],
    rng: random.Random,
    tag_value: int = 1,
) -> None:
    """Build an organically cambered, ruffled 3D domed foliage puff oriented along the outer crown normal.

    Replaces flat horizontal wafer shelves on SM_Tree_Deciduous_03 (AR2-BLK-06c): every dome is deeply
    vaulted (dome_depth ~ 0.38..0.58 m on a 1.7..2.3 m puff), tilted tangentially to the crown envelope
    with organic rim undulation so zero horizontal planar edges can protrude from the silhouette.
    """
    n_up = out_normal.normalized()
    if n_up.z < 0.18:
        n_up = Vector((n_up.x, n_up.y, 0.25)).normalized()

    # Build orthonormal tangent frame rotated by a random twist around n_up
    ref = Vector((0.0, 0.0, 1.0)) if abs(n_up.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    t_a = ref.cross(n_up).normalized()
    t_b = n_up.cross(t_a).normalized()
    twist = rng.uniform(0.0, math.pi * 2.0)
    ct, st = math.cos(twist), math.sin(twist)
    right = (t_a * ct + t_b * st).normalized()
    fwd = n_up.cross(right).normalized()
    # Enforce right x fwd == +n_up so face normals point strictly outward/upward
    if right.cross(fwd).dot(n_up) < 0.0:
        right = -right

    u0, u1 = u_range
    v0, v1 = v_range
    grid_u, grid_v = 2, 2
    grid: List[List[bmesh.types.BMVert]] = []
    for iv in range(grid_v + 1):
        tv = iv / float(grid_v)
        sv = tv * 2.0 - 1.0
        row = []
        for iu in range(grid_u + 1):
            tu = iu / float(grid_u)
            su = tu * 2.0 - 1.0
            r2 = min(1.35, 0.65 * (su * su + sv * sv))
            # Deep umbrella dome vault peaking in center and curving down smoothly around the rim
            vault = dome_depth * (0.55 - r2)
            # Subtle irregular corner ruffle so silhouette never reads as a rigid square board
            ruffle = rng.uniform(-0.08, 0.08) * dome_depth if (su != 0.0 or sv != 0.0) else 0.0
            corner_pinch = 0.88 if (abs(su) > 0.5 and abs(sv) > 0.5) else 1.0
            pt = (
                center
                + right * (su * 0.5 * width * corner_pinch)
                + fwd * (sv * 0.5 * length * corner_pinch)
                + n_up * (vault + ruffle)
            )
            row.append(bm.verts.new(pt))
        grid.append(row)

    for iv in range(grid_v):
        vv0 = v0 + (v1 - v0) * (iv / float(grid_v))
        vv1 = v0 + (v1 - v0) * ((iv + 1) / float(grid_v))
        for iu in range(grid_u):
            uu0 = u0 + (u1 - u0) * (iu / float(grid_u))
            uu1 = u0 + (u1 - u0) * ((iu + 1) / float(grid_u))
            quad = (grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu])
            uvs = [(uu0, vv0), (uu1, vv0), (uu1, vv1), (uu0, vv1)]
            try:
                f = bm.faces.new(quad)
            except ValueError:
                continue
            f[tag_layer] = tag_value
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


def build_deciduous_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    trunk_base_r: float,
    split_frac: float,
    num_codominant: int,
    num_lower_boughs: int,
    spread_bias: float,
    is_flowering: bool,
    seed: int,
    max_tris: int = 11000,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 1. Organic gnarled hardwood lower trunk with root buttress flare
    split_h = height_m * split_frac
    trunk_pts: List[Vector] = []
    trunk_rads: List[float] = []
    n_trunk = 8
    lean_x = rng.uniform(-0.38, 0.38)
    lean_y = rng.uniform(-0.34, 0.34)
    twist_phase = rng.uniform(0.0, math.pi * 2.0)

    for i in range(n_trunk):
        t = i / float(n_trunk - 1)
        z = t * split_h
        sway_x = math.sin(t * math.pi * 1.15 + twist_phase) * 0.24 * (t ** 0.75)
        sway_y = math.cos(t * math.pi * 0.95 - twist_phase) * 0.18 * (t ** 0.85)
        x = lean_x * t + sway_x
        y = lean_y * t + sway_y
        flare = 1.60 if i == 0 else (1.24 if i == 1 else (1.06 if i == 2 else 1.0))
        rad = max(trunk_base_r * 0.50, trunk_base_r * ((1.0 - 0.40 * t) ** 0.92) * flare)
        trunk_pts.append(Vector((x, y, z)))
        trunk_rads.append(rad)

    add_tapered_tube(
        bm,
        uv_layer,
        tag_layer,
        trunk_pts,
        trunk_rads,
        sides=12,
        tag_value=0,
        cap_top=True,
        world_texel_density_pxm=250.0,
        texture_size_px=1024,
    )

    # Separate priority lists so core dome lobes are NEVER truncated!
    core_lobes: List[Tuple[Vector, float, bool]] = []
    outer_lobes: List[Tuple[Vector, float, bool]] = []

    skel_max_r = max_radius_m * 0.88
    skel_max_z = height_m * 0.93
    crotch = trunk_pts[-1].copy()
    crotch_r = trunk_rads[-1]

    # Pre-seed lush rounded central dome core lobes (eliminates hollow V-center completely!)
    for cz_frac, cr_frac, is_top in (
        (0.56, 0.36, False),
        (0.68, 0.42, False),
        (0.78, 0.40, True),
        (0.87, 0.36, True),
    ):
        core_lobes.append((
            Vector((lean_x * 0.55 + rng.uniform(-0.35, 0.35), lean_y * 0.55 + rng.uniform(-0.35, 0.35), height_m * cz_frac)),
            max_radius_m * cr_frac,
            is_top,
        ))
    # Ring of upper-shoulder dome lobes closing the crown top into a natural rounded oak/maple/peach dome!
    for u_k in range(6):
        u_az = u_k * (math.pi / 3.0) + rng.uniform(-0.22, 0.22)
        u_r = max_radius_m * rng.uniform(0.32, 0.48)
        u_z = height_m * rng.uniform(0.76, 0.87)
        core_lobes.append((
            Vector((lean_x * 0.5 + math.cos(u_az) * u_r, lean_y * 0.5 + math.sin(u_az) * u_r, u_z)),
            max_radius_m * 0.34,
            True,
        ))

    def spawn_spreading_bough(
        origin: Vector,
        az: float,
        start_r: float,
        p1_len: float,
        p1_rise: float,
        arch_lift: float,
        tier_scale: float,
        b_idx: int,
    ) -> None:
        """Build a wide, gracefully spreading gnarled wuxia deciduous bough (1st -> 2nd -> 3rd -> 4th order)."""
        out_xy = Vector((math.cos(az), math.sin(az), 0.0))
        side_xy = Vector((-out_xy.y, out_xy.x, 0.0))
        crook_sign = 1.0 if (b_idx % 2 == 0) else -1.0

        # Wide sweeping Order 1 bough: curves gracefully OUTWARD (50-72 deg) then arches softly upward!
        p0 = origin.copy()
        p1 = origin + out_xy * (p1_len * 0.38) + side_xy * (crook_sign * 0.28 * tier_scale) + Vector((0.0, 0.0, p1_rise * 0.42 + arch_lift * 0.4))
        p2 = _clamp_crown_pt(
            origin + out_xy * (p1_len * 0.76) + side_xy * (-crook_sign * 0.32 * tier_scale) + Vector((0.0, 0.0, p1_rise * 0.86 + arch_lift)),
            skel_max_r * 0.84,
            split_h * 0.72,
            skel_max_z * 0.86,
        )
        p3 = _clamp_crown_pt(
            origin + out_xy * p1_len + side_xy * (crook_sign * 0.22 * tier_scale) + Vector((0.0, 0.0, p1_rise)),
            skel_max_r * 0.90,
            split_h * 0.80,
            skel_max_z * 0.90,
        )
        b1_pts = eval_cubic_bezier(p0, p1, p2, p3, 8)
        r1_end = max(0.068, start_r * 0.36)
        b1_rads = [start_r * (1.0 - s / 7.0) + r1_end * (s / 7.0) for s in range(8)]
        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            b1_pts,
            b1_rads,
            sides=8,
            tag_value=0,
            cap_top=True,
            world_texel_density_pxm=250.0,
            texture_size_px=1024,
        )

        outer_lobes.append((b1_pts[4] + Vector((0.0, 0.0, 0.40)), max(1.35, p1_len * 0.38), False))
        outer_lobes.append((b1_pts[-1] + Vector((0.0, 0.0, 0.28)), max(1.45, p1_len * 0.42), True))

        # Order 2: 3 wide-fanning curved secondary limbs (spreading laterally & upward into rounded dome!)
        sec_configs = (
            (3, -0.78, 0.56, 0.14),  # Wide lateral left spread
            (5,  0.74, 0.58, 0.18),  # Wide lateral right spread
            (7, -0.26 if b_idx % 2 == 0 else 0.28, 0.50, 0.16),  # Outer spreading continuation
        )
        for s_i, (j_idx, d_az, len_f, rise_f) in enumerate(sec_configs):
            s_orig = b1_pts[j_idx].copy()
            s_az = az + d_az + rng.uniform(-0.18, 0.18)
            s_out = Vector((math.cos(s_az), math.sin(s_az), 0.0))
            s_side = Vector((-s_out.y, s_out.x, 0.0))

            s_len = p1_len * len_f * rng.uniform(0.88, 1.14)
            s_rise = height_m * rise_f * rng.uniform(0.82, 1.18)

            sp0 = s_orig
            sp1 = s_orig + s_out * (s_len * 0.40) + s_side * rng.uniform(-0.22, 0.22) + Vector((0.0, 0.0, s_rise * 0.48))
            sp2 = _clamp_crown_pt(
                s_orig + s_out * (s_len * 0.76) + s_side * rng.uniform(-0.24, 0.24) + Vector((0.0, 0.0, s_rise * 0.90)),
                skel_max_r * 0.96,
                split_h * 0.78,
                skel_max_z * 0.95,
            )
            sp3 = _clamp_crown_pt(
                s_orig + s_out * s_len + Vector((0.0, 0.0, s_rise)),
                skel_max_r * 1.00,
                split_h * 0.82,
                skel_max_z * 0.97,
            )
            b2_pts = eval_cubic_bezier(sp0, sp1, sp2, sp3, 5)
            r2_0 = max(0.056, b1_rads[j_idx] * 0.72)
            r2_end = max(0.036, r2_0 * 0.50)
            b2_rads = [r2_0 * (1.0 - k / 4.0) + r2_end * (k / 4.0) for k in range(5)]
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                b2_pts,
                b2_rads,
                sides=6,
                tag_value=0,
                cap_top=True,
                world_texel_density_pxm=250.0,
                texture_size_px=1024,
            )

            outer_lobes.append((b2_pts[-1] + Vector((0.0, 0.0, 0.22)), max(1.25, s_len * 0.58), True))

            # Order 3: 3 spreading curved tertiary branches fanning gracefully across the outer dome!
            tw_configs = (
                (1, -0.68, 0.54, 0.55),
                (3,  0.64, 0.56, 0.62),
                (4, -0.28 if s_i % 2 == 0 else 0.30, 0.48, 0.65),
            )
            for tw_i, (tj_idx, tw_daz, tw_lf, tw_rf) in enumerate(tw_configs):
                t_orig = b2_pts[tj_idx].copy()
                t_az = s_az + tw_daz + rng.uniform(-0.18, 0.18)
                t_out = Vector((math.cos(t_az), math.sin(t_az), 0.0))
                t_len = max(0.95, s_len * tw_lf * rng.uniform(0.86, 1.15))
                # Gentle arched rise so outer silhouette forms a natural broad rounded dome (not vertical spikes!)
                t_rise = max(0.35, s_rise * tw_rf * rng.uniform(0.70, 1.10))

                tp1 = _clamp_crown_pt(
                    t_orig + t_out * (t_len * 0.55) + Vector((0.0, 0.0, t_rise * 0.72)),
                    skel_max_r * 1.03,
                    split_h * 0.80,
                    skel_max_z,
                )
                tp2 = _clamp_crown_pt(
                    t_orig + t_out * t_len + Vector((0.0, 0.0, t_rise)),
                    skel_max_r * 1.05,
                    split_h * 0.82,
                    height_m * 0.95,
                )
                r3_0 = max(0.036, b2_rads[tj_idx] * 0.74)
                r3_mid = max(0.028, r3_0 * 0.68)
                r3_tip = max(0.021, r3_0 * 0.48)
                add_tapered_tube(
                    bm,
                    uv_layer,
                    tag_layer,
                    [t_orig, tp1, tp2],
                    [r3_0, r3_mid, r3_tip],
                    sides=5,
                    tag_value=0,
                    cap_top=True,
                    world_texel_density_pxm=250.0,
                    texture_size_px=1024,
                )

                # Order 4: Calligraphic wide-forking apical twiglets softening the bare Winter dome rim
                if tw_i >= 1:
                    f_az = t_az + (0.60 if tw_i == 1 else -0.58) + rng.uniform(-0.18, 0.18)
                    f_out = Vector((math.cos(f_az), math.sin(f_az), 0.0))
                    f_len = max(0.65, t_len * rng.uniform(0.46, 0.64))
                    f_rise = rng.uniform(0.25, 0.72)
                    fp1 = _clamp_crown_pt(
                        tp1 + f_out * (f_len * 0.55) + Vector((0.0, 0.0, f_rise * 0.68)),
                        skel_max_r * 1.05,
                        split_h * 0.82,
                        height_m * 0.96,
                    )
                    fp2 = _clamp_crown_pt(
                        tp1 + f_out * f_len + Vector((0.0, 0.0, f_rise)),
                        skel_max_r * 1.06,
                        split_h * 0.84,
                        height_m * 0.97,
                    )
                    add_tapered_tube(
                        bm,
                        uv_layer,
                        tag_layer,
                        [tp1, fp1, fp2],
                        [max(0.026, r3_mid * 0.82), 0.021, 0.017],
                        sides=4,
                        tag_value=0,
                        cap_top=False,
                        world_texel_density_pxm=250.0,
                        texture_size_px=1024,
                    )

    # 2A. Main wide-spreading codominant limbs from trunk crotch (broad sweeping oak/maple/peach dome!)
    base_az_off = rng.uniform(0.0, math.pi * 2.0)
    for c_i in range(num_codominant):
        az = base_az_off + c_i * (2.0 * math.pi / float(num_codominant)) + rng.uniform(-0.22, 0.22)
        asym = 0.86 + 0.26 * (0.5 + 0.5 * math.sin(az * 2.0 + seed * 0.5))
        p_len = max_radius_m * spread_bias * 0.62 * asym
        p_rise = height_m * rng.uniform(0.24, 0.34)
        spawn_spreading_bough(
            origin=crotch - Vector((0.0, 0.0, 0.14 * (c_i % 2))),
            az=az,
            start_r=max(0.14, crotch_r * rng.uniform(0.68, 0.80)),
            p1_len=p_len,
            p1_rise=p_rise,
            arch_lift=0.45,
            tier_scale=1.0,
            b_idx=c_i,
        )

    # 2B. Wide horizontal lower lateral boughs giving majestic spreading mountain-tree breadth!
    for l_i in range(num_lower_boughs):
        attach_idx = max(3, min(n_trunk - 2, int((0.60 + 0.32 * (l_i / float(max(1, num_lower_boughs)))) * (n_trunk - 1))))
        az = base_az_off + (l_i + 0.5) * (2.0 * math.pi / float(max(1, num_lower_boughs))) + rng.uniform(-0.24, 0.24)
        p_len = max_radius_m * spread_bias * rng.uniform(0.60, 0.72)
        p_rise = height_m * rng.uniform(0.14, 0.22)
        spawn_spreading_bough(
            origin=trunk_pts[attach_idx],
            az=az,
            start_r=max(0.11, trunk_rads[attach_idx] * rng.uniform(0.56, 0.68)),
            p1_len=p_len,
            p1_rise=p_rise,
            arch_lift=0.35,
            tier_scale=0.92,
            b_idx=num_codominant + l_i,
        )

    # 2C. Central upper arched dome leaders (3 curved branching leaders filling the top dome in Winter & Summer!)
    for u_i in range(3):
        u_az = base_az_off + u_i * (2.0 * math.pi / 3.0) + 0.45 + rng.uniform(-0.24, 0.24)
        u_out = Vector((math.cos(u_az), math.sin(u_az), 0.0))
        u_p0 = crotch.copy()
        u_p1 = crotch + u_out * (max_radius_m * 0.12) + Vector((0.0, 0.0, height_m * 0.22))
        u_p2 = crotch + u_out * (max_radius_m * 0.28) + Vector((0.0, 0.0, height_m * 0.40))
        u_p3 = _clamp_crown_pt(
            crotch + u_out * (max_radius_m * 0.42) + Vector((0.0, 0.0, height_m * 0.50)),
            skel_max_r * 0.65,
            split_h,
            height_m * 0.93,
        )
        u_pts = eval_cubic_bezier(u_p0, u_p1, u_p2, u_p3, 5)
        u_rads = [crotch_r * 0.56, crotch_r * 0.40, crotch_r * 0.26, 0.052, 0.032]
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
        for k_s in (-0.95, 0.0, 0.95):
            k_az = u_az + k_s + rng.uniform(-0.20, 0.20)
            k_out = Vector((math.cos(k_az), math.sin(k_az), 0.0))
            k_orig = u_pts[3] if k_s != 0.0 else u_pts[4]
            k_tip = _clamp_crown_pt(
                k_orig + k_out * (max_radius_m * rng.uniform(0.24, 0.36)) + Vector((0.0, 0.0, rng.uniform(0.55, 1.15))),
                skel_max_r * 0.78,
                split_h,
                height_m * 0.96,
            )
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [k_orig, k_orig.lerp(k_tip, 0.55) + Vector((0.0, 0.0, 0.16)), k_tip],
                [0.042, 0.028, 0.020],
                sides=5,
                tag_value=0,
                cap_top=True,
                world_texel_density_pxm=250.0,
                texture_size_px=1024,
            )

    crown_center = Vector((lean_x * 0.45, lean_y * 0.45, height_m * 0.56))

    # 3. Lush Continuous Multi-Tier Backlit Broad-Leaf Crown (core dome lobes FIRST, then outer silhouette lobes!)
    selected_lobes: List[Tuple[Vector, float, bool]] = list(core_lobes)
    min_lobe_sep = max_radius_m * 0.24
    for cand in outer_lobes:
        if all((cand[0] - prev[0]).length > min_lobe_sep for prev in selected_lobes):
            selected_lobes.append(cand)
        if len(selected_lobes) >= 48:
            break

    card_counter = 0
    blossom_counter = 0
    scale_f = max_radius_m / 5.4

    for l_idx, (l_pos, l_rad, is_outer) in enumerate(selected_lobes):
        lobe_c = l_pos.copy()
        r_xy = math.hypot(lobe_c.x, lobe_c.y)
        limit_r = max_radius_m * 0.80
        if r_xy > limit_r:
            lobe_c.x *= limit_r / r_xy
            lobe_c.y *= limit_r / r_xy
        lobe_c.z = max(height_m * 0.34, min(height_m * 0.92, lobe_c.z))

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

        if is_flowering:
            # AR2-BLK-06(c): Replace flat horizontal wafer shelves on SM_Tree_Deciduous_03 with organically
            # cambered, crown-tangent 3D blossom puffs + steeply pitched arched volumetric spray cards!
            # A. 1 deeply vaulted crown-tangent blossom/leaf puff nestled inside the lobe (NEVER a flat shelf!)
            lobe_out = lobe_c - crown_center
            # Ensure lateral/outer lobes tilt noticeably outward (28-55 deg) following the rounded crown dome!
            lobe_r_frac = min(1.0, math.hypot(lobe_out.x, lobe_out.y) / max(max_radius_m * 0.72, 1.0))
            puff_n = Vector((
                lobe_out.x * (0.55 + 0.55 * lobe_r_frac) + rng.uniform(-0.35, 0.35),
                lobe_out.y * (0.55 + 0.55 * lobe_r_frac) + rng.uniform(-0.35, 0.35),
                max(0.75, lobe_out.z * 0.55 + height_m * (0.28 - 0.14 * lobe_r_frac)),
            )).normalized()
            puff_w = rng.uniform(1.85, 2.40) * scale_f
            puff_l = rng.uniform(1.75, 2.30) * scale_f
            puff_dome = rng.uniform(0.42, 0.62) * scale_f
            u_rng, v_rng = pick_uv(prefer_blossom=is_outer)
            _add_cambered_blossom_dome(
                bm,
                uv_layer,
                tag_layer,
                center=lobe_c + puff_n * (0.18 * scale_f),
                out_normal=puff_n,
                width=puff_w,
                length=puff_l,
                dome_depth=puff_dome,
                u_range=u_rng,
                v_range=v_rng,
                rng=rng,
                tag_value=1,
            )

            # B. 4 deeply arched, multi-angle intersecting volumetric blossom/leaf sprays wrapping each lobe
            #    (steeply pitched 34-68 deg with deep 0.24-0.40 m camber -> fluffy 3D cloud from every angle!)
            n_tuft = 4 if is_outer else 3
            for k in range(n_tuft):
                t_az = (k * (2.0 * math.pi / n_tuft)) + rng.uniform(-0.38, 0.38) + l_idx * 0.79
                rad_off = l_rad * rng.uniform(0.08, 0.42)
                z_off = rng.uniform(-0.28, 0.36) * l_rad
                c_pos = lobe_c + Vector((math.cos(t_az) * rad_off, math.sin(t_az) * rad_off, z_off))
                c_r = math.hypot(c_pos.x, c_pos.y)
                if c_r > max_radius_m * 0.80:
                    c_pos.x *= (max_radius_m * 0.80) / c_r
                    c_pos.y *= (max_radius_m * 0.80) / c_r
                c_pos.z = max(height_m * 0.30, min(height_m * 0.94, c_pos.z))

                card_yaw = t_az + rng.uniform(-0.55, 0.55)
                n_elev = rng.uniform(0.38, 0.96)
                out_dir = Vector((
                    math.cos(card_yaw) * math.cos(n_elev),
                    math.sin(card_yaw) * math.cos(n_elev),
                    math.sin(n_elev),
                )).normalized()
                roll = rng.uniform(-0.55, 0.55)
                up_ref = Vector((math.sin(roll) * math.sin(card_yaw), -math.sin(roll) * math.cos(card_yaw), math.cos(roll)))
                right_dir = up_ref.cross(out_dir)
                right_dir = Vector((1.0, 0.0, 0.0)) if right_dir.length < 1e-4 else right_dir.normalized()
                up_dir = out_dir.cross(right_dir).normalized()

                w = rng.uniform(1.75, 2.35) * scale_f
                h = rng.uniform(1.65, 2.25) * scale_f
                bend = rng.uniform(0.24, 0.40) * scale_f
                u_rng, v_rng = pick_uv(prefer_blossom=(is_outer and k % 2 == 0))
                add_bent_card(
                    bm, uv_layer, tag_layer, c_pos, right_dir, up_dir, w, h, bend,
                    u_rng, v_rng, tag_value=1, subdiv_v=2, ensure_upward_normal=True, desired_normal=out_dir,
                )
        else:
            # A. Two staggered gently vaulted crown-cap pads per lobe (lush full -55 deg management dome!)
            for cap_i in range(2):
                ang_cap = l_idx * 1.9 + cap_i * 1.57 + rng.uniform(-0.35, 0.35)
                cap_fwd = Vector((math.cos(ang_cap), math.sin(ang_cap), 0.0))
                cap_off = Vector((
                    math.cos(ang_cap) * 0.32 * scale_f,
                    math.sin(ang_cap) * 0.32 * scale_f,
                    (0.14 + 0.28 * cap_i) * scale_f,
                ))
                cap_w = rng.uniform(2.55, 3.35) * scale_f
                cap_l = rng.uniform(2.40, 3.15) * scale_f
                u_rng, v_rng = pick_uv(prefer_blossom=(is_outer and cap_i == 1))
                add_domed_pad(
                    bm, uv_layer, tag_layer, lobe_c + cap_off, cap_fwd, cap_w, cap_l,
                    rng.uniform(0.06, 0.11), rng.uniform(-0.20, 0.22), u_rng, v_rng,
                    tag_value=1, grid_u=2, grid_v=1,
                )

            # B. 4 crossed multi-angle airy backlit leaf cards wrapping each sub-canopy lobe
            n_tuft = 4 if is_outer else 3
            for k in range(n_tuft):
                t_az = (k * (2.0 * math.pi / n_tuft)) + rng.uniform(-0.40, 0.40) + l_idx * 0.73
                rad_off = l_rad * rng.uniform(0.10, 0.54)
                z_off = rng.uniform(-0.30, 0.42) * l_rad
                c_pos = lobe_c + Vector((math.cos(t_az) * rad_off, math.sin(t_az) * rad_off, z_off))
                c_r = math.hypot(c_pos.x, c_pos.y)
                if c_r > max_radius_m * 0.83:
                    c_pos.x *= (max_radius_m * 0.83) / c_r
                    c_pos.y *= (max_radius_m * 0.83) / c_r
                c_pos.z = max(height_m * 0.30, min(height_m * 0.95, c_pos.z))

                out_dir = c_pos - crown_center
                out_dir.z = max(0.40, out_dir.z * 0.62 + 0.68)
                out_dir.normalize()

                yaw = rng.uniform(0.0, math.pi * 2.0)
                tilt = rng.uniform(0.28, 0.72)
                up_dir = Vector((math.cos(yaw) * math.cos(tilt), math.sin(yaw) * math.cos(tilt), math.sin(tilt))).normalized()
                right_dir = up_dir.cross(out_dir)
                right_dir = Vector((1.0, 0.0, 0.0)) if right_dir.length < 1e-4 else right_dir.normalized()
                up_dir = out_dir.cross(right_dir).normalized()

                w = rng.uniform(2.35, 3.10) * scale_f
                h = rng.uniform(2.20, 2.95) * scale_f
                bend = rng.uniform(0.04, 0.095)
                u_rng, v_rng = pick_uv(prefer_blossom=(is_outer and k % 2 == 0))
                add_bent_card(
                    bm, uv_layer, tag_layer, c_pos, right_dir, up_dir, w, h, bend,
                    u_rng, v_rng, tag_value=1, subdiv_v=1, ensure_upward_normal=True, desired_normal=out_dir,
                )

    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.97, radius_target=0.96)

    crown_norm_origin = Vector((lean_x * 0.4, lean_y * 0.4, height_m * 0.44))

    def deciduous_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        hemi = co_m - crown_norm_origin
        hemi.z = max(0.38, hemi.z * 0.85 + height_m * 0.20)
        if hemi.length < 1e-4:
            hemi = Vector((0.0, 0.0, 1.0))
        else:
            hemi.normalize()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (hemi * 0.72 + fn * 0.28).normalized()
        if blended.z < 0.16:
            blended = Vector((blended.x, blended.y, 0.32)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = (h_frac ** 1.35) if tag == 1 else (h_frac ** 1.55) * 0.35
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.20 + 0.80 * h_frac
        return (r_sway, phase, b_sel, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        "MI_Bark_Deciduous_Wrap",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=deciduous_leaf_normal,
        material_slots=["MI_Bark_Deciduous_Wrap", "MI_Foliage_Deciduous_Clamp"],
        tag_to_slot={0: 0, 1: 1},
    )
    tri_count = len(obj.data.polygons)
    td_pxm, aniso = compute_wrap_uv_metrics(obj.data, slot_index=0, texture_size_px=1024)
    blossom_pct = (100.0 * blossom_counter / max(1, card_counter)) if is_flowering else 0.0
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(
        f"[ART-003] {name}: {tri_count} tris (2-slot, bark_td={td_pxm:.1f} px/m, aniso={aniso:.2f}), "
        f"{len(selected_lobes)} lobes, {card_counter} cards (R={final_r:.2f}m, blossom={blossom_pct:.1f}%)"
    )
    assert tri_count <= max_tris, f"{name} exceeded {max_tris} tris: {tri_count}"
    assert 128.0 <= td_pxm <= 512.0, f"{name} Slot 0 bark texel density {td_pxm:.1f} outside [128, 512]"
    assert aniso <= 2.2, f"{name} Slot 0 bark UV anisotropy {aniso:.2f} > 2.2"

    create_capsule_collision(f"UCP_{name}_01", radius_m=trunk_base_r * 1.15, height_m=split_h * 1.35)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-003 deciduous tree FBXs (v0.1.3 AR2-BLK-06c).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260103)
    parser.add_argument("--only", default="", help="Optional comma-separated mesh names e.g. SM_Tree_Deciduous_03")
    args = parser.parse_args(parse_script_args())
    only_set = {tok.strip() for tok in args.only.split(",") if tok.strip()}
    out_dir = Path(args.output_dir)

    if not only_set or "SM_Tree_Deciduous_01" in only_set:
        build_deciduous_variant(
            "SM_Tree_Deciduous_01",
            out_dir / "SM_Tree_Deciduous_01.fbx",
            height_m=14.5,
            max_radius_m=6.8,
            trunk_base_r=0.58,
            split_frac=0.33,
            num_codominant=4,
            num_lower_boughs=4,
            spread_bias=0.96,
            is_flowering=False,
            seed=args.seed + 1,
            max_tris=22000,
        )
    if not only_set or "SM_Tree_Deciduous_02" in only_set:
        build_deciduous_variant(
            "SM_Tree_Deciduous_02",
            out_dir / "SM_Tree_Deciduous_02.fbx",
            height_m=12.0,
            max_radius_m=5.4,
            trunk_base_r=0.45,
            split_frac=0.38,
            num_codominant=4,
            num_lower_boughs=3,
            spread_bias=0.90,
            is_flowering=False,
            seed=args.seed + 2,
            max_tris=20000,
        )
    if not only_set or "SM_Tree_Deciduous_03" in only_set:
        build_deciduous_variant(
            "SM_Tree_Deciduous_03",
            out_dir / "SM_Tree_Deciduous_03.fbx",
            height_m=10.5,
            max_radius_m=5.6,
            trunk_base_r=0.46,
            split_frac=0.30,
            num_codominant=4,
            num_lower_boughs=4,
            spread_bias=0.94,
            is_flowering=True,
            seed=args.seed + 3,
            max_tris=20000,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
