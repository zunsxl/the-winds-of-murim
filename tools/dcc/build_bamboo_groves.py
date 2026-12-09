#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-005 Bamboo Groves (DEC-045 Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-042 Family 2 Option B, ART_README.md §3.1):
  - SM_Bamboo_Grove_01.fbx: <= 6,500 tris, H 11.5 m, R <= 2.8 m (<= 3.2 m), UCP_SM_Bamboo_Grove_01_01 (12 dense culms)
  - SM_Bamboo_Grove_02.fbx: <= 6,500 tris, H 9.0 m,  R <= 2.4 m (<= 3.4 m), UCP_SM_Bamboo_Grove_02_01 (10 arching culms)
  - WindWeights.R = quadratic bend ramp (z/H)^2, B = 0 on culms, B = 1 on leaf plumes.

Remediation craft (AR-P0-01, AR-P0-02, LINT-ART-09):
  - Cleanly spaced, thick segmented jade bamboo culms (base_r = 0.08-0.11 m, 10-12 culms) visible across
    the lower 40%, fanning gracefully outward into a broad billowing umbrella crown of overlapping arching
    lance-leaf plumes (1.8-2.8 m) with strictly outward/upward +Z normals.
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

# ArtSource/ART_README.md §3.1 T_Bamboo_CulmLeaf_D.png (V_blender = 1.0 - V_image)
BAMBOO_CULM_U = (0.01, 0.24)
BAMBOO_CULM_V = (0.01, 0.99)
BAMBOO_LEAF_SPRAYS = [
    ((0.26, 0.99), (0.67, 0.99)),  # Spray 1 (top crown arch)
    ((0.26, 0.99), (0.34, 0.65)),  # Spray 2 (dense mid plume)
    ((0.26, 0.99), (0.01, 0.32)),  # Spray 3 (arching lower plume)
]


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

    plume_anchors: List[Tuple[Vector, float, float, int]] = []

    # 1. Gracefully spaced, thick segmented jade bamboo culms (lower 42% cleanly showcases culms!)
    for s_idx in range(num_stalks):
        if s_idx == 0:
            bx, by = rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)
        elif s_idx <= 4:
            ang = 2.0 * math.pi * (s_idx - 1) / 4.0 + rng.uniform(-0.24, 0.24)
            rad = rng.uniform(0.32, 0.56) * (max_radius_m * 0.48)
            bx, by = math.cos(ang) * rad, math.sin(ang) * rad
        else:
            ring_n = max(1, num_stalks - 5)
            ang = 2.0 * math.pi * (s_idx - 5) / float(ring_n) + 0.42 + rng.uniform(-0.22, 0.22)
            rad = rng.uniform(0.64, 0.98) * (max_radius_m * 0.52)
            bx, by = math.cos(ang) * rad, math.sin(ang) * rad

        stalk_h = height_m * (1.0 if s_idx == 0 else rng.uniform(0.76, 0.98))
        lean_ang = math.atan2(by, bx) if (bx != 0.0 or by != 0.0) else rng.uniform(0.0, 2.0 * math.pi)
        lean_dist = arch_strength * (0.55 + 0.65 * (s_idx / float(max(1, num_stalks))))

        pts: List[Vector] = []
        rads: List[float] = []
        n_nodes = 9
        base_r = rng.uniform(0.084, 0.110)  # Substantially thicker readable culms (8.4-11.0 cm radius)
        for ni in range(n_nodes):
            t = ni / float(n_nodes - 1)
            bend = (t ** 1.95) * lean_dist
            x = bx + math.cos(lean_ang) * bend
            y = by + math.sin(lean_ang) * bend
            z = t * stalk_h
            pts.append(Vector((x, y, z)))
            rads.append(max(0.024, base_r * (1.0 - 0.66 * t)))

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

        # Anchor feathered bamboo plumes strictly along upper 52% (nodes 5..8) so lower culm silhouettes shine!
        for ni in range(5, n_nodes):
            t_node = ni / float(n_nodes - 1)
            plume_anchors.append((pts[ni].copy(), lean_ang, t_node, s_idx))

    # 2. Broad, billowing overlapping arching crown plumes (1.8-2.8 m layered cards, upward +Z normals)
    for p_idx, (anchor, lean_ang, t_node, s_idx) in enumerate(plume_anchors):
        is_crown = t_node >= 0.78
        plume_count = 3 if is_crown else 2
        for sp in range(plume_count):
            # Fan outer plumes outward along stalk arch for graceful wuxia bamboo silhouette
            s_az = lean_ang + (sp - 1) * 1.45 + rng.uniform(-0.35, 0.35)
            out_xy = Vector((math.cos(s_az), math.sin(s_az), 0.0))

            card_w = rng.uniform(2.05, 2.78) if is_crown else rng.uniform(1.80, 2.38)
            card_l = card_w * rng.uniform(0.56, 0.74)

            spray_idx = 0 if t_node >= 0.86 else (1 if t_node >= 0.70 else 2)
            u_rng, v_rng = BAMBOO_LEAF_SPRAYS[spray_idx]

            if sp == 0:
                plume_c = anchor + out_xy * (card_l * 0.42) + Vector((0.0, 0.0, rng.uniform(0.06, 0.28)))
                add_domed_pad(
                    bm,
                    uv_layer,
                    tag_layer,
                    center=plume_c,
                    forward=out_xy,
                    width=card_w,
                    length=card_l,
                    dome_height=rng.uniform(0.24, 0.42),
                    pitch_rad=rng.uniform(-0.24, 0.14),
                    u_range=u_rng,
                    v_range=v_rng,
                    tag_value=1,
                    grid_u=2,
                    grid_v=1,
                )
            else:
                plume_c = anchor + out_xy * (card_l * 0.44) + Vector((0.0, 0.0, rng.uniform(-0.14, 0.24)))
                tilt_rad = rng.uniform(0.36, 0.70)
                up_dir = (out_xy * math.cos(tilt_rad) + Vector((0.0, 0.0, math.sin(tilt_rad)))).normalized()
                right_dir = Vector((out_xy.y, -out_xy.x, 0.0)).normalized()
                add_bent_card(
                    bm,
                    uv_layer,
                    tag_layer,
                    center=plume_c,
                    right=right_dir,
                    up=up_dir,
                    width=card_w * 0.94,
                    height=card_l * 0.95,
                    bend=rng.uniform(0.14, 0.22),
                    u_range=u_rng,
                    v_range=v_rng,
                    tag_value=1,
                    subdiv_v=1,
                    ensure_upward_normal=True,
                    desired_normal=Vector((out_xy.x * 0.38, out_xy.y * 0.38, 0.92)).normalized(),
                )

    # Extra wide-fanning crown umbrella plumes spanning the upper canopy
    crown_z = height_m * 0.91
    for k in range(6):
        ang = k * (math.pi / 3.0) + rng.uniform(-0.22, 0.22)
        c_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
        add_domed_pad(
            bm,
            uv_layer,
            tag_layer,
            center=c_dir * (max_radius_m * 0.42) + Vector((0.0, 0.0, crown_z + rng.uniform(-0.40, 0.36))),
            forward=c_dir,
            width=rng.uniform(2.30, 2.80),
            length=rng.uniform(1.50, 1.92),
            dome_height=0.40,
            pitch_rad=rng.uniform(-0.18, 0.10),
            u_range=BAMBOO_LEAF_SPRAYS[k % 2][0],
            v_range=BAMBOO_LEAF_SPRAYS[k % 2][1],
            tag_value=1,
            grid_u=2,
            grid_v=1,
        )

    # Normalize exact vertical span [0, height_m] and horizontal radius <= 0.96 * max_radius_m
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

    # Outward/upward hemispherical normal function for bamboo plumes (LINT-ART-09)
    crown_origin = Vector((0.0, 0.0, height_m * 0.52))

    def bamboo_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        hemi = co_m - crown_origin
        hemi.z = max(0.55, hemi.z * 0.75 + height_m * 0.24)
        hemi.normalize()
        fn = face_n.copy()
        if fn.z < 0.0:
            fn = -fn
        blended = (fn * 0.50 + hemi * 0.50).normalized()
        if blended.z < 0.25:
            blended = Vector((blended.x, blended.y, 0.45)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac * h_frac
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
        leaf_normal_fn=bamboo_leaf_normal,
    )
    tri_count = len(obj.data.polygons)
    print(f"[ART-005] {name}: {tri_count} tris ({num_stalks} culms)")
    assert tri_count <= 6500, f"{name} exceeded 6,500 tris: {tri_count}"

    create_capsule_collision(
        f"UCP_{name}_01",
        radius_m=max(0.55, max_radius_m * 0.36),
        height_m=height_m * 0.74,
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
        max_radius_m=2.78,
        num_stalks=12,
        arch_strength=1.25,
        seed=args.seed + 1,
    )
    build_bamboo_variant(
        "SM_Bamboo_Grove_02",
        out_dir / "SM_Bamboo_Grove_02.fbx",
        height_m=9.0,
        max_radius_m=2.38,
        num_stalks=10,
        arch_strength=1.45,
        seed=args.seed + 2,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
