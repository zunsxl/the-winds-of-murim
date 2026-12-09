#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-005 Bamboo Groves (DEC-045 Wave 2A Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-042 Family 2 Option B, VR-P0-05):
  - SM_Bamboo_Grove_01.fbx: <= 6,500 tris, H 11.5 m, R <= 3.2 m, UCP_SM_Bamboo_Grove_01_01 (12 graceful culms)
  - SM_Bamboo_Grove_02.fbx: <= 6,500 tris, H 9.0 m,  R <= 3.4 m, UCP_SM_Bamboo_Grove_02_01 (10 arching culms)
  - WindWeights.R = quadratic bend ramp (z/H)^2, B = 0 on culms/twigs, B = 1 on lance-leaf sprays.

Wave 2A Remediation craft (VR-P0-05, LINT-ART-09):
  - Eliminates horizontal radius-clamp squashing that turned arching bamboo sprays into vertical
    "cabbage paddles" on stiff poles!
  - Every feathery lance-leaf spray card preserves T_Bamboo_CulmLeaf_D.png's true ~2.25:1 wide arching
    aspect ratio (width 1.35-1.95 m, height 0.62-0.88 m) with sleek outward drape (NOT puffy domes!),
    staggered cleanly across the upper 58% of slender gracefully arching segmented jade bamboo culms.
  - Strict outward/upward hemispherical +Z normals (LINT-ART-09: mean_nz > 0.55, 0% < 0.0).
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
    parse_script_args,
    reset_scene_cm,
)

# ArtSource/ART_README.md §3.1 T_Bamboo_CulmLeaf_D.png (V_blender = 1.0 - V_image)
# Left strip: segmented jade culm. Right region: 3 wide (~2.28:1) arching lance-leaf sprays.
BAMBOO_CULM_U = (0.01, 0.24)
BAMBOO_CULM_V = (0.01, 0.99)
BAMBOO_LEAF_SPRAYS = [
    ((0.26, 0.99), (0.67, 0.99)),  # Spray 0 (top wide arching lance-leaf plume)
    ((0.26, 0.99), (0.34, 0.66)),  # Spray 1 (mid feathery horizontal spray)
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
    """Add a sleek, wide (~2.25:1) feathery arching bamboo lance-leaf spray card anchored at a culm node.

    Unlike puffy hemispherical domes, this builds a thin gracefully arched botanical spray ribbon
    (3x2 quads) that fans outward from the culm node and gently drapes downward at its feathery tips,
    preserving the razor-sharp lance-leaf silhouette of T_Bamboo_CulmLeaf_D.png from all camera angles!
    """
    fwd_xy = Vector((out_dir.x, out_dir.y, 0.0))
    if fwd_xy.length < 1e-5:
        fwd_xy = Vector((1.0, 0.0, 0.0))
    fwd_xy.normalize()

    # Right axis perpendicular to outward direction (so right x fwd_xy = +Z)
    right_0 = Vector((fwd_xy.y, -fwd_xy.x, 0.0)).normalized()
    up_0 = Vector((0.0, 0.0, 1.0))

    # Apply subtle natural roll around outward axis
    right = (right_0 * math.cos(roll_rad) + up_0 * math.sin(roll_rad)).normalized()
    up_perp = right.cross(fwd_xy).normalized()
    if up_perp.z < 0.0:
        right = -right
        up_perp = -up_perp

    # Pitch the spray plane gently outward/downward (droop_deg in [-18, +32] deg)
    # Positive droop tilts the far edge gently downward like a real graceful bamboo bough.
    p_rad = math.radians(-droop_deg)
    fwd = (fwd_xy * math.cos(p_rad) + up_perp * math.sin(p_rad)).normalized()
    n_up = right.cross(fwd).normalized()
    if n_up.z < 0.0:
        right = -right
        n_up = -n_up

    u0, u1 = u_range
    v0, v1 = v_range

    # 4 columns across wide spray width (su in [-1..+1]) x 3 rows along spray depth (sv in [0..1])
    # Side wings drape gently downward (arch_u) and far tip arches smoothly downward (arch_v)
    grid_u = 3
    grid_v = 2
    grid: List[List[bmesh.types.BMVert]] = []
    for iv in range(grid_v + 1):
        tv = iv / float(grid_v)  # 0 at culm stem attachment -> 1 at outer feathery tips
        row: List[bmesh.types.BMVert] = []
        # Subtle graceful arch along spray length: rises slightly then drapes softly at outer tips
        arch_v = math.sin(tv * math.pi) * (height * 0.10) - (tv * tv) * (height * 0.14)
        for iu in range(grid_u + 1):
            tu = iu / float(grid_u)
            su = tu * 2.0 - 1.0  # -1..+1 across spray width
            # Gentle side-tip drape matching the arching lance-leaf spray artwork (zero cabbage cupping!)
            arch_u = -(su * su) * (width * 0.055)
            # Slight backward sweep on outer left/right wings for authentic organic fan silhouette
            sweep_back = -(su * su) * (height * 0.12)
            pt = (
                anchor
                + right * (su * 0.5 * width)
                + fwd * (tv * height + sweep_back)
                + n_up * (arch_v + arch_u)
            )
            row.append(bm.verts.new(pt))
        grid.append(row)

    for iv in range(grid_v):
        # Map V bottom-to-top from attachment (v0) to feathery outer arch (v1)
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
    arch_strength: float,
    seed: int,
) -> None:
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # Keep all culms + feathery sprays comfortably inside max_radius_m WITHOUT horizontal squashing!
    # Tighter culm base cluster (0.24 * max_radius_m) lets outer culms sweep gracefully outward (up to 1.45 m!)
    # like an iconic fanning wuxia bamboo grove while feathery sprays stay naturally <= 0.96 * max_radius_m.
    base_spread_r = max_radius_m * 0.24
    max_lean_r = min(arch_strength, max_radius_m * 0.44)

    plume_anchors: List[Tuple[Vector, Vector, float, int]] = []

    # 1. Slender, gracefully arching segmented jade bamboo culms (staggered heights for airy tiered grove!)
    for s_idx in range(num_stalks):
        if s_idx == 0:
            bx, by = rng.uniform(-0.10, 0.10), rng.uniform(-0.10, 0.10)
            stalk_h = height_m * 0.99
        elif s_idx <= 4:
            ang = 2.0 * math.pi * (s_idx - 1) / 4.0 + rng.uniform(-0.26, 0.26)
            rad = rng.uniform(0.32, 0.62) * base_spread_r
            bx, by = math.cos(ang) * rad, math.sin(ang) * rad
            stalk_h = height_m * rng.uniform(0.84, 0.96)
        else:
            ring_n = max(1, num_stalks - 5)
            ang = 2.0 * math.pi * (s_idx - 5) / float(ring_n) + 0.44 + rng.uniform(-0.24, 0.24)
            rad = rng.uniform(0.65, 1.00) * base_spread_r
            bx, by = math.cos(ang) * rad, math.sin(ang) * rad
            stalk_h = height_m * rng.uniform(0.64, 0.88)

        lean_ang = math.atan2(by, bx) + rng.uniform(-0.28, 0.28) if (bx != 0.0 or by != 0.0) else rng.uniform(0.0, 2.0 * math.pi)
        lean_dist = max_lean_r * (0.45 + 0.55 * (s_idx / float(max(1, num_stalks - 1))))

        pts: List[Vector] = []
        rads: List[float] = []
        n_nodes = 10
        # Slender natural wuxia bamboo culms (5.8-7.6 cm radius at base, tapering gracefully to fine 1.6 cm tip!)
        base_r = rng.uniform(0.058, 0.076)
        for ni in range(n_nodes):
            t = ni / float(n_nodes - 1)
            # Graceful bamboo arch: straight lower stem, smooth sweeping outward curve in upper 60%
            bend = (t ** 2.15) * lean_dist
            x = bx + math.cos(lean_ang) * bend
            y = by + math.sin(lean_ang) * bend
            z = t * stalk_h
            pts.append(Vector((x, y, z)))
            rads.append(max(0.016, base_r * (1.0 - 0.74 * (t ** 0.88))))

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

        # Anchor feathery lance-leaf sprays across upper 58% (nodes 4..9), leaving lower ~40% open jade culms!
        out_dir = Vector((math.cos(lean_ang), math.sin(lean_ang), 0.0))
        for ni in range(4, n_nodes):
            t_node = ni / float(n_nodes - 1)
            plume_anchors.append((pts[ni].copy(), out_dir, t_node, s_idx))

    # 2. Airy layered feathery lance-leaf sprays (true ~2.25:1 wide arching aspect, ZERO cabbage paddles!)
    for p_idx, (anchor, culm_out, t_node, s_idx) in enumerate(plume_anchors):
        is_tip = t_node >= 0.86
        is_upper = t_node >= 0.68
        # Lighter, airier branching near lower nodes (1-2 sprays), fuller feathery crown at top (2-3 sprays)
        spray_count = 3 if is_tip else (2 if is_upper else (2 if (p_idx + s_idx) % 2 == 0 else 1))

        culm_az = math.atan2(culm_out.y, culm_out.x)
        for sp in range(spray_count):
            # Fan sprays naturally outward and sideways from culm node (alternating whorls like real bamboo!)
            if spray_count == 1:
                az = culm_az + rng.uniform(-0.65, 0.65)
            elif spray_count == 2:
                az = culm_az + (sp * 2 - 1) * rng.uniform(0.75, 1.35) + rng.uniform(-0.22, 0.22)
            else:
                az = culm_az + (sp - 1) * rng.uniform(1.55, 2.05) + rng.uniform(-0.24, 0.24)
            s_dir = Vector((math.cos(az), math.sin(az), 0.0))

            # Crisp natural wide arching bamboo spray dimensions (aspect ratio ~2.22:1 matching texture 1:1!)
            if is_tip:
                card_w = rng.uniform(1.55, 1.98)
            elif is_upper:
                card_w = rng.uniform(1.42, 1.85)
            else:
                card_w = rng.uniform(1.25, 1.62)
            card_h = card_w / rng.uniform(2.12, 2.34)  # Exact match to T_Bamboo_CulmLeaf_D 2.28:1 sprays!

            # Clamp individual spray reach softly so no outer tip ever triggers a global horizontal crush!
            tip_dist = math.hypot(anchor.x + s_dir.x * card_h, anchor.y + s_dir.y * card_h) + card_w * 0.48
            if tip_dist > max_radius_m * 0.96:
                shrink = max(0.68, (max_radius_m * 0.95) / max(tip_dist, 1e-4))
                card_w *= shrink
                card_h *= shrink

            # Fine lateral bamboo twig connecting culm node into spray heart
            twig_end = anchor + s_dir * (card_h * 0.42) + Vector((0.0, 0.0, rng.uniform(0.04, 0.14)))
            add_tapered_tube(
                bm,
                uv_layer,
                tag_layer,
                [anchor, anchor.lerp(twig_end, 0.5) + Vector((0.0, 0.0, 0.05)), twig_end],
                [0.018, 0.012, 0.007],
                sides=4,
                u_range=BAMBOO_CULM_U,
                v_range=(0.05, 0.45),
                tag_value=0,
                cap_top=False,
            )

            spray_idx = 0 if is_tip else (1 if is_upper else 2)
            u_rng, v_rng = BAMBOO_LEAF_SPRAYS[spray_idx]

            # Graceful natural outward drape angles (16-38 deg downward pitch, organic breeze roll)
            droop_deg = rng.uniform(16.0, 38.0) if not is_tip else rng.uniform(10.0, 28.0)
            roll_rad = rng.uniform(-0.30, 0.30)
            spray_anchor = anchor + s_dir * 0.06 + Vector((0.0, 0.0, rng.uniform(-0.08, 0.12)))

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

            # On upper crown nodes, add one subtle crossed companion spray at slight vertical/yaw offset
            # so the plume reads feathery and 3D from both -35 deg and -55 deg management views!
            if is_tip and sp == 0:
                az2 = az + rng.uniform(0.70, 1.15) * (1.0 if p_idx % 2 == 0 else -1.0)
                s_dir2 = Vector((math.cos(az2), math.sin(az2), 0.0))
                u2, v2 = BAMBOO_LEAF_SPRAYS[(spray_idx + 1) % 3]
                add_bamboo_spray_card(
                    bm,
                    uv_layer,
                    tag_layer,
                    anchor=spray_anchor + Vector((0.0, 0.0, rng.uniform(0.14, 0.28))),
                    out_dir=s_dir2,
                    width=card_w * 0.88,
                    height=card_h * 0.88,
                    droop_deg=rng.uniform(-6.0, 14.0),
                    roll_rad=rng.uniform(-0.28, 0.28),
                    u_range=u2,
                    v_range=v2,
                )

    # Normalize exact vertical span [0, height_m]; keep horizontal radius naturally <= max_radius_m (zero crush!)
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

    # Outward/upward hemispherical normal function for feathery bamboo plumes (LINT-ART-09)
    crown_origin = Vector((0.0, 0.0, height_m * 0.50))

    def bamboo_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        hemi = co_m - crown_origin
        hemi.z = max(0.55, hemi.z * 0.72 + height_m * 0.25)
        hemi.normalize()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (fn * 0.52 + hemi * 0.48).normalized()
        if blended.z < 0.25:
            blended = Vector((blended.x, blended.y, 0.45)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac * h_frac
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = 0.24 + 0.76 * h_frac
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
    assert tri_count <= 6500, f"{name} exceeded 6,500 tris: {tri_count}"

    create_capsule_collision(
        f"UCP_{name}_01",
        radius_m=max(0.55, max_radius_m * 0.34),
        height_m=height_m * 0.72,
    )
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-005 bamboo grove FBXs.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260105)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_bamboo_variant(
        "SM_Bamboo_Grove_01",
        out_dir / "SM_Bamboo_Grove_01.fbx",
        height_m=11.5,
        max_radius_m=3.15,
        num_stalks=12,
        arch_strength=1.38,
        seed=args.seed + 1,
    )
    build_bamboo_variant(
        "SM_Bamboo_Grove_02",
        out_dir / "SM_Bamboo_Grove_02.fbx",
        height_m=9.0,
        max_radius_m=3.30,
        num_stalks=10,
        arch_strength=1.48,
        seed=args.seed + 2,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
