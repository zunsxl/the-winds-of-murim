#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-005 Bamboo Groves (v0.1.1 Pass 1 Remediation).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, ArtSource/ART_README.md §3.1):
  - SM_Bamboo_Grove_01.fbx: <= 7,500 tris, H 13.5 m, R <= 3.6 m, UCP_SM_Bamboo_Grove_01_01 (tall arching grove)
  - SM_Bamboo_Grove_02.fbx: <= 7,500 tris, H 11.0 m, R <= 3.8 m, UCP_SM_Bamboo_Grove_02_01 (leaning bankside cluster)
  - WindWeights.R = quadratic bend ramp (z/H)^2, B = 0 on culms/twigs, B = 1 on feathery lance-leaf sprays.

Pass 1 Visual Remediation (P0-04 / VR-P0-02):
  - Eliminates stiff vertical poles with stacked horizontal discs ("bottle-brushes")!
  - Re-authors tall, slender, genuinely ARCHING parabolic bamboo culms curving gracefully outward
    (up to 2.4-2.9 m lateral arch with gentle upper gravitational tip bow; cohesive waterward sweep on 02).
  - Replaces uniform per-node horizontal rings with irregular, staggered, diagonal sweeping feathery
    bamboo leaf spray clusters (28-54 deg diagonal droop + organic roll) cascading from upper nodes!
  - Enforces strict outward/upward hemispherical normals (LINT-ART-09: mean_nz > 0.55, 0% < 0.0).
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

from common_fbx import add_tapered_tube, create_capsule_collision, export_ue5_fbx
from common_fbx import finalize_render_mesh, normalize_foliage_bounds, parse_script_args, reset_scene_cm
from dcc_common import horizontal_dir

# ArtSource/ART_README.md §3.1 T_Bamboo_CulmLeaf_D.png (V_blender = 1.0 - V_image)
BAMBOO_CULM_U = (0.01, 0.24)
BAMBOO_CULM_V = (0.01, 0.99)
BAMBOO_LEAF_SPRAYS = [
    ((0.26, 0.99), (0.67, 0.99)),  # Spray 0 (top wide arching lance-leaf plume)
    ((0.26, 0.99), (0.34, 0.66)),  # Spray 1 (mid feathery spray)
    ((0.26, 0.99), (0.01, 0.33)),  # Spray 2 (lower draping arching spray)
]


def add_bamboo_spray_card(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    anchor: Vector,
    out_dir: Vector,
    width: float,
    height: float,
    droop_deg: float,
    roll_rad: float,
    u_range: Tuple[float, float],
    v_range: Tuple[float, float],
) -> None:
    """Add a sleek, wide (~2.25:1) diagonal feathery arching bamboo lance-leaf spray card."""
    fwd_xy = horizontal_dir(out_dir)

    right_0 = Vector((fwd_xy.y, -fwd_xy.x, 0.0)).normalized()
    up_0 = Vector((0.0, 0.0, 1.0))

    right = (right_0 * math.cos(roll_rad) + up_0 * math.sin(roll_rad)).normalized()
    up_perp = right.cross(fwd_xy).normalized()
    if up_perp.z < 0.0:
        right = -right
        up_perp = -up_perp

    # Steep graceful diagonal drape (26-54 deg) breaks horizontal disc stacking completely!
    p_rad = math.radians(-droop_deg)
    fwd = (fwd_xy * math.cos(p_rad) + up_perp * math.sin(p_rad)).normalized()
    n_up = right.cross(fwd).normalized()
    if n_up.z < 0.0:
        right = -right
        n_up = -n_up

    u0, u1 = u_range
    v0, v1 = v_range

    grid_u = 3
    grid_v = 2
    grid: List[List[bmesh.types.BMVert]] = []
    for iv in range(grid_v + 1):
        tv = iv / float(grid_v)
        row: List[bmesh.types.BMVert] = []
        # Sweeping willow-bamboo plume arch: rises softly then cascades gracefully at outer feathery tips
        arch_v = math.sin(tv * math.pi) * (height * 0.14) - (tv * tv) * (height * 0.24)
        for iu in range(grid_u + 1):
            tu = iu / float(grid_u)
            su = tu * 2.0 - 1.0
            arch_u = -(su * su) * (width * 0.085)
            sweep_back = -(su * su) * (height * 0.14)
            pt = (
                anchor
                + right * (su * 0.5 * width)
                + fwd * (tv * height + sweep_back)
                + n_up * (arch_v + arch_u)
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
            f[tag_layer] = 1
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv


def build_bamboo_variant(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    num_stalks: int,
    arch_reach_m: float,
    directional_lean_x: float,
    seed: int,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Tight culm base cluster lets upper culms arch dramatically outward (2.4-3.1 m parabolic wuxia bow!)
    base_spread_r = max_radius_m * 0.14
    plume_anchors: List[Tuple[Vector, Vector, float, int]] = []

    # 1. Slender, genuinely arching curved bamboo culms (graceful parabolic sweep + upper tip gravity bow)
    for s_idx in range(num_stalks):
        if s_idx == 0:
            bx, by = rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08)
            stalk_h = height_m * 1.00
            lean_ang = rng.uniform(-0.45, 0.45)
            lean_dist = arch_reach_m * 0.42
        elif s_idx <= 4:
            ang = 2.0 * math.pi * (s_idx - 1) / 4.0 + rng.uniform(-0.24, 0.24)
            rad = rng.uniform(0.32, 0.62) * base_spread_r
            bx, by = math.cos(ang) * rad, math.sin(ang) * rad
            stalk_h = height_m * rng.uniform(0.84, 0.96)
            lean_ang = ang + rng.uniform(-0.24, 0.24)
            lean_dist = arch_reach_m * rng.uniform(0.68, 0.88)
        else:
            ring_n = max(1, num_stalks - 5)
            ang = 2.0 * math.pi * (s_idx - 5) / float(ring_n) + 0.40 + rng.uniform(-0.22, 0.22)
            rad = rng.uniform(0.60, 1.00) * base_spread_r
            bx, by = math.cos(ang) * rad, math.sin(ang) * rad
            stalk_h = height_m * rng.uniform(0.66, 0.90)
            lean_ang = ang + rng.uniform(-0.22, 0.22)
            lean_dist = arch_reach_m * rng.uniform(0.86, 1.06)

        # Combine radial outward arch + cohesive waterward wind/bank lean (strong on SM_Bamboo_Grove_02!)
        arch_vec = Vector((math.cos(lean_ang) * lean_dist + directional_lean_x, math.sin(lean_ang) * lean_dist, 0.0))
        arch_mag = arch_vec.length
        max_culm_xy = max_radius_m * 0.90
        if math.hypot(bx + arch_vec.x, by + arch_vec.y) > max_culm_xy:
            sc = max(0.55, (max_culm_xy - math.hypot(bx, by)) / max(arch_mag, 1e-4))
            arch_vec *= sc

        pts: List[Vector] = []
        rads: List[float] = []
        n_nodes = 12
        base_r = rng.uniform(0.050, 0.068)
        tip_droop_z = rng.uniform(1.15, 2.25) * (arch_vec.length / max(arch_reach_m, 0.5))

        for ni in range(n_nodes):
            t = ni / float(n_nodes - 1)
            # True graceful wuxia bamboo arch: sweeps outward continuously from t=0.10 into a poetic bow!
            bend_f = (t ** 1.46)
            x = bx + arch_vec.x * bend_f
            y = by + arch_vec.y * bend_f
            z = stalk_h * (t ** 0.90) - tip_droop_z * (max(0.0, t - 0.38) / 0.62) ** 2.0
            pts.append(Vector((x, y, z)))
            rads.append(max(0.018, base_r * (1.0 - 0.72 * (t ** 0.85))))

        add_tapered_tube(
            bm,
            uv_layer,
            tag_layer,
            pts,
            rads,
            sides=6,
            u_range=BAMBOO_CULM_U,
            v_range=BAMBOO_CULM_V,
            tag_value=0,
            cap_top=False,
        )

        # Pick 4-5 irregular staggered upper-arch foliage cluster nodes per culm (NO uniform rings!)
        out_dir = arch_vec.normalized() if arch_vec.length > 1e-4 else Vector((1.0, 0.0, 0.0))
        start_node = 5 + (s_idx % 2)  # Stagger start heights across 45-55% of culm!
        chosen_nodes = [start_node, start_node + 2, n_nodes - 3, n_nodes - 2, n_nodes - 1]
        chosen_nodes = sorted(set(n for n in chosen_nodes if 4 <= n < n_nodes))

        for ni in chosen_nodes:
            t_node = ni / float(n_nodes - 1)
            plume_anchors.append((pts[ni].copy(), out_dir, t_node, s_idx))

    # 2. Feathery clustered diagonal bamboo leaf sprays (ZERO horizontal stacked discs!)
    for p_idx, (anchor, culm_out, t_node, s_idx) in enumerate(plume_anchors):
        is_tip = t_node >= 0.88
        is_upper = t_node >= 0.72
        spray_count = 3 if is_tip else 2
        culm_az = math.atan2(culm_out.y, culm_out.x)

        for sp in range(spray_count):
            if is_tip:
                az = culm_az + (sp - 1) * rng.uniform(0.72, 1.12) + rng.uniform(-0.22, 0.22)
            else:
                side_sign = 1.0 if (sp % 2 == 0) else -1.0
                az = culm_az + side_sign * rng.uniform(0.36, 1.02) + rng.uniform(-0.20, 0.20)
            s_dir = Vector((math.cos(az), math.sin(az), 0.0))

            if is_tip:
                card_w = rng.uniform(1.75, 2.20)
            elif is_upper:
                card_w = rng.uniform(1.55, 2.00)
            else:
                card_w = rng.uniform(1.38, 1.80)
            card_h = card_w / rng.uniform(2.12, 2.34)

            tip_dist = math.hypot(anchor.x + s_dir.x * card_h, anchor.y + s_dir.y * card_h) + card_w * 0.44
            if tip_dist > max_radius_m * 0.96:
                shrink = max(0.66, (max_radius_m * 0.95) / max(tip_dist, 1e-4))
                card_w *= shrink
                card_h *= shrink

            twig_end = anchor + s_dir * (card_h * 0.48) + Vector((0.0, 0.0, rng.uniform(-0.06, 0.16)))
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [anchor, anchor.lerp(twig_end, 0.5) + Vector((0.0, 0.0, 0.08)), twig_end],
                [0.017, 0.012, 0.008],
                sides=4,
                u_range=BAMBOO_CULM_U,
                v_range=(0.05, 0.45),
                tag_value=0,
                cap_top=False,
            )

            spray_idx = 0 if is_tip else (1 if is_upper else 2)
            u_rng, v_rng = BAMBOO_LEAF_SPRAYS[spray_idx]

            # Graceful diagonal sweeping droop (18-38 deg) catches warm overhead sunlight without black undersides!
            droop_deg = rng.uniform(16.0, 32.0) if is_tip else rng.uniform(22.0, 40.0)
            roll_rad = rng.uniform(-0.34, 0.34)
            spray_anchor = anchor + s_dir * 0.08 + Vector((0.0, 0.0, rng.uniform(-0.12, 0.16)))

            add_bamboo_spray_card(
                bm,
                uv_layer,
                tag_layer,
                anchor=spray_anchor,
                out_dir=s_dir,
                width=card_w,
                height=card_h,
                droop_deg=droop_deg,
                roll_rad=roll_rad,
                u_range=u_rng,
                v_range=v_rng,
            )

            if is_tip and sp == 1:
                az2 = culm_az + rng.uniform(-0.55, 0.55)
                s_dir2 = Vector((math.cos(az2), math.sin(az2), 0.0))
                u2, v2 = BAMBOO_LEAF_SPRAYS[(spray_idx + 1) % 3]
                add_bamboo_spray_card(
                    bm,
                    uv_layer,
                    tag_layer,
                    anchor=spray_anchor + Vector((0.0, 0.0, rng.uniform(0.14, 0.30))),
                    out_dir=s_dir2,
                    width=card_w * 0.92,
                    height=card_h * 0.92,
                    droop_deg=rng.uniform(8.0, 22.0),
                    roll_rad=rng.uniform(-0.30, 0.30),
                    u_range=u2,
                    v_range=v2,
                )

    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.98, radius_target=0.97)

    crown_origin = Vector((directional_lean_x * 0.35, 0.0, height_m * 0.48))

    def bamboo_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        hemi = co_m - crown_origin
        hemi.z = max(0.28, hemi.z * 0.55 + height_m * 0.14)
        hemi.normalize()
        fn = -face_n if face_n.z < 0.0 else face_n
        blended = (fn * 0.48 + hemi * 0.52).normalized()
        if blended.z < 0.18:
            blended = Vector((blended.x, blended.y, 0.34)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_shell = min(1.0, math.hypot(co_m.x, co_m.y) / max(max_radius_m * 0.82, 0.2))
        r_sway = h_frac * h_frac
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.08 + 0.92 * (0.48 * h_frac + 0.52 * r_shell)
        return (r_sway, phase, b_sel, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=bamboo_leaf_normal,
    )
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-005] {name}: {tri_count} tris ({num_stalks} culms, maxR={final_r:.2f}m <= {max_radius_m:.2f}m)")
    assert tri_count <= 7500, f"{name} exceeded 7,500 tris: {tri_count}"

    create_capsule_collision(
        f"UCP_{name}_01",
        radius_m=max(0.52, max_radius_m * 0.30),
        height_m=height_m * 0.72,
    )
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-005 bamboo grove FBXs (v0.1.1).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260105)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_bamboo_variant(
        "SM_Bamboo_Grove_01",
        out_dir / "SM_Bamboo_Grove_01.fbx",
        height_m=13.5,
        max_radius_m=3.55,
        num_stalks=13,
        arch_reach_m=2.85,
        directional_lean_x=0.45,
        seed=args.seed + 1,
    )
    build_bamboo_variant(
        "SM_Bamboo_Grove_02",
        out_dir / "SM_Bamboo_Grove_02.fbx",
        height_m=11.0,
        max_radius_m=3.75,
        num_stalks=11,
        arch_reach_m=2.95,
        directional_lean_x=1.28,
        seed=args.seed + 2,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
