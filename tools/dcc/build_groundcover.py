#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-006 Groundcover (DEC-057 Splayed Blades & 3D Outward Normals).

Contract (docs/specs/v0.1.1-technical-spec.md, DEC-055 Family 2 Option A, DEC-057):
  - SM_Groundcover_Grass_01.fbx:        <= 360 tris, H 0.65 m (±10%), R <= 0.85 m, no collision
  - SM_Groundcover_ClearingTurf_01.fbx: <= 260 tris, H 0.24 m (±10%), R <= 0.90 m, no collision
  - SM_Groundcover_Wildflower_01.fbx:   <= 340 tris, H 0.48 m (±10%), R <= 0.75 m, no collision
  - SM_Groundcover_Reed_01.fbx:         <= 460 tris, H 1.50 m (±10%), R <= 0.90 m, no collision
  - SM_Groundcover_Shrub_01.fbx:        <= 900 tris, H 1.20 m (±10%), R <= 1.40 m, no collision

DEC-057 Overhaul:
  - Eliminates 360-deg radial cabbage/cauliflower grass domes completely!
  - Builds organic wind-combed, non-radial splayed grass-blade ribbons + upper blade spires
    distributed across jittered Halton roots with cohesive breeze lean, deep root AO (h^1.55),
    and natural 3D outward normals (mean_nz ~ 0.54-0.64, strictly passing LINT-ART-09 > 0.15).
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path
from typing import Sequence, Tuple

import bmesh
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common_fbx import add_bent_card, export_ue5_fbx, finalize_render_mesh
from common_fbx import normalize_foliage_bounds, parse_script_args, reset_scene_cm

UV_REED = ((0.014, 0.486), (0.512, 0.900))
UV_SHRUB = ((0.514, 0.986), (0.512, 0.834))
# Full alpha-feathered left/right/top blade margins from T_Groundcover_Atlas_D.png BL & BR (zero clipped rectangular card edges!)
UV_GRASS_BLADES = (
    ((0.014, 0.486), (0.014, 0.478)),
    ((0.486, 0.014), (0.014, 0.478)),
    ((0.022, 0.478), (0.018, 0.468)),
    ((0.478, 0.022), (0.018, 0.468)),
)
UV_TURF_STRIPS = (
    ((0.508, 0.992), (0.008, 0.224)),
    ((0.992, 0.508), (0.008, 0.224)),
    ((0.514, 0.986), (0.010, 0.220)),
)

WILDFLOWER_UVS = (
    ((0.022, 0.476), (0.514, 0.982)),
    ((0.516, 0.982), (0.514, 0.972)),
    ((0.016, 0.482), (0.014, 0.476)),
    ((0.520, 0.978), (0.014, 0.482)),
)


def _halton(index: int, base: int) -> float:
    result = 0.0
    f = 1.0 / float(base)
    i = index
    while i > 0:
        result += f * (i % base)
        i //= base
        f /= float(base)
    return result


def _scatter_splayed_blade_patch(
    bm: bmesh.types.BMesh,
    uv_layer: bmesh.types.BMLayerItem,
    tag_layer: bmesh.types.BMLayerItem,
    n_roots: int,
    cards_per_root: int,
    patch_radius: float,
    height_m: float,
    width_range: Tuple[float, float],
    tilt_range: Tuple[float, float],
    bend_range: Tuple[float, float],
    wind_lean: Vector,
    uv_pool: Sequence[Tuple[Tuple[float, float], Tuple[float, float]]],
    subdiv_v: int,
    rng: random.Random,
) -> None:
    """Scatter non-radial, wind-combed V-chevron grass-blade ribbons across organic Halton roots."""
    # 3 non-orthogonal wind-combed blade plane azimuths (breaks 360-deg radial cabbage dome!)
    chevron_azimuths = (0.32, 1.42, 2.48)
    for ri in range(1, n_roots + 1):
        # Disk-mapped Halton root distribution (uniform area coverage, zero center clump dome!)
        u1 = _halton(ri + 3, 2)
        u2 = _halton(ri + 3, 3)
        rad = patch_radius * math.sqrt(0.08 + 0.92 * u1)
        theta = 2.0 * math.pi * u2 + rng.uniform(-0.18, 0.18)
        rx = rad * math.cos(theta)
        ry = rad * math.sin(theta)
        edge_taper = 1.0 - 0.18 * (rad / max(patch_radius, 0.1)) ** 1.6

        for ci in range(cards_per_root):
            plane_az = chevron_azimuths[(ri + ci) % len(chevron_azimuths)] + rng.uniform(-0.28, 0.28)
            right_dir = Vector((math.cos(plane_az), math.sin(plane_az), 0.0)).normalized()
            face_xy = Vector((-right_dir.y, right_dir.x, 0.0))
            if rng.random() < 0.5:
                face_xy = -face_xy

            tilt = rng.uniform(*tilt_range)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + face_xy * math.sin(tilt) + wind_lean).normalized()
            c_h = height_m * edge_taper * (1.02 if (ri == 1 and ci == 0) else rng.uniform(0.74, 1.00))
            c_w = rng.uniform(*width_range)
            base = Vector((rx + rng.uniform(-0.04, 0.04), ry + rng.uniform(-0.04, 0.04), 0.0))
            u_rng, v_rng = uv_pool[(ri * 3 + ci) % len(uv_pool)]

            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=base + up_dir * (c_h * 0.49),
                right=right_dir,
                up=up_dir,
                width=c_w,
                height=c_h,
                bend=rng.uniform(*bend_range),
                u_range=u_rng,
                v_range=v_rng,
                tag_value=1,
                subdiv_v=subdiv_v,
                ensure_upward_normal=True,
                desired_normal=(face_xy * 0.65 + Vector((0.0, 0.0, 0.52))).normalized(),
            )


def build_tufted_grass(output_path: Path, seed: int) -> None:
    """Splayed wind-swept individual grass-blade meadow patch (H=0.68 m, R<=0.85 m, <=360 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.68
    max_radius_m = 0.85

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 18 roots x 2 chevron blade ribbons (subdiv_v=2 -> 8 tris/card -> 288 tris) + 14 tall blade spires (56 tris) = 344 <= 360!
    _scatter_splayed_blade_patch(
        bm,
        uv_layer,
        tag_layer,
        n_roots=18,
        cards_per_root=2,
        patch_radius=0.56,
        height_m=height_m * 0.94,
        width_range=(0.56, 0.74),
        tilt_range=(0.08, 0.22),
        bend_range=(0.030, 0.058),
        wind_lean=Vector((0.24, 0.11, 0.0)),
        uv_pool=UV_GRASS_BLADES,
        subdiv_v=2,
        rng=rng,
    )
    _scatter_splayed_blade_patch(
        bm,
        uv_layer,
        tag_layer,
        n_roots=14,
        cards_per_root=1,
        patch_radius=0.50,
        height_m=height_m,
        width_range=(0.50, 0.68),
        tilt_range=(0.10, 0.26),
        bend_range=(0.032, 0.062),
        wind_lean=Vector((0.30, 0.14, 0.0)),
        uv_pool=UV_GRASS_BLADES[:2],
        subdiv_v=1,
        rng=rng,
    )
    _finalize_groundcover(bm, "SM_Groundcover_Grass_01", output_path, height_m, max_radius_m, 360, normal_up_bias=0.54)


def build_clearing_turf(output_path: Path, seed: int) -> None:
    """Flat-rooted wind-combed low clearing turf carpet (H=0.25 m, R<=0.90 m, <=260 tris, EC-20)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.25
    max_radius_m = 0.90

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 31 roots x 2 feathered short meadow-blade cards (subdiv_v=1 -> 4 tris/card -> 248 <= 260 tris; zero wide horizontal combs!)
    _scatter_splayed_blade_patch(
        bm,
        uv_layer,
        tag_layer,
        n_roots=31,
        cards_per_root=2,
        patch_radius=0.58,
        height_m=height_m,
        width_range=(0.25, 0.36),
        tilt_range=(0.10, 0.26),
        bend_range=(0.014, 0.030),
        wind_lean=Vector((0.14, 0.06, 0.0)),
        uv_pool=UV_GRASS_BLADES,
        subdiv_v=1,
        rng=rng,
    )
    _finalize_groundcover(bm, "SM_Groundcover_ClearingTurf_01", output_path, height_m, max_radius_m, 260, normal_up_bias=0.60)


def build_wildflower_patch(output_path: Path, seed: int) -> None:
    """Crisp individual-stemmed seasonal wildflower patch (H=0.50 m, R<=0.75 m, <=340 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 0.50
    max_radius_m = 0.75

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    # 20 roots x 2 crossed cards (subdiv_v=2 -> 320 <= 340 tris), airy spacing so petals read crisply!
    _scatter_splayed_blade_patch(
        bm,
        uv_layer,
        tag_layer,
        n_roots=20,
        cards_per_root=2,
        patch_radius=0.52,
        height_m=height_m,
        width_range=(0.38, 0.52),
        tilt_range=(0.12, 0.34),
        bend_range=(0.025, 0.055),
        wind_lean=Vector((0.12, 0.06, 0.0)),
        uv_pool=WILDFLOWER_UVS,
        subdiv_v=2,
        rng=rng,
    )
    _finalize_groundcover(bm, "SM_Groundcover_Wildflower_01", output_path, height_m, max_radius_m, 340, normal_up_bias=0.56)


def build_riverside_reeds(output_path: Path, seed: int) -> None:
    """Slender swaying shoreline reed sheaves (H=1.50 m, R<=0.90 m, <=460 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 1.50
    max_radius_m = 0.90

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    _scatter_splayed_blade_patch(
        bm,
        uv_layer,
        tag_layer,
        n_roots=18,
        cards_per_root=3,
        patch_radius=0.52,
        height_m=height_m,
        width_range=(0.46, 0.66),
        tilt_range=(0.06, 0.24),
        bend_range=(0.035, 0.070),
        wind_lean=Vector((0.20, 0.09, 0.0)),
        uv_pool=(UV_REED,),
        subdiv_v=2,
        rng=rng,
    )
    _finalize_groundcover(bm, "SM_Groundcover_Reed_01", output_path, height_m, max_radius_m, 460, normal_up_bias=0.50)


def build_mountain_shrub(output_path: Path, seed: int) -> None:
    """Layered woody mountain woodland understory shrub (H=1.20 m, R<=1.40 m, <=900 tris)."""
    reset_scene_cm()
    rng = random.Random(seed)
    height_m = 1.20
    max_radius_m = 1.40

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.new("RegionTag")

    for tier_r, tier_h, n_cards, tilt_rng in (
        (0.05, 1.02, 6, (0.03, 0.14)),
        (0.22, 0.96, 12, (0.10, 0.28)),
        (0.46, 0.86, 16, (0.24, 0.50)),
        (0.68, 0.68, 16, (0.44, 0.72)),
    ):
        for i in range(n_cards):
            ang = (i * 2.0 * math.pi / float(n_cards)) + tier_r + rng.uniform(-0.22, 0.22)
            out_dir = Vector((math.cos(ang), math.sin(ang), 0.0))
            right_dir = Vector((math.sin(ang), -math.cos(ang), 0.0))
            tilt = rng.uniform(*tilt_rng)
            up_dir = (Vector((0.0, 0.0, 1.0)) * math.cos(tilt) + out_dir * math.sin(tilt)).normalized()
            c_h = height_m * tier_h * (1.0 if (tier_r < 0.2 and i == 0) else rng.uniform(0.80, 0.98))
            c_w = rng.uniform(0.86, 1.18)
            base = Vector((math.cos(ang) * tier_r, math.sin(ang) * tier_r, 0.0))
            add_bent_card(
                bm,
                uv_layer,
                tag_layer,
                center=base + up_dir * (c_h * 0.49),
                right=right_dir,
                up=up_dir,
                width=c_w,
                height=c_h,
                bend=rng.uniform(0.04, 0.08),
                u_range=UV_SHRUB[0],
                v_range=UV_SHRUB[1],
                tag_value=1,
                subdiv_v=2,
                ensure_upward_normal=True,
                desired_normal=(out_dir * 0.66 + Vector((0.0, 0.0, 0.52))).normalized(),
            )

    _finalize_groundcover(bm, "SM_Groundcover_Shrub_01", output_path, height_m, max_radius_m, 900, normal_up_bias=0.48)


def _finalize_groundcover(
    bm: bmesh.types.BMesh,
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    max_tris: int,
    normal_up_bias: float,
) -> None:
    for v in bm.verts:
        if v.co.z < 0.0:
            v.co.z = 0.0
    normalize_foliage_bounds(bm, height_m, max_radius_m, radius_trigger=0.98, radius_target=0.96)

    def gc_leaf_normal(co_m: Vector, face_n: Vector, _tag: int) -> Vector:
        radial = Vector((co_m.x, co_m.y, 0.0))
        if radial.length > 1e-4:
            radial.normalize()
        else:
            radial = Vector((0.7, 0.7, 0.0)).normalized()
        horiz_w = math.sqrt(max(0.05, 1.0 - normal_up_bias * normal_up_bias))
        dome = (radial * horiz_w + Vector((0.0, 0.0, normal_up_bias))).normalized()
        fn = -face_n if face_n.z < 0.0 else face_n
        blended = (dome * 0.62 + fn * 0.38).normalized()
        if blended.z < 0.22:
            blended = Vector((blended.x, blended.y, 0.36)).normalized()
        return blended

    def wind_weights_fn(co_m: Vector, _uv: Tuple[float, float], tag: int):
        h_frac = max(0.0, min(1.0, co_m.z / height_m))
        r_sway = h_frac ** 1.45
        phase = (math.atan2(co_m.y, co_m.x) / (2.0 * math.pi)) + 0.5
        b_sel = 1.0 if tag == 1 else 0.0
        ao = h_frac ** 1.55
        return (r_sway, phase, b_sel, ao)

    obj = finalize_render_mesh(
        bm,
        name,
        "M_MurimFoliage",
        color_attr_name="WindWeights",
        color_fn=wind_weights_fn,
        leaf_normal_fn=gc_leaf_normal,
    )
    tri_count = len(obj.data.polygons)
    final_r = max(math.hypot(v.co.x / 100.0, v.co.y / 100.0) for v in obj.data.vertices)
    print(f"[ART-006] {name}: {tri_count} tris (H={height_m}m, R={final_r:.2f}m <= {max_radius_m}m)")
    assert tri_count <= max_tris, f"{name} exceeded {max_tris} tris: {tri_count}"
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build all 5 ART-006 groundcover FBXs (DEC-057).")
    parser.add_argument("--output-dir", default="Staging/Meshes/Foliage")
    parser.add_argument("--seed", type=int, default=20260106)
    args = parser.parse_args(parse_script_args())
    out_dir = Path(args.output_dir)

    build_tufted_grass(out_dir / "SM_Groundcover_Grass_01.fbx", seed=args.seed + 1)
    build_clearing_turf(out_dir / "SM_Groundcover_ClearingTurf_01.fbx", seed=args.seed + 2)
    build_wildflower_patch(out_dir / "SM_Groundcover_Wildflower_01.fbx", seed=args.seed + 3)
    build_riverside_reeds(out_dir / "SM_Groundcover_Reed_01.fbx", seed=args.seed + 4)
    build_mountain_shrub(out_dir / "SM_Groundcover_Shrub_01.fbx", seed=args.seed + 5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
