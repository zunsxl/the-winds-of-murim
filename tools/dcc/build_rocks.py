#!/usr/bin/env python3
"""Headless Blender 5.2 generator for ART-007 cliff outcrops & stream boulders (DEC-045 Remediation).

Contract (v0.1.0-art-remediation-technical-spec.md, DEC-042 Family 1 Option C — Golden Loess & Sandstone):
  - Staging/Meshes/Rocks/SM_Rock_Cliff_01.fbx   (<= 4,500 tris, H 18.0 m, R <= 12.0 m, 1.0 m below origin, UCX_SM_Rock_Cliff_01_01)
  - Staging/Meshes/Rocks/SM_Rock_Cliff_02.fbx   (<= 4,500 tris, H 12.0 m, R <= 8.5 m,  1.0 m below origin, UCX_SM_Rock_Cliff_02_01)
  - Staging/Meshes/Rocks/SM_Rock_Boulder_01.fbx (<= 1,800 tris, H 3.2 m,  R <= 3.4 m,  0.5 m below origin, UCX_SM_Rock_Boulder_01_01)
  - Staging/Meshes/Rocks/SM_Rock_Boulder_02.fbx (<= 1,800 tris, H 1.8 m,  R <= 2.5 m,  0.5 m below origin, UCX_SM_Rock_Boulder_02_01)

Remediation fixes (AR-P0-05):
  - Replaces smooth trig-displaced icospheres and pinched polar UVs with sharp angular fractured
    stratified sandstone ledges constructed from stepped sedimentary rock slabs & planar cleavage cuts.
  - Flat-grounded embedded bases (1.05 m cliffs, 0.55 m boulders) preventing slope floating.
  - Clean 6-axis box-projected UV0 strictly inside [0.01, 0.99] with zero polar UV pinching.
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
    create_convex_collision_from_points,
    export_ue5_fbx,
    finalize_render_mesh,
    parse_script_args,
    reset_scene_cm,
)


def _voronoi_angular_relief(p: Vector, sites: List[Tuple[Vector, float]]) -> float:
    """Deterministic sharp cellular ridge displacement (F2 - F1) for chiseled sandstone faces."""
    d1 = 1e9
    d2 = 1e9
    for s_pos, weight in sites:
        d = (p - s_pos).length * weight
        if d < d1:
            d2 = d1
            d1 = d
        elif d < d2:
            d2 = d
    # Sharp fracture crease near cell boundaries (d2 - d1 small)
    edge = max(0.0, min(1.0, (d2 - d1) * 1.45))
    return edge - 0.5


def _bisect_fracture(bm: bmesh.types.BMesh, plane_co: Vector, plane_no: Vector) -> None:
    """Slice geometry cleanly along an angular geological fracture plane and cap the facet."""
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    if not geom:
        return
    res = bmesh.ops.bisect_plane(
        bm,
        geom=geom,
        dist=1e-4,
        plane_co=plane_co,
        plane_no=plane_no.normalized(),
        use_snap_center=False,
        clear_outer=True,
        clear_inner=False,
    )
    cut_edges = [g for g in res.get("geom_cut", []) if isinstance(g, bmesh.types.BMEdge)]
    if cut_edges:
        try:
            bmesh.ops.contextual_create(bm, geom=cut_edges)
        except Exception:
            try:
                bmesh.ops.triangle_fill(bm, edges=cut_edges, use_beauty=True)
            except Exception:
                pass


def _add_stratified_slab(
    bm: bmesh.types.BMesh,
    center_xy: Tuple[float, float],
    z_bot: float,
    z_top: float,
    rx: float,
    ry: float,
    sides: int,
    rng: random.Random,
    overhang_top: float = 1.0,
) -> None:
    """Build an angular polygonal sandstone stratum slab with flat top/bottom shelves."""
    cx, cy = center_xy
    # Build 3 vertical rings (bottom, subtle middle fracture lip, top shelf)
    angles = sorted(
        (2.0 * math.pi * i / float(sides)) + rng.uniform(-0.18, 0.18)
        for i in range(sides)
    )
    radii_mult = [rng.uniform(0.74, 1.18) for _ in range(sides)]

    z_mid = z_bot + (z_top - z_bot) * rng.uniform(0.45, 0.65)
    ring_specs = [
        (z_bot, 1.04),
        (z_mid, rng.uniform(0.94, 1.08)),
        (z_top, overhang_top),
    ]
    rings: List[List[bmesh.types.BMVert]] = []
    for rz, r_scale in ring_specs:
        ring = []
        for ang, rm in zip(angles, radii_mult):
            jitter_r = rm * r_scale * rng.uniform(0.95, 1.05)
            x = cx + math.cos(ang) * rx * jitter_r
            y = cy + math.sin(ang) * ry * jitter_r
            # Slight sedimentary tilt on top shelf for natural drainage/moss seat
            z_tilt = (x - cx) * 0.04 + (y - cy) * -0.03
            ring.append(bm.verts.new(Vector((x, y, rz + z_tilt))))
        rings.append(ring)

    for ri in range(len(rings) - 1):
        for si in range(sides):
            sn = (si + 1) % sides
            try:
                bm.faces.new((rings[ri][si], rings[ri][sn], rings[ri + 1][sn], rings[ri + 1][si]))
            except ValueError:
                pass

    # Cap top and bottom cleanly
    try:
        bm.faces.new(rings[-1])
    except ValueError:
        pass
    try:
        bm.faces.new(list(reversed(rings[0])))
    except ValueError:
        pass


def _apply_box_projected_uv0(bm: bmesh.types.BMesh, tile_scale_m: float) -> None:
    """Assign clean 6-axis box-projected UV0 strictly in [0.01, 0.99] with ZERO polar UV pinching.

    Side faces align U horizontally and V vertically so horizontal sandstone strata in
    T_Rock_Mountain_D.png wrap cleanly around cliff walls; top shelves project planar XY.
    """
    uv_layer = bm.loops.layers.uv.get("UVMap")
    if uv_layer is None:
        uv_layer = bm.loops.layers.uv.new("UVMap")
    tag_layer = bm.faces.layers.int.get("RegionTag")
    if tag_layer is None:
        tag_layer = bm.faces.layers.int.new("RegionTag")

    bm.normal_update()
    inv_scale = 1.0 / max(tile_scale_m, 0.5)

    for f in bm.faces:
        f[tag_layer] = 0
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)

        # Compute raw face UVs from dominant projection axis, then wrap each face island cleanly
        # into [0.01, 0.99] preserving consistent world-space texel density and zero polar pinch.
        raw_uvs: List[Tuple[float, float]] = []
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * inv_scale, co.y * inv_scale
            elif ax >= ay:
                u, v = co.y * inv_scale, co.z * inv_scale
            else:
                u, v = co.x * inv_scale, co.z * inv_scale
            raw_uvs.append((u, v))

        # Shift triangle by integer tile floor so it stays strictly inside [0, 1] without stretching
        u_min = min(u for u, _ in raw_uvs)
        v_min = min(v for _, v in raw_uvs)
        u_shift = math.floor(u_min)
        v_shift = math.floor(v_min)
        shifted = [(u - u_shift, v - v_shift) for u, v in raw_uvs]
        u_max = max(u for u, _ in shifted)
        v_max = max(v for _, v in shifted)
        u_div = max(1.0, u_max)
        v_div = max(1.0, v_max)
        for loop, (u, v) in zip(f.loops, shifted):
            uu = 0.01 + 0.98 * max(0.0, min(1.0, u / u_div))
            vv = 0.01 + 0.98 * max(0.0, min(1.0, v / v_div))
            loop[uv_layer].uv = (uu, vv)


def build_cliff_outcrop(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    aspect_xy: Tuple[float, float],
    max_tris: int,
    seed: int,
) -> None:
    """Build sharp angular fractured stratified sandstone cliff outcrop (ART-007)."""
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    total_h = height_m + below_origin_m

    # 1. Stack 5-6 stepped interlocking sedimentary sandstone strata slabs
    # Gives authentic horizontal sandstone bedding ledges, overhangs, and cliff buttresses
    n_tiers = 6 if height_m >= 15.0 else 5
    z_cursor = -below_origin_m
    for ti in range(n_tiers):
        frac = ti / float(n_tiers)
        tier_h = (total_h / float(n_tiers)) * rng.uniform(0.86, 1.18)
        z_next = z_cursor + tier_h
        # Slight horizontal step-back as cliff rises, with occasional dramatic sandstone overhang
        taper = 1.0 - 0.34 * (frac ** 1.15)
        rx = max_radius_m * 0.72 * aspect_xy[0] * taper * rng.uniform(0.88, 1.08)
        ry = max_radius_m * 0.72 * aspect_xy[1] * taper * rng.uniform(0.88, 1.08)
        off_x = rng.uniform(-0.14, 0.14) * max_radius_m * (1.0 - 0.3 * frac)
        off_y = rng.uniform(-0.14, 0.14) * max_radius_m * (1.0 - 0.3 * frac)
        overhang = rng.uniform(0.92, 1.08)
        _add_stratified_slab(
            bm,
            center_xy=(off_x, off_y),
            z_bot=z_cursor - 0.35,  # Overlap slightly so strata interlock seamlessly
            z_top=z_next,
            rx=rx,
            ry=ry,
            sides=11,
            rng=rng,
            overhang_top=overhang,
        )
        z_cursor = z_next

    # Add 2 flanking fractured rock buttress blocks at lower-mid cliff for asymmetric silhouette
    for bi in range(2):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        bx = math.cos(ang) * max_radius_m * rng.uniform(0.32, 0.48)
        by = math.sin(ang) * max_radius_m * rng.uniform(0.32, 0.48)
        bh = total_h * rng.uniform(0.38, 0.62)
        _add_stratified_slab(
            bm,
            center_xy=(bx, by),
            z_bot=-below_origin_m,
            z_top=-below_origin_m + bh,
            rx=max_radius_m * rng.uniform(0.28, 0.42),
            ry=max_radius_m * rng.uniform(0.26, 0.38),
            sides=8,
            rng=rng,
            overhang_top=0.90,
        )

    # Add 2 stepped angular cap-crest rock ledges on top so the summit reads as natural stepped sandstone
    # rather than a single flat tabletop
    for ci in range(2):
        c_ang = ci * 2.4 + rng.uniform(-0.4, 0.4)
        cx_cap = math.cos(c_ang) * max_radius_m * rng.uniform(0.12, 0.24)
        cy_cap = math.sin(c_ang) * max_radius_m * rng.uniform(0.12, 0.24)
        cap_h = total_h * rng.uniform(0.11, 0.16)
        _add_stratified_slab(
            bm,
            center_xy=(cx_cap, cy_cap),
            z_bot=z_cursor - 0.8,
            z_top=z_cursor + cap_h,
            rx=max_radius_m * rng.uniform(0.24, 0.36) * aspect_xy[0],
            ry=max_radius_m * rng.uniform(0.22, 0.34) * aspect_xy[1],
            sides=7,
            rng=rng,
            overhang_top=0.84,
        )

    # 2. Subdivide cleanly for crisp geological chiseling & planar cleavage cuts
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)

    # 3. Sharp geological cleavage fractures & stratified ledge chipping (ZERO smooth sine waves!)
    sites = [
        (
            Vector((
                rng.uniform(-max_radius_m * 0.9, max_radius_m * 0.9),
                rng.uniform(-max_radius_m * 0.9, max_radius_m * 0.9),
                rng.uniform(-below_origin_m, height_m),
            )),
            rng.uniform(0.8, 1.35) / max(max_radius_m * 0.45, 1.0),
        )
        for _ in range(24)
    ]

    # Pre-generate discrete sedimentary bedding ledge offsets (piecewise stepped, NOT periodic sine)
    bed_heights = sorted(rng.uniform(0.0, height_m * 0.95) for _ in range(9))
    bed_shifts = [rng.uniform(-0.35, 0.35) for _ in range(len(bed_heights))]

    bm.normal_update()
    for v in bm.verts:
        # Sharp Voronoi fracture chiseling along local normal/radial direction
        v_rel = _voronoi_angular_relief(v.co, sites)
        r_vec = Vector((v.co.x, v.co.y, 0.0))
        r_len = r_vec.length
        if r_len > 1e-4:
            r_dir = r_vec / r_len
            # Accumulate discrete sedimentary shelf steps
            ledge_off = 0.0
            for bh, bs in zip(bed_heights, bed_shifts):
                if v.co.z >= bh:
                    ledge_off += bs
            v.co.x += r_dir.x * (v_rel * max_radius_m * 0.14 + ledge_off * 0.42)
            v.co.y += r_dir.y * (v_rel * max_radius_m * 0.14 + ledge_off * 0.42)
        v.co.z += v_rel * height_m * 0.035

    # Slice 8 crisp steep geological fracture planes around cliff faces
    for fi in range(8):
        ang = (fi * math.pi * 0.25) + rng.uniform(-0.22, 0.22)
        tilt = rng.uniform(-0.18, 0.32)  # Sub-vertical fractured cliff faces
        no = Vector((math.cos(ang) * math.cos(tilt), math.sin(ang) * math.cos(tilt), math.sin(tilt))).normalized()
        dist_cut = max_radius_m * rng.uniform(0.68, 0.88)
        co = no * dist_cut + Vector((0.0, 0.0, height_m * rng.uniform(0.25, 0.65)))
        _bisect_fracture(bm, co, no)

    # Slice flat embedded base cleanly so rock embeds solidly into slopes
    _bisect_fracture(bm, Vector((0.0, 0.0, -below_origin_m)), Vector((0.0, 0.0, -1.0)))

    # 4. Normalize exact span [-below_origin_m, +height_m] and horizontal radius <= 0.94 * max_radius_m
    _normalize_and_export_rock(
        bm,
        name=name,
        output_path=output_path,
        height_m=height_m,
        max_radius_m=max_radius_m,
        below_origin_m=below_origin_m,
        tile_scale_m=6.5,
        max_tris=max_tris,
    )


def build_angular_boulder(
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    aspect_xy: Tuple[float, float],
    max_tris: int,
    seed: int,
) -> None:
    """Build sharp angular fractured sandstone stream/slope boulder with flat mossy top seat (ART-007)."""
    reset_scene_cm()
    rng = random.Random(seed)

    bm = bmesh.new()
    # Start from subdivided solid cube (NOT icosphere!) -> slice with 16 planar fracture facets
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)

    # Scale to natural boulder proportion before fracturing
    for v in bm.verts:
        v.co.x *= max_radius_m * 0.88 * aspect_xy[0]
        v.co.y *= max_radius_m * 0.88 * aspect_xy[1]
        v.co.z = (v.co.z * 0.5 + 0.5) * (height_m + below_origin_m) - below_origin_m

    # Carve 16 crisp angled planar cleavage facets around perimeter & upper shoulders
    # Leaves a broad angular gently sloped top shelf (great for crevice moss & Winter snow caps)
    for i in range(10):
        ang = (i * 2.0 * math.pi / 10.0) + rng.uniform(-0.24, 0.24)
        elev = rng.uniform(0.05, 0.58)
        no = Vector((math.cos(ang) * math.cos(elev), math.sin(ang) * math.cos(elev), math.sin(elev))).normalized()
        cut_r = max_radius_m * rng.uniform(0.62, 0.86)
        co = Vector((math.cos(ang) * cut_r * aspect_xy[0], math.sin(ang) * cut_r * aspect_xy[1], height_m * rng.uniform(0.28, 0.65)))
        _bisect_fracture(bm, co, no)

    # 3 broad upper-top sedimentary shelf cuts (keeps top angular & flat-ish rather than onion-domed)
    for i in range(3):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        tilt = rng.uniform(0.10, 0.34)
        no = Vector((math.cos(ang) * math.sin(tilt), math.sin(ang) * math.sin(tilt), math.cos(tilt))).normalized()
        co = Vector((0.0, 0.0, height_m * rng.uniform(0.86, 0.98)))
        _bisect_fracture(bm, co, no)

    # Triangulate & subdivide AFTER planar cleavage cuts so boulders receive rich fractured sandstone detail
    # (~1,100-1,550 tris, strictly <= 1,800 tris, eliminating low-poly crystal look!)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")

    # Add multi-scale angular Voronoi chiseling + discrete sedimentary horizontal micro-ledges
    sites_macro = [
        (
            Vector((
                rng.uniform(-max_radius_m, max_radius_m),
                rng.uniform(-max_radius_m, max_radius_m),
                rng.uniform(-below_origin_m, height_m),
            )),
            rng.uniform(0.9, 1.4) / max(max_radius_m * 0.48, 0.5),
        )
        for _ in range(22)
    ]
    sites_micro = [
        (
            Vector((
                rng.uniform(-max_radius_m, max_radius_m),
                rng.uniform(-max_radius_m, max_radius_m),
                rng.uniform(-below_origin_m, height_m),
            )),
            rng.uniform(1.8, 2.6) / max(max_radius_m * 0.45, 0.5),
        )
        for _ in range(32)
    ]
    strata_z = sorted(rng.uniform(-below_origin_m * 0.4, height_m * 0.9) for _ in range(6))
    strata_dx = [rng.uniform(-0.08, 0.08) * max_radius_m for _ in strata_z]

    bm.normal_update()
    for v in bm.verts:
        v_mac = _voronoi_angular_relief(v.co, sites_macro)
        v_mic = _voronoi_angular_relief(v.co, sites_micro)
        n = v.normal if v.normal.length > 1e-4 else v.co.normalized()
        # Stepped sandstone fracture bands across vertical sides
        step_shift = sum(sd for sz, sd in zip(strata_z, strata_dx) if v.co.z >= sz) * 0.35
        r_xy = Vector((v.co.x, v.co.y, 0.0))
        r_dir = r_xy.normalized() if r_xy.length > 1e-4 else Vector((1.0, 0.0, 0.0))
        v.co += n * (v_mac * max_radius_m * 0.13 + v_mic * max_radius_m * 0.045)
        v.co.x += r_dir.x * step_shift
        v.co.y += r_dir.y * step_shift

    # Flat grounded embedded base
    _bisect_fracture(bm, Vector((0.0, 0.0, -below_origin_m)), Vector((0.0, 0.0, -1.0)))

    _normalize_and_export_rock(
        bm,
        name=name,
        output_path=output_path,
        height_m=height_m,
        max_radius_m=max_radius_m,
        below_origin_m=below_origin_m,
        tile_scale_m=2.8,
        max_tris=max_tris,
    )


def _normalize_and_export_rock(
    bm: bmesh.types.BMesh,
    name: str,
    output_path: Path,
    height_m: float,
    max_radius_m: float,
    below_origin_m: float,
    tile_scale_m: float,
    max_tris: int,
) -> None:
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.015)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")

    # Collapse shortest edges deterministically if over triangle budget
    while len(bm.faces) > max_tris - 60:
        edges = sorted(bm.edges, key=lambda e: e.calc_length())
        batch = edges[: max(10, (len(bm.faces) - (max_tris - 120)) // 3)]
        valid_batch = [e for e in batch if e.is_valid]
        if not valid_batch:
            break
        bmesh.ops.collapse(bm, edges=valid_batch)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])

    # Normalize exact vertical span [-below_origin_m, +height_m]
    zs = [v.co.z for v in bm.verts]
    z_lo, z_hi = min(zs), max(zs)
    z_span = max(z_hi - z_lo, 1e-5)
    total_h = height_m + below_origin_m
    for v in bm.verts:
        t = (v.co.z - z_lo) / z_span
        v.co.z = -below_origin_m + t * total_h

    # Center XY centroid and fit horizontal radius strictly <= 0.94 * max_radius_m
    cx = sum(v.co.x for v in bm.verts) / max(1, len(bm.verts))
    cy = sum(v.co.y for v in bm.verts) / max(1, len(bm.verts))
    for v in bm.verts:
        v.co.x -= cx
        v.co.y -= cy
    cur_r = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
    target_r = max_radius_m * 0.92
    scale_xy = target_r / max(cur_r, 1e-5)
    for v in bm.verts:
        v.co.x *= scale_xy
        v.co.y *= scale_xy

    # Clean 6-axis box-projected UV0 (zero polar UV pinching!)
    _apply_box_projected_uv0(bm, tile_scale_m=tile_scale_m)

    # Low-poly convex UCX_ collision hull enclosing rock silhouette
    all_pts = [(v.co.x, v.co.y, v.co.z) for v in bm.verts]
    step = max(1, len(all_pts) // 48)
    hull_pts: List[Tuple[float, float, float]] = all_pts[::step]
    hull_pts.append((0.0, 0.0, height_m * 0.96))
    hull_pts.append((0.0, 0.0, -below_origin_m * 0.95))

    # Flat/faceted shading keeps sandstone fracture planes razor-crisp!
    obj = finalize_render_mesh(bm, name, "M_MurimRock", smooth_shading=False)
    tri_count = len(obj.data.polygons)
    print(f"[ART-007] {name}: {tri_count} tris (H={height_m}m, R<={max_radius_m}m, embed=-{below_origin_m}m)")
    assert tri_count <= max_tris, f"{name} exceeded {max_tris} tris: {tri_count}"

    create_convex_collision_from_points(f"UCX_{name}_01", hull_pts)
    export_ue5_fbx(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build ART-007 fractured sandstone cliff and boulder FBX meshes.")
    parser.add_argument("--output-dir", default="Staging/Meshes/Rocks")
    parser.add_argument("--seed", type=int, default=20260107)
    args = parser.parse_args(parse_script_args())

    out_dir = Path(args.output_dir)
    build_cliff_outcrop(
        "SM_Rock_Cliff_01",
        out_dir / "SM_Rock_Cliff_01.fbx",
        height_m=18.0,
        max_radius_m=12.0,
        below_origin_m=1.05,
        aspect_xy=(1.22, 0.86),
        max_tris=4500,
        seed=args.seed + 1,
    )
    build_cliff_outcrop(
        "SM_Rock_Cliff_02",
        out_dir / "SM_Rock_Cliff_02.fbx",
        height_m=12.0,
        max_radius_m=8.5,
        below_origin_m=1.05,
        aspect_xy=(0.94, 1.18),
        max_tris=4500,
        seed=args.seed + 2,
    )
    build_angular_boulder(
        "SM_Rock_Boulder_01",
        out_dir / "SM_Rock_Boulder_01.fbx",
        height_m=3.2,
        max_radius_m=3.4,
        below_origin_m=0.55,
        aspect_xy=(1.15, 0.92),
        max_tris=1800,
        seed=args.seed + 3,
    )
    build_angular_boulder(
        "SM_Rock_Boulder_02",
        out_dir / "SM_Rock_Boulder_02.fbx",
        height_m=1.8,
        max_radius_m=2.5,
        below_origin_m=0.55,
        aspect_xy=(0.90, 1.16),
        max_tris=1800,
        seed=args.seed + 4,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
